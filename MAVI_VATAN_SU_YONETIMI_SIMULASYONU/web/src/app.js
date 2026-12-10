/**
 * app.js — Minimalist Dual-Mode Application Controller for
 * Mavi Vatan Deniz Yetki Alanları & Sınıraşan Sular Laboratuvarı (COĞ.11.3.2).
 * Implements an uncluttered museum-instrument HUD (>= 84% unobstructed 3D viewport):
 *   - Slim 42px top bar (title | dual mode switch | Görevler + Veri + ?)
 *   - Top-left 40px vertical icon rail with on-demand Kamera & Katmanlar popovers
 *   - Single collapsible top-right inspector (Tab 1: Kesit & Veri | Tab 2: Görevler)
 *   - One clean bottom centered experiment capsule
 *   - Minimalist 14px translucent jewel-dot 3D hotspots (hover shows label, click opens popover)
 */

import { createDualWaterScene } from './scene3d.js';
import { createDiagrams2D } from './diagrams_2d.js';
import { createProgressionController, resolveHotspotInfo } from './progression.js';

const CAMERA_PRESETS = {
  mavi_vatan: [
    { id: 'isometric', label: '3/4 Genel Bakış' },
    { id: 'shelf_cutaway', label: 'Batimetri Kesiti' },
    { id: 'territorial_top', label: 'Kuşbakışı (Mil)' },
    { id: 'drilling_vessel', label: 'Sondaj & Enerji' },
    { id: 'island_corridor', label: 'Ada & Koridor' },
  ],
  sinirasan: [
    { id: 'isometric', label: '3/4 Havza Görünümü' },
    { id: 'dam_hes', label: 'Baraj & HES' },
    { id: 'border_downstream', label: 'Sınır & Aşağı Çığır' },
    { id: 'kktc_pipeline', label: 'KKTC Su Hattı' },
    { id: 'basin_top', label: 'Havza Kuşbakışı' },
  ],
};

const MARITIME_ZONE_IDS = new Set([
  'ic_sular',
  'kara_sulari',
  'bitisik_bolge',
  'kita_sahanligi',
  'meb',
  'acik_deniz',
]);

