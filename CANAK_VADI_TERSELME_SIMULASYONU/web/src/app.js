/**
 * app.js — COĞ.11.5.5 Çanak Vadide Sanayi Kirliliği & Sıcaklık Terselmesi Kapanı
 * Main Interactive 3B WebGL Student Lab Controller (Minimalist Museum-Instrument HUD).
 */

import { createBasinScene } from './scene3d.js';
import { createProfileTZ2D } from './profile_tz_2d.js';
import { createProgressionController, resolveHotspotInfo } from './progression.js';

const DEFAULT_STAGE_U = {
  1: 0.0,
  2: 11 / 32,
  3: 21 / 32,
  4: 1.0,
};

const STAGE_LABELS = {
  1: {
    short: '1. Normal Gündüz',
    clock: '13:00',
    context: '13:00 — Yükseklikle normal soğuma (-6,5°C/km) baca gazlarını serbestçe dağıtır.',
  },
  2: {
    short: '2. Katabatik Soğuma',
    clock: '20:30',
    context: '20:30 — Yamaçlarda soğuyan yoğun hava tabana süzülerek soğuk havuzu oluşturur.',
  },
  3: {
    short: '3. Terselme Kapanı',
    clock: '06:30',
    context: '06:30 — 580 m sıcak tavan dumanları bastırır; kentsel smog ve HKİ hızla tırmanır.',
  },
  4: {
    short: '4. Rüzgârla Dağılma',
    clock: '11:30',
    context: '11:30 — Güneşle ısınma ve vadi rüzgârı terselme kapağını parçalayarak havayı temizler.',
  },
};

