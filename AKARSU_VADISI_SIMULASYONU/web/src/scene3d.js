/**
 * scene3d.js — Photorealistic Three.js WebGL Engine for the Interactive Fluvial Valley Simulation.
 *
 * Manages:
 *  - High-DPI ACES Filmic WebGLRenderer with PCFSoftShadowMap & procedural atmospheric sky PMREM
 *  - Grazing alpine cross-sunlight rig + hemisphere sky/earth fill + soft plinth contact shadow
 *  - 60 FPS zero-allocation interpolation across 33 DEM heightframes (225 x 161 terrain + 4 stratigraphic walls)
 *  - Exact non-uniform central-difference vertex normals & dynamic geomorphic masks
 *  - Constant-topology sloped active river (main + cutoff chute) & Stage-4 detached oxbow lake water meshes
 *  - Damped OrbitControls + smooth cubic-ease transitions across 5 Camera Presets
 *  - Pinpoint 3D terrain & water raycasting (`pickGeomorphicFeature` / `pickAtClientPoint`) for student tasks
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import {
  createAtmosphericEnvironment,
  createSkyBackdropMesh,
  createGroundShadowPlane,
  createTerrainMaterial,
  createBlockWallsMaterial,
  createWaterMaterial,
} from './shaders.js';
import { createOverlaysManager, geoToWorld, worldToGeo } from './overlays3d.js';

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function smoothstep(edge0, edge1, x) {
  const t = clamp((x - edge0) / Math.max(edge1 - edge0, 1e-6), 0, 1);
  return t * t * (3 - 2 * t);
}

/**
 * Binary search bracketing index + fraction inside a monotonically ascending coordinate array.
 */
function findGridBracket(arr, val) {
  const n = arr.length;
  if (val <= arr[0]) return { i0: 0, i1: 0, t: 0 };
  if (val >= arr[n - 1]) return { i0: n - 1, i1: n - 1, t: 0 };
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (arr[mid] <= val) lo = mid;
    else hi = mid;
  }
  const span = Math.max(arr[hi] - arr[lo], 1e-9);
  return { i0: lo, i1: hi, t: (val - arr[lo]) / span };
}

/**
 * Build a reusable constant-topology water ribbon mesh (`nu x nv` grid) with dynamic
 * 33-step interpolation, exact downstream world tangents (`aFlowDir`), and curvature shear data.
 */