const PIN_COLORS = {
  ic_sular: '#0f766e',
  kara_sulari: '#0284c7',
  bitisik_bolge: '#0891b2',
  kita_sahanligi: '#d97706',
  sondaj_gemisi: '#d97706',
  meb: '#2563eb',
  acik_deniz: '#1e3a5f',
  baraj_hes: '#0284c7',
  sulama_ovasi: '#2b7a4b',
  sinir_hatti: '#c8332b',
  asagi_cigir: '#0f766e',
  kktc_hatti: '#0284c7',
};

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
  onProgress?.(18, 'Simülasyon metaverisi (sim_meta.json) okunuyor…');
  const metaResp = await fetch('./data/sim_meta.json', { cache: 'no-cache' });
  if (!metaResp.ok) {
    throw new Error(`sim_meta.json yüklenemedi (HTTP ${metaResp.status}).`);
  }
  const meta = await metaResp.json();

  const binFile = meta.binaryFile || 'sim_data.vdem';
  onProgress?.(46, `Batimetri ve havza paketi (${binFile}) yükleniyor…`);
  const binResp = await fetch(`./data/${binFile}`, { cache: 'no-cache' });
  if (!binResp.ok || binResp.status === 204) {
    throw new Error(`${binFile} okunamadı (HTTP ${binResp.status}).`);
  }
  const buffer = await binResp.arrayBuffer();
  if (!buffer || buffer.byteLength === 0) {
    throw new Error(`${binFile} boş döndü (0 bayt).`);
  }

  onProgress?.(78, '3B WebGL deniz yetki alanları ve havza modeli hazırlanıyor…');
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

    // Top slim bar
    btnSceneMaritime: document.getElementById('btn-scene-maritime'),
    btnSceneBasin: document.getElementById('btn-scene-basin'),
    btnTopTasks: document.getElementById('btn-top-tasks'),
    modeProgressBadge: document.getElementById('mode-progress-badge'),
    btnToggleInspector: document.getElementById('btn-toggle-inspector'),
    btnShortcuts: document.getElementById('btn-shortcuts'),
    shortcutsPopover: document.getElementById('shortcuts-popover'),
    btnCloseShortcuts: document.getElementById('btn-close-shortcuts'),

    // Top-left minimal icon rail & popovers
    iconRailWrap: document.getElementById('icon-rail-wrap'),
    iconRailToolbar: document.querySelector('#icon-rail-wrap [role="toolbar"]'),
    btnRailCamera: document.getElementById('btn-rail-camera'),
    btnRailLayers: document.getElementById('btn-rail-layers'),
    btnResetCamera: document.getElementById('btn-reset-camera'),
    btnToggleLabelText: document.getElementById('btn-toggle-label-text'),
    popoverCamera: document.getElementById('popover-camera'),
    popoverLayers: document.getElementById('popover-layers'),
    cameraButtonsMount: document.getElementById('camera-buttons-mount'),
    layersMaritime: document.getElementById('layers-maritime'),
    layersBasin: document.getElementById('layers-basin'),
    layerBtns: Array.from(document.querySelectorAll('.layer-pill[data-layer]')),

    // Single top-right collapsible inspector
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
    metricsMaritime: document.getElementById('metrics-maritime'),
    metricsBasin: document.getElementById('metrics-basin'),
    mvNmVal: document.getElementById('mv-nm-val'),
    mvCorridorVal: document.getElementById('mv-corridor-val'),
    mvShelfVal: document.getElementById('mv-shelf-val'),
    rightsTabs: document.getElementById('rights-tabs'),
    rightsGrid: document.getElementById('rights-grid'),
    bsHesVal: document.getElementById('bs-hes-val'),
    bsBorderQ: document.getElementById('bs-border-q'),
    bsKktcVal: document.getElementById('bs-kktc-val'),
    pilEcoVal: document.getElementById('pil-eco-val'),
    pilEcoBar: document.getElementById('pil-eco-bar'),
    pilEnvVal: document.getElementById('pil-env-val'),
    pilEnvBar: document.getElementById('pil-env-bar'),
    pilPolVal: document.getElementById('pil-pol-val'),
    pilPolBar: document.getElementById('pil-pol-bar'),
    pilSocVal: document.getElementById('pil-soc-val'),
    pilSocBar: document.getElementById('pil-soc-bar'),
    progressionMount: document.getElementById('progression-mount'),

    // Single bottom experiment capsule
    capsuleMaritime: document.getElementById('capsule-maritime'),
    capsuleBasin: document.getElementById('capsule-basin'),
    sliderNm: document.getElementById('slider-nm'),
    valNm: document.getElementById('val-nm'),
    nmPresetBtns: Array.from(document.querySelectorAll('.nm-preset-row .mini-chip')),
    capCorridorChip: document.getElementById('cap-corridor-chip'),
    cursorElevWrap: document.getElementById('cursor-elev-wrap'),
    cursorElevLabel: document.getElementById('cursor-elev-label'),
    cursorElevVal: document.getElementById('cursor-elev-val'),
    btnScenCrisis: document.getElementById('btn-scen-crisis'),
    btnScenSustain: document.getElementById('btn-scen-sustain'),
    btnIrrigSalma: document.getElementById('btn-irrig-salma'),
    btnIrrigDamla: document.getElementById('btn-irrig-damla'),
    btnKktcToggle: document.getElementById('btn-kktc-toggle'),
    btnToggleBasinSliders: document.getElementById('btn-toggle-basin-sliders'),
    basinSlidersRow: document.getElementById('basin-sliders-row'),
    sliderDam: document.getElementById('slider-dam'),
    valDam: document.getElementById('val-dam'),
    sliderIrrig: document.getElementById('slider-irrig'),
    valIrrig: document.getElementById('val-irrig'),
    sliderClimate: document.getElementById('slider-climate'),
    valClimate: document.getElementById('val-climate'),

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
    console.error('[MaviVatan] Veri yükleme hatası:', err);
    if (dom.loadingOverlay) {
      dom.loadingOverlay.classList.add('is-hidden');
      dom.loadingOverlay.hidden = true;
    }
    if (dom.errorOverlay) dom.errorOverlay.hidden = false;
    if (dom.errorMessage) dom.errorMessage.textContent = err?.message || 'Veri dosyaları yüklenemedi.';
    return;
  }

  // Application State
  let activeMode = 'mavi_vatan';
  let activeCameraPreset = 'isometric';
  let territorialNm = 6;
  let showLabelText = false; // Minimalist default: jewel dots only; hover reveals title
  let inspectorOpen = true;
  let inspectorTab = 'data'; // 'data' | 'tasks'
  let waterParams = {
    damPct: 45,
    irrigPct: 30,
    dripMode: false,
    climatePct: 100,
    kktcActive: true,
  };
  const layerState = {
    icSular: true,
    karaSulari: true,
    bitisikBolge: true,
    kitaSahanligi: true,
    meb: true,
    oceanSurface: true,
    borderLine: true,
    kktcPipeline: true,
    irrigationOverlay: true,
    flowArrows: true,
    labels: true,
  };

  let openHotspotId = null;
  let isTargetMode = false;
  const hotspotPinMap = new Map();
  let lastProjectedHotspots = [];
  let sceneApi = null;

  // 1. Live 2D SVG Diagrams & Telemetry Binder
  const diagrams = createDiagrams2D({
    mountEl: dom.diagram2dMount,
    headerEls: {
      badge: dom.diagBadge,
      heading: dom.diagHeading,
      statusPill: dom.diagStatusPill,
    },
    maritimeEls: {
      nmVal: dom.mvNmVal,
      corridorVal: dom.mvCorridorVal,
      shelfVal: dom.mvShelfVal,
      rightsTabs: dom.rightsTabs,
      rightsGrid: dom.rightsGrid,
    },
    basinEls: {
      hesVal: dom.bsHesVal,
      borderQ: dom.bsBorderQ,
      kktcVal: dom.bsKktcVal,
      ecoVal: dom.pilEcoVal,
      ecoBar: dom.pilEcoBar,
      envVal: dom.pilEnvVal,
      envBar: dom.pilEnvBar,
      polVal: dom.pilPolVal,
      polBar: dom.pilPolBar,
      socVal: dom.pilSocVal,
      socBar: dom.pilSocBar,
    },
    meta,
  });

  // Helper: Rail Popovers (Kamera / Katmanlar)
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

  // Helper: Label Text Expansion Toggle (default OFF -> sleek jewel dots!)
  function setLabelsExpanded(expanded) {
    showLabelText = Boolean(expanded);
    dom.appShell?.classList.toggle('labels-expanded', showLabelText);
    dom.btnToggleLabelText?.setAttribute('aria-pressed', String(showLabelText));
    renderProjectedHotspots(lastProjectedHotspots);
  }

  // Helper: Inspector Collapse & Tab Switch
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

  // Helper: Hotspot Info Popover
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

    hotspotPinMap.forEach((el, id) => {
      el.classList.toggle('is-selected', id === info.id);
    });

    if (activeMode === 'mavi_vatan' && MARITIME_ZONE_IDS.has(info.id)) {
      diagrams.selectZone(info.id);
    }
    announce(`${info.label} bilgi kartı açıldı.`);
  }

  // Helper: Render Camera Preset Buttons inside On-Demand Popover
  function renderCameraButtons() {
    if (!dom.cameraButtonsMount) return;
    const list = CAMERA_PRESETS[activeMode] || CAMERA_PRESETS.mavi_vatan;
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

  function applyMaritimeNm(nm) {
    const val = Math.max(3, Math.min(12, Math.round(Number(nm) || 6)));
    territorialNm = val;
    if (dom.sliderNm) {
      dom.sliderNm.value = String(val);
      dom.sliderNm.setAttribute('aria-valuetext', `${val} Deniz Mili`);
      syncRangeVisual(dom.sliderNm);
    }
    if (dom.valNm) dom.valNm.textContent = `${val} Mil`;
    dom.nmPresetBtns.forEach((btn) => {
      btn.setAttribute('aria-pressed', String(Number(btn.dataset.nm) === val));
    });

    sceneApi?.setTerritorialNm?.(val);
    const metrics = sceneApi?.getMaritimeMetrics?.() || sceneApi?.getMaritimeState?.() || { territorial_nm: val };
    diagrams.updateMaritime(metrics);
    progression.updateMaritime(val);

    // Sync live corridor chip right inside bottom capsule
    const pct = Math.round(
      Number(metrics?.semi_enclosed_high_seas_pct ?? metrics?.highSeasPct ?? Math.max(22, 91.8 - val * 5.28))
    );
    if (dom.capCorridorChip) {
      const strong = dom.capCorridorChip.querySelector('strong');
      if (strong) {
        strong.textContent = `%${pct}`;
        strong.style.color = pct < 35 ? '#9f2f2d' : pct < 50 ? '#8f5c00' : '#0b6e75';
      }
    }
  }

  function applyWaterParams(partial) {
    waterParams = { ...waterParams, ...partial };
    waterParams.damPct = Math.max(10, Math.min(80, Math.round(Number(waterParams.damPct))));
    waterParams.irrigPct = Math.max(5, Math.min(60, Math.round(Number(waterParams.irrigPct))));
    waterParams.climatePct = Math.max(65, Math.min(130, Math.round(Number(waterParams.climatePct))));
    waterParams.dripMode = Boolean(waterParams.dripMode);
    waterParams.kktcActive = Boolean(waterParams.kktcActive);

    if (dom.sliderDam) {
      dom.sliderDam.value = String(waterParams.damPct);
      dom.sliderDam.setAttribute('aria-valuetext', `%${waterParams.damPct} baraj tutma`);
      syncRangeVisual(dom.sliderDam);
    }
    if (dom.valDam) dom.valDam.textContent = `%${waterParams.damPct}`;

    if (dom.sliderIrrig) {
      dom.sliderIrrig.value = String(waterParams.irrigPct);
      dom.sliderIrrig.setAttribute('aria-valuetext', `%${waterParams.irrigPct} tarımsal sulama`);
      syncRangeVisual(dom.sliderIrrig);
    }
    if (dom.valIrrig) dom.valIrrig.textContent = `%${waterParams.irrigPct}`;

    if (dom.sliderClimate) {
      dom.sliderClimate.value = String(waterParams.climatePct);
      dom.sliderClimate.setAttribute('aria-valuetext', `%${waterParams.climatePct} yağış`);
      syncRangeVisual(dom.sliderClimate);
    }
    if (dom.valClimate) dom.valClimate.textContent = `%${waterParams.climatePct}`;

    dom.btnIrrigSalma?.setAttribute('aria-pressed', String(!waterParams.dripMode));
    dom.btnIrrigDamla?.setAttribute('aria-pressed', String(waterParams.dripMode));
    dom.btnKktcToggle?.setAttribute('aria-pressed', String(waterParams.kktcActive));

    layerState.kktcPipeline = waterParams.kktcActive;
    sceneApi?.setLayerVisibility?.({ kktcPipeline: waterParams.kktcActive });

    sceneApi?.setWaterParams?.(waterParams);
    const bal = sceneApi?.getWaterBalance?.() || sceneApi?.getBasinState?.() || null;
    if (bal) {
      diagrams.updateBasin(bal);
      progression.updateBasinBalance(bal);
    }
  }

  function setSceneMode(nextMode, { focusPreset = null, durationMs = 700 } = {}) {
    const mode = nextMode === 'sinirasan' ? 'sinirasan' : 'mavi_vatan';
    const modeChanged = mode !== activeMode;
    activeMode = mode;
    const isMV = mode === 'mavi_vatan';

    dom.appShell?.setAttribute('data-scene-mode', mode);
    dom.btnSceneMaritime?.setAttribute('aria-pressed', String(isMV));
    dom.btnSceneBasin?.setAttribute('aria-pressed', String(!isMV));

    if (dom.capsuleMaritime) dom.capsuleMaritime.hidden = !isMV;
    if (dom.capsuleBasin) dom.capsuleBasin.hidden = isMV;
    if (dom.layersMaritime) dom.layersMaritime.hidden = !isMV;
    if (dom.layersBasin) dom.layersBasin.hidden = isMV;
    if (dom.metricsMaritime) dom.metricsMaritime.hidden = !isMV;
    if (dom.metricsBasin) dom.metricsBasin.hidden = isMV;

    if (modeChanged) {
      closeHotspotPopover();
      closeRailPopovers();
      activeCameraPreset = focusPreset || 'isometric';
    }
    renderCameraButtons();

    sceneApi?.setMode?.(mode, { durationMs });
    if (focusPreset) {
      setCameraPreset(focusPreset, { durationMs });
    } else if (modeChanged) {
      setCameraPreset('isometric', { durationMs });
    }

    diagrams.setMode(mode);
    progression.setActiveSceneMode(mode);

    if (isMV) {
      const m = sceneApi?.getMaritimeMetrics?.() || sceneApi?.getMaritimeState?.();
      if (m) diagrams.updateMaritime(m);
    } else {
      const b = sceneApi?.getWaterBalance?.() || sceneApi?.getBasinState?.();
      if (b) {
        diagrams.updateBasin(b);
        progression.updateBasinBalance(b);
      }
    }

    renderProjectedHotspots(lastProjectedHotspots);
  }

  function applyScenario(scenarioNum) {
    const n = Number(scenarioNum);
    if (n === 1) {
      setSceneMode('mavi_vatan', { focusPreset: 'isometric' });
      applyMaritimeNm(6);
      diagrams.selectZone('kara_sulari');
      announce('Senaryo 1: Mavi Vatan 6 Deniz Mili.');
    } else if (n === 2) {
      setSceneMode('mavi_vatan', { focusPreset: 'territorial_top' });
      applyMaritimeNm(12);
      diagrams.selectZone('meb');
      announce('Senaryo 2: 12 Deniz Mili ve MEB.');
    } else if (n === 3) {
      const p = meta?.basin?.scenarios?.crisis?.params || {
        damPct: 72,
        irrigPct: 48,
        dripMode: false,
        climatePct: 70,
        kktcActive: true,
      };
      setSceneMode('sinirasan', { focusPreset: 'border_downstream' });
      applyWaterParams(p);
      announce('Senaryo 3: Havza su krizi.');
    } else if (n === 4) {
      const p = meta?.basin?.scenarios?.sustainable?.params || {
        damPct: 40,
        irrigPct: 28,
        dripMode: true,
        climatePct: 100,
        kktcActive: true,
      };
      setSceneMode('sinirasan', { focusPreset: 'kktc_pipeline' });
      applyWaterParams(p);
      announce('Senaryo 4: Sürdürülebilir damla sulama ve KKTC Su Hattı.');
    }
  }

  // 2. COĞ.11.3.2 Guided Progression Controller (inside Inspector Tab 2)
  const progression = createProgressionController({
    mountEl: dom.progressionMount,
    modeBadgeEl: dom.modeProgressBadge,
    tabBadgeEl: dom.tabProgressBadge,
    bannerEl: dom.taskTargetBanner,
    bannerTextEl: dom.taskTargetText,
    onSetSceneMode: (mode) => setSceneMode(mode),
    onFocusPreset: (presetId) => setCameraPreset(presetId, { durationMs: 650 }),
    onOpenHotspot: (hid) => openHotspotPopover(hid),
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
    onSetupMission2: () => {
      setSceneMode('mavi_vatan', { focusPreset: 'territorial_top' });
      applyMaritimeNm(6);
    },
    onSetupMission4Drought: () => {
      const crisis = meta?.basin?.scenarios?.crisis?.params || {
        damPct: 72,
        irrigPct: 48,
        dripMode: false,
        climatePct: 70,
        kktcActive: true,
      };
      setSceneMode('sinirasan', { focusPreset: 'isometric' });
      applyWaterParams(crisis);
      if (dom.basinSlidersRow) {
        dom.basinSlidersRow.hidden = false;
        dom.btnToggleBasinSliders?.setAttribute('aria-expanded', 'true');
      }
    },
    onApplyBalancedPlan: () => {
      const target = meta?.basin?.scenarios?.droughtSustainable?.params || {
        damPct: 42,
        irrigPct: 30,
        dripMode: true,
        climatePct: 70,
        kktcActive: true,
      };
      setSceneMode('sinirasan');
      applyWaterParams(target);
      announce('Kurak yıl dengeli su yönetimi planı (Damla Sulama) uygulandı.');
    },
    onAnnounce: announce,
    onSwitchStudyMode: (nextMode) => {
      setInspectorTab(nextMode === 'task' ? 'tasks' : 'data');
    },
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
      btn.style.setProperty('--pin-color', PIN_COLORS[item.id] || '#0b6e75');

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
    const padRight = inspectorOpen ? 302 : 24;
    const padTop = 58;
    const padBottom = activeMode === 'sinirasan' ? 98 : 66;

    const seenIds = new Set();
    const visiblePins = [];

    for (const item of items) {
      if (!item || !item.id) continue;
      seenIds.add(item.id);
      const pinEl = getOrCreateHotspotPin(item);
      const itemMode = item.mode || resolveHotspotInfo(item.id)?.mode || activeMode;
      const inActiveMode = itemMode === activeMode;
      const isKktcHidden = item.id === 'kktc_hatti' && !waterParams.kktcActive;

      const xRaw = Number(item.x ?? item.screenX);
      const yRaw = Number(item.y ?? item.screenY);
      const isVisible =
        showDots &&
        inActiveMode &&
        !isKktcHidden &&
        Boolean(item.visible) &&
        Number.isFinite(xRaw) &&
        Number.isFinite(yRaw) &&
        xRaw >= padLeft - 20 &&
        xRaw <= rect.width - padRight + 20 &&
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

    // 4-iteration overlap repulsion (tight for jewel dots, full box when labels expanded)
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

  // 4. Create Three.js Dual-Mode Scene
  try {
    sceneApi = createDualWaterScene(dom.webglContainer, {
      meta,
      buffer,
      onHotspotsUpdate: (projected) => renderProjectedHotspots(projected),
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
    console.error('[MaviVatan] WebGL sahne başlatma hatası:', err);
    if (dom.loadingOverlay) {
      dom.loadingOverlay.classList.add('is-hidden');
      dom.loadingOverlay.hidden = true;
    }
    if (dom.errorOverlay) dom.errorOverlay.hidden = false;
    if (dom.errorMessage) dom.errorMessage.textContent = `WebGL 3B motoru başlatılamadı: ${err?.message || err}`;
    return;
  }

  // Initialize controls and sync initial state
  [dom.sliderNm, dom.sliderDam, dom.sliderIrrig, dom.sliderClimate].forEach(syncRangeVisual);
  setupRovingToolbar(dom.iconRailToolbar);
  renderCameraButtons();
  sceneApi.setLayerVisibility?.(layerState);
  applyMaritimeNm(6);
  applyWaterParams(waterParams);
  setLabelsExpanded(false);
  setSceneMode('mavi_vatan', { focusPreset: 'isometric', durationMs: 0 });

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

  // Dual Scene Mode Switcher
  dom.btnSceneMaritime?.addEventListener('click', () => {
    setSceneMode('mavi_vatan');
    announce('Mod 1: Mavi Vatan Deniz Yetki Alanları sahnesine geçildi.');
  });
  dom.btnSceneBasin?.addEventListener('click', () => {
    setSceneMode('sinirasan');
    announce('Mod 2: Sınıraşan Sular ve KKTC Su Hattı sahnesine geçildi.');
  });

  // Top-right Görevler & Veri buttons + Single Inspector Tabs
  dom.btnTopTasks?.addEventListener('click', () => {
    if (inspectorOpen && inspectorTab === 'tasks') {
      setInspectorTab('data');
    } else {
      setInspectorTab('tasks');
    }
  });
  dom.btnToggleInspector?.addEventListener('click', () => setInspectorOpen(!inspectorOpen));
  dom.btnCollapseInspector?.addEventListener('click', () => setInspectorOpen(false));
  dom.tabInspectorData?.addEventListener('click', () => setInspectorTab('data'));
  dom.tabInspectorTasks?.addEventListener('click', () => setInspectorTab('tasks'));

  // Top-left Icon Rail Buttons & On-Demand Popovers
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
    announce(showLabelText ? '3B etiket isimleri gösteriliyor.' : '3B etiket isimleri gizlendi (yalnızca noktalar).');
  });

  dom.iconRailWrap?.querySelectorAll('[data-close-rail-popover]').forEach((btn) => {
    btn.addEventListener('click', closeRailPopovers);
  });

  // Camera Presets inside Popover
  dom.cameraButtonsMount?.addEventListener('click', (event) => {
    const btn = event.target.closest('button[data-camera]');
    if (!btn) return;
    setCameraPreset(btn.dataset.camera, { durationMs: 650 });
    closeRailPopovers();
  });

  // Layer Visibility Pills inside Popover
  dom.layerBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      const key = btn.dataset.layer;
      if (!key) return;
      const nextVal = !layerState[key];
      layerState[key] = nextVal;
      dom.layerBtns.forEach((other) => {
        if (other.dataset.layer === key) other.setAttribute('aria-pressed', String(nextVal));
      });
      sceneApi?.setLayerVisibility?.({ [key]: nextVal });
      if (key === 'labels') renderProjectedHotspots(lastProjectedHotspots);
    });
  });

  // Mode 1 Bottom Capsule: Territorial Sea NM Slider + Quick Chips
  dom.sliderNm?.addEventListener('input', (event) => applyMaritimeNm(event.target.value));
  dom.nmPresetBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      applyMaritimeNm(Number(btn.dataset.nm));
      announce(`Kara suları genişliği ${btn.dataset.nm} deniz miline ayarlandı.`);
    });
  });

  // Mode 2 Bottom Capsule: Crisis/Sustain + Salma/Damla + KKTC + Compact Sliders
  dom.btnScenCrisis?.addEventListener('click', () => {
    const p = meta?.basin?.scenarios?.crisis?.params || {
      damPct: 72,
      irrigPct: 48,
      dripMode: false,
      climatePct: 70,
      kktcActive: true,
    };
    applyWaterParams(p);
    announce('Su Krizi senaryosu yüklendi.');
  });
  dom.btnScenSustain?.addEventListener('click', () => {
    const p = meta?.basin?.scenarios?.sustainable?.params || {
      damPct: 40,
      irrigPct: 28,
      dripMode: true,
      climatePct: 100,
      kktcActive: true,
    };
    applyWaterParams(p);
    announce('Sürdürülebilir su yönetimi senaryosu yüklendi.');
  });

  dom.btnIrrigSalma?.addEventListener('click', () => applyWaterParams({ dripMode: false }));
  dom.btnIrrigDamla?.addEventListener('click', () => applyWaterParams({ dripMode: true }));
  dom.btnKktcToggle?.addEventListener('click', () => applyWaterParams({ kktcActive: !waterParams.kktcActive }));

  dom.btnToggleBasinSliders?.addEventListener('click', () => {
    if (!dom.basinSlidersRow) return;
    const nextHidden = !dom.basinSlidersRow.hidden;
    dom.basinSlidersRow.hidden = nextHidden;
    dom.btnToggleBasinSliders.setAttribute('aria-expanded', String(!nextHidden));
  });

  dom.sliderDam?.addEventListener('input', (e) => applyWaterParams({ damPct: Number(e.target.value) }));
  dom.sliderIrrig?.addEventListener('input', (e) => applyWaterParams({ irrigPct: Number(e.target.value) }));
  dom.sliderClimate?.addEventListener('input', (e) => applyWaterParams({ climatePct: Number(e.target.value) }));

  // Hotspot Popover, Task Banner & Shortcuts Popover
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

  // Click outside closes rail popovers cleanly
  document.addEventListener('pointerdown', (event) => {
    if (dom.iconRailWrap && !dom.iconRailWrap.contains(event.target)) {
      closeRailPopovers();
    }
  });

  // 3D Canvas Click Picking (ignoring camera orbit drags > 6px) + Subtle Hover Elevation Readout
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

  let lastHoverTs = 0;
  dom.webglContainer.addEventListener('pointermove', (event) => {
    const now = performance.now();
    if (now - lastHoverTs < 70) return;
    lastHoverTs = now;
    if (event.buttons !== 0 || activeMode !== 'mavi_vatan') return;

    const pick = sceneApi?.pickAtClientPoint?.(event.clientX, event.clientY);
    if (pick?.hit && (Number.isFinite(pick.elevationM) || Number.isFinite(pick.depthM))) {
      const elev = Number.isFinite(pick.elevationM) ? pick.elevationM : -Number(pick.depthM);
      if (dom.cursorElevWrap) dom.cursorElevWrap.hidden = false;
      if (dom.cursorElevLabel) dom.cursorElevLabel.textContent = elev < 0 ? 'Derinlik' : 'Yükselti';
      if (dom.cursorElevVal) dom.cursorElevVal.textContent = `${elev >= 0 ? '+' : ''}${Math.round(elev)} m`;
    } else if (dom.cursorElevWrap) {
      dom.cursorElevWrap.hidden = true;
    }
  });

  dom.webglContainer.addEventListener('pointerleave', () => {
    if (dom.cursorElevWrap) dom.cursorElevWrap.hidden = true;
  });

  // Global Keyboard Shortcuts (1-4, M, R, L, ?, Esc)
  window.addEventListener('keydown', (event) => {
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

    if (event.key === 'Escape') {
      closeHotspotPopover();
      closeRailPopovers();
      setShortcutsOpen(false);
    } else if (event.key >= '1' && event.key <= '4') {
      applyScenario(Number(event.key));
    } else if (event.key === 'm' || event.key === 'M') {
      setSceneMode(activeMode === 'mavi_vatan' ? 'sinirasan' : 'mavi_vatan');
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

  // Expose diagnostic & E2E handle (both names preserved cleanly)
  const appHandle = {
    meta,
    sceneApi,
    diagrams,
    progression,
    setSceneMode,
    applyScenario,
    applyMaritimeNm,
    applyWaterParams,
    setCameraPreset,
    setLabelsExpanded,
    setInspectorOpen,
    setInspectorTab,
    openHotspotPopover,
    closeHotspotPopover,
    getState: () => ({
      activeMode,
      activeCameraPreset,
      territorialNm,
      showLabelText,
      inspectorOpen,
      inspectorTab,
      waterParams: { ...waterParams },
      layerState: { ...layerState },
      selectedZone: diagrams.getSelectedZone(),
      studyMode: progression.getStudyMode(),
      completion: progression.getCompletion(),
    }),
  };
  window.__MAVI_VATAN_APP__ = appHandle;
  window.__MV_APP__ = appHandle;
}

initApp();
