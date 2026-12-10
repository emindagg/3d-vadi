/**
 * scene3d.js — Photorealistic Three.js WebGL Engine for the Tectonic Bowl Valley
 * Industrial Air Pollution & Thermal Inversion Trap Simulation (COĞ.11.5.5).
 *
 * Manages:
 *  - High-DPI ACES Filmic WebGLRenderer with PCFSoftShadowMap & dual diurnal PMREM sky environments
 *  - Dynamic diurnal sun/sky/fog/window-glow rig (Bright Noon -> Golden Dusk -> Winter Dawn -> Clearing Morning)
 *  - Photorealistic 225x161 alpine tectonic bowl DEM (snow peaks, craggy cliffs, conifer slopes, basin floor)
 *    + watertight flat-normal stratigraphic cutaway walls down to Z = -1.6 BU
 *  - Detailed grounded Industrial Zone (4 red-white aviation-striped smokestacks, 2 hyperbolic cooling towers,
 *    6 sawtooth factory halls, 4 brushed steel silos) + Urban Residential City (43 instanced blocks with dynamic
 *    glowing evening/dawn apartment windows, 7 asphalt streets, 23 conifer buffer-park trees)
 *  - Real-time 60 FPS volumetric smoke plumes, basin smog blanket, translucent thermal inversion cap,
 *    animated katabatic downslope cold-air arrows, and eastern saddle dispersion wind arrows
 *  - Smooth damped OrbitControls + 5 Camera Presets (`isometric`, `industry`, `inversion_side`, `top`, `city`)
 *  - Pinpoint 3D raycasting (`pickGeomorphicFeature` / `pickAtClientPoint`) for all COĞ.11.5.5 tasks
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import {
  createDiurnalEnvironments,
  createDiurnalSkyBackdrop,
  createGroundShadowPlane,
  createBasinTerrainMaterial,
  createBasinWallsMaterial,
  createUrbanBuildingMaterial,
  createChimneyMaterial,
} from './shaders.js';
import {
  createAtmosphereSystem,
  evaluateAtmosphere,
  geoToWorld,
  worldToGeo,
} from './atmosphere3d.js';

export { evaluateAtmosphere };

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function smootherstep(edge0, edge1, x) {
  if (edge1 === edge0) return x < edge0 ? 0 : 1;
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * t * (t * (t * 6 - 15) + 10);
}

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
 * Build a smooth hyperbolic cooling tower geometry with base at Y = 0 and top at Y = height.
 */
function buildCoolingTowerGeometry(rBase, rWaist, rTop, height) {
  const pts = [];
  const nSeg = 18;
  for (let i = 0; i <= nSeg; i++) {
    const t = i / nSeg;
    const y = t * height;
    // Hyperbolic neck waist at ~72% height
    const waistT = 0.72;
    let r;
    if (t <= waistT) {
      const s = t / waistT;
      r = rWaist + (rBase - rWaist) * Math.pow(1 - s, 1.85);
    } else {
      const s = (t - waistT) / (1 - waistT);
      r = rWaist + (rTop - rWaist) * Math.pow(s, 1.55);
    }
    pts.push(new THREE.Vector2(r, y));
  }
  // Inner rim lip for realistic hollow hyperbolic crown
  pts.push(new THREE.Vector2(rTop * 0.88, height));
  pts.push(new THREE.Vector2(rTop * 0.85, height * 0.84));
  const geo = new THREE.LatheGeometry(pts, 28);
  geo.computeVertexNormals();
  return geo;
}

/**
 * Build a sawtooth-roof industrial factory hall geometry centered on XZ, grounded at Y = 0.
 */
function buildFactoryHallGeometry(w, d, h, bays = 3) {
  const group = new THREE.Group();
  const baseH = h * 0.78;
  const roofH = h * 0.28;

  const bodyGeo = new THREE.BoxGeometry(w, baseH, d);
  bodyGeo.translate(0, baseH * 0.5, 0);

  // Sawtooth shed roof prisms along X
  const bayW = w / Math.max(bays, 1);
  const shape = new THREE.Shape();
  shape.moveTo(-w * 0.5, baseH);
  for (let i = 0; i < bays; i++) {
    const x0 = -w * 0.5 + i * bayW;
    const xPeak = x0 + bayW * 0.28;
    const x1 = x0 + bayW;
    shape.lineTo(xPeak, baseH + roofH);
    shape.lineTo(x1, baseH);
  }
  shape.lineTo(-w * 0.5, baseH);

  const roofGeo = new THREE.ExtrudeGeometry(shape, {
    depth: d,
    bevelEnabled: false,
    steps: 1,
  });
  roofGeo.translate(0, 0, -d * 0.5);
  roofGeo.computeVertexNormals();

  return { bodyGeo, roofGeo, group };
}

/**
 * Build the grounded Industrial Zone & Urban Residential City inside separate raycastable groups.
 */