const PLAY_CYCLE_SECONDS_1X = 16.0;

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function easeInOutCubic(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function formatWind(kmh) {
  const rounded = Math.round(kmh * 2) / 2;
  return `${rounded.toLocaleString('tr-TR', { maximumFractionDigits: 1 })} km/sa`;
}

/**
 * Sync CSS custom properties on `<input type="range">` for WebKit fill track & fallback.
 */
function syncRangeVisual(inputEl, valueStr, ariaText) {
  if (!inputEl) return;
  inputEl.value = String(valueStr);
  inputEl.style.setProperty('--attr-min', inputEl.min || '0');
  inputEl.style.setProperty('--attr-max', inputEl.max || '100');
  inputEl.style.setProperty('--control-value', String(valueStr));
  if (ariaText) inputEl.setAttribute('aria-valuetext', ariaText);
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

  // Fallback for browsers without native Popover API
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
  onProgress?.(25, 'Havza ve atmosfer üstverisi yükleniyor…');
  const metaResp = await fetch('./data/sim_meta.json', { cache: 'no-cache' });
  if (!metaResp.ok) {
    throw new Error(`sim_meta.json okunamadı (HTTP ${metaResp.status})`);
  }
  const meta = await metaResp.json();

  onProgress?.(55, '3B çanak vadi DEM verisi yükleniyor…');
  const binUrl = meta?.binaryFile ? `./data/${meta.binaryFile}` : './data/sim_data.vdem';
  const binResp = await fetch(binUrl, { cache: 'no-cache' });
  if (!binResp.ok || binResp.status === 204) {
    throw new Error(`${binUrl} okunamadı (HTTP ${binResp.status})`);
  }
  const buffer = await binResp.arrayBuffer();
  if (!buffer || buffer.byteLength === 0) {
    throw new Error(`${binUrl} boş döndü (0 bayt)`);
  }

  onProgress?.(85, '3B arazi, kent ve duman motoru hazırlanıyor…');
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
  const readoutClock = document.getElementById('readout-clock');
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
  const layerButtons = Array.from(document.querySelectorAll('[data-layer]'));

  const btnToggleLab = document.getElementById('btn-toggle-lab');
  const labActiveDot = document.getElementById('lab-active-dot');
  const labPopover = document.getElementById('lab-popover');
  const btnCloseLab = document.getElementById('btn-close-lab');
  const sliderWind = document.getElementById('slider-wind');
  const valWind = document.getElementById('val-wind');
  const sliderFilter = document.getElementById('slider-filter');
  const valFilter = document.getElementById('val-filter');
  const btnLabAuto = document.getElementById('btn-lab-auto');

  const rightPanel = document.getElementById('right-panel');
  const btnToggleRightPanel = document.getElementById('btn-toggle-right-panel');
  const btnCollapseInspector = document.getElementById('btn-collapse-inspector');
  const profileTzMount = document.getElementById('profile-tz-mount');
  const telemetryEls = {
    aqiPill: document.getElementById('tel-aqi-pill'),
    aqiVal: document.getElementById('tel-aqi-val'),
    aqiCat: document.getElementById('tel-aqi-cat'),
    pm25: document.getElementById('tel-pm25'),
    temps: document.getElementById('tel-temps'),
    deltaT: document.getElementById('tel-deltat'),
    invStatus: document.getElementById('tel-inv-status'),
  };
  const progressionMount = document.getElementById('progression-mount');

  const hotspotLayer = document.getElementById('hotspot-layer');
  const hotspotPopover = document.getElementById('hotspot-popover');
  const hotspotPopStage = document.getElementById('hotspot-pop-stage');
  const hotspotPopTitle = document.getElementById('hotspot-pop-title');
  const hotspotPopDesc = document.getElementById('hotspot-pop-desc');
  const hotspotPopTzNote = document.getElementById('hotspot-pop-tz-note');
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
    console.error('[Çanak Vadi] Veri yükleme hatası:', err);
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

  // Application State
  const state = {
    u: 0.0,
    stage: 1,
    windOverrideKmh: null, // null = follow stage default wind
    filterPct: 0,
    playing: false,
    speed: 1,
    cameraPreset: 'isometric',
    showLabelText: false, // Default OFF: jewel dots only, hover shows label
    inspectorOpen: true,
    labPopoverOpen: false,
    layers: {
      inversionLid: true,
      katabaticArrows: true,
      smog: true,
      labels: true,
    },
    openHotspotId: null,
    latestHotspots: new Map(),
    latestAtm: null,
  };

  let stageAnim = null;
  let lastTickMs = performance.now();
  let sceneApi = null;

  // Sync collapsed badge mirror whenever progression updates modeProgressBadge
  const badgeProxyEl = {
    set textContent(val) {
      if (modeProgressBadge) modeProgressBadge.textContent = val;
      if (collapsedProgressBadge) collapsedProgressBadge.textContent = val;
    },
    get textContent() {
      return modeProgressBadge?.textContent || '0/4';
    },
  };

  // 1. Live Dual Basin + T–Z Sounding SVG & Telemetry Controller
  const profileTZ = createProfileTZ2D({
    mountEl: profileTzMount,
    telemetryEls,
    meta,
  });

  // 2. Collapsible Single Inspector + Lab Popover Controls
  function setInspectorOpen(open) {
    state.inspectorOpen = Boolean(open);
    rightPanel?.classList.toggle('is-collapsed', !state.inspectorOpen);
    btnToggleRightPanel?.setAttribute('aria-expanded', state.inspectorOpen ? 'true' : 'false');
  }

  function setLabPopoverOpen(open) {
    state.labPopoverOpen = Boolean(open);
    if (labPopover) labPopover.hidden = !state.labPopoverOpen;
    btnToggleLab?.setAttribute('aria-expanded', state.labPopoverOpen ? 'true' : 'false');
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
    const info = resolveHotspotInfo(hotspotId);
    const latest = state.latestHotspots.get(hotspotId);
    const label = info?.label || latest?.label || hotspotId;
    const desc = info?.description || latest?.shortDesc || '';
    const tzNote =
      info?.tzNote ||
      'T–Z profili ve HKİ göstergesinde sıcaklık farkı ile kirletici yoğunluğunun eşzamanlı değişimini inceleyin.';

    state.openHotspotId = hotspotId;
    if (hotspotPopStage) hotspotPopStage.textContent = info?.stageLabel || `${state.stage}. Aşama`;
    if (hotspotPopTitle) hotspotPopTitle.textContent = label;
    if (hotspotPopDesc) hotspotPopDesc.textContent = desc;
    if (hotspotPopTzNote) hotspotPopTzNote.textContent = tzNote;
    if (hotspotPopover) hotspotPopover.hidden = false;

    pinElements.forEach((btn, id) => {
      btn.setAttribute('aria-expanded', id === hotspotId ? 'true' : 'false');
    });

    if (latest?.geo && sceneApi?.focusGeoPoint) {
      sceneApi.focusGeoPoint(latest.geo.x, latest.geo.y, latest.geo.z, { durationMs: 650 });
    } else if (info?.cameraPreset) {
      applyCameraPreset(info.cameraPreset);
    }
    announce(`${label} bilgi kartı açıldı.`);
  }

  function ensurePinElement(item) {
    let btn = pinElements.get(item.id);
    if (!btn) {
      const info = resolveHotspotInfo(item.id);
      const labelText = info?.label || item.label || item.id;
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
      const info = resolveHotspotInfo(item.id);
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
          w: state.showLabelText ? Math.max(88, labelLen * 6.4 + 22) : 24,
          h: state.showLabelText ? 34 : 24,
        });
      } else {
        btn.classList.add('is-hidden');
      }
    }

    // 2D overlap repulsion (tight in jewel-dot mode, full width when labels expanded)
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
      const cy = clamp(v.y, padY + 34, rect.height - 92);
      v.btn.style.transform = `translate3d(${cx.toFixed(1)}px, ${cy.toFixed(1)}px, 0) translate(-50%, -50%)`;
      v.btn.classList.remove('is-hidden');
    }
  }

  // 4. Unified 2-Tab Mode Switching (Sondaj <-> Görevler 0/4)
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
    } else {
      setLabPopoverOpen(false);
    }
    syncTabVisuals(targetMode);
    progression.setMode(targetMode);
  }

  // Sync tabs if browser Find-in-Page matches hidden="until-found" panel content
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
      if (isTargeting) {
        setLabPopoverOpen(false);
      }
    },
    onSetupMitigationLab: () => {
      // Place student inside Stage 3 severe inversion trap & reveal bottom Deney sliders immediately
      stageAnim = null;
      setPlaying(false);
      state.windOverrideKmh = null;
      state.filterPct = 0;
      applySimulationState({ u: stageU[3], windKmh: null, filterPct: 0 });
      applyCameraPreset('isometric');
      setLabPopoverOpen(true);
      announce('4. Görev deneyi hazır: Aşağıdaki Rüzgâr ve Baca Filtresi kaydırıcılarıyla HKİ 80 altına indirin.');
    },
    onApplySampleMitigation: () => {
      state.filterPct = 75;
      state.windOverrideKmh = 18;
      applySimulationState({ u: state.u, windKmh: 18, filterPct: 75 });
      announce('Örnek müdahale uygulandı: Baca filtresi %75, rüzgâr hızı 18 km/sa.');
    },
    onAnnounce: announce,
    onSwitchMode: (targetMode) => setModeUI(targetMode),
  });

  // 5. Unified Simulation Sync (u + windKmh + filterPct -> 3D + T–Z SVG + HKİ + Progression)
  function syncAllSliders(atm) {
    const sliderVal = Math.round(state.u * 1000);
    const pct = Math.round(state.u * 100);
    const lbl = STAGE_LABELS[state.stage] || STAGE_LABELS[1];
    syncRangeVisual(timelineSlider, sliderVal, `%${pct} — ${lbl.clock} ${lbl.short}`);
    if (timelinePercent) timelinePercent.textContent = `%${pct}`;

    const effWind = state.windOverrideKmh !== null ? state.windOverrideKmh : atm.windKmh;
    const windStr = formatWind(effWind);
    syncRangeVisual(sliderWind, effWind.toFixed(1), windStr);
    if (valWind) valWind.textContent = windStr;

    const filterText = `%${Math.round(state.filterPct)}`;
    syncRangeVisual(sliderFilter, Math.round(state.filterPct), `${filterText} baca filtreleme`);
    if (valFilter) valFilter.textContent = filterText;

    const labModified = state.windOverrideKmh !== null || state.filterPct > 0;
    if (labActiveDot) labActiveDot.hidden = !labModified;
  }

  function applySimulationState({ u = state.u, windKmh = state.windOverrideKmh, filterPct = state.filterPct } = {}) {
    state.u = clamp(Number(u) || 0, 0, 1);
    state.windOverrideKmh = windKmh === null || windKmh === undefined ? null : clamp(Number(windKmh), 0, 35);
    state.filterPct = clamp(Number(filterPct) || 0, 0, 85);
    state.stage = stageFromU(state.u, stageU);

    if (sceneApi?.setSimulationState) {
      sceneApi.setSimulationState({
        u: state.u,
        windKmh: state.windOverrideKmh,
        filterPct: state.filterPct,
      });
    } else if (sceneApi?.setState) {
      sceneApi.setState({
        u: state.u,
        windKmh: state.windOverrideKmh,
        filterPct: state.filterPct,
      });
    } else {
      sceneApi?.setU?.(state.u);
      sceneApi?.setLabParams?.({ windKmh: state.windOverrideKmh, filterPct: state.filterPct });
    }

    const rawAtm = sceneApi?.getAtmosphere?.() ?? {
      u: state.u,
      stage: state.stage,
      windKmh: state.windOverrideKmh ?? 14,
      filterPct: state.filterPct,
    };
    const atm = profileTZ.update(rawAtm);
    state.latestAtm = atm;

    syncAllSliders(atm);

    stageTabs.forEach((btn) => {
      const s = Number(btn.dataset.stage);
      btn.setAttribute('aria-pressed', s === state.stage ? 'true' : 'false');
    });

    const lbl = STAGE_LABELS[state.stage] || STAGE_LABELS[1];
    if (activeStageSubtitle) {
      activeStageSubtitle.textContent = `COĞ.11.5.5 · ${atm.timeLabel} ${lbl.short.replace(/^\d+\.\s*/, '')}`;
    }
    if (readoutClock) {
      readoutClock.textContent = atm.timeLabel;
    }
    if (stageContextNote) {
      stageContextNote.textContent = lbl.context;
    }

    progression.setTimelineStage(state.stage);
    progression.updateAtmosphere(atm);

    if (sceneApi?.getProjectedHotspots) {
      renderProjectedHotspots(sceneApi.getProjectedHotspots());
    }
  }

  function setPlaying(nextPlaying) {
    state.playing = Boolean(nextPlaying);
    if (state.playing) {
      stageAnim = null;
      if (state.u >= 0.999) {
        applySimulationState({ u: 0, windKmh: null });
      }
      lastTickMs = performance.now();
    }
    btnPlayPause?.setAttribute('aria-pressed', state.playing ? 'true' : 'false');
    btnPlayPause?.setAttribute('aria-label', state.playing ? 'Döngüyü duraklat' : 'Döngüyü oynat');
  }

  function animateToStage(stageNum) {
    const s = clamp(Math.round(stageNum), 1, 4);
    const targetU = stageU[s];
    setPlaying(false);
    state.windOverrideKmh = null;

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion || Math.abs(targetU - state.u) < 0.002) {
      stageAnim = null;
      applySimulationState({ u: targetU, windKmh: null });
      return;
    }

    stageAnim = {
      startU: state.u,
      targetU,
      startMs: performance.now(),
      durationMs: 650,
    };
    announce(`${STAGE_LABELS[s].short} seçildi.`);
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
    announce('Kamera 3/4 varsayılan açıya sıfırlandı.');
  }

  function applyLayerState(partial) {
    Object.assign(state.layers, partial);
    sceneApi?.setLayerVisibility?.({ ...state.layers });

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

  // 6. Initialize Three.js WebGL Basin Scene
  try {
    sceneApi = createBasinScene(webglContainer, {
      meta,
      buffer,
      onFrame: () => {
        const now = performance.now();
        const dt = Math.min((now - lastTickMs) / 1000, 0.1);
        lastTickMs = now;

        if (stageAnim) {
          const t = clamp((now - stageAnim.startMs) / stageAnim.durationMs, 0, 1);
          const uNext = stageAnim.startU + (stageAnim.targetU - stageAnim.startU) * easeInOutCubic(t);
          applySimulationState({ u: uNext, windKmh: state.windOverrideKmh });
          if (t >= 1) stageAnim = null;
        } else if (state.playing) {
          const du = (dt * state.speed) / PLAY_CYCLE_SECONDS_1X;
          if (state.u + du >= 1.0) {
            applySimulationState({ u: 1.0 });
            setPlaying(false);
          } else {
            applySimulationState({ u: state.u + du });
          }
        }
      },
      onHotspotsUpdate: (projectedList) => {
        renderProjectedHotspots(projectedList);
      },
      onCameraChange: () => {},
    });
  } catch (err) {
    console.error('[Çanak Vadi] WebGL sahnesi başlatılamadı:', err);
    if (loadingOverlay) loadingOverlay.hidden = true;
    if (errorMessage) {
      errorMessage.textContent =
        'WebGL 3B motoru başlatılamadı. Tarayıcınızda donanım hızlandırmanın etkin olduğundan emin olun.';
    }
    if (errorOverlay) errorOverlay.hidden = false;
    return;
  }

  // Initial synchronized frame
  syncTabVisuals('explore');
  applyLayerState(state.layers);
  applySimulationState({ u: 0.0, windKmh: null, filterPct: 0 });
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

  // Expandable Deney (Wind & Filter) Bar
  btnToggleLab?.addEventListener('click', () => setLabPopoverOpen(!state.labPopoverOpen));
  btnCloseLab?.addEventListener('click', () => setLabPopoverOpen(false));

  sliderWind?.addEventListener('input', () => {
    const w = Number(sliderWind.value);
    applySimulationState({ windKmh: w });
  });

  sliderFilter?.addEventListener('input', () => {
    const f = Number(sliderFilter.value);
    applySimulationState({ filterPct: f });
  });

  btnLabAuto?.addEventListener('click', () => {
    applySimulationState({ windKmh: null, filterPct: 0 });
    announce('Rüzgâr hızı aşama varsayılanına, baca filtresi %0 düzeyine sıfırlandı.');
  });

  // Layer Toggles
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
    applySimulationState({ u: Number(timelineSlider.value) / 1000, windKmh: null });
  });

  stageTabs.forEach((btn) => {
    btn.addEventListener('click', () => animateToStage(Number(btn.dataset.stage)));
  });

  btnPlayPause?.addEventListener('click', () => setPlaying(!state.playing));

  btnRewind?.addEventListener('click', () => {
    stageAnim = null;
    setPlaying(false);
    applySimulationState({ u: 0, windKmh: null, filterPct: 0 });
    announce('Döngü başa sarıldı.');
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
    const info = resolveHotspotInfo(state.openHotspotId);
    if (latest?.geo && sceneApi?.focusGeoPoint) {
      sceneApi.focusGeoPoint(latest.geo.x, latest.geo.y, latest.geo.z, { durationMs: 650 });
    } else if (info?.cameraPreset) {
      applyCameraPreset(info.cameraPreset);
    }
  });
  btnHotspotGotoStage?.addEventListener('click', () => {
    if (!state.openHotspotId) return;
    const info = resolveHotspotInfo(state.openHotspotId);
    if (info?.stage) animateToStage(info.stage);
  });

  btnBannerFocus?.addEventListener('click', () => progression.focusActiveTaskCamera());

  // 3D Canvas Picking (ignores camera orbit drags > 6 px)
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

  // Throttled hover elevation readout (~10 Hz)
  webglContainer.addEventListener('pointermove', (e) => {
    if (pointerDownPos || !sceneApi?.pickAtClientPoint) return;
    const now = performance.now();
    if (now - lastHoverPickMs < 95) return;
    lastHoverPickMs = now;

    try {
      const pick = sceneApi.pickAtClientPoint(e.clientX, e.clientY);
      if (pick?.hit && Number.isFinite(pick.elevationM)) {
        if (cursorElevVal) cursorElevVal.textContent = `${Math.round(pick.elevationM)} m`;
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

  // Global Keyboard Shortcuts (Space, Left/Right, 1-4, R, ?, Esc)
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const tag = document.activeElement?.tagName;
    const inRange = tag === 'INPUT' && document.activeElement?.type === 'range';

    if (e.key === 'Escape') {
      closeHotspotPopover();
      setLabPopoverOpen(false);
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
      applySimulationState({ u: state.u + (e.key === 'ArrowRight' ? step : -step), windKmh: null });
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

    if (e.key === '?') {
      e.preventDefault();
      popoverMgr.toggleById('shortcuts-popover');
    }
  });

  // Structured inspection handle for automated classroom & verifier checks
  window.__BASIN_APP__ = {
    getState: () => ({
      u: state.u,
      stage: state.stage,
      windOverrideKmh: state.windOverrideKmh,
      filterPct: state.filterPct,
      playing: state.playing,
      speed: state.speed,
      cameraPreset: state.cameraPreset,
      showLabelText: state.showLabelText,
      inspectorOpen: state.inspectorOpen,
      labPopoverOpen: state.labPopoverOpen,
      layers: { ...state.layers },
      mode: progression.getMode(),
      completion: progression.getCompletion(),
      atmosphere: state.latestAtm,
      stats: sceneApi?.getStats?.() ?? null,
    }),
    setU: (u) => {
      stageAnim = null;
      setPlaying(false);
      applySimulationState({ u, windKmh: null });
    },
    setLabParams: ({ windKmh, filterPct } = {}) => {
      applySimulationState({
        windKmh: windKmh === undefined ? state.windOverrideKmh : windKmh,
        filterPct: filterPct === undefined ? state.filterPct : filterPct,
      });
    },
    setShowLabelText,
    setInspectorOpen,
    setLabPopoverOpen,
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
