/**
 * diagrams_2d.js — 3-Regime Progressive 60 FPS High-DPI 2D Atmospheric SVGs & Telemetry Binder
 * Synchronizes smoothly with formation progress p ∈ [0, 1] across all 4 physical genesis phases:
 *   Mode 1 (orografik): 0-25% Nemli Akış -> 25-50% LCL & Bulut -> 50-75% Yamaç Yağışı -> 75-100% Föhn & Kar Erimesi
 *   Mode 2 (cephe):     0-25% Yaklaşma -> 25-50% Cephe & Tırmanma -> 50-75% Bulut Kuşağı -> 75-100% Cephe Yağışı
 *   Mode 3 (yukselim):  0-25% Zemin Isınması -> 25-50% Kümülüs (LCL) -> 50-75% Cb Örs Kulesi -> 75-100% Kırkikindi
 */

const SVG_NS = 'http://www.w3.org/2000/svg';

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

function smoothstep(edge0, edge1, x) {
  const t = clamp((x - edge0) / Math.max(1e-6, edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

function fmtTr(val, digits = 1) {
  return Number(val).toFixed(digits).replace('.', ',');
}

export function getPhaseIndex(p) {
  if (p < 0.25) return 0;
  if (p < 0.5) return 1;
  if (p < 0.75) return 2;
  return 3;
}

function buildPhaseNarration(mode, p, metrics) {
  const idx = getPhaseIndex(p);
  if (mode === 'orografik') {
    if (idx === 0) return '1/4 · Nemli deniz havası kıyıya yükseliyor (−1°C)';
    if (idx === 1) return `2/4 · LCL (${Math.round(metrics?.lclM ?? 375)} m) yoğunlaşma & bulut (−0,5°C)`;
    if (idx === 2) return '3/4 · Rüzgâr üstünde yağmur, zirvede kar yağıyor';
    return `4/4 · Föhn (+1°C/100m): +${fmtTr(metrics?.fohnDelta ?? 10.1, 1)}°C & kar erimesi`;
  }
  if (mode === 'cephe') {
    if (idx === 0) return '1/4 · Soğuk ve sıcak hava kütleleri yaklaşıyor';
    if (idx === 1) return '2/4 · Soğuk kama alta sokulur, sıcak hava tırmanır';
    if (idx === 2) return '3/4 · Eğik cephe boyunca bulut kuşağı büyüyor';
    return '4/4 · Geniş alanlı orta kuşak cephe yağışı düşüyor';
  }
  if (idx === 0) return '1/4 · Isınan zemin dikey termik akım başlatıyor';
  if (idx === 1) return '2/4 · Termik sütun LCL düzeyinde kümülüs doğurur';
  if (idx === 2) return '3/4 · Bulut hızla Kümülonimbus (Cb) örsüne büyür';
  return '4/4 · Kırkikindi sağanağı & şimşek ova merkezinde';
}

export function createDiagrams2D({
  mountEl,
  headerEls = {},
  statEls = {},
  probeEls = {},
  narrationEl = null,
  meta = null,
}) {
  const W = 360;
  const H = 120;
  const PAD = { left: 34, right: 10, top: 15, bottom: 16 };
  const PLOT_W = W - PAD.left - PAD.right;
  const PLOT_H = H - PAD.top - PAD.bottom;
  const yFloor = PAD.top + PLOT_H;

  const bounds = meta?.bounds || { xMin: -12, xMax: 12, xCoast: -5.0, xCrest: 0.2, xFrontSurface: 0.4, metersPerBUZ: 800 };
  const crestBaseZ = meta?.orographic?.crestBaseZ ?? 0.145;
  const mPerBu = bounds.metersPerBUZ || 800;
  const mapX = (gx) => PAD.left + ((clamp(gx, -12, 12) + 12) / 24) * PLOT_W;

  const rawOro = meta?.orographic?.transectY0;
  const oroSample = [];
  if (rawOro?.xs?.length) {
    for (let i = 0; i < rawOro.xs.length; i += 3) {
      oroSample.push({ x: rawOro.xs[i], zBase: rawOro.zBaseBu[i], ridge: rawOro.ridgeNorm[i] });
    }
    const last = rawOro.xs.length - 1;
    if (last % 3 !== 0) oroSample.push({ x: rawOro.xs[last], zBase: rawOro.zBaseBu[last], ridge: rawOro.ridgeNorm[last] });
  } else {
    for (let i = 0; i <= 48; i += 1) {
      const x = -12 + (24 * i) / 48;
      const ridge = x > -5 && x < 5.2 ? Math.exp(-Math.pow((x - 0.2) / 2.6, 2)) : 0;
      oroSample.push({ x, zBase: x < -5 ? -0.35 : 0.275, ridge });
    }
  }

  const rawPlain = meta?.convective?.transectY0;
  const plainSample = [];
  if (rawPlain?.xs?.length) {
    for (let i = 0; i < rawPlain.xs.length; i += 4) plainSample.push({ x: rawPlain.xs[i], z: rawPlain.zBu[i] });
    const last = rawPlain.xs.length - 1;
    if (last % 4 !== 0) plainSample.push({ x: rawPlain.xs[last], z: rawPlain.zBu[last] });
  } else {
    for (let i = 0; i <= 32; i += 1) plainSample.push({ x: -12 + (24 * i) / 32, z: 0.4 });
  }

  let activeMode = 'orografik';
  let progress = 0.0;
  let probeX = -9.0;
  let lastOro = null;
  let lastFront = null;
  let lastConv = null;

  const mkLbl = (x, y, txt, color, anchor = 'middle') => {
    const t = svgEl('text', {
      x: x.toFixed(1),
      y: y.toFixed(1),
      'text-anchor': anchor,
      fill: color,
      'font-size': '7.7',
      'font-weight': '700',
      'font-family': 'system-ui, sans-serif',
    });
    t.textContent = txt;
    return t;
  };

  // ========================================================================
  // SVG 1: MODE 1 — OROGRAPHIC & FÖHN ADIABATIC CROSS-SECTION
  // ========================================================================
  const oroSvg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Yamaç Yağışı ve Föhn Kesiti' });
  const oroDefs = svgEl('defs');
  oroDefs.innerHTML = `
    <linearGradient id="oro-sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#e3eef8"/><stop offset="100%" stop-color="#f7fbfe"/>
    </linearGradient>
    <linearGradient id="oro-mtn" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#2c6642"/><stop offset="46%" stop-color="#4e7d4b"/>
      <stop offset="56%" stop-color="#7c7a74"/><stop offset="100%" stop-color="#b89861"/>
    </linearGradient>
    <clipPath id="oro-clip"><rect x="${PAD.left}" y="${PAD.top}" width="${PLOT_W}" height="${PLOT_H}"/></clipPath>
  `;
  oroSvg.appendChild(oroDefs);
  oroSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: 'url(#oro-sky)' }));

  const oroY = (meters) => PAD.top + ((3800 - clamp(meters, -600, 3800)) / 4400) * PLOT_H;
  const ySeaOro = oroY(0);
  const oroPlot = svgEl('g', { 'clip-path': 'url(#oro-clip)' });
  oroSvg.appendChild(oroPlot);

  for (const mTick of [0, 1000, 2000, 3000]) {
    const py = oroY(mTick);
    oroPlot.appendChild(
      svgEl('line', {
        x1: PAD.left,
        x2: PAD.left + PLOT_W,
        y1: py.toFixed(1),
        y2: py.toFixed(1),
        stroke: mTick === 0 ? '#0284c7' : '#cbd5e1',
        'stroke-width': mTick === 0 ? '0.9' : '0.6',
        'stroke-dasharray': mTick === 0 ? '' : '2 2',
      })
    );
    const t = svgEl('text', { x: PAD.left - 4, y: (py + 3).toFixed(1), 'text-anchor': 'end', fill: '#475569', 'font-size': '7.6', 'font-weight': '600', 'font-family': 'system-ui, sans-serif' });
    t.textContent = mTick === 0 ? '0m' : `${mTick / 1000}km`;
    oroSvg.appendChild(t);
  }

  oroPlot.appendChild(svgEl('rect', { x: PAD.left, y: ySeaOro.toFixed(1), width: (mapX(-4.8) - PAD.left).toFixed(1), height: (yFloor - ySeaOro).toFixed(1), fill: '#1d7fa5', 'fill-opacity': '0.42' }));

  const oroRainGroup = svgEl('g', { stroke: '#1e6fa8', 'stroke-width': '1.05', 'stroke-dasharray': '3 2.5' });
  const oroCloudPath = svgEl('path', { fill: '#cbd5e1', 'fill-opacity': '0.82', stroke: '#64748b', 'stroke-width': '0.9' });
  const oroLclLine = svgEl('line', { x1: PAD.left, x2: mapX(0.6).toFixed(1), stroke: '#2563eb', 'stroke-width': '1.0', 'stroke-dasharray': '3 2' });
  const oroLclLbl = svgEl('text', { x: PAD.left + 4, fill: '#1d4ed8', 'font-size': '7.5', 'font-weight': '700', 'font-family': 'system-ui, sans-serif' });
  const oroMtnPoly = svgEl('path', { fill: 'url(#oro-mtn)', stroke: '#334155', 'stroke-width': '1.1' });
  const oroSnowPath = svgEl('path', { fill: 'none', stroke: '#f8fafc', 'stroke-width': '3.0', 'stroke-linecap': 'round' });
  const oroCurveDry = svgEl('path', { fill: 'none', stroke: '#0284c7', 'stroke-width': '2.1', 'stroke-linecap': 'round', pathLength: '100' });
  const oroCurveWet = svgEl('path', { fill: 'none', stroke: '#334155', 'stroke-width': '2.2', 'stroke-linecap': 'round', pathLength: '100' });
  const oroCurveFohn = svgEl('path', { fill: 'none', stroke: '#dc4c18', 'stroke-width': '2.4', 'stroke-linecap': 'round', pathLength: '100' });
  const oroCrestTag = svgEl('text', { 'text-anchor': 'middle', fill: '#1e293b', 'font-size': '7.6', 'font-weight': '700', 'font-family': 'system-ui, sans-serif' });
  const oroValleyTag = svgEl('text', { 'text-anchor': 'middle', fill: '#b43c12', 'font-size': '7.7', 'font-weight': '700', 'font-family': 'system-ui, sans-serif' });
  const oroProbeLine = svgEl('line', { y1: PAD.top, y2: yFloor, stroke: '#0f766e', 'stroke-width': '1.3', 'stroke-dasharray': '3 2' });
  const oroProbeDot = svgEl('circle', { r: '3.5', fill: '#ffffff', stroke: '#0f766e', 'stroke-width': '2.0' });

  oroPlot.append(oroRainGroup, oroCloudPath, oroLclLine, oroLclLbl, oroMtnPoly, oroSnowPath, oroCurveDry, oroCurveWet, oroCurveFohn, oroCrestTag, oroValleyTag, oroProbeLine, oroProbeDot);
  oroSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: 'none', stroke: '#94a3b8', 'stroke-width': '0.9' }));
  oroSvg.append(
    mkLbl(mapX(-8.6), PAD.top - 4, 'Deniz (−1°C)', '#0369a1'),
    mkLbl(mapX(-1.8), PAD.top - 4, 'Yamaç (−0,5°C)', '#334155'),
    mkLbl(mapX(6.4), PAD.top - 4, 'Föhn (+1,0°C/100m)', '#c85a17'),
    mkLbl(mapX(-8.6), H - 4, 'Kıyı / Deniz', '#475569'),
    mkLbl(mapX(0.2), H - 4, 'Dağ Zirvesi', '#334155'),
    mkLbl(mapX(8.0), H - 4, 'Yağmur Gölgesi', '#9a5b13')
  );

  // ========================================================================
  // SVG 2: MODE 2 — FRONTAL (CEPHE) CROSS-SECTION
  // ========================================================================
  const frontSvg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Cephe Yağışı Kesiti' });
  frontSvg.style.display = 'none';
  const fDefs = svgEl('defs');
  fDefs.innerHTML = `
    <linearGradient id="fr-cold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1d5fa8" stop-opacity="0.5"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0.24"/>
    </linearGradient>
    <linearGradient id="fr-warm" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0%" stop-color="#ea580c" stop-opacity="0.22"/><stop offset="100%" stop-color="#f59e0b" stop-opacity="0.08"/>
    </linearGradient>
    <clipPath id="fr-clip"><rect x="${PAD.left}" y="${PAD.top}" width="${PLOT_W}" height="${PLOT_H}"/></clipPath>
  `;
  frontSvg.appendChild(fDefs);
  frontSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: '#f3f7fb' }));

  const frY = (km) => PAD.top + ((8.5 - clamp(km, 0, 8.5)) / 8.5) * PLOT_H;
  for (const km of [0, 2, 4, 6, 8]) {
    const py = frY(km);
    const t = svgEl('text', { x: PAD.left - 4, y: (py + 3).toFixed(1), 'text-anchor': 'end', fill: '#475569', 'font-size': '7.6', 'font-weight': '600', 'font-family': 'system-ui, sans-serif' });
    t.textContent = `${km}km`;
    frontSvg.appendChild(t);
  }
  const frPlot = svgEl('g', { 'clip-path': 'url(#fr-clip)' });
  frontSvg.appendChild(frPlot);

  const frWarmPoly = svgEl('path', { fill: 'url(#fr-warm)' });
  const frColdPoly = svgEl('path', { fill: 'url(#fr-cold)', stroke: '#1d5fa8', 'stroke-width': '1.6' });
  const frCloudPoly = svgEl('path', { fill: '#94a3b8', 'fill-opacity': '0.62', stroke: '#475569', 'stroke-width': '0.9' });
  const frRainGroup = svgEl('g', { stroke: '#1e6fa8', 'stroke-width': '1.05', 'stroke-dasharray': '3 2.5' });
  const frWarmArrow = svgEl('path', { fill: 'none', stroke: '#d97706', 'stroke-width': '2.1', 'stroke-linecap': 'round', pathLength: '100' });
  const plainD = [
    `M ${mapX(plainSample[0].x).toFixed(1)} ${yFloor.toFixed(1)}`,
    ...plainSample.map((p) => `L ${mapX(p.x).toFixed(1)} ${frY((p.z * mPerBu) / 1000).toFixed(1)}`),
    `L ${mapX(plainSample[plainSample.length - 1].x).toFixed(1)} ${yFloor.toFixed(1)}`,
    'Z',
  ].join(' ');
  const frGround = svgEl('path', { d: plainD, fill: '#bfa46f', stroke: '#6b5e45', 'stroke-width': '1.0' });
  const frColdLbl = mkLbl(mapX(-7.4), frY(1.35), 'Soğuk 4°C', '#1e40af');
  const frWarmLbl = mkLbl(mapX(7.0), frY(2.2), 'Sıcak 22°C', '#b45309');
  const frProbeLine = svgEl('line', { y1: PAD.top, y2: yFloor, stroke: '#0f766e', 'stroke-width': '1.3', 'stroke-dasharray': '3 2' });
  const frProbeDot = svgEl('circle', { r: '3.5', fill: '#ffffff', stroke: '#0f766e', 'stroke-width': '2.0' });

  frPlot.append(frWarmPoly, frRainGroup, frCloudPoly, frColdPoly, frWarmArrow, frGround, frColdLbl, frWarmLbl, frProbeLine, frProbeDot);
  frontSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: 'none', stroke: '#94a3b8', 'stroke-width': '0.9' }));
  frontSvg.append(
    mkLbl(mapX(-6.0), PAD.top - 4, 'Soğuk Hava Kaması', '#1d5fa8'),
    mkLbl(mapX(5.8), PAD.top - 4, 'Yükselen Sıcak Hava', '#c85a17'),
    mkLbl(mapX(-6.5), H - 4, 'Soğuk Sektör', '#475569'),
    mkLbl(mapX(0.4), H - 4, 'Cephe Hattı', '#c8332b'),
    mkLbl(mapX(7.5), H - 4, 'Sıcak Sektör', '#9a5b13')
  );

  // ========================================================================
  // SVG 3: MODE 3 — CONVECTIVE (YÜKSELİM / KIRKİKİNDİ Cb) CROSS-SECTION
  // ========================================================================
  const convSvg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Yükselim Yağışı ve Cb Kesiti' });
  convSvg.style.display = 'none';
  const cDefs = svgEl('defs');
  cDefs.innerHTML = `
    <linearGradient id="cv-sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#dbe8f5"/><stop offset="100%" stop-color="#faf6ee"/>
    </linearGradient>
    <clipPath id="cv-clip"><rect x="${PAD.left}" y="${PAD.top}" width="${PLOT_W}" height="${PLOT_H}"/></clipPath>
  `;
  convSvg.appendChild(cDefs);
  convSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: 'url(#cv-sky)' }));

  const cvY = (km) => PAD.top + ((12.5 - clamp(km, 0, 12.5)) / 12.5) * PLOT_H;
  for (const km of [0, 3, 6, 9, 12]) {
    const py = cvY(km);
    const t = svgEl('text', { x: PAD.left - 4, y: (py + 3).toFixed(1), 'text-anchor': 'end', fill: '#475569', 'font-size': '7.6', 'font-weight': '600', 'font-family': 'system-ui, sans-serif' });
    t.textContent = `${km}km`;
    convSvg.appendChild(t);
  }
  const cvPlot = svgEl('g', { 'clip-path': 'url(#cv-clip)' });
  convSvg.appendChild(cvPlot);

  const cvRainGroup = svgEl('g', { stroke: '#1e6fa8', 'stroke-width': '1.2', 'stroke-dasharray': '3.5 2' });
  const cvThermalGroup = svgEl('g', { fill: 'none', stroke: '#ea580c', 'stroke-width': '1.6', 'stroke-linecap': 'round' });
  const cvAnvilPoly = svgEl('path', { fill: '#cbd5e1', 'fill-opacity': '0.9', stroke: '#475569', 'stroke-width': '1.1' });
  const cvBolt = svgEl('path', { fill: 'none', stroke: '#f59e0b', 'stroke-width': '1.9', 'stroke-linejoin': 'round' });
  const cvLclLine = svgEl('line', { x1: PAD.left, x2: PAD.left + PLOT_W, stroke: '#2563eb', 'stroke-width': '0.9', 'stroke-dasharray': '3 2' });
  const cvGround = svgEl('rect', { x: PAD.left, y: cvY(0.75).toFixed(1), width: PLOT_W, height: (yFloor - cvY(0.75)).toFixed(1), fill: '#c69e5a' });
  const cvTopLbl = mkLbl(mapX(0), PAD.top + 10, 'Cb', '#1e293b');
  const cvProbeLine = svgEl('line', { y1: PAD.top, y2: yFloor, stroke: '#0f766e', 'stroke-width': '1.3', 'stroke-dasharray': '3 2' });
  const cvProbeDot = svgEl('circle', { r: '3.5', fill: '#ffffff', stroke: '#0f766e', 'stroke-width': '2.0' });

  cvPlot.append(cvRainGroup, cvThermalGroup, cvLclLine, cvAnvilPoly, cvBolt, cvGround, cvTopLbl, cvProbeLine, cvProbeDot);
  convSvg.appendChild(svgEl('rect', { x: PAD.left, y: PAD.top, width: PLOT_W, height: PLOT_H, fill: 'none', stroke: '#94a3b8', 'stroke-width': '0.9' }));
  convSvg.append(
    mkLbl(mapX(-6.5), PAD.top - 4, 'Kuru (−1°C)', '#c85a17'),
    mkLbl(mapX(0.0), PAD.top - 4, 'Kümülonimbus (Cb)', '#334155'),
    mkLbl(mapX(7.4), PAD.top - 4, 'Kırkikindi', '#1d4ed8'),
    mkLbl(mapX(0.0), H - 4, 'Isınan Step Ovası · Termik Yükselim', '#8a5a18')
  );

  mountEl.innerHTML = '';
  mountEl.append(oroSvg, frontSvg, convSvg);

  function setStatusPill(text, styleClass) {
    if (!headerEls.statusPill) return;
    headerEls.statusPill.textContent = text;
    headerEls.statusPill.classList.remove('status-ok', 'status-warn', 'status-cool', 'status-danger');
    headerEls.statusPill.classList.add(styleClass || 'status-cool');
  }

  function setStats(s1, s2, s3) {
    if (statEls.l1) statEls.l1.textContent = s1[0];
    if (statEls.v1) statEls.v1.textContent = s1[1];
    if (statEls.l2) statEls.l2.textContent = s2[0];
    if (statEls.v2) {
      statEls.v2.textContent = s2[1];
      statEls.v2.style.color = s2[2] || '';
    }
    if (statEls.l3) statEls.l3.textContent = s3[0];
    if (statEls.v3) {
      statEls.v3.textContent = s3[1];
      statEls.v3.style.color = s3[2] || '';
    }
  }

  function setPathDraw(pathEl, frac) {
    const f = clamp(frac, 0, 1);
    if (f <= 0.005) {
      pathEl.style.opacity = '0';
      return;
    }
    pathEl.style.opacity = '1';
    pathEl.setAttribute('stroke-dasharray', `${(f * 100).toFixed(1)} 102`);
  }

  function redrawOrographic() {
    if (!lastOro) return;
    const { H_m, lclM, tCrest, tValley, fohnDelta, snowMelt, hasCloud, precip } = lastOro;
    const p = progress;

    // 4-phase envelopes
    const pDry = clamp(p / 0.28, 0.12, 1); // subtle initial sea flow even at p=0
    const pCloud = smoothstep(0.24, 0.50, p);
    const pRain = smoothstep(0.49, 0.72, p);
    const pFohn = smoothstep(0.74, 1.0, p);

    const scale = H_m / mPerBu - crestBaseZ;
    const mtnPts = oroSample.map((s) => {
      const zm = (s.zBase + scale * s.ridge) * mPerBu;
      return [mapX(s.x), oroY(zm), s.x, zm];
    });
    oroMtnPoly.setAttribute(
      'd',
      `M ${mtnPts[0][0].toFixed(1)} ${yFloor.toFixed(1)} ${mtnPts.map((pt) => `L ${pt[0].toFixed(1)} ${pt[1].toFixed(1)}`).join(' ')} L ${mtnPts[mtnPts.length - 1][0].toFixed(1)} ${yFloor.toFixed(1)} Z`
    );

    // Snow cap starts full on both upper flanks at p < 0.75, then melts leeward live as pFohn ramps 0->1!
    const effMelt = snowMelt * pFohn;
    const snowLineM = Math.max(820, H_m * (0.56 + (effMelt / 100) * 0.36));
    const leeMaxX = 3.2 - pFohn * 2.4;
    const snowPts = mtnPts.filter((pt) => pt[3] >= snowLineM && pt[2] >= -1.8 && pt[2] <= leeMaxX);
    oroSnowPath.setAttribute(
      'd',
      snowPts.length >= 2 ? snowPts.map((pt, i) => `${i === 0 ? 'M' : 'L'} ${pt[0].toFixed(1)} ${pt[1].toFixed(1)}`).join(' ') : ''
    );

    const yLcl = oroY(lclM);
    oroLclLine.setAttribute('y1', yLcl.toFixed(1));
    oroLclLine.setAttribute('y2', yLcl.toFixed(1));
    oroLclLine.style.opacity = String(0.25 + 0.75 * pCloud);
    oroLclLbl.setAttribute('y', (yLcl - 3).toFixed(1));
    oroLclLbl.textContent = `LCL ${Math.round(lclM)}m`;
    oroLclLbl.style.opacity = String(0.35 + 0.65 * pCloud);

    // Progressive cloud dome bloom
    if (hasCloud && H_m > lclM + 100 && pCloud > 0.01) {
      const fullTopM = Math.min(3650, H_m + 520);
      const curTopM = lclM + (fullTopM - lclM) * pCloud;
      const cloudTopY = oroY(curTopM);
      const xL = mapX(-4.6);
      const xR = mapX(-4.2 + 4.95 * pCloud);
      const midY = (yLcl + cloudTopY) * 0.5;
      oroCloudPath.setAttribute(
        'd',
        `M ${xL.toFixed(1)} ${yLcl.toFixed(1)} Q ${(xL + 10).toFixed(1)} ${midY.toFixed(1)} ${mapX(-2.2).toFixed(1)} ${(cloudTopY + 3).toFixed(1)} Q ${mapX(-0.4).toFixed(1)} ${cloudTopY.toFixed(1)} ${xR.toFixed(1)} ${(oroY(lclM + (H_m - lclM) * pCloud) - 2).toFixed(1)} L ${mapX(-0.2).toFixed(1)} ${yLcl.toFixed(1)} Z`
      );
      oroCloudPath.style.display = 'block';
      oroCloudPath.style.opacity = String(pCloud.toFixed(2));
    } else {
      oroCloudPath.style.display = 'none';
    }

    // Progressive rain curtain
    if (hasCloud && pRain > 0.02) {
      const count = Math.max(3, Math.min(8, Math.round(precip / 5)));
      const dropLen = (ySeaOro - yLcl - 2) * pRain;
      let lines = '';
      for (let i = 0; i < count; i += 1) {
        const rx = mapX(-4.2 + (i * 3.8) / Math.max(1, count - 1));
        lines += `<line x1="${rx.toFixed(1)}" y1="${(yLcl + 1).toFixed(1)}" x2="${(rx - 4 * pRain).toFixed(1)}" y2="${(yLcl + 1 + dropLen).toFixed(1)}"/>`;
      }
      oroRainGroup.innerHTML = lines;
      oroRainGroup.style.opacity = String((0.85 * pRain).toFixed(2));
    } else {
      oroRainGroup.innerHTML = '';
    }

    const xLclEst = -4.6 + clamp(lclM / Math.max(400, H_m), 0.08, 0.85) * 4.4;
    const pSea = [mapX(-9.5), oroY(260)];
    const pLcl = [mapX(xLclEst), oroY(lclM + 180)];
    const pCrest = [mapX(0.2), oroY(Math.min(3650, H_m + 240))];
    const pLeeMid = [mapX(3.6), oroY(Math.max(450, H_m * 0.42))];
    const pVal = [mapX(9.2), oroY(480)];

    oroCurveDry.setAttribute('d', `M ${pSea[0].toFixed(1)} ${pSea[1].toFixed(1)} Q ${mapX(-6.5).toFixed(1)} ${oroY(260).toFixed(1)} ${pLcl[0].toFixed(1)} ${pLcl[1].toFixed(1)}`);
    oroCurveWet.setAttribute('d', `M ${pLcl[0].toFixed(1)} ${pLcl[1].toFixed(1)} L ${pCrest[0].toFixed(1)} ${pCrest[1].toFixed(1)}`);
    oroCurveFohn.setAttribute('d', `M ${pCrest[0].toFixed(1)} ${pCrest[1].toFixed(1)} Q ${pLeeMid[0].toFixed(1)} ${pLeeMid[1].toFixed(1)} ${pVal[0].toFixed(1)} ${pVal[1].toFixed(1)}`);

    setPathDraw(oroCurveDry, pDry);
    setPathDraw(oroCurveWet, pCloud);
    setPathDraw(oroCurveFohn, pFohn);

    oroCrestTag.setAttribute('x', pCrest[0].toFixed(1));
    oroCrestTag.setAttribute('y', Math.max(PAD.top + 9, pCrest[1] - 4).toFixed(1));
    oroCrestTag.textContent = `${fmtTr(tCrest, 1)}°C`;
    oroCrestTag.style.opacity = String(smoothstep(0.42, 0.56, p).toFixed(2));

    oroValleyTag.setAttribute('x', mapX(8.4).toFixed(1));
    oroValleyTag.setAttribute('y', (pVal[1] - 6).toFixed(1));
    oroValleyTag.textContent = `${fmtTr(tValley, 1)}°C`;
    oroValleyTag.style.opacity = String(smoothstep(0.82, 0.98, p).toFixed(2));

    if (activeMode === 'orografik') {
      const liveFohn = fohnDelta * pFohn;
      setStats(
        ['LCL Tabanı', `${Math.round(lclM)} m`],
        ['Föhn ΔT', `+${fmtTr(liveFohn, 1)} °C`, liveFohn >= 6 ? '#c85a17' : '#235d8a'],
        ['Kar Erimesi', `%${Math.round(effMelt)}`, effMelt >= 60 ? '#944b0c' : '#235d8a']
      );
      const stepNum = getPhaseIndex(p) + 1;
      setStatusPill(
        p >= 0.99 ? `ΔT +${fmtTr(fohnDelta, 1)}°C` : `Adım ${stepNum}/4`,
        p >= 0.75 && fohnDelta >= 6 ? 'status-warn' : 'status-cool'
      );
      if (narrationEl) narrationEl.textContent = buildPhaseNarration('orografik', p, lastOro);
    }
  }

  function redrawFrontal() {
    if (!lastFront) return;
    const { coldC, warmC, deltaT, lclM, topM, precip, frontX } = lastFront;
    const p = progress;

    const pAdvance = smoothstep(0.0, 0.35, p);
    const pClimb = smoothstep(0.24, 0.55, p);
    const pCloud = smoothstep(0.48, 0.76, p);
    const pRain = smoothstep(0.74, 1.0, p);

    const topKm = clamp(topM / 1000, 2.5, 8.0);
    const lclKm = clamp(lclM / 1000, 0.4, 2.4);
    const curFrontX = -8.5 + (frontX - -8.5) * pAdvance;
    const xFrontPx = mapX(curFrontX);
    const xLeftPx = PAD.left;
    const xRightPx = PAD.left + PLOT_W;
    const wedgeTopKm = clamp(2.8 + deltaT * 0.14, 2.8, 5.4);

    frColdPoly.setAttribute(
      'd',
      `M ${xLeftPx} ${yFloor} L ${xFrontPx.toFixed(1)} ${frY(0.55).toFixed(1)} Q ${mapX(curFrontX - 4.2).toFixed(1)} ${frY(wedgeTopKm * 0.68).toFixed(1)} ${xLeftPx} ${frY(wedgeTopKm).toFixed(1)} Z`
    );
    frWarmPoly.setAttribute(
      'd',
      `M ${xFrontPx.toFixed(1)} ${frY(0.55).toFixed(1)} L ${xRightPx} ${frY(0.55).toFixed(1)} L ${xRightPx} ${PAD.top} L ${xLeftPx} ${PAD.top} L ${xLeftPx} ${frY(wedgeTopKm).toFixed(1)} Z`
    );

    // Warm overrun arrow grows progressively up the cold ramp
    frWarmArrow.setAttribute(
      'd',
      `M ${mapX(8.5).toFixed(1)} ${frY(1.4).toFixed(1)} Q ${mapX(2.4).toFixed(1)} ${frY(2.2).toFixed(1)} ${mapX(-4.8).toFixed(1)} ${frY(Math.min(7.5, topKm * 0.92)).toFixed(1)}`
    );
    setPathDraw(frWarmArrow, 0.18 + 0.82 * pClimb);

    // Cloud bank blooms across Phases 3-4
    if (pCloud > 0.02) {
      const cTop = lclKm + 1.0 + (topKm - (lclKm + 1.0)) * pCloud;
      frCloudPoly.setAttribute(
        'd',
        `M ${mapX(frontX - 1.2).toFixed(1)} ${frY(lclKm + 0.6).toFixed(1)} Q ${mapX(frontX - 5.2).toFixed(1)} ${frY(cTop).toFixed(1)} ${mapX(frontX - 9.5).toFixed(1)} ${frY(cTop * 0.85).toFixed(1)} L ${mapX(frontX - 8.5).toFixed(1)} ${frY(wedgeTopKm * 0.82).toFixed(1)} Z`
      );
      frCloudPoly.style.display = 'block';
      frCloudPoly.style.opacity = String(pCloud.toFixed(2));
    } else {
      frCloudPoly.style.display = 'none';
    }

    if (pRain > 0.02) {
      const rainCount = Math.max(3, Math.min(9, Math.round(precip / 2.8)));
      let rLines = '';
      const y0 = frY(lclKm + 1.2);
      const y1 = y0 + (frY(0.55) - y0) * pRain;
      for (let i = 0; i < rainCount; i += 1) {
        const rx = mapX(frontX - 0.6 - (i * 6.8) / Math.max(1, rainCount - 1));
        rLines += `<line x1="${rx.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${(rx - 5 * pRain).toFixed(1)}" y2="${y1.toFixed(1)}"/>`;
      }
      frRainGroup.innerHTML = rLines;
      frRainGroup.style.opacity = String(pRain.toFixed(2));
    } else {
      frRainGroup.innerHTML = '';
    }

    frColdLbl.textContent = `Soğuk ${Math.round(coldC)}°C`;
    frWarmLbl.textContent = `Sıcak ${Math.round(warmC)}°C`;

    if (activeMode === 'cephe') {
      const livePrecip = precip * pRain;
      setStats(
        ['Cephe ΔT', `${Math.round(deltaT)} °C`],
        ['Bulut Tabanı', `${Math.round(lclM)} m`],
        ['Cephe Yağışı', `${fmtTr(livePrecip, 1)} mm/sa`, livePrecip >= 10 ? '#1e5788' : '']
      );
      const stepNum = getPhaseIndex(p) + 1;
      setStatusPill(p >= 0.99 ? `${fmtTr(precip, 1)} mm/sa` : `Adım ${stepNum}/4`, 'status-cool');
      if (narrationEl) narrationEl.textContent = buildPhaseNarration('cephe', p, lastFront);
    }
  }

  function redrawConvective() {
    if (!lastConv) return;
    const { groundC, lclM, topM, updraft, precip, lightning } = lastConv;
    const p = progress;

    const pThermal = clamp(0.15 + 0.85 * smoothstep(0.0, 0.30, p), 0.15, 1);
    const pCumulus = smoothstep(0.24, 0.50, p);
    const pTower = smoothstep(0.45, 0.78, p);
    const pStorm = smoothstep(0.74, 1.0, p);

    const lclKm = clamp(lclM / 1000 + 0.8, 1.3, 3.6);
    const fullTopKm = clamp(topM / 1000, 3.8, 11.8);
    const curTopKm = lclKm + 1.2 * pCumulus + (fullTopKm - lclKm - 1.2) * pTower;
    const yLcl = cvY(lclKm);
    const yTop = cvY(curTopKm);
    const cx = mapX(0);

    cvLclLine.setAttribute('y1', yLcl.toFixed(1));
    cvLclLine.setAttribute('y2', yLcl.toFixed(1));
    cvLclLine.style.opacity = String((0.25 + 0.75 * pCumulus).toFixed(2));

    // Thermal arrows grow from ground up to LCL during Phase 1
    const arrowXs = [-4.2, -1.8, 1.8, 4.2];
    const y0 = cvY(0.95);
    const y1Full = Math.min(y0 - 10, yLcl + 4);
    const y1 = y0 + (y1Full - y0) * pThermal;
    cvThermalGroup.innerHTML = arrowXs
      .map((gx) => {
        const px = mapX(gx);
        return `<path d="M ${px.toFixed(1)} ${y0.toFixed(1)} Q ${(px + 4).toFixed(1)} ${((y0 + y1) * 0.5).toFixed(1)} ${px.toFixed(1)} ${y1.toFixed(1)} M ${(px - 3).toFixed(1)} ${(y1 + 4).toFixed(1)} L ${px.toFixed(1)} ${y1.toFixed(1)} L ${(px + 3).toFixed(1)} ${(y1 + 4).toFixed(1)}"/>`;
      })
      .join('');

    // Growing Cumulus -> Towering Cb Anvil
    if (pCumulus > 0.02) {
      const anvilSpan = clamp(18 * pCumulus + ((fullTopKm - 3) * 10 - 18) * pTower, 16, 92);
      const stemHalf = clamp((16 + updraft * 0.6) * (0.55 + 0.45 * pCumulus), 14, 36);
      cvAnvilPoly.setAttribute(
        'd',
        `M ${(cx - stemHalf).toFixed(1)} ${yLcl.toFixed(1)} C ${(cx - stemHalf - 10).toFixed(1)} ${((yLcl + yTop) * 0.52).toFixed(1)} ${(cx - anvilSpan).toFixed(1)} ${(yTop + 12 * pTower + 2).toFixed(1)} ${(cx - anvilSpan * 0.88).toFixed(1)} ${(yTop + 3).toFixed(1)} Q ${cx.toFixed(1)} ${(yTop - 3).toFixed(1)} ${(cx + anvilSpan * 1.05).toFixed(1)} ${(yTop + 3).toFixed(1)} C ${(cx + anvilSpan * 0.85).toFixed(1)} ${(yTop + 12 * pTower + 2).toFixed(1)} ${(cx + stemHalf + 10).toFixed(1)} ${((yLcl + yTop) * 0.55).toFixed(1)} ${(cx + stemHalf).toFixed(1)} ${yLcl.toFixed(1)} Z`
      );
      cvAnvilPoly.style.display = 'block';
      cvAnvilPoly.style.opacity = String(pCumulus.toFixed(2));
      cvTopLbl.setAttribute('y', Math.max(PAD.top + 9, yTop - 3).toFixed(1));
      cvTopLbl.textContent = pTower > 0.4 ? `Cb ${fmtTr(curTopKm, 1)} km` : 'Kümülüs';
      cvTopLbl.style.opacity = String(pCumulus.toFixed(2));
    } else {
      cvAnvilPoly.style.display = 'none';
      cvTopLbl.style.opacity = '0';
    }

    if (pStorm > 0.02) {
      const stemHalf = clamp(18 + updraft * 0.6, 20, 34);
      const rCount = Math.max(3, Math.min(8, Math.round(precip / 6)));
      const rBot = yLcl + 1 + (cvY(0.75) - yLcl - 1) * pStorm;
      let rLines = '';
      for (let i = 0; i < rCount; i += 1) {
        const rx = cx - stemHalf * 0.7 + (i * stemHalf * 1.4) / Math.max(1, rCount - 1);
        rLines += `<line x1="${rx.toFixed(1)}" y1="${(yLcl + 1).toFixed(1)}" x2="${rx.toFixed(1)}" y2="${rBot.toFixed(1)}"/>`;
      }
      cvRainGroup.innerHTML = rLines;
      cvRainGroup.style.opacity = String(pStorm.toFixed(2));
    } else {
      cvRainGroup.innerHTML = '';
    }

    if (lightning >= 45 && pStorm > 0.35) {
      const yMid = (yLcl + yTop) * 0.55;
      cvBolt.setAttribute('d', `M ${(cx + 2).toFixed(1)} ${(yMid - 10).toFixed(1)} L ${(cx - 4).toFixed(1)} ${yMid.toFixed(1)} L ${(cx + 2).toFixed(1)} ${(yMid + 1).toFixed(1)} L ${(cx - 3).toFixed(1)} ${(yMid + 11).toFixed(1)}`);
      cvBolt.style.display = 'block';
    } else {
      cvBolt.style.display = 'none';
    }

    const heatT = clamp(((groundC - 18) / 24) * (0.4 + 0.6 * pThermal), 0, 1);
    cvGround.setAttribute('fill', heatT > 0.55 ? '#c88d4b' : '#b79e65');

    if (activeMode === 'yukselim') {
      const livePrecip = precip * pStorm;
      const liveUpdraft = updraft * pThermal;
      setStats(
        ['Cb Zirvesi', pCumulus > 0.05 ? `${fmtTr(curTopKm, 1)} km` : '—'],
        ['Yükselim', `${fmtTr(liveUpdraft, 0)} m/s`, liveUpdraft >= 16 ? '#c85a17' : ''],
        ['Kırkikindi', `${fmtTr(livePrecip, 0)} mm/sa`, livePrecip >= 25 ? '#1e5788' : '']
      );
      const stepNum = getPhaseIndex(p) + 1;
      setStatusPill(
        p >= 0.99 ? `${Math.round(precip)} mm/sa Cb` : `Adım ${stepNum}/4`,
        p >= 0.75 && precip >= 25 ? 'status-warn' : 'status-cool'
      );
      if (narrationEl) narrationEl.textContent = buildPhaseNarration('yukselim', p, lastConv);
    }
  }

  function updateOrographic(raw) {
    lastOro = {
      H_m: Number(raw?.mountain_height_m ?? raw?.mountainHeightM ?? 2400),
      lclM: Number(raw?.z_lcl_m ?? raw?.zLclM ?? 375),
      tCrest: Number(raw?.t_crest_c ?? raw?.tCrestC ?? 2.1),
      tValley: Number(raw?.t_valley_c ?? raw?.tValleyC ?? 23.9),
      fohnDelta: Number(raw?.fohn_delta_c ?? raw?.fohnDeltaC ?? 10.1),
      snowMelt: Number(raw?.snow_melt_pct ?? raw?.snowMeltPct ?? 90),
      hasCloud: Boolean(raw?.has_cloud ?? raw?.hasCloud ?? true),
      precip: Number(raw?.precip_mm_hr ?? raw?.precipMmHr ?? raw?.precipRateMmH ?? 28),
    };
    redrawOrographic();
  }

  function updateFrontal(raw) {
    const coldC = Number(raw?.cold_c ?? raw?.coldTempC ?? 4);
    const warmC = Number(raw?.warm_c ?? raw?.warmTempC ?? 22);
    lastFront = {
      coldC,
      warmC,
      deltaT: Number(raw?.delta_t_c ?? raw?.deltaTC ?? Math.max(0, warmC - coldC)),
      lclM: Number(raw?.z_lcl_m ?? raw?.zLclM ?? 450),
      topM: Number(raw?.cloud_top_m ?? raw?.cloudTopM ?? 6400),
      precip: Number(raw?.precip_mm_hr ?? raw?.precipMmHr ?? raw?.precipRateMmH ?? 16.6),
      frontX: Number(raw?.front_x ?? raw?.frontX ?? bounds.xFrontSurface ?? 0.4),
    };
    redrawFrontal();
  }

  function updateConvective(raw) {
    lastConv = {
      groundC: Number(raw?.ground_c ?? raw?.groundTempC ?? 34),
      lclM: Number(raw?.z_lcl_m ?? raw?.zLclM ?? 650),
      topM: Number(raw?.cloud_top_m ?? raw?.cloudTopM ?? 10600),
      updraft: Number(raw?.updraft_ms ?? raw?.updraftMs ?? 20),
      precip: Number(raw?.precip_mm_hr ?? raw?.precipMmHr ?? raw?.precipRateMmH ?? 35),
      lightning: Number(raw?.lightning_pct ?? raw?.lightningPct ?? 85),
    };
    redrawConvective();
  }

  function updateProbe(probeData) {
    if (!probeData) return;
    const x = Number(probeData.probeX ?? probeData.x ?? probeX);
    probeX = clamp(x, -10.5, 10.5);
    const px = mapX(probeX);

    const zM = Number(probeData.zProbeM ?? probeData.z_probe_m ?? probeData.zTerrainM ?? 800);
    const tempC = Number(probeData.tempC ?? probeData.temp_c ?? 12);
    const rhPct = Number(probeData.rhPct ?? probeData.rh_pct ?? 75);
    const precipRaw = String(probeData.precipType ?? probeData.precip_type ?? 'Yağışsız');
    const precipTr = precipRaw.includes('Yağmur Gölgesi') ? 'Yağışsız (Gölge)' : precipRaw;
    const zoneRaw = String(probeData.zoneLabelTr ?? probeData.zone_label_tr ?? 'Atmosfer');
    const zoneTr = zoneRaw.replace(' (Sıcak & Kuru İç Vadi)', '').replace(' (Nemli Deniz Üstü)', '');

    oroProbeLine.setAttribute('x1', px.toFixed(1));
    oroProbeLine.setAttribute('x2', px.toFixed(1));
    oroProbeDot.setAttribute('cx', px.toFixed(1));
    oroProbeDot.setAttribute('cy', oroY(zM).toFixed(1));

    frProbeLine.setAttribute('x1', px.toFixed(1));
    frProbeLine.setAttribute('x2', px.toFixed(1));
    frProbeDot.setAttribute('cx', px.toFixed(1));
    frProbeDot.setAttribute('cy', frY(clamp(zM / 1000, 0.5, 7.5)).toFixed(1));

    cvProbeLine.setAttribute('x1', px.toFixed(1));
    cvProbeLine.setAttribute('x2', px.toFixed(1));
    cvProbeDot.setAttribute('cx', px.toFixed(1));
    cvProbeDot.setAttribute('cy', cvY(clamp(zM / 1000, 0.8, 10.5)).toFixed(1));

    if (probeEls.zone) probeEls.zone.textContent = zoneTr;
    if (probeEls.alt) probeEls.alt.textContent = `${Math.round(zM)} m`;
    if (probeEls.temp) {
      probeEls.temp.textContent = `${fmtTr(tempC, 1)} °C`;
      probeEls.temp.style.color = tempC >= 20 ? '#c85a17' : tempC <= 4 ? '#1e5788' : '';
    }
    if (probeEls.rh) {
      probeEls.rh.textContent = `%${Math.round(rhPct)}`;
      probeEls.rh.style.color = rhPct >= 95 ? '#1e5788' : rhPct <= 35 ? '#c85a17' : '';
    }
    if (probeEls.precip) probeEls.precip.textContent = precipTr;
  }

  function setProgress(nextP) {
    progress = clamp(Number(nextP) || 0, 0, 1);
    if (activeMode === 'orografik') redrawOrographic();
    else if (activeMode === 'cephe') redrawFrontal();
    else redrawConvective();
  }

  function renderDiagram(state, nextP) {
    if (state) {
      if (activeMode === 'orografik') updateOrographic(state);
      else if (activeMode === 'cephe') updateFrontal(state);
      else updateConvective(state);
    }
    if (Number.isFinite(nextP)) setProgress(nextP);
  }

  function setMode(mode) {
    activeMode = mode === 'cephe' || mode === 'yukselim' ? mode : 'orografik';
    oroSvg.style.display = activeMode === 'orografik' ? 'block' : 'none';
    frontSvg.style.display = activeMode === 'cephe' ? 'block' : 'none';
    convSvg.style.display = activeMode === 'yukselim' ? 'block' : 'none';

    if (headerEls.badge) {
      headerEls.badge.textContent =
        activeMode === 'orografik' ? 'ADYABATİK' : activeMode === 'cephe' ? 'CEPHE' : 'YÜKSELİM';
    }
    if (headerEls.heading) {
      headerEls.heading.textContent =
        activeMode === 'orografik' ? 'Yamaç & Föhn' : activeMode === 'cephe' ? 'Cephe Kesiti' : 'Kırkikindi (Cb)';
    }

    if (activeMode === 'orografik') redrawOrographic();
    else if (activeMode === 'cephe') redrawFrontal();
    else redrawConvective();
  }

  updateOrographic(meta?.orographic?.defaultPhysics || {});
  updateFrontal(meta?.frontal?.defaultPhysics || {});
  updateConvective(meta?.convective?.defaultPhysics || {});
  setMode('orografik');

  return {
    setMode,
    setProgress,
    renderDiagram,
    updateOrographic,
    updateFrontal,
    updateConvective,
    updateProbe,
  };
}
