/**
 * app.js — Main Interactive Simulation Orchestrator (Minimalist Museum-Instrument HUD)
 * Coordinates data loading, 3D WebGL scene (`scene3d.js`), live 2D `A–A'` cross-section
 * (`cross_section_2d.js`), guided student progression (`progression.js`), timeline scrubbing,
 * on-demand camera/layer popovers, jewel-dot 3D hotspots, and keyboard shortcuts.
 */

import { createValleyScene } from './scene3d.js';
import { createCrossSection2D } from './cross_section_2d.js';
import { createProgressionController, HOTSPOT_INFO } from './progression.js';

const DEFAULT_STAGE_U = {
  1: 0.0,
  2: 11 / 32,
  3: 21 / 32,
  4: 1.0,
};

const STAGE_SUBTITLES = {
  1: '1. Aşama · Gençlik',
  2: '2. Aşama · Geçiş',
  3: '3. Aşama · Olgunluk',
  4: '4. Aşama · İleri Gelişim',
};

const STAGE_CONTEXTS = {
  1: 'Gençlik — Yüksek eğimde derine aşındırma keskin V profilli vadi oluşturur.',
  2: 'Geçiş — Yana aşındırma belirginleşir; vadi tabanı genişleyip alüvyon biriktirir.',
  3: 'Olgunluk — Mendereslerde dış kıyıda aşındırma (çarpak), iç kıyıda birikme (yığınak) gelişir.',
  4: 'İleri Gelişim — Geniş taşkın ovası oluşur; boyun kopmasıyla Menderes Gölü ayrılır.',
};

const PLAY_CYCLE_SECONDS_1X = 14.0;

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

/**
 * Roving-tabindex fallback for role="toolbar" and role="tablist" ONLY when native
 * HTML `focusgroup` is unsupported.
 */
function installFocusgroupFallback() {
  if ('focusGroup' in HTMLElement.prototype) return;

  document.querySelectorAll('[role="toolbar"], [role="tablist"]').forEach((bar) => {
    const isTablist = bar.getAttribute('role') === 'tablist';
    const selector = isTablist ? '[role="tab"]' : 'button:not([hidden])';
    const items = Array.from(bar.querySelectorAll(selector));
    if (!items.length) return;

    const initActive = isTablist
      ? items.findIndex((el) => el.getAttribute('aria-selected') === 'true')
      : 0;
    const startIdx = initActive >= 0 ? initActive : 0;

    items.forEach((btn, idx) => {
      btn.tabIndex = idx === startIdx ? 0 : -1;
    });

    bar.addEventListener('focusin', (e) => {
      if (items.includes(e.target)) {
        items.forEach((btn) => {
          btn.tabIndex = btn === e.target ? 0 : -1;
        });
      }
    });

    bar.addEventListener('keydown', (e) => {
      const idx = items.indexOf(document.activeElement);
      if (idx === -1) return;
      const vertical = bar.getAttribute('aria-orientation') === 'vertical';
      const rtl = getComputedStyle(bar).direction === 'rtl';
      const steps = vertical
        ? { ArrowDown: 1, ArrowUp: -1 }
        : { ArrowRight: rtl ? -1 : 1, ArrowLeft: rtl ? 1 : -1 };

      let nextIdx = null;
      if (e.key in steps) {
        nextIdx = (idx + steps[e.key] + items.length) % items.length;
      } else if (e.key === 'Home') {
        nextIdx = 0;
      } else if (e.key === 'End') {
        nextIdx = items.length - 1;
      }

      if (nextIdx !== null) {
        e.preventDefault();
        items[nextIdx].focus();
        if (isTablist) items[nextIdx].click();
      }
    });
  });
}

/**
 * Sync native `[popover="auto"]` open/close state with trigger `aria-expanded`
 * and provide lightweight fallback when native Popover API is unavailable.
 */
