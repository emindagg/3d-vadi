/**
 * app.js — Minimalist 3-Regime Application Controller with Step-by-Step Formation Playback
 * for Yamaç–Cephe–Yükselim Yağışı & Föhn Rüzgârı 3B Tüneli (COĞ.9.3.2).
 *   - Default p = 0.0 clear-sky opening; pressing Oynat (Space) builds the entire storm 0% -> 100%
 *   - 4 clickable mode-specific formation steps + 0.5×/1×/2× speed + Rewind + 0..100% scrubber
 *   - Expandable Değişkenler drawer above bottom timeline (closed by default -> >=82% open viewport!)
 *   - Synchronized 3D probe parcel glide + progressive 2D SVG cross-sections + COĞ.9.3.2 Görevler (0/4 -> 4/4)
 */

import { createMeteoTunnelScene } from './scene3d.js';
import { createDiagrams2D, getPhaseIndex } from './diagrams_2d.js';
import { createProgressionController, resolveHotspotInfo } from './progression.js';

const CAMERA_PRESETS = {
  orografik: [
    { id: 'isometric', label: '3/4 Genel Bakış' },
    { id: 'windward_rain', label: 'Yamaç Yağışı' },
    { id: 'fohn_leeward', label: 'Föhn & Kar Erimesi' },
    { id: 'profile_side', label: 'Kesit Cephesi' },
    { id: 'top_overview', label: 'Kuşbakışı' },
  ],
  cephe: [
    { id: 'isometric', label: '3/4 Cephe Görünümü' },
    { id: 'front_wedge', label: 'Soğuk Kama Yakın' },
    { id: 'profile_side', label: 'Cephe Kesiti' },
    { id: 'top_overview', label: 'Kuşbakışı' },
  ],
  yukselim: [
    { id: 'isometric', label: '3/4 Kırkikindi' },
    { id: 'cb_anvil', label: 'Cb Örs Bulutu' },
    { id: 'thermal_base', label: 'Termik Zemin' },
    { id: 'top_overview', label: 'Kuşbakışı' },
  ],
};

const MODE_STEP_LABELS = {
  orografik: ['1. Nemli Akış', '2. LCL & Bulut', '3. Yamaç Yağışı', '4. Föhn & Erime'],
  cephe: ['1. Yaklaşma', '2. Cephe & Tırmanma', '3. Bulut Kuşağı', '4. Cephe Yağışı'],
  yukselim: ['1. Zemin Isınması', '2. Kümülüs (LCL)', '3. Cb Örs Kulesi', '4. Kırkikindi'],
};

const STEP_TARGET_PROGRESS = [0.14, 0.42, 0.68, 1.0];
const BASE_PLAY_DURATION_SEC = 10.0;

const PIN_COLORS = {
  deniz_nem: '#0284c7',
  yamac_lcl: '#2563eb',
  orografik_bulut: '#475569',
  fohn_yamac: '#dc4c18',
  kar_erimesi: '#0f766e',
  yagmur_golgesi: '#b45309',
  soguk_kama: '#1d5fa8',
  sicak_akis: '#d97706',
  cephe_hatti: '#c8332b',
  cephe_bulutu: '#475569',
  isinan_zemin: '#c85a17',
  termik_yukselim: '#ea580c',
  cb_ors_bulutu: '#334155',
  kirkikindi_yagisi: '#1e6fa8',
  hava_probu: '#0f766e',
};

function fmtTr(val, digits = 1) {
  return Number(val).toFixed(digits).replace('.', ',');
}

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function syncRangeVisual(el) {
  if (!el) return;
  el.style.setProperty('--control-value', String(el.value));
  el.style.setProperty('--attr-min', String(el.min !== '' ? el.min : 0));
  el.style.setProperty('--attr-max', String(el.max !== '' ? el.max : 100));
}

function computeAutoProbeX(mode, p) {
  const t = clamp(p, 0, 1);
  if (mode === 'orografik') {
    // Sea (-9.0) -> windward LCL (-3.2) -> cloud/rain (-1.4) -> crest (+0.4) -> leeward Föhn valley (+7.8)
    if (t <= 0.25) return -9.0 + (t / 0.25) * 5.8;
    if (t <= 0.5) return -3.2 + ((t - 0.25) / 0.25) * 1.8;
    if (t <= 0.75) return -1.4 + ((t - 0.5) / 0.25) * 2.0;
    return 0.6 + ((t - 0.75) / 0.25) * 7.2;
  }
  if (mode === 'cephe') {
    // Warm sector (+7.2) -> Front (+0.4) -> Frontal cloud/rain zone (-2.6)
    if (t <= 0.5) return 7.2 - (t / 0.5) * 6.8;
    return 0.4 - ((t - 0.5) / 0.5) * 3.0;
  }
  // Convective: Heated steppe (+5.0) -> Storm center (0.0)
  return 5.0 * (1 - clamp(t / 0.68, 0, 1));
}

function setupRovingToolbar(toolbarEl) {
  if (!toolbarEl || 'focusGroup' in HTMLElement.prototype) return;

  const getItems = () => Array.from(toolbarEl.querySelectorAll('button:not([disabled])'));
  const items = getItems();
  if (!items.length) return;
  items.forEach((b, i) => {
    b.tabIndex = i === 0 ? 0 : -1;
  });

  if (toolbarEl.dataset.rovingBound === 'true') return;
  toolbarEl.dataset.rovingBound = 'true';

  toolbarEl.addEventListener('keydown', (event) => {
    const btns = getItems();
    const idx = btns.indexOf(document.activeElement);
    if (idx < 0) return;

    let nextIdx = -1;
    if (event.key === 'ArrowDown' || event.key === 'ArrowRight') nextIdx = (idx + 1) % btns.length;
    else if (event.key === 'ArrowUp' || event.key === 'ArrowLeft') nextIdx = (idx - 1 + btns.length) % btns.length;
    else if (event.key === 'Home') nextIdx = 0;
    else if (event.key === 'End') nextIdx = btns.length - 1;

    if (nextIdx >= 0) {
      event.preventDefault();
      btns.forEach((b, i) => {
        b.tabIndex = i === nextIdx ? 0 : -1;
      });
      btns[nextIdx].focus();
    }
  });
}

async function loadSimulationAssets(onProgress) {
  onProgress?.(20, 'Simülasyon metaverisi (sim_meta.json) okunuyor…');
  const metaResp = await fetch('./data/sim_meta.json', { cache: 'no-cache' });
  if (!metaResp.ok) throw new Error(`sim_meta.json yüklenemedi (HTTP ${metaResp.status}).`);
  const meta = await metaResp.json();

  const binFile = meta.binaryFile || 'sim_data.vdem';
  onProgress?.(48, `3B arazi ve rüzgâr tüneli paketi (${binFile}) yükleniyor…`);
  const binResp = await fetch(`./data/${binFile}`, { cache: 'no-cache' });
  if (!binResp.ok || binResp.status === 204) throw new Error(`${binFile} okunamadı (HTTP ${binResp.status}).`);
  const buffer = await binResp.arrayBuffer();
  if (!buffer || buffer.byteLength === 0) throw new Error(`${binFile} boş döndü (0 bayt).`);

  onProgress?.(80, '3B WebGL bulut, yağış ve Föhn rüzgârı motoru başlatılıyor…');
  return { meta, buffer };
}

