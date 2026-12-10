/**
 * meteo_engine3d.js — Exact 1:1 Atmospheric Thermodynamics & 3-Regime 3D Weather Engine for
 * Yamaç–Cephe–Yükselim Yağışı ve Föhn Rüzgârı 3B Tüneli (COĞ.9.3.2).
 *
 * Exports:
 *  - geoToWorld, worldToGeo
 *  - evaluateOrographicPhysics, sampleOrographicProbe (1:1 with scripts/config.py)
 *  - evaluateFrontalPhysics, sampleFrontalProbe       (1:1 with scripts/config.py)
 *  - evaluateConvectivePhysics, sampleConvectiveProbe (1:1 with scripts/config.py)
 *  - createOrographicSystems(...)   — Coastal sea, towns, dynamic LCL cloud deck, rain/snow, humid+Föhn streamlines
 *  - createFrontalSystems(...)      — Translucent cold wedge, Cephe Hattı, warm streamlines, inclined cloud deck, rain
 *  - createConvectiveSystems(...)   — Thermal updrafts, dynamic towering Cb anvil cloud, rain shaft, lightning core
 *  - createAtmosphereProbe(...)     — Interactive 3D temperature/humidity sonde + laser drop-line + ground crosshair
 *  - createFeedbackRing(scene)      — Animated 3D click discovery feedback ring
 */

import * as THREE from 'three';
import {
  createCoastalSeaSurfaceMaterial,
  createSeaCutawayMaterial,
  createVolumetricCloudMaterial,
  createAirMassWedgeMaterial,
  createLclPlaneMaterial,
} from './shaders.js';

// =============================================================================
// 1. COORDINATES & MATH UTILITIES
// =============================================================================

export function geoToWorld(gx, gy, gz, target = new THREE.Vector3()) {
  return target.set(gx, gz, -gy);
}

export function worldToGeo(wx, wy, wz) {
  return { x: wx, y: -wz, z: wy };
}

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function wrap01(v) {
  const m = ((v % 1.0) + 1.0) % 1.0;
  return clamp(m, 0.001, 0.999);
}

function round1(v) {
  return Math.round(v * 10) / 10;
}

function round3(v) {
  return Math.round(v * 1000) / 1000;
}

function round4(v) {
  return Math.round(v * 10000) / 10000;
}