function wireNativePopovers() {
  const nativeSupported = Object.hasOwn(HTMLElement.prototype, 'popover');
  const popovers = Array.from(document.querySelectorAll('[popover]'));

  const syncTrigger = (popEl, isOpen) => {
    if (!popEl?.id) return;
    document
      .querySelectorAll(`[popovertarget="${CSS.escape(popEl.id)}"]:not([popovertargetaction="hide"])`)
      .forEach((btn) => btn.setAttribute('aria-expanded', isOpen ? 'true' : 'false'));
  };

  if (nativeSupported) {
    popovers.forEach((pop) => {
      pop.addEventListener('toggle', (e) => {
        syncTrigger(pop, e.newState === 'open');
      });
    });
    return {
      closeAll: () => {
        popovers.forEach((pop) => {
          if (pop.matches(':popover-open')) {
            try {
              pop.hidePopover();
            } catch {
              // Ignore if already hidden
            }
          }
        });
      },
      toggleById: (id) => {
        const pop = document.getElementById(id);
        if (!pop) return;
        try {
          pop.togglePopover();
        } catch {
          // Ignore
        }
      },
    };
  }

  const closeAll = () => {
    popovers.forEach((pop) => {
      pop.classList.remove(':popover-open');
      syncTrigger(pop, false);
    });
  };

  document.querySelectorAll('[popovertarget]').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const targetId = btn.getAttribute('popovertarget');
      const action = btn.getAttribute('popovertargetaction') || 'toggle';
      const pop = targetId ? document.getElementById(targetId) : null;
      if (!pop) return;
      const wasOpen = pop.classList.contains(':popover-open');
      closeAll();
      if (action === 'show' || (action === 'toggle' && !wasOpen)) {
        pop.classList.add(':popover-open');
        syncTrigger(pop, true);
      }
    });
  });

  document.addEventListener('click', (e) => {
    if (!e.target.closest('[popover]') && !e.target.closest('[popovertarget]')) {
      closeAll();
    }
  });

  return {
    closeAll,
    toggleById: (id) => {
      const pop = document.getElementById(id);
      if (!pop) return;
      const wasOpen = pop.classList.contains(':popover-open');
      closeAll();
      if (!wasOpen) {
        pop.classList.add(':popover-open');
        syncTrigger(pop, true);
      }
    },
  };
}

function resolveStageU(meta) {
  const src = meta?.stageAnchors ?? meta?.stageU ?? meta?.stage_u ?? null;
  if (!src) return { ...DEFAULT_STAGE_U };
  if (Array.isArray(src) && src.length >= 4) {
    return { 1: Number(src[0]), 2: Number(src[1]), 3: Number(src[2]), 4: Number(src[3]) };
  }
  return {
    1: Number(src[1] ?? src['1'] ?? DEFAULT_STAGE_U[1]),
    2: Number(src[2] ?? src['2'] ?? DEFAULT_STAGE_U[2]),
    3: Number(src[3] ?? src['3'] ?? DEFAULT_STAGE_U[3]),
    4: Number(src[4] ?? src['4'] ?? DEFAULT_STAGE_U[4]),
  };
}

function stageFromU(u, stageU) {
  const m12 = 0.5 * (stageU[1] + stageU[2]);
  const m23 = 0.5 * (stageU[2] + stageU[3]);
  const m34 = 0.5 * (stageU[3] + stageU[4]);
  if (u < m12) return 1;
  if (u < m23) return 2;
  if (u < m34) return 3;
  return 4;
}

async function fetchSimulationAssets(onProgress) {
  onProgress?.(25, 'Simülasyon üstverisi yükleniyor…');
  const metaResp = await fetch('./data/sim_meta.json', { cache: 'no-cache' });
  if (!metaResp.ok) {
    throw new Error(`sim_meta.json okunamadı (HTTP ${metaResp.status})`);
  }
  const meta = await metaResp.json();

  onProgress?.(55, '3B yükseklik ve jeomorfoloji verisi yükleniyor…');
  const binUrl = meta?.binaryFile ? `./data/${meta.binaryFile}` : './data/sim_data.vdem';
  const binResp = await fetch(binUrl, { cache: 'no-cache' });
  if (!binResp.ok || binResp.status === 204) {
    throw new Error(`${binUrl} okunamadı (HTTP ${binResp.status})`);
  }
  const buffer = await binResp.arrayBuffer();
  if (!buffer || buffer.byteLength === 0) {
    throw new Error(`${binUrl} boş döndü (0 bayt)`);
  }

  onProgress?.(85, '3B arazi ve su katmanları derleniyor…');
  return { meta, buffer };
}

