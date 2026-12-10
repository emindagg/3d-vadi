/**
 * hydro_maritime3d.js — Dual-Mode Physics Evaluators & Architectural 3D Overlays for
 * Mavi Vatan Maritime Jurisdiction (Mode 1) & Transboundary River Basin + KKTC Subsea Transfer (Mode 2).
 *
 * Exports:
 *  - geoToWorld, worldToGeo, nmToX, xToNm, mvZBuToMeters
 *  - evaluateMaritimeZones(meta, territorialNm) — 1:1 exact match with scripts/config.py
 *  - evaluateWaterBalance(meta, params)         — 1:1 exact match with scripts/config.py
 *  - createMaritimeOverlays(...)                — Ocean, Cutaway, Zone Curtains, Wind Farm, Drilling Ship, Freighter
 *  - createBasinHydroOverlays(...)              — Dam/HES, Live Reservoir, Dynamic River, Irrigation, Border, Wetland, KKTC 250m Pipe
 *  - createFeedbackRing(scene)                  — Animated 3D click discovery feedback ring
 */

import * as THREE from 'three';
import {
  createOceanSurfaceMaterial,
  createOceanCutawayMaterial,
  createZoneCurtainMaterial,
  createFlowingWaterMaterial,
} from './shaders.js';

// =============================================================================
// 1. COORDINATE & INTERPOLATION UTILITIES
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

function round1(v) {
  return Math.round(v * 10) / 10;
}

