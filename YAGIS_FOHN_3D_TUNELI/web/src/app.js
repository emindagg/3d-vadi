/**
 * app.js — Minimalist 3-Regime Application Controller for
 * Yamaç–Cephe–Yükselim Yağışı & Föhn Rüzgârı 3B Tüneli (COĞ.9.3.2).
 * Wires Three.js WebGL scene3d, live 60 FPS 2D adiabatic SVGs, interactive 3D sensor probe,
 * minimalist jewel-dot hotspots, on-demand icon rail, and 4-stage COĞ.9.3.2 tasks.
 */

import { createMeteoTunnelScene } from './scene3d.js';
import { createDiagrams2D } from './diagrams_2d.js';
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

function syncRangeVisual(el) {
  if (!el) return;
  el.style.setProperty('--control-value', String(el.value));
  el.style.setProperty('--attr-min', String(el.min !== '' ? el.min : 0));
  el.style.setProperty('--attr-max', String(el.max !== '' ? el.max : 100));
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
  if (!metaResp.ok) {
    throw new Error(`sim_meta.json yüklenemedi (HTTP ${metaResp.status}).`);
  }
  const meta = await metaResp.json();

  const binFile = meta.binaryFile || 'sim_data.vdem';
  onProgress?.(48, `3B arazi ve rüzgâr tüneli paketi (${binFile}) yükleniyor…`);
  const binResp = await fetch(`./data/${binFile}`, { cache: 'no-cache' });
  if (!binResp.ok || binResp.status === 204) {
    throw new Error(`${binFile} okunamadı (HTTP ${binResp.status}).`);
  }
  const buffer = await binResp.arrayBuffer();
  if (!buffer || buffer.byteLength === 0) {
    throw new Error(`${binFile} boş döndü (0 bayt).`);
  }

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

    // Left minimal icon rail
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

    // Bottom single experiment capsules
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
  let probeX = -2.4;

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

  // 1. Live 2D Atmospheric SVGs & Probe Telemetry Binder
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
    if (!list.some((c) => c.id === activeCameraPreset)) {
      activeCameraPreset = list[0].id;
    }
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

  function syncProbeSliders(x) {
    const val = Math.max(-10.5, Math.min(10.5, Number(x) || 0));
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
    if (!Number.isFinite(sx) || !Number.isFinite(sy) || sx < 52 || sx > rect.width - padRight || sy < 52 || sy > rect.height - 76) {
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
      syncProbeSliders(data.probeX ?? data.x);
    }
    diagrams.updateProbe(data);
    renderFloatingProbePill(data);
    progression.updateProbe(data);
  }

  function applyProbeX(x) {
    syncProbeSliders(x);
    sceneApi?.setProbeX?.(probeX);
    const data = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
    if (data) handleProbeUpdate(data);
  }

  function applyOrographicParams(partial) {
    oroParams = { ...oroParams, ...partial };
    oroParams.mountainHeightM = Math.max(800, Math.min(3200, Math.round(Number(oroParams.mountainHeightM))));
    oroParams.seaTempC = Math.max(4, Math.min(28, Math.round(Number(oroParams.seaTempC))));
    oroParams.humidityPct = Math.max(45, Math.min(98, Math.round(Number(oroParams.humidityPct))));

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
    frontParams.coldTempC = Math.max(-6, Math.min(14, Math.round(Number(frontParams.coldTempC))));
    frontParams.warmTempC = Math.max(14, Math.min(34, Math.round(Number(frontParams.warmTempC))));
    frontParams.humidityPct = Math.max(45, Math.min(98, Math.round(Number(frontParams.humidityPct))));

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
    convParams.groundTempC = Math.max(18, Math.min(42, Math.round(Number(convParams.groundTempC))));
    convParams.humidityPct = Math.max(35, Math.min(95, Math.round(Number(convParams.humidityPct))));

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

  function setSceneMode(nextMode, { focusPreset = null, durationMs = 700 } = {}) {
    const mode = nextMode === 'cephe' || nextMode === 'yukselim' ? nextMode : 'orografik';
    const modeChanged = mode !== activeMode;
    activeMode = mode;

    dom.appShell?.setAttribute('data-scene-mode', mode);
    dom.modeTabs.forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.mode === mode));
    });

    if (dom.capsuleOrografik) dom.capsuleOrografik.hidden = mode !== 'orografik';
    if (dom.capsuleCephe) dom.capsuleCephe.hidden = mode !== 'cephe';
    if (dom.capsuleYukselim) dom.capsuleYukselim.hidden = mode !== 'yukselim';

    // Show only mode-appropriate layers in Katmanlar popover
    dom.layerBtns.forEach((btn) => {
      const only = btn.dataset.onlyMode;
      if (only) btn.hidden = only !== mode;
    });

    if (modeChanged) {
      closeHotspotPopover();
      closeRailPopovers();
      activeCameraPreset = focusPreset || 'isometric';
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

    const pData = sceneApi?.getProbeData?.() || sceneApi?.getProbeReading?.();
    if (pData) handleProbeUpdate(pData);
    renderProjectedHotspots(lastProjectedHotspots);
  }

  // 2. COĞ.9.3.2 Guided Progression Controller (Tab 2 of Single Inspector)
  const progression = createProgressionController({
    mountEl: dom.progressionMount,
    modeBadgeEl: dom.modeProgressBadge,
    tabBadgeEl: dom.tabProgressBadge,
    bannerEl: dom.taskTargetBanner,
    bannerTextEl: dom.taskTargetText,
    onSetSceneMode: (mode) => setSceneMode(mode),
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
      setSceneMode('orografik', { focusPreset: 'windward_rain' });
      applyOrographicParams({ mountainHeightM: 2400, seaTempC: 16, humidityPct: 85 });
      applyProbeX(-8.2);
    },
    onSetupStage2: () => {
      setSceneMode('orografik', { focusPreset: 'fohn_leeward' });
      applyOrographicParams({ mountainHeightM: 1200, seaTempC: 16, humidityPct: 60 });
      applyProbeX(7.5);
    },
    onApplyFohnSample: () => {
      setSceneMode('orografik', { focusPreset: 'fohn_leeward' });
      applyOrographicParams({ mountainHeightM: 2600, seaTempC: 16, humidityPct: 86 });
      applyProbeX(7.5);
      announce('Örnek güçlü Föhn ayarı (2600 m, %86 nem) uygulandı.');
    },
    onSetupStage4: () => {
      setSceneMode('yukselim', { focusPreset: 'cb_anvil' });
      applyConvectiveParams({ groundTempC: 24, humidityPct: 52 });
      applyProbeX(0.0);
    },
    onApplyConvectiveSample: () => {
      setSceneMode('yukselim', { focusPreset: 'cb_anvil' });
      applyConvectiveParams({ groundTempC: 35, humidityPct: 78 });
      applyProbeX(0.0);
      announce('Örnek Kırkikindi ayarı (35 °C zemin, %78 nem) uygulandı.');
    },
    onMoveProbeToLcl: () => {
      setSceneMode('orografik');
      applyProbeX(-2.2);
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
    const padBottom = 78;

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

  // Sync initial UI state
  [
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
  setSceneMode('orografik', { focusPreset: 'isometric', durationMs: 0 });
  applyProbeX(-2.4);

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

  // 3-Regime Top Switcher
  dom.modeTabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = btn.dataset.mode;
      setSceneMode(next);
      announce(`${btn.textContent.trim()} rejimine geçildi.`);
    });
  });

  // Top-right Görevler & Veri + Single Inspector Tabs
  dom.btnTopTasks?.addEventListener('click', () => {
    setInspectorTab(inspectorOpen && inspectorTab === 'tasks' ? 'data' : 'tasks');
  });
  dom.btnToggleInspector?.addEventListener('click', () => setInspectorOpen(!inspectorOpen));
  dom.btnCollapseInspector?.addEventListener('click', () => setInspectorOpen(false));
  dom.tabInspectorData?.addEventListener('click', () => setInspectorTab('data'));
  dom.tabInspectorTasks?.addEventListener('click', () => setInspectorTab('tasks'));

  // Left Icon Rail Popovers & Actions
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

  // Mode 1 Bottom Capsule Sliders
  dom.sliderMtn?.addEventListener('input', (e) => applyOrographicParams({ mountainHeightM: Number(e.target.value) }));
  dom.sliderSeaT?.addEventListener('input', (e) => applyOrographicParams({ seaTempC: Number(e.target.value) }));
  dom.sliderOroRh?.addEventListener('input', (e) => applyOrographicParams({ humidityPct: Number(e.target.value) }));
  dom.sliderProbeOro?.addEventListener('input', (e) => applyProbeX(Number(e.target.value)));

  // Mode 2 Bottom Capsule Sliders
  dom.sliderColdT?.addEventListener('input', (e) => applyFrontalParams({ coldTempC: Number(e.target.value) }));
  dom.sliderWarmT?.addEventListener('input', (e) => applyFrontalParams({ warmTempC: Number(e.target.value) }));
  dom.sliderFrontRh?.addEventListener('input', (e) => applyFrontalParams({ humidityPct: Number(e.target.value) }));
  dom.sliderProbeFront?.addEventListener('input', (e) => applyProbeX(Number(e.target.value)));

  // Mode 3 Bottom Capsule Sliders
  dom.sliderGroundT?.addEventListener('input', (e) => applyConvectiveParams({ groundTempC: Number(e.target.value) }));
  dom.sliderConvRh?.addEventListener('input', (e) => applyConvectiveParams({ humidityPct: Number(e.target.value) }));
  dom.sliderProbeConv?.addEventListener('input', (e) => applyProbeX(Number(e.target.value)));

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
    if (dom.iconRailWrap && !dom.iconRailWrap.contains(event.target)) {
      closeRailPopovers();
    }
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

    if (pick?.hit && pick.featureId) {
      openHotspotPopover(pick.featureId);
    }
  });

  // Keyboard Shortcuts (1-3, Left/Right probe nudge, R, L, ?, Esc)
  window.addEventListener('keydown', (event) => {
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

    if (event.key === 'Escape') {
      closeHotspotPopover();
      closeRailPopovers();
      setShortcutsOpen(false);
    } else if (event.key === '1') {
      setSceneMode('orografik');
    } else if (event.key === '2') {
      setSceneMode('cephe');
    } else if (event.key === '3') {
      setSceneMode('yukselim');
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      applyProbeX(probeX - 0.8);
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      applyProbeX(probeX + 0.8);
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

  // Expose diagnostic & E2E handle
  const appHandle = {
    meta,
    sceneApi,
    diagrams,
    progression,
    setSceneMode,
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