async function bootstrap() {
  installFocusgroupFallback();
  const popoverMgr = wireNativePopovers();

  // DOM References
  const appShell = document.getElementById('app-shell');
  const webglContainer = document.getElementById('webgl-container');
  const loadingOverlay = document.getElementById('loading-overlay');
  const loadingBarFill = document.getElementById('loading-bar-fill');
  const loadingStatus = document.getElementById('loading-status');
  const errorOverlay = document.getElementById('error-overlay');
  const errorMessage = document.getElementById('error-message');
  const btnRetryLoad = document.getElementById('btn-retry-load');

  const activeStageSubtitle = document.getElementById('active-stage-subtitle');
  const stageContextNote = document.getElementById('stage-context-note');

  const btnModeExplore = document.getElementById('btn-mode-explore');
  const btnModeTask = document.getElementById('btn-mode-task');
  const modeProgressBadge = document.getElementById('mode-progress-badge');
  const collapsedProgressBadge = document.getElementById('collapsed-progress-badge');
  const panelData = document.getElementById('panel-data');
  const panelTasks = document.getElementById('panel-tasks');

  const btnResetCamera = document.getElementById('btn-reset-camera');
  const btnQuickResetCamera = document.getElementById('btn-quick-reset-camera');
  const btnTogglePinLabels = document.getElementById('btn-toggle-pin-labels');
  const cameraButtons = Array.from(document.querySelectorAll('[data-camera]'));
  const viewModeButtons = Array.from(document.querySelectorAll('[data-view-mode]'));
  const highlightLegend = document.getElementById('highlight-legend');
  const layerButtons = Array.from(document.querySelectorAll('[data-layer]'));

  const rightPanel = document.getElementById('right-panel');
  const btnToggleRightPanel = document.getElementById('btn-toggle-right-panel');
  const btnCollapseInspector = document.getElementById('btn-collapse-inspector');
  const crossSectionMount = document.getElementById('cross-section-mount');
  const oxbowLegendEl = document.getElementById('cs-leg-oxbow');
  const telemetryEls = {
    sinuosity: document.getElementById('tel-sinuosity'),
    valleyWidth: document.getElementById('tel-valley-width'),
    slope: document.getElementById('tel-slope'),
    process: document.getElementById('tel-process'),
  };
  const progressionMount = document.getElementById('progression-mount');

  const hotspotLayer = document.getElementById('hotspot-layer');
  const hotspotPopover = document.getElementById('hotspot-popover');
  const hotspotPopStage = document.getElementById('hotspot-pop-stage');
  const hotspotPopTitle = document.getElementById('hotspot-pop-title');
  const hotspotPopDesc = document.getElementById('hotspot-pop-desc');
  const hotspotPopSectionNote = document.getElementById('hotspot-pop-section-note');
  const btnCloseHotspot = document.getElementById('btn-close-hotspot');
  const btnHotspotFocus = document.getElementById('btn-hotspot-focus');
  const btnHotspotGotoStage = document.getElementById('btn-hotspot-goto-stage');

  const taskBanner = document.getElementById('task-target-banner');
  const taskBannerText = document.getElementById('task-target-text');
  const btnBannerFocus = document.getElementById('btn-banner-focus');

  const timelineSlider = document.getElementById('timeline-slider');
  const timelinePercent = document.getElementById('timeline-percent');
  const stageSnapTicks = document.getElementById('stage-snap-ticks');
  const stageTabs = Array.from(document.querySelectorAll('.stage-tab'));
  const btnPlayPause = document.getElementById('btn-play-pause');
  const btnRewind = document.getElementById('btn-rewind');
  const speedButtons = Array.from(document.querySelectorAll('.speed-btn'));

  const cursorSep = document.getElementById('cursor-sep');
  const cursorElevWrap = document.getElementById('cursor-elev-wrap');
  const cursorElevVal = document.getElementById('cursor-elev-val');
  const srStatus = document.getElementById('sr-status');

  const announce = (msg) => {
    if (srStatus) srStatus.textContent = msg;
  };

  const setLoading = (pct, msg) => {
    if (loadingBarFill) loadingBarFill.style.width = `${pct}%`;
    if (loadingStatus && msg) loadingStatus.textContent = msg;
  };

  btnRetryLoad?.addEventListener('click', () => window.location.reload());

  let meta;
  let buffer;
  try {
    ({ meta, buffer } = await fetchSimulationAssets(setLoading));
  } catch (err) {
    console.error('[Akarsu Vadisi] Veri yükleme hatası:', err);
    if (loadingOverlay) loadingOverlay.hidden = true;
    if (errorMessage) errorMessage.textContent = err?.message || 'Simülasyon verisi yüklenemedi.';
    if (errorOverlay) errorOverlay.hidden = false;
    return;
  }

  const stageU = resolveStageU(meta);

  if (stageSnapTicks) {
    stageSnapTicks.querySelectorAll('.snap-tick').forEach((tick) => {
      const s = Number(tick.dataset.stage);
      if (s >= 1 && s <= 4) {
        tick.style.left = `${(stageU[s] * 100).toFixed(3)}%`;
      }
    });
  }

  // Mutable Application State
  const state = {
    u: 0.0,
    stage: 1,
    playing: false,
    speed: 1,
    cameraPreset: 'isometric',
    showLabelText: false, // Default OFF: refined jewel dots, hover reveals tooltip
    inspectorOpen: true,
    layers: {
      highlight: false,
      erosionArrows: true,
      flowArrows: true,
      sectionLine: true,
      labels: true,
    },
    openHotspotId: null,
    latestHotspots: new Map(),
  };

  let stageAnim = null;
  let lastTickMs = performance.now();
  let sceneApi = null;

  // Keep collapsed pill badge synchronized with Görevler tab badge
  const badgeProxyEl = {
    set textContent(val) {
      if (modeProgressBadge) modeProgressBadge.textContent = val;
      if (collapsedProgressBadge) collapsedProgressBadge.textContent = val;
    },
    get textContent() {
      return modeProgressBadge?.textContent || '0/4';
    },
  };

  // 1. Live 2D Cross-Section + Telemetry Controller
  const crossSection = createCrossSection2D({
    mountEl: crossSectionMount,
    telemetryEls,
    oxbowLegendEl,
    meta,
    buffer,
  });

  // 2. Collapsible Single Inspector & Pin Label Mode
  function setInspectorOpen(open) {
    state.inspectorOpen = Boolean(open);
    rightPanel?.classList.toggle('is-collapsed', !state.inspectorOpen);
    btnToggleRightPanel?.setAttribute('aria-expanded', state.inspectorOpen ? 'true' : 'false');
  }

  function setShowLabelText(show) {
    state.showLabelText = Boolean(show);
    hotspotLayer?.classList.toggle('show-pin-labels', state.showLabelText);
    btnTogglePinLabels?.setAttribute('aria-pressed', state.showLabelText ? 'true' : 'false');
    if (sceneApi?.getProjectedHotspots) {
      renderProjectedHotspots(sceneApi.getProjectedHotspots());
    }
    announce(state.showLabelText ? '3B etiket isimleri gösteriliyor.' : '3B noktalar sadeleştirildi.');
  }

  // 3. Projected 3D Jewel-Dot Hotspot Pool & Info Popover
  const pinElements = new Map();

  function closeHotspotPopover() {
    state.openHotspotId = null;
    if (hotspotPopover) hotspotPopover.hidden = true;
    pinElements.forEach((btn) => btn.setAttribute('aria-expanded', 'false'));
  }

  function openHotspotPopover(hotspotId) {
    const info = HOTSPOT_INFO[hotspotId];
    if (!info) return;
    state.openHotspotId = hotspotId;
    if (hotspotPopStage) hotspotPopStage.textContent = info.stageLabel;
    if (hotspotPopTitle) hotspotPopTitle.textContent = info.label;
    if (hotspotPopDesc) hotspotPopDesc.textContent = info.description;
    if (hotspotPopSectionNote) hotspotPopSectionNote.textContent = info.sectionNote;
    if (hotspotPopover) hotspotPopover.hidden = false;

    pinElements.forEach((btn, id) => {
      btn.setAttribute('aria-expanded', id === hotspotId ? 'true' : 'false');
    });

    const latest = state.latestHotspots.get(hotspotId);
    if (latest?.geo && sceneApi?.focusGeoPoint) {
      sceneApi.focusGeoPoint(latest.geo.x, latest.geo.y, latest.geo.z, { durationMs: 650 });
    }
    announce(`${info.label} bilgi kartı açıldı.`);
  }

  function ensurePinElement(item) {
    let btn = pinElements.get(item.id);
    if (!btn) {
      const labelText = HOTSPOT_INFO[item.id]?.label || item.label || item.id;
      btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'hotspot-pin is-hidden';
      btn.dataset.hotspotId = item.id;
      btn.setAttribute('aria-expanded', 'false');
      btn.setAttribute('aria-label', labelText);

      const jewel = document.createElement('span');
      jewel.className = 'pin-jewel';
      jewel.setAttribute('aria-hidden', 'true');
      const core = document.createElement('span');
      core.className = 'pin-core';
      jewel.append(core);

      const labelSpan = document.createElement('span');
      labelSpan.className = 'pin-label';
      labelSpan.textContent = labelText;

      btn.append(jewel, labelSpan);
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (state.openHotspotId === item.id) {
          closeHotspotPopover();
        } else {
          openHotspotPopover(item.id);
        }
      });
      hotspotLayer.append(btn);
      pinElements.set(item.id, btn);
    }
    return btn;
  }

  function renderProjectedHotspots(list) {
    if (!Array.isArray(list) || !hotspotLayer) return;
    const rect = webglContainer.getBoundingClientRect();
    const padX = 28;
    const padY = 26;
    const visibleItems = [];

    for (const item of list) {
      state.latestHotspots.set(item.id, item);
      const btn = ensurePinElement(item);
      const info = HOTSPOT_INFO[item.id];
      const matchesStage = info ? info.stage === state.stage : Boolean(item.visible);
      const sx = item.x ?? item.screenX ?? -999;
      const sy = item.y ?? item.screenY ?? -999;
      const onScreen =
        state.layers.labels &&
        matchesStage &&
        Boolean(item.visible) &&
        (item.inFront ?? true) &&
        sx >= padX &&
        sx <= rect.width - padX &&
        sy >= padY &&
        sy <= rect.height - padY;

      if (onScreen) {
        const labelLen = (btn.getAttribute('aria-label') || '').length;
        visibleItems.push({
          btn,
          x: sx,
          y: sy,
          w: state.showLabelText ? Math.max(88, labelLen * 6.5 + 22) : 24,
          h: state.showLabelText ? 34 : 24,
        });
      } else {
        btn.classList.add('is-hidden');
      }
    }

    // 2D screen-space overlap repulsion (tight for jewel dots, full width when labels expanded)
    for (let iter = 0; iter < 4; iter++) {
      for (let i = 0; i < visibleItems.length; i++) {
        for (let j = i + 1; j < visibleItems.length; j++) {
          const a = visibleItems[i];
          const b = visibleItems[j];
          const overlapX = 0.5 * (a.w + b.w) + 6 - Math.abs(a.x - b.x);
          const overlapY = 0.5 * (a.h + b.h) + 6 - Math.abs(a.y - b.y);
          if (overlapX > 0 && overlapY > 0) {
            const push = overlapY * 0.52;
            if (a.y <= b.y) {
              a.y -= push;
              b.y += push;
            } else {
              a.y += push;
              b.y -= push;
            }
          }
        }
      }
    }

    for (const v of visibleItems) {
      const halfW = state.showLabelText ? v.w * 0.5 : 16;
      const cx = clamp(v.x, padX + halfW, rect.width - padX - halfW);
      const cy = clamp(v.y, padY + 34, rect.height - 90);
      v.btn.style.transform = `translate3d(${cx.toFixed(1)}px, ${cy.toFixed(1)}px, 0) translate(-50%, -50%)`;
      v.btn.classList.remove('is-hidden');
    }
  }

  // 4. Unified 2-Tab Mode Switching (A–A' Kesit <-> Görevler 0/4)
  function syncTabVisuals(activeMode) {
    const isTask = activeMode === 'task';
    const tabs = [btnModeExplore, btnModeTask].filter(Boolean);
    tabs.forEach((tab) => {
      const selected = (tab === btnModeTask) === isTask;
      tab.setAttribute('aria-selected', selected ? 'true' : 'false');
      tab.toggleAttribute('focusgroupstart', selected);
      if (!('focusGroup' in HTMLElement.prototype)) {
        tab.tabIndex = selected ? 0 : -1;
      }
    });

    if (panelData) {
      if (isTask) {
        panelData.hidden = 'until-found';
      } else {
        panelData.hidden = false;
      }
    }
    if (panelTasks) {
      if (isTask) {
        panelTasks.hidden = false;
      } else {
        panelTasks.hidden = 'until-found';
      }
    }
  }

  function setModeUI(nextMode) {
    const targetMode = nextMode === 'task' ? 'task' : 'explore';
    if (targetMode === 'task') {
      setInspectorOpen(true);
      closeHotspotPopover();
    }
    syncTabVisuals(targetMode);
    progression.setMode(targetMode);
  }

  panelData?.addEventListener('beforematch', () => setModeUI('explore'));
  panelTasks?.addEventListener('beforematch', () => setModeUI('task'));

  const progression = createProgressionController({
    mountEl: progressionMount,
    modeBadgeEl: badgeProxyEl,
    bannerEl: taskBanner,
    bannerTextEl: taskBannerText,
    onSelectStage: (stageNum) => animateToStage(stageNum),
    onFocusPreset: (presetId) => applyCameraPreset(presetId),
    onOpenHotspot: (hotspotId) => openHotspotPopover(hotspotId),
    onTargetModeChange: (isTargeting) => {
      appShell?.classList.toggle('target-mode', Boolean(isTargeting));
      sceneApi?.setTargetCursorMode?.(Boolean(isTargeting));
    },
    onAnnounce: announce,
    onSwitchToExplore: (targetMode) => setModeUI(targetMode),
  });

  // 5. Sync Slider + Stage Tabs + 3D Scene + 2D Cross-Section
  function syncSliderVisual(u) {
    if (!timelineSlider) return;
    const sliderVal = Math.round(u * 1000);
    timelineSlider.value = String(sliderVal);
    timelineSlider.style.setProperty('--attr-min', timelineSlider.min || '0');
    timelineSlider.style.setProperty('--attr-max', timelineSlider.max || '1000');
    timelineSlider.style.setProperty('--control-value', String(sliderVal));

    const pct = Math.round(u * 100);
    if (timelinePercent) timelinePercent.textContent = `%${pct}`;
    const st = stageFromU(u, stageU);
    timelineSlider.setAttribute('aria-valuetext', `%${pct} — ${STAGE_SUBTITLES[st]}`);
  }

  function applyU(uRaw) {
    const u = clamp(Number(uRaw) || 0, 0, 1);
    state.u = u;
    const nextStage = stageFromU(u, stageU);
    state.stage = nextStage;

    syncSliderVisual(u);

    stageTabs.forEach((btn) => {
      const s = Number(btn.dataset.stage);
      btn.setAttribute('aria-pressed', s === nextStage ? 'true' : 'false');
    });

    if (activeStageSubtitle) {
      activeStageSubtitle.textContent = STAGE_SUBTITLES[nextStage];
    }
    if (stageContextNote) {
      stageContextNote.textContent = STAGE_CONTEXTS[nextStage];
    }

    sceneApi?.setU?.(u);
    crossSection.update(u);
    progression.setTimelineStage(nextStage);
    if (sceneApi?.getProjectedHotspots) {
      renderProjectedHotspots(sceneApi.getProjectedHotspots());
    }
  }

  function setPlaying(nextPlaying) {
    state.playing = Boolean(nextPlaying);
    if (state.playing) {
      stageAnim = null;
      if (state.u >= 0.999) {
        applyU(0);
      }
      lastTickMs = performance.now();
    }
    btnPlayPause?.setAttribute('aria-pressed', state.playing ? 'true' : 'false');
    btnPlayPause?.setAttribute('aria-label', state.playing ? 'Simülasyonu duraklat' : 'Simülasyonu oynat');
  }

  function animateToStage(stageNum) {
    const s = clamp(Math.round(stageNum), 1, 4);
    const targetU = stageU[s];
    setPlaying(false);

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion || Math.abs(targetU - state.u) < 0.002) {
      stageAnim = null;
      applyU(targetU);
      return;
    }

    stageAnim = {
      startU: state.u,
      targetU,
      startMs: performance.now(),
      durationMs: 650,
    };
    announce(`${STAGE_SUBTITLES[s]} seçildi.`);
  }

  function applyCameraPreset(presetId, opts = { durationMs: 750 }) {
    state.cameraPreset = presetId;
    cameraButtons.forEach((btn) => {
      btn.setAttribute('aria-pressed', btn.dataset.camera === presetId ? 'true' : 'false');
    });
    sceneApi?.setCameraPreset?.(presetId, opts);
  }

  function resetCameraView() {
    state.cameraPreset = 'isometric';
    cameraButtons.forEach((btn) => {
      btn.setAttribute('aria-pressed', btn.dataset.camera === 'isometric' ? 'true' : 'false');
    });
    sceneApi?.resetCamera?.();
    announce('Kamera 3/4 varsayılan görünüme sıfırlandı.');
  }

  function applyLayerState(partial) {
    Object.assign(state.layers, partial);
    sceneApi?.setLayerVisibility?.({ ...state.layers });

    viewModeButtons.forEach((btn) => {
      const isHighlightBtn = btn.dataset.viewMode === 'highlight';
      btn.setAttribute('aria-pressed', isHighlightBtn === state.layers.highlight ? 'true' : 'false');
    });
    if (highlightLegend) {
      highlightLegend.hidden = !state.layers.highlight;
    }

    layerButtons.forEach((btn) => {
      const key = btn.dataset.layer;
      if (key in state.layers) {
        btn.setAttribute('aria-pressed', state.layers[key] ? 'true' : 'false');
      }
    });

    if (!state.layers.labels) {
      closeHotspotPopover();
      pinElements.forEach((btn) => btn.classList.add('is-hidden'));
    } else if (sceneApi?.getProjectedHotspots) {
      renderProjectedHotspots(sceneApi.getProjectedHotspots());
    }
  }

  // 6. Initialize Three.js WebGL Scene
  try {
    sceneApi = createValleyScene(webglContainer, {
      meta,
      buffer,
      onFrame: () => {
        const now = performance.now();
        const dt = Math.min((now - lastTickMs) / 1000, 0.1);
        lastTickMs = now;

        if (stageAnim) {
          const t = clamp((now - stageAnim.startMs) / stageAnim.durationMs, 0, 1);
          const uNext = stageAnim.startU + (stageAnim.targetU - stageAnim.startU) * easeInOutCubic(t);
          applyU(uNext);
          if (t >= 1) {
            stageAnim = null;
          }
        } else if (state.playing) {
          const du = (dt * state.speed) / PLAY_CYCLE_SECONDS_1X;
          if (state.u + du >= 1.0) {
            applyU(1.0);
            setPlaying(false);
          } else {
            applyU(state.u + du);
          }
        }
      },
      onHotspotsUpdate: (projectedList) => {
        renderProjectedHotspots(projectedList);
      },
      onCameraChange: () => {},
    });
  } catch (err) {
    console.error('[Akarsu Vadisi] 3B WebGL sahnesi başlatılamadı:', err);
    if (loadingOverlay) loadingOverlay.hidden = true;
    if (errorMessage) {
      errorMessage.textContent =
        'WebGL 3B grafik motoru başlatılamadı. Tarayıcınızda donanım hızlandırmanın etkin olduğundan emin olun.';
    }
    if (errorOverlay) errorOverlay.hidden = false;
    return;
  }

  // Initial synchronized state
  syncTabVisuals('explore');
  applyLayerState(state.layers);
  applyU(0.0);
  if (sceneApi?.getProjectedHotspots) {
    renderProjectedHotspots(sceneApi.getProjectedHotspots());
  }

  setLoading(100, 'Hazır');
  if (loadingOverlay) loadingOverlay.hidden = true;

  // =========================================================================
  // Event Wiring
  // =========================================================================

  btnModeExplore?.addEventListener('click', () => setModeUI('explore'));
  btnModeTask?.addEventListener('click', () => setModeUI('task'));

  btnToggleRightPanel?.addEventListener('click', () => setInspectorOpen(true));
  btnCollapseInspector?.addEventListener('click', () => setInspectorOpen(false));

  btnTogglePinLabels?.addEventListener('click', () => setShowLabelText(!state.showLabelText));
  btnQuickResetCamera?.addEventListener('click', resetCameraView);
  btnResetCamera?.addEventListener('click', resetCameraView);

  cameraButtons.forEach((btn) => {
    btn.addEventListener('click', () => applyCameraPreset(btn.dataset.camera));
  });

  // View Mode (Natural vs Highlight)
  viewModeButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const wantHighlight = btn.dataset.viewMode === 'highlight';
      applyLayerState({ highlight: wantHighlight });
      announce(wantHighlight ? 'Aşındırma ve birikme vurgusu açıldı.' : 'Doğal arazi görünümü açıldı.');
    });
  });

  // 3D Layer Toggles
  layerButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const key = btn.dataset.layer;
      if (key in state.layers) {
        applyLayerState({ [key]: !state.layers[key] });
      }
    });
  });

  // Timeline Scrubbing & Playback
  timelineSlider?.addEventListener('input', () => {
    stageAnim = null;
    setPlaying(false);
    applyU(Number(timelineSlider.value) / 1000);
  });

  stageTabs.forEach((btn) => {
    btn.addEventListener('click', () => animateToStage(Number(btn.dataset.stage)));
  });

  btnPlayPause?.addEventListener('click', () => setPlaying(!state.playing));

  btnRewind?.addEventListener('click', () => {
    stageAnim = null;
    setPlaying(false);
    applyU(0);
    announce('Simülasyon başa sarıldı.');
  });

  speedButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const spd = Number(btn.dataset.speed) || 1;
      state.speed = spd;
      speedButtons.forEach((b) => {
        b.setAttribute('aria-pressed', Number(b.dataset.speed) === spd ? 'true' : 'false');
      });
    });
  });

  // Hotspot Popover Actions
  btnCloseHotspot?.addEventListener('click', closeHotspotPopover);
  btnHotspotFocus?.addEventListener('click', () => {
    if (!state.openHotspotId) return;
    const latest = state.latestHotspots.get(state.openHotspotId);
    const info = HOTSPOT_INFO[state.openHotspotId];
    if (latest?.geo && sceneApi?.focusGeoPoint) {
      sceneApi.focusGeoPoint(latest.geo.x, latest.geo.y, latest.geo.z, { durationMs: 650 });
    } else if (info?.cameraPreset) {
      applyCameraPreset(info.cameraPreset);
    }
  });
  btnHotspotGotoStage?.addEventListener('click', () => {
    if (!state.openHotspotId) return;
    const info = HOTSPOT_INFO[state.openHotspotId];
    if (info?.stage) animateToStage(info.stage);
  });

  btnBannerFocus?.addEventListener('click', () => progression.focusActiveTaskCamera());

  // 3D Terrain Click Picking (strictly ignores camera orbit drags > 6 px)
  let pointerDownPos = null;
  let lastHoverPickMs = 0;

  webglContainer.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    pointerDownPos = { x: e.clientX, y: e.clientY };
  });

  webglContainer.addEventListener('pointerup', (e) => {
    if (e.button !== 0 || !pointerDownPos) return;
    const dist = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
    pointerDownPos = null;
    if (dist > 6) return;

    if (progression.isAwaitingTerrainClick() && sceneApi?.pickAtClientPoint) {
      const pick = sceneApi.pickAtClientPoint(e.clientX, e.clientY);
      const res = progression.handleTerrainPick(pick);
      if (pick?.hit && res && sceneApi?.showFeedbackRing) {
        sceneApi.showFeedbackRing(pick.x, pick.y, pick.z, res.ok ? 'success' : 'miss');
      }
    }
  });

  // Throttled hover elevation micro-readout (~10 Hz)
  webglContainer.addEventListener('pointermove', (e) => {
    if (pointerDownPos || !sceneApi?.pickAtClientPoint) return;
    const now = performance.now();
    if (now - lastHoverPickMs < 95) return;
    lastHoverPickMs = now;

    try {
      const pick = sceneApi.pickAtClientPoint(e.clientX, e.clientY);
      if (pick?.hit && Number.isFinite(pick.elevationM)) {
        const elev = Math.round(pick.elevationM);
        const slopeStr = Number.isFinite(pick.slopeDeg) ? ` · ${Math.round(pick.slopeDeg)}°` : '';
        if (cursorElevVal) cursorElevVal.textContent = `${elev} m${slopeStr}`;
        if (cursorElevWrap) cursorElevWrap.hidden = false;
        if (cursorSep) cursorSep.hidden = false;
      } else {
        if (cursorElevWrap) cursorElevWrap.hidden = true;
        if (cursorSep) cursorSep.hidden = true;
      }
    } catch {
      // Ignore transient pick errors during resize
    }
  });

  webglContainer.addEventListener('pointerleave', () => {
    if (cursorElevWrap) cursorElevWrap.hidden = true;
    if (cursorSep) cursorSep.hidden = true;
  });

  // Global Keyboard Shortcuts (Space, Left/Right, 1-4, R, H, ?, Esc)
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const tag = document.activeElement?.tagName;
    const inRange = tag === 'INPUT' && document.activeElement?.type === 'range';

    if (e.key === 'Escape') {
      closeHotspotPopover();
      popoverMgr.closeAll();
      return;
    }

    if (tag === 'INPUT' && !inRange) return;
    if (tag === 'TEXTAREA' || tag === 'SELECT') return;

    if (e.key === ' ' && tag !== 'BUTTON') {
      e.preventDefault();
      setPlaying(!state.playing);
      return;
    }

    if (!inRange && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
      const inNavGroup = Boolean(document.activeElement?.closest('[role="toolbar"], [role="tablist"]'));
      if (inNavGroup) return;
      e.preventDefault();
      stageAnim = null;
      setPlaying(false);
      const step = e.shiftKey ? 0.008 : 0.025;
      applyU(state.u + (e.key === 'ArrowRight' ? step : -step));
      return;
    }

    if (e.key >= '1' && e.key <= '4') {
      e.preventDefault();
      animateToStage(Number(e.key));
      return;
    }

    if (e.key === 'r' || e.key === 'R') {
      e.preventDefault();
      resetCameraView();
      return;
    }

    if (e.key === 'l' || e.key === 'L') {
      e.preventDefault();
      setShowLabelText(!state.showLabelText);
      return;
    }

    if (e.key === 'h' || e.key === 'H') {
      e.preventDefault();
      applyLayerState({ highlight: !state.layers.highlight });
      return;
    }

    if (e.key === '?') {
      e.preventDefault();
      popoverMgr.toggleById('shortcuts-popover');
    }
  });

  // Expose structured inspection handle for automated classroom & verifier checks
  window.__VALLEY_APP__ = {
    getState: () => ({
      u: state.u,
      stage: state.stage,
      playing: state.playing,
      speed: state.speed,
      cameraPreset: state.cameraPreset,
      showLabelText: state.showLabelText,
      inspectorOpen: state.inspectorOpen,
      layers: { ...state.layers },
      mode: progression.getMode(),
      completion: progression.getCompletion(),
      stats: sceneApi?.getStats?.() ?? null,
    }),
    setU: (u) => {
      stageAnim = null;
      setPlaying(false);
      applyU(u);
    },
    setShowLabelText,
    setInspectorOpen,
    goToStage: (s) => animateToStage(s),
    setCameraPreset: (id, opts) => applyCameraPreset(id, opts),
    setLayerVisibility: (partial) => applyLayerState(partial),
    setMode: (m) => setModeUI(m),
    openHotspot: (id) => openHotspotPopover(id),
    closeHotspot: () => closeHotspotPopover(),
    getProjectedHotspots: () => sceneApi?.getProjectedHotspots?.() ?? [],
    projectGeoPoint: (gx, gy, gz) => sceneApi?.projectGeoPoint?.(gx, gy, gz) ?? null,
    pickGeomorphicFeature: (nx, ny) => sceneApi?.pickGeomorphicFeature?.(nx, ny) ?? null,
  };
}

bootstrap();