function smootherstep(e0, e1, x) {
  const t = clamp((x - e0) / Math.max(e1 - e0, 1e-6), 0.0, 1.0);
  return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

function magnusEs(tempC) {
  return 6.1094 * Math.exp((17.625 * tempC) / (243.04 + tempC));
}

function seededRand(seed) {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function tagFeature(obj, featureId) {
  obj.traverse((child) => {
    child.userData.pickFeatureId = featureId;
  });
}

function disposeObjectTree(root) {
  const mats = new Set();
  const geos = new Set();
  root.traverse((obj) => {
    if (obj.geometry) geos.add(obj.geometry);
    if (obj.material) {
      if (Array.isArray(obj.material)) obj.material.forEach((m) => mats.add(m));
      else mats.add(obj.material);
    }
  });
  geos.forEach((g) => g.dispose());
  mats.forEach((m) => m.dispose());
}

function setTubeProgress(mesh, reach, tubularSegs, radialSegs) {
  const segs = Math.round(clamp(reach, 0.0, 1.0) * tubularSegs);
  if (segs <= 0) {
    mesh.visible = false;
    mesh.geometry.setDrawRange(0, 0);
  } else {
    mesh.visible = true;
    mesh.geometry.setDrawRange(0, segs * radialSegs * 6);
  }
}

// =============================================================================
// 2. EXACT ATMOSPHERIC THERMODYNAMICS (1:1 WITH scripts/config.py)
// =============================================================================

const DALR_PER_M = 0.01;  // 1.0 °C / 100 m
const SALR_PER_M = 0.005; // 0.5 °C / 100 m

export function evaluateOrographicPhysics(meta, params = {}) {
  const pc = meta?.physicsConstants || {};
  const minH = pc.minMountainM ?? 800.0;
  const maxH = pc.maxMountainM ?? 3200.0;
  const mPerBu = pc.metersPerBUZ ?? 800.0;
  const valleyM = pc.valleyFloorM ?? 220.0;

  const hM = clamp(Number(params.mountainHeightM ?? params.mountain_height_m ?? 2400.0), minH, maxH);
  const t0 = clamp(Number(params.seaTempC ?? params.sea_temp_c ?? 16.0), 4.0, 30.0);
  const rh0 = clamp(Number(params.humidityPct ?? params.humidity_pct ?? 85.0), 35.0, 100.0);

  const tDew = t0 - (100.0 - rh0) / 5.0;
  const zLclM = Math.max(120.0, 125.0 * (t0 - tDew));
  const tLclC = t0 - DALR_PER_M * zLclM;

  let tCrestC;
  let cloudThickM;
  let hasCloud;
  if (hM <= zLclM) {
    tCrestC = t0 - DALR_PER_M * hM;
    cloudThickM = 0.0;
    hasCloud = false;
  } else {
    tCrestC = tLclC - SALR_PER_M * (hM - zLclM);
    cloudThickM = hM - zLclM;
    hasCloud = true;
  }

  let zFreezeM;
  if (t0 <= 0.0) zFreezeM = 0.0;
  else if (tLclC <= 0.0) zFreezeM = t0 / DALR_PER_M;
  else zFreezeM = zLclM + tLclC / SALR_PER_M;

  const tValleyC = tCrestC + DALR_PER_M * (hM - valleyM);
  const tCoast220C = t0 - DALR_PER_M * valleyM;
  const fohnDeltaC = Math.max(0.0, tValleyC - tCoast220C);

  const tDewLee = hasCloud ? tCrestC : tDew - 0.002 * hM;
  const rhValleyPct = clamp(100.0 * (magnusEs(tDewLee) / Math.max(magnusEs(tValleyC), 1e-6)), 8.0, 98.0);

  const precipMmHr = hasCloud ? round1(0.016 * cloudThickM * Math.pow(rh0 / 85.0, 1.15)) : 0.0;
  const hasSnowPrecip = Boolean(hasCloud && hM > zFreezeM + 60.0);
  const snowMeltPct = round1(
    100.0 * smootherstep(0.6, 12.6, fohnDeltaC) * smootherstep(0.0, 10.0, tValleyC)
  );

  let statusTr = 'Bulut Oluşumu Yok (Kuru Akış)';
  if (fohnDeltaC >= 7.5) statusTr = 'Şiddetli Föhn Etkisi (Hızlı Kar Erimesi)';
  else if (fohnDeltaC >= 3.5) statusTr = 'Belirgin Föhn Isınması';
  else if (hasCloud) statusTr = 'Hafif Yamaç Yağışı';

  const zLclBu = round4(zLclM / mPerBu);
  const zFreezeBu = round4(zFreezeM / mPerBu);

  return {
    mode: 'orografik',
    // snake_case (config.py parity)
    mountain_height_m: round1(hM),
    sea_temp_c: round1(t0),
    humidity_pct: round1(rh0),
    dew_point_c: round1(tDew),
    z_lcl_m: round1(zLclM),
    z_lcl_bu: zLclBu,
    t_lcl_c: round1(tLclC),
    z_freeze_m: round1(zFreezeM),
    z_freeze_bu: zFreezeBu,
    t_crest_c: round1(tCrestC),
    t_valley_c: round1(tValleyC),
    t_coast_220m_c: round1(tCoast220C),
    fohn_delta_c: round1(fohnDeltaC),
    rh_valley_pct: round1(rhValleyPct),
    cloud_thick_m: round1(cloudThickM),
    has_cloud: hasCloud,
    has_snow_precip: hasSnowPrecip,
    precip_mm_hr: precipMmHr,
    snow_melt_pct: snowMeltPct,
    fohn_status_tr: statusTr,
    // camelCase aliases
    mountainHeightM: round1(hM),
    seaTempC: round1(t0),
    humidityPct: round1(rh0),
    dewPointC: round1(tDew),
    zLclM: round1(zLclM),
    zLclBu,
    tLclC: round1(tLclC),
    zFreezeM: round1(zFreezeM),
    zFreezeBu,
    tCrestC: round1(tCrestC),
    tValleyC: round1(tValleyC),
    tCoast220mC: round1(tCoast220C),
    fohnDeltaC: round1(fohnDeltaC),
    rhValleyPct: round1(rhValleyPct),
    cloudThickM: round1(cloudThickM),
    hasCloud,
    hasSnowPrecip,
    precipMmHr,
    precipRate: precipMmHr,
    snowMeltPct,
    fohnStatusTr: statusTr,
    statusTr,
  };
}

function interpTransect(xs, vals, x) {
  if (!xs || !vals || xs.length === 0) return 0;
  if (x <= xs[0]) return vals[0];
  const last = xs.length - 1;
  if (x >= xs[last]) return vals[last];
  const f = ((x - xs[0]) / Math.max(xs[last] - xs[0], 1e-6)) * last;
  const i0 = Math.min(last - 1, Math.max(0, Math.floor(f)));
  const t = f - i0;
  return vals[i0] + (vals[i0 + 1] - vals[i0]) * t;
}

export function sampleOrographicProbe(meta, probeX, params = {}, sampleOroY0 = null) {
  const px = clamp(Number(probeX) || 0, -10.5, 10.5);
  const phys = evaluateOrographicPhysics(meta, params);
  const pc = meta?.physicsConstants || {};
  const mPerBu = pc.metersPerBUZ ?? 800.0;
  const valleyM = pc.valleyFloorM ?? 220.0;
  const xCoast = pc.xCoast ?? -5.0;
  const xCrestAtY0 = pc.xCrestAtY0 ?? (pc.xCrest ?? 0.2) + 0.55 * Math.sin(-0.5);
  const xValleyToe = pc.xValleyToe ?? 5.2;

  const hM = phys.mountain_height_m;
  const t0 = phys.sea_temp_c;
  const rh0 = phys.humidity_pct;
  const zLclM = phys.z_lcl_m;
  const tLclC = phys.t_lcl_c;
  const tCrestC = phys.t_crest_c;
  const zFreezeM = phys.z_freeze_m;

  let zTerrRaw;
  if (typeof sampleOroY0 === 'function') {
    zTerrRaw = sampleOroY0(px);
  } else {
    const tr = meta?.orographic?.transectY0;
    const crestBaseZ = meta?.orographic?.crestBaseZ ?? 0.145;
    const zB = interpTransect(tr?.xs, tr?.zBaseBu, px);
    const rN = interpTransect(tr?.xs, tr?.ridgeNorm, px);
    zTerrRaw = zB + (hM / mPerBu - crestBaseZ) * rN;
  }

  const zTerrBu = Math.max(0.0, zTerrRaw);
  const zTerrM = zTerrBu * mPerBu;
  const zProbeM = Math.min(hM + 140.0, Math.max(120.0, zTerrM + 150.0));
  const zProbeBu = zProbeM / mPerBu;

  const isLee = px > xCrestAtY0 + 0.18;

  let tempC;
  let rhPct;
  let inCloud;
  let precipType;
  let zoneId;
  let zoneLabelTr;

  if (px < xCoast - 0.1) {
    tempC = t0 - DALR_PER_M * Math.min(zProbeM, 140.0) * 0.4;
    rhPct = rh0;
    inCloud = false;
    precipType = 'Yok';
    zoneId = 'deniz_nemli';
    zoneLabelTr = 'Deniz Üzeri Nemli Hava';
  } else if (!isLee) {
    if (zProbeM <= zLclM) {
      tempC = t0 - DALR_PER_M * zProbeM;
      const frac = zProbeM / Math.max(zLclM, 1.0);
      rhPct = rh0 + (100.0 - rh0) * frac;
      inCloud = false;
      precipType = 'Yok';
      zoneId = 'ruzgar_ustu_kuru';
      zoneLabelTr = 'Kuru Adyabatik Yükselme (−1,0 °C/100 m)';
    } else {
      tempC = tLclC - SALR_PER_M * (zProbeM - zLclM);
      rhPct = 100.0;
      inCloud = true;
      if (zProbeM >= zFreezeM) {
        precipType = 'Kar';
        zoneId = 'yamac_kar';
        zoneLabelTr = 'Yoğunlaşma Kuşağı — Kar Yağışı';
      } else {
        precipType = 'Yağmur';
        zoneId = 'yamac_yagis';
        zoneLabelTr = 'Yoğunlaşma & Yamaç Yağışı (−0,5 °C/100 m)';
      }
    }
  } else {
    const zEffM = Math.min(hM, Math.max(valleyM, zTerrM));
    tempC = tCrestC + DALR_PER_M * (hM - zEffM);
    const tDewLee = phys.has_cloud ? tCrestC : phys.dew_point_c - 0.002 * hM;
    rhPct = clamp(100.0 * (magnusEs(tDewLee) / Math.max(magnusEs(tempC), 1e-6)), 8.0, 98.0);
    inCloud = false;
    precipType = 'Yok (Yağmur Gölgesi)';
    if (px < xValleyToe) {
      zoneId = 'fohn_alcalma';
      zoneLabelTr = 'Föhn Rüzgârı (+1,0 °C/100 m Alçalma)';
    } else {
      zoneId = 'yagmur_golgesi';
      zoneLabelTr = 'Yağmur Gölgesi (Sıcak & Kuru İç Vadi)';
    }
  }

  return {
    mode: 'orografik',
    probeX: round3(px),
    x: round3(px),
    zTerrainBu: round4(zTerrBu),
    zTerrainM: round1(zTerrM),
    zProbeBu: round4(zProbeBu),
    zProbeM: round1(zProbeM),
    tempC: round1(tempC),
    rhPct: round1(rhPct),
    dewPointC: round1(phys.dew_point_c),
    inCloud,
    precipType,
    zoneId,
    zoneLabelTr,
  };
}

export function evaluateFrontalPhysics(meta, params = {}) {
  const xFront = meta?.bounds?.xFrontSurface ?? 0.4;
  const tc = clamp(Number(params.coldTempC ?? params.cold_c ?? 4.0), -8.0, 14.0);
  const tw = clamp(Number(params.warmTempC ?? params.warm_c ?? 22.0), tc + 4.0, 32.0);
  const rh = clamp(Number(params.humidityPct ?? params.humidity_pct ?? 82.0), 45.0, 100.0);

  const deltaT = tw - tc;
  const tDew = tw - (100.0 - rh) / 5.0;
  const zLclM = Math.max(240.0, 125.0 * (tw - tDew));
  const cloudTopM = Math.min(9800.0, zLclM + 1800.0 + 230.0 * deltaT * (rh / 80.0));
  const precipMmHr = round1(Math.max(0.0, 0.92 * deltaT * Math.pow(Math.max(0.0, rh - 42.0) / 40.0, 1.15)));
  const frontSlopeDeg = round1(12.0 + 0.45 * Math.min(deltaT, 24.0));
  const zLclBu = round4(Math.min(2.4, zLclM / 650.0 + 0.45));
  const cloudTopBu = round4(Math.min(3.85, 1.85 + (cloudTopM / 9800.0) * 1.95));
  const statusTr = precipMmHr >= 14.0 ? 'Kuvvetli Cephe Yağışı' : 'Hafif-Orta Cephe Yağışı';

  return {
    mode: 'cephe',
    cold_c: round1(tc),
    warm_c: round1(tw),
    delta_t_c: round1(deltaT),
    humidity_pct: round1(rh),
    dew_point_c: round1(tDew),
    z_lcl_m: round1(zLclM),
    z_lcl_bu: zLclBu,
    cloud_top_m: round1(cloudTopM),
    cloud_top_bu: cloudTopBu,
    front_x: xFront,
    front_slope_deg: frontSlopeDeg,
    precip_mm_hr: precipMmHr,
    status_tr: statusTr,
    // camelCase
    coldTempC: round1(tc),
    warmTempC: round1(tw),
    deltaTC: round1(deltaT),
    humidityPct: round1(rh),
    dewPointC: round1(tDew),
    zLclM: round1(zLclM),
    zLclBu,
    cloudTopM: round1(cloudTopM),
    cloudTopBu,
    frontX: xFront,
    frontSlopeDeg,
    precipMmHr,
    precipRate: precipMmHr,
    statusTr,
  };
}

export function sampleFrontalProbe(meta, probeX, params = {}, samplePlainY0 = null) {
  const px = clamp(Number(probeX) || 0, -10.5, 10.5);
  const pf = evaluateFrontalPhysics(meta, params);
  const mPerBu = meta?.physicsConstants?.metersPerBUZ ?? 800.0;
  const xFront = pf.front_x;

  let zTerrBu;
  if (typeof samplePlainY0 === 'function') zTerrBu = samplePlainY0(px);
  else zTerrBu = interpTransect(meta?.convective?.transectY0?.xs, meta?.convective?.transectY0?.zBu, px) || 0.38;
  const zTerrM = zTerrBu * mPerBu;

  let zProbeBu;
  let tempC;
  let rhPct;
  let inCloud;
  let precipType;
  let zoneId;
  let zoneLabelTr;

  if (px < xFront - 1.2) {
    zProbeBu = zTerrBu + 0.35;
    tempC = pf.cold_c + 1.5 * smootherstep(-8.0, xFront - 1.2, px);
    rhPct = Math.min(98.0, pf.humidity_pct + 10.0);
    inCloud = px > -6.5;
    precipType = px > -5.5 ? 'Yağmur' : 'Yok';
    zoneId = 'soguk_kama';
    zoneLabelTr = 'Soğuk Hava Kütlesi (Alt Kama)';
  } else if (px <= xFront + 1.8) {
    zProbeBu = pf.z_lcl_bu + 0.35;
    tempC = 0.5 * (pf.cold_c + pf.warm_c) - 2.0;
    rhPct = 100.0;
    inCloud = true;
    precipType = 'Yağmur';
    zoneId = 'cephe_hatti';
    zoneLabelTr = 'Cephe Yüzeyi — Yoğunlaşma ve Yağış';
  } else {
    zProbeBu = zTerrBu + 0.38;
    tempC = pf.warm_c - 0.8;
    rhPct = pf.humidity_pct;
    inCloud = false;
    precipType = 'Yok';
    zoneId = 'sicak_akis';
    zoneLabelTr = 'Sıcak ve Nemli Hava Kütlesi';
  }

  return {
    mode: 'cephe',
    probeX: round3(px),
    x: round3(px),
    zTerrainBu: round4(zTerrBu),
    zTerrainM: round1(zTerrM),
    zProbeBu: round4(zProbeBu),
    zProbeM: round1(zProbeBu * mPerBu),
    tempC: round1(tempC),
    rhPct: round1(rhPct),
    dewPointC: round1(pf.dew_point_c),
    inCloud,
    precipType,
    zoneId,
    zoneLabelTr,
  };
}

export function evaluateConvectivePhysics(meta, params = {}) {
  const tg = clamp(Number(params.groundTempC ?? params.ground_c ?? 34.0), 18.0, 42.0);
  const rh = clamp(Number(params.humidityPct ?? params.humidity_pct ?? 74.0), 35.0, 95.0);

  const tDew = tg - (100.0 - rh) / 5.0;
  const zLclM = Math.max(350.0, 125.0 * (tg - tDew));

  const heatIdx = smootherstep(22.0, 38.0, tg);
  const moistIdx = smootherstep(42.0, 82.0, rh);
  const instab = heatIdx * (0.35 + 0.65 * moistIdx);

  const capeJkg = Math.round(120.0 + 2650.0 * Math.pow(instab, 1.25));
  const updraftMs = round1(2.5 + 23.5 * Math.pow(instab, 1.1));
  const cloudTopM = Math.round(2800.0 + 9000.0 * Math.pow(instab, 0.92));
  const precipMmHr = round1(1.5 + 48.0 * Math.pow(instab, 1.3));
  const lightningPct = round1(100.0 * smootherstep(0.32, 0.85, instab));

  const zLclBu = round4(Math.min(2.1, 0.85 + (zLclM / 2400.0) * 1.15));
  const cloudTopBu = round4(1.85 + (cloudTopM / 11800.0) * 2.35);

  const statusTr =
    precipMmHr >= 25.0
      ? 'Şiddetli Kırkikindi Sağanağı (Cb)'
      : precipMmHr >= 10.0
        ? 'Gelişen Kümülüs Bulutu'
        : 'Zayıf Termik Hareket';

  return {
    mode: 'yukselim',
    ground_c: round1(tg),
    humidity_pct: round1(rh),
    dew_point_c: round1(tDew),
    z_lcl_m: round1(zLclM),
    z_lcl_bu: zLclBu,
    cloud_top_m: cloudTopM,
    cloud_top_bu: cloudTopBu,
    instability: round4(instab),
    cape_jkg: capeJkg,
    updraft_ms: updraftMs,
    precip_mm_hr: precipMmHr,
    lightning_pct: lightningPct,
    status_tr: statusTr,
    // camelCase
    groundTempC: round1(tg),
    humidityPct: round1(rh),
    dewPointC: round1(tDew),
    zLclM: round1(zLclM),
    zLclBu,
    cloudTopM,
    cloudTopBu,
    instabilityRatio: round4(instab),
    capeJkg,
    updraftMs,
    precipMmHr,
    precipRate: precipMmHr,
    lightningPct,
    statusTr,
  };
}

export function sampleConvectiveProbe(meta, probeX, params = {}, samplePlainY0 = null) {
  const px = clamp(Number(probeX) || 0, -10.5, 10.5);
  const pc = evaluateConvectivePhysics(meta, params);
  const mPerBu = meta?.physicsConstants?.metersPerBUZ ?? 800.0;

  let zTerrBu;
  if (typeof samplePlainY0 === 'function') zTerrBu = samplePlainY0(px);
  else zTerrBu = interpTransect(meta?.convective?.transectY0?.xs, meta?.convective?.transectY0?.zBu, px) || 0.38;
  const zTerrM = zTerrBu * mPerBu;

  const rCore = Math.abs(px);
  let zProbeBu;
  let tempC;
  let rhPct;
  let inCloud;
  let precipType;
  let zoneId;
  let zoneLabelTr;

  if (rCore < 2.4) {
    zProbeBu = pc.z_lcl_bu + 0.45 * (1.0 - rCore / 2.4);
    tempC = pc.ground_c - DALR_PER_M * Math.min(pc.z_lcl_m, 1400.0);
    rhPct = pc.precip_mm_hr >= 10.0 ? 100.0 : Math.min(98.0, pc.humidity_pct + 18.0);
    inCloud = pc.precip_mm_hr >= 10.0;
    precipType = pc.precip_mm_hr >= 15.0 ? 'Sağanak Yağmur' : 'Hafif Yağmur';
    zoneId = 'kirkikindi_yagisi';
    zoneLabelTr = 'Termik Yükselim ve Kırkikindi Çekirdeği';
  } else if (rCore < 5.5) {
    zProbeBu = zTerrBu + 0.55;
    tempC = pc.ground_c - 2.2;
    rhPct = Math.min(92.0, pc.humidity_pct + 6.0);
    inCloud = false;
    precipType = 'Yok';
    zoneId = 'termik_yukselim';
    zoneLabelTr = 'Isınan Zemin ve Termik Akım Kuşağı';
  } else {
    zProbeBu = zTerrBu + 0.35;
    tempC = pc.ground_c - 1.2;
    rhPct = pc.humidity_pct;
    inCloud = false;
    precipType = 'Yok';
    zoneId = 'isinan_zemin';
    zoneLabelTr = 'Güneşle Isınan Step Ovası';
  }

  return {
    mode: 'yukselim',
    probeX: round3(px),
    x: round3(px),
    zTerrainBu: round4(zTerrBu),
    zTerrainM: round1(zTerrM),
    zProbeBu: round4(zProbeBu),
    zProbeM: round1(zProbeBu * mPerBu),
    tempC: round1(tempC),
    rhPct: round1(rhPct),
    dewPointC: round1(pc.dew_point_c),
    inCloud,
    precipType,
    zoneId,
    zoneLabelTr,
  };
}

// =============================================================================
// 3. SHARED GEOMETRY BUILDERS (CHEVRONS, HOUSES, TREES, CLOUD PUFFS)
// =============================================================================

function makeArrowChevronGeo(scale = 1.0) {
  const s = new THREE.Shape();
  s.moveTo(0.28 * scale, 0.0);
  s.lineTo(-0.18 * scale, 0.16 * scale);
  s.lineTo(-0.08 * scale, 0.0);
  s.lineTo(-0.18 * scale, -0.16 * scale);
  s.closePath();
  const geo = new THREE.ExtrudeGeometry(s, { depth: 0.04 * scale, bevelEnabled: false });
  geo.rotateX(-Math.PI / 2);
  geo.center();
  return geo;
}

function addVillageCluster(parentGroup, houses, wallMat, roofMat) {
  for (const h of houses) {
    const g = new THREE.Group();
    g.position.copy(geoToWorld(h.x, h.y, h.z));
    const body = new THREE.Mesh(new THREE.BoxGeometry(h.w, h.h, h.d), wallMat);
    body.position.y = h.h * 0.5;
    body.castShadow = true;
    body.receiveShadow = true;
    g.add(body);

    const roof = new THREE.Mesh(
      new THREE.ConeGeometry(Math.max(h.w, h.d) * 0.78, h.h * 0.65, 4),
      roofMat
    );
    roof.rotation.y = Math.PI / 4;
    roof.position.y = h.h + h.h * 0.30;
    roof.castShadow = true;
    g.add(roof);
    parentGroup.add(g);
  }
}

// =============================================================================
// 4. MODE 1: OROGRAPHIC PRECIPITATION & FOHN 3D SYSTEMS
// =============================================================================

export function createOrographicSystems({
  parentGroup,
  meta,
  xs,
  ys,
  oroBaseZ,
  sampleOroTerrain,
  sunDir,
}) {
  const root = new THREE.Group();
  root.name = 'Orographic_Weather_Root';
  parentGroup.add(root);

  const pickMeshes = [];
  const nx = xs.length;
  const ny = ys.length;
  const bounds = meta.bounds;

  // ---------------------------------------------------------------------------
  // 4A. Coastal Sea Surface & Cutaway Walls (X <= -4.7 where oroBaseZ < 0)
  // ---------------------------------------------------------------------------
  const seaPos = new Float32Array(nx * ny * 3);
  const seaNorm = new Float32Array(nx * ny * 3);
  const seaDepth = new Float32Array(nx * ny);
  for (let iy = 0; iy < ny; iy++) {
    const wz = -ys[iy];
    const row = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const idx = row + ix;
      const zb = oroBaseZ[idx];
      seaPos[idx * 3 + 0] = xs[ix];
      seaPos[idx * 3 + 1] = 0.005;
      seaPos[idx * 3 + 2] = wz;
      seaNorm[idx * 3 + 1] = 1.0;
      seaDepth[idx] = xs[ix] < -4.2 && zb < 0.0 ? Math.max(0.0, -zb) : 0.0;
    }
  }
  const seaIdx = [];
  for (let iy = 0; iy < ny - 1; iy++) {
    const r0 = iy * nx;
    const r1 = (iy + 1) * nx;
    for (let ix = 0; ix < nx - 1; ix++) {
      const v00 = r0 + ix;
      const v10 = r0 + ix + 1;
      const v01 = r1 + ix;
      const v11 = r1 + ix + 1;
      if (seaDepth[v00] > 0.001 || seaDepth[v10] > 0.001 || seaDepth[v01] > 0.001 || seaDepth[v11] > 0.001) {
        // CCW outward +Y with wz = -y_geo
        seaIdx.push(v00, v10, v11, v00, v11, v01);
      }
    }
  }
  const seaGeo = new THREE.BufferGeometry();
  seaGeo.setAttribute('position', new THREE.BufferAttribute(seaPos, 3));
  seaGeo.setAttribute('normal', new THREE.BufferAttribute(seaNorm, 3));
  seaGeo.setAttribute('aDepth', new THREE.BufferAttribute(seaDepth, 1));
  seaGeo.setIndex(seaIdx);

  const { material: seaMat, uniforms: seaUniforms } = createCoastalSeaSurfaceMaterial({ sunDir });
  const seaMesh = new THREE.Mesh(seaGeo, seaMat);
  seaMesh.name = 'Oro_Coastal_Sea';
  seaMesh.renderOrder = 5;
  root.add(seaMesh);

  // Sea cutaway water-column walls (South, West, North where zb < 0)
  const { material: seaWallMat } = createSeaCutawayMaterial();
  function addSeaEdge(pts) {
    const pos = new Float32Array(pts.length * 6);
    const idx = [];
    for (let i = 0; i < pts.length; i++) {
      const { x, y, z } = pts[i];
      const wz = -y;
      const isSea = x < -4.4 && z < -0.005;
      pos[i * 6 + 0] = x;
      pos[i * 6 + 1] = 0.005;
      pos[i * 6 + 2] = wz;
      pos[i * 6 + 3] = x;
      pos[i * 6 + 4] = isSea ? z : 0.005;
      pos[i * 6 + 5] = wz;
      if (i < pts.length - 1 && (isSea || (pts[i + 1].x < -4.4 && pts[i + 1].z < -0.005))) {
        const a = i * 2;
        idx.push(a, a + 1, a + 3, a, a + 3, a + 2);
      }
    }
    if (idx.length === 0) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setIndex(idx);
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, seaWallMat);
    m.renderOrder = 6;
    root.add(m);
  }
  const sPts = [];
  for (let ix = 0; ix < nx; ix++) sPts.push({ x: xs[ix], y: ys[0], z: oroBaseZ[ix] });
  addSeaEdge(sPts);
  const wPts = [];
  for (let iy = 0; iy < ny; iy++) wPts.push({ x: xs[0], y: ys[iy], z: oroBaseZ[iy * nx] });
  addSeaEdge(wPts);
  const nPts = [];
  for (let ix = nx - 1; ix >= 0; ix--) nPts.push({ x: xs[ix], y: ys[ny - 1], z: oroBaseZ[(ny - 1) * nx + ix] });
  addSeaEdge(nPts);

  // ---------------------------------------------------------------------------
  // 4B. Coastal Fishing Village, Pier, Boat & Interior Leeward Valley Town
  // ---------------------------------------------------------------------------
  const propsGroup = new THREE.Group();
  propsGroup.name = 'Oro_Settlements';
  const wallMat = new THREE.MeshStandardMaterial({ color: 0xeae5dc, roughness: 0.78 });
  const coastRoofMat = new THREE.MeshStandardMaterial({ color: 0xa8382c, roughness: 0.62 });
  const valleyRoofMat = new THREE.MeshStandardMaterial({ color: 0x9c4a2d, roughness: 0.65 });
  const woodMat = new THREE.MeshStandardMaterial({ color: 0x7c5838, roughness: 0.85 });

  const props = meta.orographic?.props || {};
  if (props.coast_town) addVillageCluster(propsGroup, props.coast_town, wallMat, coastRoofMat);
  if (props.valley_town) addVillageCluster(propsGroup, props.valley_town, wallMat, valleyRoofMat);

  if (props.coast_pier) {
    const cp = props.coast_pier;
    const pier = new THREE.Mesh(new THREE.BoxGeometry(cp.length, 0.08, cp.width), woodMat);
    pier.position.copy(geoToWorld(cp.x - cp.length * 0.25, cp.y, 0.05));
    pier.castShadow = true;
    propsGroup.add(pier);

    // Small coastal fishing boat moored off pier
    const boatHull = new THREE.Mesh(
      new THREE.BoxGeometry(0.42, 0.09, 0.16),
      new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.45 })
    );
    boatHull.position.copy(geoToWorld(cp.x - 0.95, cp.y - 0.35, 0.03));
    boatHull.rotation.y = 0.28;
    propsGroup.add(boatHull);
    const cabin = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.10, 0.12), wallMat);
    cabin.position.copy(geoToWorld(cp.x - 0.92, cp.y - 0.35, 0.11));
    propsGroup.add(cabin);
  }
  root.add(propsGroup);

  // ---------------------------------------------------------------------------
  // 4C. LCL Condensation Level Reference Plane (toggleable via layers.lclPlane)
  // ---------------------------------------------------------------------------
  const { material: lclMat, uniforms: lclUniforms } = createLclPlaneMaterial();
  const lclGeo = new THREE.PlaneGeometry(7.2, 13.4);
  lclGeo.rotateX(-Math.PI / 2);
  const lclPlaneMesh = new THREE.Mesh(lclGeo, lclMat);
  lclPlaneMesh.name = 'Oro_LCL_Plane';
  lclPlaneMesh.position.set(-4.6, 0.47, 0.0);
  lclPlaneMesh.renderOrder = 7;
  lclPlaneMesh.visible = true;
  root.add(lclPlaneMesh);

  // ---------------------------------------------------------------------------
  // 4D. Dynamic Volumetric Orographic Cloud Deck (InstancedMesh, 86 puffs)
  // ---------------------------------------------------------------------------
  const rand = seededRand(4219);
  const NUM_ORO_PUFFS = 86;
  const puffSpecs = [];
  for (let i = 0; i < NUM_ORO_PUFFS; i++) {
    // Concentrate puffs along windward ascent from coast slope up to crest; crisp cutoff on leeward side!
    const uX = rand(); // 0..1 across windward cloud band
    const gy = (rand() * 2.0 - 1.0) * 5.6;
    const layer = rand(); // 0 = base flat puff, 1 = billowing top turret
    const rad = 0.42 + rand() * 0.44;
    const sx = 1.05 + rand() * 0.65;
    const sy = 0.58 + layer * 0.48;
    const sz = 1.0 + rand() * 0.60;
    const phase = rand() * Math.PI * 2.0;
    puffSpecs.push({ uX, gy, layer, rad, sx, sy, sz, phase });
  }

  const puffGeo = new THREE.IcosahedronGeometry(1.0, 2);
  const { material: oroCloudMat, uniforms: oroCloudUniforms } = createVolumetricCloudMaterial({
    sunDir,
    opacity: 0.93,
  });
  const oroCloudMesh = new THREE.InstancedMesh(puffGeo, oroCloudMat, NUM_ORO_PUFFS);
  oroCloudMesh.name = 'Oro_Cloud_Deck';
  oroCloudMesh.renderOrder = 10;
  root.add(oroCloudMesh);

  // Click proxy over windward cloud & slope for Görev 1
  const oroCloudProxy = new THREE.Mesh(
    new THREE.BoxGeometry(5.6, 2.2, 11.4),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  oroCloudProxy.position.set(-2.2, 1.9, 0.0);
  tagFeature(oroCloudProxy, 'orografik_bulut');
  pickMeshes.push(oroCloudProxy);
  root.add(oroCloudProxy);

  // ---------------------------------------------------------------------------
  // 4E. Falling Windward Rain Streaks (T > 0°C) & Snow Puffs (T <= 0°C)
  // ---------------------------------------------------------------------------
  const NUM_RAIN = 165;
  const rainSpecs = [];
  for (let i = 0; i < NUM_RAIN; i++) {
    rainSpecs.push({
      uX: rand(),
      gy: (rand() * 2.0 - 1.0) * 5.2,
      phase: rand(),
      speed: 0.85 + rand() * 0.55,
      len: 0.24 + rand() * 0.16,
    });
  }
  const rainStreakGeo = new THREE.CylinderGeometry(0.011, 0.016, 1.0, 5);
  const rainMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.68,
    depthWrite: false,
  });
  const oroRainMesh = new THREE.InstancedMesh(rainStreakGeo, rainMat, NUM_RAIN);
  oroRainMesh.name = 'Oro_Rain_Curtain';
  oroRainMesh.renderOrder = 9;
  root.add(oroRainMesh);

  const NUM_SNOW = 85;
  const snowSpecs = [];
  for (let i = 0; i < NUM_SNOW; i++) {
    snowSpecs.push({
      uX: 0.68 + rand() * 0.34,
      gy: (rand() * 2.0 - 1.0) * 5.0,
      phase: rand(),
      speed: 0.25 + rand() * 0.22,
      size: 0.045 + rand() * 0.035,
    });
  }
  const snowGeo = new THREE.IcosahedronGeometry(1.0, 0);
  const snowMat = new THREE.MeshBasicMaterial({
    color: 0xf8fafc,
    transparent: true,
    opacity: 0.88,
    depthWrite: false,
  });
  const oroSnowMesh = new THREE.InstancedMesh(snowGeo, snowMat, NUM_SNOW);
  oroSnowMesh.name = 'Oro_Snow_Curtain';
  oroSnowMesh.renderOrder = 9;
  root.add(oroSnowMesh);

  // ---------------------------------------------------------------------------
  // 4F. Animated Adiabatic Airflow Streamlines (Cyan Humid Ascent -> Red-Orange Föhn Descent!)
  // ---------------------------------------------------------------------------
  const airflowGroup = new THREE.Group();
  airflowGroup.name = 'Oro_Adiabatic_Airflows';
  const streamLanesY = [-3.6, -1.2, 1.2, 3.6];

  const humidTubeMat = new THREE.MeshStandardMaterial({
    color: 0x0284c7,
    emissive: 0x0369a1,
    emissiveIntensity: 0.72,
    roughness: 0.25,
    transparent: true,
    opacity: 0.84,
    depthWrite: false,
  });
  const fohnTubeMat = new THREE.MeshStandardMaterial({
    color: 0xdc2626,
    emissive: 0xb91c1c,
    emissiveIntensity: 0.92,
    roughness: 0.22,
    transparent: true,
    opacity: 0.92,
    depthWrite: false,
  });

  const humidCurves = [];
  const fohnCurves = [];
  let humidTubeMeshes = [];
  let fohnTubeMeshes = [];

  const arrowGeo = makeArrowChevronGeo(1.15);
  const humidArrowMat = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    emissive: 0x0284c7,
    emissiveIntensity: 0.95,
    roughness: 0.2,
  });
  const fohnArrowMat = new THREE.MeshStandardMaterial({
    color: 0xf97316,
    emissive: 0xdc2626,
    emissiveIntensity: 1.15,
    roughness: 0.18,
  });

  const ARROWS_PER_LANE = 4;
  const humidArrowsMesh = new THREE.InstancedMesh(arrowGeo, humidArrowMat, streamLanesY.length * ARROWS_PER_LANE);
  const fohnArrowsMesh = new THREE.InstancedMesh(arrowGeo, fohnArrowMat, streamLanesY.length * ARROWS_PER_LANE);
  humidArrowsMesh.renderOrder = 11;
  fohnArrowsMesh.renderOrder = 11;
  airflowGroup.add(humidArrowsMesh);
  airflowGroup.add(fohnArrowsMesh);
  root.add(airflowGroup);

  function rebuildAirflowSplines(phys) {
    humidTubeMeshes.forEach((m) => {
      airflowGroup.remove(m);
      m.geometry.dispose();
    });
    fohnTubeMeshes.forEach((m) => {
      airflowGroup.remove(m);
      m.geometry.dispose();
    });
    humidTubeMeshes = [];
    fohnTubeMeshes = [];
    humidCurves.length = 0;
    fohnCurves.length = 0;

    const crestXBase = meta.bounds.xCrest ?? 0.2;
    const fohnHeat = clamp(phys.fohn_delta_c / 10.0, 0.15, 1.0);
    fohnTubeMat.color.setRGB(
      THREE.MathUtils.lerp(0.86, 0.92, fohnHeat),
      THREE.MathUtils.lerp(0.38, 0.14, fohnHeat),
      THREE.MathUtils.lerp(0.10, 0.06, fohnHeat)
    );
    fohnTubeMat.emissive.copy(fohnTubeMat.color);
    fohnArrowMat.emissive.copy(fohnTubeMat.color);

    for (const gy of streamLanesY) {
      const crestX = crestXBase + 0.55 * Math.sin(gy * 0.45 - 0.5);
      // Windward humid streamline: sea (-11.0) -> crestX
      const hPts = [];
      for (let k = 0; k <= 14; k++) {
        const t = k / 14;
        const gx = -11.0 + t * (crestX - -11.0);
        const zT = Math.max(0.0, sampleOroTerrain(gx, gy));
        const lift = gx < -5.0 ? 0.36 + 0.18 * (1.0 - Math.abs(gx + 8.0) / 3.5) : 0.34 + 0.28 * Math.sin(t * Math.PI);
        hPts.push(geoToWorld(gx, gy, zT + lift));
      }
      const hCurve = new THREE.CatmullRomCurve3(hPts);
      humidCurves.push(hCurve);
      const hTube = new THREE.Mesh(new THREE.TubeGeometry(hCurve, 36, 0.036, 7, false), humidTubeMat);
      hTube.renderOrder = 8;
      airflowGroup.add(hTube);
      humidTubeMeshes.push(hTube);

      // Leeward warm Föhn streamline: crestX -> interior valley (+11.2)
      const fPts = [];
      for (let k = 0; k <= 14; k++) {
        const t = k / 14;
        const gx = crestX + t * (11.2 - crestX);
        const zT = Math.max(0.26, sampleOroTerrain(gx, gy));
        const clearance = 0.42 * (1.0 - t * 0.45) + 0.08 * Math.sin(t * Math.PI * 2.0);
        fPts.push(geoToWorld(gx, gy, zT + clearance));
      }
      const fCurve = new THREE.CatmullRomCurve3(fPts);
      fohnCurves.push(fCurve);
      const fTube = new THREE.Mesh(new THREE.TubeGeometry(fCurve, 36, 0.056, 7, false), fohnTubeMat);
      fTube.renderOrder = 8;
      airflowGroup.add(fTube);
      fohnTubeMeshes.push(fTube);
    }
  }

  // ---------------------------------------------------------------------------
  // 4G. Reactive State Sync, Progressive 4-Phase Genesis & Per-Frame Animation
  // ---------------------------------------------------------------------------
  let phys = evaluateOrographicPhysics(meta, meta.orographic?.defaultParams);
  let visFlags = { clouds: true, precipitation: true, airflow: true, lclPlane: true };
  let progress = 0.0;
  const _dummy = new THREE.Object3D();
  const _p = new THREE.Vector3();
  const _tan = new THREE.Vector3();
  const _xAxis = new THREE.Vector3(1, 0, 0);

  function syncPhysics(nextPhys) {
    phys = nextPhys;
    lclPlaneMesh.position.y = Math.max(0.18, phys.z_lcl_bu);

    const hBu = phys.mountain_height_m / (meta.bounds.metersPerBUZ ?? 800.0);
    oroCloudProxy.position.set(-2.0, Math.max(phys.z_lcl_bu + 0.65, hBu * 0.62), 0.0);
    oroCloudProxy.scale.y = Math.max(0.4, (hBu - phys.z_lcl_bu + 0.8) / 2.2);

    rebuildAirflowSplines(phys);
    applyProgressVisuals();
  }

  function applyProgressVisuals() {
    const evapBase = clamp(((phys.sea_temp_c - 6.0) / 22.0) * (phys.humidity_pct / 100.0), 0.15, 1.0);
    seaUniforms.uEvapIntensity.value = evapBase * (0.35 + 0.65 * smootherstep(0.0, 0.25, progress));

    const lclAlpha = smootherstep(0.20, 0.36, progress);
    lclUniforms.uOpacityScale.value = lclAlpha;

    const stormBase = clamp(phys.precip_mm_hr / 42.0, 0.0, 0.85);
    oroCloudUniforms.uStormFactor.value = stormBase * smootherstep(0.44, 0.72, progress);

    const humidReach = 0.22 + 0.78 * smootherstep(0.0, 0.30, progress);
    const fohnReach = smootherstep(0.72, 0.96, progress);
    for (let i = 0; i < humidTubeMeshes.length; i++) {
      setTubeProgress(humidTubeMeshes[i], humidReach, 36, 7);
    }
    for (let i = 0; i < fohnTubeMeshes.length; i++) {
      setTubeProgress(fohnTubeMeshes[i], fohnReach, 36, 7);
    }

    oroCloudMesh.visible = visFlags.clouds && phys.has_cloud && progress > 0.22;
    oroRainMesh.visible = visFlags.precipitation && phys.has_cloud && phys.precip_mm_hr > 0.5 && progress > 0.48;
    oroSnowMesh.visible = visFlags.precipitation && phys.has_snow_precip && progress > 0.50;
    airflowGroup.visible = visFlags.airflow;
    fohnArrowsMesh.visible = visFlags.airflow && fohnReach > 0.04;
    lclPlaneMesh.visible = visFlags.lclPlane && phys.has_cloud && lclAlpha > 0.02;
  }

  function setProgress(p) {
    progress = clamp(Number(p) || 0.0, 0.0, 1.0);
    applyProgressVisuals();
  }

  function setLayers(vis) {
    visFlags.clouds = vis.clouds !== false;
    visFlags.precipitation = vis.precipitation !== false;
    visFlags.airflow = vis.airflow !== false && vis.airflows !== false;
    visFlags.lclPlane = vis.lclPlane !== false;
    applyProgressVisuals();
  }

  function update(elapsed) {
    seaUniforms.uTime.value = elapsed;
    oroCloudUniforms.uTime.value = elapsed;
    lclUniforms.uTime.value = elapsed;

    const mPerBu = meta.bounds.metersPerBUZ ?? 800.0;
    const hBu = phys.mountain_height_m / mPerBu;
    const zLcl = phys.z_lcl_bu;
    const cloudThickBu = Math.max(0.15, hBu - zLcl);
    const crestXBase = meta.bounds.xCrest ?? 0.2;

    // 1. Progressive billowing volumetric orographic cloud puffs (blooming LCL -> Crest across p=0.23..0.54!)
    if (oroCloudMesh.visible) {
      const startX = -4.6 + clamp((zLcl - 0.35) * 1.4, -0.3, 2.2);
      const endX = crestXBase + 0.72;
      const thickScale = clamp(cloudThickBu / 2.2, 0.35, 1.32);

      for (let i = 0; i < NUM_ORO_PUFFS; i++) {
        const sp = puffSpecs[i];
        const puffStart = 0.23 + sp.uX * 0.16 + sp.layer * 0.09;
        const bloom = smootherstep(puffStart, puffStart + 0.11, progress);
        if (bloom <= 0.005) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          oroCloudMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }

        const gx = startX + sp.uX * (endX - startX);
        const zTerr = Math.max(0.0, sampleOroTerrain(gx, sp.gy));
        const baseZ = Math.max(zLcl + 0.24, zTerr + 0.34);
        const topLift = sp.layer * (0.42 + 0.52 * thickScale) * (0.45 + 0.55 * sp.uX) * bloom;
        const billow = Math.sin(elapsed * 0.65 + sp.phase) * 0.045;
        const gz = baseZ + 0.14 + topLift + billow;

        const edgeFade = 1.0 - smootherstep(4.6, 5.9, Math.abs(sp.gy)) * 0.55;
        const s = sp.rad * 0.84 * (0.68 + 0.42 * thickScale) * edgeFade * bloom;
        _dummy.position.copy(geoToWorld(gx, sp.gy, gz));
        _dummy.rotation.set(0, sp.phase * 0.5 + elapsed * 0.03, 0);
        _dummy.scale.set(s * sp.sx, s * sp.sy, s * sp.sz);
        _dummy.updateMatrix();
        oroCloudMesh.setMatrixAt(i, _dummy.matrix);
      }
      oroCloudMesh.instanceMatrix.needsUpdate = true;
    }

    // 2. Animated falling diagonal windward rain streaks (Phase 3: p=0.48..0.68 ramp!)
    if (oroRainMesh.visible) {
      const rainRamp = smootherstep(0.48, 0.68, progress);
      const startX = -4.5 + clamp((zLcl - 0.35) * 1.3, -0.2, 2.0);
      const endX = crestXBase + 0.15;
      const rainOpacity = clamp(0.28 + (phys.precip_mm_hr / 42.0) * 0.52, 0.25, 0.80) * rainRamp;
      rainMat.opacity = rainOpacity;
      const activeCount = Math.floor(NUM_RAIN * clamp(0.32 + phys.precip_mm_hr / 38.0, 0.30, 1.0) * rainRamp);

      for (let i = 0; i < NUM_RAIN; i++) {
        if (i >= activeCount) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          oroRainMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }
        const rs = rainSpecs[i];
        const gx = startX + rs.uX * (endX - startX);
        const zTerr = Math.max(0.0, sampleOroTerrain(gx, rs.gy));
        const topZ = Math.min(phys.z_freeze_bu, Math.max(zLcl + 0.38, zTerr + 0.72));
        if (topZ <= zTerr + 0.08) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          oroRainMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }
        const fallT = wrap01(rs.phase + elapsed * rs.speed * 1.15);
        const gz = topZ - fallT * (topZ - zTerr);
        _dummy.position.copy(geoToWorld(gx + fallT * 0.22, rs.gy, gz));
        _dummy.rotation.set(0, 0, 0.18);
        _dummy.scale.set(1.0, rs.len, 1.0);
        _dummy.updateMatrix();
        oroRainMesh.setMatrixAt(i, _dummy.matrix);
      }
      oroRainMesh.instanceMatrix.needsUpdate = true;
    }

    // 3. Gentle high-altitude snowfall near summit when T <= 0°C (Phase 3 ramp!)
    if (oroSnowMesh.visible) {
      const snowRamp = smootherstep(0.50, 0.70, progress);
      snowMat.opacity = 0.88 * snowRamp;
      for (let i = 0; i < NUM_SNOW; i++) {
        const ss = snowSpecs[i];
        const gx = -4.2 + ss.uX * (crestXBase + 4.45);
        const zTerr = Math.max(0.0, sampleOroTerrain(gx, ss.gy));
        const topZ = Math.max(zTerr + 0.65, phys.z_freeze_bu + 0.35);
        const fallT = wrap01(ss.phase + elapsed * ss.speed);
        const gz = topZ - fallT * (topZ - zTerr);
        const driftX = Math.sin(elapsed * 2.2 + i) * 0.08;
        _dummy.position.copy(geoToWorld(gx + driftX, ss.gy, gz));
        _dummy.rotation.set(elapsed + i, elapsed * 0.7, 0);
        _dummy.scale.setScalar(ss.size * snowRamp);
        _dummy.updateMatrix();
        oroSnowMesh.setMatrixAt(i, _dummy.matrix);
      }
      oroSnowMesh.instanceMatrix.needsUpdate = true;
    }

    // 4. Gliding humid blue (Phase 1+) & red-orange Föhn (Phase 4!) airflow chevrons
    if (airflowGroup.visible) {
      const humidReach = 0.22 + 0.78 * smootherstep(0.0, 0.30, progress);
      const fohnReach = smootherstep(0.72, 0.96, progress);
      const fohnSpeed = 0.14 + clamp(phys.fohn_delta_c / 14.0, 0.0, 0.14);
      let idx = 0;
      for (let l = 0; l < streamLanesY.length; l++) {
        const hc = humidCurves[l];
        const fc = fohnCurves[l];
        if (!hc || !fc) continue;
        for (let k = 0; k < ARROWS_PER_LANE; k++) {
          const uH = wrap01(k / ARROWS_PER_LANE + elapsed * 0.13 + l * 0.08);
          if (uH <= humidReach) {
            hc.getPointAt(uH, _p);
            hc.getTangentAt(uH, _tan);
            _dummy.position.copy(_p);
            _dummy.quaternion.setFromUnitVectors(_xAxis, _tan.normalize());
            _dummy.scale.setScalar(1.0);
          } else {
            _dummy.scale.set(0, 0, 0);
          }
          _dummy.updateMatrix();
          humidArrowsMesh.setMatrixAt(idx, _dummy.matrix);

          const uF = wrap01(k / ARROWS_PER_LANE + elapsed * fohnSpeed + l * 0.11);
          if (fohnReach > 0.04 && uF <= fohnReach) {
            fc.getPointAt(uF, _p);
            fc.getTangentAt(uF, _tan);
            _dummy.position.copy(_p);
            _dummy.quaternion.setFromUnitVectors(_xAxis, _tan.normalize());
            _dummy.scale.setScalar((1.05 + clamp(phys.fohn_delta_c / 16.0, 0.0, 0.38)) * smootherstep(0.0, 0.18, fohnReach));
          } else {
            _dummy.scale.set(0, 0, 0);
          }
          _dummy.updateMatrix();
          fohnArrowsMesh.setMatrixAt(idx, _dummy.matrix);
          idx++;
        }
      }
      humidArrowsMesh.instanceMatrix.needsUpdate = true;
      fohnArrowsMesh.instanceMatrix.needsUpdate = true;
    }
  }

  syncPhysics(phys);

  return {
    root,
    pickMeshes,
    syncPhysics,
    setProgress,
    setLayers,
    update,
    dispose() {
      disposeObjectTree(root);
    },
  };
}

