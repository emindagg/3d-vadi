/**
 * atmosphere3d.js — Coupled Meteorological / AQI Physics Engine (1:1 synced with config.py),
 * Real-Time 60 FPS Physical 3D Smoke Plume & Cooling-Tower Steam Particle Engine,
 * Volumetric Basin Smog Blanket, Translucent Thermal Inversion Cap, Animated Katabatic
 * Downslope Cold-Air Arrows, Saddle Dispersion Wind Arrows, Feedback Rings & Hotspot Projection.
 *
 * Coordinate convention:
 *   Geomorphic (sim_meta.json): X in [-10,+10], Y in [-7,+7], Z = elevation (1 BU_Z = 350 m)
 *   Three.js world (Y-up):      wx = gx, wy = gz, wz = -gy (right-handed, det = +1)
 */

import * as THREE from 'three';
import {
  createBasinSmogMaterial,
  createInversionLidMaterial,
  createSmokePuffTexture,
} from './shaders.js';

export function geoToWorld(gx, gy, gz, target = new THREE.Vector3()) {
  return target.set(gx, gz, -gy);
}

export function worldToGeo(wx, wy, wz) {
  return { x: wx, y: -wz, z: wy };
}

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function smootherstep(edge0, edge1, x) {
  if (edge1 === edge0) return x < edge0 ? 0 : 1;
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * t * (t * (t * 6 - 15) + 10);
}

function piecewiseSmoothStage(u, vals, stageU = [0, 11 / 32, 21 / 32, 1]) {
  const uc = clamp(u, 0, 1);
  const [u1, u2, u3, u4] = stageU;
  const [v1, v2, v3, v4] = vals;
  if (uc <= u2) return v1 + (v2 - v1) * smootherstep(u1, u2, uc);
  if (uc <= u3) return v2 + (v3 - v2) * smootherstep(u2, u3, uc);
  return v3 + (v4 - v3) * smootherstep(u3, u4, uc);
}

// Default constants matching config.py verbatim (overridden automatically by meta.physicsConstants if provided)
const DEFAULT_PHYSICS = {
  stageU: [0, 11 / 32, 21 / 32, 1],
  windDefaults: [14, 4, 1.5, 26],
  invBases: [0, 0.58, 1, 0.05],
  katBases: [0, 0.65, 0.95, 0.04],
  zLidBasesM: [1450, 520, 580, 1280],
  tNormFloors: [18, 10.62, 10.35, 14.5],
  tActualFloors: [18, 4.5, -2.5, 14.5],
  pm25Bases: [11, 48, 172, 18],
  nightFactors: [0, 0.72, 1, 0],
  windowGlows: [0, 0.65, 1, 0],
  lapseRatePerM: 0.0065,
  basinFloorM: 122.5,
  aqiBands: [
    { cLo: 0, cHi: 14.5, aLo: 0, aHi: 50, label: 'İyi', color: '#2E9E5B' },
    { cLo: 14.5, cHi: 36, aLo: 51, aHi: 100, label: 'Orta', color: '#C9A227' },
    { cLo: 36, cHi: 62, aLo: 101, aHi: 150, label: 'Hassas', color: '#DF7A20' },
    { cLo: 62, cHi: 120, aLo: 151, aHi: 200, label: 'Sağlıksız', color: '#CC3B2B' },
    { cLo: 120, cHi: 200, aLo: 201, aHi: 300, label: 'Çok Sağlıksız', color: '#8A2B6F' },
    { cLo: 200, cHi: 350, aLo: 301, aHi: 500, label: 'Tehlikeli', color: '#6B1628' },
  ],
};

function pm25ToAqi(pm25, bands) {
  const c = Math.max(0, Number(pm25) || 0);
  for (const b of bands) {
    if (c <= b.cHi) {
      const t = (c - b.cLo) / Math.max(b.cHi - b.cLo, 1e-6);
      return {
        aqi: Math.round(b.aLo + t * (b.aHi - b.aLo)),
        label: b.label,
        color: b.color,
      };
    }
  }
  return { aqi: 500, label: 'Tehlikeli', color: '#6B1628' };
}

/**
 * Evaluate continuous atmospheric temperature sounding T(z) in deg C for altitude zMeters.
 * 1:1 mirror of `config.py:temperature_profile_tz`.
 */
export function evaluateTemperatureAtZ(zMeters, uRaw, windKmh = null, meta = null) {
  const pc = meta?.physicsConstants || DEFAULT_PHYSICS;
  const u = clamp(Number(uRaw) || 0, 0, 1);
  const stageU = pc.stageU || DEFAULT_PHYSICS.stageU;

  const windDefault = piecewiseSmoothStage(u, pc.windDefaults, stageU);
  const windEff =
    windKmh === null || windKmh === undefined || Number.isNaN(Number(windKmh))
      ? windDefault
      : clamp(Number(windKmh), 0, 35);

  const invBase = piecewiseSmoothStage(u, pc.invBases, stageU);
  const zLidBaseM = piecewiseSmoothStage(u, pc.zLidBasesM, stageU);

  const windMixDef = smootherstep(5.0, 26.0, windDefault);
  const windMixEff = smootherstep(5.0, 26.0, windEff);
  let invStrength;
  if (windEff >= windDefault) {
    const mixDelta = (windMixEff - windMixDef) / Math.max(1.0 - windMixDef, 1e-4);
    invStrength = invBase * (1.0 - 0.9 * mixDelta);
  } else {
    const stag = smootherstep(windDefault, 0.0, windEff);
    invStrength = Math.min(1.0, invBase + 0.18 * stag * smootherstep(0.15, 0.65, invBase));
  }

  const invRatio = invBase > 0.05 ? invStrength / Math.max(invBase, 1e-4) : 0.0;
  const lidBreak = invBase > 0.05 ? clamp(1.0 - invRatio, 0, 1) : 0.0;
  const zLidM = zLidBaseM + (1420.0 - zLidBaseM) * lidBreak;

  const tNormFloor = piecewiseSmoothStage(u, pc.tNormFloors, stageU);
  const tActFloorBase = piecewiseSmoothStage(u, pc.tActualFloors, stageU);
  const basinFloorM = pc.basinFloorM ?? 122.5;
  const lapseRate = pc.lapseRatePerM ?? 0.0065;

  const coolAmp = Math.max(tNormFloor - tActFloorBase, 0.0) * invRatio;
  const span = Math.max(zLidM - basinFloorM, 120.0);

  const evalSingle = (z) => {
    const tNormal = tNormFloor - lapseRate * (z - basinFloorM);
    const zeta = clamp((z - basinFloorM) / span, 0, 1);
    const coldPoolCool = coolAmp * Math.pow(1.0 - zeta, 1.45);
    const dLid = (z - zLidM) / 95.0;
    const warmNose = 0.35 * Math.pow(invStrength, 1.5) * Math.exp(-(dLid * dLid));
    return tNormal - coldPoolCool + warmNose;
  };

  if (Array.isArray(zMeters)) {
    return zMeters.map((z) => Number(evalSingle(z).toFixed(2)));
  }
  return evalSingle(Number(zMeters));
}

