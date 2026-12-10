/**
 * progression.js — COĞ.9.3.2 Guided 4-Stage Atmospheric Tunnel Progression:
 *   Görev 1 (Mod 1): 3B Sıcaklık-Nem Probunu rüzgâr üstü bulut/LCL kuşağına (Nem >= %98) getir veya yağış yamacına tıkla + orografik yağış sorusu
 *   Görev 2 (Mod 1): Dağ >= 2200 m & Nem >= %80 ile iç vadide Föhn ΔT >= +6,0 °C ısınma oluştur + adyabatik (-0,5 vs +1,0 °C) sorusu
 *   Görev 3 (Mod 2): Cephe modunda 3B Cephe Yüzeyi / Soğuk-Sıcak karşılaşma kuşağına tıkla (veya probu getir) + orta kuşak cephe yağışı sorusu
 *   Görev 4 (Mod 3): Zemin >= 32 °C & Nem >= %70 ile güçlü Kırkikindi Cb (>= 25 mm/sa) oluştur + Türkiye bölgesel yağış eşleştirme sorusu
 */

const STORAGE_KEY = 'yagis_fohn_tuneli_progress_v1';

export const HOTSPOT_INFO = {
  // Mode 1: Orographic & Föhn
  deniz_nem: {
    id: 'deniz_nem',
    mode: 'orografik',
    tag: 'Mod 1 · Yamaç & Föhn',
    label: 'Denizden Gelen Nemli Hava',
    description:
      'Deniz yüzeyi üzerinden buharlaşmayla su buharı kazanan nemli hava kütlesi, kıyıya paralel uzanan dağ sırasına doğru yatay hareket eder.',
    note: 'Yoğunlaşma seviyesine ulaşana dek hava her 100 m yükselişte kuru adyabatik olarak 1,0 °C soğur.',
    cameraPreset: 'isometric',
  },
  yamac_lcl: {
    id: 'yamac_lcl',
    mode: 'orografik',
    tag: 'Mod 1 · Yamaç & Föhn',
    label: 'Yoğunlaşma Seviyesi (LCL)',
    description:
      'Yükselen nemli havanın sıcaklığı çiy noktasına indiğinde bağıl nem %100’e ulaşır ve bulut tabanı (LCL) oluşur.',
    note: 'LCL üzerinde gizli yoğunlaşma ısısı açığa çıktığından hava artık her 100 m’de 0,5 °C (yaş adyabatik) soğur.',
    cameraPreset: 'windward_rain',
  },
  orografik_bulut: {
    id: 'orografik_bulut',
    mode: 'orografik',
    tag: 'Mod 1 · Yamaç & Föhn',
    label: 'Yamaç (Orografik) Yağışı',
    description:
      'Dağ yamacı boyunca zorunlu yükselen nemli hava yoğunlaşarak rüzgâr üstü yamaçlara bol yağmur, 0 °C donma çizgisi üzerinde ise kar bırakır.',
    note: 'Türkiye’de Doğu ve Batı Karadeniz kıyıları ile Toroslar’ın denize bakan yamaçları bu yağışın tipik örnekleridir.',
    cameraPreset: 'windward_rain',
  },
  fohn_yamac: {
    id: 'fohn_yamac',
    mode: 'orografik',
    tag: 'Mod 1 · Föhn Rüzgârı',
    label: 'Föhn Rüzgârı (+1,0 °C / 100 m)',
    description:
      'Nemini rüzgâr üstü yamaçta yağış olarak bırakan kuru hava, dağ zirvesini aşıp diğer yamaçtan alçalırken sürtünme ve sıkışmayla her 100 m’de 1,0 °C ısınır.',
    note: 'Çıkarken −0,5 °C/100 m soğuyup inerken +1,0 °C/100 m ısınması, iç vadide kıyıya kıyasla belirgin bir sıcaklık artışı (+ΔT) yaratır.',
    cameraPreset: 'fohn_leeward',
  },
  kar_erimesi: {
    id: 'kar_erimesi',
    mode: 'orografik',
    tag: 'Mod 1 · Föhn Etkisi',
    label: 'Föhn Kaynaklı Kar Erimesi',
    description:
      'Sıcak ve kuru Föhn rüzgârı kış ve ilkbahar aylarında yamaçlardaki kar örtüsünü hızla eriterek çığ ve sel riskini artırabilir.',
    note: 'Föhn aynı zamanda Rize gibi kıyı mikroklimalarında kış ılımanlığı ve tarım ürünlerinin erken olgunlaşmasına katkı sağlar.',
    cameraPreset: 'fohn_leeward',
  },
  yagmur_golgesi: {
    id: 'yagmur_golgesi',
    mode: 'orografik',
    tag: 'Mod 1 · Föhn Etkisi',
    label: 'Yağmur Gölgesi (Kuru İç Vadi)',
    description:
      'Dağın rüzgâr altı yamacındaki iç vadi, havanın nemini kıyı yamacında bırakması ve alçalırken ısınması nedeniyle kurak ve düşük bağıl nemli kalır.',
    note: 'Bağıl nemin %25’in altına düşmesi bitkilerde terleme ve su kaybını artırarak kurutucu etki yapar.',
    cameraPreset: 'fohn_leeward',
  },

  // Mode 2: Frontal
  soguk_kama: {
    id: 'soguk_kama',
    mode: 'cephe',
    tag: 'Mod 2 · Cephe Yağışı',
    label: 'Soğuk Hava Kütlesi (Kama)',
    description:
      'Yoğunluğu yüksek olan soğuk hava kütlesi yer yüzeyine yakın ilerleyerek kama biçiminde sıcak havanın altına sokulur.',
    note: 'Orta kuşakta kutup kökenli soğuk hava ile tropikal sıcak havanın karşılaşması cephe sistemlerini doğurur.',
    cameraPreset: 'front_wedge',
  },
  sicak_akis: {
    id: 'sicak_akis',
    mode: 'cephe',
    tag: 'Mod 2 · Cephe Yağışı',
    label: 'Yükselen Sıcak Nemli Hava',
    description:
      'Yoğunluğu daha düşük olan sıcak ve nemli hava, soğuk hava kamasının eğik yüzeyi boyunca yukarı doğru itilerek soğur.',
    note: 'Yükselen sıcak hava çiy noktasına ulaştığında geniş alanlı bulut örtüsü ve uzun süreli cephe yağışları oluşur.',
    cameraPreset: 'front_wedge',
  },
  cephe_hatti: {
    id: 'cephe_hatti',
    mode: 'cephe',
    tag: 'Mod 2 · Cephe Yağışı',
    label: 'Cephe Hattı & Karşılaşma',
    description:
      'Farklı sıcaklık ve nem özelliklerine sahip iki hava kütlesinin yer yüzeyinde temas ettiği geçiş kuşağıdır.',
    note: 'Türkiye’de özellikle kış aylarında Akdeniz ve Ege kıyılarında görülen yağışların büyük bölümü cephe kökenlidir.',
    cameraPreset: 'front_wedge',
  },
  cephe_bulutu: {
    id: 'cephe_bulutu',
    mode: 'cephe',
    tag: 'Mod 2 · Cephe Yağışı',
    label: 'Cephe Bulutu & Yağışı',
    description:
      'Eğik cephe yüzeyi boyunca geniş bir kuşakta yoğunlaşan nimbostratus ve kümülonimbus bulutları yaygın yağış bırakır.',
    note: 'Cephe yağışları orta kuşakta (30°–60° enlemleri) ve Akdeniz iklim kuşağında kış yağışlarının ana kaynağıdır.',
    cameraPreset: 'profile_side',
  },

  // Mode 3: Convective
  isinan_zemin: {
    id: 'isinan_zemin',
    mode: 'yukselim',
    tag: 'Mod 3 · Yükselim (Kırkikindi)',
    label: 'Güneşle Isınan Kara Zemini',
    description:
      'Özellikle ilkbahar sonu ve yaz başlarında güneş ışınlarıyla hızla ısınan karasal ova yüzeyi, üzerindeki hava tabakasını ısıtarak hafifletir.',
    note: 'Zemin sıcaklığı arttıkça dikey kararsızlık (termik kaldırma kuvveti) hızla yükselir.',
    cameraPreset: 'thermal_base',
  },
  termik_yukselim: {
    id: 'termik_yukselim',
    mode: 'yukselim',
    tag: 'Mod 3 · Yükselim (Kırkikindi)',
    label: 'Dikey Termik Yükselim',
    description:
      'Isınarak genleşen ve yoğunluğu azalan nemli hava sütunu dikey yönde hızla yükselirken kuru adyabatik (−1,0 °C/100 m) soğur.',
    note: 'Güçlü termik akımlar öğleden sonra (ikindi vakti) kısa sürede dev konvektif bulutlar geliştirir.',
    cameraPreset: 'thermal_base',
  },
  cb_ors_bulutu: {
    id: 'cb_ors_bulutu',
    mode: 'yukselim',
    tag: 'Mod 3 · Yükselim (Kırkikindi)',
    label: 'Kümülonimbus (Cb) Örs Bulutu',
    description:
      'Troposfer üst sınırına kadar büyüyerek örs şeklini alan dikey gelişimli fırtına bulutudur; şimşek, gök gürültüsü ve kısa süreli sağanak üretir.',
    note: 'Ekvatoral kuşakta yıl boyu, İç Anadolu ve Erzurum-Kars platosunda ise ilkbahar-yaz aylarında "Kırkikindi" yağışlarına yol açar.',
    cameraPreset: 'cb_anvil',
  },
  kirkikindi_yagisi: {
    id: 'kirkikindi_yagisi',
    mode: 'yukselim',
    tag: 'Mod 3 · Yükselim (Kırkikindi)',
    label: 'Yükselim (Kırkikindi) Sağanağı',
    description:
      'Kümülonimbus çekirdeğinden dar bir alana kısa sürede düşen şiddetli sağanak yağıştır; zaman zaman dolu eşlik edebilir.',
    note: 'COĞ.9.3.2 kapsamında Türkiye’de İç Anadolu’da ilkbaharda sık görülmesi halk arasında "Kırkikindi" adıyla anılır.',
    cameraPreset: 'cb_anvil',
  },
  hava_probu: {
    id: 'hava_probu',
    mode: 'orografik',
    tag: 'Canlı 3B Sensör',
    label: '3B Sıcaklık & Nem Probu',
    description:
      'Sahne üzerinde sürüklenerek bulunduğu yükseltideki sıcaklık (°C), bağıl nem (%), çiy noktası ve yağış durumunu anlık ölçen atmosferik sondadır.',
    note: 'Probu rüzgâr üstünden rüzgâr altına taşıyarak −0,5 °C/100 m ile +1,0 °C/100 m Föhn farkını doğrudan karşılaştırın.',
    cameraPreset: 'isometric',
  },
};

