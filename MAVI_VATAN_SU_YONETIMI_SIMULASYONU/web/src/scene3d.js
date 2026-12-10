/**
 * scene3d.js — Dual-Mode Photorealistic Three.js WebGL Engine for
 * Mavi Vatan Deniz Yetki Alanları & Sınıraşan Sular Laboratuvarı (COĞ.11.3.2).
 *
 * Exports:
 *  - createDualWaterScene(containerEl, { meta, buffer, onFrame, onHotspotsUpdate, onCameraChange })
 *  - createMaviVatanScene (alias)
 *  - evaluateMaritimeZones, evaluateWaterBalance (re-exported from hydro_maritime3d.js)
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import {
  createMediterraneanEnvironment,
  createSkyBackdropMesh,
  createGroundShadowPlane,
  createMaviVatanTerrainMaterial,
  createBasinWaterTerrainMaterial,
  createStratifiedWallsMaterial,
} from './shaders.js';

import {
  geoToWorld,
  worldToGeo,
  nmToX,
  xToNm,
  mvZBuToMeters,
  evaluateMaritimeZones,
  evaluateWaterBalance,
  createMaritimeOverlays,
  createBasinHydroOverlays,
  createFeedbackRing,
} from './hydro_maritime3d.js';

export { evaluateMaritimeZones, evaluateWaterBalance };

// =============================================================================
// 1. BINARY .VDEM DECODER & WATERTIGHT STRATIGRAPHIC MESH BUILDERS
// =============================================================================

function decodeHeightFieldU16(buffer, desc) {
  const count = desc.shape[0] * desc.shape[1];
  const u16 = new Uint16Array(buffer, desc.byteOffset, count);
  const out = new Float32Array(count);
  const zMin = desc.zMin;
  const span = (desc.zMax - zMin) / 65535.0;
  for (let i = 0; i < count; i++) {
    out[i] = zMin + u16[i] * span;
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
    const z00 = heights[r0 + ix];
    const z10 = heights[r0 + ix + 1];
    const z01 = heights[r1 + ix];
    const z11 = heights[r1 + ix + 1];
    const z0 = z00 + (z10 - z00) * tx;
    const z1 = z01 + (z11 - z01) * tx;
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

  // Analytical central-difference world normals: N = normalize(-dz/dx, +1, +dz/dgy)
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
      const idx = row + ix;
      normals[idx * 3 + 0] = nxW * invLen;
      normals[idx * 3 + 1] = nyW * invLen;
      normals[idx * 3 + 2] = nzW * invLen;
    }
  }

  // CCW outward (+Y) triangles: (v00, v01, v11) and (v00, v11, v10)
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
  if (auxFloat4) {
    geo.setAttribute('aAux', new THREE.BufferAttribute(auxFloat4, 4));
  }
  geo.setIndex(new THREE.BufferAttribute(indices, 1));
  geo.computeBoundingSphere();
  geo.computeBoundingBox();
  return geo;
}

function buildStratifiedWallsGeometry({ xs, ys, heights, ringIndices, wallBedrock, blockBaseZ }) {
  const nx = xs.length;
  const ny = ys.length;
  const pLen = ringIndices.length;

  const faceDefs = [
    { start: 0, count: nx, normal: [0, 0, 1] }, // South (gy = -7, wz = +7)
    { start: nx - 1, count: ny, normal: [1, 0, 0] }, // East (gx = +12)
    { start: nx - 1 + ny - 1, count: nx, normal: [0, 0, -1] }, // North (gy = +7, wz = -7)
    { start: 2 * (nx - 1) + ny - 1, count: ny, normal: [-1, 0, 0] }, // West (gx = -12)
  ];

  const posArr = [];
  const normArr = [];
  const wallDataArr = [];
  const idxArr = [];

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
      const bedY = wallBedrock[pIdx];
      const capThick = Math.max(0.0, topY - bedY);

      // Top vertex
      posArr.push(wx, topY, wz);
      normArr.push(fnx, fny, fnz);
      wallDataArr.push(bedY, topY, capThick);

      // Bottom vertex
      posArr.push(wx, blockBaseZ, wz);
      normArr.push(fnx, fny, fnz);
      wallDataArr.push(bedY, topY, capThick);

      if (k < face.count - 1) {
        const t0 = baseVertex + k * 2;
        const b0 = t0 + 1;
        const t1 = t0 + 2;
        const b1 = t0 + 3;
        // Outward CCW quad (t0, b0, b1) + (t0, b1, t1)
        idxArr.push(t0, b0, b1, t0, b1, t1);
      }
    }
  }

  // Watertight bottom cap at y = blockBaseZ with outward normal (0, -1, 0)
  const capBase = posArr.length / 3;
  const xMin = xs[0];
  const xMax = xs[nx - 1];
  const zNear = -ys[0]; // +7
  const zFar = -ys[ny - 1]; // -7
  const capCorners = [
    [xMin, blockBaseZ, zNear],
    [xMin, blockBaseZ, zFar],
    [xMax, blockBaseZ, zFar],
    [xMax, blockBaseZ, zNear],
  ];
  for (const [cx, cy, cz] of capCorners) {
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
  return geo;
}

// =============================================================================
// 2. MAIN DUAL-MODE 3D ENGINE FACTORY
// =============================================================================

export function createDualWaterScene(containerEl, optionsOrMeta, maybeBuffer, maybeCallbacks) {
  // Support both createDualWaterScene(el, { meta, buffer, ... }) and positional fallback
  let meta;
  let buffer;
  let onFrame = null;
  let onHotspotsUpdate = null;
  let onCameraChange = null;

  if (optionsOrMeta && typeof optionsOrMeta === 'object' && 'meta' in optionsOrMeta) {
    meta = optionsOrMeta.meta;
    buffer = optionsOrMeta.buffer;
    onFrame = optionsOrMeta.onFrame || null;
    onHotspotsUpdate = optionsOrMeta.onHotspotsUpdate || null;
    onCameraChange = optionsOrMeta.onCameraChange || null;
  } else {
    meta = optionsOrMeta;
    buffer = maybeBuffer;
    onFrame = maybeCallbacks?.onFrame || null;
    onHotspotsUpdate = maybeCallbacks?.onHotspotsUpdate || null;
    onCameraChange = maybeCallbacks?.onCameraChange || null;
  }

  if (!containerEl) throw new Error('WebGL container element bulunamadı.');
  if (!meta || !buffer) throw new Error('Simülasyon verisi (meta/buffer) eksik.');

  // ---------------------------------------------------------------------------
  // 2A. Renderer, Scene, Camera, Mediterranean Daylight & PMREM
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
  scene.background = new THREE.Color(0xdbe8f3);
  scene.fog = new THREE.FogExp2(0xdce9f3, 0.0042);

  // Mediterranean coastal 36° grazing daylight from SE-front-right
  const sunDir = new THREE.Vector3(0.60, 0.59, 0.54).normalize();
  const envRig = createMediterraneanEnvironment(renderer, sunDir);
  scene.environment = envRig.envMap;

  const skyMesh = createSkyBackdropMesh(sunDir);
  scene.add(skyMesh);

  const bounds = meta.bounds;
  const blockBaseZ = bounds.blockBaseZ ?? -2.6;
  const shadowPlane = createGroundShadowPlane(
    blockBaseZ,
    bounds.xMax - bounds.xMin,
    bounds.yMax - bounds.yMin
  );
  scene.add(shadowPlane);

  // Sculpting 3-point Mediterranean Coastal Lighting
  const keyLight = new THREE.DirectionalLight(0xfff5e4, 2.75);
  keyLight.position.copy(sunDir).multiplyScalar(38.0);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 6.0;
  keyLight.shadow.camera.far = 88.0;
  const dCam = 16.5;
  keyLight.shadow.camera.left = -dCam;
  keyLight.shadow.camera.right = dCam;
  keyLight.shadow.camera.top = dCam;
  keyLight.shadow.camera.bottom = -dCam;
  keyLight.shadow.bias = -0.0005;
  keyLight.shadow.normalBias = 0.025;
  scene.add(keyLight);

  const hemiLight = new THREE.HemisphereLight(0x9bd0f5, 0x4b5c62, 0.88);
  scene.add(hemiLight);

  const rimLight = new THREE.DirectionalLight(0xbbe1ff, 0.65);
  rimLight.position.set(-22, 16, -24);
  scene.add(rimLight);

  // Camera & Damped OrbitControls
  const camera = new THREE.PerspectiveCamera(38, initW / initH, 0.12, 320);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.rotateSpeed = 0.72;
  controls.zoomSpeed = 0.92;
  controls.panSpeed = 0.75;
  controls.minDistance = 4.2;
  controls.maxDistance = 48.0;
  controls.minPolarAngle = 0.06;
  controls.maxPolarAngle = Math.PI * 0.485;

  // ---------------------------------------------------------------------------
  // 2B. Decode Dual-Mode Binary Buffers (Zero-Copy)
  // ---------------------------------------------------------------------------
  const xs = meta.grid.xs;
  const ys = meta.grid.ys;
  const nx = meta.grid.nx;
  const ny = meta.grid.ny;
  const nTop = nx * ny;
  const ringIndices = meta.grid.perimeterRingIndices;
  const bDesc = meta.buffers;

  // Mode 1: Mavi Vatan
  const mvHeights = decodeHeightFieldU16(buffer, bDesc.mv_z_u16);
  const mvMasksU8 = new Uint8Array(buffer, bDesc.mv_masks_rgba_u8.byteOffset, bDesc.mv_masks_rgba_u8.byteLength);
  const mvAuxU8 = new Uint8Array(buffer, bDesc.mv_aux_rgba_u8.byteOffset, bDesc.mv_aux_rgba_u8.byteLength);
  const mvWallBedrock = new Float32Array(
    buffer,
    bDesc.mv_wall_bedrock_f32.byteOffset,
    bDesc.mv_wall_bedrock_f32.shape[0]
  );
  const sampleMvTerrain = makeBilinearSampler(xs, ys, mvHeights);
  const sampleMvMasks = makeMaskSampler(xs, ys, mvMasksU8);
  const sampleMvAux = makeMaskSampler(xs, ys, mvAuxU8);

  const mvMasksF4 = new Float32Array(nTop * 4);
  for (let i = 0; i < nTop * 4; i++) {
    mvMasksF4[i] = mvMasksU8[i] / 255.0;
  }

  // Mode 2: Sınıraşan Sular & KKTC
  const havzaHeights = decodeHeightFieldU16(buffer, bDesc.havza_z_u16);
  const havzaMasksU8 = new Uint8Array(
    buffer,
    bDesc.havza_masks_rgba_u8.byteOffset,
    bDesc.havza_masks_rgba_u8.byteLength
  );
  const havzaAuxU8 = new Uint8Array(
    buffer,
    bDesc.havza_aux_rgba_u8.byteOffset,
    bDesc.havza_aux_rgba_u8.byteLength
  );
  const havzaWallBedrock = new Float32Array(
    buffer,
    bDesc.havza_wall_bedrock_f32.byteOffset,
    bDesc.havza_wall_bedrock_f32.shape[0]
  );
  const sampleHavzaTerrain = makeBilinearSampler(xs, ys, havzaHeights);
  const sampleHavzaMasks = makeMaskSampler(xs, ys, havzaMasksU8);
  const sampleHavzaAux = makeMaskSampler(xs, ys, havzaAuxU8);

  // Remap havza_masks_rgba_u8 [snow, rock, plain, wetland] -> shader aMasks [snow, plain, wetland, rock]
  // Remap havza_aux_rgba_u8 [sea_bay, kktc_land, river_channel, alluv_thick] -> shader aAux [forest, sea_bay, river_channel, kktc_land]
  const havzaMasksF4 = new Float32Array(nTop * 4);
  const havzaAuxF4 = new Float32Array(nTop * 4);
  for (let i = 0; i < nTop; i++) {
    const o = i * 4;
    const mSnow = havzaMasksU8[o + 0] / 255.0;
    const mRock = havzaMasksU8[o + 1] / 255.0;
    const mPlain = havzaMasksU8[o + 2] / 255.0;
    const mWetland = havzaMasksU8[o + 3] / 255.0;

    const aSeaBay = havzaAuxU8[o + 0] / 255.0;
    const aKktc = havzaAuxU8[o + 1] / 255.0;
    const aRiver = havzaAuxU8[o + 2] / 255.0;

    const elev = havzaHeights[i];
    const foothill = Math.max(0.0, Math.min(1.0, (elev - 0.32) / 0.85)) * (1.0 - Math.max(0.0, Math.min(1.0, (elev - 1.65) / 0.65)));
    const mForest = foothill * (1.0 - mSnow) * (1.0 - mPlain) * (1.0 - mWetland) * (1.0 - aSeaBay) * (1.0 - mRock * 0.7);

    havzaMasksF4[o + 0] = mSnow;
    havzaMasksF4[o + 1] = mPlain;
    havzaMasksF4[o + 2] = mWetland;
    havzaMasksF4[o + 3] = mRock;

    havzaAuxF4[o + 0] = Math.max(0.0, Math.min(1.0, mForest));
    havzaAuxF4[o + 1] = aSeaBay;
    havzaAuxF4[o + 2] = aRiver;
    havzaAuxF4[o + 3] = aKktc;
  }

  // ---------------------------------------------------------------------------
  // 2C. Build Mode 1 Group (MaviVatanRoot) & Mode 2 Group (SinirasanRoot)
  // ---------------------------------------------------------------------------
  const maviVatanRoot = new THREE.Group();
  maviVatanRoot.name = 'MaviVatanRoot';
  scene.add(maviVatanRoot);

  const mvTopGeo = buildTopTerrainGeometry({ xs, ys, heights: mvHeights, masksFloat4: mvMasksF4 });
  const { material: mvTerrainMat, uniforms: mvTerrainUniforms } = createMaviVatanTerrainMaterial({ sunDir });
  mvTerrainUniforms.uBaselineX.value = bounds.xBaseline ?? -5.6;
  mvTerrainUniforms.uShelfBreakX.value = bounds.xShelfBreak ?? 1.8;
  mvTerrainUniforms.uShelfMaxX.value = bounds.xSlopeFoot ?? 6.0;

  const mvTerrainMesh = new THREE.Mesh(mvTopGeo, mvTerrainMat);
  mvTerrainMesh.name = 'Terrain_MaviVatan_Top';
  mvTerrainMesh.castShadow = true;
  mvTerrainMesh.receiveShadow = true;
  maviVatanRoot.add(mvTerrainMesh);

  const mvWallsGeo = buildStratifiedWallsGeometry({
    xs,
    ys,
    heights: mvHeights,
    ringIndices,
    wallBedrock: mvWallBedrock,
    blockBaseZ,
  });
  const { material: mvWallsMat } = createStratifiedWallsMaterial({ blockBaseY: blockBaseZ, isMarine: true });
  const mvWallsMesh = new THREE.Mesh(mvWallsGeo, mvWallsMat);
  mvWallsMesh.name = 'Terrain_MaviVatan_Walls';
  mvWallsMesh.castShadow = true;
  mvWallsMesh.receiveShadow = true;
  maviVatanRoot.add(mvWallsMesh);

  const mvOverlays = createMaritimeOverlays({
    parentGroup: maviVatanRoot,
    meta,
    xs,
    ys,
    mvHeights,
    sampleMvTerrain,
    sunDir,
  });

  // Mode 2 Root
  const sinirasanRoot = new THREE.Group();
  sinirasanRoot.name = 'SinirasanRoot';
  sinirasanRoot.visible = false;
  scene.add(sinirasanRoot);

  const havzaTopGeo = buildTopTerrainGeometry({
    xs,
    ys,
    heights: havzaHeights,
    masksFloat4: havzaMasksF4,
    auxFloat4: havzaAuxF4,
  });
  const { material: havzaTerrainMat, uniforms: havzaTerrainUniforms } = createBasinWaterTerrainMaterial({ sunDir });
  const havzaTerrainMesh = new THREE.Mesh(havzaTopGeo, havzaTerrainMat);
  havzaTerrainMesh.name = 'Terrain_Sinirasan_Top';
  havzaTerrainMesh.castShadow = true;
  havzaTerrainMesh.receiveShadow = true;
  sinirasanRoot.add(havzaTerrainMesh);

  const havzaWallsGeo = buildStratifiedWallsGeometry({
    xs,
    ys,
    heights: havzaHeights,
    ringIndices,
    wallBedrock: havzaWallBedrock,
    blockBaseZ,
  });
  const { material: havzaWallsMat } = createStratifiedWallsMaterial({ blockBaseY: blockBaseZ, isMarine: false });
  const havzaWallsMesh = new THREE.Mesh(havzaWallsGeo, havzaWallsMat);
  havzaWallsMesh.name = 'Terrain_Sinirasan_Walls';
  havzaWallsMesh.castShadow = true;
  havzaWallsMesh.receiveShadow = true;
  sinirasanRoot.add(havzaWallsMesh);

  const basinOverlays = createBasinHydroOverlays({
    parentGroup: sinirasanRoot,
    meta,
    xs,
    ys,
    havzaHeights,
    havzaAuxBytes: havzaAuxU8,
    sampleHavzaTerrain,
    sunDir,
  });

  const feedbackRing = createFeedbackRing(scene);

  // ---------------------------------------------------------------------------
  // 2D. Reactive Dual-Mode Simulation State
  // ---------------------------------------------------------------------------
  let activeMode = 'mavi_vatan';
  let activePresetId = 'isometric';
  let targetCursorMode = false;

  let maritimeState = { territorialNm: 6.0 };
  let maritimeMetrics = evaluateMaritimeZones(meta, 6.0);

  let basinParams = {
    damPct: 45,
    irrigPct: 30,
    dripMode: false,
    climatePct: 100,
    kktcActive: true,
  };
  let waterBalance = evaluateWaterBalance(meta, basinParams);

  const layerVis = {
    icSular: true,
    karaSulari: true,
    bitisikBolge: true,
    kitaSahanligi: true,
    meb: true,
    oceanSurface: true,
    borderLine: true,
    kktcPipeline: true,
    irrigation: true,
    irrigationOverlay: true,
    flowArrows: true,
    labels: true,
  };

  function syncMaritimeVisuals() {
    maritimeMetrics = evaluateMaritimeZones(meta, maritimeState.territorialNm);
    mvOverlays.setTerritorialState(maritimeMetrics);
    mvTerrainUniforms.uShelfHighlight.value = layerVis.kitaSahanligi ? 1.0 : 0.0;
  }

  function syncBasinVisuals() {
    waterBalance = evaluateWaterBalance(meta, basinParams);
    basinOverlays.setBasinState(waterBalance);

    // Sync live agricultural plain vitality, Salma vs Damla look & downstream wetland hydration in terrain shader!
    const plainHyd = Math.max(0.05, Math.min(1.0, (waterBalance.agri_yield_pct - 22.0) / 72.0));
    const wetHyd = Math.max(0.0, Math.min(1.0, (waterBalance.wetland_health_pct - 12.0) / 84.0));
    havzaTerrainUniforms.uPlainHydration.value = plainHyd;
    havzaTerrainUniforms.uDripMode.value = waterBalance.drip_mode ? 1.0 : 0.0;
    havzaTerrainUniforms.uWetlandHealth.value = wetHyd;
  }

  function applyLayers(partial = {}) {
    Object.assign(layerVis, partial);
    if ('irrigationOverlay' in partial && !('irrigation' in partial)) {
      layerVis.irrigation = Boolean(partial.irrigationOverlay);
    } else if ('irrigation' in partial && !('irrigationOverlay' in partial)) {
      layerVis.irrigationOverlay = Boolean(partial.irrigation);
    }
    mvTerrainUniforms.uShelfHighlight.value = layerVis.kitaSahanligi ? 1.0 : 0.0;
    mvOverlays.setLayers(layerVis);
    basinOverlays.setLayers(layerVis);
  }

  syncMaritimeVisuals();
  syncBasinVisuals();
  applyLayers(layerVis);

  // ---------------------------------------------------------------------------
  // 2E. Smooth Cubic Camera Preset & Target Transitions (10 Heroic Minimal-HUD Presets)
  // ---------------------------------------------------------------------------
  let camAnim = null;

  // Tuned for the minimalist wide-open HUD (40px left icon-rail, compact 292px top-right card,
  // slim centered bottom control capsule) so the 3D diorama sits heroically framed at 1280x720 & 1440x900
  // with all 4 block corners clearly inside the viewport and dead-horizontal top-down charts.
  const HERO_CAMERA_PRESETS = {
    mavi_vatan: {
      isometric: { position: [15.0, -25.0, 16.8], target: [1.5, 0.3, -0.75], fov: 35 },
      shelf_cutaway: { position: [4.2, -19.0, 4.3], target: [2.4, -1.2, -0.85], fov: 35 },
      territorial_top: { position: [1.3, -0.9, 25.4], target: [1.3, -0.2, 0.0], fov: 36 },
      drilling_vessel: { position: [5.4, -6.2, 3.6], target: [0.65, 0.25, -0.1], fov: 33 },
      island_corridor: { position: [2.2, -9.2, 7.6], target: [-3.2, 1.4, 0.05], fov: 35 },
    },
    sinirasan: {
      isometric: { position: [15.2, -25.2, 17.2], target: [1.3, -0.1, -0.30], fov: 35 },
      dam_hes: { position: [-0.6, -6.8, 5.0], target: [-5.1, 1.0, 1.05], fov: 34 },
      border_downstream: { position: [11.6, -10.8, 7.4], target: [5.6, 1.0, 0.15], fov: 35 },
      kktc_pipeline: { position: [3.4, -15.6, 4.7], target: [2.85, -4.4, -0.35], fov: 34 },
      basin_top: { position: [1.3, -0.9, 25.8], target: [1.3, -0.3, 0.2], fov: 36 },
    },
  };

  function parseDurationSec(opts, defaultSec = 0.65) {
    if (!opts || typeof opts !== 'object') return defaultSec;
    if (Number.isFinite(opts.durationMs)) return Math.max(0, opts.durationMs / 1000.0);
    if (Number.isFinite(opts.duration)) return Math.max(0, opts.duration);
    return defaultSec;
  }

  function getPresetDef(mode, presetId) {
    const heroMode = HERO_CAMERA_PRESETS[mode] || HERO_CAMERA_PRESETS.mavi_vatan;
    if (heroMode[presetId]) return heroMode[presetId];
    const modePresets = meta.cameraPresets?.[mode] || meta.cameraPresets?.mavi_vatan || {};
    return modePresets[presetId] || heroMode.isometric;
  }

  function animateCameraTo(worldPos, worldTarget, targetFov = 38, durationSec = 0.65) {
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
    const def = getPresetDef(activeMode, presetId);
    const resolvedId = meta.cameraPresets?.[activeMode]?.[presetId] ? presetId : 'isometric';
    activePresetId = resolvedId;

    const toPos = geoToWorld(def.position[0], def.position[1], def.position[2]);
    const toTarget = geoToWorld(def.target[0], def.target[1], def.target[2]);
    const dur = parseDurationSec(opts, 0.65);
    animateCameraTo(toPos, toTarget, def.fov || 38, dur);
    onCameraChange?.(resolvedId);
  }

  function resetCamera(opts = {}) {
    setCameraPreset('isometric', opts);
  }

  function focusGeoPoint(gx, gy, gz, opts = {}) {
    const tgt = geoToWorld(gx, gy, gz);
    const curOff = camera.position.clone().sub(controls.target);
    const dist = Math.max(6.8, Math.min(11.5, curOff.length() * 0.58));
    if (curOff.lengthSq() < 0.01) curOff.set(6, 5, 7);
    curOff.normalize().multiplyScalar(dist);
    curOff.y = Math.max(curOff.y, 2.8);
    const toPos = tgt.clone().add(curOff);
    animateCameraTo(toPos, tgt, 35, parseDurationSec(opts, 0.65));
  }

  // Cancel camera glide when user manually drags OrbitControls
  controls.addEventListener('start', () => {
    camAnim = null;
  });

  // Snap to initial Mode 1 isometric preset cleanly
  setCameraPreset('isometric', { durationMs: 0 });

  // ---------------------------------------------------------------------------
  // 2F. Mode-Aware 3D-to-2D Hotspot Projection
  // ---------------------------------------------------------------------------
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

  function getProjectedHotspots() {
    const raw = meta.hotspots?.[activeMode] || [];
    const results = [];
    for (let i = 0; i < raw.length; i++) {
      const h = raw[i];
      let gx = h.pos[0];
      let gy = h.pos[1];
      let gz = h.pos[2];

      // Dynamically keep Kara Suları and Bitişik Bölge pins centered in their live zones!
      if (activeMode === 'mavi_vatan') {
        if (h.id === 'kara_sulari') {
          gx = 0.5 * (maritimeMetrics.xBaseline + maritimeMetrics.xTerritorial);
        } else if (h.id === 'bitisik_bolge') {
          gx = 0.5 * (maritimeMetrics.xTerritorial + maritimeMetrics.xContiguous);
        }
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
  // 2G. Pinpoint Dual-Mode 3D Raycasting (12 Canonical Feature IDs)
  // ---------------------------------------------------------------------------
  const raycaster = new THREE.Raycaster();
  const _ndc = new THREE.Vector2();

  function classifyMode1Hit(gx, gy, gz) {
    const [mLand, mCliff, mShelf, mSlope] = sampleMvMasks(gx, gy);
    const [aAbyss, aIcSular] = sampleMvAux(gx, gy);
    const xBase = maritimeMetrics.xBaseline;
    const xTerr = maritimeMetrics.xTerritorial;
    const xContig = maritimeMetrics.xContiguous;
    const xSlopeFoot = bounds.xSlopeFoot ?? 6.0;
    const xMeb = maritimeMetrics.xMeb;
    const isl = meta.maritime?.structures?.island_center || { x: -3.8, y: 2.6 };

    let featureId = 'meb';
    if (gx < xBase || aIcSular > 0.35) {
      featureId = 'ic_sular';
    } else if (gz >= 0.02) {
      // Coastal island sits in territorial sea; mainland coast belongs to ic_sular
      featureId = Math.hypot(gx - isl.x, gy - isl.y) < 1.35 ? 'kara_sulari' : 'ic_sular';
    } else if (gx >= xMeb) {
      featureId = 'acik_deniz';
    } else if (targetCursorMode && layerVis.kitaSahanligi && gx >= xBase && gx <= xSlopeFoot + 0.5) {
      // In Görev 1 target discovery mode, clicking anywhere along the glowing amber Kıta Sahanlığı shelf/slope registers accurately
      featureId = 'kita_sahanligi';
    } else if (gx < xTerr) {
      featureId = 'kara_sulari';
    } else if (gx < xContig && gy > 1.0 && layerVis.bitisikBolge) {
      featureId = 'bitisik_bolge';
    } else if (gx <= xSlopeFoot + 0.25 && (mShelf > 0.15 || mSlope > 0.15 || gx >= xContig)) {
      featureId = 'kita_sahanligi';
    } else if (gx < xMeb) {
      featureId = 'meb';
    }

    const elevM = mvZBuToMeters(meta, gz);
    return {
      featureId,
      elevationM: Math.round(elevM * 10) / 10,
      depthM: elevM < 0 ? Math.round(-elevM * 10) / 10 : 0,
      nauticalMiles: Math.round(xToNm(meta, gx) * 10) / 10,
      masks: {
        land: mLand,
        cliffRock: mCliff,
        shelf: mShelf,
        slope: mSlope,
        abyss: aAbyss,
        icSular: aIcSular,
      },
    };
  }

  function classifyMode2Hit(gx, gy, gz) {
    const [mSnow, mRock, mPlain, mWetland] = sampleHavzaMasks(gx, gy);
    const [aSeaBay, aKktc, aRiver] = sampleHavzaAux(gx, gy);
    const xDam = bounds.xDam ?? -5.4;
    const xBorder = bounds.xBorder ?? 2.8;

    let featureId = 'sulama_ovasi';
    if (layerVis.kktcPipeline && gy < -2.1 && (aSeaBay > 0.20 || aKktc > 0.20 || (gx > -3.4 && gx < 8.5))) {
      featureId = 'kktc_hatti';
    } else if (Math.abs(gx - xBorder) < 0.85 && gy > -2.5) {
      featureId = 'sinir_hatti';
    } else if (gx >= xBorder + 0.5 || mWetland > 0.22) {
      featureId = 'asagi_cigir';
    } else if (gx <= xDam + 1.1) {
      featureId = 'baraj_hes';
    } else {
      featureId = 'sulama_ovasi';
    }

    // Approximate realistic topographic meters for basin display
    const elevM = Math.round(gz * 750.0);
    return {
      featureId,
      elevationM: elevM,
      depthM: elevM < 0 ? -elevM : 0,
      nauticalMiles: 0,
      masks: {
        snow: mSnow,
        rock: mRock,
        plain: mPlain,
        wetland: mWetland,
        seaBay: aSeaBay,
        kktcLand: aKktc,
        riverChannel: aRiver,
      },
    };
  }

  function pickGeomorphicFeature(ndcX, ndcY) {
    _ndc.set(ndcX, ndcY);
    raycaster.setFromCamera(_ndc, camera);

    if (activeMode === 'mavi_vatan') {
      // 1. Check landmark pick proxies (Sondaj Gemisi)
      const proxyHits = raycaster.intersectObjects(mvOverlays.pickMeshes, false);
      if (proxyHits.length > 0) {
        const hit = proxyHits[0];
        const geo = worldToGeo(hit.point.x, hit.point.y, hit.point.z);
        const fId = hit.object.userData.pickFeatureId || 'sondaj_gemisi';
        const elevM = mvZBuToMeters(meta, sampleMvTerrain(geo.x, geo.y));
        return {
          hit: true,
          mode: activeMode,
          featureId: fId,
          x: geo.x,
          y: geo.y,
          z: geo.z,
          geo,
          elevationM: Math.round(elevM * 10) / 10,
          depthM: elevM < 0 ? Math.round(-elevM * 10) / 10 : 0,
          nauticalMiles: Math.round(xToNm(meta, geo.x) * 10) / 10,
          masks: {},
        };
      }

      // 2. Raycast directly onto bathymetry + coastal land DEM (through translucent ocean!)
      const terrainHits = raycaster.intersectObject(mvTerrainMesh, false);
      if (terrainHits.length > 0) {
        const pt = terrainHits[0].point;
        const geo = worldToGeo(pt.x, pt.y, pt.z);
        const info = classifyMode1Hit(geo.x, geo.y, geo.z);
        return {
          hit: true,
          mode: activeMode,
          x: geo.x,
          y: geo.y,
          z: geo.z,
          geo,
          ...info,
        };
      }
      return { hit: false, mode: activeMode, featureId: null };
    }

    // Mode 2 (sinirasan)
    const activeProxies = basinOverlays.pickMeshes.filter((m) => {
      const f = m.userData.pickFeatureId;
      if (f === 'kktc_hatti' && !layerVis.kktcPipeline) return false;
      if (f === 'sinir_hatti' && !layerVis.borderLine) return false;
      return true;
    });
    const proxyHits = raycaster.intersectObjects(activeProxies, false);
    if (proxyHits.length > 0) {
      const hit = proxyHits[0];
      const geo = worldToGeo(hit.point.x, hit.point.y, hit.point.z);
      const fId = hit.object.userData.pickFeatureId;
      const zSurf = sampleHavzaTerrain(geo.x, geo.y);
      return {
        hit: true,
        mode: activeMode,
        featureId: fId,
        x: geo.x,
        y: geo.y,
        z: fId === 'kktc_hatti' ? geo.z : zSurf,
        geo: { x: geo.x, y: geo.y, z: fId === 'kktc_hatti' ? geo.z : zSurf },
        elevationM: Math.round(zSurf * 750.0),
        depthM: zSurf < 0 ? Math.round(-zSurf * 750.0) : 0,
        masks: {},
      };
    }

    const terrainHits = raycaster.intersectObject(havzaTerrainMesh, false);
    if (terrainHits.length > 0) {
      const pt = terrainHits[0].point;
      const geo = worldToGeo(pt.x, pt.y, pt.z);
      const info = classifyMode2Hit(geo.x, geo.y, geo.z);
      return {
        hit: true,
        mode: activeMode,
        x: geo.x,
        y: geo.y,
        z: geo.z,
        geo,
        ...info,
      };
    }

    return { hit: false, mode: activeMode, featureId: null };
  }

  function pickAtClientPoint(clientX, clientY) {
    const rect = renderer.domElement.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return { hit: false, mode: activeMode, featureId: null };
    const ndcX = ((clientX - rect.left) / rect.width) * 2.0 - 1.0;
    const ndcY = -((clientY - rect.top) / rect.height) * 2.0 + 1.0;
    const res = pickGeomorphicFeature(ndcX, ndcY);

    // Update 3D hover target ring position when hovering in target cursor mode
    if (targetCursorMode && res.hit) {
      const wp = geoToWorld(res.x, res.y, res.z);
      mvTerrainUniforms.uHoverPos.value.copy(wp);
      havzaTerrainUniforms.uHoverPos.value.copy(wp);
      mvTerrainUniforms.uHoverActive.value = activeMode === 'mavi_vatan' ? 1.0 : 0.0;
      havzaTerrainUniforms.uHoverActive.value = activeMode === 'sinirasan' ? 1.0 : 0.0;
    } else {
      mvTerrainUniforms.uHoverActive.value = 0.0;
      havzaTerrainUniforms.uHoverActive.value = 0.0;
    }
    return res;
  }

  // ---------------------------------------------------------------------------
  // 2H. Resize Observer & Main Animation Loop
  // ---------------------------------------------------------------------------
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

    const dt = Math.min((now - lastTs) / 1000.0, 0.05);
    lastTs = now;
    elapsed += dt;
    frameCount += 1;

    // Smooth cubic camera transition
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

    // Clamp OrbitControls target gently inside scene bounds
    controls.target.x = Math.max(-11.5, Math.min(11.5, controls.target.x));
    controls.target.y = Math.max(-1.8, Math.min(3.5, controls.target.y));
    controls.target.z = Math.max(-7.5, Math.min(7.5, controls.target.z));
    controls.update();

    // Update active mode shaders & animations
    if (activeMode === 'mavi_vatan') {
      mvTerrainUniforms.uTime.value = elapsed;
      mvOverlays.update(elapsed, dt);
    } else {
      havzaTerrainUniforms.uTime.value = elapsed;
      basinOverlays.update(elapsed, dt);
    }
    feedbackRing.update(dt);

    renderer.render(scene, camera);

    // Push projected 3D hotspot screen coordinates smoothly (~30Hz or every frame during motion)
    if (onHotspotsUpdate && (now - lastHotspotPush > 30 || camAnim)) {
      lastHotspotPush = now;
      onHotspotsUpdate(getProjectedHotspots());
    }
    if (onFrame) {
      onFrame({ elapsed, dt, mode: activeMode, frameCount });
    }
  }

  rafId = requestAnimationFrame(tick);

  // ---------------------------------------------------------------------------
  // 2I. Public Dual-Mode Scene API (100% Matched to @web-ui Contract #91/#95)
  // ---------------------------------------------------------------------------
  const api = {
    setMode(nextMode, opts = {}) {
      const m = nextMode === 'sinirasan' ? 'sinirasan' : 'mavi_vatan';
      const changed = m !== activeMode;
      activeMode = m;
      maviVatanRoot.visible = m === 'mavi_vatan';
      sinirasanRoot.visible = m === 'sinirasan';

      if (m === 'mavi_vatan') syncMaritimeVisuals();
      else syncBasinVisuals();

      if (changed && !opts.keepCamera) {
        setCameraPreset(opts.presetId || 'isometric', opts);
      }
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return activeMode;
    },

    getMode() {
      return activeMode;
    },

    // Mode 1: Mavi Vatan controls
    setTerritorialNm(nm) {
      maritimeState.territorialNm = Math.max(3, Math.min(12, Number(nm) || 6));
      syncMaritimeVisuals();
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return maritimeMetrics;
    },

    setMaritimeParams({ territorialNm, layers } = {}) {
      if (territorialNm !== undefined) {
        maritimeState.territorialNm = Math.max(3, Math.min(12, Number(territorialNm) || 6));
      }
      if (layers) applyLayers(layers);
      syncMaritimeVisuals();
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return maritimeMetrics;
    },

    getMaritimeState() {
      return { ...maritimeState, ...maritimeMetrics };
    },

    getMaritimeMetrics() {
      return { ...maritimeMetrics };
    },

    // Mode 2: Sınıraşan Sular & KKTC controls
    setWaterParams(partial = {}) {
      basinParams = { ...basinParams, ...partial };
      if ('kktcActive' in partial) {
        layerVis.kktcPipeline = Boolean(partial.kktcActive);
      }
      syncBasinVisuals();
      basinOverlays.setLayers(layerVis);
      if (onHotspotsUpdate) onHotspotsUpdate(getProjectedHotspots());
      return waterBalance;
    },

    setBasinParams({ damPct, irrigPct, dripMode, climatePct, kktcActive, layers } = {}) {
      const upd = {};
      if (damPct !== undefined) upd.damPct = damPct;
      if (irrigPct !== undefined) upd.irrigPct = irrigPct;
      if (dripMode !== undefined) upd.dripMode = dripMode;
      if (climatePct !== undefined) upd.climatePct = climatePct;
      if (kktcActive !== undefined) upd.kktcActive = kktcActive;
      if (layers) applyLayers(layers);
      return api.setWaterParams(upd);
    },

    getBasinState() {
      return { ...basinParams, ...waterBalance };
    },

    getWaterBalance() {
      return { ...waterBalance };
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

    // Projection, Raycast Picking & Interactive Target Feedback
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
        mvTerrainUniforms.uHoverActive.value = 0.0;
        havzaTerrainUniforms.uHoverActive.value = 0.0;
      }
      renderer.domElement.style.cursor = targetCursorMode ? 'crosshair' : 'grab';
    },

    resize,

    getStats() {
      return {
        mode: activeMode,
        preset: activePresetId,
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
      mvOverlays.dispose();
      basinOverlays.dispose();
      feedbackRing.dispose();
      envRig.dispose();
      skyMesh.geometry.dispose();
      skyMesh.material.dispose();
      shadowPlane.geometry.dispose();
      shadowPlane.material.dispose();
      mvTopGeo.dispose();
      mvTerrainMat.dispose();
      mvWallsGeo.dispose();
      mvWallsMat.dispose();
      havzaTopGeo.dispose();
      havzaTerrainMat.dispose();
      havzaWallsGeo.dispose();
      havzaWallsMat.dispose();
      renderer.dispose();
    },
  };

  return api;
}

export const createMaviVatanScene = createDualWaterScene;