// =============================================================================
// 5. MODE 2: FRONTAL (CEPHE YAĞIŞI) 3D WEATHER SYSTEMS
// =============================================================================

export function createFrontalSystems({ parentGroup, meta, samplePlainTerrain, sunDir }) {
  const root = new THREE.Group();
  root.name = 'Frontal_Weather_Root';
  parentGroup.add(root);

  const pickMeshes = [];
  const xFront = meta.bounds.xFrontSurface ?? 0.4;

  // ---------------------------------------------------------------------------
  // 5A. Central Anatolian Rural Town on Plain
  // ---------------------------------------------------------------------------
  const townGroup = new THREE.Group();
  const wallMat = new THREE.MeshStandardMaterial({ color: 0xebe6dd, roughness: 0.80 });
  const roofMat = new THREE.MeshStandardMaterial({ color: 0xa4462c, roughness: 0.65 });
  const plainHouses = [
    { x: -0.6, y: -0.5, z: samplePlainTerrain(-0.6, -0.5), w: 0.30, d: 0.22, h: 0.16 },
    { x: 0.0, y: -0.1, z: samplePlainTerrain(0.0, -0.1), w: 0.36, d: 0.26, h: 0.20 },
    { x: 0.65, y: 0.35, z: samplePlainTerrain(0.65, 0.35), w: 0.28, d: 0.22, h: 0.16 },
    { x: -0.35, y: 0.65, z: samplePlainTerrain(-0.35, 0.65), w: 0.30, d: 0.22, h: 0.17 },
    { x: 1.05, y: -0.45, z: samplePlainTerrain(1.05, -0.45), w: 0.28, d: 0.20, h: 0.15 },
  ];
  addVillageCluster(townGroup, plainHouses, wallMat, roofMat);
  root.add(townGroup);

  // ---------------------------------------------------------------------------
  // 5B. Advancing Arctic-Blue Cold Air Mass Wedge (Cephe_Soguk_Kama)
  // ---------------------------------------------------------------------------
  const { material: wedgeMat, uniforms: wedgeUniforms } = createAirMassWedgeMaterial();
  const wedgeXMin = -11.8;
  const wedgeSpan = xFront - wedgeXMin;
  const wedgeShape = new THREE.Shape();
  // Cross-section pivoted at western boundary (local x = 0 -> world x = -11.8) so advancing scaleX stays flush!
  wedgeShape.moveTo(0.0, 0.36);
  wedgeShape.lineTo(wedgeSpan, 0.36);
  wedgeShape.quadraticCurveTo(wedgeSpan - 0.55, 1.05, -2.2 - wedgeXMin, 1.65);
  wedgeShape.quadraticCurveTo(-6.8 - wedgeXMin, 2.25, 0.0, 2.35);
  wedgeShape.closePath();

  const wedgeGeo = new THREE.ExtrudeGeometry(wedgeShape, {
    depth: 12.2,
    bevelEnabled: false,
    curveSegments: 20,
  });
  wedgeGeo.translate(0, 0, -6.1);
  const wedgeMesh = new THREE.Mesh(wedgeGeo, wedgeMat);
  wedgeMesh.position.x = wedgeXMin;
  wedgeMesh.name = 'Cephe_Soguk_Kama';
  wedgeMesh.renderOrder = 6;
  tagFeature(wedgeMesh, 'soguk_kama');
  pickMeshes.push(wedgeMesh);
  root.add(wedgeMesh);

  // ---------------------------------------------------------------------------
  // 5C. Glowing Surface Cephe Hattı Ribbon (Blue Cold-Front Triangles + Line)
  // ---------------------------------------------------------------------------
  const frontLineGroup = new THREE.Group();
  frontLineGroup.name = 'Cephe_Hatti_Seridi';
  const fPts = [];
  for (let i = 0; i <= 32; i++) {
    const gy = -6.2 + (i / 32) * 12.4;
    fPts.push(geoToWorld(xFront, gy, samplePlainTerrain(xFront, gy) + 0.05));
  }
  const fLineMat = new THREE.MeshStandardMaterial({
    color: 0x3b82f6,
    emissive: 0x2563eb,
    emissiveIntensity: 0.85,
    roughness: 0.25,
  });
  const fTube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(fPts), 40, 0.055, 8, false), fLineMat);
  frontLineGroup.add(fTube);

  // Classic synoptic blue cold-front triangles pointing into warm sector (+X)
  const triGeo = new THREE.ConeGeometry(0.18, 0.32, 3);
  triGeo.rotateZ(-Math.PI / 2);
  triGeo.scale(1.0, 0.28, 1.0);
  for (let gy = -5.2; gy <= 5.2; gy += 1.3) {
    const tri = new THREE.Mesh(triGeo, fLineMat);
    tri.position.copy(geoToWorld(xFront + 0.16, gy, samplePlainTerrain(xFront + 0.16, gy) + 0.06));
    frontLineGroup.add(tri);
  }
  const frontProxy = new THREE.Mesh(
    new THREE.BoxGeometry(2.4, 2.4, 12.4),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  frontProxy.position.set(xFront, 1.4, 0.0);
  tagFeature(frontProxy, 'cephe_hatti');
  pickMeshes.push(frontProxy);
  frontLineGroup.add(frontProxy);
  root.add(frontLineGroup);

  // ---------------------------------------------------------------------------
  // 5D. Animated Warm Air Overrun Streamlines & Cold Surface Streamlines
  // ---------------------------------------------------------------------------
  const airflowGroup = new THREE.Group();
  const lanesY = [-3.8, -1.3, 1.3, 3.8];

  const warmTubeMat = new THREE.MeshStandardMaterial({
    color: 0xf59e0b,
    emissive: 0xd97706,
    emissiveIntensity: 0.72,
    roughness: 0.22,
    transparent: true,
    opacity: 0.82,
    depthWrite: false,
  });
  const coldArrowMat = new THREE.MeshStandardMaterial({
    color: 0x60a5fa,
    emissive: 0x2563eb,
    emissiveIntensity: 0.82,
    roughness: 0.25,
  });
  const warmArrowMat = new THREE.MeshStandardMaterial({
    color: 0xfcd34d,
    emissive: 0xf59e0b,
    emissiveIntensity: 0.92,
    roughness: 0.2,
  });

  const warmCurves = [];
  const warmTubes = [];
  const coldCurves = [];
  for (const gy of lanesY) {
    // Warm humid air flows west from +10.8 and climbs smoothly up over the cold wedge!
    const wPts = [
      geoToWorld(10.8, gy, 0.92),
      geoToWorld(6.5, gy, 0.98),
      geoToWorld(2.2, gy, 1.15),
      geoToWorld(xFront, gy, 1.48),
      geoToWorld(-2.4, gy, 2.25),
      geoToWorld(-6.2, gy, 2.85),
    ];
    const wc = new THREE.CatmullRomCurve3(wPts);
    warmCurves.push(wc);
    const wt = new THREE.Mesh(new THREE.TubeGeometry(wc, 36, 0.042, 7, false), warmTubeMat);
    wt.renderOrder = 8;
    airflowGroup.add(wt);
    warmTubes.push(wt);

    // Cold dense air advances eastward along the surface (-10.8 -> xFront - 0.5)
    const cPts = [
      geoToWorld(-10.8, gy, 0.95),
      geoToWorld(-6.2, gy, 0.88),
      geoToWorld(-2.5, gy, 0.82),
      geoToWorld(xFront - 0.4, gy, 0.74),
    ];
    coldCurves.push(new THREE.CatmullRomCurve3(cPts));
  }

  const arrowGeo = makeArrowChevronGeo(1.18);
  const ARROWS_PER = 4;
  const warmArrows = new THREE.InstancedMesh(arrowGeo, warmArrowMat, lanesY.length * ARROWS_PER);
  const coldArrows = new THREE.InstancedMesh(arrowGeo, coldArrowMat, lanesY.length * 3);
  warmArrows.renderOrder = 11;
  coldArrows.renderOrder = 11;
  airflowGroup.add(warmArrows);
  airflowGroup.add(coldArrows);
  root.add(airflowGroup);

  // ---------------------------------------------------------------------------
  // 5E. Inclined Volumetric Frontal Cloud Deck (92 puffs) & Broad Rain Curtain
  // ---------------------------------------------------------------------------
  const rand = seededRand(8317);
  const NUM_FPUFFS = 92;
  const fpSpecs = [];
  for (let i = 0; i < NUM_FPUFFS; i++) {
    fpSpecs.push({
      uX: rand(), // 0 = leading edge near xFront+0.9 -> 1 = deep behind front (-6.8)
      gy: (rand() * 2.0 - 1.0) * 5.6,
      layer: rand(),
      rad: 0.44 + rand() * 0.44,
      sx: 1.15 + rand() * 0.55,
      sy: 0.56 + rand() * 0.46,
      sz: 1.05 + rand() * 0.55,
      phase: rand() * Math.PI * 2.0,
    });
  }
  const puffGeo = new THREE.IcosahedronGeometry(1.0, 2);
  const { material: fCloudMat, uniforms: fCloudUniforms } = createVolumetricCloudMaterial({ sunDir, opacity: 0.92 });
  const fCloudMesh = new THREE.InstancedMesh(puffGeo, fCloudMat, NUM_FPUFFS);
  fCloudMesh.name = 'Cephe_Bulut_Kusagi';
  fCloudMesh.renderOrder = 10;
  root.add(fCloudMesh);

  const cloudProxy = new THREE.Mesh(
    new THREE.BoxGeometry(7.8, 1.8, 11.4),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  cloudProxy.position.set(-2.5, 2.45, 0.0);
  tagFeature(cloudProxy, 'cephe_bulutu');
  pickMeshes.push(cloudProxy);
  root.add(cloudProxy);

  // Broad frontal rain curtain beneath inclined cloud deck
  const NUM_FRAIN = 170;
  const fRainSpecs = [];
  for (let i = 0; i < NUM_FRAIN; i++) {
    fRainSpecs.push({
      uX: rand(),
      gy: (rand() * 2.0 - 1.0) * 5.2,
      phase: rand(),
      speed: 0.85 + rand() * 0.45,
      len: 0.24 + rand() * 0.16,
    });
  }
  const rainGeo = new THREE.CylinderGeometry(0.011, 0.016, 1.0, 5);
  const fRainMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.65,
    depthWrite: false,
  });
  const fRainMesh = new THREE.InstancedMesh(rainGeo, fRainMat, NUM_FRAIN);
  fRainMesh.name = 'Cephe_Yagis_Perdesi';
  fRainMesh.renderOrder = 9;
  root.add(fRainMesh);

  // ---------------------------------------------------------------------------
  // 5F. Sync, Progressive 4-Phase Genesis & Animation
  // ---------------------------------------------------------------------------
  let phys = evaluateFrontalPhysics(meta, meta.frontal?.defaultParams);
  let visFlags = { clouds: true, precipitation: true, airflow: true, frontWedge: true };
  let progress = 0.0;
  const _dummy = new THREE.Object3D();
  const _p = new THREE.Vector3();
  const _tan = new THREE.Vector3();
  const _xAxis = new THREE.Vector3(1, 0, 0);

  function getEffectiveFrontX() {
    const scaleX = 0.22 + 0.78 * smootherstep(0.0, 0.36, progress);
    return wedgeXMin + wedgeSpan * scaleX;
  }

  function applyProgressVisuals() {
    // Phase 1: Cold wedge expands smoothly eastward from western cutaway edge (-11.8) to X_FRONT (+0.4)
    const adv = smootherstep(0.0, 0.36, progress);
    const scaleX = 0.22 + 0.78 * adv;
    wedgeMesh.scale.x = scaleX;
    const effFrontX = wedgeXMin + wedgeSpan * scaleX;

    // Phase 2: Synoptic surface front line rides the cold wedge leading edge & illuminates on contact
    const lineScale = smootherstep(0.22, 0.40, progress);
    frontLineGroup.position.x = effFrontX - xFront;
    frontLineGroup.visible = visFlags.frontWedge && lineScale > 0.02;
    frontLineGroup.scale.set(1.0, Math.max(0.05, lineScale), 1.0);

    // Warm overrun streamlines grow westward from east sector -> climb the cold wedge ramp!
    const warmReach = 0.18 + 0.82 * smootherstep(0.0, 0.52, progress);
    for (let i = 0; i < warmTubes.length; i++) {
      setTubeProgress(warmTubes[i], warmReach, 36, 7);
    }

    fCloudUniforms.uStormFactor.value = clamp(phys.precip_mm_hr / 24.0, 0.1, 0.85) * smootherstep(0.55, 0.88, progress);

    wedgeMesh.visible = visFlags.frontWedge;
    fCloudMesh.visible = visFlags.clouds && progress > 0.45;
    fRainMesh.visible = visFlags.precipitation && phys.precip_mm_hr > 0.5 && progress > 0.72;
    airflowGroup.visible = visFlags.airflow;
  }

  function syncPhysics(nextPhys) {
    phys = nextPhys;
    const slopeScale = clamp(0.72 + (phys.delta_t_c / 24.0) * 0.50, 0.70, 1.24);
    wedgeMesh.scale.y = slopeScale;
    applyProgressVisuals();
  }

  function setProgress(p) {
    progress = clamp(Number(p) || 0.0, 0.0, 1.0);
    applyProgressVisuals();
  }

  function setLayers(vis) {
    visFlags.clouds = vis.clouds !== false;
    visFlags.precipitation = vis.precipitation !== false;
    visFlags.airflow = vis.airflow !== false && vis.airflows !== false;
    visFlags.frontWedge = vis.frontWedge !== false;
    applyProgressVisuals();
  }

  function update(elapsed) {
    wedgeUniforms.uTime.value = elapsed;
    fCloudUniforms.uTime.value = elapsed;

    // Phase 3: Inclined frontal cloud deck blooms progressively from front edge upward!
    if (fCloudMesh.visible) {
      const zBaseFront = Math.max(1.88, phys.z_lcl_bu + 0.72);
      const zTopBack = Math.min(4.15, phys.cloud_top_bu + 0.42);
      for (let i = 0; i < NUM_FPUFFS; i++) {
        const sp = fpSpecs[i];
        const puffStart = 0.46 + sp.uX * 0.18 + sp.layer * 0.08;
        const bloom = smootherstep(puffStart, puffStart + 0.11, progress);
        if (bloom <= 0.005) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          fCloudMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }
        const gx = xFront + 0.85 - sp.uX * 7.8;
        const slopeZ = zBaseFront + sp.uX * 0.92;
        const lift = sp.layer * Math.max(0.38, (zTopBack - slopeZ) * 0.75) * bloom;
        const gz = slopeZ + lift + Math.sin(elapsed * 0.55 + sp.phase) * 0.04;
        const edge = 1.0 - smootherstep(4.6, 5.9, Math.abs(sp.gy)) * 0.5;
        const s = sp.rad * 0.80 * edge * bloom;
        _dummy.position.copy(geoToWorld(gx, sp.gy, gz));
        _dummy.rotation.set(0, sp.phase + elapsed * 0.02, 0);
        _dummy.scale.set(s * sp.sx, s * sp.sy, s * sp.sz);
        _dummy.updateMatrix();
        fCloudMesh.setMatrixAt(i, _dummy.matrix);
      }
      fCloudMesh.instanceMatrix.needsUpdate = true;
    }

    // Phase 4: Broad frontal rain curtain ramps cleanly from 0 -> 1 across p=0.72..0.94!
    if (fRainMesh.visible) {
      const rainRamp = smootherstep(0.72, 0.94, progress);
      const activeCount = Math.floor(NUM_FRAIN * clamp(0.32 + phys.precip_mm_hr / 20.0, 0.28, 1.0) * rainRamp);
      fRainMat.opacity = clamp(0.38 + (phys.precip_mm_hr / 22.0) * 0.44, 0.34, 0.82) * rainRamp;
      for (let i = 0; i < NUM_FRAIN; i++) {
        if (i >= activeCount) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          fRainMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }
        const rs = fRainSpecs[i];
        const gx = xFront + 0.5 - rs.uX * 6.5;
        const zTerr = samplePlainTerrain(gx, rs.gy);
        const topZ = Math.max(1.85, phys.z_lcl_bu + 0.72 + rs.uX * 0.78);
        const fallT = wrap01(rs.phase + elapsed * rs.speed * 1.15);
        const gz = topZ - fallT * (topZ - zTerr);
        _dummy.position.copy(geoToWorld(gx - fallT * 0.18, rs.gy, gz));
        _dummy.rotation.set(0, 0, -0.14);
        _dummy.scale.set(1.0, rs.len * 1.15, 1.0);
        _dummy.updateMatrix();
        fRainMesh.setMatrixAt(i, _dummy.matrix);
      }
      fRainMesh.instanceMatrix.needsUpdate = true;
    }

    if (airflowGroup.visible) {
      const warmReach = 0.18 + 0.82 * smootherstep(0.0, 0.52, progress);
      const coldAdv = smootherstep(0.0, 0.36, progress);
      const coldReach = 0.14 + 0.86 * coldAdv;
      let wIdx = 0;
      let cIdx = 0;
      for (let l = 0; l < lanesY.length; l++) {
        for (let k = 0; k < ARROWS_PER; k++) {
          const u = wrap01(k / ARROWS_PER + elapsed * 0.14 + l * 0.07);
          if (u <= warmReach) {
            warmCurves[l].getPointAt(u, _p);
            warmCurves[l].getTangentAt(u, _tan);
            _dummy.position.copy(_p);
            _dummy.quaternion.setFromUnitVectors(_xAxis, _tan.normalize());
            _dummy.scale.setScalar(1.0);
          } else {
            _dummy.scale.set(0, 0, 0);
          }
          _dummy.updateMatrix();
          warmArrows.setMatrixAt(wIdx++, _dummy.matrix);
        }
        for (let k = 0; k < 3; k++) {
          const u = wrap01(k / 3 + elapsed * 0.12 + l * 0.11);
          if (u <= coldReach) {
            coldCurves[l].getPointAt(u, _p);
            coldCurves[l].getTangentAt(u, _tan);
            _dummy.position.copy(_p);
            _dummy.quaternion.setFromUnitVectors(_xAxis, _tan.normalize());
            _dummy.scale.setScalar(0.95);
          } else {
            _dummy.scale.set(0, 0, 0);
          }
          _dummy.updateMatrix();
          coldArrows.setMatrixAt(cIdx++, _dummy.matrix);
        }
      }
      warmArrows.instanceMatrix.needsUpdate = true;
      coldArrows.instanceMatrix.needsUpdate = true;
    }
  }

  syncPhysics(phys);

  return {
    root,
    pickMeshes,
    syncPhysics,
    setProgress,
    getEffectiveFrontX,
    setLayers,
    update,
    dispose() {
      disposeObjectTree(root);
    },
  };
}