/**
 * Unified meteorological, inversion-lid, T–Z profile, and air-quality (PM2.5 / HKİ) evaluator.
 * Shared 1:1 between 3D smoke/smog/lid (`atmosphere3d.js`) and 2D SVG/HUD (`profile_tz_2d.js`, `app.js`).
 *
 * Accepts either:
 *   evaluateAtmosphere(meta, u, windKmh, filterPct)
 *   evaluateAtmosphere(u, windKmh, filterPct)
 */
export function evaluateAtmosphere(arg1, arg2, arg3, arg4) {
  let meta = null;
  let uRaw = 0;
  let windKmh = null;
  let filterPct = 0;

  if (arg1 && typeof arg1 === 'object') {
    meta = arg1;
    uRaw = arg2 ?? 0;
    windKmh = arg3 ?? null;
    filterPct = arg4 ?? 0;
  } else {
    uRaw = arg1 ?? 0;
    windKmh = arg2 ?? null;
    filterPct = arg3 ?? 0;
  }

  const pc = meta?.physicsConstants || DEFAULT_PHYSICS;
  const stageU = pc.stageU || DEFAULT_PHYSICS.stageU;
  const metersPerBUZ = meta?.bounds?.metersPerBUZ ?? 350.0;

  const u = clamp(Number(uRaw) || 0, 0, 1);
  const filt = clamp(Number(filterPct) || 0, 0, 85);

  const windDefault = piecewiseSmoothStage(u, pc.windDefaults, stageU);
  const windEff =
    windKmh === null || windKmh === undefined || Number.isNaN(Number(windKmh))
      ? windDefault
      : clamp(Number(windKmh), 0, 35);

  const invBase = piecewiseSmoothStage(u, pc.invBases, stageU);
  const katBase = piecewiseSmoothStage(u, pc.katBases, stageU);
  const zLidBaseM = piecewiseSmoothStage(u, pc.zLidBasesM, stageU);

  const windMixDef = smootherstep(5.0, 26.0, windDefault);
  const windMixEff = smootherstep(5.0, 26.0, windEff);
  let invStrength;
  let katabaticStrength;
  if (windEff >= windDefault) {
    const mixDelta = (windMixEff - windMixDef) / Math.max(1.0 - windMixDef, 1e-4);
    invStrength = invBase * (1.0 - 0.9 * mixDelta);
    katabaticStrength = katBase * (1.0 - 0.85 * mixDelta);
  } else {
    const stag = smootherstep(windDefault, 0.0, windEff);
    invStrength = Math.min(1.0, invBase + 0.18 * stag * smootherstep(0.15, 0.65, invBase));
    katabaticStrength = Math.min(1.0, katBase + 0.12 * stag * smootherstep(0.15, 0.65, katBase));
  }

  const invRatio = invBase > 0.05 ? invStrength / Math.max(invBase, 1e-4) : 0.0;
  const lidBreak = invBase > 0.05 ? clamp(1.0 - invRatio, 0, 1) : 0.0;
  const zLidM = zLidBaseM + (1420.0 - zLidBaseM) * lidBreak;
  const zLidBu = zLidM / metersPerBUZ;

  const plumeFreeZ = 5.15 - 0.55 * smootherstep(10.0, 32.0, windEff);
  const lidBlend = smootherstep(0.12, 0.55, invStrength);
  const plumeCapZBu = plumeFreeZ * (1.0 - lidBlend) + zLidBu * lidBlend;

  const tFloorBase = piecewiseSmoothStage(u, pc.tActualFloors, stageU);
  const tFloorNorm = piecewiseSmoothStage(u, pc.tNormFloors, stageU);
  const coolDeficit = Math.max(tFloorNorm - tFloorBase, 0.0);
  const tFloorC = tFloorNorm - coolDeficit * invRatio;

  const zRefM = invStrength > 0.2 ? zLidM : 580.0;
  const tLidC = evaluateTemperatureAtZ(zRefM, u, windEff, meta);
  const tRimC = evaluateTemperatureAtZ(1450.0, u, windEff, meta);
  const deltaTC = tLidC - tFloorC;

  // PM2.5 & AQI dispersion + stack filter mitigation model (exact mirror of config.py)
  const pm25StageBase = piecewiseSmoothStage(u, pc.pm25Bases, stageU);
  const ventDef = 1.0 + Math.pow(windDefault / 5.5, 1.35);
  const ventEff = 1.0 + Math.pow(windEff / 5.5, 1.35);
  const trapDef = 1.0 + 2.8 * Math.pow(invBase, 1.25);
  const trapEff = 1.0 + 2.8 * Math.pow(invStrength, 1.25);
  const pm25Unfiltered = pm25StageBase * (ventDef / ventEff) * (trapEff / trapDef);
  const emissionFactor = Math.max(0.12, 1.0 - 0.86 * (filt / 85.0));
  const pm25 = Math.max(5.0, pm25Unfiltered * emissionFactor);

  const aqiRes = pm25ToAqi(pm25, pc.aqiBands || DEFAULT_PHYSICS.aqiBands);
  const smogDensity = clamp(smootherstep(18.0, 165.0, pm25), 0, 1);
  const lidVisibility = clamp(smootherstep(0.12, 0.85, invStrength), 0, 1);

  const nightFactor = piecewiseSmoothStage(u, pc.nightFactors, stageU);
  const windowGlow = piecewiseSmoothStage(u, pc.windowGlows, stageU);

  let stage = 4;
  let clock = '11:30';
  if (u < 0.18) {
    stage = 1;
    clock = '13:00';
  } else if (u < 0.5) {
    stage = 2;
    clock = '20:30';
  } else if (u < 0.84) {
    stage = 3;
    clock = '06:30';
  }

  let invStatusTr = 'Normal Dikey Karışım';
  if (invStrength >= 0.72) invStatusTr = 'Şiddetli Terselme Kapanı';
  else if (invStrength >= 0.28) invStatusTr = 'Terselme Başlangıcı';

  const tzAltGrid = meta?.tzAltitudeGridM || Array.from({ length: 40 }, (_, i) => 122.5 + (i / 39) * (1500 - 122.5));
  const tzTempC = evaluateTemperatureAtZ(tzAltGrid, u, windEff, meta);

  const r1 = (v) => Math.round(v * 10) / 10;
  const r4 = (v) => Math.round(v * 10000) / 10000;

  return {
    // Snake_case canonical keys (1:1 with sim_meta.json atmosphereSteps)
    u: Math.round(u * 100000) / 100000,
    stage,
    clock,
    wind_default_kmh: r1(windDefault),
    wind_kmh: r1(windEff),
    filter_pct: r1(filt),
    inversion_strength: r4(invStrength),
    katabatic_strength: r4(katabaticStrength),
    z_lid_m: r1(zLidM),
    z_lid_bu: r4(zLidBu),
    plume_cap_z_bu: r4(plumeCapZBu),
    t_floor_c: r1(tFloorC),
    t_lid_c: r1(tLidC),
    t_rim_c: r1(tRimC),
    delta_t_c: r1(deltaTC),
    pm25: r1(pm25),
    aqi: aqiRes.aqi,
    aqi_label_tr: aqiRes.label,
    aqi_color_hex: aqiRes.color,
    inversion_status_tr: invStatusTr,
    smog_density: r4(smogDensity),
    lid_visibility: r4(lidVisibility),
    night_factor: r4(nightFactor),
    window_glow: r4(windowGlow),
    tzTempC,
    tzAltitudeGridM: tzAltGrid,

    // Ergonomic camelCase aliases for UI modules
    windDefaultKmh: r1(windDefault),
    windKmh: r1(windEff),
    filterPct: r1(filt),
    inversionStrength: r4(invStrength),
    katabaticStrength: r4(katabaticStrength),
    zLidM: r1(zLidM),
    zLidBu: r4(zLidBu),
    plumeCapZBu: r4(plumeCapZBu),
    tFloorC: r1(tFloorC),
    tLidC: r1(tLidC),
    tRimC: r1(tRimC),
    deltaTC: r1(deltaTC),
    aqiLabelTr: aqiRes.label,
    aqiColorHex: aqiRes.color,
    inversionStatusTr: invStatusTr,
    smogDensity: r4(smogDensity),
    lidVisibility: r4(lidVisibility),
    nightFactor: r4(nightFactor),
    windowGlow: r4(windowGlow),
  };
}