async function initApp() {
  const dom = {
    appShell: document.getElementById('app-shell'),
    viewportStage: document.getElementById('viewport-stage'),
    webglContainer: document.getElementById('webgl-container'),
    loadingOverlay: document.getElementById('loading-overlay'),
    loadingBarFill: document.getElementById('loading-bar-fill'),
    loadingStatus: document.getElementById('loading-status'),
    errorOverlay: document.getElementById('error-overlay'),
    errorMessage: document.getElementById('error-message'),
    btnRetryLoad: document.getElementById('btn-retry-load'),
    hotspotLayer: document.getElementById('hotspot-layer'),
    probeFloatingPill: document.getElementById('probe-floating-pill'),
    probePillText: document.getElementById('probe-pill-text'),
    taskTargetBanner: document.getElementById('task-target-banner'),
    taskTargetText: document.getElementById('task-target-text'),
    btnBannerFocus: document.getElementById('btn-banner-focus'),
    hotspotPopover: document.getElementById('hotspot-popover'),
    hotspotPopTag: document.getElementById('hotspot-pop-tag'),
    hotspotPopTitle: document.getElementById('hotspot-pop-title'),
    hotspotPopDesc: document.getElementById('hotspot-pop-desc'),
    hotspotPopNote: document.getElementById('hotspot-pop-note'),
    btnCloseHotspot: document.getElementById('btn-close-hotspot'),
    btnHotspotFocus: document.getElementById('btn-hotspot-focus'),

    // Top bar
    modeTabs: Array.from(document.querySelectorAll('.scene-tab[data-mode]')),
    btnTopTasks: document.getElementById('btn-top-tasks'),
    modeProgressBadge: document.getElementById('mode-progress-badge'),
    btnToggleInspector: document.getElementById('btn-toggle-inspector'),
    btnShortcuts: document.getElementById('btn-shortcuts'),
    shortcutsPopover: document.getElementById('shortcuts-popover'),
    btnCloseShortcuts: document.getElementById('btn-close-shortcuts'),

    // Left icon rail
    iconRailWrap: document.getElementById('icon-rail-wrap'),
    iconRailToolbar: document.querySelector('#icon-rail-wrap [role="toolbar"]'),
    btnRailCamera: document.getElementById('btn-rail-camera'),
    btnRailLayers: document.getElementById('btn-rail-layers'),
    btnResetCamera: document.getElementById('btn-reset-camera'),
    btnToggleLabelText: document.getElementById('btn-toggle-label-text'),
    popoverCamera: document.getElementById('popover-camera'),
    popoverLayers: document.getElementById('popover-layers'),
    cameraButtonsMount: document.getElementById('camera-buttons-mount'),
    layerBtns: Array.from(document.querySelectorAll('.layer-pill[data-layer]')),

    // Single collapsible top-right inspector
    inspectorPanel: document.getElementById('inspector-panel'),
    tabInspectorData: document.getElementById('tab-inspector-data'),
    tabInspectorTasks: document.getElementById('tab-inspector-tasks'),
    tabProgressBadge: document.getElementById('tab-progress-badge'),
    btnCollapseInspector: document.getElementById('btn-collapse-inspector'),
    paneInspectorData: document.getElementById('pane-inspector-data'),
    paneInspectorTasks: document.getElementById('pane-inspector-tasks'),
    diagBadge: document.getElementById('diag-badge'),
    diagHeading: document.getElementById('diag-heading'),
    diagStatusPill: document.getElementById('diag-status-pill'),
    diagram2dMount: document.getElementById('diagram-2d-mount'),
    phaseNarration: document.getElementById('phase-narration'),
    stat1Label: document.getElementById('stat-1-label'),
    stat1Val: document.getElementById('stat-1-val'),
    stat2Label: document.getElementById('stat-2-label'),
    stat2Val: document.getElementById('stat-2-val'),
    stat3Label: document.getElementById('stat-3-label'),
    stat3Val: document.getElementById('stat-3-val'),
    probeZoneVal: document.getElementById('probe-zone-val'),
    probeAltVal: document.getElementById('probe-alt-val'),
    probeTempVal: document.getElementById('probe-temp-val'),
    probeRhVal: document.getElementById('probe-rh-val'),
    probePrecipVal: document.getElementById('probe-precip-val'),
    progressionMount: document.getElementById('progression-mount'),

    // Formation Timeline Dock + Expandable Değişkenler Tray
    paramsTray: document.getElementById('params-tray'),
    btnToggleParams: document.getElementById('btn-toggle-params'),
    btnPlayPause: document.getElementById('btn-play-pause'),
    playBtnLabel: document.getElementById('play-btn-label'),
    iconPlay: document.querySelector('#btn-play-pause .icon-play'),
    iconPause: document.querySelector('#btn-play-pause .icon-pause'),
    btnRewind: document.getElementById('btn-rewind'),
    speedBtns: Array.from(document.querySelectorAll('.speed-btn[data-speed]')),
    formationSlider: document.getElementById('formation-slider'),
    valFormationPct: document.getElementById('val-formation-pct'),
    phaseStepBtns: Array.from(document.querySelectorAll('.phase-step-btn[data-step]')),

    capsuleOrografik: document.getElementById('capsule-orografik'),
    capsuleCephe: document.getElementById('capsule-cephe'),
    capsuleYukselim: document.getElementById('capsule-yukselim'),
    sliderMtn: document.getElementById('slider-mtn'),
    valMtn: document.getElementById('val-mtn'),
    sliderSeaT: document.getElementById('slider-sea-t'),
    valSeaT: document.getElementById('val-sea-t'),
    sliderOroRh: document.getElementById('slider-oro-rh'),
    valOroRh: document.getElementById('val-oro-rh'),
    sliderProbeOro: document.getElementById('slider-probe-oro'),
    valProbeOro: document.getElementById('val-probe-oro'),
    sliderColdT: document.getElementById('slider-cold-t'),
    valColdT: document.getElementById('val-cold-t'),
    sliderWarmT: document.getElementById('slider-warm-t'),
    valWarmT: document.getElementById('val-warm-t'),
    sliderFrontRh: document.getElementById('slider-front-rh'),
    valFrontRh: document.getElementById('val-front-rh'),
    sliderProbeFront: document.getElementById('slider-probe-front'),
    valProbeFront: document.getElementById('val-probe-front'),
    sliderGroundT: document.getElementById('slider-ground-t'),
    valGroundT: document.getElementById('val-ground-t'),
    sliderConvRh: document.getElementById('slider-conv-rh'),
    valConvRh: document.getElementById('val-conv-rh'),
    sliderProbeConv: document.getElementById('slider-probe-conv'),
    valProbeConv: document.getElementById('val-probe-conv'),

    srStatus: document.getElementById('sr-status'),
  };

  const setLoadingProgress = (pct, msg) => {
    if (dom.loadingBarFill) dom.loadingBarFill.style.width = `${pct}%`;
    if (dom.loadingStatus && msg) dom.loadingStatus.textContent = msg;
  };

  const announce = (msg) => {
    if (!dom.srStatus || !msg) return;
    dom.srStatus.textContent = '';
    requestAnimationFrame(() => {
      dom.srStatus.textContent = msg;
    });
  };

  dom.btnRetryLoad?.addEventListener('click', () => window.location.reload());

  let meta;
  let buffer;
  try {
    ({ meta, buffer } = await loadSimulationAssets(setLoadingProgress));
  } catch (err) {
    console.error('[YagisFohn] Veri yükleme hatası:', err);
    if (dom.loadingOverlay) {
      dom.loadingOverlay.classList.add('is-hidden');
      dom.loadingOverlay.hidden = true;
    }
    if (dom.errorOverlay) dom.errorOverlay.hidden = false;
    if (dom.errorMessage) dom.errorMessage.textContent = err?.message || 'Veri dosyaları yüklenemedi.';
    return;
  }

  // Application State
  let activeMode = 'orografik';
  let activeCameraPreset = 'isometric';
  let showLabelText = false;
  let inspectorOpen = true;
  let inspectorTab = 'data';
  let paramsOpen = false;
  let probeX = -9.0;

  // Step-by-step formation timeline state
  let formationProgress = 0.0; // 0.0 (clear sky) -> 1.0 (full storm / Föhn melt)
  let isPlaying = false;
  let playSpeed = 1.0;
  let userMovedProbe = false;
  let playRafId = null;
  let lastPlayTs = 0;

  let oroParams = { mountainHeightM: 2400, seaTempC: 16, humidityPct: 85 };
  let frontParams = { coldTempC: 4, warmTempC: 22, humidityPct: 82 };
  let convParams = { groundTempC: 34, humidityPct: 74 };

  const layerState = {
    clouds: true,
    precipitation: true,
    airflows: true,
    snowCover: true,
    frontWedge: true,
    thermalArrows: true,
    probe: true,
    labels: true,
  };

  let openHotspotId = null;
  let isTargetMode = false;
  const hotspotPinMap = new Map();
  let lastProjectedHotspots = [];
  let sceneApi = null;

  // 1. Live Progressive 2D Atmospheric SVGs & Probe Telemetry Binder
  const diagrams = createDiagrams2D({
    mountEl: dom.diagram2dMount,
    headerEls: {
      badge: dom.diagBadge,
      heading: dom.diagHeading,
      statusPill: dom.diagStatusPill,
    },
    statEls: {
      l1: dom.stat1Label,
      v1: dom.stat1Val,
      l2: dom.stat2Label,
      v2: dom.stat2Val,
      l3: dom.stat3Label,
      v3: dom.stat3Val,
    },
    probeEls: {
      zone: dom.probeZoneVal,
      alt: dom.probeAltVal,
      temp: dom.probeTempVal,
      rh: dom.probeRhVal,
      precip: dom.probePrecipVal,
    },
    narrationEl: dom.phaseNarration,
    meta,
  });

  function closeRailPopovers() {
    if (dom.popoverCamera) dom.popoverCamera.hidden = true;
    if (dom.popoverLayers) dom.popoverLayers.hidden = true;
    dom.btnRailCamera?.setAttribute('aria-expanded', 'false');
    dom.btnRailLayers?.setAttribute('aria-expanded', 'false');
  }

  function toggleRailPopover(which) {
    const isCam = which === 'camera';
    const targetPop = isCam ? dom.popoverCamera : dom.popoverLayers;
    const targetBtn = isCam ? dom.btnRailCamera : dom.btnRailLayers;
    if (!targetPop || !targetBtn) return;
    const willOpen = targetPop.hidden;
    closeRailPopovers();
    if (willOpen) {
      targetPop.hidden = false;
      targetBtn.setAttribute('aria-expanded', 'true');
    }
  }

  function setLabelsExpanded(expanded) {
    showLabelText = Boolean(expanded);
    dom.appShell?.classList.toggle('labels-expanded', showLabelText);
    dom.btnToggleLabelText?.setAttribute('aria-pressed', String(showLabelText));
    renderProjectedHotspots(lastProjectedHotspots);
  }

  function setInspectorOpen(open) {
    inspectorOpen = Boolean(open);
    dom.inspectorPanel?.classList.toggle('is-collapsed', !inspectorOpen);
    dom.btnToggleInspector?.setAttribute('aria-expanded', String(inspectorOpen));
    requestAnimationFrame(() => renderProjectedHotspots(lastProjectedHotspots));
  }

  function setParamsOpen(open) {
    paramsOpen = Boolean(open);
    if (dom.paramsTray) dom.paramsTray.hidden = !paramsOpen;
    dom.btnToggleParams?.setAttribute('aria-expanded', String(paramsOpen));
    requestAnimationFrame(() => renderProjectedHotspots(lastProjectedHotspots));
  }

  function setInspectorTab(tab) {
    const next = tab === 'tasks' ? 'tasks' : 'data';
    inspectorTab = next;
    const isTasks = next === 'tasks';
    dom.tabInspectorData?.setAttribute('aria-selected', String(!isTasks));
    dom.tabInspectorTasks?.setAttribute('aria-selected', String(isTasks));
    dom.btnTopTasks?.setAttribute('aria-pressed', String(isTasks));
    if (dom.paneInspectorData) dom.paneInspectorData.hidden = isTasks;
    if (dom.paneInspectorTasks) dom.paneInspectorTasks.hidden = !isTasks;

    if (isTasks && !inspectorOpen) setInspectorOpen(true);
    if (isTasks) pause();
    progression.setStudyMode(isTasks ? 'task' : 'explore');
  }

  function closeHotspotPopover() {
    openHotspotId = null;
    if (dom.hotspotPopover) dom.hotspotPopover.hidden = true;
    hotspotPinMap.forEach((el) => el.classList.remove('is-selected'));
  }

  function openHotspotPopover(featureId) {
    const info = resolveHotspotInfo(featureId);
    if (!info || !dom.hotspotPopover) return;
    openHotspotId = info.id;
    dom.hotspotPopTag.textContent = info.tag;
    dom.hotspotPopTitle.textContent = info.label;
    dom.hotspotPopDesc.textContent = info.description;
    dom.hotspotPopNote.textContent = info.note;
    dom.hotspotPopover.hidden = false;
    hotspotPinMap.forEach((el, id) => el.classList.toggle('is-selected', id === info.id));
    announce(`${info.label} bilgi kartı açıldı.`);
  }

  function renderCameraButtons() {
    if (!dom.cameraButtonsMount) return;
    const list = CAMERA_PRESETS[activeMode] || CAMERA_PRESETS.orografik;
    if (!list.some((c) => c.id === activeCameraPreset)) activeCameraPreset = list[0].id;
    dom.cameraButtonsMount.innerHTML = list
      .map(
        (c) => `
        <button
          type="button"
          class="tool-btn"
          data-camera="${c.id}"
          aria-pressed="${String(c.id === activeCameraPreset)}"
        >${c.label}</button>`
      )
      .join('');
  }

  function setCameraPreset(presetId, opts = { durationMs: 650 }) {
    const list = CAMERA_PRESETS[activeMode] || [];
    const target = list.some((c) => c.id === presetId) ? presetId : list[0]?.id || 'isometric';
    activeCameraPreset = target;
    dom.cameraButtonsMount?.querySelectorAll('.tool-btn').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.camera === target));
    });
    sceneApi?.setCameraPreset?.(target, opts);
  }

  function syncStepLabelsForMode(mode) {
    const labels = MODE_STEP_LABELS[mode] || MODE_STEP_LABELS.orografik;
    dom.phaseStepBtns.forEach((btn, idx) => {
      if (labels[idx]) btn.textContent = labels[idx];
    });
  }

  function syncPlayButtonUI() {
    if (!dom.btnPlayPause || !dom.playBtnLabel) return;
    dom.btnPlayPause.setAttribute('aria-pressed', String(isPlaying));
    if (dom.iconPlay) dom.iconPlay.hidden = isPlaying;
    if (dom.iconPause) dom.iconPause.hidden = !isPlaying;
    if (isPlaying) {
      dom.playBtnLabel.textContent = 'Duraklat';
    } else if (formationProgress >= 0.995) {
      dom.playBtnLabel.textContent = 'Tekrar Oynat';
    } else {
      dom.playBtnLabel.textContent = 'Oynat';
    }
  }

  function syncTimelineUI() {
    const pct = Math.round(formationProgress * 100);
    if (dom.formationSlider) {
      dom.formationSlider.value = String((formationProgress * 100).toFixed(1));
      dom.formationSlider.setAttribute('aria-valuetext', `%${pct}`);
      syncRangeVisual(dom.formationSlider);
    }
    if (dom.valFormationPct) dom.valFormationPct.textContent = `%${pct}`;

    const activeIdx = getPhaseIndex(formationProgress);
    dom.phaseStepBtns.forEach((btn, idx) => {
      btn.setAttribute('aria-pressed', String(idx === activeIdx));
      btn.classList.toggle('is-passed', idx < activeIdx);
    });
    syncPlayButtonUI();
  }

  function syncProbeSliders(x) {
    const val = clamp(Number(x) || 0, -10.5, 10.5);
    probeX = val;
    const formatted = fmtTr(val, 1);
    const pairs = [
      [dom.sliderProbeOro, dom.valProbeOro],
      [dom.sliderProbeFront, dom.valProbeFront],
      [dom.sliderProbeConv, dom.valProbeConv],
    ];
    for (const [slider, out] of pairs) {
      if (slider) {
        slider.value = String(val);
        slider.setAttribute('aria-valuetext', `Prob konumu ${formatted}`);
        syncRangeVisual(slider);
      }
      if (out) out.textContent = formatted;
    }
  }

  function renderFloatingProbePill(data) {
    if (!dom.probeFloatingPill || !dom.probePillText) return;
    if (!data || !layerState.probe || !data.visible || isTargetMode) {
      dom.probeFloatingPill.hidden = true;
      return;
    }
    const sx = Number(data.screenX);
    const sy = Number(data.screenY);
    const rect = dom.viewportStage.getBoundingClientRect();
    const padRight = inspectorOpen ? 290 : 20;
    const padBottom = paramsOpen ? 142 : 92;
    if (!Number.isFinite(sx) || !Number.isFinite(sy) || sx < 52 || sx > rect.width - padRight || sy < 52 || sy > rect.height - padBottom) {
      dom.probeFloatingPill.hidden = true;
      return;
    }
    const alt = Math.round(Number(data.zProbeM ?? data.zTerrainM ?? 0));
    const temp = fmtTr(Number(data.tempC ?? 0), 1);
    const rh = Math.round(Number(data.rhPct ?? 0));
    dom.probePillText.textContent = `${alt} m · ${temp} °C · %${rh}`;
    dom.probeFloatingPill.hidden = false;
    dom.probeFloatingPill.style.transform = `translate3d(${sx.toFixed(1)}px, ${(sy - 18).toFixed(1)}px, 0) translate(-50%, -100%)`;
  }

  function handleProbeUpdate(data, { fromDrag = false } = {}) {
    if (!data) return;
    if (fromDrag && Number.isFinite(data.probeX ?? data.x)) {
      userMovedProbe = true;
      syncProbeSliders(data.probeX ?? data.x);
    }
    diagrams.updateProbe(data);
    renderFloatingProbePill(data);
    progression.updateProbe(data);
  }

  function applyProbeX(x, { manual = false } = {}) {
    if (manual) userMovedProbe = true;
    syncProbeSliders(x);
    sceneApi?.setProbeX?.(probeX);
    const data = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
    if (data) handleProbeUpdate(data);
  }

  function setProgress(nextP, { glideProbe = false } = {}) {
    formationProgress = clamp(Number(nextP) || 0, 0, 1);
    sceneApi?.setProgress?.(formationProgress);
    diagrams.setProgress(formationProgress);
    if (glideProbe && !userMovedProbe) {
      applyProbeX(computeAutoProbeX(activeMode, formationProgress), { manual: false });
    } else {
      const pData = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
      if (pData) handleProbeUpdate(pData);
    }
    syncTimelineUI();
    return formationProgress;
  }

  function stopPlaybackLoop() {
    if (playRafId !== null) {
      cancelAnimationFrame(playRafId);
      playRafId = null;
    }
  }

  function pause() {
    isPlaying = false;
    stopPlaybackLoop();
    syncPlayButtonUI();
  }

  function play() {
    if (formationProgress >= 0.995) {
      userMovedProbe = false;
      setProgress(0.0, { glideProbe: true });
    }
    if (isPlaying) return;
    isPlaying = true;
    lastPlayTs = performance.now();
    syncPlayButtonUI();
    announce('Yağış oluşum animasyonu başlatıldı.');

    const tick = (now) => {
      if (!isPlaying) return;
      const dt = Math.min(0.08, Math.max(0, (now - lastPlayTs) / 1000));
      lastPlayTs = now;
      const next = formationProgress + (dt * playSpeed) / BASE_PLAY_DURATION_SEC;
      if (next >= 1.0) {
        setProgress(1.0, { glideProbe: true });
        isPlaying = false;
        playRafId = null;
        syncPlayButtonUI();
        announce('Yağış oluşum animasyonu %100 tamamlandı.');
        return;
      }
      setProgress(next, { glideProbe: true });
      playRafId = requestAnimationFrame(tick);
    };
    playRafId = requestAnimationFrame(tick);
  }

  function resetTimeline() {
    pause();
    userMovedProbe = false;
    setProgress(0.0, { glideProbe: true });
    announce('Oluşum zaman çizelgesi başa sarıldı.');
  }

  function applyOrographicParams(partial) {
    oroParams = { ...oroParams, ...partial };
    oroParams.mountainHeightM = clamp(Math.round(Number(oroParams.mountainHeightM)), 800, 3200);
    oroParams.seaTempC = clamp(Math.round(Number(oroParams.seaTempC)), 4, 28);
    oroParams.humidityPct = clamp(Math.round(Number(oroParams.humidityPct)), 45, 98);

    if (dom.sliderMtn) {
      dom.sliderMtn.value = String(oroParams.mountainHeightM);
      syncRangeVisual(dom.sliderMtn);
    }
    if (dom.valMtn) dom.valMtn.textContent = `${oroParams.mountainHeightM} m`;

    if (dom.sliderSeaT) {
      dom.sliderSeaT.value = String(oroParams.seaTempC);
      syncRangeVisual(dom.sliderSeaT);
    }
    if (dom.valSeaT) dom.valSeaT.textContent = `${oroParams.seaTempC} °C`;

    if (dom.sliderOroRh) {
      dom.sliderOroRh.value = String(oroParams.humidityPct);
      syncRangeVisual(dom.sliderOroRh);
    }
    if (dom.valOroRh) dom.valOroRh.textContent = `%${oroParams.humidityPct}`;

    sceneApi?.setOrographicParams?.(oroParams);
    const m = sceneApi?.getOrographicMetrics?.() || sceneApi?.getOrographicState?.();
    if (m) {
      diagrams.updateOrographic(m);
      progression.updateOrographic(m, oroParams);
    }
    const pData = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
    if (pData) handleProbeUpdate(pData);
  }

  function applyFrontalParams(partial) {
    frontParams = { ...frontParams, ...partial };
    frontParams.coldTempC = clamp(Math.round(Number(frontParams.coldTempC)), -6, 14);
    frontParams.warmTempC = clamp(Math.round(Number(frontParams.warmTempC)), 14, 34);
    frontParams.humidityPct = clamp(Math.round(Number(frontParams.humidityPct)), 45, 98);

    if (dom.sliderColdT) {
      dom.sliderColdT.value = String(frontParams.coldTempC);
      syncRangeVisual(dom.sliderColdT);
    }
    if (dom.valColdT) dom.valColdT.textContent = `${frontParams.coldTempC} °C`;

    if (dom.sliderWarmT) {
      dom.sliderWarmT.value = String(frontParams.warmTempC);
      syncRangeVisual(dom.sliderWarmT);
    }
    if (dom.valWarmT) dom.valWarmT.textContent = `${frontParams.warmTempC} °C`;

    if (dom.sliderFrontRh) {
      dom.sliderFrontRh.value = String(frontParams.humidityPct);
      syncRangeVisual(dom.sliderFrontRh);
    }
    if (dom.valFrontRh) dom.valFrontRh.textContent = `%${frontParams.humidityPct}`;

    sceneApi?.setFrontalParams?.(frontParams);
    const m = sceneApi?.getFrontalMetrics?.() || sceneApi?.getFrontalState?.();
    if (m) diagrams.updateFrontal(m);
    const pData = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
    if (pData) handleProbeUpdate(pData);
  }

  function applyConvectiveParams(partial) {
    convParams = { ...convParams, ...partial };
    convParams.groundTempC = clamp(Math.round(Number(convParams.groundTempC)), 18, 42);
    convParams.humidityPct = clamp(Math.round(Number(convParams.humidityPct)), 35, 95);

    if (dom.sliderGroundT) {
      dom.sliderGroundT.value = String(convParams.groundTempC);
      syncRangeVisual(dom.sliderGroundT);
    }
    if (dom.valGroundT) dom.valGroundT.textContent = `${convParams.groundTempC} °C`;

    if (dom.sliderConvRh) {
      dom.sliderConvRh.value = String(convParams.humidityPct);
      syncRangeVisual(dom.sliderConvRh);
    }
    if (dom.valConvRh) dom.valConvRh.textContent = `%${convParams.humidityPct}`;

    sceneApi?.setConvectiveParams?.(convParams);
    const m = sceneApi?.getConvectiveMetrics?.() || sceneApi?.getConvectiveState?.();
    if (m) {
      diagrams.updateConvective(m);
      progression.updateConvective(m, convParams);
    }
    const pData = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
    if (pData) handleProbeUpdate(pData);
  }

  function setSceneMode(nextMode, { focusPreset = null, durationMs = 700, progress: initProgress = 0.0 } = {}) {
    const mode = nextMode === 'cephe' || nextMode === 'yukselim' ? nextMode : 'orografik';
    const modeChanged = mode !== activeMode;
    activeMode = mode;

    if (modeChanged) pause();

    dom.appShell?.setAttribute('data-scene-mode', mode);
    dom.modeTabs.forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.mode === mode));
    });

    if (dom.capsuleOrografik) dom.capsuleOrografik.hidden = mode !== 'orografik';
    if (dom.capsuleCephe) dom.capsuleCephe.hidden = mode !== 'cephe';
    if (dom.capsuleYukselim) dom.capsuleYukselim.hidden = mode !== 'yukselim';

    dom.layerBtns.forEach((btn) => {
      const only = btn.dataset.onlyMode;
      if (only) btn.hidden = only !== mode;
    });

    syncStepLabelsForMode(mode);

    if (modeChanged) {
      closeHotspotPopover();
      closeRailPopovers();
      activeCameraPreset = focusPreset || 'isometric';
      userMovedProbe = false;
    }
    renderCameraButtons();

    sceneApi?.setMode?.(mode, { focusPreset: focusPreset || (modeChanged ? 'isometric' : undefined), durationMs });
    if (focusPreset) setCameraPreset(focusPreset, { durationMs });

    diagrams.setMode(mode);
    if (mode === 'orografik') {
      const m = sceneApi?.getOrographicMetrics?.() || sceneApi?.getOrographicState?.();
      if (m) diagrams.updateOrographic(m);
    } else if (mode === 'cephe') {
      const m = sceneApi?.getFrontalMetrics?.() || sceneApi?.getFrontalState?.();
      if (m) diagrams.updateFrontal(m);
    } else {
      const m = sceneApi?.getConvectiveMetrics?.() || sceneApi?.getConvectiveState?.();
      if (m) diagrams.updateConvective(m);
    }

    if (modeChanged || Number.isFinite(initProgress)) {
      setProgress(Number.isFinite(initProgress) ? initProgress : 0.0, { glideProbe: true });
    }
    renderProjectedHotspots(lastProjectedHotspots);
  }

  // 2. COĞ.9.3.2 Guided Progression Controller (Tab 2 of Single Inspector)
  const progression = createProgressionController({
    mountEl: dom.progressionMount,
    modeBadgeEl: dom.modeProgressBadge,
    tabBadgeEl: dom.tabProgressBadge,
    bannerEl: dom.taskTargetBanner,
    bannerTextEl: dom.taskTargetText,
    onSetSceneMode: (mode) => setSceneMode(mode, { progress: 1.0 }),
    onFocusPreset: (presetId) => setCameraPreset(presetId, { durationMs: 650 }),
    onTargetModeChange: (active) => {
      isTargetMode = Boolean(active);
      dom.appShell?.classList.toggle('target-mode', isTargetMode);
      sceneApi?.setTargetCursorMode?.(isTargetMode);
      if (isTargetMode) {
        closeHotspotPopover();
        closeRailPopovers();
      }
      renderProjectedHotspots(lastProjectedHotspots);
    },
    onSetupStage1: () => {
      pause();
      setSceneMode('orografik', { focusPreset: 'windward_rain', progress: 0.72 });
      applyOrographicParams({ mountainHeightM: 2400, seaTempC: 16, humidityPct: 85 });
      applyProbeX(-8.2, { manual: true });
      setParamsOpen(false);
    },
    onSetupStage2: () => {
      pause();
      setSceneMode('orografik', { focusPreset: 'fohn_leeward', progress: 1.0 });
      applyOrographicParams({ mountainHeightM: 1200, seaTempC: 16, humidityPct: 60 });
      applyProbeX(7.5, { manual: true });
      setParamsOpen(true);
    },
    onApplyFohnSample: () => {
      setSceneMode('orografik', { focusPreset: 'fohn_leeward', progress: 1.0 });
      applyOrographicParams({ mountainHeightM: 2600, seaTempC: 16, humidityPct: 86 });
      applyProbeX(7.5, { manual: true });
      announce('Örnek güçlü Föhn ayarı (2600 m, %86 nem) uygulandı.');
    },
    onSetupStage4: () => {
      pause();
      setSceneMode('yukselim', { focusPreset: 'cb_anvil', progress: 1.0 });
      applyConvectiveParams({ groundTempC: 24, humidityPct: 52 });
      applyProbeX(0.0, { manual: true });
      setParamsOpen(true);
    },
    onApplyConvectiveSample: () => {
      setSceneMode('yukselim', { focusPreset: 'cb_anvil', progress: 1.0 });
      applyConvectiveParams({ groundTempC: 35, humidityPct: 78 });
      applyProbeX(0.0, { manual: true });
      announce('Örnek Kırkikindi ayarı (35 °C zemin, %78 nem) uygulandı.');
    },
    onMoveProbeToLcl: () => {
      setSceneMode('orografik', { progress: 0.72 });
      applyProbeX(-2.2, { manual: true });
    },
    onAnnounce: announce,
    onSwitchStudyMode: (nextMode) => setInspectorTab(nextMode === 'task' ? 'tasks' : 'data'),
  });

  // 3. Minimalist Jewel-Dot 3D Hotspot Renderer
  function getOrCreateHotspotPin(item) {
    let btn = hotspotPinMap.get(item.id);
    if (!btn) {
      btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'hotspot-pin';
      btn.dataset.hotspotId = item.id;
      btn.setAttribute('aria-label', item.label || item.id);
      btn.style.setProperty('--pin-color', PIN_COLORS[item.id] || '#235d8a');

      const jewel = document.createElement('span');
      jewel.className = 'pin-jewel';
      jewel.setAttribute('aria-hidden', 'true');
      const core = document.createElement('span');
      core.className = 'pin-core';
      jewel.appendChild(core);

      const lbl = document.createElement('span');
      lbl.className = 'pin-label';
      lbl.textContent = item.label || item.id;

      btn.append(jewel, lbl);
      btn.addEventListener('click', (event) => {
        event.stopPropagation();
        openHotspotPopover(item.id);
      });
      dom.hotspotLayer.appendChild(btn);
      hotspotPinMap.set(item.id, btn);
    } else {
      const lbl = btn.querySelector('.pin-label');
      if (lbl && item.label && lbl.textContent !== item.label) {
        lbl.textContent = item.label;
        btn.setAttribute('aria-label', item.label);
      }
    }
    return btn;
  }

  function renderProjectedHotspots(items) {
    if (!dom.hotspotLayer || !Array.isArray(items)) return;
    lastProjectedHotspots = items;

    const showDots = Boolean(layerState.labels) && !isTargetMode;
    const rect = dom.viewportStage.getBoundingClientRect();
    const padLeft = 58;
    const padRight = inspectorOpen ? 292 : 24;
    const padTop = 56;
    const padBottom = paramsOpen ? 142 : 94;

    const seenIds = new Set();
    const visiblePins = [];

    for (const item of items) {
      if (!item || !item.id) continue;
      seenIds.add(item.id);
      const pinEl = getOrCreateHotspotPin(item);
      const itemMode = item.mode || resolveHotspotInfo(item.id)?.mode || activeMode;
      const inActiveMode = itemMode === activeMode;

      const xRaw = Number(item.x ?? item.screenX);
      const yRaw = Number(item.y ?? item.screenY);
      const isVisible =
        showDots &&
        inActiveMode &&
        Boolean(item.visible) &&
        Number.isFinite(xRaw) &&
        Number.isFinite(yRaw) &&
        xRaw >= padLeft - 18 &&
        xRaw <= rect.width - padRight + 18 &&
        yRaw >= padTop - 16 &&
        yRaw <= rect.height - padBottom + 16;

      if (!isVisible) {
        pinEl.classList.add('is-hidden');
        continue;
      }

      const estW = showLabelText ? Math.min(188, Math.max(92, (item.label?.length || 12) * 6.2 + 20)) : 28;
      const estH = showLabelText ? 34 : 28;
      visiblePins.push({
        id: item.id,
        el: pinEl,
        x: Math.max(padLeft + 14, Math.min(rect.width - padRight - 14, xRaw)),
        y: Math.max(padTop + 14, Math.min(rect.height - padBottom - 14, yRaw)),
        w: estW,
        h: estH,
      });
    }

    hotspotPinMap.forEach((pinEl, id) => {
      if (!seenIds.has(id)) pinEl.classList.add('is-hidden');
    });

    for (let iter = 0; iter < 4; iter += 1) {
      for (let i = 0; i < visiblePins.length; i += 1) {
        for (let j = i + 1; j < visiblePins.length; j += 1) {
          const a = visiblePins[i];
          const b = visiblePins[j];
          const minDx = (a.w + b.w) * 0.5 + 4;
          const minDy = (a.h + b.h) * 0.5 + 4;
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          if (Math.abs(dx) < minDx && Math.abs(dy) < minDy) {
            const pushY = (minDy - Math.abs(dy)) * 0.52;
            if (dy >= 0) {
              a.y -= pushY;
              b.y += pushY;
            } else {
              a.y += pushY;
              b.y -= pushY;
            }
            a.y = Math.max(padTop + 14, Math.min(rect.height - padBottom - 14, a.y));
            b.y = Math.max(padTop + 14, Math.min(rect.height - padBottom - 14, b.y));
          }
        }
      }
    }

    for (const p of visiblePins) {
      p.el.classList.remove('is-hidden');
      p.el.style.transform = `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0) translate(-50%, -50%)`;
    }
  }

  // 4. Create Three.js 3-Regime Wind Tunnel Scene
  try {
    sceneApi = createMeteoTunnelScene(dom.webglContainer, {
      meta,
      buffer,
      onHotspotsUpdate: (projected) => renderProjectedHotspots(projected),
      onProbeUpdate: (probeData) => handleProbeUpdate(probeData, { fromDrag: true }),
      onProbeChange: (probeData) => handleProbeUpdate(probeData, { fromDrag: true }),
      onFrame: () => {
        const pData = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
        if (pData) renderFloatingProbePill(pData);
      },
      onCameraChange: (presetId) => {
        if (presetId && CAMERA_PRESETS[activeMode]?.some((c) => c.id === presetId)) {
          activeCameraPreset = presetId;
          dom.cameraButtonsMount?.querySelectorAll('.tool-btn').forEach((btn) => {
            btn.setAttribute('aria-pressed', String(btn.dataset.camera === presetId));
          });
        }
      },
    });
  } catch (err) {
    console.error('[YagisFohn] WebGL sahne başlatma hatası:', err);
    if (dom.loadingOverlay) {
      dom.loadingOverlay.classList.add('is-hidden');
      dom.loadingOverlay.hidden = true;
    }
    if (dom.errorOverlay) dom.errorOverlay.hidden = false;
    if (dom.errorMessage) dom.errorMessage.textContent = `WebGL 3B motoru başlatılamadı: ${err?.message || err}`;
    return;
  }

  // Sync initial UI state (clean clear-sky p = 0.0 ready to play!)
  [
    dom.formationSlider,
    dom.sliderMtn,
    dom.sliderSeaT,
    dom.sliderOroRh,
    dom.sliderProbeOro,
    dom.sliderColdT,
    dom.sliderWarmT,
    dom.sliderFrontRh,
    dom.sliderProbeFront,
    dom.sliderGroundT,
    dom.sliderConvRh,
    dom.sliderProbeConv,
  ].forEach(syncRangeVisual);

  setupRovingToolbar(dom.iconRailToolbar);
  renderCameraButtons();
  sceneApi.setLayerVisibility?.(layerState);
  applyOrographicParams(oroParams);
  applyFrontalParams(frontParams);
  applyConvectiveParams(convParams);
  setLabelsExpanded(false);
  setParamsOpen(false);
  setSceneMode('orografik', { focusPreset: 'isometric', durationMs: 0, progress: 0.0 });

  setLoadingProgress(100, 'Hazır');
  requestAnimationFrame(() => {
    if (dom.loadingOverlay) {
      dom.loadingOverlay.classList.add('is-hidden');
      dom.loadingOverlay.hidden = true;
    }
  });

  // ========================================================================
  // Event Wiring
  // ========================================================================

  // 3-Regime Top Switcher (resets to p = 0.0 so Play builds each storm cleanly)
  dom.modeTabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = btn.dataset.mode;
      setSceneMode(next, { progress: 0.0 });
      announce(`${btn.textContent.trim()} rejimine geçildi. Başlatmak için Oynat düğmesine basın.`);
    });
  });

  // Formation Timeline Controls
  dom.btnPlayPause?.addEventListener('click', () => {
    if (isPlaying) pause();
    else play();
  });

  dom.btnRewind?.addEventListener('click', resetTimeline);

  dom.speedBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      playSpeed = Number(btn.dataset.speed) || 1.0;
      dom.speedBtns.forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
    });
  });

  dom.formationSlider?.addEventListener('input', (e) => {
    pause();
    const p = clamp(Number(e.target.value) / 100, 0, 1);
    setProgress(p, { glideProbe: true });
  });

  dom.phaseStepBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      pause();
      const stepIdx = clamp(Number(btn.dataset.step) - 1, 0, 3);
      userMovedProbe = false;
      setProgress(STEP_TARGET_PROGRESS[stepIdx], { glideProbe: true });
      announce(`${btn.textContent} aşamasına geçildi.`);
    });
  });

  dom.btnToggleParams?.addEventListener('click', () => setParamsOpen(!paramsOpen));

  // Top-right Görevler & Veri + Single Inspector Tabs
  dom.btnTopTasks?.addEventListener('click', () => {
    setInspectorTab(inspectorOpen && inspectorTab === 'tasks' ? 'data' : 'tasks');
  });
  dom.btnToggleInspector?.addEventListener('click', () => setInspectorOpen(!inspectorOpen));
  dom.btnCollapseInspector?.addEventListener('click', () => setInspectorOpen(false));
  dom.tabInspectorData?.addEventListener('click', () => setInspectorTab('data'));
  dom.tabInspectorTasks?.addEventListener('click', () => setInspectorTab('tasks'));

  // Left Icon Rail
  dom.btnRailCamera?.addEventListener('click', () => toggleRailPopover('camera'));
  dom.btnRailLayers?.addEventListener('click', () => toggleRailPopover('layers'));
  dom.btnResetCamera?.addEventListener('click', () => {
    activeCameraPreset = 'isometric';
    dom.cameraButtonsMount?.querySelectorAll('.tool-btn').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.camera === 'isometric'));
    });
    sceneApi?.resetCamera?.({ durationMs: 600 });
  });
  dom.btnToggleLabelText?.addEventListener('click', () => {
    setLabelsExpanded(!showLabelText);
    announce(showLabelText ? '3B etiket isimleri gösteriliyor.' : '3B etiket isimleri gizlendi.');
  });
  dom.iconRailWrap?.querySelectorAll('[data-close-rail-popover]').forEach((btn) => {
    btn.addEventListener('click', closeRailPopovers);
  });

  dom.cameraButtonsMount?.addEventListener('click', (event) => {
    const btn = event.target.closest('button[data-camera]');
    if (!btn) return;
    setCameraPreset(btn.dataset.camera, { durationMs: 650 });
    closeRailPopovers();
  });

  dom.layerBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      const key = btn.dataset.layer;
      if (!key) return;
      const nextVal = !layerState[key];
      layerState[key] = nextVal;
      btn.setAttribute('aria-pressed', String(nextVal));
      const payload = key === 'airflows' ? { airflows: nextVal, airflow: nextVal } : { [key]: nextVal };
      sceneApi?.setLayerVisibility?.(payload);
      if (key === 'labels') renderProjectedHotspots(lastProjectedHotspots);
      if (key === 'probe' && !nextVal && dom.probeFloatingPill) dom.probeFloatingPill.hidden = true;
    });
  });

  // Parameter Sliders inside Expandable Değişkenler Tray
  dom.sliderMtn?.addEventListener('input', (e) => applyOrographicParams({ mountainHeightM: Number(e.target.value) }));
  dom.sliderSeaT?.addEventListener('input', (e) => applyOrographicParams({ seaTempC: Number(e.target.value) }));
  dom.sliderOroRh?.addEventListener('input', (e) => applyOrographicParams({ humidityPct: Number(e.target.value) }));
  dom.sliderProbeOro?.addEventListener('input', (e) => applyProbeX(Number(e.target.value), { manual: true }));

  dom.sliderColdT?.addEventListener('input', (e) => applyFrontalParams({ coldTempC: Number(e.target.value) }));
  dom.sliderWarmT?.addEventListener('input', (e) => applyFrontalParams({ warmTempC: Number(e.target.value) }));
  dom.sliderFrontRh?.addEventListener('input', (e) => applyFrontalParams({ humidityPct: Number(e.target.value) }));
  dom.sliderProbeFront?.addEventListener('input', (e) => applyProbeX(Number(e.target.value), { manual: true }));

  dom.sliderGroundT?.addEventListener('input', (e) => applyConvectiveParams({ groundTempC: Number(e.target.value) }));
  dom.sliderConvRh?.addEventListener('input', (e) => applyConvectiveParams({ humidityPct: Number(e.target.value) }));
  dom.sliderProbeConv?.addEventListener('input', (e) => applyProbeX(Number(e.target.value), { manual: true }));

  // Hotspot Popover, Task Banner & Shortcuts
  dom.btnCloseHotspot?.addEventListener('click', closeHotspotPopover);
  dom.btnHotspotFocus?.addEventListener('click', () => {
    if (!openHotspotId) return;
    const info = resolveHotspotInfo(openHotspotId);
    const list = meta?.hotspots?.[activeMode] || [];
    const match = list.find((h) => h.id === openHotspotId);
    if (match?.pos && sceneApi?.focusGeoPoint) {
      sceneApi.focusGeoPoint(match.pos[0], match.pos[1], match.pos[2], { durationMs: 650 });
    } else if (info?.cameraPreset) {
      setCameraPreset(info.cameraPreset, { durationMs: 650 });
    }
  });
  dom.btnBannerFocus?.addEventListener('click', () => progression.focusActiveTaskCamera());

  const setShortcutsOpen = (open) => {
    if (!dom.shortcutsPopover || !dom.btnShortcuts) return;
    dom.shortcutsPopover.hidden = !open;
    dom.btnShortcuts.setAttribute('aria-expanded', String(open));
  };
  dom.btnShortcuts?.addEventListener('click', () => setShortcutsOpen(dom.shortcutsPopover.hidden));
  dom.btnCloseShortcuts?.addEventListener('click', () => setShortcutsOpen(false));

  document.addEventListener('pointerdown', (event) => {
    if (dom.iconRailWrap && !dom.iconRailWrap.contains(event.target)) closeRailPopovers();
  });

  // 3D Canvas Click Picking (ignoring drags > 6px)
  let downPos = null;
  dom.webglContainer.addEventListener('pointerdown', (event) => {
    if (event.button !== 0) return;
    downPos = { x: event.clientX, y: event.clientY };
  });

  dom.webglContainer.addEventListener('pointerup', (event) => {
    if (!downPos || event.button !== 0) return;
    const dist = Math.hypot(event.clientX - downPos.x, event.clientY - downPos.y);
    downPos = null;
    if (dist > 6) return;

    const pick = sceneApi?.pickAtClientPoint?.(event.clientX, event.clientY);
    if (progression.isAwaitingTerrainClick()) {
      const evalRes = progression.handleTerrainPick(pick);
      if (evalRes && pick?.hit) {
        const gx = pick.geo?.x ?? pick.x ?? 0;
        const gy = pick.geo?.y ?? pick.y ?? 0;
        const gz = pick.geo?.z ?? pick.z ?? 0;
        sceneApi?.showFeedbackRing?.(gx, gy, gz, evalRes.ok ? 'success' : 'miss');
      }
      return;
    }

    if (pick?.hit && pick.featureId) openHotspotPopover(pick.featureId);
  });

  // Keyboard Shortcuts (Space Play/Pause, 1-3 Modes, Left/Right Probe, R, L, ?, Esc)
  window.addEventListener('keydown', (event) => {
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

    if (event.code === 'Space') {
      event.preventDefault();
      if (isPlaying) pause();
      else play();
    } else if (event.key === 'Escape') {
      closeHotspotPopover();
      closeRailPopovers();
      setShortcutsOpen(false);
    } else if (event.key === '1') {
      setSceneMode('orografik', { progress: 0.0 });
    } else if (event.key === '2') {
      setSceneMode('cephe', { progress: 0.0 });
    } else if (event.key === '3') {
      setSceneMode('yukselim', { progress: 0.0 });
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      applyProbeX(probeX - 0.8, { manual: true });
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      applyProbeX(probeX + 0.8, { manual: true });
    } else if (event.key === 'r' || event.key === 'R') {
      sceneApi?.resetCamera?.({ durationMs: 600 });
    } else if (event.key === 'l' || event.key === 'L') {
      setLabelsExpanded(!showLabelText);
    } else if (event.key === '?') {
      setShortcutsOpen(dom.shortcutsPopover?.hidden ?? false);
    }
  });

  window.addEventListener('resize', () => {
    sceneApi?.resize?.();
    renderProjectedHotspots(lastProjectedHotspots);
  });

  // Expose full diagnostic & E2E handle
  const appHandle = {
    meta,
    sceneApi,
    diagrams,
    progression,
    setSceneMode,
    setProgress,
    getProgress: () => formationProgress,
    play,
    pause,
    resetTimeline,
    setParamsOpen,
    applyOrographicParams,
    applyFrontalParams,
    applyConvectiveParams,
    applyProbeX,
    setCameraPreset,
    setLabelsExpanded,
    setInspectorOpen,
    setInspectorTab,
    openHotspotPopover,
    closeHotspotPopover,
    getState: () => ({
      activeMode,
      activeCameraPreset,
      progress: formationProgress,
      phaseIndex: getPhaseIndex(formationProgress),
      isPlaying,
      playSpeed,
      paramsOpen,
      probeX,
      showLabelText,
      inspectorOpen,
      inspectorTab,
      oroParams: { ...oroParams },
      frontParams: { ...frontParams },
      convParams: { ...convParams },
      layerState: { ...layerState },
      studyMode: progression.getStudyMode(),
      completion: progression.getCompletion(),
    }),
  };
  window.__METEO_APP__ = appHandle;
  window.__YAGIS_FOHN_APP__ = appHandle;
}

initApp();