// =============================================================================
// 6. MODE 3: CONVECTIVE (YÜKSELİM / KIRKİKİNDİ Cb ANVIL) 3D WEATHER SYSTEMS
// =============================================================================

export function createConvectiveSystems({ parentGroup, meta, samplePlainTerrain, sunDir }) {
  const root = new THREE.Group();
  root.name = 'Convective_Weather_Root';
  parentGroup.add(root);

  const pickMeshes = [];

  // Central Anatolian village beneath the convective storm
  const townGroup = new THREE.Group();
  const wallMat = new THREE.MeshStandardMaterial({ color: 0xebe6dd, roughness: 0.80 });
  const roofMat = new THREE.MeshStandardMaterial({ color: 0xa4462c, roughness: 0.65 });
  const plainHouses = [
    { x: -0.7, y: -0.5, z: samplePlainTerrain(-0.7, -0.5), w: 0.30, d: 0.22, h: 0.16 },
    { x: 0.0, y: 0.0, z: samplePlainTerrain(0.0, 0.0), w: 0.36, d: 0.26, h: 0.20 },
    { x: 0.75, y: 0.4, z: samplePlainTerrain(0.75, 0.4), w: 0.28, d: 0.22, h: 0.16 },
    { x: -0.4, y: 0.7, z: samplePlainTerrain(-0.4, 0.7), w: 0.30, d: 0.22, h: 0.17 },
  ];
  addVillageCluster(townGroup, plainHouses, wallMat, roofMat);
  root.add(townGroup);

  // ---------------------------------------------------------------------------
  // 6A. Rising Golden Thermal Convection Columns & Chevrons
  // ---------------------------------------------------------------------------
  const thermalGroup = new THREE.Group();
  thermalGroup.name = 'Termik_Yukselim_Oklari';

  const thermalMat = new THREE.MeshStandardMaterial({
    color: 0xf97316,
    emissive: 0xea580c,
    emissiveIntensity: 0.82,
    roughness: 0.22,
    transparent: true,
    opacity: 0.80,
    depthWrite: false,
  });
  const thermalCurves = [];
  const thermalTubes = [];
  const ringOffsets = [
    [2.35, 0.0],
    [-2.35, 0.0],
    [0.0, 2.20],
    [0.0, -2.20],
    [1.65, 1.65],
    [-1.65, -1.65],
  ];
  for (let i = 0; i < ringOffsets.length; i++) {
    const [ox, oy] = ringOffsets[i];
    const pts = [];
    for (let k = 0; k <= 10; k++) {
      const t = k / 10;
      const ang = t * 1.15 + i * 1.05;
      const rScale = 1.0 - t * 0.36;
      const gx = ox * rScale + Math.cos(ang) * 0.20 * t;
      const gy = oy * rScale + Math.sin(ang) * 0.20 * t;
      const gz = 0.42 + t * 1.72;
      pts.push(geoToWorld(gx, gy, gz));
    }
    const c = new THREE.CatmullRomCurve3(pts);
    thermalCurves.push(c);
    const tube = new THREE.Mesh(new THREE.TubeGeometry(c, 24, 0.052, 7, false), thermalMat);
    tube.renderOrder = 8;
    thermalGroup.add(tube);
    thermalTubes.push(tube);
  }

  const arrowGeo = makeArrowChevronGeo(1.15);
  const thermalArrowMat = new THREE.MeshStandardMaterial({
    color: 0xfde047,
    emissive: 0xf97316,
    emissiveIntensity: 0.98,
    roughness: 0.2,
  });
  const ARROWS_PER_COL = 3;
  const thermalArrows = new THREE.InstancedMesh(arrowGeo, thermalArrowMat, ringOffsets.length * ARROWS_PER_COL);
  thermalArrows.renderOrder = 11;
  thermalGroup.add(thermalArrows);

  const thermalProxy = new THREE.Mesh(
    new THREE.CylinderGeometry(2.4, 2.8, 1.4, 14),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  thermalProxy.position.set(0, 1.1, 0);
  tagFeature(thermalProxy, 'termik_yukselim');
  pickMeshes.push(thermalProxy);
  thermalGroup.add(thermalProxy);
  root.add(thermalGroup);

  // ---------------------------------------------------------------------------
  // 6B. Towering Sculpted 3D Anvil Cumulonimbus (Cb) Cloud (116 puffs!)
  // ---------------------------------------------------------------------------
  const rand = seededRand(9923);
  const NUM_CB_PUFFS = 116;
  const cbSpecs = [];
  for (let i = 0; i < NUM_CB_PUFFS; i++) {
    let tier; // 0 = flat dark storm base, 1 = billowing convective tower, 2 = spreading flat anvil top!
    if (i < 34) tier = 0;
    else if (i < 74) tier = 1;
    else tier = 2;

    const ang = rand() * Math.PI * 2.0;
    const rN = Math.sqrt(rand());
    const hN = rand();
    const rad = tier === 0 ? 0.56 + rand() * 0.42 : tier === 1 ? 0.52 + rand() * 0.45 : 0.48 + rand() * 0.44;
    cbSpecs.push({
      tier,
      ang,
      rN,
      hN,
      rad,
      sx: tier === 2 ? 1.45 + rand() * 0.55 : 1.05 + rand() * 0.45,
      sy: tier === 2 ? 0.42 + rand() * 0.25 : tier === 0 ? 0.50 + rand() * 0.24 : 0.85 + rand() * 0.45,
      sz: tier === 2 ? 1.35 + rand() * 0.50 : 1.0 + rand() * 0.45,
      phase: rand() * Math.PI * 2.0,
    });
  }

  const puffGeo = new THREE.IcosahedronGeometry(1.0, 2);
  const { material: cbMat, uniforms: cbUniforms } = createVolumetricCloudMaterial({ sunDir, opacity: 0.94 });
  const cbMesh = new THREE.InstancedMesh(puffGeo, cbMat, NUM_CB_PUFFS);
  cbMesh.name = 'Bulut_Kumulonimbus_Cb';
  cbMesh.renderOrder = 10;
  root.add(cbMesh);

  const cbProxy = new THREE.Mesh(
    new THREE.CylinderGeometry(4.4, 3.2, 2.2, 16),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  cbProxy.position.set(0, 2.85, 0);
  tagFeature(cbProxy, 'cb_ors_bulutu');
  pickMeshes.push(cbProxy);
  root.add(cbProxy);

  // ---------------------------------------------------------------------------
  // 6C. Central Kırkikindi Rain Shaft & Periodic Golden 3D Lightning Bolt
  // ---------------------------------------------------------------------------
  const NUM_CRAIN = 165;
  const cRainSpecs = [];
  for (let i = 0; i < NUM_CRAIN; i++) {
    const a = rand() * Math.PI * 2.0;
    const r = Math.sqrt(rand()) * 2.25;
    cRainSpecs.push({
      gx: Math.cos(a) * r,
      gy: Math.sin(a) * r,
      phase: rand(),
      speed: 1.05 + rand() * 0.55,
      len: 0.26 + rand() * 0.20,
    });
  }
  const rainGeo = new THREE.CylinderGeometry(0.012, 0.018, 1.0, 5);
  const cRainMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.72,
    depthWrite: false,
  });
  const cRainMesh = new THREE.InstancedMesh(rainGeo, cRainMat, NUM_CRAIN);
  cRainMesh.name = 'Yagis_Yukselim_Perdesi';
  cRainMesh.renderOrder = 9;
  root.add(cRainMesh);

  // Jagged golden 3D lightning bolt inside central rain shaft
  const boltPts = [
    geoToWorld(0.25, 0.15, 2.05),
    geoToWorld(-0.18, -0.05, 1.68),
    geoToWorld(0.32, 0.10, 1.32),
    geoToWorld(-0.12, -0.08, 0.96),
    geoToWorld(0.18, 0.04, 0.42),
  ];
  const boltMat = new THREE.MeshBasicMaterial({
    color: 0xfef08a,
    transparent: true,
    opacity: 0.0,
    depthWrite: false,
  });
  const boltMesh = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(boltPts), 20, 0.052, 6, false), boltMat);
  boltMesh.name = 'Simsek_Cekirdegi';
  boltMesh.renderOrder = 12;
  root.add(boltMesh);

  // ---------------------------------------------------------------------------
  // 6D. Sync, Progressive 4-Phase Genesis & Animation
  // ---------------------------------------------------------------------------
  let phys = evaluateConvectivePhysics(meta, meta.convective?.defaultParams);
  let visFlags = { clouds: true, precipitation: true, airflow: true, thermalArrows: true };
  let progress = 0.0;
  const _dummy = new THREE.Object3D();
  const _p = new THREE.Vector3();
  const _tan = new THREE.Vector3();
  const _xAxis = new THREE.Vector3(1, 0, 0);

  function applyProgressVisuals() {
    const thermalReach = 0.12 + 0.88 * smootherstep(0.0, 0.32, progress);
    for (let i = 0; i < thermalTubes.length; i++) {
      setTubeProgress(thermalTubes[i], thermalReach, 24, 7);
    }

    const stormRamp = smootherstep(0.45, 0.80, progress);
    cbUniforms.uStormFactor.value = clamp(phys.instability * 1.05, 0.05, 0.98) * stormRamp;

    cbMesh.visible = visFlags.clouds && progress > 0.24;
    cRainMesh.visible = visFlags.precipitation && phys.precip_mm_hr >= 4.0 && progress > 0.72;
    thermalGroup.visible = visFlags.airflow && visFlags.thermalArrows;
    boltMesh.visible = visFlags.clouds && visFlags.precipitation && phys.lightning_pct >= 25.0 && progress >= 0.78;
  }

  function syncPhysics(nextPhys) {
    phys = nextPhys;
    const lclStretch = clamp((phys.z_lcl_bu - 0.35) / 1.45, 0.55, 1.35);
    thermalGroup.scale.y = lclStretch;
    applyProgressVisuals();
  }

  function setProgress(p) {
    progress = clamp(Number(p) || 0.0, 0.0, 1.0);
    applyProgressVisuals();
  }

  function setLayers(vis) {
    visFlags.clouds = vis.clouds !== false;
    visFlags.precipitation = vis.precipitation !== false;
    visFlags.airflow = vis.airflow !== false && vis.airflows !== false;
    visFlags.thermalArrows = vis.thermalArrows !== false;
    applyProgressVisuals();
  }

  function update(elapsed) {
    cbUniforms.uTime.value = elapsed;

    // Phase 4: Periodic realistic lightning flicker when progress >= 0.78 & lightning_pct >= 25%
    let flash = 0.0;
    if (boltMesh.visible) {
      const lRamp = smootherstep(0.78, 0.90, progress);
      const cycle = (elapsed * 0.42) % 1.0;
      if (cycle < 0.045) flash = 1.0;
      else if (cycle > 0.075 && cycle < 0.115) flash = 0.72;
      flash *= clamp((phys.lightning_pct - 20.0) / 70.0, 0.0, 1.0) * lRamp;
    }
    boltMat.opacity = flash;
    cbUniforms.uLightningFlash.value = flash;

    // 1. Progressive 3-tier Cumulonimbus Cb Genesis:
    //    Phase 2 (0.25..0.50): flat white cumulus base at z_LCL -> Phase 3 (0.48..0.78): towering Cb column + flat Anvil Cap!
    if (cbMesh.visible) {
      const zBase = Math.max(2.05, phys.z_lcl_bu + 0.85);
      const zTop = Math.max(zBase + 1.55, phys.cloud_top_bu + 0.45);
      const colH = zTop - zBase;
      const anvilSpread = smootherstep(0.28, 0.82, phys.instability) * smootherstep(0.56, 0.80, progress);
      const baseRadius = (1.85 + 1.25 * phys.instability) * (0.55 + 0.45 * smootherstep(0.25, 0.55, progress));

      for (let i = 0; i < NUM_CB_PUFFS; i++) {
        const sp = cbSpecs[i];
        let gx = 0;
        let gy = 0;
        let gz = zBase;
        let sScale = 1.0;
        let tierBloom = 0.0;

        if (sp.tier === 0) {
          tierBloom = smootherstep(0.25 + sp.rN * 0.10, 0.39 + sp.rN * 0.10, progress);
          const r = sp.rN * baseRadius;
          gx = Math.cos(sp.ang) * r;
          gy = Math.sin(sp.ang) * r * 0.88;
          gz = zBase + sp.hN * 0.25;
          sScale = 0.84 * tierBloom;
        } else if (sp.tier === 1) {
          const pStart = 0.40 + sp.hN * 0.22;
          tierBloom = smootherstep(pStart, pStart + 0.12, progress);
          const r = sp.rN * (1.05 + 0.85 * phys.instability) * (1.0 - 0.18 * sp.hN);
          gx = Math.cos(sp.ang) * r;
          gy = Math.sin(sp.ang) * r * 0.88;
          gz = zBase + 0.20 + sp.hN * colH * 0.86 * (0.4 + 0.6 * tierBloom);
          sScale = (0.62 + 0.44 * phys.instability) * tierBloom;
        } else {
          const pStart = 0.57 + sp.rN * 0.12;
          tierBloom = smootherstep(pStart, pStart + 0.12, progress);
          const r = sp.rN * (1.65 + 3.15 * anvilSpread);
          gx = Math.cos(sp.ang) * r + 0.80 * anvilSpread;
          gy = Math.sin(sp.ang) * r * 0.80;
          gz = zTop - 0.16 + sp.hN * 0.30;
          sScale = (0.34 + 0.72 * anvilSpread) * tierBloom;
        }

        if (tierBloom <= 0.005) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          cbMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }

        const billow = Math.sin(elapsed * 0.78 + sp.phase) * 0.05;
        const s = sp.rad * sScale;
        _dummy.position.copy(geoToWorld(gx, gy, gz + billow));
        _dummy.rotation.set(0, sp.phase + elapsed * 0.04, 0);
        _dummy.scale.set(s * sp.sx, s * sp.sy, s * sp.sz);
        _dummy.updateMatrix();
        cbMesh.setMatrixAt(i, _dummy.matrix);
      }
      cbMesh.instanceMatrix.needsUpdate = true;
    }

    // 2. Phase 4: Concentrated Central Kırkikindi Rain Shaft (p=0.73..0.92 ramp!)
    if (cRainMesh.visible) {
      const rainRamp = smootherstep(0.73, 0.92, progress);
      const activeCount = Math.floor(NUM_CRAIN * clamp(0.22 + phys.precip_mm_hr / 38.0, 0.20, 1.0) * rainRamp);
      cRainMat.opacity = clamp(0.42 + (phys.precip_mm_hr / 42.0) * 0.44, 0.36, 0.86) * rainRamp;
      const topZ = Math.max(2.05, phys.z_lcl_bu + 0.82);
      for (let i = 0; i < NUM_CRAIN; i++) {
        if (i >= activeCount) {
          _dummy.scale.set(0, 0, 0);
          _dummy.updateMatrix();
          cRainMesh.setMatrixAt(i, _dummy.matrix);
          continue;
        }
        const rs = cRainSpecs[i];
        const zTerr = samplePlainTerrain(rs.gx, rs.gy);
        const fallT = wrap01(rs.phase + elapsed * rs.speed * 1.25);
        const gz = topZ - fallT * (topZ - zTerr);
        _dummy.position.copy(geoToWorld(rs.gx, rs.gy, gz));
        _dummy.rotation.set(0, 0, 0.04);
        _dummy.scale.set(1.15, rs.len * 1.25, 1.15);
        _dummy.updateMatrix();
        cRainMesh.setMatrixAt(i, _dummy.matrix);
      }
      cRainMesh.instanceMatrix.needsUpdate = true;
    }

    // 3. Phase 1+: Ascending Golden Thermal Updraft Chevrons
    if (thermalGroup.visible) {
      const thermalReach = 0.12 + 0.88 * smootherstep(0.0, 0.32, progress);
      const spd = 0.16 + clamp(phys.updraft_ms / 32.0, 0.0, 0.25);
      let idx = 0;
      for (let c = 0; c < thermalCurves.length; c++) {
        for (let k = 0; k < ARROWS_PER_COL; k++) {
          const u = wrap01(k / ARROWS_PER_COL + elapsed * spd + c * 0.12);
          if (u <= thermalReach) {
            thermalCurves[c].getPointAt(u, _p);
            thermalCurves[c].getTangentAt(u, _tan);
            _dummy.position.copy(_p);
            _dummy.quaternion.setFromUnitVectors(_xAxis, _tan.normalize());
            _dummy.scale.setScalar(0.95 + 0.38 * phys.instability);
          } else {
            _dummy.scale.set(0, 0, 0);
          }
          _dummy.updateMatrix();
          thermalArrows.setMatrixAt(idx++, _dummy.matrix);
        }
      }
      thermalArrows.instanceMatrix.needsUpdate = true;
    }
  }

  syncPhysics(phys);

  return {
    root,
    pickMeshes,
    syncPhysics,
    setProgress,
    setLayers,
    update,
    dispose() {
      disposeObjectTree(root);
    },
  };
}

