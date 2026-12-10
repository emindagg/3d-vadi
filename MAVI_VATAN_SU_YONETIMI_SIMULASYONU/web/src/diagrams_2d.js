/**
 * diagrams_2d.js — Dual-mode high-DPI 2D SVG scientific diagrams & telemetry binder:
 *   Mode 1 (Mavi Vatan): Live E–W Bathymetry & Maritime Jurisdiction Cross-Section + 6-Zone Rights Matrix
 *   Mode 2 (Sınıraşan Sular): Live Longitudinal River Discharge Q(x) Profile + 4-Pillar COĞ.11.3.2 Balance
 */

const SVG_NS = 'http://www.w3.org/2000/svg';

const DEFAULT_RIGHTS_MATRIX = [
  {
    id: 'ic_sular',
    name: 'İç Sular',
    range: 'Esas Hat Gerisi',
    color: '#14B8A6',
    hava_sahasi: 'Tam Egemenlik',
    su_sutunu: 'Tam Egemenlik',
    deniz_tabani: 'Tam Egemenlik',
    serbest_gecis: 'İzne Tabi (Körfez/Liman)',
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
  },
  {
    id: 'kita_sahanligi',
    name: 'Kıta Sahanlığı',
    range: 'Deniz Tabanı (≤200 Mil)',
    color: '#F59E0B',
    hava_sahasi: 'Uluslararası',
    su_sutunu: 'Kapsam Dışı (Üst Su)',
    deniz_tabani: 'Münhasır Maden/Hidrokarbon',
    serbest_gecis: 'Tam Serbest (Üst Su)',
  },
  {
    id: 'meb',
    name: 'MEB (200 Mil)',
    range: '≤200 Deniz Mili',
    color: '#2563EB',
    hava_sahasi: 'Uluslararası Uçuş Serbest',
    su_sutunu: 'Balıkçılık & Deniz Enerjisi',
    deniz_tabani: 'Münhasır Kaynak & Sondaj',
    serbest_gecis: 'Serbest Seyrüsefer & Kablo',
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
  },
];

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

function interpPiecewise(val, xs, ys) {
  if (!xs || !ys || xs.length === 0) return val;
  if (val <= xs[0]) return ys[0];
  if (val >= xs[xs.length - 1]) return ys[ys.length - 1];
  for (let i = 0; i < xs.length - 1; i += 1) {
    if (val >= xs[i] && val <= xs[i + 1]) {
      const span = xs[i + 1] - xs[i] || 1;
      const t = (val - xs[i]) / span;
      return ys[i] + t * (ys[i + 1] - ys[i]);
    }
  }
  return ys[ys.length - 1];
}

function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function buildFallbackBathymetry() {
  const xs = [];
  const zBu = [];
  const zBedBu = [];
  for (let i = 0; i < 65; i += 1) {
    const x = -12 + (24 * i) / 64;
    xs.push(x);
    let z = -1.94;
    if (x < -7.2) z = 1.85 - ((x + 12) / 4.8) * 1.4;
    else if (x < -5.6) z = 0.45 - ((x + 7.2) / 1.6) * 0.56;
    else if (x < 1.8) z = -0.11 - ((x + 5.6) / 7.4) * 0.19;
    else if (x < 6.0) z = -0.3 - ((x - 1.8) / 4.2) * 1.32;
    else z = -1.62 - ((x - 6.0) / 6.0) * 0.32;
    zBu.push(z);
    zBedBu.push(z - 0.28);
  }
  return { xs, zBu, zBedBu };
}

