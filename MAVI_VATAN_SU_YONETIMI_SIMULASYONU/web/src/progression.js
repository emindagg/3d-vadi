/**
 * progression.js — COĞ.11.3.2 Guided 4-Stage Student Progression:
 *   Görev 1 (Mod 1): 3B Kıta Sahanlığı tıklama + Kara Suları / Kıta Sahanlığı / MEB ayrımı
 *   Görev 2 (Mod 1): Kara Suları 6 → 12 Deniz Mili canlı gözlem + BMDHS / hakkaniyet sorusu
 *   Görev 3 (Mod 2): 3B Uluslararası Sınır / Aşağı Çığır veya KKTC Su Hattı tıklama + Sınıraşan su ayrımı
 *   Görev 4 (Mod 2): Kurak yıl (%70) canlı 4 boyutlu denge deneyi (Eko >= 75, Çev >= 70, Pol >= 75) + sentez sorusu
 */

const STORAGE_KEY = 'mavi_vatan_su_yonetimi_progress_v1';

/**
 * Rich COĞ.11.3.2 Turkish Hotspot Knowledge Base across BOTH modes.
 */
export const HOTSPOT_INFO = {
  // Mode 1: Mavi Vatan
  ic_sular: {
    id: 'ic_sular',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'İç Sular ve Esas Hat',
    description:
      'Kıyı girintilerini ve körfez ağızlarını birleştiren düz esas hattın kara tarafında kalan sulardır. Devletin kara ülkesiyle eşdeğer tam egemenliği geçerlidir.',
    note: 'Diğer tüm deniz yetki alanları (Kara Suları, Bitişik Bölge, MEB) esas hattan deniz yönüne ölçülür.',
    cameraPreset: 'isometric',
  },
  kara_sulari: {
    id: 'kara_sulari',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'Kara Suları (3–12 Mil)',
    description:
      'Esas hattan itibaren en fazla 12 deniz miline kadar uzanabilen, kıyı devletinin hava sahası, su sütunu ve deniz tabanı üzerinde egemen olduğu kuşaktır.',
    note: 'Yabancı gemilerin yalnızca barışçıl (zararsız) geçiş hakkı vardır; yarı kapalı denizlerde 12 mil genişletme açık deniz koridorunu daraltır.',
    cameraPreset: 'territorial_top',
  },
  bitisik_bolge: {
    id: 'bitisik_bolge',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'Bitişik Bölge (24 Mil)',
    description:
      'Kara sularının dış sınırından başlayıp esas hattan 24 deniz miline kadar uzanan, gümrük, maliye, sağlık ve göç denetimi yetkisi veren geçiş kuşağıdır.',
    note: 'Tam egemenlik alanı değildir; kıyı devletine önleyici ve cezalandırıcı denetim hakları tanır.',
    cameraPreset: 'territorial_top',
  },
  kita_sahanligi: {
    id: 'kita_sahanligi',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'Kıta Sahanlığı (0–200 m)',
    description:
      'Kara kütlesinin deniz altında doğal uzantısını oluşturan sığ sahanlık ve yamaçtır. Kıyı devleti ilan gerekmeksizin baştan itibaren deniz tabanı ve altındaki maden/hidrokarbon kaynaklarında egemen haklara sahiptir.',
    note: 'Önemli ayrım: Kıta sahanlığı yalnızca deniz tabanı ve toprak altını kapsar; üzerindeki su sütunu ve hava sahasını kapsamaz.',
    cameraPreset: 'shelf_cutaway',
  },
  meb: {
    id: 'meb',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'Münhasır Ekonomik Bölge (200 Mil)',
    description:
      'Esas hattan en çok 200 deniz miline kadar ilan edilebilen; hem su sütunundaki balıkçılık/rüzgâr-akıntı enerjisi hem de deniz tabanındaki enerji kaynakları üzerinde egemen hak sağlayan alandır.',
    note: 'MEB kendiliğinden doğmaz, ilan edilmesi gerekir; uluslararası seyrüsefer, üst uçuş ve kablo/boru hattı döşeme özgürlüğü sürer.',
    cameraPreset: 'isometric',
  },
  sondaj_gemisi: {
    id: 'sondaj_gemisi',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'Sismik Araştırma & Sondaj',
    description:
      'Kıta sahanlığı ve MEB sınırları içinde hidrokarbon (doğal gaz/petrol) arama ve deniz tabanı haritalama görevlerini yürüten açık deniz platformu ve gemileri.',
    note: 'Mavi Vatan stratejisi enerji arz güvenliği, deniz taşımacılığı ve sürdürülebilir deniz kaynakları yönetimini birleştirir.',
    cameraPreset: 'drilling_vessel',
  },
  acik_deniz: {
    id: 'acik_deniz',
    mode: 'mavi_vatan',
    tag: 'Mod 1 · Mavi Vatan',
    label: 'Açık Deniz (>200 Mil)',
    description:
      'Hiçbir devletin egemenliğine tabi olmayan, tüm kıyı ve kıyıya çıkışı bulunmayan devletlerin seyrüsefer, üst uçuş ve bilimsel araştırma özgürlüğüne açık uluslararası sulardır.',
    note: 'Yarı kapalı denizlerde kara sularının tek taraflı genişletilmesi açık deniz serbest geçiş koridorlarını doğrudan etkiler.',
    cameraPreset: 'island_corridor',
  },

  // Mode 2: Sınıraşan Sular & KKTC
  baraj_hes: {
    id: 'baraj_hes',
    mode: 'sinirasan',
    tag: 'Mod 2 · Sınıraşan Havza',
    label: 'Yukarı Çığır (Baraj & HES)',
    description:
      'Akarsuyun kaynak bölgesindeki dağlık vadide elektrik üretimi, taşkın kontrolü ve sulama depolaması sağlayan hidroelektrik baraj kompleksidir.',
    note: 'Yukarı çığırda aşırı su tutulması, aşağıdaki komşu ülkenin tarım ve sulak alan debisini kritik düzeyde düşürebilir.',
    cameraPreset: 'dam_hes',
  },
  sulama_ovasi: {
    id: 'sulama_ovasi',
    mode: 'sinirasan',
    tag: 'Mod 2 · Sınıraşan Havza',
    label: 'Tarımsal Sulama Ovası',
    description:
      'Orta çığırdaki geniş alüvyal ovada tarımsal üretimin yürütüldüğü alandır. Salma sulamada suyun yaklaşık %45’i buharlaşma ve sızmayla kaybolurken damla sulamada kayıp %10’a iner.',
    note: 'Modern damla sulama, tarımsal verimi korurken aşağı çığıra bırakılan çevresel ve diplomatik debiyi güvence altına alır.',
    cameraPreset: 'isometric',
  },
  sinir_hatti: {
    id: 'sinir_hatti',
    mode: 'sinirasan',
    tag: 'Mod 2 · Sınıraşan Havza',
    label: 'Uluslararası Sınır Hattı',
    description:
      'Bir ülkeden doğup sınırı dik/eğik keserek başka ülkeye akan akarsulara "sınıraşan su", iki ülke arasında sınır çizgisi oluşturan akarsulara ise "sınır oluşturan su" denir.',
    note: 'Sınıraşan sularda hakça, makul ve optimum kullanım ilkeleri bölgesel su diplomasisinin temelini oluşturur.',
    cameraPreset: 'border_downstream',
  },
  asagi_cigir: {
    id: 'asagi_cigir',
    mode: 'sinirasan',
    tag: 'Mod 2 · Sınıraşan Havza',
    label: 'Aşağı Çığır & Sulak Alan',
    description:
      'Sınır ötesindeki komşu ülke toprakları ve nehrin denize ulaştığı delta ekosistemidir. Ekolojik debi eşiğinin altına inilmesi biyoçeşitlilik kaybına ve diplomatik gerilime yol açar.',
    note: 'COĞ.11.3.2 kapsamında su yönetimi yalnızca ekonomik değil; çevresel, politik ve sosyokültürel boyutlarıyla birlikte değerlendirilir.',
    cameraPreset: 'border_downstream',
  },
  kktc_hatti: {
    id: 'kktc_hatti',
    mode: 'sinirasan',
    tag: 'Mod 2 · KKTC Su Projesi',
    label: 'KKTC Deniz Altı Su Hattı (250 m)',
    description:
      'Anadolu’daki Alaköprü Barajı’ndan alınan tatlı suyun, Akdeniz tabanından 250 m derinlikte askıda gerdirilmiş borularla KKTC Geçitköy Barajı’na ulaştırıldığı stratejik mühendislik projesidir.',
    note: 'Dünyada ilk kez uygulanan askılı deniz geçişi teknolojisiyle KKTC’nin uzun vadeli içme ve tarımsal su güvenliği sağlanır.',
    cameraPreset: 'kktc_pipeline',
  },
};