// =============================================================================
// 7. UNIFIED INTERACTIVE 3D ATMOSPHERIC TEMPERATURE & HUMIDITY SENSOR PROBE
// =============================================================================

export function createAtmosphereProbe(scene) {
  const group = new THREE.Group();
  group.name = 'Hava_Probu_Root';

  const sondeGroup = new THREE.Group();
  sondeGroup.name = 'Hava_Probu_Sonde';

  const bodyMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.28, metalness: 0.72 });
  const accentMat = new THREE.MeshStandardMaterial({
    color: 0xf97316,
    emissive: 0xea580c,
    emissiveIntensity: 0.85,
    roughness: 0.22,
  });

  // Sleek cylindrical atmospheric sonde housing
  const cyl = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.13, 0.30, 14), bodyMat);
  cyl.castShadow = true;
  sondeGroup.add(cyl);

  const dome = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 10), bodyMat);
  dome.position.y = 0.15;
  sondeGroup.add(dome);

  // Live glowing thermal halo ring (shifts smoothly from arctic blue -> emerald -> warm Föhn orange-red!)
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.032, 10, 28), accentMat);
  ring.rotation.x = Math.PI / 2;
  sondeGroup.add(ring);

  // Miniature spinning 3-cup anemometer on top of sonde!
  const anemo = new THREE.Group();
  anemo.position.y = 0.30;
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.14, 6), bodyMat);
  stem.position.y = -0.05;
  anemo.add(stem);
  const cupGeo = new THREE.SphereGeometry(0.036, 8, 6);
  for (let i = 0; i < 3; i++) {
    const a = (i * Math.PI * 2) / 3;
    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.014, 0.014), bodyMat);
    arm.position.set(Math.cos(a) * 0.08, 0.02, Math.sin(a) * 0.08);
    arm.rotation.y = -a;
    anemo.add(arm);
    const cup = new THREE.Mesh(cupGeo, accentMat);
    cup.position.set(Math.cos(a) * 0.16, 0.02, Math.sin(a) * 0.16);
    anemo.add(cup);
  }
  sondeGroup.add(anemo);

  // Generous invisible drag/click handle around sonde for smooth mouse dragging!
  const dragHandle = new THREE.Mesh(
    new THREE.SphereGeometry(0.82, 12, 10),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  dragHandle.name = 'Probe_Drag_Handle';
  sondeGroup.add(dragHandle);
  group.add(sondeGroup);

  // Crisp vertical laser drop-line straight from sonde down to terrain surface + ground target ring
  const dropLineGeo = new THREE.CylinderGeometry(0.016, 0.016, 1.0, 6);
  const dropLineMat = new THREE.MeshBasicMaterial({
    color: 0xf97316,
    transparent: true,
    opacity: 0.72,
    depthWrite: false,
  });
  const dropLine = new THREE.Mesh(dropLineGeo, dropLineMat);
  dropLine.renderOrder = 12;
  group.add(dropLine);

  const groundRing = new THREE.Mesh(
    new THREE.RingGeometry(0.16, 0.26, 24),
    new THREE.MeshBasicMaterial({
      color: 0xf97316,
      transparent: true,
      opacity: 0.85,
      side: THREE.DoubleSide,
      depthWrite: false,
    })
  );
  groundRing.rotation.x = -Math.PI / 2;
  groundRing.renderOrder = 12;
  group.add(groundRing);

  tagFeature(group, 'hava_probu');
  scene.add(group);

  let currentReading = { x: -2.2, zTerrainBu: 0.5, zProbeBu: 1.0, tempC: 12.0 };

  function setReading(reading) {
    currentReading = reading;
    const gx = reading.x;
    const zTerr = reading.zTerrainBu;
    const zProbe = Math.max(zTerr + 0.28, reading.zProbeBu);

    sondeGroup.position.copy(geoToWorld(gx, 0.0, zProbe));
    const hLine = Math.max(0.12, zProbe - zTerr);
    dropLine.position.copy(geoToWorld(gx, 0.0, zTerr + hLine * 0.5));
    dropLine.scale.set(1.0, hLine, 1.0);
    groundRing.position.copy(geoToWorld(gx, 0.0, zTerr + 0.04));

    // Thermal color coding: <= 4°C icy cyan-blue, 14°C crisp teal, >= 22°C warm Föhn orange-red!
    const tNorm = clamp((reading.tempC - 2.0) / 26.0, 0.0, 1.0);
    const col = new THREE.Color();
    if (tNorm < 0.5) {
      col.setRGB(
        THREE.MathUtils.lerp(0.14, 0.06, tNorm * 2.0),
        THREE.MathUtils.lerp(0.55, 0.76, tNorm * 2.0),
        THREE.MathUtils.lerp(0.96, 0.72, tNorm * 2.0)
      );
    } else {
      const u = (tNorm - 0.5) * 2.0;
      col.setRGB(
        THREE.MathUtils.lerp(0.06, 0.96, u),
        THREE.MathUtils.lerp(0.76, 0.36, u),
        THREE.MathUtils.lerp(0.72, 0.08, u)
      );
    }
    accentMat.color.copy(col);
    accentMat.emissive.copy(col);
    dropLineMat.color.copy(col);
    groundRing.material.color.copy(col);
  }

  function update(elapsed, dt) {
    if (!group.visible) return;
    anemo.rotation.y += dt * 5.2;
    ring.rotation.z = elapsed * 0.8;
    const s = 1.0 + 0.06 * Math.sin(elapsed * 4.2);
    ring.scale.set(s, s, 1.0);
  }

  return {
    group,
    dragHandle,
    getSondeWorldPos(out = new THREE.Vector3()) {
      return out.copy(sondeGroup.position);
    },
    setVisible(v) {
      group.visible = Boolean(v);
    },
    setReading,
    update,
    dispose() {
      disposeObjectTree(group);
    },
  };
}