export function resolveHotspotInfo(id) {
  if (HOTSPOT_INFO[id]) return HOTSPOT_INFO[id];
  const alias = {
    cloud: 'orografik_bulut',
    lcl: 'yamac_lcl',
    fohn: 'fohn_yamac',
    front: 'cephe_hatti',
    cb: 'cb_ors_bulutu',
    probe: 'hava_probu',
  };
  return HOTSPOT_INFO[alias[id]] || null;
}

export const MISSION_STAGES = [
  {
    stage: 1,
    mode: 'orografik',
    title: 'Görev 1/4 · Yamaç Yağışı & LCL',
    taskType: 'probe_or_click_lcl',
    focusPreset: 'windward_rain',
    prompt:
      '3B Probu rüzgâr üstü yamaçtaki bulut/LCL kuşağına (Nem ≥ %98) getirin VEYA 3B sahnede yağışlı yamaç bulutuna tıklayın.',
    evaluateClick(pick) {
      if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B rüzgâr üstü yamaç veya bulut üzerine tıklayın.' };
      if (
        pick.featureId === 'yamac_lcl' ||
        pick.featureId === 'orografik_bulut' ||
        (Number.isFinite(pick.rhPct) && pick.rhPct >= 98)
      ) {
        return {
          ok: true,
          feedback: 'Doğru! Nemli hava rüzgâr üstü yamaçta LCL düzeyini aşarak %100 neme ulaştı ve yamaç yağışı oluşturdu.',
        };
      }
      return {
        ok: false,
        feedback: 'İpucu: 3B Probu sol (rüzgâr üstü) yamaçtaki bulut içine kaydırın veya bulutlu kıyı yamacına tıklayın.',
      };
    },
    quiz: {
      question:
        'Denizden gelen nemli hava kütlesinin kıyıya paralel uzanan yüksek dağ yamacı boyunca yükselerek oluşturduğu yağış türü ve Türkiye’deki en tipik bölgesi hangisidir?',
      options: [
        'Yamaç (orografik) yağışı — Doğu ve Batı Karadeniz kıyıları',
        'Yükselim (konveksiyonel) yağışı — Güneydoğu Anadolu ovaları',
        'Cephe yağışı — yalnızca kutup dairesi içi',
      ],
      correctIndex: 0,
      explanation:
        'Karadeniz ve Toros dağlarının kıyıya paralel uzanması, denizden gelen nemli havayı yükselmeye zorlayarak bol yamaç yağışına yol açar.',
    },
  },
  {
    stage: 2,
    mode: 'orografik',
    title: 'Görev 2/4 · Canlı Föhn Deneyi',
    taskType: 'fohn_lab',
    focusPreset: 'fohn_leeward',
    prompt:
      'Alt panelde Dağ ≥ 2200 m ve Nem ≥ %80 ayarlayarak iç vadide en az +6,0 °C Föhn ısınması (ΔT_föhn) ve kar erimesi oluşturun!',
    targets: { mountainHeightM: 2200, humidityPct: 80, fohnDeltaC: 6.0 },
    quiz: {
      question:
        'Föhn rüzgârının dağın diğer yamacından inerken iç vadide kıyıdan belirgin biçimde daha sıcak bir hava oluşturmasının temel fiziksel nedeni nedir?',
      options: [
        'Hava çıkarken yoğunlaşma ısısı nedeniyle 100 m’de 0,5 °C soğur; nemini bırakıp kuru olarak inerken 100 m’de 1,0 °C ısınır',
        'Dağın zirvesindeki kar örtüsü alçalan havayı doğrudan ısıtır',
        'Rüzgâr altı yamaçta deniz nemi iki katına çıkar',
      ],
      correctIndex: 0,
      explanation:
        'Yükselirken yaş adyabatik (−0,5 °C/100 m) soğuma ile alçalırken kuru adyabatik (+1,0 °C/100 m) ısınma arasındaki fark Föhn sıcaklık artışını doğurur.',
    },
  },
  {
    stage: 3,
    mode: 'cephe',
    title: 'Görev 3/4 · Cephe Karşılaşması',
    taskType: 'click_frontal',
    focusPreset: 'front_wedge',
    prompt:
      'Mod 2 (Cephe) 3B sahnesinde soğuk kama ile yükselen sıcak havanın buluştuğu Cephe Hattı / Bulut kuşağına tıklayın (veya probu merkeze getirin).',
    evaluateClick(pick) {
      if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B cephe sahnesi üzerine tıklayın.' };
      if (
        pick.featureId === 'cephe_hatti' ||
        pick.featureId === 'cephe_bulutu' ||
        pick.featureId === 'soguk_kama' ||
        pick.featureId === 'sicak_akis'
      ) {
        return {
          ok: true,
          feedback: 'Doğru! Yoğun soğuk hava kama gibi alta sokulurken sıcak nemli hava eğik cephe boyunca yükselerek yağış oluşturur.',
        };
      }
      return {
        ok: false,
        feedback: 'İpucu: Mavi soğuk hava kaması ile yükselen turuncu sıcak hava arasındaki cephe hattına veya bulut kuşağına tıklayın.',
      };
    },
    quiz: {
      question:
        'Orta kuşakta farklı karakterdeki soğuk ve sıcak hava kütlelerinin karşılaşmasıyla oluşan cephe yağışları Türkiye’de en çok hangi mevsim ve iklim bölgesinde etkilidir?',
      options: [
        'Yaz aylarında Doğu Anadolu yüksek platolarında',
        'Kış aylarında Akdeniz ve Ege iklim kuşağında',
        'Yalnızca yaz ortasında çöl kuşaklarında',
      ],
      correctIndex: 1,
      explanation:
        'Kışın orta kuşak cephesel sistemlerinin güneye sarkmasıyla Akdeniz ve Ege kıyılarında yoğun cephe yağışları görülür.',
    },
  },
  {
    stage: 4,
    mode: 'yukselim',
    title: 'Görev 4/4 · Kırkikindi (Cb) Deneyi',
    taskType: 'convective_lab',
    focusPreset: 'cb_anvil',
    prompt:
      'Mod 3 (Yükselim) panelinde Zemin ≥ 32 °C ve Nem ≥ %70 yaparak güçlü Kümülonimbus ve ≥ 25 mm/sa Kırkikindi yağışı oluşturun!',
    targets: { groundTempC: 32, humidityPct: 70, precipRate: 25 },
    quiz: {
      question:
        'COĞ.9.3.2 kazanımına göre Türkiye’de Yamaç, Cephe ve Yükselim (Kırkikindi) yağışlarının en belirgin görüldüğü bölgelerin doğru eşleştirilmesi hangisidir?',
      options: [
        'Yamaç: Karadeniz · Cephe: Akdeniz (kış) · Yükselim: İç Anadolu (ilkbahar-yaz)',
        'Yamaç: İç Anadolu · Cephe: Ekvator · Yükselim: yalnızca kutup kıyıları',
        'Her üç yağış türü de yalnızca kıyı dağlarında ve aynı mekanizmayla oluşur',
      ],
      correctIndex: 0,
      explanation:
        'Karadeniz kıyıları yamaç, Akdeniz kıyıları kış cephe, İç Anadolu ve Erzurum-Kars ise ilkbahar-yaz yükselim (Kırkikindi) yağışlarıyla öne çıkar.',
    },
  },
];