function buildUrbanAndIndustrialComplex(scene, meta) {
  const industrialGroup = new THREE.Group();
  industrialGroup.name = 'COL_Industrial';
  scene.add(industrialGroup);

  const urbanGroup = new THREE.Group();
  urbanGroup.name = 'COL_Urban';
  scene.add(urbanGroup);

  const disposables = [];

  // --- Shared PBR Materials ---
  const chimneyPack = createChimneyMaterial();
  const urbanBldgPack = createUrbanBuildingMaterial();
  disposables.push(chimneyPack.material, urbanBldgPack.material);

  const factoryWallMat = new THREE.MeshStandardMaterial({
    color: 0x8b9096,
    roughness: 0.82,
    metalness: 0.08,
  });
  const factoryRoofMat = new THREE.MeshStandardMaterial({
    color: 0x4b5563,
    roughness: 0.72,
    metalness: 0.22,
  });
  const coolingTowerMat = new THREE.MeshStandardMaterial({
    color: 0xa2a7ad,
    roughness: 0.84,
    metalness: 0.04,
  });
  const siloSteelMat = new THREE.MeshStandardMaterial({
    color: 0xb5bcc4,
    roughness: 0.36,
    metalness: 0.68,
  });
  const flueDarkMat = new THREE.MeshStandardMaterial({
    color: 0x17191c,
    roughness: 0.92,
  });
  const roadMat = new THREE.MeshStandardMaterial({
    color: 0x333942,
    roughness: 0.86,
    metalness: 0.02,
  });
  const roadStripeMat = new THREE.MeshStandardMaterial({
    color: 0xd6cfc2,
    roughness: 0.75,
    emissive: 0x5c4724,
    emissiveIntensity: 0.0,
  });
  const streetLampMat = new THREE.MeshStandardMaterial({
    color: 0xffd591,
    emissive: 0xffa73b,
    emissiveIntensity: 0.0,
    roughness: 0.3,
  });
  const trunkMat = new THREE.MeshStandardMaterial({
    color: 0x4b382a,
    roughness: 0.92,
  });
  const pineMat = new THREE.MeshStandardMaterial({
    color: 0x2d4e29,
    roughness: 0.88,
  });
  disposables.push(
    factoryWallMat,
    factoryRoofMat,
    coolingTowerMat,
    siloSteelMat,
    flueDarkMat,
    roadMat,
    roadStripeMat,
    streetLampMat,
    trunkMat,
    pineMat
  );

  // =========================================================================
  // 1. INDUSTRIAL ZONE (4 Smokestacks, 2 Cooling Towers, 6 Factory Halls, 4 Silos)
  // =========================================================================
  const ind = meta.industrial || {};

  // 4 Tall Aviation-Striped Smokestacks (tapered CylinderGeometry normalized Y in [0, 1])
  for (const st of ind.smokestacks || []) {
    const cylGeo = new THREE.CylinderGeometry(st.r_top, st.r_base, 1.0, 20, 1, false);
    cylGeo.translate(0, 0.5, 0);
    disposables.push(cylGeo);

    const mesh = new THREE.Mesh(cylGeo, chimneyPack.material);
    mesh.position.set(st.x, st.z - 0.015, -st.y);
    mesh.scale.set(1.0, st.height + 0.015, 1.0);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.userData.featureId = 'industrial_stacks';
    industrialGroup.add(mesh);

    // Dark recessed flue cap at stack mouth
    const flueGeo = new THREE.CylinderGeometry(st.r_top * 0.76, st.r_top * 0.76, 0.012, 16);
    disposables.push(flueGeo);
    const flue = new THREE.Mesh(flueGeo, flueDarkMat);
    flue.position.set(st.x, st.z + st.height + 0.002, -st.y);
    flue.userData.featureId = 'industrial_stacks';
    industrialGroup.add(flue);
  }

  // 2 Hyperbolic Cooling Towers
  for (const tw of ind.cooling_towers || []) {
    const ctGeo = buildCoolingTowerGeometry(tw.r_base, tw.r_waist, tw.r_top, tw.height);
    disposables.push(ctGeo);
    const mesh = new THREE.Mesh(ctGeo, coolingTowerMat);
    mesh.position.set(tw.x, tw.z - 0.012, -tw.y);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.userData.featureId = 'industrial_stacks';
    industrialGroup.add(mesh);
  }

  // 6 Sawtooth Industrial Factory Halls
  for (const h of ind.factory_halls || []) {
    const { bodyGeo, roofGeo } = buildFactoryHallGeometry(h.w, h.d, h.h, h.bays || 3);
    disposables.push(bodyGeo, roofGeo);
    const body = new THREE.Mesh(bodyGeo, factoryWallMat);
    const roof = new THREE.Mesh(roofGeo, factoryRoofMat);
    body.position.set(h.x, h.z - 0.012, -h.y);
    roof.position.set(h.x, h.z - 0.012, -h.y);
    body.castShadow = true;
    body.receiveShadow = true;
    roof.castShadow = true;
    roof.receiveShadow = true;
    body.userData.featureId = 'industrial_stacks';
    roof.userData.featureId = 'industrial_stacks';
    industrialGroup.add(body, roof);
  }

  // 4 Brushed Metallic Storage Silos
  for (const sl of ind.silos || []) {
    const sGeo = new THREE.CylinderGeometry(sl.radius, sl.radius, sl.height, 18);
    sGeo.translate(0, sl.height * 0.5, 0);
    const domeGeo = new THREE.SphereGeometry(sl.radius, 16, 8, 0, Math.PI * 2, 0, Math.PI * 0.5);
    domeGeo.translate(0, sl.height, 0);
    disposables.push(sGeo, domeGeo);

    const body = new THREE.Mesh(sGeo, siloSteelMat);
    const dome = new THREE.Mesh(domeGeo, siloSteelMat);
    body.position.set(sl.x, sl.z - 0.01, -sl.y);
    dome.position.set(sl.x, sl.z - 0.01, -sl.y);
    body.castShadow = true;
    body.receiveShadow = true;
    body.userData.featureId = 'industrial_stacks';
    dome.userData.featureId = 'industrial_stacks';
    industrialGroup.add(body, dome);
  }

  // Invisible plume column raycast proxy above the 4 smokestacks (for Stage 1 "rising_plume" picking)
  const plumeHitGeo = new THREE.CylinderGeometry(0.95, 0.72, 2.5, 16);
  plumeHitGeo.translate(0, 1.25, 0);
  const plumeHitMat = new THREE.MeshBasicMaterial({ visible: false });
  disposables.push(plumeHitGeo, plumeHitMat);
  const plumeHitMesh = new THREE.Mesh(plumeHitGeo, plumeHitMat);
  plumeHitMesh.name = 'Rising_Plume_Hit';
  plumeHitMesh.position.set(-1.65, 0.88, -0.05);
  plumeHitMesh.userData.featureId = 'rising_plume';
  scene.add(plumeHitMesh);

  // =========================================================================
  // 2. URBAN RESIDENTIAL CITY (Roads, 43 Instanced Mid-Rise Blocks, Park Trees)
  // =========================================================================
  const urb = meta.urban || {};

  // Clean asphalt road strips grounded slightly above basin floor
  for (const rd of urb.roads || []) {
    const rGeo = new THREE.BoxGeometry(rd.w, 0.014, rd.d);
    disposables.push(rGeo);
    const rMesh = new THREE.Mesh(rGeo, roadMat);
    rMesh.position.set(rd.x, rd.z, -rd.y);
    rMesh.receiveShadow = true;
    rMesh.userData.featureId = rd.x < -0.5 ? 'industrial_stacks' : 'urban_city';
    urbanGroup.add(rMesh);

    if (rd.name === 'main_avenue') {
      const sGeo = new THREE.BoxGeometry(rd.w * 0.96, 0.016, 0.018);
      disposables.push(sGeo);
      const stripe = new THREE.Mesh(sGeo, roadStripeMat);
      stripe.position.set(rd.x, rd.z + 0.001, -rd.y);
      urbanGroup.add(stripe);

      // Subtle warm glowing boulevard lamp orbs along main_avenue during dusk/dawn
      const lampGeo = new THREE.SphereGeometry(0.022, 8, 6);
      disposables.push(lampGeo);
      const nLamps = 16;
      const lampInst = new THREE.InstancedMesh(lampGeo, streetLampMat, nLamps * 2);
      const mat4 = new THREE.Matrix4();
      let li = 0;
      for (let i = 0; i < nLamps; i++) {
        const lx = rd.x - rd.w * 0.45 + (i / (nLamps - 1)) * (rd.w * 0.9);
        for (const side of [-1, 1]) {
          mat4.makeTranslation(lx, rd.z + 0.065, -(rd.y + side * 0.12));
          lampInst.setMatrixAt(li++, mat4);
        }
      }
      lampInst.instanceMatrix.needsUpdate = true;
      urbanGroup.add(lampInst);
    }
  }

  // 43 Instanced Varied Mid-Rise Urban Residential Blocks with Glowing Dusk/Dawn Windows
  const buildings = urb.buildings || [];
  if (buildings.length > 0) {
    const unitBox = new THREE.BoxGeometry(1.0, 1.0, 1.0);
    disposables.push(unitBox);
    const bldgInst = new THREE.InstancedMesh(unitBox, urbanBldgPack.material, buildings.length);
    bldgInst.name = 'Urban_Buildings_Instanced';
    bldgInst.castShadow = true;
    bldgInst.receiveShadow = true;
    bldgInst.userData.featureId = 'urban_city';

    const palette = [
      new THREE.Color(0xcbd1d8), // architectural cool plaster
      new THREE.Color(0xd5cab8), // warm limestone beige
      new THREE.Color(0xc2b6a8), // muted sandstone
      new THREE.Color(0xb8c0c8), // modern slate grey
      new THREE.Color(0xd2c0b0), // soft warm terracotta plaster
    ];

    const m4 = new THREE.Matrix4();
    const pos = new THREE.Vector3();
    const quat = new THREE.Quaternion();
    const scl = new THREE.Vector3();
    const euler = new THREE.Euler();

    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      const hEmbed = b.h + 0.015;
      pos.set(b.x, b.z - 0.015 + hEmbed * 0.5, -b.y);
      euler.set(0, b.rot_z || 0, 0);
      quat.setFromEuler(euler);
      scl.set(b.w, hEmbed, b.d);
      m4.compose(pos, quat, scl);
      bldgInst.setMatrixAt(i, m4);

      const cIdx = (b.id + (b.style || 0) * 2) % palette.length;
      bldgInst.setColorAt(i, palette[cIdx]);
    }
    bldgInst.instanceMatrix.needsUpdate = true;
    if (bldgInst.instanceColor) bldgInst.instanceColor.needsUpdate = true;
    urbanGroup.add(bldgInst);
  }

  // 23 Evergreen Buffer-Park Conifer Trees separating Industry & City
  const trees = urb.trees || [];
  if (trees.length > 0) {
    const trunkGeo = new THREE.CylinderGeometry(0.11, 0.16, 0.42, 7);
    trunkGeo.translate(0, 0.21, 0);
    const crownGeo = new THREE.ConeGeometry(0.52, 1.35, 9);
    crownGeo.translate(0, 0.96, 0);
    disposables.push(trunkGeo, crownGeo);

    const trunkInst = new THREE.InstancedMesh(trunkGeo, trunkMat, trees.length);
    const crownInst = new THREE.InstancedMesh(crownGeo, pineMat, trees.length);
    crownInst.castShadow = true;
    crownInst.receiveShadow = true;

    const m4 = new THREE.Matrix4();
    const pos = new THREE.Vector3();
    const quat = new THREE.Quaternion();
    const scl = new THREE.Vector3();
    const cTmp = new THREE.Color();

    for (let i = 0; i < trees.length; i++) {
      const tr = trees[i];
      const sc = tr.scale * 1.45;
      pos.set(tr.x, tr.z - 0.01, -tr.y);
      scl.set(sc, sc, sc);
      m4.compose(pos, quat, scl);
      trunkInst.setMatrixAt(i, m4);
      crownInst.setMatrixAt(i, m4);
      cTmp.setHSL(0.31 + (i % 5) * 0.012, 0.34, 0.20 + (i % 4) * 0.03);
      crownInst.setColorAt(i, cTmp);
    }
    trunkInst.instanceMatrix.needsUpdate = true;
    crownInst.instanceMatrix.needsUpdate = true;
    if (crownInst.instanceColor) crownInst.instanceColor.needsUpdate = true;
    urbanGroup.add(trunkInst, crownInst);
  }

  function setNightGlow(glowVal) {
    const g = clamp(glowVal, 0, 1);
    urbanBldgPack.uniforms.uNightGlow.value = g;
    chimneyPack.uniforms.uNightGlow.value = g;
    roadStripeMat.emissiveIntensity = g * 0.35;
    streetLampMat.emissiveIntensity = g * 2.6;
  }

  function dispose() {
    scene.remove(industrialGroup, urbanGroup, plumeHitMesh);
    for (const d of disposables) d.dispose();
  }

  return {
    industrialGroup,
    urbanGroup,
    plumeHitMesh,
    setNightGlow,
    dispose,
  };
}