function smootherstep(e0, e1, x) {
  const t = clamp((x - e0) / Math.max(e1 - e0, 1e-6), 0.0, 1.0);
  return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

export function piecewiseInterp(val, xs, ys) {
  if (!xs || !ys || xs.length === 0) return val;
  if (val <= xs[0]) return ys[0];
  const last = xs.length - 1;
  if (val >= xs[last]) return ys[last];
  for (let i = 0; i < last; i++) {
    if (val <= xs[i + 1]) {
      const span = xs[i + 1] - xs[i];
      const t = span > 1e-9 ? (val - xs[i]) / span : 0.0;
      return ys[i] + t * (ys[i + 1] - ys[i]);
    }
  }
  return ys[last];
}

const DEFAULT_NM_ANCHORS = [0.0, 3.0, 6.0, 12.0, 24.0, 60.0, 120.0, 200.0, 240.0];
const DEFAULT_X_ANCHORS = [-5.6, -4.55, -3.3, -1.2, 0.85, 3.6, 6.65, 9.4, 12.0];
const DEFAULT_Z_BU_KNOTS = [-2.6, -1.95, -1.65, -0.32, 0.0, 2.5];
const DEFAULT_Z_M_KNOTS = [-4600.0, -3200.0, -2500.0, -200.0, 0.0, 1000.0];

export function nmToX(meta, nm) {
  const nmA = meta?.maritime?.nmAnchors || DEFAULT_NM_ANCHORS;
  const xA = meta?.maritime?.xAnchors || DEFAULT_X_ANCHORS;
  return piecewiseInterp(nm, nmA, xA);
}

export function xToNm(meta, x) {
  const nmA = meta?.maritime?.nmAnchors || DEFAULT_NM_ANCHORS;
  const xA = meta?.maritime?.xAnchors || DEFAULT_X_ANCHORS;
  return piecewiseInterp(x, xA, nmA);
}

export function mvZBuToMeters(meta, zBu) {
  const zK = meta?.maritime?.zBuKnots || DEFAULT_Z_BU_KNOTS;
  const mK = meta?.maritime?.zMetersKnots || DEFAULT_Z_M_KNOTS;
  return piecewiseInterp(zBu, zK, mK);
}

// =============================================================================
// 2. MODE 1 PHYSICS: MARITIME JURISDICTION EVALUATOR (1:1 WITH config.py)
// =============================================================================

const FALLBACK_RIGHTS_MATRIX = [
  {
    id: 'ic_sular',
    name: 'İç Sular',
    range: 'Esas Hat Gerisi',
    color: '#14B8A6',
    hava_sahasi: 'Tam Egemenlik',
    su_sutunu: 'Tam Egemenlik',
    deniz_tabani: 'Tam Egemenlik',
    serbest_gecis: 'İzne Tabi (Liman/Körfez)',
    summary: 'Esas hattın kara tarafında kalan koy, körfez ve liman sularıdır; kara ülkesiyle eşdeğer tam egemenlik geçerlidir.',
  },
  {
    id: 'kara_sulari',
    name: 'Kara Suları',
    range: '0 – 6 Deniz Mili',
    color: '#0284C7',
    hava_sahasi: 'Tam Egemenlik',
    su_sutunu: 'Tam Egemenlik',
    deniz_tabani: 'Tam Egemenlik',
    serbest_gecis: 'Zararsız Geçiş Hakkı',
    summary: 'Esas hattan itibaren en fazla 12 mile kadar ilan edilebilen tam egemenlik kuşağıdır; yarı kapalı denizlerde hakkaniyet esastır.',
  },
  {
    id: 'bitisik_bolge',
    name: 'Bitişik Bölge',
    range: '6 – 24 Deniz Mili',
    color: '#06B6D4',
    hava_sahasi: 'Uluslararası',
    su_sutunu: 'Gümrük/Mali/Sağlık Denetimi',
    deniz_tabani: 'Kıta Sahanlığı Kapsamı',
    serbest_gecis: 'Serbest Seyrüsefer',
    summary: 'Kıyı devletinin gümrük, maliye, göç ve sağlık yasalarının ihlalini önlemek için denetim uyguladığı geçiş kuşağıdır.',
  },
  {
    id: 'kita_sahanligi',
    name: 'Kıta Sahanlığı',
    range: 'Deniz Tabanı (≤200 Mil)',
    color: '#F59E0B',
    hava_sahasi: 'Uluslararası',
    su_sutunu: 'Kapsam Dışı (MEB/Açık Deniz)',
    deniz_tabani: 'Münhasır Maden/Hidrokarbon',
    serbest_gecis: 'Tam Serbest (Üst Su)',
    summary: 'Kara ülkesinin deniz altındaki doğal uzantısıdır. Sadece deniz tabanı ve toprak altındaki enerji/maden kaynaklarında egemen hak sağlar (ilan gerektirmez).',
  },
  {
    id: 'meb',
    name: 'Münhasır Ekonomik Bölge (MEB)',
    range: '≤200 Deniz Mili (Su + Taban)',
    color: '#2563EB',
    hava_sahasi: 'Uluslararası Uçuş Serbest',
    su_sutunu: 'Balıkçılık & Deniz Enerjisi',
    deniz_tabani: 'Münhasır Kaynak & Sondaj',
    serbest_gecis: 'Serbest Seyrüsefer & Kablo',
    summary: 'Kıyı devletine hem su sütunundaki canlı kaynaklar/rüzgâr enerjisi hem de deniz tabanındaki hidrokarbon kaynakları üzerinde egemen haklar tanır (ilan gerektirir).',
  },
  {
    id: 'acik_deniz',
    name: 'Açık Deniz',
    range: '>200 Deniz Mili',
    color: '#1E3A5F',
    hava_sahasi: 'Tüm Devletlere Serbest',
    su_sutunu: 'Ortak Kullanım / Serbest',
    deniz_tabani: 'İnsanlığın Ortak Mirası',
    serbest_gecis: 'Tam Seyrüsefer Serbestisi',
    summary: 'Hiçbir devletin egemenliğine tabi olmayan, tüm devletlerin barışçıl kullanımına açık uluslararası deniz alanıdır.',
  },
];

export function evaluateMaritimeZones(meta, territorialNm = 6.0) {
  const tNm = clamp(Number(territorialNm) || 6.0, 3.0, 12.0);
  const tNmRound = round1(tNm);
  const tLabel = Math.abs(tNmRound - Math.round(tNmRound)) < 1e-4 ? String(Math.round(tNmRound)) : tNmRound.toFixed(1);

  const xBaseline = meta?.bounds?.xBaseline ?? -5.6;
  const xTerr = nmToX(meta, tNm);
  const xContig = nmToX(meta, 24.0);
  const xShelfBreak = meta?.bounds?.xShelfBreak ?? 1.8;
  const xMeb = nmToX(meta, 200.0);
  const xMax = meta?.bounds?.xMax ?? 12.0;

  const frac = (tNm - 3.0) / 9.0;
  const terrPct = round1(26.0 + 45.5 * Math.pow(frac, 0.85));
  const highSeasPct = round1(100.0 - terrPct);

  let corridorStatus = 'Kritik Daralma — Hakkaniyet ve Anlaşma Gerektirir';
  if (tNm <= 4.5) corridorStatus = 'Geniş Açık Deniz Geçiş Koridoru';
  else if (tNm <= 7.5) corridorStatus = 'Dengeli Açık Deniz Koridoru (Yarı Kapalı Deniz Statüsü)';
  else if (tNm <= 10.0) corridorStatus = 'Daralan Koridor — Seyrüsefer Sıkışması';

  const baseMatrix = meta?.maritime?.zonesDefault6nm?.rights_matrix || FALLBACK_RIGHTS_MATRIX;
  const rightsMatrix = baseMatrix.map((row) => {
    const copy = { ...row };
    if (copy.id === 'kara_sulari') copy.range = `0 – ${tLabel} Deniz Mili`;
    else if (copy.id === 'bitisik_bolge') copy.range = `${tLabel} – 24 Deniz Mili`;
    return copy;
  });

  return {
    territorial_nm: tNmRound,
    territorialNm: tNmRound,
    contiguous_nm: 24.0,
    contiguousNm: 24.0,
    meb_nm: 200.0,
    mebNm: 200.0,
    shelf_nm: 200.0,
    shelfNm: 200.0,
    x_baseline: xBaseline,
    xBaseline,
    x_territorial: round1(xTerr * 1000) / 1000,
    xTerritorial: xTerr,
    x_contiguous: xContig,
    xContiguous: xContig,
    x_shelf_break: xShelfBreak,
    xShelfBreak,
    x_meb: xMeb,
    xMeb,
    x_max: xMax,
    xMax,
    semi_enclosed_territorial_pct: terrPct,
    territorialSharePct: terrPct,
    semi_enclosed_high_seas_pct: highSeasPct,
    highSeasSharePct: highSeasPct,
    corridor_status_tr: corridorStatus,
    corridorStatus,
    rights_matrix: rightsMatrix,
    rightsMatrix,
  };
}

// =============================================================================
// 3. MODE 2 PHYSICS: TRANSBOUNDARY WATER BALANCE (1:1 WITH config.py)
// =============================================================================

export function evaluateWaterBalance(meta, params = {}) {
  const dam = clamp(Number(params.damPct ?? params.dam_pct ?? 42), 10.0, 80.0);
  const irr = clamp(Number(params.irrigPct ?? params.irrig_pct ?? 30), 5.0, 60.0);
  const clim = clamp(Number(params.climatePct ?? params.climate_pct ?? 100), 65.0, 130.0);
  const drip = Boolean(params.dripMode ?? params.drip_mode ?? true);
  const kktc = Boolean(params.kktcActive ?? params.kktc_active ?? true);

  const xDam = meta?.bounds?.xDam ?? -5.4;
  const xBorder = meta?.bounds?.xBorder ?? 2.8;

  // 1. Hydrological Mass Balance (m³/s)
  const inflowM3s = 500.0 * (clim / 100.0);
  const reservoirLevelPct = clamp(24.0 + 0.88 * dam * (0.65 + 0.35 * (clim / 100.0)), 15.0, 98.0);

  const holdFrac = 0.04 + 0.28 * Math.pow((dam - 10.0) / 70.0, 1.25);
  const damReleaseM3s = inflowM3s * (1.0 - holdFrac);

  const waterLossPct = drip ? 10.0 : 45.0;
  const grossDrawFactor = drip ? 0.52 : 1.0;
  const irrigDiversionM3s = damReleaseM3s * grossDrawFactor * (irr / 100.0);
  const returnFlowM3s = irrigDiversionM3s * (drip ? 0.06 : 0.14);
  const evapLossM3s = irrigDiversionM3s * (waterLossPct / 100.0);

  const kktcSupplyMcm = kktc ? 75.0 : 0.0;
  const borderDischargeM3s = Math.max(25.0, damReleaseM3s - irrigDiversionM3s + returnFlowM3s);

  // 2. Energy & Agriculture Outputs
  const hesMw = round1(140.0 + 620.0 * Math.pow(dam / 80.0, 0.65) * Math.pow(clim / 100.0, 0.55));
  const effCropRatio = (irr / 100.0) * (drip ? 0.9 : 0.55);
  const agriYieldRaw = 100.0 * (1.0 - Math.exp(-effCropRatio / 0.115));
  const salinityPen = drip ? 0.0 : 7.0 * Math.max(0.0, (irr - 35.0) / 25.0);
  const agriYieldPct = clamp(agriYieldRaw * (0.86 + 0.14 * Math.min(clim / 100.0, 1.15)) - salinityPen, 18.0, 99.0);

  const wetlandHealthPct = clamp(15.0 + 82.0 * smootherstep(95.0, 310.0, borderDischargeM3s), 10.0, 97.0);

  // 3. Four-Pillar COĞ.11.3.2 Scores (0..100)
  const hesScore = Math.min(97.0, 32.0 + 65.0 * smootherstep(180.0, 620.0, hesMw));
  const wasteBonus = drip ? 5.0 : -8.0;
  const economicScore = clamp(0.44 * hesScore + 0.56 * agriYieldPct + wasteBonus, 10.0, 97.0);

  const envTechAdj = drip ? 6.0 : -14.0;
  const environmentalScore = clamp(wetlandHealthPct + envTechAdj, 8.0, 97.0);

  const flowShare = borderDischargeM3s / Math.max(inflowM3s, 1.0);
  const polFlow = 96.0 * smootherstep(95.0, 290.0, borderDischargeM3s);
  const polShare = 96.0 * smootherstep(0.32, 0.72, flowShare);
  const politicalScore = clamp(0.56 * polFlow + 0.44 * polShare + (kktc ? 4.0 : 0.0), 8.0, 97.0);

  const socioculturalScore = clamp(
    0.34 * agriYieldPct + 0.30 * environmentalScore + 0.22 * politicalScore + (kktc ? 13.0 : 2.0),
    15.0,
    97.0
  );

  let diplomacyStatus = 'Yüksek Gerilim (Su Krizi)';
  let diplomacyColor = '#DC2626';
  if (politicalScore >= 72.0 && environmentalScore >= 68.0) {
    diplomacyStatus = 'Sürdürülebilir İş Birliği';
    diplomacyColor = '#16A34A';
  } else if (politicalScore >= 48.0 && environmentalScore >= 45.0) {
    diplomacyStatus = 'Hassas Denge';
    diplomacyColor = '#D97706';
  }

  const qMidIrrig = Math.max(25.0, damReleaseM3s - 0.55 * irrigDiversionM3s);
  const qDelta = Math.max(20.0, borderDischargeM3s * 0.94);

  const dischargeProfile = [
    { label: 'Yukarı Çığır', x: -10.5, q: round1(inflowM3s) },
    { label: 'Kaynak', x: -8.2, q: round1(inflowM3s * 1.02) },
    { label: 'Baraj Gölü', x: -6.2, q: round1(inflowM3s) },
    { label: 'Baraj & HES', x: xDam, q: round1(damReleaseM3s) },
    { label: 'Sulama Baş.', x: -3.2, q: round1(damReleaseM3s * 0.96) },
    { label: 'Orta Ova', x: -0.6, q: round1(qMidIrrig) },
    { label: 'Ova Çıkışı', x: 1.6, q: round1(borderDischargeM3s * 1.02) },
    { label: 'Sınır Hattı', x: xBorder, q: round1(borderDischargeM3s) },
    { label: 'Aşağı Çığır', x: 6.5, q: round1(borderDischargeM3s * 0.97) },
    { label: 'Delta / Sulak', x: 10.5, q: round1(qDelta) },
  ];

  const irrigMethodTr = drip ? 'Damla Sulama (%10 Kayıp)' : 'Salma Sulama (%45 Kayıp)';

  return {
    dam_pct: round1(dam),
    damPct: round1(dam),
    irrig_pct: round1(irr),
    irrigPct: round1(irr),
    drip_mode: drip,
    dripMode: drip,
    irrig_method_tr: irrigMethodTr,
    irrigMethod: irrigMethodTr,
    climate_pct: round1(clim),
    climatePct: round1(clim),
    kktc_active: kktc,
    kktcActive: kktc,
    inflow_m3s: round1(inflowM3s),
    inflowM3s: round1(inflowM3s),
    dam_release_m3s: round1(damReleaseM3s),
    damReleaseM3s: round1(damReleaseM3s),
    irrig_diversion_m3s: round1(irrigDiversionM3s),
    irrigDiversionM3s: round1(irrigDiversionM3s),
    evap_loss_m3s: round1(evapLossM3s),
    evapLossM3s: round1(evapLossM3s),
    reservoir_level_pct: round1(reservoirLevelPct),
    reservoirLevelPct: round1(reservoirLevelPct),
    hes_mw: hesMw,
    hesMw,
    agri_yield_pct: round1(agriYieldPct),
    agriYieldPct: round1(agriYieldPct),
    water_loss_pct: waterLossPct,
    waterLossPct,
    border_discharge_m3s: round1(borderDischargeM3s),
    borderDischargeM3s: round1(borderDischargeM3s),
    wetland_health_pct: round1(wetlandHealthPct),
    wetlandHealthPct: round1(wetlandHealthPct),
    kktc_supply_mcm: kktcSupplyMcm,
    kktcSupplyMcm: kktcSupplyMcm,
    economic_score: round1(economicScore),
    economicScore: round1(economicScore),
    environmental_score: round1(environmentalScore),
    environmentalScore: round1(environmentalScore),
    political_score: round1(politicalScore),
    politicalScore: round1(politicalScore),
    sociocultural_score: round1(socioculturalScore),
    socioculturalScore: round1(socioculturalScore),
    diplomacy_status_tr: diplomacyStatus,
    diplomacyStatus,
    diplomacy_color_hex: diplomacyColor,
    diplomacyColor,
    discharge_profile: dischargeProfile,
    dischargeProfile,
  };
}

// =============================================================================
// 4. SHARED HELPERS FOR TAGGING & DISPOSING GROUPS
// =============================================================================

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

function buildVerticalCurtainGeometry({ xPos, yMin, yMax, segsY, topY, sampleSeabed }) {
  const pos = new Float32Array((segsY + 1) * 2 * 3);
  const uvs = new Float32Array((segsY + 1) * 2 * 2);
  const indices = [];

  for (let i = 0; i <= segsY; i++) {
    const t = i / segsY;
    const gy = yMin + t * (yMax - yMin);
    const zBed = sampleSeabed(xPos, gy);
    const botY = Math.min(zBed, -0.02);
    const wz = -gy;

    const i0 = i * 2;
    pos[i0 * 3 + 0] = xPos;
    pos[i0 * 3 + 1] = botY;
    pos[i0 * 3 + 2] = wz;
    uvs[i0 * 2 + 0] = t;
    uvs[i0 * 2 + 1] = 0.0;

    const i1 = i0 + 1;
    pos[i1 * 3 + 0] = xPos;
    pos[i1 * 3 + 1] = topY;
    pos[i1 * 3 + 2] = wz;
    uvs[i1 * 2 + 0] = t;
    uvs[i1 * 2 + 1] = 1.0;

    if (i < segsY) {
      const a = i0;
      const b = i0 + 1;
      const c = i0 + 2;
      const d = i0 + 3;
      indices.push(a, c, d, a, d, b);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

// =============================================================================
// 5. MODE 1: MAVI VATAN MARITIME OVERLAYS & ARCHITECTURAL MODELS
// =============================================================================

export function createMaritimeOverlays({
  parentGroup,
  meta,
  xs,
  ys,
  mvHeights,
  sampleMvTerrain,
  sunDir,
}) {
  const root = new THREE.Group();
  root.name = 'MaviVatan_Overlays_Root';
  parentGroup.add(root);

  const pickMeshes = [];
  const bounds = meta.bounds;
  const nx = meta.grid.nx;
  const ny = meta.grid.ny;
  const xBaseline = bounds.xBaseline ?? -5.6;
  const xShelfBreak = bounds.xShelfBreak ?? 1.8;
  const xSlopeFoot = bounds.xSlopeFoot ?? 6.0;
  const xContig = nmToX(meta, 24.0);
  const xMeb = nmToX(meta, 200.0);
  const islandCenter = meta.maritime?.structures?.island_center || { x: -3.8, y: 2.6, z: 0.67 };

  // ---------------------------------------------------------------------------
  // 5A. Crystal-Clear Ocean Surface Mesh (nx x ny at y = 0.004 with aDepth)
  // ---------------------------------------------------------------------------
  const nTop = nx * ny;
  const oceanPos = new Float32Array(nTop * 3);
  const oceanNorm = new Float32Array(nTop * 3);
  const oceanDepth = new Float32Array(nTop);
  for (let iy = 0; iy < ny; iy++) {
    const wz = -ys[iy];
    const row = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const idx = row + ix;
      const zt = mvHeights[idx];
      oceanPos[idx * 3 + 0] = xs[ix];
      oceanPos[idx * 3 + 1] = 0.004;
      oceanPos[idx * 3 + 2] = wz;
      oceanNorm[idx * 3 + 0] = 0;
      oceanNorm[idx * 3 + 1] = 1;
      oceanNorm[idx * 3 + 2] = 0;
      oceanDepth[idx] = Math.max(0.0, -zt);
    }
  }
  const oceanIdx = new Uint32Array((nx - 1) * (ny - 1) * 6);
  let ptr = 0;
  for (let iy = 0; iy < ny - 1; iy++) {
    const r0 = iy * nx;
    const r1 = (iy + 1) * nx;
    for (let ix = 0; ix < nx - 1; ix++) {
      const v00 = r0 + ix;
      const v10 = r0 + ix + 1;
      const v01 = r1 + ix;
      const v11 = r1 + ix + 1;
      // CCW upward (+Y) with wz = -y_geo
      oceanIdx[ptr++] = v00;
      oceanIdx[ptr++] = v10;
      oceanIdx[ptr++] = v11;
      oceanIdx[ptr++] = v00;
      oceanIdx[ptr++] = v11;
      oceanIdx[ptr++] = v01;
    }
  }
  const oceanGeo = new THREE.BufferGeometry();
  oceanGeo.setAttribute('position', new THREE.BufferAttribute(oceanPos, 3));
  oceanGeo.setAttribute('normal', new THREE.BufferAttribute(oceanNorm, 3));
  oceanGeo.setAttribute('aDepth', new THREE.BufferAttribute(oceanDepth, 1));
  oceanGeo.setIndex(new THREE.BufferAttribute(oceanIdx, 1));

  const { material: oceanMat, uniforms: oceanUniforms } = createOceanSurfaceMaterial({ sunDir });
  oceanUniforms.uBaselineX.value = xBaseline;
  oceanUniforms.uContiguousX.value = xContig;
  oceanUniforms.uMebX.value = xMeb;
  oceanUniforms.uIslandCenterXZ.value.set(islandCenter.x, -islandCenter.y);

  const oceanMesh = new THREE.Mesh(oceanGeo, oceanMat);
  oceanMesh.name = 'Ocean_Surface';
  oceanMesh.renderOrder = 6;
  root.add(oceanMesh);

  // ---------------------------------------------------------------------------
  // 5B. Vertical Ocean Water-Column Cutaway Walls (South, East, North)
  // ---------------------------------------------------------------------------
  const { material: oceanWallMat, uniforms: oceanWallUniforms } = createOceanCutawayMaterial();
  const oceanWallsGroup = new THREE.Group();
  oceanWallsGroup.name = 'Ocean_Cutaway_Walls';

  function addOceanEdgeStrip(pointsGeo) {
    const count = pointsGeo.length;
    const pos = new Float32Array(count * 2 * 3);
    const idx = [];
    for (let i = 0; i < count; i++) {
      const { x, y, z } = pointsGeo[i];
      const wz = -y;
      const topY = 0.004;
      const botY = Math.min(z, 0.004);
      pos[i * 6 + 0] = x;
      pos[i * 6 + 1] = topY;
      pos[i * 6 + 2] = wz;
      pos[i * 6 + 3] = x;
      pos[i * 6 + 4] = botY;
      pos[i * 6 + 5] = wz;
      if (i < count - 1) {
        const d0 = -z;
        const d1 = -pointsGeo[i + 1].z;
        if (d0 > 0.005 || d1 > 0.005) {
          const a = i * 2;
          const b = a + 1;
          const c = a + 2;
          const d = a + 3;
          idx.push(a, b, d, a, d, c);
        }
      }
    }
    if (idx.length === 0) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setIndex(idx);
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, oceanWallMat);
    m.renderOrder = 7;
    oceanWallsGroup.add(m);
  }

  // South edge (iy = 0, gy = -7.0)
  const southPts = [];
  for (let ix = 0; ix < nx; ix++) southPts.push({ x: xs[ix], y: ys[0], z: mvHeights[ix] });
  addOceanEdgeStrip(southPts);

  // East edge (ix = nx - 1, gx = +12.0)
  const eastPts = [];
  for (let iy = 0; iy < ny; iy++) eastPts.push({ x: xs[nx - 1], y: ys[iy], z: mvHeights[iy * nx + (nx - 1)] });
  addOceanEdgeStrip(eastPts);

  // North edge (iy = ny - 1, gy = +7.0)
  const northPts = [];
  for (let ix = nx - 1; ix >= 0; ix--) northPts.push({ x: xs[ix], y: ys[ny - 1], z: mvHeights[(ny - 1) * nx + ix] });
  addOceanEdgeStrip(northPts);

  root.add(oceanWallsGroup);

  // ---------------------------------------------------------------------------
  // 5C. Maritime Jurisdiction Curtains & Volumes
  // ---------------------------------------------------------------------------
  const zoneCurtainUniforms = [];

  // 1) Esas Hat (Baseline) + İç Sular Buoys
  const icSularGroup = new THREE.Group();
  icSularGroup.name = 'Zone_IcSular_EsasHat';
  const baseCurtain = createZoneCurtainMaterial(0xfacc15, 0.34);
  zoneCurtainUniforms.push(baseCurtain.uniforms);
  const baseGeo = buildVerticalCurtainGeometry({
    xPos: xBaseline,
    yMin: bounds.yMin,
    yMax: bounds.yMax,
    segsY: 64,
    topY: 0.24,
    sampleSeabed: sampleMvTerrain,
  });
  const baseMesh = new THREE.Mesh(baseGeo, baseCurtain.material);
  baseMesh.renderOrder = 9;
  icSularGroup.add(baseMesh);

  // Crisp glowing golden baseline cable at sea level
  const baseLinePts = [];
  for (let i = 0; i <= 48; i++) {
    const gy = bounds.yMin + (i / 48) * (bounds.yMax - bounds.yMin);
    const zt = sampleMvTerrain(xBaseline, gy);
    baseLinePts.push(geoToWorld(xBaseline, gy, Math.max(zt + 0.03, 0.045)));
  }
  const baseTubeGeo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(baseLinePts), 64, 0.036, 8, false);
  const baseTubeMat = new THREE.MeshStandardMaterial({
    color: 0xfacc15,
    emissive: 0xd97706,
    emissiveIntensity: 0.45,
    roughness: 0.3,
  });
  const baseTubeMesh = new THREE.Mesh(baseTubeGeo, baseTubeMat);
  baseTubeMesh.renderOrder = 10;
  icSularGroup.add(baseTubeMesh);

  // Teal inner-water buoys inside recessed Anatolian bay
  const buoyGeo = new THREE.ConeGeometry(0.08, 0.22, 10);
  const buoyMat = new THREE.MeshStandardMaterial({
    color: 0x14b8a6,
    emissive: 0x0d9488,
    emissiveIntensity: 0.4,
    roughness: 0.32,
  });
  for (const [bx, by] of [[-6.45, -0.35], [-6.25, 0.55], [-6.15, 1.35], [-5.9, -1.25]]) {
    if (sampleMvTerrain(bx, by) < -0.02) {
      const b = new THREE.Mesh(buoyGeo, buoyMat);
      b.position.copy(geoToWorld(bx, by, 0.07));
      icSularGroup.add(b);
    }
  }
  root.add(icSularGroup);

  // 2) Kara Suları (Movable Outer Curtain + Airspace Canopy + Island Territorial Ring!)
  const karaSulariGroup = new THREE.Group();
  karaSulariGroup.name = 'Zone_KaraSulari';

  const terrCurtain = createZoneCurtainMaterial(0x0ea5e9, 0.42);
  zoneCurtainUniforms.push(terrCurtain.uniforms);
  const terrSegsY = 64;
  const terrGeo = buildVerticalCurtainGeometry({
    xPos: nmToX(meta, 6.0),
    yMin: bounds.yMin,
    yMax: bounds.yMax,
    segsY: terrSegsY,
    topY: 0.88,
    sampleSeabed: sampleMvTerrain,
  });
  const terrMesh = new THREE.Mesh(terrGeo, terrCurtain.material);
  terrMesh.renderOrder = 11;
  karaSulariGroup.add(terrMesh);

  // Airspace Sovereignty Ceiling Canopy (illustrates full Hava Sahası sovereignty in Kara Suları!)
  const airGeo = new THREE.PlaneGeometry(1.0, bounds.yMax - bounds.yMin);
  airGeo.rotateX(-Math.PI / 2);
  const airMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.085,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const airMesh = new THREE.Mesh(airGeo, airMat);
  airMesh.position.y = 0.88;
  airMesh.renderOrder = 11;
  karaSulariGroup.add(airMesh);

  // Crisp glowing top rim bar for Kara Suları outer boundary (airspace + sea level)
  const rimBarGeo = new THREE.CylinderGeometry(0.028, 0.028, bounds.yMax - bounds.yMin, 10);
  rimBarGeo.rotateX(Math.PI / 2);
  const rimBarMat = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    emissive: 0x0284c7,
    emissiveIntensity: 0.65,
    roughness: 0.25,
  });
  const terrTopRim = new THREE.Mesh(rimBarGeo, rimBarMat);
  terrTopRim.position.set(nmToX(meta, 6.0), 0.88, 0);
  karaSulariGroup.add(terrTopRim);

  const terrSeaRim = new THREE.Mesh(rimBarGeo, rimBarMat);
  terrSeaRim.position.set(nmToX(meta, 6.0), 0.035, 0);
  karaSulariGroup.add(terrSeaRim);

  // Expanding Island Territorial Ring around coastal island (illustrates semi-enclosed sea corridor compression!)
  const islCurtain = createZoneCurtainMaterial(0x38bdf8, 0.34);
  zoneCurtainUniforms.push(islCurtain.uniforms);
  const islRingGeo = new THREE.CylinderGeometry(1.0, 1.0, 0.56, 64, 1, true);
  const islRingMesh = new THREE.Mesh(islRingGeo, islCurtain.material);
  islRingMesh.position.set(islandCenter.x, 0.26, -islandCenter.y);
  islRingMesh.renderOrder = 10;
  karaSulariGroup.add(islRingMesh);

  const islTopTorus = new THREE.Mesh(
    new THREE.TorusGeometry(1.0, 0.024, 8, 64),
    rimBarMat
  );
  islTopTorus.rotation.x = Math.PI / 2;
  islTopTorus.position.set(islandCenter.x, 0.54, -islandCenter.y);
  karaSulariGroup.add(islTopTorus);

  root.add(karaSulariGroup);

  // 3) Bitişik Bölge (24 NM outer boundary curtain — water column only, clean clearance around Sondaj Gemisi!)
  const bitisikGroup = new THREE.Group();
  bitisikGroup.name = 'Zone_BitisikBolge';
  const contigCurtain = createZoneCurtainMaterial(0x06b6d4, 0.28);
  zoneCurtainUniforms.push(contigCurtain.uniforms);
  const drillPosCfg = meta.maritime?.structures?.drilling_vessel || { x: 0.55, y: 0.35 };
  const contigGeo = buildVerticalCurtainGeometry({
    xPos: xContig,
    yMin: bounds.yMin,
    yMax: bounds.yMax,
    segsY: 72,
    topY: 0.08,
    sampleSeabed: sampleMvTerrain,
  });
  // Gently dip the curtain crest slightly below the drilling ship's hull where it passes nearby so zero bar clips the ship!
  const cPosA = contigGeo.getAttribute('position');
  for (let i = 0; i < cPosA.count; i += 2) {
    const gy = -cPosA.getZ(i);
    const dShip = Math.abs(gy - drillPosCfg.y);
    if (dShip < 0.65) {
      const dip = Math.cos((dShip / 0.65) * (Math.PI * 0.5));
      cPosA.setY(i + 1, 0.08 - dip * 0.14);
    }
  }
  cPosA.needsUpdate = true;
  const contigMesh = new THREE.Mesh(contigGeo, contigCurtain.material);
  contigMesh.renderOrder = 9;
  bitisikGroup.add(contigMesh);

  // Split glowing sea-level rim segments cleanly north & south of the drilling ship clearance corridor
  const contigRimMat = new THREE.MeshStandardMaterial({
    color: 0x22d3ee,
    emissive: 0x0891b2,
    emissiveIntensity: 0.55,
    roughness: 0.28,
  });
  const gapS = drillPosCfg.y - 0.58;
  const gapN = drillPosCfg.y + 0.58;
  for (const [yA, yB] of [[bounds.yMin, gapS], [gapN, bounds.yMax]]) {
    const len = Math.max(0.2, yB - yA);
    const g = new THREE.CylinderGeometry(0.024, 0.024, len, 10);
    g.rotateX(Math.PI / 2);
    const m = new THREE.Mesh(g, contigRimMat);
    m.position.set(xContig, 0.055, -(yA + yB) * 0.5);
    bitisikGroup.add(m);
  }
  root.add(bitisikGroup);

  // 4) Kıta Sahanlığı Seabed Isobath Contour Ribbons (-200 m shelf break & slope foot)
  const shelfGroup = new THREE.Group();
  shelfGroup.name = 'Zone_KitaSahanligi_Ribbons';
  const amberTubeMat = new THREE.MeshStandardMaterial({
    color: 0xf59e0b,
    emissive: 0xd97706,
    emissiveIntensity: 0.72,
    roughness: 0.28,
  });
  for (const [xEdge, rad] of [[xShelfBreak, 0.042], [xSlopeFoot, 0.036]]) {
    const pts = [];
    for (let i = 0; i <= 56; i++) {
      const gy = bounds.yMin + (i / 56) * (bounds.yMax - bounds.yMin);
      const zBed = sampleMvTerrain(xEdge, gy);
      pts.push(geoToWorld(xEdge, gy, zBed + 0.035));
    }
    const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 64, rad, 8, false);
    const m = new THREE.Mesh(g, amberTubeMat);
    m.renderOrder = 8;
    shelfGroup.add(m);
  }
  root.add(shelfGroup);

  // 5) MEB (200 NM outer curtain at x = 9.4 — full water column + seabed, NO airspace!)
  const mebGroup = new THREE.Group();
  mebGroup.name = 'Zone_MEB';
  const mebCurtain = createZoneCurtainMaterial(0x2563eb, 0.36);
  zoneCurtainUniforms.push(mebCurtain.uniforms);
  const mebGeo = buildVerticalCurtainGeometry({
    xPos: xMeb,
    yMin: bounds.yMin,
    yMax: bounds.yMax,
    segsY: 64,
    topY: 0.34,
    sampleSeabed: sampleMvTerrain,
  });
  const mebMesh = new THREE.Mesh(mebGeo, mebCurtain.material);
  mebMesh.renderOrder = 10;
  mebGroup.add(mebMesh);

  const mebRim = new THREE.Mesh(
    rimBarGeo,
    new THREE.MeshStandardMaterial({
      color: 0x60a5fa,
      emissive: 0x2563eb,
      emissiveIntensity: 0.65,
      roughness: 0.25,
    })
  );
  mebRim.position.set(xMeb, 0.34, 0);
  mebGroup.add(mebRim);
  root.add(mebGroup);

  // ---------------------------------------------------------------------------
  // 5D. Coastal Port Pier & Lighthouse
  // ---------------------------------------------------------------------------
  const structuresGroup = new THREE.Group();
  structuresGroup.name = 'MV_Coastal_Structures';

  const pierCfg = meta.maritime?.structures?.port_pier || { x: -5.88, y: -2.95, z: 0.1413, length: 0.95, width: 0.34 };
  const concreteMat = new THREE.MeshStandardMaterial({ color: 0xb9bec4, roughness: 0.82, metalness: 0.05 });
  const darkMetalMat = new THREE.MeshStandardMaterial({ color: 0x2d3748, roughness: 0.45, metalness: 0.65 });
  const whitePaintMat = new THREE.MeshStandardMaterial({ color: 0xf4f6f8, roughness: 0.42, metalness: 0.08 });
  const redPaintMat = new THREE.MeshStandardMaterial({ color: 0xc81e1e, roughness: 0.42, metalness: 0.12 });
  const yellowPaintMat = new THREE.MeshStandardMaterial({ color: 0xeab308, roughness: 0.38, metalness: 0.18 });

  const pierDeck = new THREE.Mesh(new THREE.BoxGeometry(pierCfg.length, 0.24, pierCfg.width), concreteMat);
  pierDeck.position.copy(geoToWorld(pierCfg.x + pierCfg.length * 0.32, pierCfg.y, 0.06));
  pierDeck.castShadow = true;
  pierDeck.receiveShadow = true;
  structuresGroup.add(pierDeck);

  // Pier pilings reaching down into seabed
  const pilingGeo = new THREE.CylinderGeometry(0.032, 0.035, 0.55, 8);
  for (const dx of [0.15, 0.55, 0.85]) {
    for (const dy of [-0.12, 0.12]) {
      const p = new THREE.Mesh(pilingGeo, darkMetalMat);
      p.position.copy(geoToWorld(pierCfg.x - 0.1 + dx, pierCfg.y + dy, -0.15));
      structuresGroup.add(p);
    }
  }
  tagFeature(structuresGroup, 'ic_sular');

  // Red & White Coastal Lighthouse
  const lhCfg = meta.maritime?.structures?.lighthouse || { x: -5.78, y: -3.55, z: 0.1497, height: 0.46 };
  const lhGroup = new THREE.Group();
  const lhZ = sampleMvTerrain(lhCfg.x, lhCfg.y);
  lhGroup.position.copy(geoToWorld(lhCfg.x, lhCfg.y, lhZ));

  const lhPlinth = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.17, 0.14, 12), concreteMat);
  lhPlinth.position.y = 0.03;
  lhPlinth.castShadow = true;
  lhGroup.add(lhPlinth);

  const lhLower = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.115, lhCfg.height * 0.45, 14), whitePaintMat);
  lhLower.position.y = 0.10 + lhCfg.height * 0.225;
  lhLower.castShadow = true;
  lhGroup.add(lhLower);

  const lhBand = new THREE.Mesh(new THREE.CylinderGeometry(0.072, 0.085, lhCfg.height * 0.28, 14), redPaintMat);
  lhBand.position.y = 0.10 + lhCfg.height * 0.59;
  lhBand.castShadow = true;
  lhGroup.add(lhBand);

  const lhUpper = new THREE.Mesh(new THREE.CylinderGeometry(0.064, 0.072, lhCfg.height * 0.22, 14), whitePaintMat);
  lhUpper.position.y = 0.10 + lhCfg.height * 0.84;
  lhGroup.add(lhUpper);

  const lhBeaconMat = new THREE.MeshStandardMaterial({
    color: 0xfef08a,
    emissive: 0xfacc15,
    emissiveIntensity: 1.4,
    roughness: 0.15,
  });
  const lhLantern = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.09, 12), lhBeaconMat);
  lhLantern.position.y = 0.10 + lhCfg.height + 0.02;
  lhGroup.add(lhLantern);

  const lhRoof = new THREE.Mesh(new THREE.ConeGeometry(0.078, 0.09, 12), redPaintMat);
  lhRoof.position.y = 0.10 + lhCfg.height + 0.10;
  lhGroup.add(lhRoof);

  tagFeature(lhGroup, 'ic_sular');
  structuresGroup.add(lhGroup);
  root.add(structuresGroup);

  // ---------------------------------------------------------------------------
  // 5E. 4 Offshore Wind Turbines on Shallow Shelf
  // ---------------------------------------------------------------------------
  const windGroup = new THREE.Group();
  windGroup.name = 'MV_Offshore_Wind_Farm';
  const turbineRotors = [];
  const turbines = meta.maritime?.structures?.wind_turbines || [];
  const bladeGeo = new THREE.BoxGeometry(0.028, 0.34, 0.012);
  bladeGeo.translate(0, 0.17, 0);

  for (let i = 0; i < turbines.length; i++) {
    const wt = turbines[i];
    const tg = new THREE.Group();
    const zBed = sampleMvTerrain(wt.x, wt.y);
    tg.position.copy(geoToWorld(wt.x, wt.y, 0.0));

    // Yellow transition monopile extending cleanly down into seabed
    const monoH = Math.abs(zBed) + 0.16;
    const mono = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.048, monoH, 10), yellowPaintMat);
    mono.position.y = zBed + monoH * 0.5;
    mono.castShadow = true;
    tg.add(mono);

    // Tapered white mast up to hub_z
    const towerH = Math.max(0.45, wt.hub_z - 0.14);
    const tower = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.038, towerH, 10), whitePaintMat);
    tower.position.y = 0.14 + towerH * 0.5;
    tower.castShadow = true;
    tg.add(tower);

    const nacelle = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.052, 0.056), whitePaintMat);
    nacelle.position.set(0.02, wt.hub_z, 0);
    nacelle.castShadow = true;
    tg.add(nacelle);

    const rotor = new THREE.Group();
    rotor.position.set(0.08, wt.hub_z, 0);
    const hub = new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.065, 10), whitePaintMat);
    hub.rotation.z = -Math.PI / 2;
    rotor.add(hub);

    const scaleR = (wt.rotor_radius || 0.34) / 0.34;
    for (let b = 0; b < 3; b++) {
      const bladeWrap = new THREE.Group();
      bladeWrap.rotation.x = (b * Math.PI * 2) / 3;
      const blade = new THREE.Mesh(bladeGeo, whitePaintMat);
      blade.scale.set(1, scaleR, 1);
      blade.rotation.y = 0.22;
      blade.castShadow = true;
      bladeWrap.add(blade);
      rotor.add(bladeWrap);
    }
    rotor.rotation.x = i * 1.1;
    tg.add(rotor);
    turbineRotors.push(rotor);
    windGroup.add(tg);
  }
  root.add(windGroup);

  // ---------------------------------------------------------------------------
  // 5F. Milli Sismik / Sondaj Gemisi + Underwater Drill String to Seabed!
  // ---------------------------------------------------------------------------
  const drillCfg = meta.maritime?.structures?.drilling_vessel || {
    x: 0.55,
    y: 0.35,
    z_sea: 0.0,
    z_seabed: -0.264,
    length: 1.35,
    beam: 0.36,
    heading_deg: 18.0,
  };
  const drillAnchor = new THREE.Group();
  drillAnchor.name = 'MV_Drilling_Vessel_Anchor';
  drillAnchor.position.copy(geoToWorld(drillCfg.x, drillCfg.y, 0.0));
  drillAnchor.rotation.y = THREE.MathUtils.degToRad(drillCfg.heading_deg || 18.0);

  const drillShip = new THREE.Group();
  drillShip.name = 'Sondaj_Gemisi';
  const hullNavyMat = new THREE.MeshStandardMaterial({ color: 0x0f2d4e, roughness: 0.38, metalness: 0.28 });
  const deckGreyMat = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.65, metalness: 0.15 });
  const glassMat = new THREE.MeshStandardMaterial({ color: 0x0c4a6e, roughness: 0.12, metalness: 0.85 });
  const heliMat = new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.62, metalness: 0.1 });

  const L = drillCfg.length || 1.35;
  const B = drillCfg.beam || 0.36;

  // Lower crimson anti-fouling keel + navy main hull + tapered bow
  const keel = new THREE.Mesh(new THREE.BoxGeometry(L * 0.82, 0.075, B * 0.94), redPaintMat);
  keel.position.set(-L * 0.04, -0.02, 0);
  drillShip.add(keel);

  const hull = new THREE.Mesh(new THREE.BoxGeometry(L * 0.84, 0.13, B), hullNavyMat);
  hull.position.set(-L * 0.04, 0.065, 0);
  hull.castShadow = true;
  hull.receiveShadow = true;
  drillShip.add(hull);

  // Pointed ship bow
  const bowGeo = new THREE.ConeGeometry(B * 0.68, L * 0.32, 4);
  bowGeo.rotateY(Math.PI / 4);
  bowGeo.rotateZ(-Math.PI / 2);
  bowGeo.scale(1.0, 0.42, 1.0);
  const bow = new THREE.Mesh(bowGeo, hullNavyMat);
  bow.position.set(L * 0.44, 0.072, 0);
  bow.castShadow = true;
  drillShip.add(bow);

  // Main deck slab
  const deck = new THREE.Mesh(new THREE.BoxGeometry(L * 0.80, 0.025, B * 0.92), deckGreyMat);
  deck.position.set(-L * 0.04, 0.135, 0);
  drillShip.add(deck);

  // Forward accommodation & bridge superstructure
  const bridge1 = new THREE.Mesh(new THREE.BoxGeometry(L * 0.24, 0.16, B * 0.82), whitePaintMat);
  bridge1.position.set(L * 0.22, 0.22, 0);
  bridge1.castShadow = true;
  drillShip.add(bridge1);

  const bridgeTop = new THREE.Mesh(new THREE.BoxGeometry(L * 0.16, 0.09, B * 0.92), whitePaintMat);
  bridgeTop.position.set(L * 0.23, 0.33, 0);
  bridgeTop.castShadow = true;
  drillShip.add(bridgeTop);

  const bridgeGlass = new THREE.Mesh(new THREE.BoxGeometry(L * 0.168, 0.042, B * 0.88), glassMat);
  bridgeGlass.position.set(L * 0.235, 0.34, 0);
  drillShip.add(bridgeGlass);

  // Bow Helipad Deck
  const helipad = new THREE.Mesh(new THREE.CylinderGeometry(0.145, 0.145, 0.022, 18), heliMat);
  helipad.position.set(L * 0.45, 0.24, 0);
  helipad.castShadow = true;
  drillShip.add(helipad);
  const heliRim = new THREE.Mesh(new THREE.TorusGeometry(0.125, 0.012, 6, 20), yellowPaintMat);
  heliRim.rotation.x = Math.PI / 2;
  heliRim.position.set(L * 0.45, 0.254, 0);
  drillShip.add(heliRim);

  // Signature Crimson-and-White Amidships Drilling Derrick Tower!
  const derrickBase = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.08, 0.24), redPaintMat);
  derrickBase.position.set(-0.04, 0.18, 0);
  drillShip.add(derrickBase);

  const derrickH = 0.62;
  const legGeo = new THREE.CylinderGeometry(0.012, 0.016, derrickH, 6);
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const leg = new THREE.Mesh(legGeo, redPaintMat);
      leg.position.set(-0.04 + sx * 0.068, 0.18 + derrickH * 0.5, sz * 0.068);
      leg.rotation.z = sx * 0.12;
      leg.rotation.x = -sz * 0.12;
      leg.castShadow = true;
      drillShip.add(leg);
    }
  }
  for (const ly of [0.32, 0.48, 0.64, 0.78]) {
    const f = 1.0 - (ly - 0.18) / (derrickH * 1.65);
    const frame = new THREE.Mesh(new THREE.BoxGeometry(0.19 * f, 0.022, 0.19 * f), whitePaintMat);
    frame.position.set(-0.04, ly, 0);
    drillShip.add(frame);
  }
  const crownBlock = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.075, 0.09), yellowPaintMat);
  crownBlock.position.set(-0.04, 0.18 + derrickH + 0.03, 0);
  crownBlock.castShadow = true;
  drillShip.add(crownBlock);

  // Aft twin orange/yellow deck cranes
  const craneBoom = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.025, 0.025), yellowPaintMat);
  craneBoom.position.set(-L * 0.30, 0.27, 0.11);
  craneBoom.rotation.z = 0.38;
  drillShip.add(craneBoom);

  drillAnchor.add(drillShip);

  // Underwater Steel Drill String & Seabed BOP Manifold extending straight into Kıta Sahanlığı seabed!
  const drillSeabedZ = sampleMvTerrain(drillCfg.x, drillCfg.y);
  const riserLen = Math.max(0.15, Math.abs(drillSeabedZ) + 0.18);
  const riserMat = new THREE.MeshStandardMaterial({
    color: 0xf59e0b,
    emissive: 0xb45309,
    emissiveIntensity: 0.45,
    roughness: 0.35,
    metalness: 0.55,
  });
  const drillRiser = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, riserLen, 10), riserMat);
  drillRiser.position.set(-0.04, drillSeabedZ + riserLen * 0.5, 0);
  drillAnchor.add(drillRiser);

  const bopBox = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 0.09, 10), yellowPaintMat);
  bopBox.position.set(-0.04, drillSeabedZ + 0.035, 0);
  drillAnchor.add(bopBox);

  // Generous invisible click proxy for effortless student discovery clicks on Sondaj Gemisi
  const drillProxy = new THREE.Mesh(
    new THREE.BoxGeometry(L * 1.35, 1.15, B * 2.2),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  drillProxy.position.set(0, 0.32, 0);
  drillAnchor.add(drillProxy);

  tagFeature(drillAnchor, 'sondaj_gemisi');
  pickMeshes.push(drillProxy);
  drillShip.traverse((c) => {
    if (c.isMesh) pickMeshes.push(c);
  });
  root.add(drillAnchor);

  // ---------------------------------------------------------------------------
  // 5G. International Transit Cargo Freighter (MEB / High Seas navigation lane)
  // ---------------------------------------------------------------------------
  const cargoCfg = meta.maritime?.structures?.cargo_freighter || {
    x: 5.8,
    y: -2.25,
    length: 1.55,
    beam: 0.34,
    heading_deg: -12.0,
  };
  const cargoAnchor = new THREE.Group();
  cargoAnchor.name = 'MV_Cargo_Freighter';
  cargoAnchor.position.copy(geoToWorld(cargoCfg.x, cargoCfg.y, 0.0));
  cargoAnchor.rotation.y = THREE.MathUtils.degToRad(cargoCfg.heading_deg || -12.0);

  const cL = cargoCfg.length || 1.55;
  const cB = cargoCfg.beam || 0.34;
  const cargoShip = new THREE.Group();
  const cHull = new THREE.Mesh(new THREE.BoxGeometry(cL * 0.86, 0.12, cB), darkMetalMat);
  cHull.position.set(0, 0.055, 0);
  cHull.castShadow = true;
  cargoShip.add(cHull);
  const cKeel = new THREE.Mesh(new THREE.BoxGeometry(cL * 0.84, 0.06, cB * 0.94), redPaintMat);
  cKeel.position.set(0, -0.015, 0);
  cargoShip.add(cKeel);

  const cBowGeo = new THREE.ConeGeometry(cB * 0.64, cL * 0.28, 4);
  cBowGeo.rotateY(Math.PI / 4);
  cBowGeo.rotateZ(-Math.PI / 2);
  cBowGeo.scale(1.0, 0.40, 1.0);
  const cBow = new THREE.Mesh(cBowGeo, darkMetalMat);
  cBow.position.set(cL * 0.52, 0.06, 0);
  cargoShip.add(cBow);

  // Colorful shipping container stacks
  const containerColors = [0xc2410c, 0x0f766e, 0x1d4ed8, 0xb45309, 0x991b1b, 0x334155];
  const containerMats = containerColors.map((hex) => new THREE.MeshStandardMaterial({ color: hex, roughness: 0.55 }));
  const cBoxGeo = new THREE.BoxGeometry(0.22, 0.075, 0.115);
  let cIdx = 0;
  for (const cx of [-0.26, -0.02, 0.22, 0.44]) {
    for (const cz of [-0.075, 0.075]) {
      for (let tier = 0; tier < 2; tier++) {
        const box = new THREE.Mesh(cBoxGeo, containerMats[cIdx % containerMats.length]);
        box.position.set(cx, 0.15 + tier * 0.078, cz);
        box.castShadow = true;
        cargoShip.add(box);
        cIdx++;
      }
    }
  }
  const aftBridge = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.28, cB * 0.84), whitePaintMat);
  aftBridge.position.set(-cL * 0.34, 0.24, 0);
  aftBridge.castShadow = true;
  cargoShip.add(aftBridge);
  const funnel = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.045, 0.14, 8), redPaintMat);
  funnel.position.set(-cL * 0.38, 0.41, 0);
  cargoShip.add(funnel);

  // Subtle translucent foam wake behind stern
  const wakeGeo = new THREE.PlaneGeometry(1.15, 0.36);
  wakeGeo.rotateX(-Math.PI / 2);
  const wakeMat = new THREE.MeshBasicMaterial({
    color: 0xe0f2fe,
    transparent: true,
    opacity: 0.30,
    depthWrite: false,
  });
  const wakeMesh = new THREE.Mesh(wakeGeo, wakeMat);
  wakeMesh.position.set(-cL * 0.85, 0.018, 0);
  cargoShip.add(wakeMesh);

  cargoAnchor.add(cargoShip);
  tagFeature(cargoAnchor, 'meb');
  root.add(cargoAnchor);

  // ---------------------------------------------------------------------------
  // 5H. Dynamic Update Methods for Mode 1
  // ---------------------------------------------------------------------------
  let currentTerrX = nmToX(meta, 6.0);
  let currentTerrNm = 6.0;

  function setTerritorialState(metrics) {
    currentTerrNm = metrics.territorial_nm;
    currentTerrX = metrics.xTerritorial;

    // Update ocean surface shader uniforms
    oceanUniforms.uTerritorialX.value = currentTerrX;
    const islandRadius = 0.96 + ((currentTerrNm - 3.0) / 9.0) * 1.18; // 0.96 @3NM -> 1.35 @6NM -> 2.14 @12NM
    oceanUniforms.uIslandTerrRadius.value = islandRadius;

    // Update movable Kara Suları curtain vertex X + seabed bottoms in-place
    const posAttr = terrGeo.getAttribute('position');
    for (let i = 0; i <= terrSegsY; i++) {
      const gy = bounds.yMin + (i / terrSegsY) * (bounds.yMax - bounds.yMin);
      const zBed = sampleMvTerrain(currentTerrX, gy);
      const botY = Math.min(zBed, -0.02);
      const i0 = i * 2;
      posAttr.setX(i0, currentTerrX);
      posAttr.setY(i0, botY);
      posAttr.setX(i0 + 1, currentTerrX);
    }
    posAttr.needsUpdate = true;

    // Update airspace ceiling canopy spanning xBaseline .. currentTerrX
    const spanX = Math.max(0.15, currentTerrX - xBaseline);
    airMesh.scale.x = spanX;
    airMesh.position.x = xBaseline + spanX * 0.5;
    terrTopRim.position.x = currentTerrX;
    terrSeaRim.position.x = currentTerrX;

    // Scale expanding island territorial sea ring
    islRingMesh.scale.set(islandRadius, 1.0, islandRadius);
    islTopTorus.scale.set(islandRadius, islandRadius, 1.0);
  }

  function setLayers(vis) {
    icSularGroup.visible = vis.icSular !== false;
    karaSulariGroup.visible = vis.karaSulari !== false;
    bitisikGroup.visible = vis.bitisikBolge !== false;
    shelfGroup.visible = vis.kitaSahanligi !== false;
    mebGroup.visible = vis.meb !== false;

    const showOcean = vis.oceanSurface !== false;
    oceanMesh.visible = showOcean;
    oceanWallsGroup.visible = showOcean;
    oceanUniforms.uOpacityScale.value = showOcean ? 1.0 : 0.0;
    oceanWallUniforms.uOpacityScale.value = showOcean ? 1.0 : 0.0;

    oceanUniforms.uShowIcSular.value = vis.icSular !== false ? 1.0 : 0.0;
    oceanUniforms.uShowKaraSulari.value = vis.karaSulari !== false ? 1.0 : 0.0;
    oceanUniforms.uShowBitisik.value = vis.bitisikBolge !== false ? 1.0 : 0.0;
    oceanUniforms.uShowMeb.value = vis.meb !== false ? 1.0 : 0.0;
  }

  function update(elapsed, dt) {
    oceanUniforms.uTime.value = elapsed;
    oceanWallUniforms.uTime.value = elapsed;
    for (let i = 0; i < zoneCurtainUniforms.length; i++) {
      zoneCurtainUniforms[i].uTime.value = elapsed;
    }

    // Spin offshore wind turbines gracefully
    for (let i = 0; i < turbineRotors.length; i++) {
      turbineRotors[i].rotation.x += dt * (1.55 + i * 0.12);
    }

    // Gentle Mediterranean wave heave & roll on drilling vessel & freighter
    drillShip.position.y = Math.sin(elapsed * 1.45) * 0.016;
    drillShip.rotation.z = Math.sin(elapsed * 1.1) * 0.018;
    drillShip.rotation.x = Math.cos(elapsed * 1.35) * 0.022;

    cargoShip.position.y = Math.sin(elapsed * 1.2 + 1.4) * 0.014;
    cargoShip.rotation.x = Math.sin(elapsed * 1.0 + 0.7) * 0.016;
    // Slow subtle cruise sway along heading
    cargoShip.position.x = Math.sin(elapsed * 0.22) * 0.35;

    // Lighthouse beacon gentle pulse
    lhBeaconMat.emissiveIntensity = 1.0 + 0.85 * Math.pow(0.5 + 0.5 * Math.sin(elapsed * 2.8), 2.0);
  }

  return {
    root,
    pickMeshes,
    setTerritorialState,
    setLayers,
    update,
    dispose() {
      disposeObjectTree(root);
    },
  };
}