// =============================================================================
// 1. PROCEDURAL 3D ARROW & FEEDBACK RING GEOMETRIES
// =============================================================================

/**
 * Sleek beveled 3D aerodynamic flow arrow pointing along local +X (unit length 1.0 BU).
 */
function buildFlowArrowGeometry() {
  const outline = [
    [0.0, 0.062],
    [0.56, 0.072],
    [0.48, 0.21],
    [1.0, 0.0],
    [0.48, -0.21],
    [0.56, -0.072],
    [0.0, -0.062],
  ];
  const yBot = -0.026;
  const yTop = 0.026;
  const yRidge = 0.052;
  const positions = [];
  const pushTri = (a, b, c) => positions.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
  const pushQuad = (a, b, c, d) => {
    pushTri(a, b, c);
    pushTri(a, c, d);
  };

  const bot = outline.map(([x, z]) => [x, yBot, z]);
  const top = outline.map(([x, z]) => [x, yTop, z]);
  const tailMid = [0.03, yRidge, 0.0];
  const neckMid = [0.58, yRidge, 0.0];
  const tipTop = top[3];

  pushTri(top[6], tailMid, top[0]);
  pushQuad(top[0], tailMid, neckMid, top[1]);
  pushQuad(top[6], top[5], neckMid, tailMid);
  pushQuad(top[1], neckMid, tipTop, top[2]);
  pushQuad(top[5], top[4], tipTop, neckMid);

  for (let i = 0; i < outline.length; i++) {
    const j = (i + 1) % outline.length;
    pushQuad(bot[i], bot[j], top[j], top[i]);
  }
  pushQuad(bot[0], bot[1], bot[5], bot[6]);
  pushTri(bot[1], bot[2], bot[3]);
  pushTri(bot[1], bot[3], bot[5]);
  pushTri(bot[5], bot[3], bot[4]);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.computeVertexNormals();
  return geo;
}