export function resolveHotspotInfo(id) {
  if (HOTSPOT_INFO[id]) return HOTSPOT_INFO[id];
  const alias = {
    esas_hat: 'ic_sular',
    ada_koridor: 'acik_deniz',
    delta_sulak: 'asagi_cigir',
    kktc_pipeline: 'kktc_hatti',
  };
  return HOTSPOT_INFO[alias[id]] || null;
}

/**
 * 4-Stage COĞ.11.3.2 Guided Tasks across BOTH Modes.
 */
export const MISSION_STAGES = [
  {
    stage: 1,
    mode: 'mavi_vatan',
    title: 'Görev 1/4 · Kıta Sahanlığı Keşfi',
    short: 'Kıta Sahanlığı',
    taskType: 'click',
    focusPreset: 'shelf_cutaway',
    prompt:
      'Mod 1 (Mavi Vatan) 3B sahnesinde deniz tabanındaki altın-kehribar Kıta Sahanlığı katmanına (veya üzerindeki sondaj gemisine) tıklayın.',
    evaluateClick(pick) {
      if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B deniz/batimetri modeli üzerine tıklayın.' };
      if (pick.featureId === 'kita_sahanligi' || pick.featureId === 'sondaj_gemisi') {
        return {
          ok: true,
          feedback:
            'Doğru! Kıta sahanlığı kara kütlesinin deniz altındaki doğal uzantısıdır ve deniz tabanı/altı kaynak haklarını kapsar.',
        };
      }
      return {
        ok: false,
        feedback:
          'İpucu: "Batimetri Kesiti" kamerasına odaklanarak sığ deniz tabanındaki altın-kehribar Kıta Sahanlığı kuşağına veya sondaj gemisine tıklayın.',
      };
    },
    quiz: {
      question:
        'Deniz hukukunda Kıta Sahanlığı ile Münhasır Ekonomik Bölge (MEB) arasındaki temel yetki farkı aşağıdakilerden hangisidir?',
      options: [
        'Kıta sahanlığı yalnızca deniz tabanı ve toprak altını kapsar; MEB ise hem deniz tabanını hem de üzerindeki su sütunu kaynaklarını (balıkçılık, enerji) kapsar',
        'Kıta sahanlığı 12 deniz miliyle sınırlıdır; MEB yalnızca hava sahasını kapsar',
        'MEB ilan edilmeden kendiliğinden doğar; kıta sahanlığı yalnızca açık denizde geçerlidir',
      ],
      correctIndex: 0,
      explanation:
        'Kıta sahanlığı doğal uzantı gereği baştan itibaren deniz tabanı ve altını kapsarken, MEB ilanla su sütunu + deniz tabanı ekonomik haklarını sağlar.',
    },
  },
  {
    stage: 2,
    mode: 'mavi_vatan',
    title: 'Görev 2/4 · Yarı Kapalı Deniz (6 → 12 Mil)',
    short: '6 → 12 Mil',
    taskType: 'nm_slider',
    focusPreset: 'territorial_top',
    prompt:
      'Sol paneldeki "Kara Suları Genişliği" kaydırıcısını (veya 12 Mil düğmesini) 12 Deniz Mili düzeyine çıkararak açık deniz koridorundaki daralmayı gözlemleyin.',
    quiz: {
      question:
        'Ege Denizi gibi çok sayıda ada barındıran yarı kapalı bir denizde kara sularının 6 milden 12 mile genişletilmesi hangi coğrafi ve hukuki sonucu doğurur?',
      options: [
        'Açık deniz geçiş koridoru genişler ve tüm devletlerin serbest geçişi kolaylaşır',
        'Açık deniz alanı hızla daralır; uluslararası seyrüsefer hakkaniyet ve deniz ulaşımı dengesi açısından kısıtlanır',
        'Kıta sahanlığı derinliği 200 metreden 5000 metreye yükselir',
      ],
      correctIndex: 1,
      explanation:
        'Yarı kapalı denizlerde kara sularının 12 mile çıkması açık deniz koridorunu ciddi biçimde daraltır; bu nedenle BMDHS ve uluslararası hukukta hakkaniyet ilkesi esastır.',
    },
  },
  {
    stage: 3,
    mode: 'sinirasan',
    title: 'Görev 3/4 · Sınıraşan Sular & KKTC Hattı',
    short: 'Sınır & KKTC',
    taskType: 'click',
    focusPreset: 'border_downstream',
    prompt:
      'Mod 2 (Sınıraşan Sular) 3B sahnesinde kırmızı-beyaz Uluslararası Sınır Hattı / Aşağı Çığır bölgesine VEYA güneydeki KKTC Deniz Altı Su Hattı’na tıklayın.',
    evaluateClick(pick) {
      if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B havza modeli üzerine tıklayın.' };
      if (
        pick.featureId === 'sinir_hatti' ||
        pick.featureId === 'asagi_cigir' ||
        pick.featureId === 'kktc_hatti'
      ) {
        const msg =
          pick.featureId === 'kktc_hatti'
            ? '250 m derinlikte askılı KKTC Deniz Altı Su İletim Hattı’nı tam isabetle buldunuz!'
            : 'Uluslararası sınır geçişini ve aşağı çığır havzasını doğru tespit ettiniz!';
        return { ok: true, feedback: msg };
      }
      return {
        ok: false,
        feedback:
          'İpucu: Havzanın doğusundaki kırmızı-beyaz Uluslararası Sınır Hattı / Aşağı Çığır deltasını veya güney kıyıdaki turkuaz KKTC Su Hattı’nı tıklayın.',
      };
    },
    quiz: {
      question:
        'Bir ülkenin topraklarından doğup uluslararası sınırı aşarak başka bir ülkenin topraklarından denize ulaşan akarsu (ör. Fırat, Dicle) ile iki ülke arasında sınır çizgisi oluşturan akarsu (ör. Meriç) nasıl adlandırılır?',
      options: [
        'Sırasıyla "kapalı havza" ve "iç sular"',
        'Sırasıyla "sınıraşan su" ve "sınır oluşturan su"',
        'Her ikisi de yalnızca "açık deniz akıntısı" olarak adlandırılır',
      ],
      correctIndex: 1,
      explanation:
        'Sınırı kesip komşu ülkeye geçen akarsular sınıraşan su, devletler arası sınırı doğrudan çizen akarsular ise sınır oluşturan su olarak tanımlanır.',
    },
  },
  {
    stage: 4,
    mode: 'sinirasan',
    title: 'Görev 4/4 · Kurak Yıl Denge Deneyi',
    short: '4 Boyutlu Denge',
    taskType: 'balance_lab',
    focusPreset: 'isometric',
    prompt:
      'Kurak yıl (%70 yağış) senaryosunda Damla Sulama ve dengeli baraj/sulama ayarlarıyla aynı anda Ekonomik ≥ %75, Çevresel ≥ %70 ve Politik ≥ %75 hedeflerini tutturun!',
    targets: { eco: 75, env: 70, pol: 75 },
    quiz: {
      question:
        'COĞ.11.3.2 kazanımı çerçevesinde kurak yıllarda sınıraşan bir akarsu havzasında hem tarımsal-enerji üretimini hem ekosistem sağlığını hem de komşu ülkelerle diplomatik barışı korumanın en sürdürülebilir yolu hangisidir?',
      options: [
        'Salma sulamayı artırıp barajda suyun %80’ini tutarak aşağı çığıra su bırakmamak',
        'Su kaybını azaltan damla sulamaya geçmek, bilimsel verilere dayalı dengeli baraj/sulama planlaması ve hakça su iş birliği yürütmek',
        'Tüm hidroelektrik ve tarım faaliyetlerini tamamen durdurmak',
      ],
      correctIndex: 1,
      explanation:
        'Damla sulama su kaybını %45’ten %10’a düşürerek hem ekonomik üretimi hem aşağı çığır ekosistemini hem de bölgesel su diplomasisini birlikte korur.',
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
    // Ignore storage errors
  }
}

function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

export function createProgressionController({
  mountEl,
  modeBadgeEl,
  tabBadgeEl,
  bannerEl,
  bannerTextEl,
  onSetSceneMode,
  onFocusPreset,
  onOpenHotspot,
  onTargetModeChange,
  onSetupMission2,
  onSetupMission4Drought,
  onApplyBalancedPlan,
  onAnnounce,
  onSwitchStudyMode,
}) {
  let studyMode = 'explore'; // 'explore' | 'task'
  let activeSceneMode = 'mavi_vatan';
  let latestNm = 6;
  let latestBalance = { eco: 75, env: 70, pol: 72, soc: 78 };
  let progress = loadSavedProgress();
  let settingUpStage = false;
  let transientClickFeedback = null;
  let transientQuizChoice = {};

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
    return m.taskType === 'click' && !progress.stages[progress.activeStage].actionDone;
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

  function renderExplore() {
    const comp = computeCompletion();
    const isMV = activeSceneMode === 'mavi_vatan';
    const title = isMV ? 'Mod 1 · Mavi Vatan Deniz Yetki Alanları' : 'Mod 2 · Sınıraşan Sular ve KKTC Su Hattı';
    const summary = isMV
      ? 'Kıyıdan abisal düzlüğe batimetri değişimini izleyin; Kara Suları genişliğini (3–12 Mil) değiştirerek yarı kapalı deniz koridoruna ve Haklar Matrisi’ne etkisini keşfedin.'
      : 'Baraj/HES, tarımsal sulama (Salma vs Damla), kurak iklim ve 250 m askılı KKTC deniz altı su hattı ile 4 boyutlu COĞ.11.3.2 dengesini test edin.';
    const chips = isMV
      ? ['ic_sular', 'kara_sulari', 'kita_sahanligi', 'meb', 'sondaj_gemisi']
      : ['baraj_hes', 'sulama_ovasi', 'sinir_hatti', 'asagi_cigir', 'kktc_hatti'];

    const chipsHtml = chips
      .map((id) => {
        const info = HOTSPOT_INFO[id];
        return info ? `<button type="button" class="explore-chip" data-open-hotspot="${escapeHtml(id)}">${escapeHtml(info.label)}</button>` : '';
      })
      .join('');

    mountEl.innerHTML = `
      <div class="prog-head">
        <span class="stage-chip">${isMV ? 'Mod 1 · Deniz Hukuku' : 'Mod 2 · Havza Yönetimi'}</span>
        <span class="task-status-tag">COĞ.11.3.2</span>
      </div>
      <h2 id="prog-heading" class="prog-title">${escapeHtml(title)}</h2>
      <p class="prog-summary">${escapeHtml(summary)}</p>
      <div class="explore-chips" aria-label="Temel kavramlar">${chipsHtml}</div>
      <div class="explore-cta-row">
        <span class="explore-tip">3B pinlere tıklayarak açıklama açın</span>
        <button type="button" class="btn-primary" data-action="start-tasks">
          ${comp.stagesDone > 0 && !comp.allDone ? `Göreve Devam (${comp.stagesDone}/4)` : 'Görev Moduna Geç'}
        </button>
      </div>
    `;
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
          <h2 id="prog-heading" class="card-title">COĞ.11.3.2 Görev İlerlemesi</h2>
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
          <h3 class="completion-title">%100 Tamamlandı — COĞ.11.3.2 Özeti</h3>
          <ul class="takeaway-list">
            <li><strong>Mavi Vatan:</strong> Kıta sahanlığı deniz tabanı/altı haklarını; MEB ise 200 mile kadar su sütunu + taban haklarını kapsar; yarı kapalı denizlerde hakkaniyet ilkesi esastır.</li>
            <li><strong>Sınıraşan Sular:</strong> Sınırı aşan nehirlerde damla sulama ve dengeli baraj yönetimi, kurak yıllarda bile ekonomik-çevresel-politik dengeyi korur.</li>
            <li><strong>KKTC Su Hattı:</strong> 250 m askılı deniz geçişi teknolojisiyle bölgesel su güvencesi ve sosyokültürel dayanışma sağlanır.</li>
          </ul>
          <p class="model-disclaimer">
            <strong>Bilimsel Model Notu:</strong> Bu çift modlu laboratuvar, deniz yetki kuşakları ile sınıraşan su dengesinin temel ilkelerini kavratmak üzere görsel ölçeklendirilmiş idealize bir öğretim modelidir.
          </p>
          <div class="task-footer-actions">
            <button type="button" class="btn-subtle" data-action="go-explore">Serbest Keşfe Geç</button>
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
    if (m.taskType === 'click') {
      const fb =
        transientClickFeedback && transientClickFeedback.stage === activeStage
          ? transientClickFeedback
          : st.actionDone
            ? { ok: true, text: '3B hedef doğrulandı. Şimdi kavrama sorusunu yanıtlayın.' }
            : null;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · 3B Sahne Keşfi</span>
            <span class="task-status-tag">${st.actionDone ? 'Tamamlandı ✓' : 'Sahneye Tıkla'}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          ${fb ? `<div class="task-feedback ${fb.ok ? 'is-success' : 'is-hint'}">${escapeHtml(fb.text)}</div>` : ''}
          ${
            !st.actionDone
              ? `<div class="task-footer-actions"><button type="button" class="btn-subtle" data-action="focus-task-camera">Hedef Açıya Odakla</button></div>`
              : ''
          }
        </div>
      `;
    } else if (m.taskType === 'nm_slider') {
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · Canlı Deniz Mili Deneyi</span>
            <span class="task-status-tag">${st.actionDone ? '12 Mil Doğrulandı ✓' : `Güncel: ${latestNm} Mil`}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          ${
            st.actionDone
              ? `<div class="task-feedback is-success">12 Deniz Mili senaryosunda açık deniz koridorunun belirgin biçimde daraldığını gözlemlediniz!</div>`
              : `<div class="task-footer-actions"><button type="button" class="btn-subtle" data-action="apply-12nm">12 Deniz Mili Uygula</button></div>`
          }
        </div>
      `;
    } else if (m.taskType === 'balance_lab') {
      const eco = Math.round(latestBalance.eco);
      const env = Math.round(latestBalance.env);
      const pol = Math.round(latestBalance.pol);
      const t = m.targets;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · Kurak Yıl (%70) Denge Deneyi</span>
            <span class="task-status-tag">${st.actionDone ? 'Denge Sağlandı ✓' : '3 Hedefi Tuttur'}</span>
          </div>
          <p class="task-prompt">${escapeHtml(m.prompt)}</p>
          <div class="target-checklist">
            <div class="target-chip ${eco >= t.eco ? 'is-met' : ''}" id="chk-eco"><span>Ekonomik</span><strong>%${eco} / ${t.eco}</strong></div>
            <div class="target-chip ${env >= t.env ? 'is-met' : ''}" id="chk-env"><span>Çevresel</span><strong>%${env} / ${t.env}</strong></div>
            <div class="target-chip ${pol >= t.pol ? 'is-met' : ''}" id="chk-pol"><span>Politik</span><strong>%${pol} / ${t.pol}</strong></div>
          </div>
          ${
            st.actionDone
              ? `<div class="task-feedback is-success">Harika! Kurak yıl koşullarında Damla Sulama ve dengeli yönetimle 3 stratejik hedefi eşzamanlı tutturdunuz.</div>`
              : `<div class="task-footer-actions"><button type="button" class="btn-subtle" data-action="apply-balanced-plan">Örnek Dengeli Planı Uygula</button></div>`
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
        ? `<div class="task-feedback is-hint">Yanıt doğru değil; üstteki kesit ve haklar/denge verilerini inceleyip tekrar deneyin.</div>`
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
        <span>COĞ.11.3.2 İlerleme (${comp.stagesDone}/4)</span>
        <span class="progress-pct">%${comp.percent}</span>
      </div>
      <div class="progress-track" role="progressbar" aria-valuenow="${comp.percent}" aria-valuemin="0" aria-valuemax="100">
        <div class="progress-fill" style="width: ${comp.percent}%"></div>
      </div>
      <div class="task-stepper">${stepperHtml}</div>

      ${actionBlockHtml}

      <div class="task-block ${st.quizDone ? 'is-done' : st.actionDone ? 'is-active' : ''}">
        <div class="task-block-head">
          <span class="task-kicker">Adım 2 · COĞ.11.3.2 Kontrolü</span>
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
    if (studyMode === 'explore') renderExplore();
    else renderTaskMode();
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
        if (m.taskType === 'nm_slider' && !progress.stages[2].actionDone) {
          onSetupMission2?.();
        } else if (m.taskType === 'balance_lab' && !progress.stages[4].actionDone) {
          onSetupMission4Drought?.();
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
    if (nextMode !== 'explore' && nextMode !== 'task') return;
    studyMode = nextMode;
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

  function setActiveSceneMode(sceneMode) {
    activeSceneMode = sceneMode;
    if (studyMode === 'explore') renderExplore();
  }

  function updateMaritime(nm) {
    latestNm = Math.round(Number(nm) || 6);
    if (settingUpStage) return;
    if (studyMode === 'task' && progress.activeStage === 2 && !progress.stages[2].actionDone) {
      if (latestNm >= 12) {
        progress.stages[2].actionDone = true;
        saveProgress(progress);
        onAnnounce?.('12 Deniz Mili senaryosu doğrulandı! Şimdi kavrama sorusunu yanıtlayın.');
        render();
      } else {
        renderTaskMode();
      }
    }
  }

  function updateBasinBalance(bal) {
    if (!bal) return;
    latestBalance = {
      eco: Number(bal.economic_score ?? bal.economicScore ?? 0),
      env: Number(bal.environmental_score ?? bal.environmentalScore ?? 0),
      pol: Number(bal.political_score ?? bal.politicalScore ?? 0),
      soc: Number(bal.sociocultural_score ?? bal.socioculturalScore ?? 0),
    };
    if (settingUpStage) return;
    if (studyMode === 'task' && progress.activeStage === 4) {
      const st4 = progress.stages[4];
      const t = MISSION_STAGES[3].targets;
      const met = latestBalance.eco >= t.eco && latestBalance.env >= t.env && latestBalance.pol >= t.pol;
      if (!st4.actionDone && met) {
        st4.actionDone = true;
        saveProgress(progress);
        onAnnounce?.('Tebrikler! Kurak yıl 4 boyutlu denge hedeflerinin tamamı sağlandı.');
        render();
      } else if (!st4.actionDone) {
        // Fast in-place update of checklist chips
        const updateChip = (id, val, target) => {
          const el = mountEl.querySelector(`#${id}`);
          if (!el) return;
          el.classList.toggle('is-met', val >= target);
          const strong = el.querySelector('strong');
          if (strong) strong.textContent = `%${Math.round(val)} / ${target}`;
        };
        updateChip('chk-eco', latestBalance.eco, t.eco);
        updateChip('chk-env', latestBalance.env, t.env);
        updateChip('chk-pol', latestBalance.pol, t.pol);
      }
    }
  }

  function handleTerrainPick(pickResult) {
    if (!isAwaitingTerrainClick()) return null;
    const activeStage = progress.activeStage;
    const m = MISSION_STAGES[activeStage - 1];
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

    const hid = target.dataset.openHotspot;
    if (hid) {
      onOpenHotspot?.(hid);
      return;
    }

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
    if (action === 'start-tasks') onSwitchStudyMode?.('task');
    else if (action === 'go-explore') onSwitchStudyMode?.('explore');
    else if (action === 'reset-progress') resetProgress();
    else if (action === 'focus-task-camera') focusActiveTaskCamera();
    else if (action === 'apply-12nm') {
      const slider = document.getElementById('slider-nm');
      if (slider) {
        slider.value = '12';
        slider.dispatchEvent(new Event('input', { bubbles: true }));
      }
    } else if (action === 'apply-balanced-plan') {
      onApplyBalancedPlan?.();
    } else if (action === 'next-stage' && progress.activeStage < 4) {
      selectTaskStage(progress.activeStage + 1);
    }
  });

  render();

  return {
    getStudyMode: () => studyMode,
    setStudyMode,
    setActiveSceneMode,
    updateMaritime,
    updateBasinBalance,
    handleTerrainPick,
    isAwaitingTerrainClick,
    focusActiveTaskCamera,
    resetProgress,
    getCompletion: computeCompletion,
    getActiveTaskStage: () => progress.activeStage,
  };
}
