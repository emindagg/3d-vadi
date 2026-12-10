/**
 * scene3d.js — 3-Regime Photorealistic Three.js Atmospheric Wind-Tunnel Engine for
 * Yamaç–Cephe–Yükselim Yağışı ve Föhn Rüzgârı 3B Tüneli (COĞ.9.3.2).
 *
 * Exports:
 *  - createMeteoTunnelScene(containerEl, { meta, buffer, onFrame, onHotspotsUpdate, onProbeUpdate, onProbeChange, onCameraChange })
 *  - createWeatherTunnelScene, createYagisFohnScene (aliases)
 *  - evaluateOrographicPhysics, sampleOrographicProbe
 *  - evaluateFrontalPhysics, sampleFrontalProbe
 *  - evaluateConvectivePhysics, sampleConvectiveProbe
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import {
  createAtmosphericEnvironment,
  createSkyBackdropMesh,
  createGroundShadowPlane,
  createOrographicTerrainMaterial,
  createPlainTerrainMaterial,
  createStratifiedWallsMaterial,
} from './shaders.js';

import {
  geoToWorld,
  worldToGeo,
  evaluateOrographicPhysics,
  sampleOrographicProbe,
  evaluateFrontalPhysics,
  sampleFrontalProbe,
  evaluateConvectivePhysics,
  sampleConvectiveProbe,
  createOrographicSystems,
  createFrontalSystems,
  createConvectiveSystems,
  createAtmosphereProbe,
  createFeedbackRing,
} from './meteo_engine3d.js';

export {
  evaluateOrographicPhysics,
  sampleOrographicProbe,
  evaluateFrontalPhysics,
  sampleFrontalProbe,
  evaluateConvectivePhysics,
  sampleConvectiveProbe,
};

// =============================================================================
// 1. BINARY .VDEM DECODERS & WATERTIGHT MORPHABLE STRATIGRAPHIC MESHES
// =============================================================================

function clamp01(x) {
  return x < 0.0 ? 0.0 : x > 1.0 ? 1.0 : x;
}

function smootherstep(e0, e1, x) {
  const t = clamp01((x - e0) / Math.max(e1 - e0, 1e-6));
  return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

function decodeU16Field(buffer, desc, loKey, hiKey) {
  const count = desc.shape[0] * desc.shape[1];
  const u16 = new Uint16Array(buffer, desc.byteOffset, count);
  const out = new Float32Array(count);
  const lo = desc[loKey];
  const span = (desc[hiKey] - lo) / 65535.0;
  for (let i = 0; i < count; i++) {
    out[i] = lo + u16[i] * span;
  }
  return out;
}

function makeBilinearSampler(xs, ys, heights) {
  const nx = xs.length;
  const ny = ys.length;
  const xMin = xs[0];
  const xMax = xs[nx - 1];
  const yMin = ys[0];
  const yMax = ys[ny - 1];
  const invDx = (nx - 1) / Math.max(xMax - xMin, 1e-6);
  const invDy = (ny - 1) / Math.max(yMax - yMin, 1e-6);

  return function sample(gx, gy) {
    const fx = Math.max(0, Math.min(nx - 1.0001, (gx - xMin) * invDx));
    const fy = Math.max(0, Math.min(ny - 1.0001, (gy - yMin) * invDy));
    const ix = Math.floor(fx);
    const iy = Math.floor(fy);
    const tx = fx - ix;
    const ty = fy - iy;
    const r0 = iy * nx;
    const r1 = (iy + 1) * nx;
    const z0 = heights[r0 + ix] + (heights[r0 + ix + 1] - heights[r0 + ix]) * tx;
    const z1 = heights[r1 + ix] + (heights[r1 + ix + 1] - heights[r1 + ix]) * tx;
    return z0 + (z1 - z0) * ty;
  };
}

function makeMaskSampler(xs, ys, rgbaBytes) {
  const nx = xs.length;
  const ny = ys.length;
  const xMin = xs[0];
  const xMax = xs[nx - 1];
  const yMin = ys[0];
  const yMax = ys[ny - 1];
  const invDx = (nx - 1) / Math.max(xMax - xMin, 1e-6);
  const invDy = (ny - 1) / Math.max(yMax - yMin, 1e-6);

  return function sampleMask(gx, gy) {
    const ix = Math.max(0, Math.min(nx - 1, Math.round((gx - xMin) * invDx)));
    const iy = Math.max(0, Math.min(ny - 1, Math.round((gy - yMin) * invDy)));
    const o = (iy * nx + ix) * 4;
    return [
      rgbaBytes[o + 0] / 255.0,
      rgbaBytes[o + 1] / 255.0,
      rgbaBytes[o + 2] / 255.0,
      rgbaBytes[o + 3] / 255.0,
    ];
  };
}

function computeAnalyticalGridNormals(xs, ys, heights, normalsOut) {
  const nx = xs.length;
  const ny = ys.length;
  for (let iy = 0; iy < ny; iy++) {
    const iy0 = Math.max(0, iy - 1);
    const iy1 = Math.min(ny - 1, iy + 1);
    const dy = Math.max(ys[iy1] - ys[iy0], 1e-6);
    const row = iy * nx;
    const row0 = iy0 * nx;
    const row1 = iy1 * nx;
    for (let ix = 0; ix < nx; ix++) {
      const ix0 = Math.max(0, ix - 1);
      const ix1 = Math.min(nx - 1, ix + 1);
      const dx = Math.max(xs[ix1] - xs[ix0], 1e-6);
      const dzdx = (heights[row + ix1] - heights[row + ix0]) / dx;
      const dzdgy = (heights[row1 + ix] - heights[row0 + ix]) / dy;
      const nxW = -dzdx;
      const nyW = 1.0;
      const nzW = dzdgy;
      const invLen = 1.0 / Math.hypot(nxW, nyW, nzW);
      const o = (row + ix) * 3;
      normalsOut[o + 0] = nxW * invLen;
      normalsOut[o + 1] = nyW * invLen;
      normalsOut[o + 2] = nzW * invLen;
    }
  }
}

function buildTopTerrainGeometry({ xs, ys, heights, masksFloat4, auxFloat4 = null }) {
  const nx = xs.length;
  const ny = ys.length;
  const nTop = nx * ny;

  const positions = new Float32Array(nTop * 3);
  const normals = new Float32Array(nTop * 3);
  const uvs = new Float32Array(nTop * 2);

  for (let iy = 0; iy < ny; iy++) {
    const wz = -ys[iy];
    const vCoord = iy / (ny - 1);
    const row = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const idx = row + ix;
      positions[idx * 3 + 0] = xs[ix];
      positions[idx * 3 + 1] = heights[idx];
      positions[idx * 3 + 2] = wz;
      uvs[idx * 2 + 0] = ix / (nx - 1);
      uvs[idx * 2 + 1] = vCoord;
    }
  }

  computeAnalyticalGridNormals(xs, ys, heights, normals);

  // Verified CCW outward (+Y) triangles with wz = -y_geo: (v00, v10, v11) + (v00, v11, v01)
  const indices = new Uint32Array((nx - 1) * (ny - 1) * 6);
  let p = 0;
  for (let iy = 0; iy < ny - 1; iy++) {
    const r0 = iy * nx;
    const r1 = (iy + 1) * nx;
    for (let ix = 0; ix < nx - 1; ix++) {
      const v00 = r0 + ix;
      const v10 = r0 + ix + 1;
      const v01 = r1 + ix;
      const v11 = r1 + ix + 1;
      indices[p++] = v00;
      indices[p++] = v10;
      indices[p++] = v11;
      indices[p++] = v00;
      indices[p++] = v11;
      indices[p++] = v01;
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geo.setAttribute('aMasks', new THREE.BufferAttribute(masksFloat4, 4));
  if (auxFloat4) geo.setAttribute('aAux', new THREE.BufferAttribute(auxFloat4, 4));
  geo.setIndex(new THREE.BufferAttribute(indices, 1));
  geo.computeBoundingSphere();
  geo.computeBoundingBox();
  return geo;
}

function buildMorphableWallsGeometry({ xs, ys, heights, ringIndices, wallBedrockOrSed, isSedThick, blockBaseZ }) {
  const nx = xs.length;
  const ny = ys.length;
  const pLen = ringIndices.length;

  const faceDefs = [
    { start: 0, count: nx, normal: [0, 0, 1] }, // South
    { start: nx - 1, count: ny, normal: [1, 0, 0] }, // East
    { start: nx - 1 + ny - 1, count: nx, normal: [0, 0, -1] }, // North
    { start: 2 * (nx - 1) + ny - 1, count: ny, normal: [-1, 0, 0] }, // West
  ];

  const posArr = [];
  const normArr = [];
  const wallDataArr = [];
  const idxArr = [];
  const topBindings = []; // store { vertIdx, topIdx, pIdx } for fast 60 FPS wall morph!

  for (const face of faceDefs) {
    const baseVertex = posArr.length / 3;
    const [fnx, fny, fnz] = face.normal;
    for (let k = 0; k < face.count; k++) {
      const pIdx = (face.start + k) % pLen;
      const topIdx = ringIndices[pIdx];
      const ix = topIdx % nx;
      const iy = (topIdx - ix) / nx;
      const wx = xs[ix];
      const wz = -ys[iy];
      const topY = heights[topIdx];
      const sed = isSedThick ? Math.max(0.0, wallBedrockOrSed[pIdx]) : Math.max(0.0, topY - wallBedrockOrSed[pIdx]);
      const bedY = isSedThick ? topY - sed : wallBedrockOrSed[pIdx];

      const vTop = posArr.length / 3;
      topBindings.push({ vTop, vBot: vTop + 1, topIdx, pIdx });

      posArr.push(wx, topY, wz);
      normArr.push(fnx, fny, fnz);
      wallDataArr.push(bedY, topY, sed);

      posArr.push(wx, blockBaseZ, wz);
      normArr.push(fnx, fny, fnz);
      wallDataArr.push(bedY, topY, sed);

      if (k < face.count - 1) {
        const t0 = baseVertex + k * 2;
        const b0 = t0 + 1;
        const t1 = t0 + 2;
        const b1 = t0 + 3;
        idxArr.push(t0, b0, b1, t0, b1, t1);
      }
    }
  }

  // Watertight bottom cap (-Y outward normal)
  const capBase = posArr.length / 3;
  const xMin = xs[0];
  const xMax = xs[nx - 1];
  const zNear = -ys[0];
  const zFar = -ys[ny - 1];
  for (const [cx, cy, cz] of [
    [xMin, blockBaseZ, zNear],
    [xMin, blockBaseZ, zFar],
    [xMax, blockBaseZ, zFar],
    [xMax, blockBaseZ, zNear],
  ]) {
    posArr.push(cx, cy, cz);
    normArr.push(0, -1, 0);
    wallDataArr.push(blockBaseZ, blockBaseZ, 0.0);
  }
  idxArr.push(capBase, capBase + 1, capBase + 2, capBase, capBase + 2, capBase + 3);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(posArr, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(normArr, 3));
  geo.setAttribute('aWallData', new THREE.Float32BufferAttribute(wallDataArr, 3));
  geo.setIndex(idxArr);
  geo.computeBoundingSphere();

  return { geo, topBindings };
}

// =============================================================================
// 2. MAIN 3-REGIME ATMOSPHERIC WIND-TUNNEL SCENE FACTORY
// =============================================================================

export function createMeteoTunnelScene(containerEl, optionsOrMeta, maybeBuffer, maybeCallbacks) {
  let meta;
  let buffer;
  let onFrame = null;
  let onHotspotsUpdate = null;
  let onProbeUpdate = null;
  let onProbeChange = null;
  let onCameraChange = null;

  if (optionsOrMeta && typeof optionsOrMeta === 'object' && 'meta' in optionsOrMeta) {
    meta = optionsOrMeta.meta;
    buffer = optionsOrMeta.buffer;
    onFrame = optionsOrMeta.onFrame || null;
    onHotspotsUpdate = optionsOrMeta.onHotspotsUpdate || null;
    onProbeUpdate = optionsOrMeta.onProbeUpdate || null;
    onProbeChange = optionsOrMeta.onProbeChange || null;
    onCameraChange = optionsOrMeta.onCameraChange || null;
  } else {
    meta = optionsOrMeta;
    buffer = maybeBuffer;
    onFrame = maybeCallbacks?.onFrame || null;
    onHotspotsUpdate = maybeCallbacks?.onHotspotsUpdate || null;
    onProbeUpdate = maybeCallbacks?.onProbeUpdate || null;
    onProbeChange = maybeCallbacks?.onProbeChange || null;
    onCameraChange = maybeCallbacks?.onCameraChange || null;
  }

  if (!containerEl) throw new Error('WebGL container element bulunamadı.');
  if (!meta || !buffer) throw new Error('Simülasyon verisi (meta/buffer) eksik.');

  const probeDragCallback = onProbeUpdate || onProbeChange || null;

  // ---------------------------------------------------------------------------
  // 2A. Renderer, Atmospheric Daylight Lighting & PMREM
  // ---------------------------------------------------------------------------
  const initW = Math.max(containerEl.clientWidth || 1280, 1);
  const initH = Math.max(containerEl.clientHeight || 720, 1);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(initW, initH);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  containerEl.innerHTML = '';
  containerEl.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xe0ecf6);
  scene.fog = new THREE.FogExp2(0xe1edf7, 0.0038);

  // Crisp 36° grazing daylight sculpting alpine slopes & volumetric cloud tops
  const sunDir = new THREE.Vector3(0.58, 0.60, 0.55).normalize();
  const envRig = createAtmosphericEnvironment(renderer, sunDir);
  scene.environment = envRig.envMap;

  const skyMesh = createSkyBackdropMesh(sunDir);
  scene.add(skyMesh);

  const bounds = meta.bounds;
  const blockBaseZ = bounds.blockBaseZ ?? -1.6;
  const shadowPlane = createGroundShadowPlane(
    blockBaseZ,
    bounds.xMax - bounds.xMin,
    bounds.yMax - bounds.yMin
  );
  scene.add(shadowPlane);

  const keyLight = new THREE.DirectionalLight(0xfff6e8, 2.75);
  keyLight.position.copy(sunDir).multiplyScalar(38.0);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 6.0;
  keyLight.shadow.camera.far = 92.0;
  const dCam = 16.8;
  keyLight.shadow.camera.left = -dCam;
  keyLight.shadow.camera.right = dCam;
  keyLight.shadow.camera.top = dCam;
  keyLight.shadow.camera.bottom = -dCam;
  keyLight.shadow.bias = -0.0005;
  keyLight.shadow.normalBias = 0.025;
  scene.add(keyLight);

  const hemiLight = new THREE.HemisphereLight(0xa4d4f7, 0x565c58, 0.90);
  scene.add(hemiLight);

  const rimLight = new THREE.DirectionalLight(0xc4e2ff, 0.62);
  rimLight.position.set(-24, 18, -22);
  scene.add(rimLight);

  const camera = new THREE.PerspectiveCamera(35, initW / initH, 0.12, 320);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.rotateSpeed = 0.72;
  controls.zoomSpeed = 0.92;
  controls.panSpeed = 0.75;
  controls.minDistance = 5.0;
  controls.maxDistance = 48.0;
  controls.minPolarAngle = 0.06;
  controls.maxPolarAngle = Math.PI * 0.485;

  // ---------------------------------------------------------------------------
  // 2B. Decode Dual-Terrain Binary Buffers from sim_data.vdem
  // ---------------------------------------------------------------------------
  const xs = meta.grid.xs;
  const ys = meta.grid.ys;
  const nx = meta.grid.nx;
  const ny = meta.grid.ny;
  const nTop = nx * ny;
  const ringIndices = meta.grid.perimeterRingIndices;
  const bDesc = meta.buffers;
  const crestBaseZ = meta.orographic?.crestBaseZ ?? 0.145;
  const mPerBu = bounds.metersPerBUZ ?? 800.0;

  // Mode 1 morphable orographic mountain fields
  const oroBaseZ = decodeU16Field(buffer, bDesc.oro_base_z_u16, 'zMin', 'zMax');
  const oroRidgeNorm = decodeU16Field(buffer, bDesc.oro_ridge_norm_u16, 'rMin', 'rMax');
  const oroHeights = new Float32Array(nTop);
  const oroMasksU8 = new Uint8Array(buffer, bDesc.oro_masks_rgba_u8.byteOffset, bDesc.oro_masks_rgba_u8.byteLength);
  const oroAuxU8 = new Uint8Array(buffer, bDesc.oro_aux_rgba_u8.byteOffset, bDesc.oro_aux_rgba_u8.byteLength);
  const oroWallSed = new Float32Array(
    buffer,
    bDesc.oro_wall_sed_thick_f32.byteOffset,
    bDesc.oro_wall_sed_thick_f32.shape[0]
  );

  const oroMasksF4 = new Float32Array(nTop * 4);
  const oroAuxF4 = new Float32Array(nTop * 4);
  for (let i = 0; i < nTop * 4; i++) {
    oroMasksF4[i] = oroMasksU8[i] / 255.0;
    oroAuxF4[i] = oroAuxU8[i] / 255.0;
  }

  // Initialize default 2400 m heights
  const initScale = 2400.0 / mPerBu - crestBaseZ;
  for (let i = 0; i < nTop; i++) {
    oroHeights[i] = oroBaseZ[i] + initScale * oroRidgeNorm[i];
  }

  const sampleOroTerrain = makeBilinearSampler(xs, ys, oroHeights);
  const sampleOroMasks = makeMaskSampler(xs, ys, oroMasksU8);
  const sampleOroAux = makeMaskSampler(xs, ys, oroAuxU8);

  // Mode 2 & 3 continental steppe plateau fields
  const plainHeights = decodeU16Field(buffer, bDesc.plain_z_u16, 'zMin', 'zMax');
  const plainMasksU8 = new Uint8Array(buffer, bDesc.plain_masks_rgba_u8.byteOffset, bDesc.plain_masks_rgba_u8.byteLength);
  const plainWallBedrock = new Float32Array(
    buffer,
    bDesc.plain_wall_bedrock_f32.byteOffset,
    bDesc.plain_wall_bedrock_f32.shape[0]
  );
  const plainMasksF4 = new Float32Array(nTop * 4);
  for (let i = 0; i < nTop * 4; i++) {
    plainMasksF4[i] = plainMasksU8[i] / 255.0;
  }
  const samplePlainTerrain = makeBilinearSampler(xs, ys, plainHeights);

  // ---------------------------------------------------------------------------
  // 2C. Build Mode 1 Group (OroRoot) & Mode 2/3 Shared Plain Group (PlainRoot)
  // ---------------------------------------------------------------------------
  const oroRoot = new THREE.Group();
  oroRoot.name = 'OrographicRoot';
  scene.add(oroRoot);

  const oroTopGeo = buildTopTerrainGeometry({
    xs,
    ys,
    heights: oroHeights,
    masksFloat4: oroMasksF4,
    auxFloat4: oroAuxF4,
  });
  const { material: oroTerrainMat, uniforms: oroTerrainUniforms } = createOrographicTerrainMaterial({ sunDir });
  const oroTerrainMesh = new THREE.Mesh(oroTopGeo, oroTerrainMat);
  oroTerrainMesh.name = 'Terrain_Orografik_Top';
  oroTerrainMesh.castShadow = true;
  oroTerrainMesh.receiveShadow = true;
  oroRoot.add(oroTerrainMesh);

  const oroWallsBuilt = buildMorphableWallsGeometry({
    xs,
    ys,
    heights: oroHeights,
    ringIndices,
    wallBedrockOrSed: oroWallSed,
    isSedThick: true,
    blockBaseZ,
  });
  const { material: wallsMat } = createStratifiedWallsMaterial({ blockBaseY: blockBaseZ });
  const oroWallsMesh = new THREE.Mesh(oroWallsBuilt.geo, wallsMat);
  oroWallsMesh.name = 'Terrain_Orografik_Walls';
  oroWallsMesh.castShadow = true;
  oroWallsMesh.receiveShadow = true;
  oroRoot.add(oroWallsMesh);

  const oroSystems = createOrographicSystems({
    parentGroup: oroRoot,
    meta,
    xs,
    ys,
    oroBaseZ,
    sampleOroTerrain,
    sunDir,
  });

  // Live 60 FPS mountain heightfield + analytical normal + cutaway wall morpher!
  let lastMorphedHeightM = 2400.0;
  function morphOrographicTerrain(mountainHeightM) {
    if (Math.abs(mountainHeightM - lastMorphedHeightM) < 0.5) return;
    lastMorphedHeightM = mountainHeightM;

    const hScale = mountainHeightM / mPerBu - crestBaseZ;
    const posAttr = oroTopGeo.getAttribute('position');
    const posArr = posAttr.array;
    for (let i = 0; i < nTop; i++) {
      const z = oroBaseZ[i] + hScale * oroRidgeNorm[i];
      oroHeights[i] = z;
      posArr[i * 3 + 1] = z;
    }
    posAttr.needsUpdate = true;

    const normAttr = oroTopGeo.getAttribute('normal');
    computeAnalyticalGridNormals(xs, ys, oroHeights, normAttr.array);
    normAttr.needsUpdate = true;
    oroTopGeo.computeBoundingSphere();
    oroTopGeo.computeBoundingBox();

    // Update perimeter cutaway walls & sedimentary cap seam instantaneously!
    const wPos = oroWallsBuilt.geo.getAttribute('position');
    const wData = oroWallsBuilt.geo.getAttribute('aWallData');
    const binds = oroWallsBuilt.topBindings;
    for (let i = 0; i < binds.length; i++) {
      const b = binds[i];
      const topY = oroHeights[b.topIdx];
      const sed = Math.max(0.0, oroWallSed[b.pIdx]);
      const bedY = topY - sed;
      wPos.setY(b.vTop, topY);
      wData.setXYZ(b.vTop, bedY, topY, sed);
      wData.setXYZ(b.vBot, bedY, topY, sed);
    }
    wPos.needsUpdate = true;
    wData.needsUpdate = true;
    oroWallsBuilt.geo.computeBoundingSphere();
  }

  // Mode 2 & 3 Shared Continental Steppe Plain Terrain Block
  const plainRoot = new THREE.Group();
  plainRoot.name = 'PlainRegimesRoot';
  plainRoot.visible = false;
  scene.add(plainRoot);

  const plainTopGeo = buildTopTerrainGeometry({
    xs,
    ys,
    heights: plainHeights,
    masksFloat4: plainMasksF4,
  });
  const { material: plainTerrainMat, uniforms: plainTerrainUniforms } = createPlainTerrainMaterial({ sunDir });
  const plainTerrainMesh = new THREE.Mesh(plainTopGeo, plainTerrainMat);
  plainTerrainMesh.name = 'Terrain_Ova_Top';
  plainTerrainMesh.castShadow = true;
  plainTerrainMesh.receiveShadow = true;
  plainRoot.add(plainTerrainMesh);

  const plainWallsBuilt = buildMorphableWallsGeometry({
    xs,
    ys,
    heights: plainHeights,
    ringIndices,
    wallBedrockOrSed: plainWallBedrock,
    isSedThick: false,
    blockBaseZ,
  });
  const plainWallsMesh = new THREE.Mesh(plainWallsBuilt.geo, wallsMat);
  plainWallsMesh.name = 'Terrain_Ova_Walls';
  plainWallsMesh.castShadow = true;
  plainWallsMesh.receiveShadow = true;
  plainRoot.add(plainWallsMesh);

  const frontSystems = createFrontalSystems({
    parentGroup: plainRoot,
    meta,
    samplePlainTerrain,
    sunDir,
  });
  frontSystems.root.visible = false;

  const convSystems = createConvectiveSystems({
    parentGroup: plainRoot,
    meta,
    samplePlainTerrain,
    sunDir,
  });
  convSystems.root.visible = false;

  // Shared 3D Interactive Atmospheric Sensor Probe & Discovery Ring
  const probe = createAtmosphereProbe(scene);
  const feedbackRing = createFeedbackRing(scene);

  // ---------------------------------------------------------------------------
  // 2D. Reactive 3-Regime State & Live Sync
  // ---------------------------------------------------------------------------
  let activeMode = 'orografik';
  let activePresetId = 'isometric';
  let targetCursorMode = false;
  let probeX = -2.4;
  let formationProgress = 0.0;

  let oroParams = { mountainHeightM: 2400, seaTempC: 16, humidityPct: 85 };
  let frontParams = { coldTempC: 4, warmTempC: 22, humidityPct: 82 };
  let convParams = { groundTempC: 34, humidityPct: 74 };

  let oroMetrics = evaluateOrographicPhysics(meta, oroParams);
  let frontMetrics = evaluateFrontalPhysics(meta, frontParams);
  let convMetrics = evaluateConvectivePhysics(meta, convParams);
  let currentProbeData = null;

  const layerVis = {
    clouds: true,
    precipitation: true,
    airflows: true,
    airflow: true,
    probe: true,
    snowCover: true,
    frontWedge: true,
    thermalArrows: true,
    lclPlane: true,
    labels: true,
  };

  function getFormationPhase(p = formationProgress) {
    if (p < 0.25) return 0;
    if (p < 0.50) return 1;
    if (p < 0.75) return 2;
    return 3;
  }

  function applyFormationTerrainUniforms() {
    // Mode 1: Unmelted leeward snowpack during Phases 1-3 -> visible live snowmelt in Phase 4 (0.75..1.0)!
    const meltRamp = smootherstep(0.75, 1.0, formationProgress);
    const wetRamp = smootherstep(0.48, 0.72, formationProgress);
    const dryRamp = 0.22 + 0.78 * smootherstep(0.72, 1.0, formationProgress);

    oroTerrainUniforms.uFohnMelt.value = clamp01(oroMetrics.snow_melt_pct / 100.0) * meltRamp;
    oroTerrainUniforms.uSnowCoverEnabled.value = layerVis.snowCover ? 1.0 : 0.0;
    oroTerrainUniforms.uWindwardWetness.value = clamp01(oroMetrics.precip_mm_hr / 32.0) * wetRamp;
    oroTerrainUniforms.uFohnDryness.value = clamp01(oroMetrics.fohn_delta_c / 11.0) * dryRamp;

    if (activeMode === 'cephe') {
      plainTerrainUniforms.uRegimeMode.value = 0.0;
      plainTerrainUniforms.uFrontX.value = frontSystems.getEffectiveFrontX();
      plainTerrainUniforms.uRainIntensity.value =
        clamp01(Math.max(0.1, frontMetrics.precip_mm_hr / 22.0)) * smootherstep(0.72, 0.94, formationProgress);
    } else if (activeMode === 'yukselim') {
      plainTerrainUniforms.uRegimeMode.value = 1.0;
      plainTerrainUniforms.uHeatIntensity.value =
        clamp01((convMetrics.ground_c - 20.0) / 20.0) * (0.15 + 0.85 * smootherstep(0.0, 0.28, formationProgress));
      plainTerrainUniforms.uRainIntensity.value =
        clamp01(convMetrics.precip_mm_hr / 38.0) * smootherstep(0.73, 0.92, formationProgress);
    }
  }

  function setProgress(p) {
    const val = Number(p);
    formationProgress = clamp01(Number.isFinite(val) ? val : 0.0);
    oroSystems.setProgress(formationProgress);
    frontSystems.setProgress(formationProgress);
    convSystems.setProgress(formationProgress);
    applyFormationTerrainUniforms();
    return formationProgress;
  }

  function syncOroVisuals() {
    morphOrographicTerrain(oroParams.mountainHeightM);
    oroMetrics = evaluateOrographicPhysics(meta, oroParams);

    oroTerrainUniforms.uMountainHeightBu.value = oroMetrics.mountain_height_m / mPerBu;
    oroTerrainUniforms.uLclZBu.value = oroMetrics.z_lcl_bu;
    oroTerrainUniforms.uFreezeZBu.value = oroMetrics.z_freeze_bu;

    oroSystems.syncPhysics(oroMetrics);
    applyFormationTerrainUniforms();
    if (activeMode === 'orografik') syncProbe(false);
  }

  function syncFrontalVisuals() {
    frontMetrics = evaluateFrontalPhysics(meta, frontParams);
    frontSystems.syncPhysics(frontMetrics);
    applyFormationTerrainUniforms();
    if (activeMode === 'cephe') {
      syncProbe(false);
    }
  }

  function syncConvectiveVisuals() {
    convMetrics = evaluateConvectivePhysics(meta, convParams);
    convSystems.syncPhysics(convMetrics);
    applyFormationTerrainUniforms();
    if (activeMode === 'yukselim') {
      syncProbe(false);
    }
  }

  const _projVec = new THREE.Vector3();

  function projectGeoPoint(gx, gy, gz) {
    geoToWorld(gx, gy, gz, _projVec);
    _projVec.project(camera);
    const w = containerEl.clientWidth || renderer.domElement.clientWidth || 1;
    const h = containerEl.clientHeight || renderer.domElement.clientHeight || 1;
    const sx = (_projVec.x * 0.5 + 0.5) * w;
    const sy = (-_projVec.y * 0.5 + 0.5) * h;
    const visible = _projVec.z >= -1.0 && _projVec.z <= 1.0 && sx >= -80 && sx <= w + 80 && sy >= -60 && sy <= h + 60;
    return { x: sx, y: sy, screenX: sx, screenY: sy, ndcZ: _projVec.z, visible };
  }

  function enrichProbeScreen(reading) {
    const zPos = Math.max(reading.zTerrainBu + 0.28, reading.zProbeBu);
    const p = projectGeoPoint(reading.x, 0.0, zPos + 0.25);
    return {
      ...reading,
      screenX: p.screenX,
      screenY: p.screenY,
      visible: p.visible && layerVis.probe,
    };
  }

  function syncProbe(notifyDrag = false) {
    let raw;
    if (activeMode === 'orografik') {
      raw = sampleOrographicProbe(meta, probeX, oroParams, (x) => sampleOroTerrain(x, 0.0));
    } else if (activeMode === 'cephe') {
      raw = sampleFrontalProbe(meta, probeX, frontParams, (x) => samplePlainTerrain(x, 0.0));
    } else {
      raw = sampleConvectiveProbe(meta, probeX, convParams, (x) => samplePlainTerrain(x, 0.0));
    }
    probe.setReading(raw);
    currentProbeData = enrichProbeScreen(raw);
    if (notifyDrag && probeDragCallback) {
      probeDragCallback(currentProbeData);
    }
    return currentProbeData;
  }

  function applyLayers(partial = {}) {
    Object.assign(layerVis, partial);
    if ('airflows' in partial && !('airflow' in partial)) layerVis.airflow = Boolean(partial.airflows);
    if ('airflow' in partial && !('airflows' in partial)) layerVis.airflows = Boolean(partial.airflow);

    oroTerrainUniforms.uSnowCoverEnabled.value = layerVis.snowCover ? 1.0 : 0.0;
    oroSystems.setLayers(layerVis);
    frontSystems.setLayers(layerVis);
    convSystems.setLayers(layerVis);
    probe.setVisible(layerVis.probe);
  }

  // ---------------------------------------------------------------------------
  // 2E. Heroic Minimal-HUD Camera Presets (Tuned for 1280x720 & 1440x900!)
  // ---------------------------------------------------------------------------
  let camAnim = null;

  const HERO_CAMERA_PRESETS = {
    orografik: {
      isometric: { position: [15.4, -26.0, 17.2], target: [1.5, 0.25, 0.35], fov: 35 },
      windward_rain: { position: [-10.8, -14.2, 7.6], target: [-2.0, 0.0, 1.35], fov: 35 },
      fohn_leeward: { position: [13.2, -13.6, 7.2], target: [4.0, 0.0, 1.05], fov: 35 },
      profile_side: { position: [1.2, -24.2, 4.8], target: [1.2, 0.0, 1.45], fov: 35 },
      top_overview: { position: [1.3, -0.9, 26.8], target: [1.3, -0.2, 0.6], fov: 36 },
    },
    cephe: {
      isometric: { position: [15.2, -25.4, 16.4], target: [1.3, 0.1, 0.85], fov: 35 },
      front_wedge: { position: [6.8, -13.5, 5.2], target: [0.4, 0.0, 1.45], fov: 35 },
      profile_side: { position: [0.8, -23.8, 4.6], target: [0.8, 0.0, 1.65], fov: 35 },
      top_overview: { position: [1.3, -0.9, 26.5], target: [1.3, -0.2, 0.6], fov: 36 },
    },
    yukselim: {
      isometric: { position: [15.8, -26.2, 16.8], target: [1.4, 0.1, 1.45], fov: 36 },
      cb_anvil: { position: [0.8, -24.5, 5.2], target: [0.8, 0.0, 2.2], fov: 36 },
      thermal_base: { position: [7.6, -11.8, 4.0], target: [0.4, 0.0, 1.45], fov: 35 },
      top_overview: { position: [1.3, -0.9, 27.2], target: [1.3, -0.2, 0.8], fov: 36 },
    },
  };

  function resolvePresetKey(mode, rawId) {
    const aliases = {
      cross_cutaway: 'profile_side',
      tunnel_side: 'profile_side',
      cloud_cutaway: 'profile_side',
      front_side: 'profile_side',
      wedge_closeup: 'front_wedge',
      anvil_side: 'cb_anvil',
      top_down: 'top_overview',
      top: 'top_overview',
    };
    const mapped = aliases[rawId] || rawId;
    const modeSet = HERO_CAMERA_PRESETS[mode] || HERO_CAMERA_PRESETS.orografik;
    return modeSet[mapped] ? mapped : 'isometric';
  }

  function parseDurationSec(opts, defaultSec = 0.65) {
    if (!opts || typeof opts !== 'object') return defaultSec;
    if (Number.isFinite(opts.durationMs)) return Math.max(0, opts.durationMs / 1000.0);
    if (Number.isFinite(opts.duration)) return Math.max(0, opts.duration);
    return defaultSec;
  }

  function animateCameraTo(worldPos, worldTarget, targetFov = 35, durationSec = 0.65) {
    if (durationSec <= 0.01) {
      camAnim = null;
      camera.position.copy(worldPos);
      controls.target.copy(worldTarget);
      if (Math.abs(camera.fov - targetFov) > 0.05) {
        camera.fov = targetFov;
        camera.updateProjectionMatrix();
      }
      controls.update();
      return;
    }
    camAnim = {
      elapsed: 0,
      duration: durationSec,
      fromPos: camera.position.clone(),
      toPos: worldPos.clone(),
      fromTarget: controls.target.clone(),
      toTarget: worldTarget.clone(),
      fromFov: camera.fov,
      toFov: targetFov,
    };
  }

  function setCameraPreset(presetId, opts = {}) {
    const key = resolvePresetKey(activeMode, presetId);
    const def = (HERO_CAMERA_PRESETS[activeMode] || HERO_CAMERA_PRESETS.orografik)[key];
    activePresetId = key;
    const toPos = geoToWorld(def.position[0], def.position[1], def.position[2]);
    const toTarget = geoToWorld(def.target[0], def.target[1], def.target[2]);
    animateCameraTo(toPos, toTarget, def.fov || 35, parseDurationSec(opts, 0.65));
    onCameraChange?.(key);
  }

  function resetCamera(opts = {}) {
    setCameraPreset('isometric', opts);
  }

  function focusGeoPoint(gx, gy, gz, opts = {}) {
    const tgt = geoToWorld(gx, gy, gz);
    const curOff = camera.position.clone().sub(controls.target);
    const dist = Math.max(7.2, Math.min(12.2, curOff.length() * 0.58));
    if (curOff.lengthSq() < 0.01) curOff.set(6, 5, 7);
    curOff.normalize().multiplyScalar(dist);
    curOff.y = Math.max(curOff.y, 2.6);
    animateCameraTo(tgt.clone().add(curOff), tgt, 34, parseDurationSec(opts, 0.65));
  }

  controls.addEventListener('start', () => {
    camAnim = null;
  });

  // ---------------------------------------------------------------------------
  // 2F. Direct Interactive 3D Probe Dragging on Canvas
  // ---------------------------------------------------------------------------
  const raycaster = new THREE.Raycaster();
  const _ndc = new THREE.Vector2();
  const _dragPlane = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0); // World Z = 0 (geomorphic Y = 0)
  const _dragHit = new THREE.Vector3();
  let draggingProbe = false;

  function clientToNdc(clientX, clientY) {
    const rect = renderer.domElement.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    return {
      x: ((clientX - rect.left) / rect.width) * 2.0 - 1.0,
      y: -((clientY - rect.top) / rect.height) * 2.0 + 1.0,
    };
  }

  renderer.domElement.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || !layerVis.probe || targetCursorMode) return;
    const ndc = clientToNdc(event.clientX, event.clientY);
    if (!ndc) return;
    _ndc.set(ndc.x, ndc.y);
    raycaster.setFromCamera(_ndc, camera);
    const hits = raycaster.intersectObject(probe.dragHandle, false);
    if (hits.length > 0) {
      draggingProbe = true;
      controls.enabled = false;
      renderer.domElement.style.cursor = 'ew-resize';
      try {
        renderer.domElement.setPointerCapture(event.pointerId);
      } catch {
        // ignore synthetic events
      }
    }
  });

  renderer.domElement.addEventListener('pointermove', (event) => {
    if (!draggingProbe) return;
    const ndc = clientToNdc(event.clientX, event.clientY);
    if (!ndc) return;
    _ndc.set(ndc.x, ndc.y);
    raycaster.setFromCamera(_ndc, camera);
    if (raycaster.ray.intersectPlane(_dragPlane, _dragHit)) {
      probeX = Math.max(-10.5, Math.min(10.5, _dragHit.x));
      syncProbe(true);
    }
  });

  function stopProbeDrag(event) {
    if (!draggingProbe) return;
    draggingProbe = false;
    controls.enabled = true;
    renderer.domElement.style.cursor = targetCursorMode ? 'crosshair' : 'grab';
    if (event?.pointerId !== undefined) {
      try {
        renderer.domElement.releasePointerCapture(event.pointerId);
      } catch {
        // ignore
      }
    }
  }
  renderer.domElement.addEventListener('pointerup', stopProbeDrag);
  renderer.domElement.addEventListener('pointercancel', stopProbeDrag);

  // ---------------------------------------------------------------------------
  // 2G. Mode-Aware 3D-to-2D Hotspot Projection (Pure Frustum Visibility for Jewel Dots!)
  // ---------------------------------------------------------------------------
  function getProjectedHotspots() {
    const raw = meta.hotspots?.[activeMode] || [];
    const results = [];
    for (let i = 0; i < raw.length; i++) {
      const h = raw[i];
      let gx = h.pos[0];
      let gy = h.pos[1];
      let gz = h.pos[2];

      // Dynamically adjust Mode 1 mountain hotspots vertically as mountain height morphs (800..3200 m)!
      if (activeMode === 'orografik') {
        const zLive = Math.max(0.0, sampleOroTerrain(gx, gy));
        if (h.id === 'yamac_lcl') gz = Math.max(zLive + 0.15, oroMetrics.z_lcl_bu);
        else if (h.id === 'orografik_bulut') gz = Math.max(zLive + 0.45, oroMetrics.z_lcl_bu + 0.65);
        else if (h.id === 'fohn_yamac') gz = zLive + 0.35;
        else if (h.id === 'kar_erimesi') gz = zLive + 0.25;
        else if (h.id === 'yagmur_golgesi') gz = zLive + 0.22;
      } else if (activeMode === 'yukselim') {
        if (h.id === 'cb_ors_bulutu') gz = Math.max(2.1, convMetrics.cloud_top_bu - 0.35);
        else if (h.id === 'kirkikindi_yagisi') gz = Math.max(1.1, convMetrics.z_lcl_bu * 0.72);
      }

      const p = projectGeoPoint(gx, gy, gz);
      results.push({
        id: h.id,
        label: h.label,
        mode: activeMode,
        shortDesc: h.shortDesc,
        pos: [gx, gy, gz],
        x: p.x,
        y: p.y,
        screenX: p.screenX,
        screenY: p.screenY,
        visible: p.visible,
        labelsExpanded: Boolean(layerVis.labels),
      });
    }
    return results;
  }

  // ---------------------------------------------------------------------------
  // 2H. Pinpoint 3D Raycasting Across All 3 Regimes (15 Canonical featureIds)
  // ---------------------------------------------------------------------------
  function pickGeomorphicFeature(ndcX, ndcY) {
    _ndc.set(ndcX, ndcY);
    raycaster.setFromCamera(_ndc, camera);

    // 1. Direct click on the 3D atmospheric probe (outside target discovery mode)
    if (layerVis.probe && !targetCursorMode) {
      const pHits = raycaster.intersectObject(probe.dragHandle, false);
      if (pHits.length > 0 && currentProbeData) {
        return {
          hit: true,
          mode: activeMode,
          featureId: 'hava_probu',
          x: currentProbeData.x,
          y: 0.0,
          z: currentProbeData.zProbeBu,
          geo: { x: currentProbeData.x, y: 0.0, z: currentProbeData.zProbeBu },
          elevationM: currentProbeData.zProbeM,
          tempC: currentProbeData.tempC,
          rhPct: currentProbeData.rhPct,
          zoneLabelTr: currentProbeData.zoneLabelTr,
        };
      }
    }

    if (activeMode === 'orografik') {
      const xCoast = bounds.xCoast ?? -5.0;
      const xCrest = bounds.xCrest ?? 0.2;
      const xValleyToe = bounds.xValleyToe ?? 5.2;

      // Check windward orographic cloud proxy when clouds are formed (or during target click task)
      if (layerVis.clouds && oroMetrics.has_cloud && (formationProgress > 0.22 || targetCursorMode)) {
        const cHits = raycaster.intersectObjects(oroSystems.pickMeshes, false);
        if (cHits.length > 0) {
          const pt = cHits[0].point;
          const geo = worldToGeo(pt.x, pt.y, pt.z);
          const pr = sampleOrographicProbe(meta, geo.x, oroParams, (x) => sampleOroTerrain(x, 0.0));
          return {
            hit: true,
            mode: activeMode,
            featureId: 'orografik_bulut',
            x: geo.x,
            y: geo.y,
            z: geo.z,
            geo,
            elevationM: Math.round(geo.z * mPerBu),
            tempC: pr.tempC,
            rhPct: Math.max(pr.rhPct, 100.0),
            zoneLabelTr: 'Yoğunlaşma & Yamaç Yağışı (−0,5 °C/100 m)',
          };
        }
      }

      const tHits = raycaster.intersectObject(oroTerrainMesh, false);
      if (tHits.length > 0) {
        const pt = tHits[0].point;
        const geo = worldToGeo(pt.x, pt.y, pt.z);
        const [, , , mLeeDry] = sampleOroMasks(geo.x, geo.y);
        const [, mSnowPot, mIsLee] = sampleOroAux(geo.x, geo.y);
        const elevM = Math.round(Math.max(0, geo.z) * mPerBu);
        const pr = sampleOrographicProbe(meta, geo.x, oroParams, (x) => sampleOroTerrain(x, 0.0));

        let featureId = 'fohn_yamac';
        if (geo.x < xCoast - 0.1) {
          featureId = 'deniz_nem';
        } else if (mIsLee < 0.5 && geo.x <= xCrest + 0.35) {
          featureId = elevM >= oroMetrics.z_lcl_m - 120 ? 'orografik_bulut' : 'yamac_lcl';
        } else if (geo.x >= xValleyToe || mLeeDry > 0.72) {
          featureId = 'yagmur_golgesi';
        } else if (mSnowPot > 0.35 && geo.z > (oroMetrics.mountain_height_m / mPerBu) * 0.42) {
          featureId = 'kar_erimesi';
        } else {
          featureId = 'fohn_yamac';
        }

        return {
          hit: true,
          mode: activeMode,
          featureId,
          x: geo.x,
          y: geo.y,
          z: geo.z,
          geo,
          elevationM: elevM,
          tempC: pr.tempC,
          rhPct: pr.rhPct,
          zoneLabelTr: pr.zoneLabelTr,
        };
      }
      return { hit: false, mode: activeMode, featureId: null };
    }

    if (activeMode === 'cephe') {
      const xFront = frontSystems.getEffectiveFrontX();
      const activeFrontPicks = frontSystems.pickMeshes.filter((m) => {
        const fid = m.userData?.pickFeatureId;
        if (fid === 'cephe_bulutu') return (layerVis.clouds && formationProgress > 0.45) || targetCursorMode;
        if (fid === 'cephe_hatti') return (layerVis.frontWedge && formationProgress > 0.22) || targetCursorMode;
        return layerVis.frontWedge || targetCursorMode;
      });
      const pHits = raycaster.intersectObjects(activeFrontPicks, false);
      if (pHits.length > 0) {
        const hit = pHits[0];
        const geo = worldToGeo(hit.point.x, hit.point.y, hit.point.z);
        const fId = hit.object.userData.pickFeatureId || 'cephe_hatti';
        const pr = sampleFrontalProbe(meta, geo.x, frontParams, (x) => samplePlainTerrain(x, 0.0));
        return {
          hit: true,
          mode: activeMode,
          featureId: fId,
          x: geo.x,
          y: geo.y,
          z: geo.z,
          geo,
          elevationM: Math.round(geo.z * mPerBu),
          tempC: pr.tempC,
          rhPct: pr.rhPct,
          zoneLabelTr: pr.zoneLabelTr,
        };
      }

      const tHits = raycaster.intersectObject(plainTerrainMesh, false);
      if (tHits.length > 0) {
        const pt = tHits[0].point;
        const geo = worldToGeo(pt.x, pt.y, pt.z);
        const pr = sampleFrontalProbe(meta, geo.x, frontParams, (x) => samplePlainTerrain(x, 0.0));
        let featureId = 'sicak_akis';
        if (Math.abs(geo.x - xFront) <= 1.4) featureId = 'cephe_hatti';
        else if (geo.x < xFront - 1.4) featureId = 'soguk_kama';
        return {
          hit: true,
          mode: activeMode,
          featureId,
          x: geo.x,
          y: geo.y,
          z: geo.z,
          geo,
          elevationM: Math.round(geo.z * mPerBu),
          tempC: pr.tempC,
          rhPct: pr.rhPct,
          zoneLabelTr: pr.zoneLabelTr,
        };
      }
      return { hit: false, mode: activeMode, featureId: null };
    }

    // Mode 3: yukselim
    const activeConvPicks =
      (layerVis.clouds && formationProgress > 0.24) || targetCursorMode ? convSystems.pickMeshes : [];
    const cHits = raycaster.intersectObjects(activeConvPicks, false);
    if (cHits.length > 0) {
      const hit = cHits[0];
      const geo = worldToGeo(hit.point.x, hit.point.y, hit.point.z);
      const fId = hit.object.userData.pickFeatureId || 'cb_ors_bulutu';
      const pr = sampleConvectiveProbe(meta, geo.x, convParams, (x) => samplePlainTerrain(x, 0.0));
      return {
        hit: true,
        mode: activeMode,
        featureId: fId,
        x: geo.x,
        y: geo.y,
        z: geo.z,
        geo,
        elevationM: Math.round(geo.z * mPerBu),
        tempC: pr.tempC,
        rhPct: pr.rhPct,
        zoneLabelTr: pr.zoneLabelTr,
      };
    }

    const tHits = raycaster.intersectObject(plainTerrainMesh, false);
    if (tHits.length > 0) {
      const pt = tHits[0].point;
      const geo = worldToGeo(pt.x, pt.y, pt.z);
      const pr = sampleConvectiveProbe(meta, geo.x, convParams, (x) => samplePlainTerrain(x, 0.0));
      const r = Math.hypot(geo.x, geo.y);
      const featureId = r < 2.5 ? 'kirkikindi_yagisi' : r < 5.2 ? 'termik_yukselim' : 'isinan_zemin';
      return {
        hit: true,
        mode: activeMode,
        featureId,
        x: geo.x,
        y: geo.y,
        z: geo.z,
        geo,
        elevationM: Math.round(geo.z * mPerBu),
        tempC: pr.tempC,
        rhPct: pr.rhPct,
        zoneLabelTr: pr.zoneLabelTr,
      };
    }

    return { hit: false, mode: activeMode, featureId: null };
  }

  function pickAtClientPoint(clientX, clientY) {
    const ndc = clientToNdc(clientX, clientY);
    if (!ndc) return { hit: false, mode: activeMode, featureId: null };
    const res = pickGeomorphicFeature(ndc.x, ndc.y);

    if (targetCursorMode && res.hit) {
      const wp = geoToWorld(res.x, res.y, res.z);
      oroTerrainUniforms.uHoverPos.value.copy(wp);
      plainTerrainUniforms.uHoverPos.value.copy(wp);
      oroTerrainUniforms.uHoverActive.value = activeMode === 'orografik' ? 1.0 : 0.0;
      plainTerrainUniforms.uHoverActive.value = activeMode !== 'orografik' ? 1.0 : 0.0;
    } else {
      oroTerrainUniforms.uHoverActive.value = 0.0;
      plainTerrainUniforms.uHoverActive.value = 0.0;
    }
    return res;
  }

  // ---------------------------------------------------------------------------
  // 2I. Initialize State, Resize & Main 60 FPS Animation Loop
  // ---------------------------------------------------------------------------
  setProgress(0.0);
  syncOroVisuals();
  syncFrontalVisuals();
  syncConvectiveVisuals();
  applyLayers(layerVis);
  setCameraPreset('isometric', { durationMs: 0 });
  syncProbe(false);

  function resize() {
    const w = Math.max(containerEl.clientWidth || 1, 1);
    const h = Math.max(containerEl.clientHeight || 1, 1);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
  }

  let resizeObserver = null;
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => resize());
    resizeObserver.observe(containerEl);
  }

  let disposed = false;
  let rafId = 0;
  let lastTs = performance.now();
  let elapsed = 0;
  let frameCount = 0;
  let lastHotspotPush = 0;

  function tick(now) {
    if (disposed) return;
    rafId = requestAnimationFrame(tick);

    const dt = Math.max(0.0, Math.min((now - lastTs) / 1000.0, 0.05));
    lastTs = now;
    elapsed += dt;
    frameCount += 1;

    if (camAnim) {
      camAnim.elapsed += dt;
      const t = Math.min(1.0, camAnim.elapsed / Math.max(camAnim.duration, 0.001));
      const ease = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      camera.position.lerpVectors(camAnim.fromPos, camAnim.toPos, ease);
      controls.target.lerpVectors(camAnim.fromTarget, camAnim.toTarget, ease);
      const nextFov = THREE.MathUtils.lerp(camAnim.fromFov, camAnim.toFov, ease);
      if (Math.abs(camera.fov - nextFov) > 0.02) {
        camera.fov = nextFov;
        camera.updateProjectionMatrix();
      }
      if (t >= 1.0) camAnim = null;
    }

    controls.target.x = Math.max(-11.5, Math.min(11.5, controls.target.x));
    controls.target.y = Math.max(-1.0, Math.min(4.2, controls.target.y));
    controls.target.z = Math.max(-7.5, Math.min(7.5, controls.target.z));
    controls.update();

    if (activeMode === 'orografik') {
      oroTerrainUniforms.uTime.value = elapsed;
      oroSystems.update(elapsed);
    } else if (activeMode === 'cephe') {
      plainTerrainUniforms.uTime.value = elapsed;
      frontSystems.update(elapsed);
    } else {
      plainTerrainUniforms.uTime.value = elapsed;
      convSystems.update(elapsed);
    }

    probe.update(elapsed, dt);
    feedbackRing.update(dt);

    // Refresh projected 2D screen coordinates of probe every frame so floating readout glides cleanly
    if (currentProbeData) {
      currentProbeData = enrichProbeScreen(currentProbeData);
    }

    renderer.render(scene, camera);

    if (onHotspotsUpdate && (now - lastHotspotPush > 30 || camAnim)) {
      lastHotspotPush = now;
      onHotspotsUpdate(getProjectedHotspots());
    }
    if (onFrame) {
      onFrame({
        elapsed,
        dt,
        mode: activeMode,
        progress: formationProgress,
        phase: getFormationPhase(),
        frameCount,
      });
    }
  }

  rafId = requestAnimationFrame(tick);

  // ---------------------------------------------------------------------------
  // 2J. Public 3-Regime API (100% Locked to #123 & #121!)
  // ---------------------------------------------------------------------------
  const api = {
    setMode(nextMode, opts = {}) {
      const m = nextMode === 'cephe' || nextMode === 'yukselim' ? nextMode : 'orografik';
      const changed = m !== activeMode;
      activeMode = m;

      if (opts && opts.progress !== undefined && Number.isFinite(Number(opts.progress))) {
        formationProgress = clamp01(Number(opts.progress));
        oroSystems.setProgress(formationProgress);
        frontSystems.setProgress(formationProgress);
        convSystems.setProgress(formationProgress);
      }

      oroRoot.visible = m === 'orografik';
      plainRoot.visible = m !== 'orografik';
      frontSystems.root.visible = m === 'cephe';
      convSystems.root.visible = m === 'yukselim';

      if (m === 'orografik') syncOroVisuals();
      else if (m === 'cephe') syncFrontalVisuals();
      else syncConvectiveVisuals();

      if (changed && !opts.keepCamera) {
        setCameraPreset(opts.focusPreset || opts.presetId || 'isometric', opts);
      } else if (opts.focusPreset) {
        setCameraPreset(opts.focusPreset, opts);
      }
      syncProbe(false);
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return activeMode;
    },

    getMode() {
      return activeMode;
    },

    // Progressive 4-Phase Formation Timeline (0.0 clear sky -> 1.0 full storm/Föhn)
    setProgress,
    getProgress() {
      return formationProgress;
    },
    getFormationPhase() {
      return getFormationPhase();
    },

    // Mode 1: Orographic & Föhn
    setOrographicParams(partial = {}) {
      oroParams = { ...oroParams, ...partial };
      syncOroVisuals();
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return { ...oroMetrics };
    },
    getOrographicMetrics() {
      return { ...oroMetrics };
    },
    getOrographicState() {
      return { ...oroParams, ...oroMetrics };
    },

    // Mode 2: Frontal
    setFrontalParams(partial = {}) {
      frontParams = { ...frontParams, ...partial };
      syncFrontalVisuals();
      return { ...frontMetrics };
    },
    getFrontalMetrics() {
      return { ...frontMetrics };
    },
    getFrontalState() {
      return { ...frontParams, ...frontMetrics };
    },

    // Mode 3: Convective
    setConvectiveParams(partial = {}) {
      convParams = { ...convParams, ...partial };
      syncConvectiveVisuals();
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return { ...convMetrics };
    },
    getConvectiveMetrics() {
      return { ...convMetrics };
    },
    getConvectiveState() {
      return { ...convParams, ...convMetrics };
    },

    getActiveMetrics() {
      if (activeMode === 'orografik') return { ...oroMetrics };
      if (activeMode === 'cephe') return { ...frontMetrics };
      return { ...convMetrics };
    },
    getActiveState() {
      if (activeMode === 'orografik') return api.getOrographicState();
      if (activeMode === 'cephe') return api.getFrontalState();
      return api.getConvectiveState();
    },

    // Unified Interactive 3D Probe
    setProbeX(x) {
      probeX = Math.max(-10.5, Math.min(10.5, Number(x) || 0));
      return syncProbe(false);
    },
    getProbeData() {
      return currentProbeData ? { ...currentProbeData } : syncProbe(false);
    },
    getProbeReading() {
      return api.getProbeData();
    },

    // Camera
    setCameraPreset,
    resetCamera,
    focusGeoPoint,

    // Layers
    setLayerVisibility(partial = {}) {
      applyLayers(partial);
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return { ...layerVis };
    },
    getLayerVisibility() {
      return { ...layerVis };
    },

    // Projection, Raycasting & Feedback
    projectGeoPoint,
    getProjectedHotspots,
    pickGeomorphicFeature,
    pickAtClientPoint,

    showFeedbackRing(gx, gy, gz, type = 'success') {
      feedbackRing.trigger(gx, gy, gz, type);
    },

    setTargetCursorMode(active) {
      targetCursorMode = Boolean(active);
      if (!targetCursorMode) {
        oroTerrainUniforms.uHoverActive.value = 0.0;
        plainTerrainUniforms.uHoverActive.value = 0.0;
      }
      renderer.domElement.style.cursor = targetCursorMode ? 'crosshair' : 'grab';
    },

    resize,

    getStats() {
      return {
        mode: activeMode,
        preset: activePresetId,
        progress: formationProgress,
        phase: getFormationPhase(),
        frameCount,
        drawCalls: renderer.info.render.calls,
        triangles: renderer.info.render.triangles,
        geometries: renderer.info.memory.geometries,
        textures: renderer.info.memory.textures,
      };
    },

    dispose() {
      disposed = true;
      cancelAnimationFrame(rafId);
      resizeObserver?.disconnect();
      controls.dispose();
      oroSystems.dispose();
      frontSystems.dispose();
      convSystems.dispose();
      probe.dispose();
      feedbackRing.dispose();
      envRig.dispose();
      skyMesh.geometry.dispose();
      skyMesh.material.dispose();
      shadowPlane.geometry.dispose();
      shadowPlane.material.dispose();
      oroTopGeo.dispose();
      oroTerrainMat.dispose();
      oroWallsBuilt.geo.dispose();
      plainTopGeo.dispose();
      plainTerrainMat.dispose();
      plainWallsBuilt.geo.dispose();
      wallsMat.dispose();
      renderer.dispose();
    },
  };

  return api;
}

export const createWeatherTunnelScene = createMeteoTunnelScene;
export const createYagisFohnScene = createMeteoTunnelScene;