// =============================================================================
// 6. MODE 2: TRANSBOUNDARY BASIN + DAM/HES + BORDER + WETLAND + KKTC 250m PIPE
// =============================================================================

export function createBasinHydroOverlays({
  parentGroup,
  meta,
  xs,
  ys,
  havzaHeights,
  havzaAuxBytes,
  sampleHavzaTerrain,
  sunDir,
}) {
  const root = new THREE.Group();
  root.name = 'Basin_Hydro_Overlays_Root';
  parentGroup.add(root);

  const pickMeshes = [];
  const nx = meta.grid.nx;
  const ny = meta.grid.ny;
  const structs = meta.basin.structures;
  const damCfg = structs.dam;
  const riverPts = structs.river_centerline;
  const borderPts = structs.border_line;
  const kktcCfg = structs.kktc_pipeline;
  const wetlandCenter = structs.wetland_center;

  // ---------------------------------------------------------------------------
  // 6A. Curved Concrete Arch/Gravity Dam, Spillway, Penstocks & HES Powerhouse
  // ---------------------------------------------------------------------------
  const damGroup = new THREE.Group();
  damGroup.name = 'Basin_Dam_HES';

  const damConcreteMat = new THREE.MeshStandardMaterial({ color: 0xb9bfc6, roughness: 0.78, metalness: 0.06 });
  const damDarkMat = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.58, metalness: 0.38 });
  const steelMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.42, metalness: 0.68 });
  const roofAccentMat = new THREE.MeshStandardMaterial({ color: 0x0e7490, roughness: 0.45, metalness: 0.25 });

  // Smooth continuous swept curved concrete arch-gravity dam wall spanning canyon gorge across Y!
  const archSegs = 28;
  const halfSpan = (damCfg.span_y || 2.45) * 0.58;
  const damBaseY = damCfg.z_bed - 0.16;
  const damCrestY = damCfg.crest_z;

  const damPos = [];
  const damIdx = [];
  const parapetPts = [];
  // Each cross-section ring has 4 corners: 0=upTop, 1=downTop, 2=downBot, 3=upBot
  for (let i = 0; i <= archSegs; i++) {
    const u = (i / archSegs) * 2.0 - 1.0; // -1..+1
    const gy = damCfg.y + u * halfSpan;
    const wz = -gy;
    const archX = damCfg.x - (1.0 - u * u) * 0.28;
    const topHalfT = 0.11 + (1.0 - u * u) * 0.04;
    const botHalfT = 0.22 + (1.0 - u * u) * 0.11;

    damPos.push(
      archX - topHalfT, damCrestY, wz,
      archX + topHalfT, damCrestY, wz,
      archX + botHalfT, damBaseY, wz,
      archX - botHalfT, damBaseY, wz
    );
    parapetPts.push(new THREE.Vector3(archX, damCrestY + 0.045, wz));

    if (i < archSegs) {
      const a = i * 4;
      const b = (i + 1) * 4;
      // Top face (0,1 -> +Y)
      damIdx.push(a + 0, a + 1, b + 1, a + 0, b + 1, b + 0);
      // Downstream sloped face (1,2 -> +X)
      damIdx.push(a + 1, a + 2, b + 2, a + 1, b + 2, b + 1);
      // Upstream face (3,0 -> -X)
      damIdx.push(a + 3, a + 0, b + 0, a + 3, b + 0, b + 3);
      // Bottom face
      damIdx.push(a + 2, a + 3, b + 3, a + 2, b + 3, b + 2);
    }
  }
  const damWallGeo = new THREE.BufferGeometry();
  damWallGeo.setAttribute('position', new THREE.Float32BufferAttribute(damPos, 3));
  damWallGeo.setIndex(damIdx);
  damWallGeo.computeVertexNormals();
  const damWallMesh = new THREE.Mesh(damWallGeo, damConcreteMat);
  damWallMesh.castShadow = true;
  damWallMesh.receiveShadow = true;
  damGroup.add(damWallMesh);

  // Smooth curved crest roadway parapet following the exact arch curve + spillway gate piers
  const parapetCurve = new THREE.CatmullRomCurve3(parapetPts);
  const crestWalk = new THREE.Mesh(new THREE.TubeGeometry(parapetCurve, 32, 0.088, 10, false), damDarkMat);
  crestWalk.castShadow = true;
  damGroup.add(crestWalk);

  for (const gateU of [-0.26, -0.09, 0.09, 0.26]) {
    const gY = damCfg.y + gateU * halfSpan;
    const gArchX = damCfg.x - (1.0 - gateU * gateU) * 0.28;
    const pier = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.28, 0.065), damDarkMat);
    pier.position.copy(geoToWorld(gArchX + 0.08, gY, damCrestY - 0.06));
    pier.castShadow = true;
    damGroup.add(pier);
  }

  // Animated Spillway Whitewater Chute cascading down downstream face of dam!
  const spillwayGeo = new THREE.PlaneGeometry(0.68, 1.32, 4, 10);
  const { material: spillwayWaterMat, uniforms: spillwayUniforms } = createFlowingWaterMaterial({
    isReservoir: false,
    opacity: 0.82,
  });
  spillwayUniforms.uShallowCol.value.set(0xbae6fd);
  spillwayUniforms.uDeepCol.value.set(0x38bdf8);
  spillwayUniforms.uFlowSpeed.value = 3.2;

  const spillwayMesh = new THREE.Mesh(spillwayGeo, spillwayWaterMat);
  spillwayMesh.position.copy(geoToWorld(damCfg.x + 0.16, damCfg.y, (damCrestY + damCfg.z_bed) * 0.48));
  spillwayMesh.rotation.order = 'YXZ';
  spillwayMesh.rotation.y = Math.PI / 2;
  spillwayMesh.rotation.x = -0.34;
  spillwayMesh.renderOrder = 8;
  damGroup.add(spillwayMesh);

  // Twin steel penstocks + riverside HES Powerhouse Hall + Transmission Pylon
  const phX = damCfg.x + 0.52;
  const phY = damCfg.y - 0.55;
  const phZ = sampleHavzaTerrain(phX, phY);
  const powerhouse = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.34, 0.42), damConcreteMat);
  powerhouse.position.copy(geoToWorld(phX, phY, Math.max(phZ, damCfg.z_bed) + 0.14));
  powerhouse.castShadow = true;
  powerhouse.receiveShadow = true;
  damGroup.add(powerhouse);

  const phRoof = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.05, 0.46), roofAccentMat);
  phRoof.position.copy(geoToWorld(phX, phY, Math.max(phZ, damCfg.z_bed) + 0.33));
  damGroup.add(phRoof);

  for (const dy of [-0.1, 0.1]) {
    const pStart = geoToWorld(damCfg.x + 0.02, damCfg.y - 0.38 + dy, damCrestY - 0.35);
    const pEnd = geoToWorld(phX - 0.15, phY + dy, Math.max(phZ, damCfg.z_bed) + 0.12);
    const penGeo = new THREE.TubeGeometry(new THREE.LineCurve3(pStart, pEnd), 6, 0.042, 8, false);
    const pen = new THREE.Mesh(penGeo, steelMat);
    pen.castShadow = true;
    damGroup.add(pen);
  }

  // Sleek high-voltage transmission pylon above powerhouse
  const pylonZ = sampleHavzaTerrain(damCfg.x + 0.35, damCfg.y - 1.22);
  const pylon = new THREE.Group();
  pylon.position.copy(geoToWorld(damCfg.x + 0.35, damCfg.y - 1.22, pylonZ));
  const pMast = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.045, 0.62, 6), steelMat);
  pMast.position.y = 0.31;
  pylon.add(pMast);
  const pArm1 = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.02, 0.30), steelMat);
  pArm1.position.y = 0.48;
  pylon.add(pArm1);
  const pArm2 = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.02, 0.22), steelMat);
  pArm2.position.y = 0.58;
  pylon.add(pArm2);
  damGroup.add(pylon);

  // Dynamic Reservoir Lake behind dam (x ∈ [-10.9, -5.44], y ∈ [-1.4, +3.4])
  const resSegX = 48;
  const resSegY = 40;
  const resX0 = -10.8;
  const resX1 = damCfg.x - 0.06;
  const resY0 = -1.45;
  const resY1 = 3.25;
  const resGeo = new THREE.PlaneGeometry(resX1 - resX0, resY1 - resY0, resSegX, resSegY);
  resGeo.rotateX(-Math.PI / 2);
  // Translate to world center: wx = (resX0+resX1)/2, wz = -(resY0+resY1)/2
  resGeo.translate((resX0 + resX1) * 0.5, 0, -(resY0 + resY1) * 0.5);

  const { material: resWaterMat, uniforms: resWaterUniforms } = createFlowingWaterMaterial({
    isReservoir: true,
    opacity: 0.90,
  });
  const reservoirMesh = new THREE.Mesh(resGeo, resWaterMat);
  reservoirMesh.name = 'Basin_Reservoir_Water';
  reservoirMesh.position.y = 1.42;
  reservoirMesh.renderOrder = 5;
  damGroup.add(reservoirMesh);

  // Generous invisible click proxy for Baraj & HES
  const damProxy = new THREE.Mesh(
    new THREE.BoxGeometry(2.6, 1.8, 3.0),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  damProxy.position.copy(geoToWorld(damCfg.x - 0.3, damCfg.y, 1.0));
  damGroup.add(damProxy);

  tagFeature(damGroup, 'baraj_hes');
  pickMeshes.push(damProxy);
  root.add(damGroup);

  // ---------------------------------------------------------------------------
  // 6B. Dynamic Transboundary River Ribbon along river_centerline[80]
  // ---------------------------------------------------------------------------
  const nRiver = riverPts.length;
  const riverPos = new Float32Array(nRiver * 2 * 3);
  const riverUv = new Float32Array(nRiver * 2 * 2);
  const riverIdx = [];

  // Precompute centerline normals in XY plane & arc length
  const riverMeta = [];
  let accumS = 0;
  for (let i = 0; i < nRiver; i++) {
    const p = riverPts[i];
    if (i > 0) {
      const prev = riverPts[i - 1];
      accumS += Math.hypot(p[0] - prev[0], p[1] - prev[1]);
    }
    const pPrev = riverPts[Math.max(0, i - 1)];
    const pNext = riverPts[Math.min(nRiver - 1, i + 1)];
    let tx = pNext[0] - pPrev[0];
    let ty = pNext[1] - pPrev[1];
    const len = Math.hypot(tx, ty) || 1;
    tx /= len;
    ty /= len;
    const nx2 = -ty;
    const ny2 = tx;
    riverMeta.push({ x: p[0], y: p[1], z: p[2], s: accumS, nx: nx2, ny: ny2, tx, ty });

    const i0 = i * 2;
    riverUv[i0 * 2 + 0] = accumS * 0.32;
    riverUv[i0 * 2 + 1] = 0.0;
    riverUv[(i0 + 1) * 2 + 0] = accumS * 0.32;
    riverUv[(i0 + 1) * 2 + 1] = 1.0;

    if (i < nRiver - 1) {
      const a = i0;
      const b = i0 + 1;
      const c = i0 + 2;
      const d = i0 + 3;
      // Verify CCW +Y facing: along +X, right side (-ny) -> left side (+ny)
      riverIdx.push(a, c, d, a, d, b);
    }
  }

  const riverGeo = new THREE.BufferGeometry();
  riverGeo.setAttribute('position', new THREE.BufferAttribute(riverPos, 3));
  riverGeo.setAttribute('uv', new THREE.BufferAttribute(riverUv, 2));
  riverGeo.setIndex(riverIdx);

  const { material: riverMat, uniforms: riverUniforms } = createFlowingWaterMaterial({
    isReservoir: false,
    opacity: 0.92,
  });
  const riverMesh = new THREE.Mesh(riverGeo, riverMat);
  riverMesh.name = 'Basin_Transboundary_River';
  riverMesh.renderOrder = 6;
  root.add(riverMesh);

  function rebuildRiverRibbon(damReleaseM3s, borderDischargeM3s) {
    const posA = riverGeo.getAttribute('position');
    const qUpNorm = clamp(damReleaseM3s / 430.0, 0.28, 1.25);
    const qDownNorm = clamp(borderDischargeM3s / 370.0, 0.16, 1.25);

    for (let i = 0; i < nRiver; i++) {
      const m = riverMeta[i];
      // Smooth longitudinal transition of discharge across irrigation plain (-3.2 .. +2.2)
      const irrigT = smootherstep(-3.4, 2.4, m.x);
      const localQ = qUpNorm * (1.0 - irrigT) + qDownNorm * irrigT;

      // Natural channel width grows slightly toward delta, strongly modulated by live discharge!
      const baseHalfW = 0.22 + 0.14 * smootherstep(-4.5, 9.5, m.x);
      const halfW = baseHalfW * (0.36 + 0.78 * Math.pow(localQ, 0.62));
      const waterRise = 0.045 + 0.068 * Math.min(localQ, 1.15);
      const zCenter = Math.max(sampleHavzaTerrain(m.x, m.y), m.z);
      const wy = zCenter + waterRise;

      // Left bank (+nx, +ny) and Right bank (-nx, -ny) in geomorphic XY -> Three.js (x, wy, -y)
      // Wait: check CCW winding!
      // At i->i+1, tangent is (+1, 0) -> world (+1, 0, 0).
      // Right bank is (nx=-0, ny=-1) -> geom y smaller -> world wz LARGER (+z).
      // Left bank is (nx=0, ny=+1) -> geom y larger -> world wz SMALLER (-z).
      // Triangle (a=right_i, c=right_i+1, d=left_i+1): (c-a)=(+1,0,0), (d-a)=(+1,0,-2w) -> cross = (0, +2w, 0) = +Y!!
      const rx = m.x - m.nx * halfW;
      const ry = m.y - m.ny * halfW;
      const lx = m.x + m.nx * halfW;
      const ly = m.y + m.ny * halfW;

      const i0 = i * 2;
      posA.setXYZ(i0, rx, wy, -ry);
      posA.setXYZ(i0 + 1, lx, wy, -ly);
    }
    posA.needsUpdate = true;
    riverGeo.computeVertexNormals();

    // Water color reflects ecological vitality vs drought stress
    const vitality = smootherstep(120.0, 290.0, borderDischargeM3s);
    riverUniforms.uShallowCol.value.setRGB(
      THREE.MathUtils.lerp(0.32, 0.11, vitality),
      THREE.MathUtils.lerp(0.39, 0.56, vitality),
      THREE.MathUtils.lerp(0.38, 0.66, vitality)
    );
    riverUniforms.uDeepCol.value.setRGB(
      THREE.MathUtils.lerp(0.18, 0.05, vitality),
      THREE.MathUtils.lerp(0.24, 0.32, vitality),
      THREE.MathUtils.lerp(0.25, 0.44, vitality)
    );
    riverUniforms.uFlowSpeed.value = 0.55 + 1.35 * vitality;
  }

  // ---------------------------------------------------------------------------
  // 6C. Animated 3D River Flow Chevrons (InstancedMesh)
  // ---------------------------------------------------------------------------
  const chevronShape = new THREE.Shape();
  chevronShape.moveTo(0.20, 0.0);
  chevronShape.lineTo(-0.14, 0.14);
  chevronShape.lineTo(-0.06, 0.0);
  chevronShape.lineTo(-0.14, -0.14);
  chevronShape.closePath();
  const chevronGeo = new THREE.ExtrudeGeometry(chevronShape, { depth: 0.025, bevelEnabled: false });
  chevronGeo.rotateX(-Math.PI / 2);
  const chevronMat = new THREE.MeshStandardMaterial({
    color: 0xe0f2fe,
    emissive: 0x38bdf8,
    emissiveIntensity: 0.65,
    roughness: 0.25,
    transparent: true,
    opacity: 0.88,
  });
  const NUM_CHEVRONS = 14;
  const flowArrowsMesh = new THREE.InstancedMesh(chevronGeo, chevronMat, NUM_CHEVRONS);
  flowArrowsMesh.name = 'Basin_Flow_Arrows';
  flowArrowsMesh.renderOrder = 9;
  root.add(flowArrowsMesh);

  // ---------------------------------------------------------------------------
  // 6D. Live Irrigation Plain Overlay (Salma Open Canals vs Damla Drip Array)
  // ---------------------------------------------------------------------------
  const irrigGroup = new THREE.Group();
  irrigGroup.name = 'Basin_Irrigation_Overlay';

  // (a) Salma Sulama: wide glistening flood canals + sheet runoff puddles
  const salmaGroup = new THREE.Group();
  const salmaWaterMat = new THREE.MeshPhysicalMaterial({
    color: 0x38a3b8,
    roughness: 0.10,
    metalness: 0.05,
    clearcoat: 0.7,
    transparent: true,
    opacity: 0.68,
    depthWrite: false,
  });
  for (let row = 0; row < 5; row++) {
    const gy = -0.75 + row * 0.42;
    const pts = [];
    for (let k = 0; k <= 16; k++) {
      const gx = -3.85 + (k / 16) * 5.35;
      const zt = sampleHavzaTerrain(gx, gy);
      pts.push(geoToWorld(gx, gy, zt + 0.028));
    }
    const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, 0.048, 6, false);
    const m = new THREE.Mesh(g, salmaWaterMat);
    m.renderOrder = 7;
    salmaGroup.add(m);
  }
  // Shimmering open waterlogged sheet patches indicating 45% evaporation loss
  for (const [px, py, rx, ry] of [
    [-2.4, 0.1, 1.35, 0.62],
    [-0.4, -0.2, 1.45, 0.68],
    [1.1, 0.35, 1.10, 0.55],
  ]) {
    const pGeo = new THREE.PlaneGeometry(rx, ry, 8, 6);
    pGeo.rotateX(-Math.PI / 2);
    const pos = pGeo.getAttribute('position');
    for (let i = 0; i < pos.count; i++) {
      const wx = px + pos.getX(i);
      const wz = -py + pos.getZ(i);
      pos.setY(i, sampleHavzaTerrain(wx, -wz) + 0.025);
    }
    pGeo.computeVertexNormals();
    const pm = new THREE.Mesh(pGeo, salmaWaterMat);
    pm.position.set(px, 0, -py);
    pm.renderOrder = 7;
    salmaGroup.add(pm);
  }
  irrigGroup.add(salmaGroup);

  // (b) Damla Sulama: neat dark precision drip lines + glowing turquoise micro-emitters
  const damlaGroup = new THREE.Group();
  const dripPipeMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.55, metalness: 0.25 });
  const dripDotMat = new THREE.MeshStandardMaterial({
    color: 0x22d3ee,
    emissive: 0x06b6d4,
    emissiveIntensity: 0.75,
    roughness: 0.2,
  });
  const emitterPositions = [];
  for (let row = 0; row < 9; row++) {
    const gy = -0.95 + row * 0.24;
    const pts = [];
    for (let k = 0; k <= 18; k++) {
      const gx = -3.8 + (k / 18) * 5.4;
      const zt = sampleHavzaTerrain(gx, gy);
      pts.push(geoToWorld(gx, gy, zt + 0.022));
      if (k % 2 === 1) emitterPositions.push(geoToWorld(gx, gy, zt + 0.032));
    }
    const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, 0.015, 5, false);
    damlaGroup.add(new THREE.Mesh(g, dripPipeMat));
  }
  const dotGeo = new THREE.SphereGeometry(0.024, 6, 5);
  const dotInst = new THREE.InstancedMesh(dotGeo, dripDotMat, emitterPositions.length);
  const _m4 = new THREE.Matrix4();
  for (let i = 0; i < emitterPositions.length; i++) {
    _m4.makeTranslation(emitterPositions[i].x, emitterPositions[i].y, emitterPositions[i].z);
    dotInst.setMatrixAt(i, _m4);
  }
  dotInst.instanceMatrix.needsUpdate = true;
  damlaGroup.add(dotInst);
  irrigGroup.add(damlaGroup);

  tagFeature(irrigGroup, 'sulama_ovasi');
  root.add(irrigGroup);

  // ---------------------------------------------------------------------------
  // 6E. Crisp Red-White 3D International Border Line & Hydrometric Gauge Arch
  // ---------------------------------------------------------------------------
  const borderGroup = new THREE.Group();
  borderGroup.name = 'Basin_International_Border';
  const redBorderMat = new THREE.MeshStandardMaterial({
    color: 0xdc2626,
    emissive: 0x991b1b,
    emissiveIntensity: 0.45,
    roughness: 0.35,
  });
  const whiteBorderMat = new THREE.MeshStandardMaterial({
    color: 0xf8fafc,
    emissive: 0xcbd5e1,
    emissiveIntensity: 0.22,
    roughness: 0.32,
  });

  // Alternating red/white draped tube segments along border_line[48]
  for (let i = 0; i < borderPts.length - 1; i++) {
    const p0 = borderPts[i];
    const p1 = borderPts[i + 1];
    const z0 = Math.max(sampleHavzaTerrain(p0[0], p0[1]), p0[2]) + 0.055;
    const z1 = Math.max(sampleHavzaTerrain(p1[0], p1[1]), p1[2]) + 0.055;
    const segGeo = new THREE.TubeGeometry(
      new THREE.LineCurve3(geoToWorld(p0[0], p0[1], z0), geoToWorld(p1[0], p1[1], z1)),
      2,
      0.045,
      7,
      false
    );
    const segMesh = new THREE.Mesh(segGeo, i % 2 === 0 ? redBorderMat : whiteBorderMat);
    segMesh.castShadow = true;
    borderGroup.add(segMesh);
  }

  // Upright border monument posts every 4 vertices
  const postGeo = new THREE.CylinderGeometry(0.032, 0.042, 0.38, 8);
  const capGeo = new THREE.SphereGeometry(0.052, 8, 6);
  for (let i = 0; i < borderPts.length; i += 4) {
    const p = borderPts[i];
    const zt = Math.max(sampleHavzaTerrain(p[0], p[1]), p[2]);
    // Skip post directly inside river center (we put a gauging arch there!)
    if (Math.abs(p[1] - 1.83) < 0.42) continue;
    const post = new THREE.Mesh(postGeo, whiteBorderMat);
    post.position.copy(geoToWorld(p[0], p[1], zt + 0.18));
    post.castShadow = true;
    borderGroup.add(post);

    const cap = new THREE.Mesh(capGeo, redBorderMat);
    cap.position.copy(geoToWorld(p[0], p[1], zt + 0.39));
    borderGroup.add(cap);
  }

  // Hydrometric Border Gauging Bridge Arch straddling the river at X = +2.8, Y ≈ 1.83
  const gaugeZ = sampleHavzaTerrain(2.8, 1.83);
  const archSpan = 1.05;
  for (const dy of [-archSpan * 0.5, archSpan * 0.5]) {
    const pier = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.55, 0.11), whiteBorderMat);
    pier.position.copy(geoToWorld(2.8, 1.83 + dy, gaugeZ + 0.28));
    pier.castShadow = true;
    borderGroup.add(pier);
  }
  const archBeam = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.10, archSpan + 0.18), redBorderMat);
  archBeam.position.copy(geoToWorld(2.8, 1.83, gaugeZ + 0.56));
  archBeam.castShadow = true;
  borderGroup.add(archBeam);

  // Invisible click proxy covering the full border line so Görev 3 clicks register crisply
  const borderProxy = new THREE.Mesh(
    new THREE.BoxGeometry(1.15, 2.2, 9.8),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  borderProxy.position.copy(geoToWorld(2.8, 2.1, 0.65));
  borderGroup.add(borderProxy);

  tagFeature(borderGroup, 'sinir_hatti');
  pickMeshes.push(borderProxy);
  root.add(borderGroup);

  // ---------------------------------------------------------------------------
  // 6F. Downstream Delta Wetland Water Pools (scale visibly with wetland_health_pct)
  // ---------------------------------------------------------------------------
  const wetlandGroup = new THREE.Group();
  wetlandGroup.name = 'Basin_Downstream_Wetland';
  const wetlandMat = new THREE.MeshPhysicalMaterial({
    color: 0x168a7a,
    roughness: 0.12,
    metalness: 0.04,
    clearcoat: 0.72,
    transparent: true,
    opacity: 0.78,
    depthWrite: false,
  });
  const wetlandPools = [];
  const poolSpecs = [
    { x: wetlandCenter.x, y: wetlandCenter.y + 0.15, rx: 2.0, ry: 0.95 },
    { x: wetlandCenter.x + 1.35, y: wetlandCenter.y - 0.35, rx: 1.45, ry: 0.75 },
    { x: wetlandCenter.x - 0.95, y: wetlandCenter.y + 0.55, rx: 1.25, ry: 0.65 },
  ];
  for (const ps of poolSpecs) {
    const g = new THREE.CircleGeometry(1.0, 24);
    g.rotateX(-Math.PI / 2);
    g.scale(ps.rx, 1.0, ps.ry);
    const m = new THREE.Mesh(g, wetlandMat);
    const zt = sampleHavzaTerrain(ps.x, ps.y);
    m.position.copy(geoToWorld(ps.x, ps.y, zt + 0.032));
    m.renderOrder = 6;
    wetlandGroup.add(m);
    wetlandPools.push(m);
  }
  tagFeature(wetlandGroup, 'asagi_cigir');
  root.add(wetlandGroup);

  // ---------------------------------------------------------------------------
  // 6G. Southern Mediterranean Bay (translucent!) & KKTC 250 m Subsea Pipeline
  // ---------------------------------------------------------------------------
  const bayGroup = new THREE.Group();
  bayGroup.name = 'Basin_Southern_Bay_Water';

  // Only include quads over the genuine southern sea bay (sea_bay > 0.25 AND z < 0.0)
  // so Geçitköy inland basin on the KKTC peninsula stays crisp and separate!
  const bayPos = new Float32Array(nx * ny * 3);
  const bayNorm = new Float32Array(nx * ny * 3);
  const bayDepth = new Float32Array(nx * ny);
  for (let iy = 0; iy < ny; iy++) {
    const wz = -ys[iy];
    const row = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const idx = row + ix;
      const zt = havzaHeights[idx];
      const seaBayMask = havzaAuxBytes[idx * 4 + 0] / 255.0;
      bayPos[idx * 3 + 0] = xs[ix];
      bayPos[idx * 3 + 1] = 0.004;
      bayPos[idx * 3 + 2] = wz;
      bayNorm[idx * 3 + 0] = 0;
      bayNorm[idx * 3 + 1] = 1;
      bayNorm[idx * 3 + 2] = 0;
      bayDepth[idx] = seaBayMask > 0.20 && zt < 0.0 ? Math.max(0.0, -zt) : 0.0;
    }
  }
  const bayIdx = [];
  for (let iy = 0; iy < ny - 1; iy++) {
    const r0 = iy * nx;
    const r1 = (iy + 1) * nx;
    for (let ix = 0; ix < nx - 1; ix++) {
      const v00 = r0 + ix;
      const v10 = r0 + ix + 1;
      const v01 = r1 + ix;
      const v11 = r1 + ix + 1;
      if (bayDepth[v00] > 0.001 || bayDepth[v10] > 0.001 || bayDepth[v01] > 0.001 || bayDepth[v11] > 0.001) {
        bayIdx.push(v00, v10, v11, v00, v11, v01);
      }
    }
  }
  const bayGeo = new THREE.BufferGeometry();
  bayGeo.setAttribute('position', new THREE.BufferAttribute(bayPos, 3));
  bayGeo.setAttribute('normal', new THREE.BufferAttribute(bayNorm, 3));
  bayGeo.setAttribute('aDepth', new THREE.BufferAttribute(bayDepth, 1));
  bayGeo.setIndex(bayIdx);

  const { material: baySurfMat, uniforms: baySurfUniforms } = createOceanSurfaceMaterial({ sunDir });
  baySurfUniforms.uShowIcSular.value = 0.0;
  baySurfUniforms.uShowKaraSulari.value = 0.0;
  baySurfUniforms.uShowBitisik.value = 0.0;
  baySurfUniforms.uShowMeb.value = 0.0;
  // Extra crystal clarity so the 250 m suspended KKTC subsea pipeline gleams cleanly beneath!
  baySurfUniforms.uOpacityScale.value = 0.62;

  const baySurfMesh = new THREE.Mesh(bayGeo, baySurfMat);
  baySurfMesh.renderOrder = 7;
  bayGroup.add(baySurfMesh);

  // Translucent South-edge water cutaway for the southern Mediterranean bay
  const { material: bayWallMat, uniforms: bayWallUniforms } = createOceanCutawayMaterial();
  bayWallUniforms.uOpacityScale.value = 0.72;
  const sPos = new Float32Array(nx * 2 * 3);
  const sIdx = [];
  for (let ix = 0; ix < nx; ix++) {
    const zt = havzaHeights[ix];
    const seaM = havzaAuxBytes[ix * 4 + 0] / 255.0;
    const isSea = seaM > 0.25 && zt < -0.005;
    sPos[ix * 6 + 0] = xs[ix];
    sPos[ix * 6 + 1] = 0.004;
    sPos[ix * 6 + 2] = -ys[0];
    sPos[ix * 6 + 3] = xs[ix];
    sPos[ix * 6 + 4] = isSea ? zt : 0.004;
    sPos[ix * 6 + 5] = -ys[0];
    if (ix < nx - 1) {
      const zNext = havzaHeights[ix + 1];
      const seaNext = havzaAuxBytes[(ix + 1) * 4 + 0] / 255.0;
      if (isSea || (seaNext > 0.25 && zNext < -0.005)) {
        const a = ix * 2;
        sIdx.push(a, a + 1, a + 3, a, a + 3, a + 2);
      }
    }
  }
  if (sIdx.length > 0) {
    const swGeo = new THREE.BufferGeometry();
    swGeo.setAttribute('position', new THREE.BufferAttribute(sPos, 3));
    swGeo.setIndex(sIdx);
    swGeo.computeVertexNormals();
    const swMesh = new THREE.Mesh(swGeo, bayWallMat);
    swMesh.renderOrder = 8;
    bayGroup.add(swMesh);
  }
  root.add(bayGroup);

  // --- KKTC Subsea Suspended Water Transfer Pipeline (250 m depth) ---
  const kktcGroup = new THREE.Group();
  kktcGroup.name = 'Basin_KKTC_Subsea_Pipeline';

  const pipeWorldPts = kktcCfg.points.map((p) => geoToWorld(p[0], p[1], p[2]));
  const pipeCurve = new THREE.CatmullRomCurve3(pipeWorldPts);

  const pipeSteelMat = new THREE.MeshStandardMaterial({
    color: 0x1e293b,
    emissive: 0x0284c7,
    emissiveIntensity: 0.32,
    roughness: 0.34,
    metalness: 0.65,
  });
  const pipeMainMesh = new THREE.Mesh(new THREE.TubeGeometry(pipeCurve, 96, 0.072, 12, false), pipeSteelMat);
  pipeMainMesh.castShadow = true;
  pipeMainMesh.renderOrder = 9;
  kktcGroup.add(pipeMainMesh);

  // Glowing cyan longitudinal sleeve accent along the suspended pipe
  const pipeGlowMat = new THREE.MeshStandardMaterial({
    color: 0x00d4ff,
    emissive: 0x00d4ff,
    emissiveIntensity: 0.95,
    roughness: 0.22,
    transparent: true,
    opacity: 0.45,
  });
  const pipeGlowMesh = new THREE.Mesh(new THREE.TubeGeometry(pipeCurve, 84, 0.095, 10, false), pipeGlowMat);
  pipeGlowMesh.renderOrder = 10;
  kktcGroup.add(pipeGlowMesh);

  // Buoyant suspension collars + vertical steel tension tethers + concrete seabed gravity anchors!
  const collarMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.38, metalness: 0.35 });
  const tetherMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.4, metalness: 0.75 });
  const anchorMat = new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.85, metalness: 0.1 });

  for (const teth of kktcCfg.tethers || []) {
    const topW = geoToWorld(teth.top[0], teth.top[1], teth.top[2]);
    const botW = geoToWorld(teth.bottom[0], teth.bottom[1], teth.bottom[2]);
    const len = Math.max(0.06, topW.distanceTo(botW));

    // Buoyant float collar at pipe attachment
    const collar = new THREE.Mesh(new THREE.SphereGeometry(0.115, 10, 8), collarMat);
    collar.position.copy(topW);
    kktcGroup.add(collar);

    // Tension steel tether cable
    const cable = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, len, 6), tetherMat);
    cable.position.set(topW.x, (topW.y + botW.y) * 0.5, topW.z);
    kktcGroup.add(cable);

    // Concrete gravity anchor block seated on Mediterranean seabed
    const anchorBlock = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.11, 0.24), anchorMat);
    anchorBlock.position.set(botW.x, botW.y + 0.03, botW.z);
    kktcGroup.add(anchorBlock);
  }

  // Anatolian Alaköprü Coastal Intake Pumping Station
  const intakePt = kktcCfg.intake_alakopru;
  const intakeGroup = new THREE.Group();
  intakeGroup.position.copy(geoToWorld(intakePt[0], intakePt[1], sampleHavzaTerrain(intakePt[0], intakePt[1])));
  const intakeHouse = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.26, 0.36), damConcreteMat);
  intakeHouse.position.y = 0.12;
  intakeHouse.castShadow = true;
  intakeGroup.add(intakeHouse);
  const intakeRoof = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.045, 0.40), roofAccentMat);
  intakeRoof.position.y = 0.27;
  intakeGroup.add(intakeRoof);
  kktcGroup.add(intakeGroup);

  // KKTC Geçitköy Engineered Receiving Reservoir Basin (concrete retaining ring + turquoise fresh water) & Pump House
  const gecPt = kktcCfg.reservoir_gecitkoy;
  const gecZ = sampleHavzaTerrain(gecPt[0], gecPt[1]);
  const gecBaseY = Math.max(gecZ, -0.18);
  const gecRimWall = new THREE.Mesh(
    new THREE.CylinderGeometry(0.46, 0.52, 0.28, 24, 1, false),
    damConcreteMat
  );
  gecRimWall.position.copy(geoToWorld(gecPt[0], gecPt[1], gecBaseY + 0.12));
  gecRimWall.castShadow = true;
  gecRimWall.receiveShadow = true;
  kktcGroup.add(gecRimWall);

  const gecPoolMat = new THREE.MeshPhysicalMaterial({
    color: 0x06b6d4,
    emissive: 0x0284c7,
    emissiveIntensity: 0.28,
    roughness: 0.08,
    clearcoat: 0.85,
  });
  const gecPool = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.06, 24), gecPoolMat);
  gecPool.position.copy(geoToWorld(gecPt[0], gecPt[1], gecBaseY + 0.25));
  kktcGroup.add(gecPool);

  const gecStation = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.22, 0.26), damConcreteMat);
  const stX = gecPt[0] + 0.58;
  const stY = gecPt[1] - 0.22;
  gecStation.position.copy(geoToWorld(stX, stY, Math.max(sampleHavzaTerrain(stX, stY), 0.02) + 0.10));
  gecStation.castShadow = true;
  kktcGroup.add(gecStation);

  // Animated Glowing Cyan Water-Flow Pulses gliding inside/along the 250 m pipe!
  const NUM_PULSES = 18;
  const pulseGeo = new THREE.SphereGeometry(0.105, 10, 8);
  pulseGeo.scale(1.6, 0.9, 0.9);
  const pulseMat = new THREE.MeshStandardMaterial({
    color: 0x67e8f9,
    emissive: 0x00d4ff,
    emissiveIntensity: 1.5,
    roughness: 0.12,
  });
  const kktcPulseMesh = new THREE.InstancedMesh(pulseGeo, pulseMat, NUM_PULSES);
  kktcPulseMesh.name = 'KKTC_Flow_Pulses';
  kktcPulseMesh.renderOrder = 11;
  kktcGroup.add(kktcPulseMesh);

  // Generous invisible click proxy tube covering the entire KKTC pipeline + stations
  const kktcProxy = new THREE.Mesh(
    new THREE.TubeGeometry(pipeCurve, 32, 0.52, 8, false),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  kktcGroup.add(kktcProxy);

  tagFeature(kktcGroup, 'kktc_hatti');
  pickMeshes.push(kktcProxy);
  root.add(kktcGroup);

  // ---------------------------------------------------------------------------
  // 6H. Live State Synchronization & Per-Frame Animation for Mode 2
  // ---------------------------------------------------------------------------
  let currentBalance = evaluateWaterBalance(meta, {
    damPct: 42,
    irrigPct: 30,
    dripMode: true,
    climatePct: 100,
    kktcActive: true,
  });
  let kktcLayerVisible = true;
  const _dummyObj = new THREE.Object3D();
  const _tmpPos = new THREE.Vector3();
  const _tmpTan = new THREE.Vector3();
  const _upAxis = new THREE.Vector3(0, 1, 0);

  function setBasinState(balance) {
    currentBalance = balance;

    // 1. Live reservoir water surface elevation (1.18 .. 1.56 BU)
    const lvlFrac = clamp((balance.reservoir_level_pct - 15.0) / 83.0, 0.0, 1.0);
    const resZ = damCfg.reservoir_z_min + lvlFrac * (damCfg.reservoir_z_max - damCfg.reservoir_z_min);
    reservoirMesh.position.y = resZ;

    // 2. Spillway discharge visual scale
    const spillFrac = clamp(balance.dam_release_m3s / 460.0, 0.18, 1.15);
    spillwayMesh.scale.set(0.55 + 0.55 * spillFrac, 1.0, 1.0);
    spillwayUniforms.uFlowSpeed.value = 1.4 + 2.8 * spillFrac;

    // 3. Dynamic transboundary river ribbon width + color
    rebuildRiverRibbon(balance.dam_release_m3s, balance.border_discharge_m3s);

    // 4. Salma vs Damla irrigation visual overlay
    salmaGroup.visible = !balance.drip_mode;
    damlaGroup.visible = Boolean(balance.drip_mode);

    // 5. Downstream wetland water extent & vitality
    const wetFrac = clamp((balance.wetland_health_pct - 10.0) / 87.0, 0.0, 1.0);
    const poolScale = 0.25 + 0.85 * wetFrac;
    for (let i = 0; i < wetlandPools.length; i++) {
      wetlandPools[i].scale.set(poolScale, 1.0, poolScale);
      wetlandPools[i].visible = wetFrac > 0.06;
    }
    wetlandMat.opacity = 0.18 + 0.66 * wetFrac;
    wetlandMat.color.setRGB(
      THREE.MathUtils.lerp(0.45, 0.09, wetFrac),
      THREE.MathUtils.lerp(0.42, 0.55, wetFrac),
      THREE.MathUtils.lerp(0.32, 0.48, wetFrac)
    );

    // 6. KKTC Subsea Transfer Active/Inactive
    const active = Boolean(balance.kktc_active);
    kktcPulseMesh.visible = active && kktcLayerVisible;
    pipeGlowMesh.visible = active && kktcLayerVisible;
    pipeSteelMat.emissiveIntensity = active ? 0.36 : 0.04;
    gecPoolMat.emissiveIntensity = active ? 0.30 : 0.03;
    gecPool.scale.set(active ? 1.0 : 0.72, 1.0, active ? 1.0 : 0.72);
  }

  function setLayers(vis) {
    borderGroup.visible = vis.borderLine !== false;
    kktcLayerVisible = vis.kktcPipeline !== false;
    kktcGroup.visible = kktcLayerVisible;
    kktcPulseMesh.visible = kktcLayerVisible && Boolean(currentBalance.kktc_active);
    pipeGlowMesh.visible = kktcLayerVisible && Boolean(currentBalance.kktc_active);

    const showIrr = vis.irrigation !== false && vis.irrigationOverlay !== false;
    irrigGroup.visible = showIrr;
    flowArrowsMesh.visible = vis.flowArrows !== false;
  }

  function update(elapsed) {
    resWaterUniforms.uTime.value = elapsed;
    riverUniforms.uTime.value = elapsed;
    spillwayUniforms.uTime.value = elapsed;
    baySurfUniforms.uTime.value = elapsed;
    bayWallUniforms.uTime.value = elapsed;

    // Update animated 3D flow chevrons gliding down river_centerline
    if (flowArrowsMesh.visible) {
      const qUp = clamp(currentBalance.dam_release_m3s / 430.0, 0.28, 1.25);
      const qDown = clamp(currentBalance.border_discharge_m3s / 370.0, 0.16, 1.25);
      const baseSpeed = 0.055 + 0.055 * qUp;

      for (let i = 0; i < NUM_CHEVRONS; i++) {
        const u = (i / NUM_CHEVRONS + elapsed * baseSpeed) % 1.0;
        const fIdx = u * (nRiver - 1);
        const i0 = Math.min(nRiver - 2, Math.floor(fIdx));
        const frac = fIdx - i0;
        const a = riverMeta[i0];
        const b = riverMeta[i0 + 1];

        const gx = a.x + (b.x - a.x) * frac;
        const gy = a.y + (b.y - a.y) * frac;
        const gz = Math.max(sampleHavzaTerrain(gx, gy), a.z + (b.z - a.z) * frac);

        const irrigT = smootherstep(-3.4, 2.4, gx);
        const localQ = qUp * (1.0 - irrigT) + qDown * irrigT;
        const s = 0.55 + 0.65 * Math.pow(localQ, 0.55);

        _dummyObj.position.copy(geoToWorld(gx, gy, gz + 0.125));
        const ang = Math.atan2(-(b.y - a.y), b.x - a.x); // world Z = -y, so atan2(dz, dx)
        _dummyObj.rotation.set(0, -ang, 0);
        _dummyObj.scale.set(s, 1.0, s);
        _dummyObj.updateMatrix();
        flowArrowsMesh.setMatrixAt(i, _dummyObj.matrix);
      }
      flowArrowsMesh.instanceMatrix.needsUpdate = true;
    }

    // Update animated cyan flow pulses along KKTC 250 m subsea suspended pipeline
    if (kktcPulseMesh.visible) {
      for (let i = 0; i < NUM_PULSES; i++) {
        const u = (i / NUM_PULSES + elapsed * 0.14) % 1.0;
        pipeCurve.getPointAt(u, _tmpPos);
        pipeCurve.getTangentAt(u, _tmpTan);
        _dummyObj.position.copy(_tmpPos);
        _dummyObj.quaternion.setFromUnitVectors(new THREE.Vector3(1, 0, 0), _tmpTan.normalize());
        const pulse = 0.85 + 0.25 * Math.sin(elapsed * 5.0 + i * 0.8);
        _dummyObj.scale.set(pulse, pulse, pulse);
        _dummyObj.updateMatrix();
        kktcPulseMesh.setMatrixAt(i, _dummyObj.matrix);
      }
      kktcPulseMesh.instanceMatrix.needsUpdate = true;
      pipeGlowMat.opacity = 0.32 + 0.18 * (0.5 + 0.5 * Math.sin(elapsed * 3.2));
    }
  }

  // Initialize geometry with default balanced state
  setBasinState(currentBalance);

  return {
    root,
    pickMeshes,
    setBasinState,
    setLayers,
    update,
    dispose() {
      disposeObjectTree(root);
    },
  };
}

// =============================================================================
// 7. SHARED 3D CLICK DISCOVERY FEEDBACK RING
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