function createEmptyProgress() {
  return {
    activeStage: 1,
    stages: {
      1: { actionDone: false, quizDone: false },
      2: { actionDone: false, quizDone: false },
      3: { actionDone: false, quizDone: false },
      4: { actionDone: false, quizDone: false },
    },
  };
}

function loadSavedProgress() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return createEmptyProgress();
    const parsed = JSON.parse(raw);
    const base = createEmptyProgress();
    if (parsed && typeof parsed === 'object') {
      if (parsed.activeStage >= 1 && parsed.activeStage <= 4) base.activeStage = parsed.activeStage;
      for (const s of [1, 2, 3, 4]) {
        const st = parsed.stages?.[s];
        if (st && typeof st === 'object') {
          base.stages[s] = { actionDone: Boolean(st.actionDone), quizDone: Boolean(st.quizDone) };
        }
      }
    }
    return base;
  } catch {
    return createEmptyProgress();
  }
}

function saveProgress(state) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage quota errors
  }
}

function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function fmtTr(val, digits = 1) {
  return Number(val).toFixed(digits).replace('.', ',');
}

export function createProgressionController({
  mountEl,
  modeBadgeEl,
  tabBadgeEl,
  bannerEl,
  bannerTextEl,
  onSetSceneMode,
  onFocusPreset,
  onTargetModeChange,
  onSetupStage1,
  onSetupStage2,
  onApplyFohnSample,
  onSetupStage4,
  onApplyConvectiveSample,
  onMoveProbeToLcl,
  onAnnounce,
  onSwitchStudyMode,
}) {
  let studyMode = 'explore';
  let progress = loadSavedProgress();
  let settingUpStage = false;
  let transientClickFeedback = null;
  let transientQuizChoice = {};

  let latestOro = { mountainHeightM: 2400, humidityPct: 85, fohnDeltaC: 10.1 };
  let latestConv = { groundTempC: 34, humidityPct: 74, precipRate: 30 };

  function computeCompletion() {
    let subDone = 0;
    let stagesDone = 0;
    for (const s of [1, 2, 3, 4]) {
      const st = progress.stages[s];
      if (st.actionDone) subDone += 1;
      if (st.quizDone) subDone += 1;
      if (st.actionDone && st.quizDone) stagesDone += 1;
    }
    return {
      subDone,
      totalSub: 8,
      percent: Math.round((subDone / 8) * 100),
      stagesDone,
      allDone: stagesDone === 4,
    };
  }

  function isAwaitingTerrainClick() {
    if (studyMode !== 'task') return false;
    const comp = computeCompletion();
    if (comp.allDone) return false;
    const m = MISSION_STAGES[progress.activeStage - 1];
    const clickable = m.taskType === 'probe_or_click_lcl' || m.taskType === 'click_frontal';
    return clickable && !progress.stages[progress.activeStage].actionDone;
  }

  function syncTargetUI() {
    const awaiting = isAwaitingTerrainClick();
    onTargetModeChange?.(awaiting);
    if (bannerEl) {
      bannerEl.hidden = !awaiting;
      if (awaiting && bannerTextEl) {
        const m = MISSION_STAGES[progress.activeStage - 1];
        bannerTextEl.textContent = `Görev ${m.stage}/4: ${m.prompt}`;
      }
    }
  }

  function updateBadge() {
    const comp = computeCompletion();
    if (modeBadgeEl) modeBadgeEl.textContent = `${comp.stagesDone}/4`;
    if (tabBadgeEl) tabBadgeEl.textContent = `${comp.stagesDone}/4`;
  }

  function renderTaskMode() {
    const comp = computeCompletion();
    updateBadge();

    const stepperHtml = MISSION_STAGES.map((m) => {
      const st = progress.stages[m.stage];
      const done = st.actionDone && st.quizDone;
      const cur = !comp.allDone && m.stage === progress.activeStage;
      return `
        <button
          type="button"
          class="step-pill${done ? ' is-done' : ''}"
          data-task-stage="${m.stage}"
          ${cur ? 'aria-current="step"' : ''}
        >
          ${done ? '✓ ' : ''}${m.stage}/4
        </button>
      `;
    }).join('');

    if (comp.allDone) {
      mountEl.innerHTML = `
        <div class="prog-head">
          <h2 id="prog-heading" class="card-title">COĞ.9.3.2 Görev İlerlemesi</h2>
          <button type="button" class="btn-ghost-danger" data-action="reset-progress">Sıfırla</button>
        </div>
        <div class="progress-meta">
          <span>4/4 Görev Tamamlandı</span>
          <span class="progress-pct">%100</span>
        </div>
        <div class="progress-track" role="progressbar" aria-valuenow="100" aria-valuemin="0" aria-valuemax="100">
          <div class="progress-fill is-complete" style="width: 100%"></div>
        </div>
        <div class="task-stepper">${stepperHtml}</div>
        <div class="completion-box">
          <h3 class="completion-title">%100 Tamamlandı — COĞ.9.3.2 Özeti</h3>
          <ul class="takeaway-list">
            <li><strong>Yamaç &amp; Föhn:</strong> Nemli hava çıkarken LCL üstünde −0,5 °C/100 m soğur; kuru inerken +1,0 °C/100 m ısınarak Föhn ve kar erimesi oluşturur.</li>
            <li><strong>Cephe Yağışı:</strong> Orta kuşakta soğuk hava kaması sıcak nemli havayı yukarı iterek yaygın kış yağışları (Akdeniz/Ege) doğurur.</li>
            <li><strong>Yükselim (Kırkikindi):</strong> Isınan karasal zemin dikey termik akımla Kümülonimbus (Cb) örs bulutu ve kısa süreli sağanak üretir.</li>
          </ul>
          <p class="model-disclaimer">
            <strong>Bilimsel Model Notu:</strong> Bu 3B rüzgâr tüneli, adyabatik sıcaklık değişimi ve üç yağış mekanizmasını açıkça kavratmak üzere görsel ölçeklendirilmiş idealize bir öğretim modelidir.
          </p>
          <div class="task-footer-actions">
            <button type="button" class="btn-subtle" data-action="go-explore">Profile Dön</button>
            <button type="button" class="btn-primary" data-action="reset-progress">Yeniden Başlat</button>
          </div>
        </div>
      `;
      return;
    }

    const activeStage = progress.activeStage;
    const m = MISSION_STAGES[activeStage - 1];
    const st = progress.stages[activeStage];
    const stageComplete = st.actionDone && st.quizDone;

    let actionBlockHtml = '';
    if (m.taskType === 'probe_or_click_lcl') {
      const fb =
        transientClickFeedback && transientClickFeedback.stage === activeStage
          ? transientClickFeedback
          : st.actionDone
            ? { ok: true, text: 'Rüzgâr üstü bulut / LCL (%100 nem) kuşağı doğrulandı!' }
            : null;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · 3B Prob &amp; Sahne</span>
            <span class="task-status-tag">${st.actionDone ? 'Doğrulandı ✓' : 'Probu Taşı / Tıkla'}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          ${fb ? `<div class="task-feedback ${fb.ok ? 'is-success' : 'is-hint'}">${escapeHtml(fb.text)}</div>` : ''}
          ${
            !st.actionDone
              ? `<div class="task-footer-actions">
                  <button type="button" class="btn-subtle" data-action="focus-task-camera">Odakla</button>
                  <button type="button" class="btn-subtle" data-action="move-probe-lcl">Probu Buluta Getir</button>
                </div>`
              : ''
          }
        </div>
      `;
    } else if (m.taskType === 'fohn_lab') {
      const t = m.targets;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · Canlı Föhn Deneyi</span>
            <span class="task-status-tag">${st.actionDone ? 'Föhn Sağlandı ✓' : '3 Hedefi Tuttur'}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          <div class="target-checklist">
            <div class="target-chip ${latestOro.mountainHeightM >= t.mountainHeightM ? 'is-met' : ''}" id="chk-mtn">
              <span>Dağ</span><strong>${Math.round(latestOro.mountainHeightM)} m</strong>
            </div>
            <div class="target-chip ${latestOro.humidityPct >= t.humidityPct ? 'is-met' : ''}" id="chk-oro-rh">
              <span>Nem</span><strong>%${Math.round(latestOro.humidityPct)}</strong>
            </div>
            <div class="target-chip ${latestOro.fohnDeltaC >= t.fohnDeltaC ? 'is-met' : ''}" id="chk-fohn">
              <span>Föhn ΔT</span><strong>+${fmtTr(latestOro.fohnDeltaC, 1)}°C</strong>
            </div>
          </div>
          ${
            st.actionDone
              ? `<div class="task-feedback is-success">Harika! Yüksek dağ + yüksek nem koşullarında iç vadide belirgin Föhn ısınması ve kar erimesi oluştu.</div>`
              : `<div class="task-footer-actions"><button type="button" class="btn-subtle" data-action="apply-fohn-sample">Örnek Föhn Ayarı Uygula</button></div>`
          }
        </div>
      `;
    } else if (m.taskType === 'click_frontal') {
      const fb =
        transientClickFeedback && transientClickFeedback.stage === activeStage
          ? transientClickFeedback
          : st.actionDone
            ? { ok: true, text: 'Cephe yüzeyi ve soğuk-sıcak hava karşılaşması doğrulandı!' }
            : null;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · 3B Cephe Keşfi</span>
            <span class="task-status-tag">${st.actionDone ? 'Tamamlandı ✓' : 'Sahneye Tıkla'}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          ${fb ? `<div class="task-feedback ${fb.ok ? 'is-success' : 'is-hint'}">${escapeHtml(fb.text)}</div>` : ''}
          ${
            !st.actionDone
              ? `<div class="task-footer-actions"><button type="button" class="btn-subtle" data-action="focus-task-camera">Cepheye Odakla</button></div>`
              : ''
          }
        </div>
      `;
    } else if (m.taskType === 'convective_lab') {
      const t = m.targets;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · Kırkikindi (Cb) Deneyi</span>
            <span class="task-status-tag">${st.actionDone ? 'Cb Oluştu ✓' : '3 Hedefi Tuttur'}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          <div class="target-checklist">
            <div class="target-chip ${latestConv.groundTempC >= t.groundTempC ? 'is-met' : ''}" id="chk-gt">
              <span>Zemin</span><strong>${Math.round(latestConv.groundTempC)}°C</strong>
            </div>
            <div class="target-chip ${latestConv.humidityPct >= t.humidityPct ? 'is-met' : ''}" id="chk-conv-rh">
              <span>Nem</span><strong>%${Math.round(latestConv.humidityPct)}</strong>
            </div>
            <div class="target-chip ${latestConv.precipRate >= t.precipRate ? 'is-met' : ''}" id="chk-precip">
              <span>Yağış</span><strong>${Math.round(latestConv.precipRate)} mm</strong>
            </div>
          </div>
          ${
            st.actionDone
              ? `<div class="task-feedback is-success">Tebrikler! Güçlü termik yükselim dev Kümülonimbus (Cb) örs bulutu ve Kırkikindi sağanağı oluşturdu.</div>`
              : `<div class="task-footer-actions"><button type="button" class="btn-subtle" data-action="apply-conv-sample">Örnek Kırkikindi Uygula</button></div>`
          }
        </div>
      `;
    }

    const quizChoice = transientQuizChoice[activeStage];
    const letters = ['A', 'B', 'C'];
    const optionsHtml = m.quiz.options
      .map((opt, idx) => {
        let extra = '';
        if (st.quizDone && idx === m.quiz.correctIndex) extra = ' is-correct';
        else if (quizChoice && quizChoice.idx === idx) extra = quizChoice.isCorrect ? ' is-correct' : ' is-wrong';
        return `
          <button type="button" class="quiz-option${extra}" data-quiz-option="${idx}" aria-pressed="${st.quizDone && idx === m.quiz.correctIndex ? 'true' : 'false'}">
            <span class="quiz-opt-letter" aria-hidden="true">${letters[idx]}</span>
            <span>${escapeHtml(opt)}</span>
          </button>
        `;
      })
      .join('');

    const quizFb = st.quizDone
      ? `<div class="task-feedback is-success">${escapeHtml(m.quiz.explanation)}</div>`
      : quizChoice && !quizChoice.isCorrect
        ? `<div class="task-feedback is-hint">Yanıt doğru değil; adyabatik profili ve 3B probu inceleyip tekrar deneyin.</div>`
        : '';

    const nextBtn =
      stageComplete && activeStage < 4
        ? `<button type="button" class="btn-primary" data-action="next-stage">${activeStage + 1}. Göreve Geç</button>`
        : '';

    mountEl.innerHTML = `
      <div class="prog-head">
        <h2 id="prog-heading" class="card-title">${escapeHtml(m.title)}</h2>
        <button type="button" class="btn-ghost-danger" data-action="reset-progress">Sıfırla</button>
      </div>
      <div class="progress-meta">
        <span>COĞ.9.3.2 İlerleme (${comp.stagesDone}/4)</span>
        <span class="progress-pct">%${comp.percent}</span>
      </div>
      <div class="progress-track" role="progressbar" aria-valuenow="${comp.percent}" aria-valuemin="0" aria-valuemax="100">
        <div class="progress-fill" style="width: ${comp.percent}%"></div>
      </div>
      <div class="task-stepper">${stepperHtml}</div>

      ${actionBlockHtml}

      <div class="task-block ${st.quizDone ? 'is-done' : st.actionDone ? 'is-active' : ''}">
        <div class="task-block-head">
          <span class="task-kicker">Adım 2 · COĞ.9.3.2 Kontrolü</span>
          <span class="task-status-tag">${st.quizDone ? 'Doğru ✓' : '1 Soru'}</span>
        </div>
        <p class="task-prompt">${escapeHtml(m.quiz.question)}</p>
        <div class="quiz-options">${optionsHtml}</div>
        ${quizFb}
      </div>

      ${nextBtn ? `<div class="task-footer-actions"><span></span>${nextBtn}</div>` : ''}
    `;
  }

  function render() {
    updateBadge();
    renderTaskMode();
    syncTargetUI();
  }

  function selectTaskStage(stageNum, { setupScene = true } = {}) {
    progress.activeStage = Math.max(1, Math.min(4, stageNum));
    transientClickFeedback = null;
    saveProgress(progress);

    if (setupScene) {
      const m = MISSION_STAGES[progress.activeStage - 1];
      settingUpStage = true;
      try {
        if (m.stage === 1 && !progress.stages[1].actionDone) {
          onSetupStage1?.();
        } else if (m.stage === 2 && !progress.stages[2].actionDone) {
          onSetupStage2?.();
        } else if (m.stage === 4 && !progress.stages[4].actionDone) {
          onSetupStage4?.();
        } else {
          onSetSceneMode?.(m.mode);
          if (m.focusPreset) onFocusPreset?.(m.focusPreset);
        }
      } finally {
        settingUpStage = false;
      }
    }
    render();
  }

  function setStudyMode(nextMode) {
    studyMode = nextMode === 'task' ? 'task' : 'explore';
    if (studyMode === 'task') {
      const comp = computeCompletion();
      if (!comp.allDone) {
        const cur = progress.stages[progress.activeStage];
        if (cur.actionDone && cur.quizDone) {
          const open = [1, 2, 3, 4].find((s) => !(progress.stages[s].actionDone && progress.stages[s].quizDone));
          if (open) progress.activeStage = open;
        }
        selectTaskStage(progress.activeStage, { setupScene: true });
        return;
      }
    }
    render();
  }

  function updateProbe(probeData) {
    if (!probeData || settingUpStage || studyMode !== 'task') return;
    if (progress.activeStage === 1 && !progress.stages[1].actionDone && probeData.mode === 'orografik') {
      const rh = Number(probeData.rhPct ?? probeData.rh_pct ?? 0);
      const x = Number(probeData.probeX ?? probeData.x ?? 0);
      const inCloud = Boolean(probeData.inCloud ?? probeData.in_cloud ?? false);
      if ((inCloud || rh >= 98) && x <= 0.5 && x >= -5.2) {
        progress.stages[1].actionDone = true;
        transientClickFeedback = {
          stage: 1,
          ok: true,
          text: `Harika! Prob rüzgâr üstü bulut kuşağında %${Math.round(rh)} bağıl nem ölçtü.`,
        };
        saveProgress(progress);
        onAnnounce?.('Görev 1 yoğunlaşma kuşağı prob ölçümü tamamlandı!');
        render();
      }
    }
    if (progress.activeStage === 3 && !progress.stages[3].actionDone && probeData.mode === 'cephe') {
      const x = Number(probeData.probeX ?? probeData.x ?? 99);
      const inCloud = Boolean(probeData.inCloud ?? probeData.in_cloud ?? false);
      if (inCloud && Math.abs(x) <= 2.4) {
        progress.stages[3].actionDone = true;
        transientClickFeedback = {
          stage: 3,
          ok: true,
          text: 'Prob cephe karşılaşma ve bulut kuşağında yağış yoğunlaşmasını doğruladı!',
        };
        saveProgress(progress);
        onAnnounce?.('Görev 3 cephe kuşağı doğrulandı!');
        render();
      }
    }
  }

  function updateOrographic(metrics, params) {
    latestOro = {
      mountainHeightM: Number(params?.mountainHeightM ?? metrics?.mountainHeightM ?? metrics?.mountain_height_m ?? 2400),
      humidityPct: Number(params?.humidityPct ?? metrics?.humidityPct ?? metrics?.humidity_pct ?? 85),
      fohnDeltaC: Number(metrics?.fohnDeltaC ?? metrics?.fohn_delta_c ?? 0),
    };
    if (settingUpStage || studyMode !== 'task' || progress.activeStage !== 2) return;
    const st2 = progress.stages[2];
    const t = MISSION_STAGES[1].targets;
    const met =
      latestOro.mountainHeightM >= t.mountainHeightM &&
      latestOro.humidityPct >= t.humidityPct &&
      latestOro.fohnDeltaC >= t.fohnDeltaC;

    if (!st2.actionDone && met) {
      st2.actionDone = true;
      saveProgress(progress);
      onAnnounce?.('Tebrikler! Canlı Föhn ısınma hedefleri sağlandı.');
      render();
    } else if (!st2.actionDone) {
      const upd = (id, ok, text) => {
        const el = mountEl.querySelector(`#${id}`);
        if (!el) return;
        el.classList.toggle('is-met', ok);
        const s = el.querySelector('strong');
        if (s) s.textContent = text;
      };
      upd('chk-mtn', latestOro.mountainHeightM >= t.mountainHeightM, `${Math.round(latestOro.mountainHeightM)} m`);
      upd('chk-oro-rh', latestOro.humidityPct >= t.humidityPct, `%${Math.round(latestOro.humidityPct)}`);
      upd('chk-fohn', latestOro.fohnDeltaC >= t.fohnDeltaC, `+${fmtTr(latestOro.fohnDeltaC, 1)}°C`);
    }
  }

  function updateConvective(metrics, params) {
    latestConv = {
      groundTempC: Number(params?.groundTempC ?? metrics?.groundTempC ?? metrics?.ground_temp_c ?? 34),
      humidityPct: Number(params?.humidityPct ?? metrics?.humidityPct ?? metrics?.humidity_pct ?? 74),
      precipRate: Number(metrics?.precipRateMmH ?? metrics?.precip_rate_mm_h ?? metrics?.precipRate ?? 0),
    };
    if (settingUpStage || studyMode !== 'task' || progress.activeStage !== 4) return;
    const st4 = progress.stages[4];
    const t = MISSION_STAGES[3].targets;
    const met =
      latestConv.groundTempC >= t.groundTempC &&
      latestConv.humidityPct >= t.humidityPct &&
      latestConv.precipRate >= t.precipRate;

    if (!st4.actionDone && met) {
      st4.actionDone = true;
      saveProgress(progress);
      onAnnounce?.('Tebrikler! Güçlü Kümülonimbus ve Kırkikindi sağanağı oluşturuldu.');
      render();
    } else if (!st4.actionDone) {
      const upd = (id, ok, text) => {
        const el = mountEl.querySelector(`#${id}`);
        if (!el) return;
        el.classList.toggle('is-met', ok);
        const s = el.querySelector('strong');
        if (s) s.textContent = text;
      };
      upd('chk-gt', latestConv.groundTempC >= t.groundTempC, `${Math.round(latestConv.groundTempC)}°C`);
      upd('chk-conv-rh', latestConv.humidityPct >= t.humidityPct, `%${Math.round(latestConv.humidityPct)}`);
      upd('chk-precip', latestConv.precipRate >= t.precipRate, `${Math.round(latestConv.precipRate)} mm`);
    }
  }

  function handleTerrainPick(pickResult) {
    if (!isAwaitingTerrainClick()) return null;
    const activeStage = progress.activeStage;
    const m = MISSION_STAGES[activeStage - 1];
    if (!m.evaluateClick) return null;
    const evalRes = m.evaluateClick(pickResult);
    transientClickFeedback = { stage: activeStage, ok: evalRes.ok, text: evalRes.feedback };

    if (evalRes.ok) {
      progress.stages[activeStage].actionDone = true;
      saveProgress(progress);
      onAnnounce?.(`Görev ${activeStage} sahne keşfi tamamlandı.`);
    } else {
      onAnnounce?.(evalRes.feedback);
    }
    render();
    return evalRes;
  }

  function focusActiveTaskCamera() {
    const m = MISSION_STAGES[progress.activeStage - 1];
    if (!m) return;
    onSetSceneMode?.(m.mode);
    if (m.focusPreset) onFocusPreset?.(m.focusPreset);
  }

  function resetProgress() {
    progress = createEmptyProgress();
    transientClickFeedback = null;
    transientQuizChoice = {};
    saveProgress(progress);
    selectTaskStage(1, { setupScene: true });
    onAnnounce?.('Görev ilerlemesi sıfırlandı.');
  }

  mountEl.addEventListener('click', (event) => {
    const target = event.target.closest('button');
    if (!target || !mountEl.contains(target)) return;

    const stg = target.dataset.taskStage;
    if (stg) {
      selectTaskStage(Number(stg));
      return;
    }

    const qIdx = target.dataset.quizOption;
    if (qIdx !== undefined) {
      const idx = Number(qIdx);
      const activeStage = progress.activeStage;
      const m = MISSION_STAGES[activeStage - 1];
      const isCorrect = idx === m.quiz.correctIndex;
      transientQuizChoice[activeStage] = { idx, isCorrect };
      if (isCorrect) {
        progress.stages[activeStage].quizDone = true;
        saveProgress(progress);
        onAnnounce?.(`Doğru yanıt! ${m.quiz.explanation}`);
      } else {
        onAnnounce?.('Yanıt doğru değil, tekrar deneyin.');
      }
      render();
      return;
    }

    const action = target.dataset.action;
    if (action === 'go-explore') onSwitchStudyMode?.('explore');
    else if (action === 'reset-progress') resetProgress();
    else if (action === 'focus-task-camera') focusActiveTaskCamera();
    else if (action === 'move-probe-lcl') onMoveProbeToLcl?.();
    else if (action === 'apply-fohn-sample') onApplyFohnSample?.();
    else if (action === 'apply-conv-sample') onApplyConvectiveSample?.();
    else if (action === 'next-stage' && progress.activeStage < 4) selectTaskStage(progress.activeStage + 1);
  });

  render();

  return {
    getStudyMode: () => studyMode,
    setStudyMode,
    updateProbe,
    updateOrographic,
    updateConvective,
    handleTerrainPick,
    isAwaitingTerrainClick,
    focusActiveTaskCamera,
    resetProgress,
    getCompletion: computeCompletion,
    getActiveTaskStage: () => progress.activeStage,
  };
}