function createFeedbackRingObject() {
  const geo = new THREE.PlaneGeometry(3.4, 3.4);
  geo.rotateX(-Math.PI / 2);

  const uniforms = {
    uProgress: { value: 1.0 },
    uColor: { value: new THREE.Color(0x10b981) },
    uActive: { value: 0.0 },
  };

  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    depthTest: false,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uProgress;
      uniform vec3 uColor;
      uniform float uActive;
      varying vec2 vUv;
      void main() {
        if (uActive < 0.01) discard;
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;
        float expandR = mix(0.14, 0.92, 1.0 - pow(1.0 - uProgress, 2.4));
        float ring1 = smoothstep(expandR - 0.085, expandR, r) * (1.0 - smoothstep(expandR, expandR + 0.075, r));
        float ring2 = smoothstep(0.22, 0.28, r) * (1.0 - smoothstep(0.28, 0.35, r));
        float core = exp(-r * r * 14.0) * 0.52;
        float fadeOut = 1.0 - smoothstep(0.55, 1.0, uProgress);
        float alpha = clamp((ring1 * 0.95 + ring2 * 0.65 + core) * fadeOut * uActive, 0.0, 1.0);
        if (alpha < 0.008) discard;
        gl_FragColor = vec4(mix(uColor, vec3(1.0), ring1 * 0.24), alpha);
      }
    `,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.visible = false;
  mesh.renderOrder = 50;
  mesh.name = 'Discovery_Feedback_Ring';
  return { mesh, uniforms, geo, mat };
}

// =============================================================================
// 2. COMPLETE 3D ATMOSPHERE, PLUMES, SMOG, INVERSION CAP & OVERLAY MANAGER
// =============================================================================

export function createAtmosphereSystem({ scene, meta, sampleTerrainAtGeo }) {
  const rootGroup = new THREE.Group();
  rootGroup.name = 'Atmosphere3D';
  scene.add(rootGroup);

  const numSteps = meta.atmosphereSteps?.length || 33;
  const basinFloorZ = meta.bounds?.basinFloorZ ?? 0.35;
  const basinSemiX = meta.bounds?.basinSemiX ?? 4.05;
  const basinSemiY = meta.bounds?.basinSemiY ?? 2.65;

  const layers = {
    inversionLid: true,
    katabaticArrows: true,
    smog: true,
    labels: true,
  };

  let atm = evaluateAtmosphere(meta, 0, null, 0);
  let elapsedSec = 0;

  // ---------------------------------------------------------------------------
  // A. REAL-TIME 60 FPS VOLUMETRIC SMOKE PLUME & COOLING-TOWER STEAM ENGINE
  //    Single-draw-call camera-facing InstancedMesh (420 puffs -> <0.15ms GPU!)
  // ---------------------------------------------------------------------------
  const stacks = meta.industrial?.smokestacks || [];
  const towers = meta.industrial?.cooling_towers || [];
  const PUFFS_PER_STACK = 84;
  const PUFFS_PER_TOWER = 30;
  const TOTAL_PUFFS = stacks.length * PUFFS_PER_STACK + towers.length * PUFFS_PER_TOWER;

  const smokeTex = createSmokePuffTexture();
  const puffBaseGeo = new THREE.PlaneGeometry(1.0, 1.0);
  const puffOpacityAttr = new Float32Array(TOTAL_PUFFS);
  const puffSpinAttr = new Float32Array(TOTAL_PUFFS);
  puffBaseGeo.setAttribute('aOpacity', new THREE.InstancedBufferAttribute(puffOpacityAttr, 1));
  puffBaseGeo.setAttribute('aSpin', new THREE.InstancedBufferAttribute(puffSpinAttr, 1));

  const puffMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: {
      uMap: { value: smokeTex },
    },
    vertexShader: /* glsl */ `
      attribute float aOpacity;
      attribute float aSpin;
      varying vec2 vUv;
      varying float vOpacity;
      varying vec3 vColor;

      void main() {
        vUv = uv;
        vOpacity = aOpacity;
        #ifdef USE_INSTANCING_COLOR
          vColor = instanceColor;
        #else
          vColor = vec3(0.85);
        #endif

        // Extract billboard center & uniform scale from instanceMatrix
        vec3 centerW = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
        float scaleX = length(vec3(instanceMatrix[0][0], instanceMatrix[0][1], instanceMatrix[0][2]));
        float scaleY = length(vec3(instanceMatrix[1][0], instanceMatrix[1][1], instanceMatrix[1][2]));

        // Rotate local quad in screen plane for organic curling smoke clouds
        float c = cos(aSpin);
        float s = sin(aSpin);
        vec2 rotP = vec2(position.x * c - position.y * s, position.x * s + position.y * c) * vec2(scaleX, scaleY);

        vec4 mvCenter = viewMatrix * vec4(centerW, 1.0);
        mvCenter.xy += rotP;
        gl_Position = projectionMatrix * mvCenter;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap;
      varying vec2 vUv;
      varying float vOpacity;
      varying vec3 vColor;

      void main() {
        if (vOpacity < 0.008) discard;
        vec4 tex = texture2D(uMap, vUv);
        float alpha = tex.a * vOpacity;
        if (alpha < 0.006) discard;
        gl_FragColor = vec4(vColor * tex.rgb, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });

  const puffMesh = new THREE.InstancedMesh(puffBaseGeo, puffMat, TOTAL_PUFFS);
  puffMesh.name = 'Smoke_Plume_Particles';
  puffMesh.frustumCulled = false;
  puffMesh.renderOrder = 18;
  rootGroup.add(puffMesh);

  // Deterministic PRNG for smooth organic smoke turbulence
  let rngState = 20261155;
  function rand() {
    rngState = (rngState * 1664525 + 1013904223) >>> 0;
    return rngState / 4294967296;
  }

  // Particle records
  const puffs = [];
  for (let sIdx = 0; sIdx < stacks.length; sIdx++) {
    const st = stacks[sIdx];
    for (let k = 0; k < PUFFS_PER_STACK; k++) {
      const life = 7.2 + rand() * 3.8;
      puffs.push({
        isSteam: false,
        srcX: st.x,
        srcY: st.y,
        srcZ: st.z_top + 0.03,
        x: st.x,
        y: st.y,
        z: st.z_top + 0.03,
        age: (k / PUFFS_PER_STACK) * life,
        maxAge: life,
        seed: rand() * 100.0,
        spin: rand() * Math.PI * 2,
        spinRate: (rand() - 0.5) * 0.55,
        latBias: (rand() - 0.5) * 2.0,
        buoyMult: 0.88 + rand() * 0.28,
      });
    }
  }
  for (let tIdx = 0; tIdx < towers.length; tIdx++) {
    const tw = towers[tIdx];
    for (let k = 0; k < PUFFS_PER_TOWER; k++) {
      const life = 4.6 + rand() * 2.2;
      puffs.push({
        isSteam: true,
        srcX: tw.x,
        srcY: tw.y,
        srcZ: tw.z + tw.height + 0.02,
        x: tw.x,
        y: tw.y,
        z: tw.z + tw.height + 0.02,
        age: (k / PUFFS_PER_TOWER) * life,
        maxAge: life,
        seed: rand() * 100.0,
        spin: rand() * Math.PI * 2,
        spinRate: (rand() - 0.5) * 0.4,
        latBias: (rand() - 0.5) * 1.4,
        buoyMult: 0.72 + rand() * 0.22,
      });
    }
  }

  // Pre-seed particles into steady-state spatial distribution at startup
  const dummyMat = new THREE.Matrix4();
  const dummyPos = new THREE.Vector3();
  const dummyQuat = new THREE.Quaternion();
  const dummyScale = new THREE.Vector3();
  const tmpColor = new THREE.Color();

  // Reusable color stops for live filter & diurnal smoke tinting
  const colSmokeDirtyDay = new THREE.Color(0x6e6254);
  const colSmokeDirtyDawn = new THREE.Color(0x524234);
  const colSmokeCleanDay = new THREE.Color(0xdce5ee);
  const colSmokeCleanDawn = new THREE.Color(0x9fb0c2);
  const colSteamDay = new THREE.Color(0xeef5fb);
  const colSteamDawn = new THREE.Color(0xb8c8da);
  const tmpSmokeBase = new THREE.Color();
  const tmpSmokeClean = new THREE.Color();

  function resetPuff(p, initialPhase = 0) {
    p.age = initialPhase * p.maxAge;
    p.x = p.srcX + (rand() - 0.5) * (p.isSteam ? 0.14 : 0.05);
    p.y = p.srcY + (rand() - 0.5) * (p.isSteam ? 0.14 : 0.05);
    p.z = p.srcZ;
  }

  function stepSmokeParticles(dt, isPrewarm = false) {
    const invStr = atm.inversion_strength;
    const lidZ = atm.z_lid_bu;
    const windKmh = atm.wind_kmh;
    const filtRatio = clamp(atm.filter_pct / 85.0, 0, 1);
    const nightMix = atm.night_factor;

    // Horizontal advection velocity (+X toward city and eastern wind saddle!)
    // Even in calm S3 inversion (1.5 km/sa), gentle katabatic/thermal gravity-current spreads
    // smoke horizontally eastward across the city beneath the warm lid!
    const windNorm = clamp(windKmh / 26.0, 0, 1.35);
    const capActive = smootherstep(0.18, 0.72, invStr);

    // Compute live smoke base tint (responds dynamically to filterPct AND diurnal mood!)
    tmpSmokeBase.copy(colSmokeDirtyDay).lerp(colSmokeDirtyDawn, nightMix * 0.8);
    tmpSmokeClean.copy(colSmokeCleanDay).lerp(colSmokeCleanDawn, nightMix * 0.75);
    const filterTintMix = clamp(filtRatio * 0.92 + (1.0 - capActive) * 0.28, 0, 1);
    const liveSmokeCol = tmpColor.copy(tmpSmokeBase).lerp(tmpSmokeClean, filterTintMix);

    // Filter dramatically lowers industrial smoke opacity (steam stays clean soft white)
    const stackOpacityGain = (1.0 - 0.74 * filtRatio) * (layers.smog ? 1.0 : 0.45);
    const steamCol = new THREE.Color().copy(colSteamDay).lerp(colSteamDawn, nightMix * 0.75);

    const safeDt = Math.min(Math.max(dt, 0.001), 0.08);

    for (let i = 0; i < TOTAL_PUFFS; i++) {
      const p = puffs[i];
      p.age += safeDt;
      if (p.age >= p.maxAge) {
        resetPuff(p, 0);
      }

      const lifeT = p.age / p.maxAge; // 0..1

      // --- Physical Buoyancy vs Thermal Inversion Lid ---
      const capCeiling = Math.max(basinFloorZ + 0.65, lidZ - 0.06);
      const distToLid = capCeiling - p.z;

      // Buoyant vertical velocity: rises freely above mountain rim in S1/S4;
      // hits the warm ceiling sharply in S2/S3 and flattens horizontally beneath z_lid!
      let vz;
      if (capActive > 0.1 && distToLid < 0.35) {
        // Soft thermal rebound & horizontal pancake trapping right under the warm inversion lid!
        const approach = clamp(distToLid / 0.35, -0.5, 1.0);
        vz = approach * 0.42 * p.buoyMult * (1.0 - capActive * 0.88);
        if (p.z > capCeiling) {
          p.z = capCeiling - 0.02 * (p.z - capCeiling);
          vz = Math.min(vz, -0.04);
        }
      } else {
        // Free buoyant plume climb: rises boldly above alpine rim in S1 normal mixing!
        const freeRise = (p.isSteam ? 0.62 : 1.06) * p.buoyMult * (1.0 - 0.36 * lifeT);
        vz = freeRise * (1.0 - 0.34 * clamp(windNorm, 0, 1));
      }

      // --- Horizontal Advection & Thermal Gravity-Current Spreading ---
      // Base +X wind advection + trapped horizontal pancake spread across the urban city!
      const trappedSpread = capActive * smootherstep(0.18, 0.45, lifeT);
      let vx = 0.24 + windNorm * 1.48 + trappedSpread * 0.62;
      // Subtle swirling eddies + lateral widening across the bowl floor when trapped
      const swirl = Math.sin(elapsedSec * 0.85 + p.seed + lifeT * 4.5);
      let vy =
        p.latBias * (0.08 + trappedSpread * 0.36 + lifeT * 0.14) +
        swirl * (0.09 + trappedSpread * 0.12);

      // Gentle funneling toward the sheltered eastern wind saddle (Y ~ 0) when blowing out in S4 / high wind
      if (p.x > 2.2 && windNorm > 0.45) {
        vy += -p.y * 0.22 * windNorm;
        // Lift gently over the +X saddle crest (~1.45 BU) so smoke pours right over the pass!
        const groundSample = sampleTerrainAtGeo ? sampleTerrainAtGeo(clamp(p.x, -9.8, 9.8), clamp(p.y, -6.8, 6.8)) : null;
        if (groundSample && p.z < groundSample.z + 0.32) {
          vz = Math.max(vz, 0.55);
        }
      }

      // Softly confine trapped S3 smoke inside the encircling mountain bowl walls
      if (capActive > 0.4 && windNorm < 0.45) {
        const rEll = Math.hypot(p.x / (basinSemiX * 0.96), p.y / (basinSemiY * 0.92));
        if (rEll > 0.88) {
          const push = (rEll - 0.88) * 1.6;
          vx -= (p.x / basinSemiX) * push;
          vy -= (p.y / basinSemiY) * push;
        }
      }

      p.x += vx * safeDt;
      p.y += vy * safeDt;
      p.z += vz * safeDt;
      p.spin += p.spinRate * safeDt;

      // Keep above ground floor
      if (p.z < basinFloorZ + 0.14) p.z = basinFloorZ + 0.14;

      if (!isPrewarm) {
        // Larger, softer overlapping billowing puffs -> seamless continuous volumetric plume (zero polka-dots!)
        const baseSz = p.isSteam ? 0.34 : 0.28;
        const growSz = p.isSteam ? 0.95 : 1.65 + trappedSpread * 0.72;
        const sz = baseSz + growSz * Math.pow(lifeT, 0.70);

        // Smooth birth & dissipation opacity envelope calibrated for dense billowy overlap
        const env = smootherstep(0.0, 0.12, lifeT) * (1.0 - smootherstep(0.55, 1.0, lifeT));
        const op = p.isSteam
          ? env * 0.24 * (1.0 - 0.25 * windNorm)
          : env * (0.32 + 0.16 * capActive) * stackOpacityGain;

        dummyPos.set(p.x, p.z, -p.y);
        dummyScale.set(sz, sz * (1.0 - 0.24 * trappedSpread), 1.0);
        dummyMat.compose(dummyPos, dummyQuat, dummyScale);
        puffMesh.setMatrixAt(i, dummyMat);
        puffMesh.setColorAt(i, p.isSteam ? steamCol : liveSmokeCol);
        puffOpacityAttr[i] = clamp(op, 0, 0.62);
        puffSpinAttr[i] = p.spin;
      }
    }

    if (!isPrewarm) {
      puffMesh.instanceMatrix.needsUpdate = true;
      if (puffMesh.instanceColor) puffMesh.instanceColor.needsUpdate = true;
      puffBaseGeo.attributes.aOpacity.needsUpdate = true;
      puffBaseGeo.attributes.aSpin.needsUpdate = true;
    }
  }

  // Pre-warm particles for 5 seconds so initial render frame already shows mature rising plumes!
  for (let step = 0; step < 85; step++) {
    stepSmokeParticles(0.06, step < 84);
  }

  // ---------------------------------------------------------------------------
  // B. VOLUMETRIC MULTI-SLICE BASIN SMOG BLANKET + RAYCAST PROXY
  // ---------------------------------------------------------------------------
  const smogGroup = new THREE.Group();
  smogGroup.name = 'Basin_Smog_Group';
  rootGroup.add(smogGroup);

  const smogPack = createBasinSmogMaterial();
  const NUM_SMOG_LAYERS = 6;
  const smogSlices = [];
  const smogPlaneGeo = new THREE.PlaneGeometry(11.6, 8.2, 1, 1);
  smogPlaneGeo.rotateX(-Math.PI / 2);

  for (let i = 0; i < NUM_SMOG_LAYERS; i++) {
    // Encode layer height fraction [0..1] into vertex uv.y for volumetric depth variation
    const g = smogPlaneGeo.clone();
    const uvAttr = g.attributes.uv;
    const hNorm = i / Math.max(NUM_SMOG_LAYERS - 1, 1);
    for (let k = 0; k < uvAttr.count; k++) {
      uvAttr.setY(k, hNorm);
    }
    const m = new THREE.Mesh(g, smogPack.material);
    m.renderOrder = 14 + i * 0.1;
    m.frustumCulled = false;
    smogGroup.add(m);
    smogSlices.push({ mesh: m, geo: g, hNorm });
  }
  smogPlaneGeo.dispose();

  // Invisible lightweight raycast target representing the trapped basin smog pool
  const smogHitGeo = new THREE.CylinderGeometry(3.8, 3.6, 0.65, 24);
  smogHitGeo.scale(1.12, 1.0, 0.72);
  const invisibleHitMat = new THREE.MeshBasicMaterial({ visible: false });
  const smogHitMesh = new THREE.Mesh(smogHitGeo, invisibleHitMat);
  smogHitMesh.name = 'Smog_Pool_Hit';
  smogHitMesh.position.set(0.35, basinFloorZ + 0.55, 0.0);
  rootGroup.add(smogHitMesh);

  // ---------------------------------------------------------------------------
  // C. TRANSLUCENT GLOWING THERMAL INVERSION LID ("Sıcaklık Terselmesi Kapağı")
  // ---------------------------------------------------------------------------
  const lidPack = createInversionLidMaterial();
  // Gently convex elliptical thermal cap spanning the tectonic bowl at z_lid
  const lidGeo = new THREE.PlaneGeometry(11.8, 8.2, 36, 28);
  lidGeo.rotateX(-Math.PI / 2);
  {
    const pos = lidGeo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const px = pos.getX(i);
      const pz = pos.getZ(i);
      const r2 = (px / 5.45) ** 2 + (pz / 3.75) ** 2;
      // Subtle shallow dome (+0.12 BU at center) so it reads clearly from every angle
      const dome = Math.max(0, 1.0 - r2) * 0.11;
      pos.setY(i, dome);
    }
    lidGeo.computeVertexNormals();
  }
  const lidMesh = new THREE.Mesh(lidGeo, lidPack.material);
  lidMesh.name = 'Inversion_Lid_Mesh';
  lidMesh.position.set(0.15, 1.65, 0.0);
  lidMesh.renderOrder = 22;
  rootGroup.add(lidMesh);

  // ---------------------------------------------------------------------------
  // D. ANIMATED KATABATIC COLD-AIR SLOPE ARROWS + SADDLE DISPERSION WIND ARROWS
  // ---------------------------------------------------------------------------
  const katabaticGroup = new THREE.Group();
  katabaticGroup.name = 'Katabatic_Arrows_Group';
  rootGroup.add(katabaticGroup);

  const windDispGroup = new THREE.Group();
  windDispGroup.name = 'Wind_Dispersion_Arrows_Group';
  rootGroup.add(windDispGroup);

  const arrowGeo = buildFlowArrowGeometry();
  const katArrowMat = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    emissive: 0x0284c7,
    emissiveIntensity: 0.62,
    roughness: 0.28,
    metalness: 0.08,
    transparent: true,
    opacity: 0.92,
  });
  const windArrowMat = new THREE.MeshStandardMaterial({
    color: 0x5eead4,
    emissive: 0x0d9488,
    emissiveIntensity: 0.45,
    roughness: 0.30,
    metalness: 0.06,
    transparent: true,
    opacity: 0.85,
  });

  // Pre-build 2 gliding arrows along each of the 8 radial mountain gully katabatic paths
  const katPaths = (meta.katabaticPaths || []).map((kp) => {
    const pts = kp.points || [];
    const worldPts = pts.map(([gx, gy, gz]) => geoToWorld(gx, gy, gz + 0.08));
    // Cumulative arc length along path
    const cumS = [0];
    for (let i = 1; i < worldPts.length; i++) {
      cumS.push(cumS[i - 1] + worldPts[i].distanceTo(worldPts[i - 1]));
    }
    return {
      id: kp.id,
      worldPts,
      cumS,
      totalLen: Math.max(cumS[cumS.length - 1], 0.1),
    };
  });

  const katArrows = [];
  for (let pIdx = 0; pIdx < katPaths.length; pIdx++) {
    for (let slot = 0; slot < 2; slot++) {
      const m = new THREE.Mesh(arrowGeo, katArrowMat);
      m.renderOrder = 24;
      katabaticGroup.add(m);
      katArrows.push({ mesh: m, pathIdx: pIdx, phaseOff: slot * 0.5 + (pIdx % 3) * 0.14 });
    }
  }

  // 6 high-altitude / saddle dispersion wind arrows sweeping eastward (+X) out over the mountain pass
  const windStreamY = [-1.4, -0.5, 0.35, 1.15, -0.1, 0.65];
  const windArrows = [];
  for (let i = 0; i < 6; i++) {
    const m = new THREE.Mesh(arrowGeo, windArrowMat);
    m.renderOrder = 24;
    windDispGroup.add(m);
    windArrows.push({
      mesh: m,
      gy: windStreamY[i],
      phaseOff: i / 6,
      altOff: i < 4 ? 0.55 : 1.05,
    });
  }

  const tmpPtA = new THREE.Vector3();
  const tmpPtB = new THREE.Vector3();
  const tmpDir = new THREE.Vector3();
  const tmpUp = new THREE.Vector3(0, 1, 0);
  const tmpRotMat = new THREE.Matrix4();
  const tmpRight = new THREE.Vector3();
  const tmpOrthoUp = new THREE.Vector3();

  function orientMeshAlongDir(mesh, dir) {
    tmpDir.copy(dir).normalize();
    tmpRight.crossVectors(tmpUp, tmpDir);
    if (tmpRight.lengthSq() < 1e-5) tmpRight.set(0, 0, 1);
    else tmpRight.normalize();
    tmpOrthoUp.crossVectors(tmpDir, tmpRight).normalize();
    // Arrow geometry points along local +X, up is +Y, side is +Z
    tmpRotMat.makeBasis(tmpDir, tmpOrthoUp, tmpRight.negate());
    mesh.quaternion.setFromRotationMatrix(tmpRotMat);
  }

  function updateKatabaticAndWindArrows() {
    const katStr = atm.katabatic_strength;
    const showKat = layers.katabaticArrows && katStr > 0.06;
    katabaticGroup.visible = showKat;

    if (showKat) {
      const baseScale = (0.72 + 0.34 * katStr) * smootherstep(0.06, 0.32, katStr);
      katArrowMat.opacity = clamp(0.35 + 0.60 * katStr, 0.2, 0.94);

      for (const ka of katArrows) {
        const path = katPaths[ka.pathIdx];
        if (!path || path.worldPts.length < 2) continue;

        const t = (elapsedSec * 0.22 + ka.phaseOff) % 1.0;
        const sTarget = t * path.totalLen;

        let idx = 0;
        while (idx < path.cumS.length - 2 && path.cumS[idx + 1] < sTarget) idx++;
        const segLen = Math.max(path.cumS[idx + 1] - path.cumS[idx], 1e-5);
        const f = clamp((sTarget - path.cumS[idx]) / segLen, 0, 1);

        tmpPtA.lerpVectors(path.worldPts[idx], path.worldPts[idx + 1], f);
        tmpPtB.subVectors(path.worldPts[idx + 1], path.worldPts[idx]);

        const edgeFade = smootherstep(0.0, 0.14, t) * (1.0 - smootherstep(0.82, 1.0, t));
        const sc = baseScale * edgeFade;
        if (sc < 0.03) {
          ka.mesh.visible = false;
          continue;
        }
        ka.mesh.visible = true;
        ka.mesh.position.copy(tmpPtA);
        orientMeshAlongDir(ka.mesh, tmpPtB);
        ka.mesh.scale.set(sc, sc, sc);
      }
    }

    // Upper / saddle dispersion wind arrows appear when wind is strong & inversion is weak/broken
    const windDispStrength =
      smootherstep(8.5, 22.0, atm.wind_kmh) * (1.0 - smootherstep(0.25, 0.65, atm.inversion_strength));
    const showWind = layers.katabaticArrows && windDispStrength > 0.08;
    windDispGroup.visible = showWind;

    if (showWind) {
      windArrowMat.opacity = clamp(0.25 + 0.65 * windDispStrength, 0, 0.88);
      const speed = 0.16 + 0.18 * clamp(atm.wind_kmh / 30.0, 0, 1.2);
      for (const wa of windArrows) {
        const t = (elapsedSec * speed + wa.phaseOff) % 1.0;
        const gx = -3.8 + t * 12.2; // flows from industrial zone across city and out over +X saddle!
        const gy = wa.gy * (1.0 - 0.55 * smootherstep(2.5, 7.5, gx)); // funnels smoothly through saddle!
        const ground = sampleTerrainAtGeo ? sampleTerrainAtGeo(clamp(gx, -9.5, 9.5), clamp(gy, -6.5, 6.5)) : null;
        const gz = Math.max((ground ? ground.z : basinFloorZ) + 0.48, basinFloorZ + wa.altOff + 0.65 * smootherstep(1.5, 6.5, gx));

        const gx2 = gx + 0.35;
        const gy2 = wa.gy * (1.0 - 0.55 * smootherstep(2.5, 7.5, gx2));
        const ground2 = sampleTerrainAtGeo ? sampleTerrainAtGeo(clamp(gx2, -9.5, 9.5), clamp(gy2, -6.5, 6.5)) : null;
        const gz2 = Math.max((ground2 ? ground2.z : basinFloorZ) + 0.48, basinFloorZ + wa.altOff + 0.65 * smootherstep(1.5, 6.5, gx2));

        const edgeFade = smootherstep(0.0, 0.15, t) * (1.0 - smootherstep(0.82, 1.0, t));
        const sc = (0.85 + 0.35 * windDispStrength) * edgeFade;
        if (sc < 0.03) {
          wa.mesh.visible = false;
          continue;
        }
        wa.mesh.visible = true;
        wa.mesh.position.set(gx, gz, -gy);
        tmpPtB.set(gx2 - gx, gz2 - gz, -(gy2 - gy));
        orientMeshAlongDir(wa.mesh, tmpPtB);
        wa.mesh.scale.set(sc, sc, sc);
      }
    }
  }

  // ---------------------------------------------------------------------------
  // E. 3D DISCOVERY FEEDBACK RING
  // ---------------------------------------------------------------------------
  const feedback = createFeedbackRingObject();
  rootGroup.add(feedback.mesh);

  let fbActive = false;
  let fbElapsed = 0;
  let fbDuration = 1.45;

  function showFeedbackRing(gx, gy, gz, status = 'success') {
    let colHex = 0x10b981;
    let dur = 1.45;
    if (status === 'miss') {
      colHex = 0xf97316;
      dur = 1.05;
    } else if (status === 'hint') {
      colHex = 0x38bdf8;
      dur = 2.15;
    }
    feedback.uniforms.uColor.value.setHex(colHex);
    feedback.uniforms.uProgress.value = 0.0;
    feedback.uniforms.uActive.value = 1.0;
    feedback.mesh.position.set(gx, gz + 0.14, -gy);
    feedback.mesh.visible = true;
    fbActive = true;
    fbElapsed = 0;
    fbDuration = dur;
  }

  function updateFeedbackRing(dt) {
    if (!fbActive) return;
    fbElapsed += dt;
    const p = fbElapsed / fbDuration;
    if (p >= 1.0) {
      fbActive = false;
      feedback.mesh.visible = false;
      feedback.uniforms.uActive.value = 0.0;
    } else {
      feedback.uniforms.uProgress.value = p;
    }
  }

  // ---------------------------------------------------------------------------
  // F. LIVE 3D-TO-2D HOTSPOT PROJECTION
  // ---------------------------------------------------------------------------
  const hotspotDefs = meta.hotspots?.definitions || [];
  const hotspotPosPerStep = meta.hotspots?.positionsPerStep || [];
  const tmpProj = new THREE.Vector3();

  function projectGeoPoint(camera, width, height, gx, gy, gz) {
    geoToWorld(gx, gy, gz, tmpProj);
    tmpProj.project(camera);
    const inFront = tmpProj.z >= -1.0 && tmpProj.z <= 1.0;
    const x = (tmpProj.x * 0.5 + 0.5) * width;
    const y = (-tmpProj.y * 0.5 + 0.5) * height;
    const inBounds = x >= -40 && x <= width + 40 && y >= -40 && y <= height + 40;
    return {
      x,
      y,
      visible: inFront && inBounds,
      inFront,
      ndcX: tmpProj.x,
      ndcY: tmpProj.y,
      ndcZ: tmpProj.z,
    };
  }

  function getProjectedHotspots(camera, width, height) {
    const posStep = clamp(atm.u * (numSteps - 1), 0, numSteps - 1);
    const k0 = Math.floor(posStep);
    const k1 = Math.min(k0 + 1, numSteps - 1);
    const frac = posStep - k0;

    const p0 = hotspotPosPerStep[k0] || {};
    const p1 = hotspotPosPerStep[k1] || {};
    const activeStage = atm.stage;

    const out = [];
    for (const def of hotspotDefs) {
      const a = p0[def.id];
      const b = p1[def.id];
      if (!a && !b) continue;
      const v0 = a || b;
      const v1 = b || a;

      let gx = v0[0] + (v1[0] - v0[0]) * frac;
      let gy = v0[1] + (v1[1] - v0[1]) * frac;
      let gz = v0[2] + (v1[2] - v0[2]) * frac;

      // Sync dynamic vertical positions with live wind/filter physics!
      if (def.id === 'inversion_lid') {
        gz = Math.min(atm.z_lid_bu + 0.16, 2.55);
      } else if (def.id === 'rising_plume') {
        gz = clamp(atm.plume_cap_z_bu * 0.62, basinFloorZ + 0.95, 3.0);
      }

      // Curated per-stage visibility to keep viewport crisp & overlap-free
      let stageMatch = Array.isArray(def.stages)
        ? def.stages.includes(activeStage)
        : def.primaryStage === activeStage;

      // Avoid overcrowding S3 with redundant secondary pills; keep core S3 story crystal clear
      if (activeStage === 3 && def.id === 'basin_rim') stageMatch = false;
      if (activeStage === 2 && def.id === 'cold_pool') stageMatch = false;
      // Hide inversion_lid / smog_pool pins when live student mitigation breaks them!
      if (def.id === 'inversion_lid' && (!layers.inversionLid || atm.lid_visibility < 0.18)) {
        stageMatch = false;
      }
      if (def.id === 'smog_pool' && (!layers.smog || atm.smog_density < 0.18)) {
        stageMatch = false;
      }
      if (def.id === 'katabatic_slope' && (!layers.katabaticArrows || atm.katabatic_strength < 0.16)) {
        stageMatch = false;
      }

      const proj = projectGeoPoint(camera, width, height, gx, gy, gz + 0.15);
      const isVisible = layers.labels && stageMatch && proj.visible;

      out.push({
        id: def.id,
        label: def.label,
        shortDesc: def.shortDesc || '',
        stage: def.primaryStage ?? (def.stages ? def.stages[0] : 1),
        stages: def.stages || [def.primaryStage ?? 1],
        x: proj.x,
        y: proj.y,
        screenX: proj.x,
        screenY: proj.y,
        visible: isVisible,
        inFront: proj.inFront,
        ndcX: proj.ndcX,
        ndcY: proj.ndcY,
        ndcZ: proj.ndcZ,
        geoPos: [gx, gy, gz],
        geo: { x: gx, y: gy, z: gz },
      });
    }
    return out;
  }

  // ---------------------------------------------------------------------------
  // G. STATE SYNC & 60 FPS FRAME UPDATE
  // ---------------------------------------------------------------------------
  function applyAtmosphere(nextAtm) {
    atm = nextAtm;

    // 1. Update volumetric basin smog blanket height & density
    const lidY = clamp(atm.z_lid_bu, basinFloorZ + 0.75, 2.35);
    const smogSpan = Math.max(0.45, lidY - (basinFloorZ + 0.12) - 0.08);
    const showSmog = layers.smog && atm.smog_density > 0.02;
    smogGroup.visible = showSmog;
    smogHitMesh.visible = showSmog && atm.smog_density > 0.22;
    smogHitMesh.position.y = basinFloorZ + 0.12 + smogSpan * 0.5;

    smogPack.uniforms.uDensity.value = atm.smog_density;
    smogPack.uniforms.uWindSpeed.value = clamp(atm.wind_kmh / 26.0, 0, 1.3);
    smogPack.uniforms.uNightMix.value = atm.night_factor;

    for (const sl of smogSlices) {
      sl.mesh.position.set(0.25, basinFloorZ + 0.14 + sl.hNorm * smogSpan, 0.0);
      // Higher smog layers widen slightly to hug the bowl valley walls cleanly
      const scaleW = 0.84 + 0.24 * sl.hNorm;
      sl.mesh.scale.set(scaleW, 1.0, scaleW);
    }

    // 2. Update translucent thermal inversion lid height, bowl-hug radius, & opacity
    const showLid = layers.inversionLid && atm.lid_visibility > 0.02;
    lidMesh.visible = showLid;
    lidPack.uniforms.uStrength.value = atm.lid_visibility;
    lidMesh.position.set(0.15, clamp(atm.z_lid_bu, 1.0, 2.85), 0.0);
    const lidGrow = 0.90 + 0.14 * clamp((atm.z_lid_bu - 1.2) / 1.5, 0, 1);
    lidMesh.scale.set(lidGrow, 1.0, lidGrow);
  }

  function setLayerVisibility(partial = {}) {
    if (typeof partial.inversionLid === 'boolean') layers.inversionLid = partial.inversionLid;
    if (typeof partial.katabaticArrows === 'boolean') layers.katabaticArrows = partial.katabaticArrows;
    if (typeof partial.smog === 'boolean') layers.smog = partial.smog;
    if (typeof partial.labels === 'boolean') layers.labels = partial.labels;
    applyAtmosphere(atm);
  }

  function getLayerVisibility() {
    return { ...layers };
  }

  function update(dt) {
    const safeDt = Math.min(Math.max(dt, 0), 0.08);
    elapsedSec += safeDt;

    smogPack.uniforms.uTime.value = elapsedSec;
    lidPack.uniforms.uTime.value = elapsedSec;

    stepSmokeParticles(safeDt, false);
    updateKatabaticAndWindArrows();
    updateFeedbackRing(safeDt);
  }

  function getPickables() {
    const list = [];
    if (lidMesh.visible && atm.lid_visibility > 0.22) list.push(lidMesh);
    if (smogHitMesh.visible && atm.smog_density > 0.22) list.push(smogHitMesh);
    return list;
  }

  function dispose() {
    scene.remove(rootGroup);
    puffBaseGeo.dispose();
    puffMat.dispose();
    smokeTex.dispose();
    for (const sl of smogSlices) sl.geo.dispose();
    smogPack.material.dispose();
    smogHitGeo.dispose();
    invisibleHitMat.dispose();
    lidGeo.dispose();
    lidPack.material.dispose();
    arrowGeo.dispose();
    katArrowMat.dispose();
    windArrowMat.dispose();
    feedback.geo.dispose();
    feedback.mat.dispose();
  }

  applyAtmosphere(atm);

  return {
    applyAtmosphere,
    setLayerVisibility,
    getLayerVisibility,
    update,
    showFeedbackRing,
    projectGeoPoint,
    getProjectedHotspots,
    getPickables,
    getAtmosphere: () => atm,
    dispose,
  };
}
