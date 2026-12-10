/**
 * profile_tz_2d.js — Live Synchronized Dual-Panel SVG:
 *   Left Pane : Çanak Vadi Enine Kesiti (bowl topography, city/chimneys, smoke plume,
 *               cold air pool, trapped smog height, and amber thermal inversion lid)
 *   Right Pane: Sıcaklık–Yükseklik (T–Z) Atmosfer Sondaj Grafiği sharing the exact
 *               0–1500 m elevation axis so the rightward inversion bend aligns 1:1 with the cap!
 *
 * Updates existing SVG elements in-place at 60 FPS with zero DOM churn.
 */

const SVG_NS = 'http://www.w3.org/2000/svg';

const VB_W = 340;
const VB_H = 162;

// Shared vertical altitude axis (0 m .. 1500 m)
const PLOT_T = 16;
const PLOT_B = 136;
const PLOT_H = PLOT_B - PLOT_T;
const Z_MIN_M = 0;
const Z_MAX_M = 1500;
const Z_TICKS_M = [0, 500, 1000, 1500];

// Left Pane: Basin Cross-Section
const BASIN_L = 38;
const BASIN_R = 162;
const BASIN_W = BASIN_R - BASIN_L;

// Right Pane: T–Z Sounding Chart (-5°C .. +25°C)
const TZ_L = 174;
const TZ_R = 330;
const TZ_W = TZ_R - TZ_L;
const T_MIN_C = -5;
const T_MAX_C = 25;
const T_TICKS_C = [-5, 0, 10, 20];

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function mapZToY(zMeters) {
  const t = clamp((zMeters - Z_MIN_M) / (Z_MAX_M - Z_MIN_M), 0, 1);
  return PLOT_B - t * PLOT_H;
}

function mapTempToX(tempC) {
  const t = clamp((tempC - T_MIN_C) / (T_MAX_C - T_MIN_C), 0, 1);
  return TZ_L + t * TZ_W;
}