function createWaterRibbonController(xyzdAll, uvStatic, nu, nv, material, name, opts = {}) {
  const endTuckDepth = opts.endTuckDepth || 0.0;
  const endTuckFrac = opts.endTuckFrac || 0.0;
  const nVerts = nu * nv;
  const positions = new Float32Array(nVerts * 3);
  const normals = new Float32Array(nVerts * 3);
  const flowDirs = new Float32Array(nVerts * 3);
  const waterData = new Float32Array(nVerts * 4);
  const uvs = new Float32Array(uvStatic); // [u_arc, v_bank]

  // Upward-facing (+Y) CCW quad topology:
  // Station i increases downstream (+T), cross j increases right->left bank (+gy = -wz)
  const indices = new Uint32Array((nu - 1) * (nv - 1) * 6);
  let ptr = 0;
  for (let i = 0; i < nu - 1; i++) {
    const row0 = i * nv;
    const row1 = (i + 1) * nv;
    for (let j = 0; j < nv - 1; j++) {
      const v00 = row0 + j;
      const v10 = row1 + j;
      const v11 = row1 + j + 1;
      const v01 = row0 + j + 1;
      indices[ptr++] = v00;
      indices[ptr++] = v10;
      indices[ptr++] = v11;
      indices[ptr++] = v00;
      indices[ptr++] = v11;
      indices[ptr++] = v01;
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geometry.setAttribute('aFlowDir', new THREE.BufferAttribute(flowDirs, 3));
  geometry.setAttribute('aWaterData', new THREE.BufferAttribute(waterData, 4));
  geometry.setIndex(new THREE.BufferAttribute(indices, 1));

  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = name;
  mesh.castShadow = false;
  mesh.receiveShadow = true;
  mesh.renderOrder = 2;

  const strideStep = nVerts * 4;
  const centerIdx = nv >> 1;
  const stationKappa = new Float32Array(nu);
  const stationTx = new Float32Array(nu);
  const stationTz = new Float32Array(nu);

  function update(k0, k1, frac, visible) {
    mesh.visible = visible;
    if (!visible) return;

    const off0 = k0 * strideStep;
    const off1 = k1 * strideStep;
    const oneMinus = 1.0 - frac;

    // 1. Interpolate world positions (gx, gz, -gy) and water depths
    const invNu = 1.0 / Math.max(nu - 1, 1);
    for (let v = 0; v < nVerts; v++) {
      const b0 = off0 + v * 4;
      const b1 = off1 + v * 4;
      const gx = xyzdAll[b0 + 0] * oneMinus + xyzdAll[b1 + 0] * frac;
      const gy = xyzdAll[b0 + 1] * oneMinus + xyzdAll[b1 + 1] * frac;
      let gz = xyzdAll[b0 + 2] * oneMinus + xyzdAll[b1 + 2] * frac;
      const dp = xyzdAll[b0 + 3] * oneMinus + xyzdAll[b1 + 3] * frac;

      if (endTuckDepth > 0.0 && endTuckFrac > 0.0) {
        const stNorm = Math.floor(v / nv) * invNu;
        const edgeDist = Math.min(stNorm, 1.0 - stNorm);
        if (edgeDist < endTuckFrac) {
          const tEdge = 1.0 - smoothstep(0.0, endTuckFrac, edgeDist);
          gz -= endTuckDepth * tEdge;
        }
      }

      const p3 = v * 3;
      positions[p3 + 0] = gx;
      positions[p3 + 1] = gz;
      positions[p3 + 2] = -gy;

      waterData[v * 4 + 0] = dp;
    }

    // 2. Compute smooth centerline downstream tangent & curvature along stations
    for (let i = 0; i < nu; i++) {
      const iPrev = i > 0 ? i - 1 : 0;
      const iNext = i < nu - 1 ? i + 1 : nu - 1;
      const pPrev = (iPrev * nv + centerIdx) * 3;
      const pNext = (iNext * nv + centerIdx) * 3;
      const dx = positions[pNext + 0] - positions[pPrev + 0];
      const dz = positions[pNext + 2] - positions[pPrev + 2];
      const len = Math.max(Math.hypot(dx, dz), 1e-6);
      stationTx[i] = dx / len;
      stationTz[i] = dz / len;
    }

    for (let i = 0; i < nu; i++) {
      const iPrev = i > 0 ? i - 1 : 0;
      const iNext = i < nu - 1 ? i + 1 : nu - 1;
      const pPrev = (iPrev * nv + centerIdx) * 3;
      const pNext = (iNext * nv + centerIdx) * 3;
      const ds = Math.max(
        Math.hypot(positions[pNext + 0] - positions[pPrev + 0], positions[pNext + 2] - positions[pPrev + 2]),
        1e-4
      );
      // Signed curvature in geomorphic XY (left turn = +kappa; remember wz = -gy)
      const th0 = Math.atan2(-stationTz[iPrev], stationTx[iPrev]);
      const th1 = Math.atan2(-stationTz[iNext], stationTx[iNext]);
      let dth = th1 - th0;
      while (dth > Math.PI) dth -= Math.PI * 2;
      while (dth < -Math.PI) dth += Math.PI * 2;
      stationKappa[i] = dth / ds;
    }

    // 3. Per-vertex flow tangent, upward surface normal, and outer cut-bank shear factor
    const invNv = 1.0 / Math.max(nv - 1, 1);
    for (let i = 0; i < nu; i++) {
      const iPrev = i > 0 ? i - 1 : 0;
      const iNext = i < nu - 1 ? i + 1 : nu - 1;
      const kp = stationKappa[i];
      const absK = Math.min(Math.abs(kp), 1.5);
      // Outer bank side in v in [-1..+1]: kappa > 0 (turning left/+gy) -> outer is right bank (v = -1)
      const outerSign = kp > 0 ? -1.0 : 1.0;

      for (let j = 0; j < nv; j++) {
        const v = i * nv + j;
        const pPrev = (iPrev * nv + j) * 3;
        const pNext = (iNext * nv + j) * 3;

        const tx = positions[pNext + 0] - positions[pPrev + 0];
        const ty = positions[pNext + 1] - positions[pPrev + 1];
        const tz = positions[pNext + 2] - positions[pPrev + 2];
        const tLen = Math.max(Math.hypot(tx, ty, tz), 1e-6);
        const ftx = tx / tLen;
        const fty = ty / tLen;
        const ftz = tz / tLen;

        const p3 = v * 3;
        flowDirs[p3 + 0] = ftx;
        flowDirs[p3 + 1] = fty;
        flowDirs[p3 + 2] = ftz;

        // Cross-bank tangent
        const jPrev = j > 0 ? j - 1 : 0;
        const jNext = j < nv - 1 ? j + 1 : nv - 1;
        const cPrev = (i * nv + jPrev) * 3;
        const cNext = (i * nv + jNext) * 3;
        const bx = positions[cNext + 0] - positions[cPrev + 0];
        const by = positions[cNext + 1] - positions[cPrev + 1];
        const bz = positions[cNext + 2] - positions[cPrev + 2];

        // Normal = T_downstream x T_left (+Y upward)
        let nx = fty * bz - ftz * by;
        let ny = ftz * bx - ftx * bz;
        let nz = ftx * by - fty * bx;
        const nLen = Math.hypot(nx, ny, nz);
        if (nLen > 1e-6 && ny > 0) {
          normals[p3 + 0] = nx / nLen;
          normals[p3 + 1] = ny / nLen;
          normals[p3 + 2] = nz / nLen;
        } else {
          normals[p3 + 0] = 0;
          normals[p3 + 1] = 1;
          normals[p3 + 2] = 0;
        }

        const latSigned = j * invNv * 2.0 - 1.0; // -1 right bank .. +1 left bank
        const outerAlign = clamp(latSigned * outerSign, 0, 1);
        const outerShear = clamp(Math.tanh(absK * 1.8) * outerAlign, 0, 1);

        const w4 = v * 4;
        waterData[w4 + 1] = absK;
        waterData[w4 + 2] = outerShear;
        waterData[w4 + 3] = 1.0;
      }
    }

    geometry.attributes.position.needsUpdate = true;
    geometry.attributes.normal.needsUpdate = true;
    geometry.attributes.aFlowDir.needsUpdate = true;
    geometry.attributes.aWaterData.needsUpdate = true;
    geometry.computeBoundingSphere();
  }

  function dispose() {
    geometry.dispose();
  }

  return { mesh, update, dispose };
}

/**
 * Create the interactive photorealistic 3D WebGL valley scene.
 *
 * Canonical signature (locked with app.js):
 *   createValleyScene(containerEl, { meta, buffer, onFrame, onHotspotsUpdate, onCameraChange })
 * Also supports positional fallback:
 *   createValleyScene(containerEl, meta, buffer, callbacks)
 */
export function createValleyScene(containerEl, arg2, arg3, arg4) {
  if (!containerEl) {
    throw new Error('createValleyScene: containerEl is required.');
  }

  let meta;
  let buffer;
  let callbacks = {};

  if (arg2 && arg2.meta && arg2.buffer) {
    meta = arg2.meta;
    buffer = arg2.buffer;
    callbacks = arg2;
  } else {
    meta = arg2;
    buffer = arg3;
    callbacks = arg4 || {};
  }

  const onFrame = typeof callbacks.onFrame === 'function' ? callbacks.onFrame : null;
  const onHotspotsUpdate =
    typeof callbacks.onHotspotsUpdate === 'function' ? callbacks.onHotspotsUpdate : null;
  const onCameraChange =
    typeof callbacks.onCameraChange === 'function' ? callbacks.onCameraChange : null;

  // ===========================================================================
  // 1. PARSE ZERO-COPY BINARY VIEWS FROM sim_data.bin
  // ===========================================================================
  const nx = meta.grid.nx;
  const ny = meta.grid.ny;
  const numSteps = meta.grid.numSteps;
  const nTop = nx * ny;
  const xs = Float64Array.from(meta.grid.xs);
  const ys = Float64Array.from(meta.grid.ys);
  const ringIndices = meta.grid.perimeterRingIndices;
  const ringLen = ringIndices.length;

  const blockBaseZ = meta.bounds.blockBaseZ ?? -1.8;
  const xMin = meta.bounds.xMin ?? -10.0;
  const xMax = meta.bounds.xMax ?? 10.0;
  const yMin = meta.bounds.yMin ?? -7.0;
  const yMax = meta.bounds.yMax ?? 7.0;
  const metersPerBU = meta.bounds.metersPerBU ?? 100.0;

  const bInfo = meta.buffers;
  const terrainZU16 = new Uint16Array(buffer, bInfo.terrain_z_u16.byteOffset, numSteps * nTop);
  const zMinVal = bInfo.terrain_z_u16.zMin;
  const zScale = (bInfo.terrain_z_u16.zMax - zMinVal) / 65535.0;

  const masksRgbaU8 = new Uint8Array(buffer, bInfo.masks_rgba_u8.byteOffset, numSteps * nTop * 4);
  const auxRgbaU8 = new Uint8Array(buffer, bInfo.aux_rgba_u8.byteOffset, numSteps * nTop * 4);
  const staticDemRgU8 = new Uint8Array(buffer, bInfo.static_dem_rg_u8.byteOffset, nTop * 2);
  const wallBedrockF32 = new Float32Array(buffer, bInfo.wall_bedrock_f32.byteOffset, numSteps * ringLen);

  const wMainNu = bInfo.water_main_xyzd_f32.nu;
  const wMainNv = bInfo.water_main_xyzd_f32.nv;
  const waterMainXyzd = new Float32Array(
    buffer,
    bInfo.water_main_xyzd_f32.byteOffset,
    numSteps * wMainNu * wMainNv * 4
  );
  const waterMainUv = new Float32Array(buffer, bInfo.water_main_uv_f32.byteOffset, wMainNu * wMainNv * 2);

  const wChuteNu = bInfo.water_chute_xyzd_f32.nu;
  const wChuteNv = bInfo.water_chute_xyzd_f32.nv;
  const waterChuteXyzd = new Float32Array(
    buffer,
    bInfo.water_chute_xyzd_f32.byteOffset,
    numSteps * wChuteNu * wChuteNv * 4
  );
  const waterChuteUv = new Float32Array(buffer, bInfo.water_chute_uv_f32.byteOffset, wChuteNu * wChuteNv * 2);

  const wOxNu = bInfo.water_oxbow_xyzd_f32.nu;
  const wOxNv = bInfo.water_oxbow_xyzd_f32.nv;
  const waterOxbowXyzd = new Float32Array(
    buffer,
    bInfo.water_oxbow_xyzd_f32.byteOffset,
    numSteps * wOxNu * wOxNv * 4
  );
  const waterOxbowUv = new Float32Array(buffer, bInfo.water_oxbow_uv_f32.byteOffset, wOxNu * wOxNv * 2);

  // ===========================================================================
  // 2. RENDERER, SCENE, ATMOSPHERE & GRAZING SUN LIGHTING RIG
  // ===========================================================================
  const initW = Math.max(containerEl.clientWidth || window.innerWidth, 1);
  const initH = Math.max(containerEl.clientHeight || window.innerHeight, 1);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
    alpha: false,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(initW, initH);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const canvas = renderer.domElement;
  canvas.style.display = 'block';
  canvas.style.width = '100%';
  canvas.style.height = '100%';
  canvas.style.outline = 'none';
  containerEl.innerHTML = '';
  containerEl.appendChild(canvas);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xdbe5ef);
  scene.fog = new THREE.FogExp2(0xdce6f0, 0.0038);

  // Raking alpine sunlight at ~35.4° elevation from (+X, +Y, -Z) (83° cross-angle to isometric cam!)
  // Sculptures crisp shadows across dendritic gullies & V-valley cliffs while warmly lighting
  // the +X stratigraphic alluvial cutaway face and shimmering across river meanders!
  const sunDir = new THREE.Vector3(0.68, 0.58, -0.45).normalize();

  const atmoEnv = createAtmosphericEnvironment(renderer, sunDir);
  scene.environment = atmoEnv.envMap;

  const skyBackdrop = createSkyBackdropMesh(sunDir);
  scene.add(skyBackdrop);

  const groundShadow = createGroundShadowPlane(blockBaseZ, xMax - xMin, yMax - yMin);
  scene.add(groundShadow);

  // Key Directional Sunlight
  const sunLight = new THREE.DirectionalLight(0xfff4e0, 2.65);
  sunLight.position.copy(sunDir).multiplyScalar(32);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  sunLight.shadow.camera.near = 8;
  sunLight.shadow.camera.far = 68;
  sunLight.shadow.camera.left = -15.5;
  sunLight.shadow.camera.right = 15.5;
  sunLight.shadow.camera.top = 14.0;
  sunLight.shadow.camera.bottom = -14.0;
  sunLight.shadow.bias = -0.00035;
  sunLight.shadow.normalBias = 0.026;
  sunLight.shadow.radius = 2.2;
  scene.add(sunLight);

  // Sky / Valley-Earth Bounce Hemisphere Fill
  const hemiLight = new THREE.HemisphereLight(0xcbe2fa, 0x6e6452, 0.82);
  scene.add(hemiLight);

  // Gentle Cool Fill from Front-Left so South (+Z) Stratigraphic Wall Strata Stay Crisp
  const fillLight = new THREE.DirectionalLight(0xd7e7fa, 0.44);
  fillLight.position.set(-15, 11, 20);
  scene.add(fillLight);

  // ===========================================================================
  // 3. CAMERA, ORBIT CONTROLS & 5 SMOOTH PRESET TRANSITIONS
  // ===========================================================================
  const defaultPreset = meta.cameraPresets?.isometric || {
    position: [16.8, -19.2, 13.8],
    target: [0.4, 0.2, 0.3],
    fov: 38,
  };

  const camera = new THREE.PerspectiveCamera(defaultPreset.fov || 38, initW / initH, 0.15, 320);
  geoToWorld(defaultPreset.position[0], defaultPreset.position[1], defaultPreset.position[2], camera.position);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.rotateSpeed = 0.78;
  controls.zoomSpeed = 0.92;
  controls.panSpeed = 0.75;
  controls.minDistance = 4.2;
  controls.maxDistance = 46.0;
  controls.minPolarAngle = 0.04;
  controls.maxPolarAngle = Math.PI * 0.482; // Keep camera cleanly above the cutaway plinth base
  geoToWorld(defaultPreset.target[0], defaultPreset.target[1], defaultPreset.target[2], controls.target);
  controls.update();

  let currentPreset = 'isometric';
  let camAnim = null;

  // Cancel automatic transition immediately when user interacts
  controls.addEventListener('start', () => {
    camAnim = null;
  });

  function startCameraTransition(targetPosW, targetLookW, targetFov, duration = 0.85, presetName = null) {
    if (presetName) currentPreset = presetName;
    if (duration <= 0.01) {
      camera.position.copy(targetPosW);
      controls.target.copy(targetLookW);
      if (typeof targetFov === 'number') {
        camera.fov = targetFov;
        camera.updateProjectionMatrix();
      }
      controls.update();
      camAnim = null;
      return;
    }
    camAnim = {
      elapsed: 0,
      duration,
      startPos: camera.position.clone(),
      endPos: targetPosW.clone(),
      startTarget: controls.target.clone(),
      endTarget: targetLookW.clone(),
      startFov: camera.fov,
      endFov: typeof targetFov === 'number' ? targetFov : camera.fov,
    };
  }

  function resolveDurationSec(opts, fallbackSec) {
    if (!opts) return fallbackSec;
    if (typeof opts.durationMs === 'number') return Math.max(0, opts.durationMs * 0.001);
    if (typeof opts.duration === 'number') return Math.max(0, opts.duration);
    return fallbackSec;
  }

  function setCameraPreset(presetId, opts = {}) {
    const preset = meta.cameraPresets?.[presetId];
    if (!preset) return;
    const endPos = geoToWorld(preset.position[0], preset.position[1], preset.position[2]);
    const endTarget = geoToWorld(preset.target[0], preset.target[1], preset.target[2]);
    startCameraTransition(endPos, endTarget, preset.fov || 38, resolveDurationSec(opts, 0.85), presetId);
    if (onCameraChange) onCameraChange({ preset: presetId });
  }

  function resetCamera(opts) {
    setCameraPreset('isometric', opts);
  }

  function focusGeoPoint(gx, gy, gz, opts = {}) {
    const distance = typeof opts.distance === 'number' ? opts.distance : 8.2;
    const durSec = resolveDurationSec(opts, 0.75);
    const lookW = geoToWorld(gx, gy, gz);
    const dir = camera.position.clone().sub(controls.target);
    if (dir.lengthSq() < 1e-4) dir.set(0.6, 0.55, 0.7);
    dir.normalize();
    // Ensure comfortable elevation viewing angle (~36 deg minimum pitch)
    if (dir.y < 0.45) {
      dir.y = 0.55;
      dir.normalize();
    }
    const endPos = lookW.clone().addScaledVector(dir, distance);
    startCameraTransition(endPos, lookW, 36, durSec, 'custom');
  }

  // ===========================================================================
  // 4. TERRAIN TOP MESH (225 x 161) + WATERTIGHT STRATIGRAPHIC CUTAWAY WALLS
  // ===========================================================================
  const terrainPos = new Float32Array(nTop * 3);
  const terrainNorm = new Float32Array(nTop * 3);
  const terrainMasks = new Float32Array(nTop * 4);
  const terrainExtra = new Float32Array(nTop * 4);
  const liveTerrainZ = new Float32Array(nTop);

  // Pre-populate constant X, Z world coords on top surface
  for (let iy = 0; iy < ny; iy++) {
    const wz = -ys[iy];
    const rowOff = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const idx = (rowOff + ix) * 3;
      terrainPos[idx + 0] = xs[ix];
      terrainPos[idx + 1] = 0;
      terrainPos[idx + 2] = wz;
    }
  }

  // Upward (+Y) CCW quad indices for top surface
  const terrainIndices = new Uint32Array((nx - 1) * (ny - 1) * 6);
  {
    let ptr = 0;
    for (let iy = 0; iy < ny - 1; iy++) {
      const r0 = iy * nx;
      const r1 = (iy + 1) * nx;
      for (let ix = 0; ix < nx - 1; ix++) {
        const v00 = r0 + ix;
        const v01 = r0 + ix + 1;
        const v11 = r1 + ix + 1;
        const v10 = r1 + ix;
        terrainIndices[ptr++] = v00;
        terrainIndices[ptr++] = v01;
        terrainIndices[ptr++] = v11;
        terrainIndices[ptr++] = v00;
        terrainIndices[ptr++] = v11;
        terrainIndices[ptr++] = v10;
      }
    }
  }

  const terrainGeo = new THREE.BufferGeometry();
  terrainGeo.setAttribute('position', new THREE.BufferAttribute(terrainPos, 3));
  terrainGeo.setAttribute('normal', new THREE.BufferAttribute(terrainNorm, 3));
  terrainGeo.setAttribute('aMasks', new THREE.BufferAttribute(terrainMasks, 4));
  terrainGeo.setAttribute('aExtra', new THREE.BufferAttribute(terrainExtra, 4));
  terrainGeo.setIndex(new THREE.BufferAttribute(terrainIndices, 1));

  const terrainMatPack = createTerrainMaterial({ blockBaseY: blockBaseZ, sunDir });
  const terrainMesh = new THREE.Mesh(terrainGeo, terrainMatPack.material);
  terrainMesh.name = 'Terrain_Block_Top';
  terrainMesh.castShadow = true;
  terrainMesh.receiveShadow = true;
  scene.add(terrainMesh);

  // --- Watertight 4 Vertical Stratigraphic Cutaway Walls + Closed Bottom Cap ---
  // Split perimeter ring cleanly into 4 separate flat-normal faces for razor-sharp 90 deg corners:
  //   South (iy=0,    p=0..nx-1)       -> normal (0, 0, +1)
  //   East  (ix=nx-1, p=nx-1..nx+ny-2) -> normal (+1, 0, 0)
  //   North (iy=ny-1, p=...)           -> normal (0, 0, -1)
  //   West  (ix=0,    p=...)           -> normal (-1, 0, 0)
  const sideDefs = [
    { startP: 0, count: nx, normal: [0, 0, 1] },
    { startP: nx - 1, count: ny, normal: [1, 0, 0] },
    { startP: nx - 1 + (ny - 1), count: nx, normal: [0, 0, -1] },
    { startP: 2 * (nx - 1) + (ny - 1), count: ny, normal: [-1, 0, 0] },
  ];

  let totalWallCols = 0;
  let totalWallQuads = 0;
  for (const s of sideDefs) {
    totalWallCols += s.count;
    totalWallQuads += s.count - 1;
  }

  // Each wall column has 2 verts (top, bottom), plus 4 verts for the closed bottom cap
  const nWallVerts = totalWallCols * 2 + 4;
  const wallPos = new Float32Array(nWallVerts * 3);
  const wallNorm = new Float32Array(nWallVerts * 3);
  const wallData = new Float32Array(nWallVerts * 3); // [bedrockY, topY, alluvThick]
  const wallIndices = new Uint32Array(totalWallQuads * 6 + 6);

  // Store mapping from each wall column -> (ringPosIndex, topGridVertexIndex)
  const wallColRingPos = new Int32Array(totalWallCols);
  const wallColTopVert = new Int32Array(totalWallCols);

  {
    let colCursor = 0;
    let idxCursor = 0;
    for (const s of sideDefs) {
      const baseCol = colCursor;
      for (let c = 0; c < s.count; c++) {
        const rp = (s.startP + c) % ringLen;
        const topVi = ringIndices[rp];
        wallColRingPos[colCursor] = rp;
        wallColTopVert[colCursor] = topVi;

        const wx = terrainPos[topVi * 3 + 0];
        const wz = terrainPos[topVi * 3 + 2];

        const vTop = colCursor * 2;
        const vBot = vTop + 1;

        wallPos[vTop * 3 + 0] = wx;
        wallPos[vTop * 3 + 1] = 0;
        wallPos[vTop * 3 + 2] = wz;

        wallPos[vBot * 3 + 0] = wx;
        wallPos[vBot * 3 + 1] = blockBaseZ;
        wallPos[vBot * 3 + 2] = wz;

        wallNorm[vTop * 3 + 0] = s.normal[0];
        wallNorm[vTop * 3 + 1] = s.normal[1];
        wallNorm[vTop * 3 + 2] = s.normal[2];
        wallNorm[vBot * 3 + 0] = s.normal[0];
        wallNorm[vBot * 3 + 1] = s.normal[1];
        wallNorm[vBot * 3 + 2] = s.normal[2];

        colCursor++;
      }

      // Outward CCW quads along this vertical wall face
      for (let c = 0; c < s.count - 1; c++) {
        const t0 = (baseCol + c) * 2;
        const b0 = t0 + 1;
        const t1 = (baseCol + c + 1) * 2;
        const b1 = t1 + 1;
        wallIndices[idxCursor++] = t0;
        wallIndices[idxCursor++] = b0;
        wallIndices[idxCursor++] = b1;
        wallIndices[idxCursor++] = t0;
        wallIndices[idxCursor++] = b1;
        wallIndices[idxCursor++] = t1;
      }
    }

    // Closed flat bottom cap at y = blockBaseZ (outward -Y normal)
    const capBase = totalWallCols * 2;
    const capPts = [
      [xMin, blockBaseZ, -yMin], // SW (+Z)
      [xMax, blockBaseZ, -yMin], // SE (+Z)
      [xMax, blockBaseZ, -yMax], // NE (-Z)
      [xMin, blockBaseZ, -yMax], // NW (-Z)
    ];
    for (let i = 0; i < 4; i++) {
      const vi = capBase + i;
      wallPos[vi * 3 + 0] = capPts[i][0];
      wallPos[vi * 3 + 1] = capPts[i][1];
      wallPos[vi * 3 + 2] = capPts[i][2];
      wallNorm[vi * 3 + 0] = 0;
      wallNorm[vi * 3 + 1] = -1;
      wallNorm[vi * 3 + 2] = 0;
      wallData[vi * 3 + 0] = blockBaseZ + 10.0;
      wallData[vi * 3 + 1] = blockBaseZ + 10.0;
      wallData[vi * 3 + 2] = 0.0;
    }
    wallIndices[idxCursor++] = capBase + 0;
    wallIndices[idxCursor++] = capBase + 3;
    wallIndices[idxCursor++] = capBase + 2;
    wallIndices[idxCursor++] = capBase + 0;
    wallIndices[idxCursor++] = capBase + 2;
    wallIndices[idxCursor++] = capBase + 1;
  }

  const wallsGeo = new THREE.BufferGeometry();
  wallsGeo.setAttribute('position', new THREE.BufferAttribute(wallPos, 3));
  wallsGeo.setAttribute('normal', new THREE.BufferAttribute(wallNorm, 3));
  wallsGeo.setAttribute('aWallData', new THREE.BufferAttribute(wallData, 3));
  wallsGeo.setIndex(new THREE.BufferAttribute(wallIndices, 1));

  const wallsMatPack = createBlockWallsMaterial({ blockBaseY: blockBaseZ });
  const wallsMesh = new THREE.Mesh(wallsGeo, wallsMatPack.material);
  wallsMesh.name = 'Terrain_Block_Walls';
  wallsMesh.castShadow = true;
  wallsMesh.receiveShadow = true;
  scene.add(wallsMesh);

  // ===========================================================================
  // 5. WATER MESHES (Active River Main + Cutoff Chute + Stage-4 Oxbow Lake)
  // ===========================================================================
  const riverMatPack = createWaterMaterial({ sunDir, isOxbow: false });
  const oxbowMatPack = createWaterMaterial({ sunDir, isOxbow: true });

  const riverMain = createWaterRibbonController(
    waterMainXyzd,
    waterMainUv,
    wMainNu,
    wMainNv,
    riverMatPack.material,
    'River_Water_Main'
  );
  const riverChute = createWaterRibbonController(
    waterChuteXyzd,
    waterChuteUv,
    wChuteNu,
    wChuteNv,
    riverMatPack.material,
    'River_Water_Chute',
    { endTuckDepth: 0.008, endTuckFrac: 0.10 }
  );
  const oxbowLake = createWaterRibbonController(
    waterOxbowXyzd,
    waterOxbowUv,
    wOxNu,
    wOxNv,
    oxbowMatPack.material,
    'Oxbow_Lake_Water',
    { endTuckDepth: 0.085, endTuckFrac: 0.11 }
  );

  scene.add(riverMain.mesh, riverChute.mesh, oxbowLake.mesh);

  // ===========================================================================
  // 6. FAST BILINEAR TERRAIN & MASK SAMPLER (Used by Overlays & Raycaster)
  // ===========================================================================
  let currentU = -1;
  let currentK0 = 0;
  let currentK1 = 0;
  let currentFrac = 0;
  let currentOxbowAlpha = 0;

  function sampleTerrainAtGeo(gx, gy) {
    const bx = findGridBracket(xs, clamp(gx, xMin, xMax));
    const by = findGridBracket(ys, clamp(gy, yMin, yMax));

    const v00 = by.i0 * nx + bx.i0;
    const v10 = by.i0 * nx + bx.i1;
    const v01 = by.i1 * nx + bx.i0;
    const v11 = by.i1 * nx + bx.i1;

    const w00 = (1 - bx.t) * (1 - by.t);
    const w10 = bx.t * (1 - by.t);
    const w01 = (1 - bx.t) * by.t;
    const w11 = bx.t * by.t;

    const z =
      liveTerrainZ[v00] * w00 +
      liveTerrainZ[v10] * w10 +
      liveTerrainZ[v01] * w01 +
      liveTerrainZ[v11] * w11;

    const nyVal =
      terrainNorm[v00 * 3 + 1] * w00 +
      terrainNorm[v10 * 3 + 1] * w10 +
      terrainNorm[v01 * 3 + 1] * w01 +
      terrainNorm[v11 * 3 + 1] * w11;
    const slopeDeg = (Math.acos(clamp(nyVal, 0, 1)) * 180) / Math.PI;

    const bilerp4 = (arr, ch) =>
      arr[v00 * 4 + ch] * w00 +
      arr[v10 * 4 + ch] * w10 +
      arr[v01 * 4 + ch] * w01 +
      arr[v11 * 4 + ch] * w11;

    const erosion = bilerp4(terrainMasks, 0);
    const deposition = bilerp4(terrainMasks, 1);
    const floodplain = bilerp4(terrainMasks, 2);
    const wetness = bilerp4(terrainMasks, 3);

    const rockHint = bilerp4(terrainExtra, 0);
    const oxbow = bilerp4(terrainExtra, 1);
    const plug = bilerp4(terrainExtra, 2);

    // Exact active channel mask from auxRgbaU8 channel 2
    const off0 = currentK0 * nTop * 4;
    const off1 = currentK1 * nTop * 4;
    const inv255 = 1.0 / 255.0;
    const oneM = 1.0 - currentFrac;
    const sampleAuxCh = (vi, ch) =>
      (auxRgbaU8[off0 + vi * 4 + ch] * oneM + auxRgbaU8[off1 + vi * 4 + ch] * currentFrac) * inv255;

    const channel =
      sampleAuxCh(v00, 2) * w00 +
      sampleAuxCh(v10, 2) * w10 +
      sampleAuxCh(v01, 2) * w01 +
      sampleAuxCh(v11, 2) * w11;

    const valleySlope = clamp(
      Math.max(smoothstep(16, 36, slopeDeg), rockHint * 0.9) * (1.0 - floodplain * 0.7),
      0,
      1
    );

    return {
      z,
      slopeDeg,
      masks: {
        erosion,
        deposition,
        floodplain,
        oxbow,
        channel,
        valleySlope,
        wetness,
        plug,
      },
    };
  }

  // ===========================================================================
  // 7. 3D OVERLAYS MANAGER (Flow, Erosion Arrows, A-A' Ribbon, Hotspots)
  // ===========================================================================
  const overlays = createOverlaysManager({
    scene,
    meta,
    sampleTerrainAtGeo,
  });

  // ===========================================================================
  // 8. 60 FPS TERRAIN, NORMALS, WALLS & WATER INTERPOLATION (`setU`)
  // ===========================================================================
  const invDx = new Float64Array(nx);
  for (let ix = 0; ix < nx; ix++) {
    const xL = xs[ix > 0 ? ix - 1 : 0];
    const xR = xs[ix < nx - 1 ? ix + 1 : nx - 1];
    invDx[ix] = 1.0 / Math.max(xR - xL, 1e-6);
  }
  const invDy = new Float64Array(ny);
  for (let iy = 0; iy < ny; iy++) {
    const yD = ys[iy > 0 ? iy - 1 : 0];
    const yU = ys[iy < ny - 1 ? iy + 1 : ny - 1];
    invDy[iy] = 1.0 / Math.max(yU - yD, 1e-6);
  }

  let targetHighlight = 0.0;
  let hotspotsDirty = true;

  function setU(uRaw) {
    const u = clamp(Number(uRaw) || 0, 0, 1);
    if (Math.abs(u - currentU) < 1e-6) return;
    currentU = u;

    const pos = u * (numSteps - 1);
    const k0 = Math.floor(pos);
    const k1 = Math.min(k0 + 1, numSteps - 1);
    const frac = pos - k0;
    const oneM = 1.0 - frac;

    currentK0 = k0;
    currentK1 = k1;
    currentFrac = frac;

    const zOff0 = k0 * nTop;
    const zOff1 = k1 * nTop;
    const mOff0 = k0 * nTop * 4;
    const mOff1 = k1 * nTop * 4;
    const inv255 = 1.0 / 255.0;
    const terraceRamp = smoothstep(0.14, 0.58, u);

    // 1. Update top terrain heights & dynamic masks/extras in a single cache-friendly pass
    for (let i = 0; i < nTop; i++) {
      const z0 = zMinVal + terrainZU16[zOff0 + i] * zScale;
      const z1 = zMinVal + terrainZU16[zOff1 + i] * zScale;
      const zVal = z0 * oneM + z1 * frac;
      liveTerrainZ[i] = zVal;
      terrainPos[i * 3 + 1] = zVal;

      const i4 = i * 4;
      const b0 = mOff0 + i4;
      const b1 = mOff1 + i4;

      terrainMasks[i4 + 0] = (masksRgbaU8[b0 + 0] * oneM + masksRgbaU8[b1 + 0] * frac) * inv255;
      terrainMasks[i4 + 1] = (masksRgbaU8[b0 + 1] * oneM + masksRgbaU8[b1 + 1] * frac) * inv255;
      terrainMasks[i4 + 2] = (masksRgbaU8[b0 + 2] * oneM + masksRgbaU8[b1 + 2] * frac) * inv255;
      terrainMasks[i4 + 3] = (masksRgbaU8[b0 + 3] * oneM + masksRgbaU8[b1 + 3] * frac) * inv255;

      const ox = (auxRgbaU8[b0 + 0] * oneM + auxRgbaU8[b1 + 0] * frac) * inv255;
      const pl = (auxRgbaU8[b0 + 1] * oneM + auxRgbaU8[b1 + 1] * frac) * inv255;
      const rk = (auxRgbaU8[b0 + 3] * oneM + auxRgbaU8[b1 + 3] * frac) * inv255;

      const s2 = i * 2;
      const gully = staticDemRgU8[s2 + 0] * inv255;
      const terrace = staticDemRgU8[s2 + 1] * inv255;

      terrainExtra[i4 + 0] = Math.min(1.0, Math.max(rk, gully * 0.62));
      terrainExtra[i4 + 1] = ox;
      terrainExtra[i4 + 2] = pl;
      terrainExtra[i4 + 3] = terrace * terraceRamp;
    }

    // 2. Exact analytical central-difference normals on non-uniform (xs, ys) grid
    // World normal N = (-dz/dx, +1, +dz/dgy) normalized
    for (let iy = 0; iy < ny; iy++) {
      const rCur = iy * nx;
      const rDown = (iy > 0 ? iy - 1 : 0) * nx;
      const rUp = (iy < ny - 1 ? iy + 1 : ny - 1) * nx;
      const idy = invDy[iy];

      for (let ix = 0; ix < nx; ix++) {
        const ixL = ix > 0 ? ix - 1 : 0;
        const ixR = ix < nx - 1 ? ix + 1 : nx - 1;
        const dzdx = (liveTerrainZ[rCur + ixR] - liveTerrainZ[rCur + ixL]) * invDx[ix];
        const dzdy = (liveTerrainZ[rUp + ix] - liveTerrainZ[rDown + ix]) * idy;

        const nxVal = -dzdx;
        const nyVal = 1.0;
        const nzVal = dzdy;
        const invLen = 1.0 / Math.sqrt(nxVal * nxVal + 1.0 + nzVal * nzVal);

        const p3 = (rCur + ix) * 3;
        terrainNorm[p3 + 0] = nxVal * invLen;
        terrainNorm[p3 + 1] = nyVal * invLen;
        terrainNorm[p3 + 2] = nzVal * invLen;
      }
    }

    terrainGeo.attributes.position.needsUpdate = true;
    terrainGeo.attributes.normal.needsUpdate = true;
    terrainGeo.attributes.aMasks.needsUpdate = true;
    terrainGeo.attributes.aExtra.needsUpdate = true;
    terrainGeo.computeBoundingBox();
    terrainGeo.computeBoundingSphere();

    // 3. Update watertight vertical stratigraphic cutaway walls + bedrock/alluvium interface
    const wbOff0 = k0 * ringLen;
    const wbOff1 = k1 * ringLen;
    for (let c = 0; c < totalWallCols; c++) {
      const rp = wallColRingPos[c];
      const topVi = wallColTopVert[c];
      const topY = liveTerrainZ[topVi];
      const bedY = wallBedrockF32[wbOff0 + rp] * oneM + wallBedrockF32[wbOff1 + rp] * frac;
      const alluvThick = Math.max(0.0, topY - bedY);

      const vTop = c * 2;
      const vBot = vTop + 1;

      wallPos[vTop * 3 + 1] = topY;

      wallData[vTop * 3 + 0] = bedY;
      wallData[vTop * 3 + 1] = topY;
      wallData[vTop * 3 + 2] = alluvThick;

      wallData[vBot * 3 + 0] = bedY;
      wallData[vBot * 3 + 1] = topY;
      wallData[vBot * 3 + 2] = alluvThick;
    }
    wallsGeo.attributes.position.needsUpdate = true;
    wallsGeo.attributes.aWallData.needsUpdate = true;
    wallsGeo.computeBoundingBox();
    wallsGeo.computeBoundingSphere();

    // 4. Update active river (main + cutoff chute) & Stage-4 detached oxbow lake water meshes
    const chuteA =
      (meta.water.chuteAlpha[k0] ?? 0) * oneM + (meta.water.chuteAlpha[k1] ?? 0) * frac;
    const oxbowA =
      (meta.water.oxbowAlpha[k0] ?? 0) * oneM + (meta.water.oxbowAlpha[k1] ?? 0) * frac;
    currentOxbowAlpha = oxbowA;

    riverMain.update(k0, k1, frac, true);
    riverChute.update(k0, k1, frac, chuteA > 0.008);
    oxbowLake.update(k0, k1, frac, oxbowA > 0.035);

    // 5. Sync shader uniforms & 3D overlays
    terrainMatPack.uniforms.uU.value = u;
    riverMatPack.uniforms.uU.value = u;
    oxbowMatPack.uniforms.uU.value = u;
    overlays.setU(u);
    hotspotsDirty = true;
  }

  // ===========================================================================
  // 9. LAYER CONTROLS, RAYCASTING & INTERACTIVE HOVER TARGET CURSOR
  // ===========================================================================
  function setLayerVisibility(partial = {}) {
    if (typeof partial.highlight === 'boolean') {
      targetHighlight = partial.highlight ? 1.0 : 0.0;
    }
    overlays.setLayerVisibility(partial);
    hotspotsDirty = true;
  }

  function getLayerVisibility() {
    return overlays.getLayerVisibility();
  }

  const raycaster = new THREE.Raycaster();
  const ndcVec = new THREE.Vector2();

  function classifyFeatureId(masks, hitMeshName) {
    if (hitMeshName === 'Terrain_Block_Walls') return 'block_wall';
    if (hitMeshName === 'Oxbow_Lake_Water' || (currentOxbowAlpha > 0.35 && masks.oxbow >= 0.28)) {
      return 'oxbow_lake';
    }
    if (masks.erosion >= 0.22) return 'cut_bank';
    if (masks.plug >= 0.28) return 'alluvium';
    if (masks.deposition >= 0.22) return 'point_bar';
    if (hitMeshName === 'River_Water_Main' || hitMeshName === 'River_Water_Chute' || masks.channel >= 0.42) {
      return 'active_channel';
    }
    if (masks.floodplain >= 0.35) return 'floodplain';
    if (masks.valleySlope >= 0.35) return 'v_valley_wall';
    return 'upland';
  }

  function pickGeomorphicFeature(ndcX, ndcY) {
    ndcVec.set(ndcX, ndcY);
    raycaster.setFromCamera(ndcVec, camera);

    const targets = [terrainMesh, riverMain.mesh, wallsMesh];
    if (riverChute.mesh.visible) targets.push(riverChute.mesh);
    if (oxbowLake.mesh.visible) targets.push(oxbowLake.mesh);

    const hits = raycaster.intersectObjects(targets, false);
    if (hits.length === 0) {
      return {
        hit: false,
        x: 0,
        y: 0,
        z: 0,
        gx: 0,
        gy: 0,
        gz: 0,
        elevationM: 0,
        slopeDeg: 0,
        masks: {
          erosion: 0,
          deposition: 0,
          floodplain: 0,
          oxbow: 0,
          channel: 0,
          valleySlope: 0,
          wetness: 0,
          plug: 0,
        },
        featureId: null,
      };
    }

    const hit = hits[0];
    const geoPt = worldToGeo(hit.point.x, hit.point.y, hit.point.z);
    const sampled = sampleTerrainAtGeo(geoPt.x, geoPt.y);
    const masks = { ...sampled.masks };

    if (hit.object.name === 'Oxbow_Lake_Water' && currentOxbowAlpha > 0.3) {
      masks.oxbow = Math.max(masks.oxbow, 0.96);
      masks.wetness = 1.0;
    } else if (hit.object.name === 'River_Water_Main' || hit.object.name === 'River_Water_Chute') {
      masks.channel = Math.max(masks.channel, 0.96);
      masks.wetness = 1.0;
    }

    const featureId = classifyFeatureId(masks, hit.object.name);

    return {
      hit: true,
      x: geoPt.x,
      y: geoPt.y,
      z: geoPt.z,
      gx: geoPt.x,
      gy: geoPt.y,
      gz: geoPt.z,
      elevationM: geoPt.z * metersPerBU,
      slopeDeg: sampled.slopeDeg,
      masks,
      featureId,
    };
  }

  function pickAtClientPoint(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      return pickGeomorphicFeature(2, 2);
    }
    const ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((clientY - rect.top) / rect.height) * 2 + 1;
    return pickGeomorphicFeature(ndcX, ndcY);
  }

  // Interactive 3D target hover ring for Görev Modu click tasks
  let targetCursorActive = false;

  function onPointerMove(ev) {
    if (!targetCursorActive) return;
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    ndcVec.set(
      ((ev.clientX - rect.left) / rect.width) * 2 - 1,
      -((ev.clientY - rect.top) / rect.height) * 2 + 1
    );
    raycaster.setFromCamera(ndcVec, camera);
    const targets = [terrainMesh, riverMain.mesh];
    if (riverChute.mesh.visible) targets.push(riverChute.mesh);
    if (oxbowLake.mesh.visible) targets.push(oxbowLake.mesh);
    const hits = raycaster.intersectObjects(targets, false);
    if (hits.length > 0) {
      terrainMatPack.uniforms.uHoverPos.value.copy(hits[0].point);
      terrainMatPack.uniforms.uHoverActive.value = 1.0;
    } else {
      terrainMatPack.uniforms.uHoverActive.value = 0.0;
    }
  }

  function onPointerLeave() {
    terrainMatPack.uniforms.uHoverActive.value = 0.0;
  }

  canvas.addEventListener('pointermove', onPointerMove, { passive: true });
  canvas.addEventListener('pointerleave', onPointerLeave, { passive: true });

  function setTargetCursorMode(active) {
    targetCursorActive = !!active;
    canvas.style.cursor = targetCursorActive ? 'crosshair' : 'grab';
    if (!targetCursorActive) {
      terrainMatPack.uniforms.uHoverActive.value = 0.0;
    }
  }

  // ===========================================================================
  // 10. RESIZE OBSERVER & MAIN 60 FPS ANIMATION LOOP
  // ===========================================================================
  let viewportW = initW;
  let viewportH = initH;

  function resize() {
    const w = Math.max(containerEl.clientWidth || 1, 1);
    const h = Math.max(containerEl.clientHeight || 1, 1);
    if (w === viewportW && h === viewportH) return;
    viewportW = w;
    viewportH = h;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    hotspotsDirty = true;
  }

  let resizeObserver = null;
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => resize());
    resizeObserver.observe(containerEl);
  }
  window.addEventListener('resize', resize);

  function projectGeoPoint(gx, gy, gz) {
    return overlays.projectGeoPoint(camera, viewportW, viewportH, gx, gy, gz);
  }

  function getProjectedHotspots() {
    return overlays.getProjectedHotspots(camera, viewportW, viewportH);
  }

  // Initialize to u = 0.0 immediately so first rendered frame is complete
  setU(0.0);

  let rafId = 0;
  let disposed = false;
  let lastNow = performance.now();
  let animTime = 0;
  const prevCamPos = new THREE.Vector3(Infinity, Infinity, Infinity);
  const prevCamQuat = new THREE.Quaternion();

  function tick(now) {
    if (disposed) return;
    rafId = requestAnimationFrame(tick);

    const dt = Math.min(Math.max((now - lastNow) * 0.001, 0), 0.1);
    lastNow = now;
    animTime += dt;

    // Smooth camera preset transition
    if (camAnim) {
      camAnim.elapsed += dt;
      const t = clamp(camAnim.elapsed / camAnim.duration, 0, 1);
      const e = easeInOutCubic(t);
      camera.position.lerpVectors(camAnim.startPos, camAnim.endPos, e);
      controls.target.lerpVectors(camAnim.startTarget, camAnim.endTarget, e);
      const nextFov = camAnim.startFov + (camAnim.endFov - camAnim.startFov) * e;
      if (Math.abs(nextFov - camera.fov) > 0.01) {
        camera.fov = nextFov;
        camera.updateProjectionMatrix();
      }
      if (t >= 1) camAnim = null;
    }

    controls.update();

    // Softly clamp OrbitControls pan target so user never loses the block diagram
    controls.target.x = clamp(controls.target.x, xMin * 0.9, xMax * 0.9);
    controls.target.y = clamp(controls.target.y, -1.0, 4.2);
    controls.target.z = clamp(controls.target.z, -yMax * 0.9, yMax * 0.9);

    // Smooth Educational Highlight shader transition (0 <-> 1)
    const curHl = terrainMatPack.uniforms.uHighlight.value;
    if (Math.abs(curHl - targetHighlight) > 0.001) {
      const step = Math.min(1.0, dt * 5.2);
      terrainMatPack.uniforms.uHighlight.value = curHl + (targetHighlight - curHl) * step;
    } else if (curHl !== targetHighlight) {
      terrainMatPack.uniforms.uHighlight.value = targetHighlight;
    }

    // Advance water flow ripples, terrain hover pulse, and 3D overlays
    terrainMatPack.uniforms.uTime.value = animTime;
    riverMatPack.uniforms.uTime.value = animTime;
    oxbowMatPack.uniforms.uTime.value = animTime;
    overlays.update(dt);

    renderer.render(scene, camera);

    // Push live projected hotspot coordinates whenever camera or u moves
    const camMoved =
      prevCamPos.distanceToSquared(camera.position) > 1e-7 ||
      1.0 - Math.abs(prevCamQuat.dot(camera.quaternion)) > 1e-8;

    if (camMoved || hotspotsDirty) {
      prevCamPos.copy(camera.position);
      prevCamQuat.copy(camera.quaternion);
      hotspotsDirty = false;
      if (onHotspotsUpdate) {
        onHotspotsUpdate(overlays.getProjectedHotspots(camera, viewportW, viewportH));
      }
    }

    if (onFrame) {
      onFrame({
        u: currentU,
        dt,
        time: animTime,
        preset: currentPreset,
        camMoved,
      });
    }
  }

  rafId = requestAnimationFrame(tick);

  function getStats() {
    return {
      u: currentU,
      preset: currentPreset,
      layers: overlays.getLayerVisibility(),
      drawCalls: renderer.info.render.calls,
      triangles: renderer.info.render.triangles,
      viewport: { width: viewportW, height: viewportH },
    };
  }

  function dispose() {
    disposed = true;
    cancelAnimationFrame(rafId);
    window.removeEventListener('resize', resize);
    if (resizeObserver) resizeObserver.disconnect();
    canvas.removeEventListener('pointermove', onPointerMove);
    canvas.removeEventListener('pointerleave', onPointerLeave);

    controls.dispose();
    overlays.dispose();
    riverMain.dispose();
    riverChute.dispose();
    oxbowLake.dispose();
    terrainGeo.dispose();
    terrainMatPack.material.dispose();
    wallsGeo.dispose();
    wallsMatPack.material.dispose();
    riverMatPack.material.dispose();
    oxbowMatPack.material.dispose();
    skyBackdrop.geometry.dispose();
    skyBackdrop.material.dispose();
    groundShadow.geometry.dispose();
    groundShadow.material.dispose();
    atmoEnv.dispose();
    renderer.dispose();
    if (canvas.parentElement === containerEl) {
      containerEl.removeChild(canvas);
    }
  }

  return {
    setU,
    getU: () => currentU,
    setCameraPreset,
    resetCamera,
    focusGeoPoint,
    setLayerVisibility,
    getLayerVisibility,
    setHighlightMode: (enabled) => setLayerVisibility({ highlight: !!enabled }),
    projectGeoPoint,
    getProjectedHotspots,
    pickGeomorphicFeature,
    pickAtClientPoint,
    showFeedbackRing: overlays.showFeedbackRing,
    setTargetCursorMode,
    resize,
    getStats,
    dispose,
  };
}