export function createDiagrams2D({
  mountEl,
  headerEls = {},
  maritimeEls = {},
  basinEls = {},
  meta = null,
  onSelectZone = null,
}) {
  const W = 360;
  const H = 132;
  const PAD = { left: 36, right: 10, top: 18, bottom: 20 };
  const PLOT_W = W - PAD.left - PAD.right;
  const PLOT_H = H - PAD.top - PAD.bottom;

  let activeMode = 'mavi_vatan';
  let selectedZoneId = 'kara_sulari';
  let currentMaritime = null;
  let currentBasin = null;

  // Bathymetry profile extracted directly from sim_meta.json
  const bounds = meta?.bounds || { xMin: -12, xMax: 12, xBaseline: -5.6, xShelfBreak: 1.8, xSlopeFoot: 6.0, xDam: -5.4, xBorder: 2.8 };
  const nmAnchors = meta?.maritime?.nmAnchors || [0, 3, 6, 12, 24, 60, 120, 200, 240];
  const xAnchors = meta?.maritime?.xAnchors || [-5.6, -4.55, -3.3, -1.2, 0.85, 3.6, 6.65, 9.4, 12.0];
  const zBuKnots = meta?.maritime?.zBuKnots || [-2.6, -1.95, -1.65, -0.32, 0.0, 2.5];
  const zMetersKnots = meta?.maritime?.zMetersKnots || [-4600, -3200, -2500, -200, 0, 1000];

  const rawBath = meta?.maritime?.bathymetryProfileEW;
  const bath = rawBath && rawBath.xs?.length
    ? {
        xs: rawBath.xs,
        zBu: rawBath.zBu,
        zBedBu: rawBath.zBedrockM
          ? rawBath.zBedrockM.map((m) => interpPiecewise(m, zMetersKnots, zBuKnots))
          : rawBath.zBu.map((z) => z - 0.3),
      }
    : buildFallbackBathymetry();

  const rightsBase = meta?.maritime?.zonesDefault6nm?.rights_matrix?.length
    ? meta.maritime.zonesDefault6nm.rights_matrix
    : DEFAULT_RIGHTS_MATRIX;

  // Helpers mapping geo coordinates to SVG pixel coordinates for Mode 1
  const mvX = (gx) => PAD.left + ((gx - bounds.xMin) / (bounds.xMax - bounds.xMin)) * PLOT_W;
  const MV_Z_MIN = -2.28;
  const MV_Z_MAX = 2.08;
  const mvY = (gz) => PAD.top + ((MV_Z_MAX - clamp(gz, MV_Z_MIN, MV_Z_MAX)) / (MV_Z_MAX - MV_Z_MIN)) * PLOT_H;
  const ySea = mvY(0);
  const yFloor = PAD.top + PLOT_H;

  // Build Mode 1 SVG
  const mvSvg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    role: 'img',
    'aria-label': 'Mavi Vatan Batimetri ve Deniz Yetki Alanları Enine Kesiti',
  });

  const mvDefs = svgEl('defs');
  mvDefs.innerHTML = `
    <linearGradient id="mv-sky-grad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#e3f1fa"/>
      <stop offset="100%" stop-color="#f7fbfe"/>
    </linearGradient>
    <linearGradient id="mv-water-grad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.32"/>
      <stop offset="32%" stop-color="#0284c7" stop-opacity="0.46"/>
      <stop offset="100%" stop-color="#0b2d52" stop-opacity="0.82"/>
    </linearGradient>
    <linearGradient id="mv-crust-grad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#5b626b"/>
      <stop offset="100%" stop-color="#2c323b"/>
    </linearGradient>
    <linearGradient id="mv-land-grad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#627b4b"/>
      <stop offset="60%" stop-color="#9e9278"/>
      <stop offset="100%" stop-color="#6b685f"/>
    </linearGradient>
    <clipPath id="mv-plot-clip">
      <rect x="${PAD.left}" y="${PAD.top}" width="${PLOT_W}" height="${PLOT_H}"/>
    </clipPath>
  `;
  mvSvg.appendChild(mvDefs);

  // Sky background in plot
  mvSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: 'url(#mv-sky-grad)' }));

  const mvPlotGroup = svgEl('g', { 'clip-path': 'url(#mv-plot-clip)' });
  mvSvg.appendChild(mvPlotGroup);

  // Sample every 2nd point for crisp lightweight paths
  const step = bath.xs.length > 120 ? 2 : 1;
  const surfacePts = [];
  const bedrockPts = [];
  const shelfPts = [];
  const xMebStatic = interpPiecewise(200, nmAnchors, xAnchors);
  for (let i = 0; i < bath.xs.length; i += step) {
    const gx = bath.xs[i];
    const px = mvX(gx);
    const py = mvY(bath.zBu[i]);
    const pby = mvY(bath.zBedBu[i]);
    surfacePts.push([px, py, gx, bath.zBu[i]]);
    bedrockPts.push([px, pby]);
    if (gx >= bounds.xBaseline - 0.15 && gx <= xMebStatic) {
      shelfPts.push([px, py]);
    }
  }
  // Ensure last point included
  const lastIdx = bath.xs.length - 1;
  if (lastIdx % step !== 0) {
    surfacePts.push([mvX(bath.xs[lastIdx]), mvY(bath.zBu[lastIdx]), bath.xs[lastIdx], bath.zBu[lastIdx]]);
    bedrockPts.push([mvX(bath.xs[lastIdx]), mvY(bath.zBedBu[lastIdx])]);
  }

  // Water polygon (from first underwater point to right edge, bounded by sea level above and seabed below)
  const seaStartIdx = surfacePts.findIndex((p) => p[3] <= 0.01);
  const waterTopStart = seaStartIdx >= 0 ? surfacePts[seaStartIdx][0] : mvX(bounds.xBaseline);
  const waterD = [
    `M ${waterTopStart.toFixed(1)} ${ySea.toFixed(1)}`,
    `L ${(PAD.left + PLOT_W).toFixed(1)} ${ySea.toFixed(1)}`,
    ...surfacePts
      .slice(Math.max(0, seaStartIdx))
      .reverse()
      .map((p) => `L ${p[0].toFixed(1)} ${p[1].toFixed(1)}`),
    'Z',
  ].join(' ');
  mvPlotGroup.appendChild(svgEl('path', { d: waterD, fill: 'url(#mv-water-grad)' }));

  // Dynamic jurisdiction column rectangles (clipped cleanly above seabed via overlay or behind terrain)
  // Better: draw jurisdiction overlays inside a group BEFORE drawing sediment & bedrock polygons, so terrain masks the bottom cleanly!
  const mvZonesLayer = svgEl('g');
  mvPlotGroup.appendChild(mvZonesLayer);

  const mvZoneIc = svgEl('rect', { y: ySea, height: yFloor - ySea, fill: '#14B8A6', 'fill-opacity': '0.28' });
  const mvZoneKaraWater = svgEl('rect', { y: ySea, height: yFloor - ySea, fill: '#0284C7', 'fill-opacity': '0.32' });
  const mvZoneKaraAir = svgEl('rect', { y: PAD.top + 3, height: Math.max(4, ySea - PAD.top - 3), fill: '#0284C7', 'fill-opacity': '0.13' });
  const mvZoneKaraRoof = svgEl('line', { y1: PAD.top + 4, y2: PAD.top + 4, stroke: '#0284C7', 'stroke-width': '2.2' });
  const mvZoneBitisik = svgEl('rect', { y: ySea, height: 22, fill: '#06B6D4', 'fill-opacity': '0.28' });
  const mvZoneMeb = svgEl('rect', { y: ySea, height: yFloor - ySea, fill: '#2563EB', 'fill-opacity': '0.14' });
  const mvZoneAcik = svgEl('rect', { y: ySea, height: yFloor - ySea, fill: '#1E3A5F', 'fill-opacity': '0.2' });
  const mvHighlightRect = svgEl('rect', {
    y: PAD.top + 2,
    height: PLOT_H - 4,
    fill: 'none',
    stroke: '#0f172a',
    'stroke-width': '1.6',
    'stroke-dasharray': '4 2.5',
    rx: '2',
  });

  mvZonesLayer.append(
    mvZoneAcik,
    mvZoneMeb,
    mvZoneBitisik,
    mvZoneKaraAir,
    mvZoneKaraWater,
    mvZoneIc,
    mvZoneKaraRoof,
    mvHighlightRect
  );

  // Sediment + Land surface polygon (masks bottom of water/zone columns cleanly!)
  const landD = [
    `M ${surfacePts[0][0].toFixed(1)} ${yFloor.toFixed(1)}`,
    ...surfacePts.map((p) => `L ${p[0].toFixed(1)} ${p[1].toFixed(1)}`),
    `L ${surfacePts[surfacePts.length - 1][0].toFixed(1)} ${yFloor.toFixed(1)}`,
    'Z',
  ].join(' ');
  mvPlotGroup.appendChild(svgEl('path', { d: landD, fill: '#c5b493' }));

  // Upper land green-beige tint left of shoreline
  const landOnlyPts = surfacePts.filter((p) => p[3] >= -0.02);
  if (landOnlyPts.length > 2) {
    const landCapD = [
      `M ${landOnlyPts[0][0].toFixed(1)} ${ySea.toFixed(1)}`,
      ...landOnlyPts.map((p) => `L ${p[0].toFixed(1)} ${p[1].toFixed(1)}`),
      `L ${landOnlyPts[landOnlyPts.length - 1][0].toFixed(1)} ${ySea.toFixed(1)}`,
      'Z',
    ].join(' ');
    mvPlotGroup.appendChild(svgEl('path', { d: landCapD, fill: 'url(#mv-land-grad)' }));
  }

  // Deep continental bedrock crust polygon
  const bedrockD = [
    `M ${bedrockPts[0][0].toFixed(1)} ${yFloor.toFixed(1)}`,
    ...bedrockPts.map((p) => `L ${p[0].toFixed(1)} ${p[1].toFixed(1)}`),
    `L ${bedrockPts[bedrockPts.length - 1][0].toFixed(1)} ${yFloor.toFixed(1)}`,
    'Z',
  ].join(' ');
  mvPlotGroup.appendChild(svgEl('path', { d: bedrockD, fill: 'url(#mv-crust-grad)' }));

  // Seabed / terrain crisp stroke
  const surfaceLineD = surfacePts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');
  mvPlotGroup.appendChild(svgEl('path', { d: surfaceLineD, fill: 'none', stroke: '#334155', 'stroke-width': '1.2' }));

  // Kıta Sahanlığı glowing seabed-only amber highlight ribbon
  const shelfD = shelfPts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');
  const mvShelfGlow = svgEl('path', {
    d: shelfD,
    fill: 'none',
    stroke: '#F59E0B',
    'stroke-width': '4.4',
    'stroke-linecap': 'round',
    'stroke-opacity': '0.95',
  });
  mvPlotGroup.appendChild(mvShelfGlow);

  // Sea level line (0 m)
  mvPlotGroup.appendChild(
    svgEl('line', {
      x1: waterTopStart.toFixed(1),
      x2: (PAD.left + PLOT_W).toFixed(1),
      y1: ySea.toFixed(1),
      y2: ySea.toFixed(1),
      stroke: '#0284c7',
      'stroke-width': '1.2',
    })
  );

  // Vertical boundary lines (Baseline, Territorial, Contiguous, MEB)
  const xBasePx = mvX(bounds.xBaseline);
  const xContigPx = mvX(interpPiecewise(24, nmAnchors, xAnchors));
  const xMebPx = mvX(xMebStatic);

  mvPlotGroup.appendChild(
    svgEl('line', {
      x1: xBasePx.toFixed(1),
      x2: xBasePx.toFixed(1),
      y1: PAD.top,
      y2: yFloor,
      stroke: '#d97706',
      'stroke-width': '1.4',
      'stroke-dasharray': '3 2',
    })
  );
  const mvLineKara = svgEl('line', {
    y1: PAD.top + 3,
    y2: yFloor,
    stroke: '#0284c7',
    'stroke-width': '1.5',
    'stroke-dasharray': '4 2',
  });
  const mvLineContig = svgEl('line', {
    x1: xContigPx.toFixed(1),
    x2: xContigPx.toFixed(1),
    y1: ySea,
    y2: ySea + 28,
    stroke: '#0891b2',
    'stroke-width': '1.1',
    'stroke-dasharray': '2.5 2',
  });
  const mvLineMeb = svgEl('line', {
    x1: xMebPx.toFixed(1),
    x2: xMebPx.toFixed(1),
    y1: ySea - 2,
    y2: yFloor,
    stroke: '#1d4ed8',
    'stroke-width': '1.3',
    'stroke-dasharray': '4 2.5',
  });
  mvPlotGroup.append(mvLineKara, mvLineContig, mvLineMeb);

  // Plot frame & Y-axis elevation/depth ticks
  mvSvg.appendChild(
    svgEl('rect', {
      x: PAD.left,
      y: PAD.top,
      width: PLOT_W,
      height: PLOT_H,
      fill: 'none',
      stroke: '#94a3b8',
      'stroke-width': '0.9',
    })
  );

  const yTicksMV = [
    { m: 600, label: '+600m', zBu: interpPiecewise(600, zMetersKnots, zBuKnots) },
    { m: 0, label: '0 m', zBu: 0 },
    { m: -200, label: '-200m', zBu: interpPiecewise(-200, zMetersKnots, zBuKnots) },
    { m: -2500, label: '-2.5km', zBu: interpPiecewise(-2500, zMetersKnots, zBuKnots) },
    { m: -3200, label: '-3.2km', zBu: interpPiecewise(-3200, zMetersKnots, zBuKnots) },
  ];
  for (const tk of yTicksMV) {
    const py = mvY(tk.zBu);
    mvSvg.appendChild(
      svgEl('line', { x1: PAD.left - 3, x2: PAD.left, y1: py.toFixed(1), y2: py.toFixed(1), stroke: '#64748b', 'stroke-width': '0.9' })
    );
    const t = svgEl('text', {
      x: PAD.left - 5,
      y: (py + 3).toFixed(1),
      'text-anchor': 'end',
      fill: tk.m === 0 ? '#0284c7' : '#475569',
      'font-size': '8.2',
      'font-weight': tk.m === 0 ? '700' : '600',
      'font-family': 'system-ui, sans-serif',
    });
    t.textContent = tk.label;
    mvSvg.appendChild(t);
  }

  // Top & Bottom crisp Turkish zone captions
  const mvLblKara = svgEl('text', {
    y: PAD.top - 5,
    'text-anchor': 'middle',
    fill: '#0369a1',
    'font-size': '8.6',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  mvLblKara.textContent = 'Kara S. 6m';

  const mvLblAnadolu = svgEl('text', {
    x: mvX(-9.3).toFixed(1),
    y: PAD.top - 5,
    'text-anchor': 'middle',
    fill: '#475569',
    'font-size': '8.3',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  mvLblAnadolu.textContent = 'ANADOLU';

  const mvLblMeb = svgEl('text', {
    x: mvX(5.2).toFixed(1),
    y: PAD.top - 5,
    'text-anchor': 'middle',
    fill: '#1d4ed8',
    'font-size': '8.4',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  mvLblMeb.textContent = 'MEB (200 Mil)';

  const mvLblAcik = svgEl('text', {
    x: mvX(10.8).toFixed(1),
    y: PAD.top - 5,
    'text-anchor': 'middle',
    fill: '#1e3a5f',
    'font-size': '8.0',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  mvLblAcik.textContent = 'Açık D.';

  // Bottom axis annotations
  const mvBotBase = svgEl('text', {
    x: xBasePx.toFixed(1),
    y: H - 6,
    'text-anchor': 'middle',
    fill: '#b45309',
    'font-size': '8.0',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  mvBotBase.textContent = 'Esas Hat';

  const mvBotShelf = svgEl('text', {
    x: mvX(-0.6).toFixed(1),
    y: H - 6,
    'text-anchor': 'middle',
    fill: '#b45309',
    'font-size': '8.0',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  mvBotShelf.textContent = 'Kıta Sahanlığı (Taban)';

  const mvBotSlope = svgEl('text', {
    x: mvX(4.4).toFixed(1),
    y: H - 6,
    'text-anchor': 'middle',
    fill: '#475569',
    'font-size': '7.8',
    'font-weight': '600',
    'font-family': 'system-ui, sans-serif',
  });
  mvBotSlope.textContent = 'Yamaç';

  const mvBotAbyss = svgEl('text', {
    x: mvX(9.2).toFixed(1),
    y: H - 6,
    'text-anchor': 'middle',
    fill: '#334155',
    'font-size': '7.8',
    'font-weight': '600',
    'font-family': 'system-ui, sans-serif',
  });
  mvBotAbyss.textContent = 'Abisal Düzlük';

  mvSvg.append(mvLblAnadolu, mvLblKara, mvLblMeb, mvLblAcik, mvBotBase, mvBotShelf, mvBotSlope, mvBotAbyss);

  // ========================================================================
  // MODE 2 SVG: Longitudinal Basin Discharge Q(x) Profile
  // ========================================================================
  const bsSvg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    role: 'img',
    'aria-label': 'Sınıraşan Akarsu Boyuna Debi Profili',
  });
  bsSvg.style.display = 'none';

  const bsDefs = svgEl('defs');
  bsDefs.innerHTML = `
    <linearGradient id="bs-q-fill-ok" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0b6e75" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#0b6e75" stop-opacity="0.05"/>
    </linearGradient>
    <linearGradient id="bs-q-fill-warn" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#d97706" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#d97706" stop-opacity="0.06"/>
    </linearGradient>
    <linearGradient id="bs-q-fill-danger" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#dc2626" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#dc2626" stop-opacity="0.06"/>
    </linearGradient>
    <clipPath id="bs-plot-clip">
      <rect x="${PAD.left}" y="${PAD.top}" width="${PLOT_W}" height="${PLOT_H}"/>
    </clipPath>
  `;
  bsSvg.appendChild(bsDefs);

  const BS_X_MIN = -10.8;
  const BS_X_MAX = 10.8;
  const BS_Q_MAX = 620;
  const BS_ECO_THRESH = 210;
  const bsX = (gx) => PAD.left + ((clamp(gx, BS_X_MIN, BS_X_MAX) - BS_X_MIN) / (BS_X_MAX - BS_X_MIN)) * PLOT_W;
  const bsY = (q) => PAD.top + ((BS_Q_MAX - clamp(q, 0, BS_Q_MAX)) / BS_Q_MAX) * PLOT_H;
  const bsDamPx = bsX(bounds.xDam ?? -5.4);
  const bsBorderPx = bsX(bounds.xBorder ?? 2.8);
  const bsThreshY = bsY(BS_ECO_THRESH);

  // Zone background bands
  bsSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: bsDamPx - PAD.left, height: PLOT_H, fill: '#eef4f8' }));
  bsSvg.appendChild(svgEl('rect', { x: bsDamPx, y: PAD.top, width: bsBorderPx - bsDamPx, height: PLOT_H, fill: '#f6faf5' }));
  const bsDownBand = svgEl('rect', {
    x: bsBorderPx,
    y: PAD.top,
    width: PAD.left + PLOT_W - bsBorderPx,
    height: PLOT_H,
    fill: '#f0fdf4',
  });
  bsSvg.appendChild(bsDownBand);

  // Horizontal grid lines + Y-axis Q ticks
  for (const qVal of [0, 150, 300, 450, 600]) {
    const py = bsY(qVal);
    bsSvg.appendChild(
      svgEl('line', {
        x1: PAD.left,
        x2: PAD.left + PLOT_W,
        y1: py.toFixed(1),
        y2: py.toFixed(1),
        stroke: '#cbd5e1',
        'stroke-width': '0.7',
      })
    );
    const lbl = svgEl('text', {
      x: PAD.left - 5,
      y: (py + 3).toFixed(1),
      'text-anchor': 'end',
      fill: '#475569',
      'font-size': '8.2',
      'font-weight': '600',
      'font-family': 'system-ui, sans-serif',
    });
    lbl.textContent = `${qVal}`;
    bsSvg.appendChild(lbl);
  }

  // Unit caption on Y-axis top
  const bsUnitLbl = svgEl('text', {
    x: PAD.left - 4,
    y: PAD.top - 6,
    'text-anchor': 'end',
    fill: '#64748b',
    'font-size': '7.8',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  bsUnitLbl.textContent = 'm³/s';
  bsSvg.appendChild(bsUnitLbl);

  const bsPlotGroup = svgEl('g', { 'clip-path': 'url(#bs-plot-clip)' });
  bsSvg.appendChild(bsPlotGroup);

  // Ecological minimum threshold dashed line
  bsPlotGroup.appendChild(
    svgEl('line', {
      x1: PAD.left,
      x2: PAD.left + PLOT_W,
      y1: bsThreshY.toFixed(1),
      y2: bsThreshY.toFixed(1),
      stroke: '#dc2626',
      'stroke-width': '1.2',
      'stroke-dasharray': '4 3',
      'stroke-opacity': '0.78',
    })
  );

  // Dam & Border vertical markers
  bsPlotGroup.appendChild(
    svgEl('line', {
      x1: bsDamPx.toFixed(1),
      x2: bsDamPx.toFixed(1),
      y1: PAD.top,
      y2: yFloor,
      stroke: '#475569',
      'stroke-width': '1.2',
      'stroke-dasharray': '3 2',
    })
  );
  bsPlotGroup.appendChild(
    svgEl('line', {
      x1: bsBorderPx.toFixed(1),
      x2: bsBorderPx.toFixed(1),
      y1: PAD.top,
      y2: yFloor,
      stroke: '#dc2626',
      'stroke-width': '1.5',
      'stroke-dasharray': '4 2',
    })
  );

  // Dynamic Discharge Area & Curve
  const bsAreaPath = svgEl('path', { fill: 'url(#bs-q-fill-ok)' });
  const bsLinePath = svgEl('path', { fill: 'none', stroke: '#0b6e75', 'stroke-width': '2.4', 'stroke-linejoin': 'round' });
  const bsBorderDotHalo = svgEl('circle', { cx: bsBorderPx.toFixed(1), cy: bsY(260), r: '6.5', fill: '#0b6e75', 'fill-opacity': '0.2' });
  const bsBorderDot = svgEl('circle', {
    cx: bsBorderPx.toFixed(1),
    cy: bsY(260),
    r: '3.6',
    fill: '#ffffff',
    stroke: '#0b6e75',
    'stroke-width': '2.1',
  });
  const bsBorderCalloutBg = svgEl('rect', { rx: '4', height: '14', fill: '#0f172a', 'fill-opacity': '0.88' });
  const bsBorderCalloutTxt = svgEl('text', {
    'text-anchor': 'middle',
    fill: '#ffffff',
    'font-size': '8.2',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });

  // Ecological threshold label
  const bsThreshTxt = svgEl('text', {
    x: (PAD.left + PLOT_W - 4).toFixed(1),
    y: (bsThreshY - 3).toFixed(1),
    'text-anchor': 'end',
    fill: '#b91c1c',
    'font-size': '7.7',
    'font-weight': '700',
    'font-family': 'system-ui, sans-serif',
  });
  bsThreshTxt.textContent = 'Ekolojik Eşik (210)';

  bsPlotGroup.append(bsAreaPath, bsLinePath, bsThreshTxt, bsBorderDotHalo, bsBorderDot, bsBorderCalloutBg, bsBorderCalloutTxt);

  // Frame
  bsSvg.appendChild(
    svgEl('rect', {
      x: PAD.left,
      y: PAD.top,
      width: PLOT_W,
      height: PLOT_H,
      fill: 'none',
      stroke: '#94a3b8',
      'stroke-width': '0.9',
    })
  );

  // Top zone labels for Mode 2
  const mkBsLabel = (xPx, yPx, text, color, anchor = 'middle') => {
    const t = svgEl('text', {
      x: xPx.toFixed(1),
      y: yPx.toFixed(1),
      'text-anchor': anchor,
      fill: color,
      'font-size': '8.2',
      'font-weight': '700',
      'font-family': 'system-ui, sans-serif',
    });
    t.textContent = text;
    return t;
  };
  const bsTopIrrigTag = mkBsLabel((bsDamPx + bsBorderPx) * 0.5, PAD.top - 5, 'Sulama Ovası', '#0f766e');
  bsSvg.append(
    mkBsLabel((PAD.left + bsDamPx) * 0.5, PAD.top - 5, 'Yukarı Çığır', '#475569'),
    bsTopIrrigTag,
    mkBsLabel((bsBorderPx + PAD.left + PLOT_W) * 0.5, PAD.top - 5, 'Aşağı Çığır', '#b91c1c'),
    mkBsLabel(bsDamPx, H - 6, 'Baraj/HES', '#334155'),
    mkBsLabel(bsX(-1.0), H - 6, 'Tarım', '#475569'),
    mkBsLabel(bsBorderPx, H - 6, 'Sınır', '#dc2626'),
    mkBsLabel(bsX(8.6), H - 6, 'Sulak Alan', '#0f766e')
  );

  // Mount both SVGs cleanly
  mountEl.innerHTML = '';
  mountEl.append(mvSvg, bsSvg);

  // ========================================================================
  // Normalization helpers (resilient to snake_case or camelCase from scene3d)
  // ========================================================================
  function normalizeMaritime(raw) {
    const nm = Number(raw?.territorial_nm ?? raw?.territorialNm ?? 6);
    const xBase = Number(raw?.x_baseline ?? raw?.xBaseline ?? bounds.xBaseline ?? -5.6);
    const xTerr = Number(raw?.x_territorial ?? raw?.xTerritorial ?? interpPiecewise(nm, nmAnchors, xAnchors));
    const xContig = Number(raw?.x_contiguous ?? raw?.xContiguous ?? interpPiecewise(24, nmAnchors, xAnchors));
    const xMeb = Number(raw?.x_meb ?? raw?.xMeb ?? xMebStatic);
    const highSeasPct = Number(
      raw?.semi_enclosed_high_seas_pct ??
        raw?.highSeasPct ??
        raw?.openCorridorPct ??
        clamp(91.8 - nm * 5.28, 22, 82)
    );
    const statusText =
      raw?.corridor_status_tr ??
      raw?.corridorStatus ??
      (nm >= 11 ? 'Kritik Daralma' : nm >= 8 ? 'Daralan Koridor' : 'Dengeli Koridor');
    return { nm, xBase, xTerr, xContig, xMeb, highSeasPct, statusText };
  }

  function normalizeBasin(raw) {
    const hesMw = Number(raw?.hes_mw ?? raw?.hesMw ?? 480);
    const borderQ = Number(raw?.border_discharge_m3s ?? raw?.borderDischargeM3s ?? raw?.borderDischarge ?? 255);
    const kktcActive = Boolean(raw?.kktc_active ?? raw?.kktcActive ?? true);
    const kktcMcm = Number(raw?.kktc_supply_mcm ?? raw?.kktcSupplyMcm ?? (kktcActive ? 75 : 0));
    const dripMode = Boolean(raw?.drip_mode ?? raw?.dripMode ?? false);
    const eco = Number(raw?.economic_score ?? raw?.economicScore ?? raw?.eco ?? 75);
    const env = Number(raw?.environmental_score ?? raw?.environmentalScore ?? raw?.env ?? 70);
    const pol = Number(raw?.political_score ?? raw?.politicalScore ?? raw?.pol ?? 72);
    const soc = Number(raw?.sociocultural_score ?? raw?.socioculturalScore ?? raw?.soc ?? 78);
    const statusText =
      raw?.diplomacy_status_tr ??
      raw?.diplomacyStatus ??
      (pol >= 70 && env >= 65 ? 'Sürdürülebilir İş Birliği' : pol >= 40 ? 'Hassas Denge' : 'Yüksek Gerilim');
    const profile =
      raw?.discharge_profile ??
      raw?.dischargeProfile ??
      meta?.basin?.scenarios?.sustainable?.result?.discharge_profile ??
      [
        { x: -10.5, q: 420 },
        { x: -5.4, q: 340 },
        { x: -1.0, q: 290 },
        { x: 2.8, q: borderQ },
        { x: 10.5, q: Math.max(40, borderQ - 15) },
      ];
    return { hesMw, borderQ, kktcActive, kktcMcm, dripMode, eco, env, pol, soc, statusText, profile };
  }

  function setStatusPill(text, level) {
    if (!headerEls.statusPill) return;
    headerEls.statusPill.textContent = text;
    headerEls.statusPill.classList.remove('status-ok', 'status-warn', 'status-danger');
    headerEls.statusPill.classList.add(level === 'danger' ? 'status-danger' : level === 'warn' ? 'status-warn' : 'status-ok');
  }

  function renderRightsMatrix(nm) {
    const grid = maritimeEls.rightsGrid;
    const tabsWrap = maritimeEls.rightsTabs;
    if (!grid) return;

    if (tabsWrap) {
      tabsWrap.querySelectorAll('.rights-tab').forEach((btn) => {
        btn.setAttribute('aria-selected', String(btn.dataset.zone === selectedZoneId));
      });
    }

    const found = rightsBase.find((z) => z.id === selectedZoneId) || rightsBase[1];
    const nmInt = Math.round(nm);
    let rangeStr = found.range;
    if (found.id === 'kara_sulari') rangeStr = `0–${nmInt} Mil`;
    else if (found.id === 'bitisik_bolge') rangeStr = `${nmInt}–24 Mil`;
    else if (found.id === 'kita_sahanligi') rangeStr = '≤200 Mil';
    else if (found.id === 'meb') rangeStr = '≤200 Mil';
    else if (found.id === 'ic_sular') rangeStr = 'Esas Hat';
    else if (found.id === 'acik_deniz') rangeStr = '>200 Mil';

    grid.innerHTML = `
      <div class="right-item">
        <span class="right-item-k">Hava Sahası</span>
        <span class="right-item-v">${escapeHtml(found.hava_sahasi)}</span>
      </div>
      <div class="right-item">
        <span class="right-item-k">Su Sütunu (${escapeHtml(rangeStr)})</span>
        <span class="right-item-v">${escapeHtml(found.su_sutunu)}</span>
      </div>
      <div class="right-item">
        <span class="right-item-k">Deniz Tabanı &amp; Altı</span>
        <span class="right-item-v">${escapeHtml(found.deniz_tabani)}</span>
      </div>
      <div class="right-item">
        <span class="right-item-k">Geçiş Rejimi</span>
        <span class="right-item-v">${escapeHtml(found.serbest_gecis)}</span>
      </div>
    `;
  }

  function updateZoneHighlight(m) {
    const xBasePxCur = mvX(m.xBase);
    const xTerrPx = mvX(m.xTerr);
    const xContigPxCur = mvX(m.xContig);
    const xMebPxCur = mvX(m.xMeb);
    const xMaxPx = PAD.left + PLOT_W;

    mvShelfGlow.setAttribute('stroke-width', selectedZoneId === 'kita_sahanligi' ? '6.0' : '4.2');

    let hx = xBasePxCur;
    let hw = Math.max(4, xTerrPx - xBasePxCur);
    let hy = PAD.top + 3;
    let hh = PLOT_H - 5;
    let stroke = '#0284c7';

    if (selectedZoneId === 'ic_sular') {
      hx = waterTopStart;
      hw = Math.max(6, xBasePxCur - waterTopStart);
      hy = ySea - 2;
      hh = yFloor - ySea;
      stroke = '#0f766e';
    } else if (selectedZoneId === 'kara_sulari') {
      hx = xBasePxCur;
      hw = Math.max(6, xTerrPx - xBasePxCur);
      hy = PAD.top + 3;
      hh = PLOT_H - 5;
      stroke = '#0284c7';
    } else if (selectedZoneId === 'bitisik_bolge') {
      hx = xTerrPx;
      hw = Math.max(6, xContigPxCur - xTerrPx);
      hy = ySea;
      hh = 24;
      stroke = '#0891b2';
    } else if (selectedZoneId === 'kita_sahanligi') {
      hx = xBasePxCur;
      hw = Math.max(8, xMebPxCur - xBasePxCur);
      hy = ySea + 6;
      hh = yFloor - ySea - 8;
      stroke = '#d97706';
    } else if (selectedZoneId === 'meb') {
      hx = xTerrPx;
      hw = Math.max(8, xMebPxCur - xTerrPx);
      hy = ySea;
      hh = yFloor - ySea - 2;
      stroke = '#2563eb';
    } else if (selectedZoneId === 'acik_deniz') {
      hx = xMebPxCur;
      hw = Math.max(8, xMaxPx - xMebPxCur);
      hy = ySea;
      hh = yFloor - ySea - 2;
      stroke = '#1e3a5f';
    }

    mvHighlightRect.setAttribute('x', hx.toFixed(1));
    mvHighlightRect.setAttribute('width', hw.toFixed(1));
    mvHighlightRect.setAttribute('y', hy.toFixed(1));
    mvHighlightRect.setAttribute('height', Math.max(8, hh).toFixed(1));
    mvHighlightRect.setAttribute('stroke', stroke);
  }

  function updateMaritime(rawMetrics) {
    const m = normalizeMaritime(rawMetrics);
    currentMaritime = m;

    const xBasePxCur = mvX(m.xBase);
    const xTerrPx = mvX(m.xTerr);
    const xContigPxCur = mvX(m.xContig);
    const xMebPxCur = mvX(m.xMeb);
    const xMaxPx = PAD.left + PLOT_W;

    // Update SVG zone geometry
    mvZoneIc.setAttribute('x', waterTopStart.toFixed(1));
    mvZoneIc.setAttribute('width', Math.max(2, xBasePxCur - waterTopStart).toFixed(1));

    const karaW = Math.max(4, xTerrPx - xBasePxCur);
    mvZoneKaraWater.setAttribute('x', xBasePxCur.toFixed(1));
    mvZoneKaraWater.setAttribute('width', karaW.toFixed(1));
    mvZoneKaraAir.setAttribute('x', xBasePxCur.toFixed(1));
    mvZoneKaraAir.setAttribute('width', karaW.toFixed(1));
    mvZoneKaraRoof.setAttribute('x1', xBasePxCur.toFixed(1));
    mvZoneKaraRoof.setAttribute('x2', xTerrPx.toFixed(1));

    mvLineKara.setAttribute('x1', xTerrPx.toFixed(1));
    mvLineKara.setAttribute('x2', xTerrPx.toFixed(1));

    mvZoneBitisik.setAttribute('x', xTerrPx.toFixed(1));
    mvZoneBitisik.setAttribute('width', Math.max(2, xContigPxCur - xTerrPx).toFixed(1));

    mvZoneMeb.setAttribute('x', xTerrPx.toFixed(1));
    mvZoneMeb.setAttribute('width', Math.max(4, xMebPxCur - xTerrPx).toFixed(1));

    mvZoneAcik.setAttribute('x', xMebPxCur.toFixed(1));
    mvZoneAcik.setAttribute('width', Math.max(4, xMaxPx - xMebPxCur).toFixed(1));

    const nmInt = Math.round(m.nm);
    mvLblKara.setAttribute('x', ((xBasePxCur + xTerrPx) * 0.5).toFixed(1));
    mvLblKara.textContent = `Kara S. ${nmInt}m`;

    updateZoneHighlight(m);

    // Update numeric telemetry strip
    if (maritimeEls.nmVal) maritimeEls.nmVal.textContent = `${nmInt} Mil`;
    if (maritimeEls.corridorVal) {
      maritimeEls.corridorVal.textContent = `%${Math.round(m.highSeasPct)}`;
      maritimeEls.corridorVal.style.color =
        m.highSeasPct < 35 ? '#b91c1c' : m.highSeasPct < 50 ? '#b45309' : '#0f766e';
    }
    if (maritimeEls.shelfVal) maritimeEls.shelfVal.textContent = '≤200 m';

    renderRightsMatrix(nmInt);

    if (activeMode === 'mavi_vatan') {
      const level = nmInt >= 11 ? 'danger' : nmInt >= 8 ? 'warn' : 'ok';
      const pillTxt = nmInt >= 11 ? `${nmInt} Mil · Dar Koridor` : nmInt >= 8 ? `${nmInt} Mil · Daralan` : `${nmInt} Mil · Dengeli`;
      setStatusPill(pillTxt, level);
    }
  }

  function updateBasin(rawBalance) {
    const b = normalizeBasin(rawBalance);
    currentBasin = b;

    const level =
      b.pol >= 70 && b.env >= 65 ? 'ok' : b.pol >= 40 && b.env >= 40 ? 'warn' : 'danger';
    const strokeHex = level === 'ok' ? '#0b6e75' : level === 'warn' ? '#d97706' : '#dc2626';
    const fillId = level === 'ok' ? 'url(#bs-q-fill-ok)' : level === 'warn' ? 'url(#bs-q-fill-warn)' : 'url(#bs-q-fill-danger)';
    const downTint = level === 'ok' ? '#f0fdf4' : level === 'warn' ? '#fffbeb' : '#fef2f2';

    bsDownBand.setAttribute('fill', downTint);
    bsLinePath.setAttribute('stroke', strokeHex);
    bsAreaPath.setAttribute('fill', fillId);

    const pts = b.profile.map((p) => [bsX(p.x), bsY(p.q)]);
    if (pts.length >= 2) {
      const lineD = pts.map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');
      const areaD = `${lineD} L ${pts[pts.length - 1][0].toFixed(1)} ${yFloor.toFixed(1)} L ${pts[0][0].toFixed(1)} ${yFloor.toFixed(1)} Z`;
      bsLinePath.setAttribute('d', lineD);
      bsAreaPath.setAttribute('d', areaD);
    }

    const borderPy = bsY(b.borderQ);
    bsBorderDotHalo.setAttribute('cy', borderPy.toFixed(1));
    bsBorderDotHalo.setAttribute('fill', strokeHex);
    bsBorderDot.setAttribute('cy', borderPy.toFixed(1));
    bsBorderDot.setAttribute('stroke', strokeHex);

    const calloutY =
      b.borderQ < BS_ECO_THRESH + 35
        ? clamp(borderPy + 8, PAD.top + 4, yFloor - 18)
        : clamp(borderPy - 20, PAD.top + 4, yFloor - 20);
    const calloutTxt = `${Math.round(b.borderQ)} m³/s`;
    const boxW = 54;
    const boxX = clamp(bsBorderPx - boxW * 0.5, PAD.left + 2, PAD.left + PLOT_W - boxW - 2);
    bsBorderCalloutBg.setAttribute('x', boxX.toFixed(1));
    bsBorderCalloutBg.setAttribute('y', calloutY.toFixed(1));
    bsBorderCalloutBg.setAttribute('width', String(boxW));
    bsBorderCalloutTxt.setAttribute('x', (boxX + boxW * 0.5).toFixed(1));
    bsBorderCalloutTxt.setAttribute('y', (calloutY + 10).toFixed(1));
    bsBorderCalloutTxt.textContent = calloutTxt;

    bsTopIrrigTag.textContent = b.dripMode ? 'Damla (%10 kayıp)' : 'Salma (%45 kayıp)';
    bsTopIrrigTag.setAttribute('fill', b.dripMode ? '#0f766e' : '#b45309');

    // Update Mode 2 telemetry strip
    if (basinEls.hesVal) basinEls.hesVal.textContent = `${Math.round(b.hesMw)} MW`;
    if (basinEls.borderQ) {
      basinEls.borderQ.textContent = `${Math.round(b.borderQ)} m³/s`;
      basinEls.borderQ.style.color = strokeHex;
    }
    if (basinEls.kktcVal) {
      basinEls.kktcVal.textContent = b.kktcActive ? `${Math.round(b.kktcMcm)} hm³/y` : 'Kapalı';
      basinEls.kktcVal.style.color = b.kktcActive ? '#0b6e75' : '#64748b';
    }

    // Update 4-pillar COĞ.11.3.2 bars
    const setBar = (valEl, barEl, score) => {
      const pct = Math.round(clamp(score, 0, 100));
      if (valEl) valEl.textContent = `%${pct}`;
      if (barEl) barEl.style.width = `${pct}%`;
    };
    setBar(basinEls.ecoVal, basinEls.ecoBar, b.eco);
    setBar(basinEls.envVal, basinEls.envBar, b.env);
    setBar(basinEls.polVal, basinEls.polBar, b.pol);
    setBar(basinEls.socVal, basinEls.socBar, b.soc);

    if (activeMode === 'sinirasan') {
      const pillTxt = level === 'ok' ? 'Sürdürülebilir' : level === 'warn' ? 'Hassas Denge' : 'Yüksek Gerilim';
      setStatusPill(pillTxt, level);
    }
  }

  function selectZone(zoneId) {
    if (!rightsBase.some((z) => z.id === zoneId)) return;
    selectedZoneId = zoneId;
    const nm = currentMaritime ? currentMaritime.nm : 6;
    renderRightsMatrix(nm);
    if (currentMaritime) updateZoneHighlight(currentMaritime);
    onSelectZone?.(zoneId);
  }

  function setMode(mode) {
    activeMode = mode === 'sinirasan' ? 'sinirasan' : 'mavi_vatan';
    const isMV = activeMode === 'mavi_vatan';
    mvSvg.style.display = isMV ? 'block' : 'none';
    bsSvg.style.display = isMV ? 'none' : 'block';

    if (headerEls.badge) headerEls.badge.textContent = isMV ? 'BATİMETRİ' : 'HAVZA DEBİ';
    if (headerEls.heading) headerEls.heading.textContent = isMV ? 'Deniz Yetki Kesiti' : 'Debi & Denge';

    if (isMV && currentMaritime) updateMaritime(currentMaritime);
    if (!isMV && currentBasin) updateBasin(currentBasin);
  }

  // Bind Rights Matrix tabs
  if (maritimeEls.rightsTabs) {
    maritimeEls.rightsTabs.addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-zone]');
      if (!btn) return;
      selectZone(btn.dataset.zone);
    });
  }

  // Initial draw
  updateMaritime(meta?.maritime?.zonesDefault6nm || { territorial_nm: 6 });
  updateBasin(meta?.basin?.scenarios?.sustainable?.result || null);
  setMode('mavi_vatan');

  return {
    setMode,
    updateMaritime,
    updateBasin,
    selectZone,
    getSelectedZone: () => selectedZoneId,
  };
}