// =============================================================================
// MAIN EXPORT: `createBasinScene`
// =============================================================================

export function createBasinScene(containerEl, arg2, arg3, arg4) {
  if (!containerEl) {
    throw new Error('createBasinScene: containerEl is required.');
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
  // 1. ZERO-COPY BINARY DECODING OF `sim_data.vdem`
  // ===========================================================================
  const nx = meta.grid.nx;
  const ny = meta.grid.ny;
  const nTop = nx * ny;
  const xs = Float64Array.from(meta.grid.xs);
  const ys = Float64Array.from(meta.grid.ys);
  const ringIndices = meta.grid.perimeterRingIndices;
  const ringLen = ringIndices.length;

  const blockBaseZ = meta.bounds.blockBaseZ ?? -1.6;
  const xMin = meta.bounds.xMin ?? -10.0;
  const xMax = meta.bounds.xMax ?? 10.0;
  const yMin = meta.bounds.yMin ?? -7.0;
  const yMax = meta.bounds.yMax ?? 7.0;
  const metersPerBUZ = meta.bounds.metersPerBUZ ?? 350.0;

  const bInfo = meta.buffers;
  const terrainZU16 = new Uint16Array(buffer, bInfo.terrain_z_u16.byteOffset, nTop);
  const zMinVal = bInfo.terrain_z_u16.zMin;
  const zScale = (bInfo.terrain_z_u16.zMax - zMinVal) / 65535.0;

  const masksRgbaU8 = new Uint8Array(buffer, bInfo.masks_rgba_u8.byteOffset, nTop * 4);
  const auxRgbaU8 = new Uint8Array(buffer, bInfo.aux_rgba_u8.byteOffset, nTop * 4);
  const wallBedrockF32 = new Float32Array(buffer, bInfo.wall_bedrock_f32.byteOffset, ringLen);

  // ===========================================================================
  // 2. RENDERER, SCENE, DIURNAL SKY & GRAZING ALPINE LIGHTING RIG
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
  scene.background = new THREE.Color(0xdbe7f3);
  const sceneFog = new THREE.FogExp2(0xdce7f2, 0.0036);
  scene.fog = sceneFog;

  const daySunDir = new THREE.Vector3(0.64, 0.64, -0.42).normalize();
  const duskSunDir = new THREE.Vector3(-0.74, 0.30, 0.60).normalize();
  const dawnSunDir = new THREE.Vector3(0.76, 0.34, -0.55).normalize();
  const activeSunDir = daySunDir.clone();

  const diurnalEnvs = createDiurnalEnvironments(renderer, daySunDir, dawnSunDir);
  scene.environment = diurnalEnvs.dayEnvMap;

  const skyBackdrop = createDiurnalSkyBackdrop(activeSunDir);
  scene.add(skyBackdrop.mesh);

  const groundShadow = createGroundShadowPlane(blockBaseZ, xMax - xMin, yMax - yMin);
  scene.add(groundShadow);

  // Key Directional Sun (smoothly animates elevation, azimuth, color & intensity across S1..S4)
  const sunLight = new THREE.DirectionalLight(0xfff5e4, 2.7);
  sunLight.position.copy(activeSunDir).multiplyScalar(34);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  sunLight.shadow.camera.near = 8;
  sunLight.shadow.camera.far = 72;
  sunLight.shadow.camera.left = -16;
  sunLight.shadow.camera.right = 16;
  sunLight.shadow.camera.top = 15;
  sunLight.shadow.camera.bottom = -15;
  sunLight.shadow.bias = -0.00035;
  sunLight.shadow.normalBias = 0.028;
  sunLight.shadow.radius = 2.2;
  scene.add(sunLight);

  const hemiLight = new THREE.HemisphereLight(0xcde3fb, 0x676157, 0.84);
  scene.add(hemiLight);

  const fillLight = new THREE.DirectionalLight(0xd2e4fa, 0.45);
  fillLight.position.set(-15, 11, 20);
  scene.add(fillLight);

  // ===========================================================================
  // 3. CAMERA, DAMPED ORBIT CONTROLS & 5 SMOOTH PRESETS
  // ===========================================================================
  const defPreset = meta.cameraPresets?.isometric || {
    position: [16.5, -19.8, 14.2],
    target: [0.2, 0.1, 1.15],
    fov: 38,
  };
  const camera = new THREE.PerspectiveCamera(defPreset.fov || 38, initW / initH, 0.15, 340);
  geoToWorld(defPreset.position[0], defPreset.position[1], defPreset.position[2], camera.position);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.rotateSpeed = 0.78;
  controls.zoomSpeed = 0.92;
  controls.panSpeed = 0.75;
  controls.minDistance = 4.2;
  controls.maxDistance = 48.0;
  controls.minPolarAngle = 0.04;
  controls.maxPolarAngle = Math.PI * 0.482;
  geoToWorld(defPreset.target[0], defPreset.target[1], defPreset.target[2], controls.target);
  controls.update();

  let currentPreset = 'isometric';
  let camAnim = null;
  controls.addEventListener('start', () => {
    camAnim = null;
  });

  function resolveDurationSec(opts, fallbackSec) {
    if (!opts) return fallbackSec;
    if (typeof opts.durationMs === 'number') return Math.max(0, opts.durationMs * 0.001);
    if (typeof opts.duration === 'number') return Math.max(0, opts.duration);
    return fallbackSec;
  }

  function startCameraTransition(targetPosW, targetLookW, targetFov, duration = 0.8, presetName = null) {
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

  function setCameraPreset(presetId, opts = {}) {
    const preset = meta.cameraPresets?.[presetId];
    if (!preset) return;
    let [px, py, pz] = preset.position;
    // Slight elevation headroom on side/city presets so foreground rim never obscures the city or stacks
    if (presetId === 'inversion_side') {
      px -= 0.8;
      pz += 1.65;
    } else if (presetId === 'city') {
      pz += 1.15;
    }
    const endPos = geoToWorld(px, py, pz);
    const endTarget = geoToWorld(preset.target[0], preset.target[1], preset.target[2]);
    startCameraTransition(endPos, endTarget, preset.fov || 38, resolveDurationSec(opts, 0.8), presetId);
    if (onCameraChange) onCameraChange({ preset: presetId });
  }

  function resetCamera(opts) {
    setCameraPreset('isometric', opts);
  }

  function focusGeoPoint(gx, gy, gz, opts = {}) {
    const distance = typeof opts.distance === 'number' ? opts.distance : 8.5;
    const durSec = resolveDurationSec(opts, 0.72);
    const lookW = geoToWorld(gx, gy, gz);
    const dir = camera.position.clone().sub(controls.target);
    if (dir.lengthSq() < 1e-4) dir.set(0.6, 0.52, 0.68);
    dir.normalize();
    if (dir.y < 0.36) {
      dir.y = 0.45;
      dir.normalize();
    }
    const endPos = lookW.clone().addScaledVector(dir, distance);
    startCameraTransition(endPos, lookW, 36, durSec, 'custom');
  }

  // ===========================================================================
  // 4. BUILD STATIC PHOTOREALISTIC BOWL TERRAIN + WATERTIGHT CUTAWAY WALLS
  // ===========================================================================
  const terrainPos = new Float32Array(nTop * 3);
  const terrainNorm = new Float32Array(nTop * 3);
  const terrainMasks = new Float32Array(nTop * 4);
  const terrainAux = new Float32Array(nTop * 4);
  const liveTerrainZ = new Float32Array(nTop);
  const saddleMaskArr = new Float32Array(nTop);

  const parkB = meta.zoneBounds?.park || { x_min: -0.4, x_max: 0.2, y_min: -1.65, y_max: 1.65 };
  const inv255 = 1.0 / 255.0;

  for (let iy = 0; iy < ny; iy++) {
    const gy = ys[iy];
    const wz = -gy;
    const rowOff = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const i = rowOff + ix;
      const gx = xs[ix];
      const zVal = zMinVal + terrainZU16[i] * zScale;
      liveTerrainZ[i] = zVal;

      const p3 = i * 3;
      terrainPos[p3 + 0] = gx;
      terrainPos[p3 + 1] = zVal;
      terrainPos[p3 + 2] = wz;

      const i4 = i * 4;
      terrainMasks[i4 + 0] = masksRgbaU8[i4 + 0] * inv255; // rock_slope
      terrainMasks[i4 + 1] = masksRgbaU8[i4 + 1] * inv255; // snow
      terrainMasks[i4 + 2] = masksRgbaU8[i4 + 2] * inv255; // forest
      terrainMasks[i4 + 3] = masksRgbaU8[i4 + 3] * inv255; // urban_floor

      terrainAux[i4 + 0] = auxRgbaU8[i4 + 0] * inv255; // gully
      terrainAux[i4 + 1] = auxRgbaU8[i4 + 1] * inv255; // scree
      terrainAux[i4 + 2] = auxRgbaU8[i4 + 2] * inv255; // basin_depth
      saddleMaskArr[i] = auxRgbaU8[i4 + 3] * inv255;   // wind_saddle

      // Compute clean green urban park belt mask separating Industrial & Urban districts
      const inParkX = smootherstep(parkB.x_min - 0.12, parkB.x_min + 0.08, gx) *
        (1.0 - smootherstep(parkB.x_max - 0.08, parkB.x_max + 0.12, gx));
      const inParkY = (1.0 - smootherstep(parkB.y_max - 0.18, parkB.y_max + 0.12, Math.abs(gy))) *
        smootherstep(0.11, 0.17, Math.abs(gy));
      terrainAux[i4 + 3] = inParkX * inParkY;
    }
  }

  // Exact analytical non-uniform central-difference world normals: (-dz/dx, +1, +dz/dgy)
  for (let iy = 0; iy < ny; iy++) {
    const rCur = iy * nx;
    const rD = (iy > 0 ? iy - 1 : 0) * nx;
    const rU = (iy < ny - 1 ? iy + 1 : ny - 1) * nx;
    const invDy = 1.0 / Math.max(ys[iy < ny - 1 ? iy + 1 : ny - 1] - ys[iy > 0 ? iy - 1 : 0], 1e-6);
    for (let ix = 0; ix < nx; ix++) {
      const ixL = ix > 0 ? ix - 1 : 0;
      const ixR = ix < nx - 1 ? ix + 1 : nx - 1;
      const invDx = 1.0 / Math.max(xs[ixR] - xs[ixL], 1e-6);
      const dzdx = (liveTerrainZ[rCur + ixR] - liveTerrainZ[rCur + ixL]) * invDx;
      const dzdy = (liveTerrainZ[rU + ix] - liveTerrainZ[rD + ix]) * invDy;
      const invL = 1.0 / Math.sqrt(dzdx * dzdx + 1.0 + dzdy * dzdy);
      const p3 = (rCur + ix) * 3;
      terrainNorm[p3 + 0] = -dzdx * invL;
      terrainNorm[p3 + 1] = invL;
      terrainNorm[p3 + 2] = dzdy * invL;
    }
  }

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
  terrainGeo.setAttribute('aAux', new THREE.BufferAttribute(terrainAux, 4));
  terrainGeo.setIndex(new THREE.BufferAttribute(terrainIndices, 1));
  terrainGeo.computeBoundingBox();
  terrainGeo.computeBoundingSphere();

  const terrainMatPack = createBasinTerrainMaterial({ sunDir: activeSunDir });
  const terrainMesh = new THREE.Mesh(terrainGeo, terrainMatPack.material);
  terrainMesh.name = 'Terrain_Basin_Top';
  terrainMesh.castShadow = true;
  terrainMesh.receiveShadow = true;
  scene.add(terrainMesh);

  // Watertight 4-wall stratigraphic cutaway + bottom cap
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
  const nWallVerts = totalWallCols * 2 + 4;
  const wallPos = new Float32Array(nWallVerts * 3);
  const wallNorm = new Float32Array(nWallVerts * 3);
  const wallData = new Float32Array(nWallVerts * 3);
  const wallIndices = new Uint32Array(totalWallQuads * 6 + 6);

  {
    let colCursor = 0;
    let idxCursor = 0;
    for (const s of sideDefs) {
      const baseCol = colCursor;
      for (let c = 0; c < s.count; c++) {
        const rp = (s.startP + c) % ringLen;
        const topVi = ringIndices[rp];
        const wx = terrainPos[topVi * 3 + 0];
        const topY = liveTerrainZ[topVi];
        const wz = terrainPos[topVi * 3 + 2];
        const bedY = wallBedrockF32[rp];
        const alluvThick = Math.max(0, topY - bedY);

        const vTop = colCursor * 2;
        const vBot = vTop + 1;

        wallPos[vTop * 3 + 0] = wx;
        wallPos[vTop * 3 + 1] = topY;
        wallPos[vTop * 3 + 2] = wz;
        wallPos[vBot * 3 + 0] = wx;
        wallPos[vBot * 3 + 1] = blockBaseZ;
        wallPos[vBot * 3 + 2] = wz;

        for (let k = 0; k < 3; k++) {
          wallNorm[vTop * 3 + k] = s.normal[k];
          wallNorm[vBot * 3 + k] = s.normal[k];
        }
        wallData[vTop * 3 + 0] = bedY;
        wallData[vTop * 3 + 1] = topY;
        wallData[vTop * 3 + 2] = alluvThick;
        wallData[vBot * 3 + 0] = bedY;
        wallData[vBot * 3 + 1] = topY;
        wallData[vBot * 3 + 2] = alluvThick;

        colCursor++;
      }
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
    const capBase = totalWallCols * 2;
    const capPts = [
      [xMin, blockBaseZ, -yMin],
      [xMax, blockBaseZ, -yMin],
      [xMax, blockBaseZ, -yMax],
      [xMin, blockBaseZ, -yMax],
    ];
    for (let i = 0; i < 4; i++) {
      const vi = capBase + i;
      wallPos[vi * 3 + 0] = capPts[i][0];
      wallPos[vi * 3 + 1] = capPts[i][1];
      wallPos[vi * 3 + 2] = capPts[i][2];
      wallNorm[vi * 3 + 0] = 0;
      wallNorm[vi * 3 + 1] = -1;
      wallNorm[vi * 3 + 2] = 0;
      wallData[vi * 3 + 0] = blockBaseZ + 10;
      wallData[vi * 3 + 1] = blockBaseZ + 10;
      wallData[vi * 3 + 2] = 0;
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
  wallsGeo.computeBoundingBox();
  wallsGeo.computeBoundingSphere();

  const wallsMatPack = createBasinWallsMaterial({ blockBaseY: blockBaseZ });
  const wallsMesh = new THREE.Mesh(wallsGeo, wallsMatPack.material);
  wallsMesh.name = 'Terrain_Basin_Walls';
  wallsMesh.castShadow = true;
  wallsMesh.receiveShadow = true;
  scene.add(wallsMesh);

  // ===========================================================================
  // 5. FAST BILINEAR TERRAIN SAMPLER, URBAN/INDUSTRIAL COMPLEX & ATMOSPHERE
  // ===========================================================================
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

    const z = liveTerrainZ[v00] * w00 + liveTerrainZ[v10] * w10 + liveTerrainZ[v01] * w01 + liveTerrainZ[v11] * w11;
    const nyVal =
      terrainNorm[v00 * 3 + 1] * w00 +
      terrainNorm[v10 * 3 + 1] * w10 +
      terrainNorm[v01 * 3 + 1] * w01 +
      terrainNorm[v11 * 3 + 1] * w11;
    const slopeDeg = (Math.acos(clamp(nyVal, 0, 1)) * 180) / Math.PI;

    const b4 = (arr, ch) =>
      arr[v00 * 4 + ch] * w00 + arr[v10 * 4 + ch] * w10 + arr[v01 * 4 + ch] * w01 + arr[v11 * 4 + ch] * w11;

    const saddle =
      saddleMaskArr[v00] * w00 +
      saddleMaskArr[v10] * w10 +
      saddleMaskArr[v01] * w01 +
      saddleMaskArr[v11] * w11;

    return {
      z,
      slopeDeg,
      rockSlope: b4(terrainMasks, 0),
      snow: b4(terrainMasks, 1),
      forest: b4(terrainMasks, 2),
      urbanFloor: b4(terrainMasks, 3),
      gully: b4(terrainAux, 0),
      scree: b4(terrainAux, 1),
      basinDepth: b4(terrainAux, 2),
      saddle,
    };
  }

  const urbanComplex = buildUrbanAndIndustrialComplex(scene, meta);
  const atmosphere = createAtmosphereSystem({ scene, meta, sampleTerrainAtGeo });

  // ===========================================================================
  // 6. COUPLED METEOROLOGY, DIURNAL LIGHTING & LAB STATE SYNC
  // ===========================================================================
  const simState = {
    u: 0.0,
    windKmh: null,
    filterPct: 0.0,
  };
  let liveAtm = evaluateAtmosphere(meta, 0, null, 0);
  let hotspotsDirty = true;

  // Reusable diurnal mood colors (kept luminous in S2/S3 so snow peaks, smog & labels pop!)
  const colZenDay = new THREE.Color(0x5584c0);
  const colZenDusk = new THREE.Color(0x314a74);
  const colZenDawn = new THREE.Color(0x2a4060);

  const colHorDay = new THREE.Color(0xdce8f4);
  const colHorDusk = new THREE.Color(0xcab49e);
  const colHorDawn = new THREE.Color(0x9ca5b0);

  const colLowDay = new THREE.Color(0xcbd7e3);
  const colLowDawn = new THREE.Color(0x7c8896);

  const colSunDay = new THREE.Color(0xfff4e0);
  const colSunDusk = new THREE.Color(0xffbe7d);
  const colSunDawn = new THREE.Color(0xffe1bd);

  const colHemiSkyDay = new THREE.Color(0xcde3fb);
  const colHemiSkyDawn = new THREE.Color(0x88a5cb);
  const colHemiGndDay = new THREE.Color(0x6e665a);
  const colHemiGndDawn = new THREE.Color(0x3e4552);

  function updateDiurnalLighting(atm) {
    const u = atm.u;
    // Dusk weight peaks cleanly around S2 (u=0.34375), Dawn weight peaks around S3 (u=0.65625)
    const duskW = smootherstep(0.06, 0.34, u) * (1.0 - smootherstep(0.38, 0.65, u));
    const dawnW = smootherstep(0.36, 0.65, u) * (1.0 - smootherstep(0.70, 0.96, u));
    const nightW = clamp(atm.night_factor, 0, 1);

    // Sun direction smoothly shifts from high daylight -> low warm dusk -> crisp winter dawn -> bright morning
    activeSunDir.copy(daySunDir);
    if (duskW > 0.001) activeSunDir.lerp(duskSunDir, duskW * 0.85);
    if (dawnW > 0.001) activeSunDir.lerp(dawnSunDir, dawnW * 0.85);
    activeSunDir.normalize();

    sunLight.position.copy(activeSunDir).multiplyScalar(34);
    sunLight.color.copy(colSunDay).lerp(colSunDusk, duskW * 0.85).lerp(colSunDawn, dawnW * 0.72);
    // Keep winter dawn luminous (~1.85) so snow crests & mountain flanks stay sculpted!
    sunLight.intensity = 2.72 - duskW * 0.68 - dawnW * 0.84;

    hemiLight.color.copy(colHemiSkyDay).lerp(colHemiSkyDawn, nightW * 0.78);
    hemiLight.groundColor.copy(colHemiGndDay).lerp(colHemiGndDawn, nightW * 0.65);
    hemiLight.intensity = 0.84 - nightW * 0.14;

    fillLight.intensity = 0.44 + nightW * 0.12;

    // Switch PMREM cleanly between crisp alpine day and cool luminous dawn
    const wantEnv = nightW > 0.48 ? diurnalEnvs.dawnEnvMap : diurnalEnvs.dayEnvMap;
    if (scene.environment !== wantEnv) {
      scene.environment = wantEnv;
    }

    // Sky backdrop & distance fog sync
    skyBackdrop.uniforms.uSunDir.value.copy(activeSunDir);
    skyBackdrop.uniforms.uZenithCol.value
      .copy(colZenDay)
      .lerp(colZenDusk, duskW)
      .lerp(colZenDawn, dawnW);
    skyBackdrop.uniforms.uHorizonCol.value
      .copy(colHorDay)
      .lerp(colHorDusk, duskW)
      .lerp(colHorDawn, dawnW);
    skyBackdrop.uniforms.uLowerCol.value.copy(colLowDay).lerp(colLowDawn, nightW * 0.78);
    skyBackdrop.uniforms.uSunCol.value.copy(sunLight.color);
    skyBackdrop.uniforms.uSmogHaze.value = atm.smog_density;

    sceneFog.color.copy(skyBackdrop.uniforms.uHorizonCol.value);
    sceneFog.density = 0.0034 + atm.smog_density * 0.0022;

    // Terrain & urban shader uniforms
    terrainMatPack.uniforms.uSunDir.value.copy(activeSunDir);
    terrainMatPack.uniforms.uNightGlow.value = atm.window_glow;
    terrainMatPack.uniforms.uColdPool.value = atm.inversion_strength;
    terrainMatPack.uniforms.uSmogTint.value = atm.smog_density;

    urbanComplex.setNightGlow(atm.window_glow);
  }

  function applySimState(partial = {}) {
    if (partial.u !== undefined) {
      simState.u = clamp(Number(partial.u) || 0, 0, 1);
    }
    if ('windKmh' in partial) {
      simState.windKmh =
        partial.windKmh === null || partial.windKmh === undefined
          ? null
          : clamp(Number(partial.windKmh), 0, 35);
    }
    if (partial.filterPct !== undefined) {
      simState.filterPct = clamp(Number(partial.filterPct) || 0, 0, 85);
    }

    liveAtm = evaluateAtmosphere(meta, simState.u, simState.windKmh, simState.filterPct);
    atmosphere.applyAtmosphere(liveAtm);
    updateDiurnalLighting(liveAtm);
    hotspotsDirty = true;
    return liveAtm;
  }

  function setU(u) {
    return applySimState({ u });
  }

  function setWindKmh(kmh) {
    return applySimState({ windKmh: kmh });
  }

  function setFilterPct(pct) {
    return applySimState({ filterPct: pct });
  }

  function setLabParams({ windKmh, filterPct } = {}) {
    const patch = {};
    if (windKmh !== undefined) patch.windKmh = windKmh;
    if (filterPct !== undefined) patch.filterPct = filterPct;
    return applySimState(patch);
  }

  // ===========================================================================
  // 7. PINPOINT 3D RAYCASTING (`pickGeomorphicFeature` / `pickAtClientPoint`)
  // ===========================================================================
  const raycaster = new THREE.Raycaster();
  const ndcVec = new THREE.Vector2();
  const indB = meta.zoneBounds?.industrial || { x_min: -2.85, x_max: -0.4, y_min: -1.25, y_max: 1.25 };
  const urbB = meta.zoneBounds?.urban || { x_min: 0.2, x_max: 3.45, y_min: -1.75, y_max: 1.75 };

  function pickGeomorphicFeature(ndcX, ndcY) {
    ndcVec.set(ndcX, ndcY);
    raycaster.setFromCamera(ndcVec, camera);

    // 1. Check solid landmarks (industrial stacks/factories, urban city blocks)
    const indHits = raycaster.intersectObject(urbanComplex.industrialGroup, true);
    const urbHits = raycaster.intersectObject(urbanComplex.urbanGroup, true);

    // 2. Check active atmospheric targets (inversion lid, trapped smog pool, rising S1/S4 plume)
    const atmPickables = atmosphere.getPickables();
    const atmHits = atmPickables.length ? raycaster.intersectObjects(atmPickables, false) : [];
    const plumeActive = liveAtm.inversion_strength < 0.45;
    const plumeHits = plumeActive ? raycaster.intersectObject(urbanComplex.plumeHitMesh, false) : [];

    // 3. Check terrain DEM & cutaway walls
    const geoHits = raycaster.intersectObjects([terrainMesh, wallsMesh], false);

    // Determine primary closest hit with smart educational disambiguation:
    // - In Stage 1/4: clicking the stacks or rising smoke column directly returns industrial_stacks / rising_plume!
    // - In Stage 3 (severe inversion): clicking the glowing inversion lid or smog blanket returns inversion_lid / smog_pool,
    //   while clicking directly on the western industrial smokestacks returns industrial_stacks!
    const candidates = [];
    if (indHits.length) candidates.push({ type: 'industrial_stacks', hit: indHits[0] });
    if (urbHits.length) candidates.push({ type: 'urban_city', hit: urbHits[0] });
    if (plumeHits.length) candidates.push({ type: 'rising_plume', hit: plumeHits[0] });
    for (const ah of atmHits) {
      if (ah.object.name === 'Inversion_Lid_Mesh') {
        // Only register hits inside the visible elliptical thermal cap (r <= 1.0)
        const lx = ah.point.x - ah.object.position.x;
        const lz = ah.point.z - ah.object.position.z;
        const sc = ah.object.scale.x || 1;
        const rEll = Math.hypot(lx / (5.45 * sc), lz / (3.75 * sc));
        if (rEll <= 1.0) {
          candidates.push({ type: 'inversion_lid', hit: ah });
        }
      } else if (ah.object.name === 'Smog_Pool_Hit') {
        candidates.push({ type: 'smog_pool', hit: ah });
      }
    }
    if (geoHits.length) {
      candidates.push({
        type: geoHits[0].object.name === 'Terrain_Basin_Walls' ? 'block_wall' : 'terrain',
        hit: geoHits[0],
      });
    }

    if (candidates.length === 0) {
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
        featureId: null,
        masks: {},
      };
    }

    candidates.sort((a, b) => a.hit.distance - b.hit.distance);

    let chosen = candidates[0];
    // If ray passed through Inversion_Lid_Mesh on its way to industrial_stacks (e.g. from isometric),
    // prefer industrial_stacks when NOT strongly inverted, or keep inversion_lid in Stage 3!
    if (chosen.type === 'inversion_lid' && indHits.length && liveAtm.stage === 1) {
      chosen = { type: 'industrial_stacks', hit: indHits[0] };
    }
    // If ray hit Rising_Plume_Hit right in front of smokestacks, keep rising_plume or industrial_stacks (both pass S1!)
    const hitPt = chosen.hit.point;
    const geoPt = worldToGeo(hitPt.x, hitPt.y, hitPt.z);
    const samp = sampleTerrainAtGeo(geoPt.x, geoPt.y);

    const inInd =
      geoPt.x >= indB.x_min - 0.25 &&
      geoPt.x <= indB.x_max + 0.15 &&
      geoPt.y >= indB.y_min - 0.25 &&
      geoPt.y <= indB.y_max + 0.25;
    const inUrb =
      geoPt.x >= urbB.x_min - 0.15 &&
      geoPt.x <= urbB.x_max + 0.25 &&
      geoPt.y >= urbB.y_min - 0.25 &&
      geoPt.y <= urbB.y_max + 0.25;

    let featureId = chosen.type;
    if (featureId === 'terrain') {
      if (inInd) {
        featureId = 'industrial_stacks';
      } else if (inUrb) {
        featureId = 'urban_city';
      } else if (samp.saddle > 0.35 && geoPt.x > 3.6) {
        featureId = 'wind_saddle';
      } else if (samp.urbanFloor > 0.45) {
        featureId = 'basin_floor';
      } else if (liveAtm.katabatic_strength > 0.25 && (samp.gully > 0.18 || (samp.z > 0.65 && samp.z < 3.1))) {
        featureId = 'katabatic_slope';
      } else if (samp.z >= 2.85 || samp.snow > 0.28) {
        featureId = 'mountain_rim';
      } else {
        featureId = liveAtm.katabatic_strength > 0.2 ? 'katabatic_slope' : 'mountain_rim';
      }
    }

    return {
      hit: true,
      x: geoPt.x,
      y: geoPt.y,
      z: geoPt.z,
      gx: geoPt.x,
      gy: geoPt.y,
      gz: geoPt.z,
      elevationM: geoPt.z * metersPerBUZ,
      slopeDeg: samp.slopeDeg,
      featureId,
      masks: {
        rockSlope: samp.rockSlope,
        snow: samp.snow,
        forest: samp.forest,
        urbanFloor: samp.urbanFloor,
        industrialZone: inInd ? 1 : 0,
        cityZone: inUrb ? 1 : 0,
        katabatic: liveAtm.katabatic_strength,
        inversionActive: liveAtm.lid_visibility,
        smogDensity: liveAtm.smog_density,
        saddle: samp.saddle,
      },
    };
  }

  function pickAtClientPoint(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return pickGeomorphicFeature(2, 2);
    const ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((clientY - rect.top) / rect.height) * 2 + 1;
    return pickGeomorphicFeature(ndcX, ndcY);
  }

  // Interactive 3D hover cursor ring during Görev Modu click tasks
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
    const hits = raycaster.intersectObject(terrainMesh, false);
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
    if (!targetCursorActive) terrainMatPack.uniforms.uHoverActive.value = 0.0;
  }

  // ===========================================================================
  // 8. RESIZE OBSERVER & MAIN 60 FPS ANIMATION LOOP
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

  function setLayerVisibility(partial = {}) {
    atmosphere.setLayerVisibility(partial);
    hotspotsDirty = true;
  }

  function getLayerVisibility() {
    return atmosphere.getLayerVisibility();
  }

  function projectGeoPoint(gx, gy, gz) {
    return atmosphere.projectGeoPoint(camera, viewportW, viewportH, gx, gy, gz);
  }

  function getProjectedHotspots() {
    return atmosphere.getProjectedHotspots(camera, viewportW, viewportH);
  }

  // Sync initial Stage 1 bright noon atmosphere cleanly
  applySimState({ u: 0.0, windKmh: null, filterPct: 0.0 });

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
    controls.target.x = clamp(controls.target.x, xMin * 0.88, xMax * 0.88);
    controls.target.y = clamp(controls.target.y, -0.5, 4.8);
    controls.target.z = clamp(controls.target.z, -yMax * 0.88, yMax * 0.88);

    terrainMatPack.uniforms.uTime.value = animTime;
    atmosphere.update(dt);

    renderer.render(scene, camera);

    const camMoved =
      prevCamPos.distanceToSquared(camera.position) > 1e-7 ||
      1.0 - Math.abs(prevCamQuat.dot(camera.quaternion)) > 1e-8;

    if (camMoved || hotspotsDirty) {
      prevCamPos.copy(camera.position);
      prevCamQuat.copy(camera.quaternion);
      hotspotsDirty = false;
      if (onHotspotsUpdate) {
        onHotspotsUpdate(atmosphere.getProjectedHotspots(camera, viewportW, viewportH));
      }
    }

    if (onFrame) {
      onFrame({
        u: simState.u,
        dt,
        time: animTime,
        preset: currentPreset,
        camMoved,
        atmosphere: liveAtm,
      });
    }
  }

  rafId = requestAnimationFrame(tick);

  function getStats() {
    return {
      u: simState.u,
      windKmh: liveAtm.wind_kmh,
      filterPct: liveAtm.filter_pct,
      aqi: liveAtm.aqi,
      preset: currentPreset,
      layers: atmosphere.getLayerVisibility(),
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
    atmosphere.dispose();
    urbanComplex.dispose();
    terrainGeo.dispose();
    terrainMatPack.material.dispose();
    wallsGeo.dispose();
    wallsMatPack.material.dispose();
    skyBackdrop.mesh.geometry.dispose();
    skyBackdrop.mesh.material.dispose();
    groundShadow.geometry.dispose();
    groundShadow.material.dispose();
    diurnalEnvs.dispose();
    renderer.dispose();
    if (canvas.parentElement === containerEl) {
      containerEl.removeChild(canvas);
    }
  }

  return {
    setU,
    getU: () => simState.u,
    setWindKmh,
    setFilterPct,
    setLabParams,
    setState: applySimState,
    setSimulationState: applySimState,
    getAtmosphere: () => liveAtm,
    setCameraPreset,
    resetCamera,
    focusGeoPoint,
    setLayerVisibility,
    getLayerVisibility,
    projectGeoPoint,
    getProjectedHotspots,
    pickGeomorphicFeature,
    pickAtClientPoint,
    showFeedbackRing: atmosphere.showFeedbackRing,
    setTargetCursorMode,
    resize,
    getStats,
    dispose,
  };
}
