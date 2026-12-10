/**
 * cross_section_2d.js — Live Synchronized High-DPI SVG A–A' Geological Cross-Section
 * and Continuous Tabular Geomorphic Telemetry Panel.
 *
 * Consumes `sim_meta.json`'s exact `crossSectionAA`, `bounds`, and `telemetry` arrays,
 * interpolating smoothly at 60 FPS with zero DOM churn as `u` scrubs [0..1].
 */

const SVG_NS = 'http://www.w3.org/2000/svg';

// SVG logical coordinate box (crisp at 1x, 2x, 4K smartboards)
const VB_W = 340;
const VB_H = 156;
const PLOT_L = 44;
const PLOT_R = 326;
const PLOT_T = 10;
const PLOT_B = 130;
const PLOT_W = PLOT_R - PLOT_L;
const PLOT_H = PLOT_B - PLOT_T;

// Elevation domain in meters (-125 m .. 365 m; ticks spanning -100 m .. 350 m)
// Keeps Stage-1 rims (~265 m) well below top and Stage-4 bedrock (~-94 m) visibly seated
const ELEV_MIN_M = -125;
const ELEV_MAX_M = 365;
const ELEV_TICKS_M = [-100, 0, 100, 200, 300, 350];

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

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function formatTrNumber(val, decimals = 2) {
  return Number(val).toLocaleString('tr-TR', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function mapYToSvgX(yVal, yMin, yMax) {
  const t = clamp((yVal - yMin) / Math.max(1e-6, yMax - yMin), 0, 1);
  return PLOT_L + t * PLOT_W;
}

function mapMetersToSvgY(meters) {
  const t = clamp((meters - ELEV_MIN_M) / (ELEV_MAX_M - ELEV_MIN_M), 0, 1);
  return PLOT_B - t * PLOT_H;
}

/**
 * Normalize `meta.crossSectionAA` + `meta.bounds` + `meta.telemetry`.
 */
function parseSimulationSeries(meta) {
  const bounds = meta?.bounds ?? {};
  const yMin = Number(bounds.yMin ?? -7.0);
  const yMax = Number(bounds.yMax ?? 7.0);
  const metersPerBU = Number(bounds.metersPerBU ?? 100.0);

  const cs = meta?.crossSectionAA;
  if (!cs || !Array.isArray(cs.ys) || !Array.isArray(cs.steps) || cs.steps.length === 0) {
    throw new Error("sim_meta.json içinde 'crossSectionAA' verisi bulunamadı.");
  }

  const ys = Float32Array.from(cs.ys);
  const nSamples = ys.length;
  const numSteps = cs.steps.length;

  const svgXs = new Float32Array(nSamples);
  for (let i = 0; i < nSamples; i++) {
    svgXs[i] = mapYToSvgX(ys[i], yMin, yMax);
  }

  const steps = cs.steps.map((s) => ({
    zTerrain: Float32Array.from(s.zTerrain),
    zBedrock: Float32Array.from(s.zBedrock),
    zWater: Number(s.zWater),
    zOxbowWater: Number(s.zOxbowWater),
    oxbowAlpha: Number(s.oxbowAlpha ?? 0),
    wetBasins: Array.isArray(s.wetBasins) ? s.wetBasins : [],
  }));

  const telemetry = (meta?.telemetry ?? []).map((t) => ({
    u: Number(t.u),
    stage: Number(t.stage),
    stageName: String(t.stage_name_tr ?? ''),
    sinuosity: Number(t.sinuosity ?? 1.04),
    activeSinuosity: Number(t.active_sinuosity ?? t.sinuosity ?? 1.04),
    valleyWidthM: Number(t.valley_width_m ?? 80),
    slopePct: Number(t.channel_slope_pct ?? 7.0),
    incisionDepthM: Number(t.incision_depth_m ?? 240),
    alluvialThicknessM: Number(t.alluvial_thickness_m ?? 8),
    dominantProcess: String(t.dominant_process_tr ?? 'Derine Aşındırma'),
    oxbowAlpha: Number(t.oxbow_alpha ?? 0),
    oxbowActive: Boolean(t.oxbow_active),
  }));

  return { yMin, yMax, metersPerBU, ys, svgXs, nSamples, numSteps, steps, telemetry };
}

export function createCrossSection2D({ mountEl, telemetryEls, oxbowLegendEl, meta }) {
  const series = parseSimulationSeries(meta);
  const n = series.nSamples;

  // Build crisp SVG DOM structure once
  const svg = svgEl('svg', {
    viewBox: `0 0 ${VB_W} ${VB_H}`,
    role: 'img',
    'aria-labelledby': 'cs-svg-title cs-svg-desc',
  });

  const titleNode = svgEl('title', { id: 'cs-svg-title' });
  titleNode.textContent = "A–A' Vadi Enine Kesiti";
  const descNode = svgEl('desc', { id: 'cs-svg-desc' });
  descNode.textContent =
    'Ana kaya, kalınlaşan alüvyon dolgusu, aktif akarsu kanalı ve ileri gelişim aşamasında ayrılan menderes gölünü gösteren canlı jeolojik enine kesit.';
  svg.append(titleNode, descNode);

  const defs = svgEl('defs');

  // Plot clip region
  const clip = svgEl('clipPath', { id: 'cs-plot-clip' });
  clip.append(svgEl('rect', { x: PLOT_L, y: PLOT_T, width: PLOT_W, height: PLOT_H }));
  defs.append(clip);

  // Sedimentary bedrock strata pattern
  const bedrockPat = svgEl('pattern', {
    id: 'cs-bedrock-pat',
    width: 26,
    height: 10,
    patternUnits: 'userSpaceOnUse',
  });
  bedrockPat.append(svgEl('rect', { width: 26, height: 10, fill: '#575048' }));
  bedrockPat.append(svgEl('path', { d: 'M0 3.2h26', stroke: '#6A6258', 'stroke-width': 0.85 }));
  bedrockPat.append(svgEl('path', { d: 'M0 7.8h26', stroke: '#443E38', 'stroke-width': 0.85 }));
  bedrockPat.append(
    svgEl('path', {
      d: 'M7 0v3.2M19 3.2v4.6M12 7.8V10',
      stroke: '#3E3934',
      'stroke-width': 0.6,
      opacity: 0.65,
    })
  );
  defs.append(bedrockPat);

  // Stippled alluvial sand & gravel valley-fill pattern
  const alluvPat = svgEl('pattern', {
    id: 'cs-alluv-pat',
    width: 14,
    height: 11,
    patternUnits: 'userSpaceOnUse',
  });
  alluvPat.append(svgEl('rect', { width: 14, height: 11, fill: '#CEB686' }));
  alluvPat.append(svgEl('circle', { cx: 2.8, cy: 2.8, r: 0.85, fill: '#9C8153', opacity: 0.72 }));
  alluvPat.append(svgEl('circle', { cx: 9.5, cy: 4.5, r: 0.7, fill: '#E8D6B0', opacity: 0.9 }));
  alluvPat.append(svgEl('circle', { cx: 5.8, cy: 8.6, r: 0.9, fill: '#A58958', opacity: 0.68 }));
  alluvPat.append(svgEl('circle', { cx: 12.1, cy: 9.2, r: 0.65, fill: '#8B7045', opacity: 0.55 }));
  defs.append(alluvPat);

  // Active river water gradient
  const waterGrad = svgEl('linearGradient', { id: 'cs-water-grad', x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
  waterGrad.append(svgEl('stop', { offset: '0%', 'stop-color': '#2B9CB6' }));
  waterGrad.append(svgEl('stop', { offset: '100%', 'stop-color': '#115A72' }));
  defs.append(waterGrad);

  // Stage-4 detached oxbow lake water gradient
  const oxbowGrad = svgEl('linearGradient', { id: 'cs-oxbow-grad', x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
  oxbowGrad.append(svgEl('stop', { offset: '0%', 'stop-color': '#2E8F93' }));
  oxbowGrad.append(svgEl('stop', { offset: '100%', 'stop-color': '#175A60' }));
  defs.append(oxbowGrad);

  svg.append(defs);

  // Clean topographic paper backing
  svg.append(svgEl('rect', { x: PLOT_L, y: PLOT_T, width: PLOT_W, height: PLOT_H, fill: '#F3F6FA' }));

  // Elevation gridlines & left ticks (-100 m .. 300 m)
  const gridGroup = svgEl('g', { class: 'cs-grid' });
  for (const elevM of ELEV_TICKS_M) {
    const sy = mapMetersToSvgY(elevM);
    const isZero = elevM === 0;
    gridGroup.append(
      svgEl('line', {
        x1: PLOT_L,
        x2: PLOT_R,
        y1: sy.toFixed(1),
        y2: sy.toFixed(1),
        stroke: isZero ? '#94A3B8' : '#D5DEE8',
        'stroke-width': isZero ? 1 : 0.75,
        'stroke-dasharray': isZero ? 'none' : '2.5 2.5',
      })
    );
    gridGroup.append(
      svgEl('line', {
        x1: PLOT_L - 4,
        x2: PLOT_L,
        y1: sy.toFixed(1),
        y2: sy.toFixed(1),
        stroke: '#64748B',
        'stroke-width': 0.9,
      })
    );
    const lbl = svgEl('text', {
      x: PLOT_L - 6,
      y: (sy + 3).toFixed(1),
      'text-anchor': 'end',
      fill: '#475569',
      'font-size': '8.8',
      'font-family': 'Cascadia Mono, Consolas, monospace',
      'font-weight': isZero ? '700' : '500',
    });
    lbl.textContent = `${elevM} m`;
    gridGroup.append(lbl);
  }
  svg.append(gridGroup);

  // Clipped Geological Strata & Water Paths
  const layersGroup = svgEl('g', { 'clip-path': 'url(#cs-plot-clip)' });
  const bedrockPath = svgEl('path', { fill: 'url(#cs-bedrock-pat)' });
  const alluviumPath = svgEl('path', { fill: 'url(#cs-alluv-pat)' });
  const unconformityPath = svgEl('path', {
    fill: 'none',
    stroke: '#7A633E',
    'stroke-width': 0.9,
    'stroke-dasharray': '3 2',
    opacity: 0.78,
  });
  const activeWaterPath = svgEl('path', { fill: 'url(#cs-water-grad)' });
  const activeWaterTopLine = svgEl('path', { fill: 'none', stroke: '#7CE0F4', 'stroke-width': 1.3 });
  const oxbowWaterPath = svgEl('path', { fill: 'url(#cs-oxbow-grad)' });
  const oxbowWaterTopLine = svgEl('path', { fill: 'none', stroke: '#84E3DB', 'stroke-width': 1.25 });
  const surfaceStrokePath = svgEl('path', {
    fill: 'none',
    stroke: '#1E293B',
    'stroke-width': 1.8,
    'stroke-linejoin': 'round',
    'stroke-linecap': 'round',
  });

  layersGroup.append(
    bedrockPath,
    alluviumPath,
    unconformityPath,
    activeWaterPath,
    activeWaterTopLine,
    oxbowWaterPath,
    oxbowWaterTopLine,
    surfaceStrokePath
  );
  svg.append(layersGroup);

  // Crisp Plot Frame
  svg.append(
    svgEl('rect', {
      x: PLOT_L,
      y: PLOT_T,
      width: PLOT_W,
      height: PLOT_H,
      fill: 'none',
      stroke: '#94A3B8',
      'stroke-width': 1,
    })
  );

  // Inline Stage-4 Oxbow Lake Callout Pill
  const oxbowCallout = svgEl('g', { opacity: '0' });
  oxbowCallout.append(
    svgEl('rect', {
      x: 0,
      y: 0,
      width: 68,
      height: 15,
      rx: 7.5,
      fill: '#175A60',
    })
  );
  const oxbowText = svgEl('text', {
    x: 34,
    y: 10.5,
    'text-anchor': 'middle',
    fill: '#F8FAFC',
    'font-size': '8.2',
    'font-weight': '700',
  });
  oxbowText.textContent = 'Menderes Gölü';
  oxbowCallout.append(oxbowText);
  svg.append(oxbowCallout);

  // Crimson A and A' Endpoint Badges
  const buildEndBadge = (cx, text) => {
    const g = svgEl('g');
    g.append(
      svgEl('rect', {
        x: cx - 10,
        y: PLOT_B + 5,
        width: 20,
        height: 16,
        rx: 5,
        fill: '#C92A2A',
      })
    );
    const t = svgEl('text', {
      x: cx,
      y: PLOT_B + 16,
      'text-anchor': 'middle',
      fill: '#FFFFFF',
      'font-size': '10',
      'font-weight': '700',
    });
    t.textContent = text;
    g.append(t);
    return g;
  };
  svg.append(buildEndBadge(PLOT_L + 10, 'A'));
  svg.append(buildEndBadge(PLOT_R - 10, "A'"));

  const axisCaption = svgEl('text', {
    x: (PLOT_L + PLOT_R) * 0.5,
    y: PLOT_B + 16,
    'text-anchor': 'middle',
    fill: '#64748B',
    'font-size': '9',
    'font-weight': '600',
  });
  axisCaption.textContent = 'Vadi Enine Profili (1400 m)';
  svg.append(axisCaption);

  mountEl.innerHTML = '';
  mountEl.append(svg);

  // Reusable scratch buffers
  const curZTm = new Float32Array(n);
  const curZBm = new Float32Array(n);
  const svgYT = new Float32Array(n);
  const svgYB = new Float32Array(n);

  /**
   * Trace water fill & crisp flat top shoreline across contiguous wet sub-spans,
   * linearly interpolating exact shoreline bank crossings so water kisses both banks cleanly.
   */
  function traceWaterRuns(zWaterM, predicateIdx) {
    let fillD = '';
    let topD = '';
    const surfSvgY = mapMetersToSvgY(zWaterM);
    let sumX = 0;
    let countX = 0;

    let i = 0;
    while (i < n) {
      if (!predicateIdx(i)) {
        i += 1;
        continue;
      }
      const start = i;
      while (i < n && predicateIdx(i)) i += 1;
      const end = i - 1;
      if (end < start) continue;

      // Interpolate left shoreline bank crossing
      let xLeft = series.svgXs[start];
      if (start > 0 && curZTm[start - 1] > zWaterM && curZTm[start] <= zWaterM) {
        const denom = curZTm[start - 1] - curZTm[start];
        const alpha = denom > 1e-4 ? (curZTm[start - 1] - zWaterM) / denom : 1;
        xLeft = lerp(series.svgXs[start - 1], series.svgXs[start], clamp(alpha, 0, 1));
      }

      // Interpolate right shoreline bank crossing
      let xRight = series.svgXs[end];
      if (end < n - 1 && curZTm[end + 1] > zWaterM && curZTm[end] <= zWaterM) {
        const denom = curZTm[end + 1] - curZTm[end];
        const alpha = denom > 1e-4 ? (curZTm[end + 1] - zWaterM) / denom : 1;
        xRight = lerp(series.svgXs[end + 1], series.svgXs[end], clamp(alpha, 0, 1));
      }

      if (xRight - xLeft < 1.2) continue;

      topD += `M${xLeft.toFixed(1)} ${surfSvgY.toFixed(1)}L${xRight.toFixed(1)} ${surfSvgY.toFixed(1)}`;
      fillD += `M${xLeft.toFixed(1)} ${surfSvgY.toFixed(1)}L${xRight.toFixed(1)} ${surfSvgY.toFixed(1)}`;
      for (let j = end; j >= start; j--) {
        fillD += `L${series.svgXs[j].toFixed(1)} ${svgYT[j].toFixed(1)}`;
      }
      fillD += 'Z';

      sumX += 0.5 * (xLeft + xRight);
      countX += 1;
    }

    return {
      fillD,
      topD,
      centerX: countX > 0 ? sumX / countX : null,
      surfSvgY,
    };
  }

  function update(uRaw) {
    const u = clamp(Number(uRaw) || 0, 0, 1);
    const pos = u * (series.numSteps - 1);
    const k0 = Math.floor(pos);
    const k1 = Math.min(k0 + 1, series.numSteps - 1);
    const frac = pos - k0;

    const s0 = series.steps[k0];
    const s1 = series.steps[k1];
    const mScale = series.metersPerBU;

    for (let i = 0; i < n; i++) {
      const ztM = lerp(s0.zTerrain[i], s1.zTerrain[i], frac) * mScale;
      const zbM = lerp(s0.zBedrock[i], s1.zBedrock[i], frac) * mScale;
      curZTm[i] = ztM;
      curZBm[i] = Math.min(zbM, ztM - 1.5);
      svgYT[i] = mapMetersToSvgY(curZTm[i]);
      svgYB[i] = mapMetersToSvgY(curZBm[i]);
    }

    // 1. Stratified Bedrock polygon
    let bedD = `M${series.svgXs[0].toFixed(1)} ${PLOT_B}`;
    for (let i = 0; i < n; i++) {
      bedD += `L${series.svgXs[i].toFixed(1)} ${svgYB[i].toFixed(1)}`;
    }
    bedD += `L${series.svgXs[n - 1].toFixed(1)} ${PLOT_B}Z`;
    bedrockPath.setAttribute('d', bedD);

    // 2. Alluvial Valley-Fill polygon + Surface contour + Unconformity contact
    let alluvD = `M${series.svgXs[0].toFixed(1)} ${svgYT[0].toFixed(1)}`;
    let surfD = `M${series.svgXs[0].toFixed(1)} ${svgYT[0].toFixed(1)}`;
    let unconfD = `M${series.svgXs[0].toFixed(1)} ${svgYB[0].toFixed(1)}`;
    let maxAlluvM = 0;

    for (let i = 1; i < n; i++) {
      const xStr = series.svgXs[i].toFixed(1);
      alluvD += `L${xStr} ${svgYT[i].toFixed(1)}`;
      surfD += `L${xStr} ${svgYT[i].toFixed(1)}`;
      unconfD += `L${xStr} ${svgYB[i].toFixed(1)}`;
      const thick = curZTm[i] - curZBm[i];
      if (thick > maxAlluvM) maxAlluvM = thick;
    }
    for (let i = n - 1; i >= 0; i--) {
      alluvD += `L${series.svgXs[i].toFixed(1)} ${svgYB[i].toFixed(1)}`;
    }
    alluvD += 'Z';

    alluviumPath.setAttribute('d', alluvD);
    surfaceStrokePath.setAttribute('d', surfD);
    unconformityPath.setAttribute('d', maxAlluvM > 9 ? unconfD : '');

    // 3. Active River Water & Stage-4 Detached Oxbow Lake
    const zWaterM = lerp(s0.zWater, s1.zWater, frac) * mScale;
    const zOxbowM = lerp(s0.zOxbowWater, s1.zOxbowWater, frac) * mScale;
    const oxAlpha = lerp(s0.oxbowAlpha, s1.oxbowAlpha, frac);
    const oxActive = oxAlpha > 0.25;

    // On X = 0.80, once cutoff detaches the northern gooseneck loop (oxAlpha > 0.25),
    // the +Y (> 1.5 BU) basin is exclusively Menderes Gölü while the <= 1.5 BU side is the active river.
    const isOxbowSample = (idx) => oxActive && series.ys[idx] > 1.5 && curZTm[idx] < zOxbowM - 0.3;
    const isActiveSample = (idx) => (!oxActive || series.ys[idx] <= 1.5) && curZTm[idx] < zWaterM - 0.3;

    const activeRes = traceWaterRuns(zWaterM, isActiveSample);
    activeWaterPath.setAttribute('d', activeRes.fillD);
    activeWaterTopLine.setAttribute('d', activeRes.topD);

    if (oxActive) {
      const oxRes = traceWaterRuns(zOxbowM, isOxbowSample);
      oxbowWaterPath.setAttribute('d', oxRes.fillD);
      oxbowWaterTopLine.setAttribute('d', oxRes.topD);

      const labelOpacity = clamp((oxAlpha - 0.3) / 0.55, 0, 1);
      if (oxRes.centerX !== null && labelOpacity > 0.1) {
        const bx = clamp(oxRes.centerX - 34, PLOT_L + 4, PLOT_R - 72);
        const by = clamp(oxRes.surfSvgY - 22, PLOT_T + 4, PLOT_B - 20);
        oxbowCallout.setAttribute('transform', `translate(${bx.toFixed(1)}, ${by.toFixed(1)})`);
        oxbowCallout.setAttribute('opacity', labelOpacity.toFixed(2));
        if (oxbowLegendEl) oxbowLegendEl.hidden = false;
      } else {
        oxbowCallout.setAttribute('opacity', '0');
        if (oxbowLegendEl) oxbowLegendEl.hidden = true;
      }
    } else {
      oxbowWaterPath.setAttribute('d', '');
      oxbowWaterTopLine.setAttribute('d', '');
      oxbowCallout.setAttribute('opacity', '0');
      if (oxbowLegendEl) oxbowLegendEl.hidden = true;
    }

    // 4. Live Tabular Telemetry Strip
    const t0 = series.telemetry[k0];
    const t1 = series.telemetry[k1];
    if (t0 && t1) {
      const sinuosity = lerp(t0.sinuosity, t1.sinuosity, frac);
      const widthM = Math.round(lerp(t0.valleyWidthM, t1.valleyWidthM, frac));
      const slopePct = lerp(t0.slopePct, t1.slopePct, frac);
      const proc = frac < 0.5 ? t0.dominantProcess : t1.dominantProcess;

      if (telemetryEls.sinuosity) telemetryEls.sinuosity.textContent = formatTrNumber(sinuosity, 2);
      if (telemetryEls.valleyWidth) telemetryEls.valleyWidth.textContent = `${widthM} m`;
      if (telemetryEls.slope) telemetryEls.slope.textContent = `%${formatTrNumber(slopePct, 1)}`;
      if (telemetryEls.process) telemetryEls.process.textContent = proc;

      return { sinuosity, valleyWidthM: widthM, slopePct, dominantProcess: proc };
    }
    return null;
  }

  return { update };
}