// =============================================================================
// 8. SHARED 3D CLICK DISCOVERY FEEDBACK RING
// =============================================================================

export function createFeedbackRing(scene) {
  const group = new THREE.Group();
  group.name = 'Discovery_Feedback_Ring';
  group.visible = false;

  const outerMat = new THREE.MeshBasicMaterial({
    color: 0x10b981,
    transparent: true,
    opacity: 0.9,
    side: THREE.DoubleSide,
    depthTest: false,
  });
  const innerMat = new THREE.MeshBasicMaterial({
    color: 0x6ee7b7,
    transparent: true,
    opacity: 0.65,
    side: THREE.DoubleSide,
    depthTest: false,
  });

  const outerRing = new THREE.Mesh(new THREE.RingGeometry(0.42, 0.58, 40), outerMat);
  outerRing.rotation.x = -Math.PI / 2;
  outerRing.renderOrder = 50;
  group.add(outerRing);

  const innerRing = new THREE.Mesh(new THREE.RingGeometry(0.14, 0.24, 32), innerMat);
  innerRing.rotation.x = -Math.PI / 2;
  innerRing.renderOrder = 50;
  group.add(innerRing);

  scene.add(group);

  let age = 999;
  const duration = 1.45;

  function trigger(gx, gy, gz, type = 'success') {
    group.position.copy(geoToWorld(gx, gy, gz + 0.08));
    if (type === 'miss') {
      outerMat.color.setHex(0xef4444);
      innerMat.color.setHex(0xfca5a5);
    } else if (type === 'hint') {
      outerMat.color.setHex(0xf59e0b);
      innerMat.color.setHex(0xfde68a);
    } else {
      outerMat.color.setHex(0x10b981);
      innerMat.color.setHex(0x6ee7b7);
    }
    age = 0;
    group.visible = true;
  }

  function update(dt) {
    if (!group.visible) return;
    age += dt;
    if (age >= duration) {
      group.visible = false;
      return;
    }
    const t = age / duration;
    const ease = 1.0 - Math.pow(1.0 - t, 3.0);
    const s = 0.55 + ease * 1.85;
    outerRing.scale.set(s, s, 1.0);
    innerRing.scale.set(0.75 + ease * 0.9, 0.75 + ease * 0.9, 1.0);
    outerMat.opacity = (1.0 - t) * 0.92;
    innerMat.opacity = (1.0 - t) * 0.68;
  }

  return {
    trigger,
    update,
    dispose() {
      disposeObjectTree(group);
    },
  };
}