function formatTr(val, decimals = 1) {
  return Number(val).toLocaleString('tr-TR', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function formatSignedTemp(val) {
  const n = Number(val);
  const sign = n > 0.05 ? '+' : '';
  return `${sign}${formatTr(n, 1)}°C`;
}

function classifyAqi(aqi) {
  const v = Math.round(Number(aqi) || 0);
  if (v <= 50) return { label: 'İyi', cls: 'aqi-good' };
  if (v <= 100) return { label: 'Orta', cls: 'aqi-moderate' };
  if (v <= 150) return { label: 'Hassas', cls: 'aqi-sensitive' };
  if (v <= 200) return { label: 'Sağlıksız', cls: 'aqi-unhealthy' };
  return { label: 'Çok Sağlıksız', cls: 'aqi-very-unhealthy' };
}

/**
 * Normalize atmospheric payload from `sceneApi.getAtmosphere()` / `evaluateAtmosphere()`.
 */
export function normalizeAtmosphere(raw, meta = null) {
  const r = raw || {};
  const u = clamp(Number(r.u ?? 0), 0, 1);
  const stage = Number(r.stage ?? (u < 0.22 ? 1 : u < 0.52 ? 2 : u < 0.84 ? 3 : 4));
  const inversionStrength = clamp(
    Number(r.inversionStrength ?? r.inversion_strength ?? 0),
    0,
    1
  );
  const katabaticStrength = clamp(
    Number(r.katabaticStrength ?? r.katabatic_strength ?? 0),
    0,
    1
  );
  const smogDensity = clamp(
    Number(r.smogDensity ?? r.smog_density ?? inversionStrength * 0.85),
    0,
    1
  );
  const zScaleM = Number(meta?.bounds?.metersPerBUZ ?? 350);
  const lidHeightM = Number(r.lidHeightM ?? r.zLidM ?? r.z_lid_m ?? 580);
  const plumeCapM = Number(
    r.plumeCapM ??
      r.plume_cap_m ??
      (r.plume_cap_z_bu !== undefined ? Number(r.plume_cap_z_bu) * zScaleM : undefined) ??
      (inversionStrength > 0.3 ? lidHeightM : 1420)
  );
  const windKmh = Number(r.windKmh ?? r.wind_kmh ?? 14);
  const defaultWindKmh = Number(r.defaultWindKmh ?? r.wind_default_kmh ?? r.wind_default ?? r.windDefaultKmh ?? windKmh);
  const filterPct = Number(r.filterPct ?? r.filter_pct ?? 0);
  const aqi = Number(r.aqi ?? r.hki ?? 38);
  const pm25 = Number(r.pm25 ?? r.pm2_5 ?? 11);

  const floorElevM = Number(r.floorElevM ?? r.floor_elev_m ?? meta?.bounds?.basinFloorM ?? 122.5);
  const tempFloorC = Number(r.tempFloorC ?? r.tFloorC ?? r.t_floor_c ?? 18.0);
  const tempLidC = Number(r.tempLidC ?? r.tLidC ?? r.t_lid_c ?? tempFloorC - 3.0);
  const tempRimC = Number(r.tempRimC ?? r.tRimC ?? r.t_rim_c ?? 9.4);
  const deltaTC = Number(r.deltaTC ?? r.delta_t_c ?? (tempLidC - tempFloorC));

  const timeLabel = String(
    r.clock ??
      r.timeLabel ??
      r.clockLabel ??
      r.time_label ??
      (stage === 1 ? '13:00' : stage === 2 ? '20:30' : stage === 3 ? '06:30' : '11:30')
  );

  let invStatus =
    r.inversionStatusTr ??
    r.inversion_status_tr ??
    r.statusTr ??
    null;
  if (!invStatus) {
    if (inversionStrength >= 0.65) {
      invStatus = 'Şiddetli Terselme Kapanı';
    } else if (inversionStrength >= 0.25) {
      invStatus = 'Terselme Gelişiyor (Soğuk Havuz)';
    } else if (stage === 4 || windKmh >= 18) {
      invStatus = 'Rüzgârla Çözülme ve Dağılma';
    } else {
      invStatus = 'Normal Dikey Karışım';
    }
  }

  // Normalize T–Z profile points [{ zM, tempC }]
  let tzProfile = null;
  const rawProf = r.tzProfile ?? r.tz_profile ?? r.profileTZ ?? r.profile ?? null;
  const altGrid = r.tzAltitudeGridM ?? meta?.tzAltitudeGridM ?? null;
  const tempArr = r.tzTempC ?? r.tz_temp_c ?? null;
  if (Array.isArray(rawProf) && rawProf.length >= 2) {
    tzProfile = rawProf.map((pt) => {
      if (Array.isArray(pt)) {
        return { zM: Number(pt[0]), tempC: Number(pt[1]) };
      }
      return {
        zM: Number(pt.zM ?? pt.z_m ?? pt.z ?? 0),
        tempC: Number(pt.tempC ?? pt.temp_c ?? pt.t ?? pt.T ?? 10),
      };
    });
  } else if (Array.isArray(tempArr) && Array.isArray(altGrid) && tempArr.length === altGrid.length) {
    tzProfile = altGrid.map((zM, idx) => ({ zM: Number(zM), tempC: Number(tempArr[idx]) }));
  } else {
    tzProfile = [];
    for (let zM = 120; zM <= 1480; zM += 60) {
      let tempC;
      if (zM <= lidHeightM) {
        const f = clamp((zM - floorElevM) / Math.max(60, lidHeightM - floorElevM), 0, 1);
        const s = f * f * (3 - 2 * f);
        tempC = tempFloorC + (tempLidC - tempFloorC) * s;
      } else {
        const f = clamp((zM - lidHeightM) / Math.max(100, 1450 - lidHeightM), 0, 1);
        tempC = tempLidC + (tempRimC - tempLidC) * f;
      }
      tzProfile.push({ zM, tempC });
    }
  }

  return {
    u,
    stage,
    timeLabel,
    windKmh,
    defaultWindKmh,
    filterPct,
    inversionStrength,
    katabaticStrength,
    smogDensity,
    lidHeightM,
    plumeCapM,
    floorElevM,
    tempFloorC,
    tempLidC,
    tempRimC,
    deltaTC,
    pm25,
    aqi,
    inversionStatusTr: invStatus,
    tzProfile,
  };
}

/**
 * Extract realistic bowl cross-section silhouette (along Y = 0, X from -10 to +10)
 * directly from `sim_meta.json` if present, otherwise use calibrated schematic profile.
 */
function buildBasinSilhouettePath(meta) {
  const ew = meta?.basinCrossSectionEW ?? null;
  const pts = [];

  if (ew && Array.isArray(ew.zTerrainM) && ew.zTerrainM.length >= 8) {
    const zs = ew.zTerrainM;
    // Downsample cleanly to ~75 points for razor-sharp SVG without excess path bytes
    const stride = Math.max(1, Math.floor(zs.length / 75));
    for (let i = 0; i < zs.length; i += stride) {
      const x = BASIN_L + (i / (zs.length - 1)) * BASIN_W;
      pts.push([x, mapZToY(Number(zs[i]))]);
    }
    const lastIdx = zs.length - 1;
    if (lastIdx % stride !== 0) {
      pts.push([BASIN_R, mapZToY(Number(zs[lastIdx]))]);
    }
  } else {
    const sampleMeters = [
      1290, 1360, 1210, 920, 560, 260, 130, 122, 122, 122, 122, 125, 135, 290, 496, 520, 496, 760, 1080,
    ];
    for (let i = 0; i < sampleMeters.length; i++) {
      const x = BASIN_L + (i / (sampleMeters.length - 1)) * BASIN_W;
      pts.push([x, mapZToY(sampleMeters[i])]);
    }
  }

  let fillD = `M${BASIN_L} ${PLOT_B}`;
  let strokeD = `M${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < pts.length; i++) {
    const seg = `L${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)}`;
    fillD += seg;
    if (i > 0) strokeD += seg;
  }
  fillD += `L${BASIN_R} ${PLOT_B}Z`;
  return { fillD, strokeD };
}

export function createProfileTZ2D({ mountEl, telemetryEls, meta }) {
  const svg = svgEl('svg', {
    viewBox: `0 0 ${VB_W} ${VB_H}`,
    role: 'img',
    'aria-labelledby': 'tz-svg-title tz-svg-desc',
  });

  const titleNode = svgEl('title', { id: 'tz-svg-title' });
  titleNode.textContent = 'Çanak Vadi Kesiti ve Canlı Sıcaklık–Yükseklik (T–Z) Profili';
  const descNode = svgEl('desc', { id: 'tz-svg-desc' });
  descNode.textContent =
    'Sol panelde çanak vadi kesiti, baca dumanı, soğuk hava havuzu, smog ve terselme kapağı; sağ panelde aynı yükseklik ekseninde canlı T–Z sıcaklık eğrisi.';
  svg.append(titleNode, descNode);

  const defs = svgEl('defs');

  // Clips for both panes
  const basinClip = svgEl('clipPath', { id: 'tz-basin-clip' });
  basinClip.append(svgEl('rect', { x: BASIN_L, y: PLOT_T, width: BASIN_W, height: PLOT_H }));
  defs.append(basinClip);

  const chartClip = svgEl('clipPath', { id: 'tz-chart-clip' });
  chartClip.append(svgEl('rect', { x: TZ_L, y: PLOT_T, width: TZ_W, height: PLOT_H }));
  defs.append(chartClip);

  // Gradients for sky, terrain, cold pool, smog, inversion lid
  const terrainGrad = svgEl('linearGradient', { id: 'tz-terrain-grad', x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
  terrainGrad.append(svgEl('stop', { offset: '0%', 'stop-color': '#788492' }));
  terrainGrad.append(svgEl('stop', { offset: '38%', 'stop-color': '#5C6858' }));
  terrainGrad.append(svgEl('stop', { offset: '100%', 'stop-color': '#49453F' }));
  defs.append(terrainGrad);

  const smogGrad = svgEl('linearGradient', { id: 'tz-smog-grad', x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
  smogGrad.append(svgEl('stop', { offset: '0%', 'stop-color': '#B97836', 'stop-opacity': '0.52' }));
  smogGrad.append(svgEl('stop', { offset: '100%', 'stop-color': '#7A5434', 'stop-opacity': '0.82' }));
  defs.append(smogGrad);

  const coldGrad = svgEl('linearGradient', { id: 'tz-cold-grad', x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
  coldGrad.append(svgEl('stop', { offset: '0%', 'stop-color': '#38BDF8', 'stop-opacity': '0.18' }));
  coldGrad.append(svgEl('stop', { offset: '100%', 'stop-color': '#0284C7', 'stop-opacity': '0.42' }));
  defs.append(coldGrad);

  const lidGrad = svgEl('linearGradient', { id: 'tz-lid-grad', x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
  lidGrad.append(svgEl('stop', { offset: '0%', 'stop-color': '#F59E0B', 'stop-opacity': '0.06' }));
  lidGrad.append(svgEl('stop', { offset: '50%', 'stop-color': '#EA580C', 'stop-opacity': '0.45' }));
  lidGrad.append(svgEl('stop', { offset: '100%', 'stop-color': '#F59E0B', 'stop-opacity': '0.08' }));
  defs.append(lidGrad);

  svg.append(defs);

  // Panel headers
  const leftHead = svgEl('text', {
    x: BASIN_L + BASIN_W * 0.5,
    y: 11,
    'text-anchor': 'middle',
    fill: '#334155',
    'font-size': '8.4',
    'font-weight': '700',
  });
  leftHead.textContent = 'Çanak Vadi Kesiti';

  const rightHead = svgEl('text', {
    x: TZ_L + TZ_W * 0.5,
    y: 11,
    'text-anchor': 'middle',
    fill: '#334155',
    'font-size': '8.4',
    'font-weight': '700',
  });
  rightHead.textContent = 'T–Z Sondaj Eğrisi (°C)';
  svg.append(leftHead, rightHead);

  // Backgrounds for both panes
  const basinSkyRect = svgEl('rect', { x: BASIN_L, y: PLOT_T, width: BASIN_W, height: PLOT_H, fill: '#EBF3FA' });
  const tzBgRect = svgEl('rect', { x: TZ_L, y: PLOT_T, width: TZ_W, height: PLOT_H, fill: '#F8FAFC' });
  svg.append(basinSkyRect, tzBgRect);

  // Shared Horizontal Elevation Gridlines (0, 500, 1000, 1500 m)
  const gridGroup = svgEl('g');
  for (const zM of Z_TICKS_M) {
    const sy = mapZToY(zM);
    // Basin pane dashed guide
    gridGroup.append(
      svgEl('line', {
        x1: BASIN_L,
        x2: BASIN_R,
        y1: sy.toFixed(1),
        y2: sy.toFixed(1),
        stroke: '#CBD5E1',
        'stroke-width': 0.65,
        'stroke-dasharray': '2 2.5',
      })
    );
    // T–Z pane dashed guide
    gridGroup.append(
      svgEl('line', {
        x1: TZ_L,
        x2: TZ_R,
        y1: sy.toFixed(1),
        y2: sy.toFixed(1),
        stroke: '#D5DEE8',
        'stroke-width': 0.7,
        'stroke-dasharray': '2 2.5',
      })
    );
    // Left elevation label
    const lbl = svgEl('text', {
      x: BASIN_L - 4,
      y: (sy + 2.8).toFixed(1),
      'text-anchor': 'end',
      fill: '#475569',
      'font-size': '8',
      'font-family': 'Cascadia Mono, Consolas, monospace',
      'font-weight': zM === 500 ? '700' : '500',
    });
    lbl.textContent = `${zM}m`;
    gridGroup.append(lbl);
  }

  // Temperature vertical gridlines & ticks (-5, 0, 10, 20°C)
  for (const tC of T_TICKS_C) {
    const sx = mapTempToX(tC);
    const isZero = tC === 0;
    gridGroup.append(
      svgEl('line', {
        x1: sx.toFixed(1),
        x2: sx.toFixed(1),
        y1: PLOT_T,
        y2: PLOT_B,
        stroke: isZero ? '#94A3B8' : '#E2E8F0',
        'stroke-width': isZero ? 0.95 : 0.7,
        'stroke-dasharray': isZero ? '3 2' : 'none',
      })
    );
    const tLbl = svgEl('text', {
      x: sx.toFixed(1),
      y: PLOT_B + 11,
      'text-anchor': 'middle',
      fill: isZero ? '#1E293B' : '#475569',
      'font-size': '8',
      'font-family': 'Cascadia Mono, Consolas, monospace',
      'font-weight': isZero ? '700' : '500',
    });
    tLbl.textContent = `${tC}°`;
    gridGroup.append(tLbl);
  }
  svg.append(gridGroup);

  // =========================================================================
  // LEFT PANE: Basin Atmospheric Layers + Mountain Silhouette + Industry/City
  // =========================================================================
  const basinGroup = svgEl('g', { 'clip-path': 'url(#tz-basin-clip)' });

  const coldPoolRect = svgEl('rect', {
    x: BASIN_L + 16,
    y: mapZToY(480),
    width: BASIN_W - 32,
    height: PLOT_B - mapZToY(480),
    fill: 'url(#tz-cold-grad)',
    opacity: '0',
  });

  const smogPoolRect = svgEl('rect', {
    x: BASIN_L + 14,
    y: mapZToY(560),
    width: BASIN_W - 28,
    height: PLOT_B - mapZToY(560),
    fill: 'url(#tz-smog-grad)',
    opacity: '0',
  });

  // Dynamic smoke plume curve rising from industrial stacks
  const plumeOuterPath = svgEl('path', {
    fill: 'none',
    stroke: '#7C6957',
    'stroke-width': 7.5,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    opacity: '0.45',
  });
  const plumeInnerPath = svgEl('path', {
    fill: 'none',
    stroke: '#CBD5E1',
    'stroke-width': 3.2,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    opacity: '0.78',
  });

  // Inversion Lid band across basin
  const basinLidBand = svgEl('rect', {
    x: BASIN_L + 8,
    y: mapZToY(620),
    width: BASIN_W - 16,
    height: 12,
    fill: 'url(#tz-lid-grad)',
    opacity: '0',
  });
  const basinLidLine = svgEl('line', {
    x1: BASIN_L + 10,
    x2: BASIN_R - 10,
    y1: mapZToY(580),
    y2: mapZToY(580),
    stroke: '#D45B12',
    'stroke-width': 1.6,
    'stroke-dasharray': '4 2.5',
    opacity: '0',
  });

  // Basin mountain silhouette sitting cleanly in front of air fills
  const { fillD, strokeD } = buildBasinSilhouettePath(meta);
  const basinFillPath = svgEl('path', { d: fillD, fill: 'url(#tz-terrain-grad)' });
  const basinStrokePath = svgEl('path', {
    d: strokeD,
    fill: 'none',
    stroke: '#1E293B',
    'stroke-width': 1.4,
    'stroke-linejoin': 'round',
  });

  // Crisp miniature Industrial Stacks (west floor) & Urban City Blocks (east floor)
  const floorY = mapZToY(122);
  const structuresGroup = svgEl('g');
  // 2 miniature smokestacks + factory
  structuresGroup.append(
    svgEl('rect', { x: BASIN_L + 42, y: floorY - 6, width: 12, height: 6, fill: '#475569' }),
    svgEl('rect', { x: BASIN_L + 44, y: floorY - 14, width: 2.8, height: 14, fill: '#DC2626' }),
    svgEl('rect', { x: BASIN_L + 44, y: floorY - 11, width: 2.8, height: 2.5, fill: '#F8FAFC' }),
    svgEl('rect', { x: BASIN_L + 50, y: floorY - 13, width: 2.6, height: 13, fill: '#DC2626' }),
    svgEl('rect', { x: BASIN_L + 50, y: floorY - 10, width: 2.6, height: 2.4, fill: '#F8FAFC' })
  );
  // Miniature city skyline
  const cityBlocks = [
    [66, 8, 5],
    [72, 11, 5],
    [78, 7, 5],
    [84, 10, 5],
    [90, 6, 4],
  ];
  for (const [ox, h, w] of cityBlocks) {
    structuresGroup.append(
      svgEl('rect', {
        x: BASIN_L + ox,
        y: floorY - h,
        width: w,
        height: h,
        rx: 0.6,
        fill: '#334155',
      })
    );
  }

  // Katabatic downslope micro-arrows inside left pane
  const kataArrowGroup = svgEl('g', { opacity: '0', stroke: '#0284C7', 'stroke-width': 1.4, fill: 'none', 'stroke-linecap': 'round' });
  kataArrowGroup.append(
    svgEl('path', { d: `M${BASIN_L + 16} ${mapZToY(980)} L${BASIN_L + 33} ${mapZToY(420)}` }),
    svgEl('path', { d: `M${BASIN_L + 29} ${mapZToY(490)} L${BASIN_L + 33} ${mapZToY(420)} L${BASIN_L + 37} ${mapZToY(475)}` }),
    svgEl('path', { d: `M${BASIN_R - 14} ${mapZToY(920)} L${BASIN_R - 30} ${mapZToY(420)}` }),
    svgEl('path', { d: `M${BASIN_R - 34} ${mapZToY(475)} L${BASIN_R - 30} ${mapZToY(420)} L${BASIN_R - 25} ${mapZToY(490)}` })
  );

  basinGroup.append(
    coldPoolRect,
    smogPoolRect,
    plumeOuterPath,
    plumeInnerPath,
    basinLidBand,
    basinLidLine,
    kataArrowGroup,
    basinFillPath,
    basinStrokePath,
    structuresGroup
  );
  svg.append(basinGroup);

  // =========================================================================
  // RIGHT PANE: Synchronized T–Z Atmospheric Sounding Curve
  // =========================================================================
  const tzGroup = svgEl('g', { 'clip-path': 'url(#tz-chart-clip)' });

  // Warm inversion layer highlight band (spans floor -> lid when inverted)
  const tzInvZoneRect = svgEl('rect', {
    x: TZ_L,
    y: mapZToY(580),
    width: TZ_W,
    height: mapZToY(120) - mapZToY(580),
    fill: '#F59E0B',
    opacity: '0',
  });

  // Reference Normal Daytime Lapse Rate (-6.5°C/km dashed guide)
  const refNormalPath = svgEl('path', {
    d: `M${mapTempToX(18.0).toFixed(1)} ${mapZToY(120).toFixed(1)} L${mapTempToX(9.4).toFixed(1)} ${mapZToY(1450).toFixed(1)}`,
    fill: 'none',
    stroke: '#94A3B8',
    'stroke-width': 1.15,
    'stroke-dasharray': '3 3',
  });

  // Lid elevation connector line across right pane
  const tzLidLine = svgEl('line', {
    x1: TZ_L,
    x2: TZ_R,
    y1: mapZToY(580),
    y2: mapZToY(580),
    stroke: '#D45B12',
    'stroke-width': 1.25,
    'stroke-dasharray': '3.5 2.5',
    opacity: '0',
  });

  // Live T–Z Sounding Curve + Floor & Lid Anchor Dots
  const tzCurvePath = svgEl('path', {
    fill: 'none',
    stroke: '#1D5FA8',
    'stroke-width': 2.5,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
  });

  const floorDot = svgEl('circle', { r: 3.3, fill: '#0284C7', stroke: '#FFFFFF', 'stroke-width': 1.2 });
  const lidDot = svgEl('circle', { r: 3.5, fill: '#D45B12', stroke: '#FFFFFF', 'stroke-width': 1.2 });

  // Compact inversion callout badge inside T–Z chart when inverted
  const invCallout = svgEl('g', { opacity: '0' });
  invCallout.append(
    svgEl('rect', { x: 0, y: 0, width: 76, height: 15, rx: 7.5, fill: '#C2410C' })
  );
  const invCalloutTxt = svgEl('text', {
    x: 38,
    y: 10.4,
    'text-anchor': 'middle',
    fill: '#FFFFFF',
    'font-size': '8',
    'font-weight': '700',
  });
  invCalloutTxt.textContent = 'Terselme +10°C';
  invCallout.append(invCalloutTxt);

  tzGroup.append(tzInvZoneRect, refNormalPath, tzLidLine, tzCurvePath, floorDot, lidDot, invCallout);
  svg.append(tzGroup);

  // Subtle cross-pane lid bridge line connecting Basin Lid directly to T–Z Lid
  const bridgeLidLine = svgEl('line', {
    x1: BASIN_R,
    x2: TZ_L,
    y1: mapZToY(580),
    y2: mapZToY(580),
    stroke: '#D45B12',
    'stroke-width': 1.1,
    'stroke-dasharray': '2 2',
    opacity: '0',
  });
  svg.append(bridgeLidLine);

  // Crisp Border Frames for Both Panes
  svg.append(
    svgEl('rect', { x: BASIN_L, y: PLOT_T, width: BASIN_W, height: PLOT_H, fill: 'none', stroke: '#94A3B8', 'stroke-width': 0.95 }),
    svgEl('rect', { x: TZ_L, y: PLOT_T, width: TZ_W, height: PLOT_H, fill: 'none', stroke: '#94A3B8', 'stroke-width': 0.95 })
  );

  // Bottom mini-captions
  const leftFoot = svgEl('text', {
    x: BASIN_L + BASIN_W * 0.5,
    y: PLOT_B + 11,
    'text-anchor': 'middle',
    fill: '#64748B',
    'font-size': '7.8',
    'font-weight': '600',
  });
  leftFoot.textContent = 'Sanayi  |  Kent  |  Geçit';

  const rightFoot = svgEl('text', {
    x: TZ_L + TZ_W * 0.5,
    y: PLOT_B + 22,
    'text-anchor': 'middle',
    fill: '#64748B',
    'font-size': '7.6',
    'font-weight': '600',
  });
  rightFoot.textContent = 'Kesikli: Normal (-6,5°C/km)';
  svg.append(leftFoot, rightFoot);

  mountEl.innerHTML = '';
  mountEl.append(svg);

  function update(rawAtm) {
    const atm = normalizeAtmosphere(rawAtm, meta);

    // 1. Subtle diurnal sky tint in left basin pane
    const skyColors = ['#E8F2FC', '#D7E3F0', '#CCD7E4', '#EAF4FD'];
    basinSkyRect.setAttribute('fill', skyColors[clamp(atm.stage - 1, 0, 3)]);

    // 2. Basin Cold Pool, Smog Height & Inversion Lid Elevation
    const lidY = mapZToY(atm.lidHeightM);
    const floorSvgY = mapZToY(atm.floorElevM);
    const invVis = clamp((atm.inversionStrength - 0.08) / 0.45, 0, 1);

    coldPoolRect.setAttribute('y', lidY.toFixed(1));
    coldPoolRect.setAttribute('height', Math.max(2, floorSvgY - lidY + 8).toFixed(1));
    coldPoolRect.setAttribute('opacity', (atm.katabaticStrength * invVis * 0.9).toFixed(2));

    const smogTopY = mapZToY(Math.min(atm.lidHeightM, atm.plumeCapM));
    smogPoolRect.setAttribute('y', smogTopY.toFixed(1));
    smogPoolRect.setAttribute('height', Math.max(2, floorSvgY - smogTopY + 8).toFixed(1));
    smogPoolRect.setAttribute('opacity', clamp(atm.smogDensity * 0.95, 0, 0.92).toFixed(2));

    basinLidBand.setAttribute('y', (lidY - 6).toFixed(1));
    basinLidBand.setAttribute('opacity', (invVis * 0.95).toFixed(2));
    basinLidLine.setAttribute('y1', lidY.toFixed(1));
    basinLidLine.setAttribute('y2', lidY.toFixed(1));
    basinLidLine.setAttribute('opacity', invVis.toFixed(2));
    tzLidLine.setAttribute('y1', lidY.toFixed(1));
    tzLidLine.setAttribute('y2', lidY.toFixed(1));
    tzLidLine.setAttribute('opacity', invVis.toFixed(2));
    bridgeLidLine.setAttribute('y1', lidY.toFixed(1));
    bridgeLidLine.setAttribute('y2', lidY.toFixed(1));
    bridgeLidLine.setAttribute('opacity', invVis.toFixed(2));

    kataArrowGroup.setAttribute('opacity', clamp(atm.katabaticStrength * 0.9, 0, 0.9).toFixed(2));

    // 3. Dynamic Miniature Smoke Plume Trajectory (flattens under lid during inversion; climbs & disperses otherwise!)
    const stackX = BASIN_L + 47;
    const stackTopY = floorY - 14;
    const filterFade = clamp(1 - (atm.filterPct / 100) * 0.78, 0.18, 1);
    const windTilt = clamp(atm.windKmh / 28, 0.08, 1.0);

    let plumeD;
    if (atm.inversionStrength > 0.22) {
      // Hits inversion lid and spreads horizontally across the city under the cap
      const capY = clamp(lidY + 5, PLOT_T + 10, stackTopY - 8);
      const spreadX = BASIN_L + 72 + (1 - atm.inversionStrength) * 28 + windTilt * 24;
      plumeD = `M${stackX} ${stackTopY} Q${stackX + 4} ${capY + 2} ${stackX + 14} ${capY} L${Math.min(BASIN_R - 14, spreadX).toFixed(1)} ${(capY + 2).toFixed(1)}`;
    } else {
      // Buoyant climb high above rim, bending right with wind over the mountain pass
      const apexY = clamp(mapZToY(Math.min(1440, atm.plumeCapM)), PLOT_T + 8, stackTopY - 24);
      const bendX = stackX + 16 + windTilt * 44;
      const outX = Math.min(BASIN_R - 4, bendX + 26);
      plumeD = `M${stackX} ${stackTopY} Q${stackX + 5 + windTilt * 10} ${(stackTopY + apexY) * 0.5} ${bendX.toFixed(1)} ${apexY.toFixed(1)} L${outX.toFixed(1)} ${(apexY + windTilt * 12).toFixed(1)}`;
    }
    plumeOuterPath.setAttribute('d', plumeD);
    plumeInnerPath.setAttribute('d', plumeD);
    plumeOuterPath.setAttribute('opacity', (0.48 * filterFade).toFixed(2));
    plumeInnerPath.setAttribute('opacity', (0.8 * filterFade).toFixed(2));

    // 4. Live T–Z Sounding Curve (Right Pane)
    let curveD = '';
    for (let i = 0; i < atm.tzProfile.length; i++) {
      const pt = atm.tzProfile[i];
      const px = mapTempToX(pt.tempC);
      const py = mapZToY(pt.zM);
      curveD += `${i === 0 ? 'M' : 'L'}${px.toFixed(1)} ${py.toFixed(1)}`;
    }
    const isInverted = atm.deltaTC > 0.4;
    tzCurvePath.setAttribute('d', curveD);
    tzCurvePath.setAttribute('stroke', isInverted ? '#D45B12' : '#1D5FA8');

    // Warm inversion band shading in T–Z chart (only when positive temperature inversion holds)
    tzInvZoneRect.setAttribute('y', lidY.toFixed(1));
    tzInvZoneRect.setAttribute('height', Math.max(2, floorSvgY - lidY).toFixed(1));
    tzInvZoneRect.setAttribute('opacity', isInverted ? (invVis * 0.16).toFixed(2) : '0');

    // Floor & 580m/Lid reference dots (stays strictly pinned on T–Z curve in both normal & inverted regimes)
    const fx = mapTempToX(atm.tempFloorC);
    const fy = mapZToY(atm.floorElevM);
    const zRefDotM = atm.inversionStrength > 0.2 ? atm.lidHeightM : 580;
    const lx = mapTempToX(atm.tempLidC);
    const ly = mapZToY(zRefDotM);
    floorDot.setAttribute('cx', fx.toFixed(1));
    floorDot.setAttribute('cy', fy.toFixed(1));
    lidDot.setAttribute('cx', lx.toFixed(1));
    lidDot.setAttribute('cy', ly.toFixed(1));
    lidDot.setAttribute('fill', isInverted ? '#D45B12' : '#1D5FA8');

    if (isInverted && invVis > 0.25) {
      const cx = clamp(lx - 38, TZ_L + 4, TZ_R - 80);
      const cy = clamp(lidY - 20, PLOT_T + 3, PLOT_B - 18);
      invCallout.setAttribute('transform', `translate(${cx.toFixed(1)}, ${cy.toFixed(1)})`);
      invCallout.setAttribute('opacity', invVis.toFixed(2));
      invCalloutTxt.textContent = `Terselme ${formatSignedTemp(atm.deltaTC)}`;
    } else {
      invCallout.setAttribute('opacity', '0');
    }

    // 5. Update Color-Coded HKİ Pill & Live Telemetry Strip
    const aqiMeta = classifyAqi(atm.aqi);
    if (telemetryEls.aqiPill) {
      telemetryEls.aqiPill.className = `aqi-pill ${aqiMeta.cls}`;
    }
    if (telemetryEls.aqiVal) telemetryEls.aqiVal.textContent = String(Math.round(atm.aqi));
    if (telemetryEls.aqiCat) telemetryEls.aqiCat.textContent = aqiMeta.label;
    if (telemetryEls.pm25) telemetryEls.pm25.textContent = `${Math.round(atm.pm25)} µg/m³`;
    if (telemetryEls.temps) {
      telemetryEls.temps.textContent = `${formatTr(atm.tempFloorC, 1)}° / ${formatTr(atm.tempLidC, 1)}°`;
    }
    if (telemetryEls.deltaT) {
      telemetryEls.deltaT.textContent = formatSignedTemp(atm.deltaTC);
      telemetryEls.deltaT.style.color = isInverted ? 'var(--atm-inversion)' : 'var(--ink-primary)';
    }
    if (telemetryEls.invStatus) {
      telemetryEls.invStatus.textContent = atm.inversionStatusTr;
      telemetryEls.invStatus.classList.toggle('is-inverted', isInverted);
    }

    return atm;
  }

  return { update };
}
