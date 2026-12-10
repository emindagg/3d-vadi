/**
 * progression.js — Student Discovery Progression, Interactive 3D Click Tasks,
 * ÖSYM/MEBİ-caliber Comprehension Checks, and Landform Hotspot Knowledge Base.
 *
 * Strictly adheres to Turkish geomorphology terminology ("gelişim", "dönüşüm", "şekillenme", "süreç").
 */

const STORAGE_KEY = 'akarsu_vadisi_progression_v1';

/**
 * Rich Turkish geomorphological knowledge base for all clickable 3D hotspots.
 */
export const HOTSPOT_INFO = {
  v_valley_wall: {
    id: 'v_valley_wall',
    label: 'V Profilli Vadi',
    stage: 1,
    stageLabel: '1. Aşama · Gençlik',
    description:
      'Yatak eğiminin fazla olduğu gençlik aşamasında akarsuyun yatağını hızla derine kazmasıyla oluşan dik yamaçlı, dar tabanlı çentik vadi biçimidir.',
    sectionNote:
      "A–A' enine kesitinde ana kaya doğrudan keskin bir 'V' oluğu biçiminde oyulmuştur; tabanda henüz belirgin alüvyon dolgusu birikmemiştir.",
    cameraPreset: 'isometric',
  },
  vertical_incision: {
    id: 'vertical_incision',
    label: 'Derine Aşındırma',
    stage: 1,
    stageLabel: '1. Aşama · Gençlik',
    description:
      'Yüksek akış enerjisi ve dik eğim nedeniyle aşındırma gücünün neredeyse tamamı akarsu yatağını tabana doğru derinleştirmeye harcanır.',
    sectionNote:
      "Kesitte su kanalı doğrudan anakaya tabanına oturur; vadi tabanı genişliği akarsu kanalı genişliğine yakındır.",
    cameraPreset: 'section',
  },
  lateral_erosion: {
    id: 'lateral_erosion',
    label: 'Yana Aşındırma',
    stage: 2,
    stageLabel: '2. Aşama · Geçiş',
    description:
      'Yatak eğimi azalmaya başlayınca derine kazma yavaşlar; akım salınımları dış kıyılara çarparak vadi yamaçlarını yana doğru geriletir.',
    sectionNote:
      "A–A' kesitinde dik V yamaçları açılmaya, vadi tabanı düzleşerek genişlemeye başlar.",
    cameraPreset: 'meander',
  },
  widening_floor: {
    id: 'widening_floor',
    label: 'Genişleyen Vadi Tabanı',
    stage: 2,
    stageLabel: '2. Aşama · Geçiş',
    description:
      'Yana aşındırmanın yamacı geriletmesiyle tabanda taşınan ince çakıl ve kumlar çökelmeye başlar; ilk alüvyon tabanı belirir.',
    sectionNote:
      "Kesitte anakaya üzerinde ince fakat belirgin bir alüvyon tabakası oluştuğu görülür.",
    cameraPreset: 'section',
  },
  meander_bend: {
    id: 'meander_bend',
    label: 'Menderes',
    stage: 3,
    stageLabel: '3. Aşama · Olgunluk',
    description:
      'Eğimin iyice azaldığı olgunluk aşamasında akarsuyun kıvrımlılık oranı hızla artar ve geniş ' +
      'S biçimli büklümler (menderesler) gelişir.',
    sectionNote:
      "Kesit düzlemi kıvrım eksenini kestiğinde kanalın asimetrik biçimi ve genişleyen alüvyon dolgusu açıkça izlenir.",
    cameraPreset: 'top',
  },
  cut_bank: {
    id: 'cut_bank',
    label: 'Dış Kıyı – Aşındırma',
    stage: 3,
    stageLabel: '3. Aşama · Olgunluk',
    description:
      'Menderesin dış bükey/içbükey dönüşünde merkezkaç etkisiyle hızlanan su akımı dış kıyıyı (çarpak) oyarak dik bir aşındırma yamacı oluşturur.',
    sectionNote:
      "A–A' kesitinde kanalın en derin bölümü (talveg) dış kıyıya doğru kaymış, dış kenar ise dikleşmiştir.",
    cameraPreset: 'meander',
  },
  point_bar: {
    id: 'point_bar',
    label: 'İç Kıyı – Birikme',
    stage: 3,
    stageLabel: '3. Aşama · Olgunluk',
    description:
      'Menderesin iç kıyısında akış hızı belirgin biçimde düşer; taşınan kum ve ince çakıllar eğimli birikme seti (yığınak / kum barı) oluşturur.',
    sectionNote:
      "Kesitte iç kıyı tarafı yumuşak eğimli bir rampa biçiminde sığlaşır ve alüvyon dolgusu bu yönde kalınlaşır.",
    cameraPreset: 'meander',
  },
  floodplain: {
    id: 'floodplain',
    label: 'Taşkın Ovası',
    stage: 4,
    stageLabel: '4. Aşama · İleri Gelişim',
    description:
      'Yana göç eden mendereslerin vadi yamaçlarını geriletmesi ve taşkın dönemlerinde yayılan alüvyonlarla düz, geniş ve verimli taşkın ovası şekillenir.',
    sectionNote:
      "A–A' kesitinde vadi tabanı en geniş düzeyine ulaşır; ana kaya üzerinde kalın bir alüvyon dolgusu uzanır.",
    cameraPreset: 'isometric',
  },
  alluvium: {
    id: 'alluvium',
    label: 'Alüvyon Birikimi',
    stage: 4,
    stageLabel: '4. Aşama · İleri Gelişim',
    description:
      'Boyun kopması sonrasında terk edilen büklümün giriş ve çıkış ağızları akarsuyun taşıdığı kum-silt tıkaçlarıyla kapanır ve taban kalınlaşır.',
    sectionNote:
      "Kesitte aktif kanal ile kopuk göl arasında anakayayı örten kalın, tabakalı alüvyon dolgusu izlenir.",
    cameraPreset: 'oxbow',
  },
  oxbow_lake: {
    id: 'oxbow_lake',
    label: 'Menderes Gölü',
    stage: 4,
    stageLabel: '4. Aşama · İleri Gelişim',
    description:
      'İyice daralan menderes boynunun yüksek akım sırasında yarılmasıyla ana akarsu kestirme yola geçer; kopan at nalı biçimli kol durgun menderes gölüne dönüşür.',
    sectionNote:
      "A–A' kesitinde hem yeni aktif akarsu yatağı hem de ondan ayrılmış sığ menderes gölü çanağı aynı anda görünür.",
    cameraPreset: 'oxbow',
  },
};

/**
 * 4-Stage Guided Student Discovery Curriculum.
 */
export const STAGE_CONTENT = [
  {
    stage: 1,
    name: '1. Gençlik Aşaması',
    shortName: '1. Gençlik',
    defaultCamera: 'isometric',
    summary:
      'Yatak eğimi ve akış enerjisi yüksektir. Akarsu yatağını hızla derine kazarak dik yamaçlı, dar tabanlı V profilli (çentik) vadi oluşturur.',
    keyFeatureIds: ['v_valley_wall', 'vertical_incision'],
    clickTask: {
      prompt: '3B arazide V profilli dar vadi tabanındaki akarsu yatağına (derine aşındırma zonu) tıklayın.',
      focusPreset: 'isometric',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const m = pick.masks || {};
        const inChannel =
          pick.featureId === 'active_channel' ||
          m.channel > 0.25 ||
          (Math.abs(pick.y) < 1.35 && (pick.featureId === 'v_valley_wall' || m.valleySlope > 0.35));
        if (inChannel) {
          return {
            ok: true,
            feedback:
              'Doğru! Gençlik aşamasında yüksek eğim nedeniyle aşındırma vadi tabanında yoğunlaşır ve dar, derin bir V oluğu açılır.',
          };
        }
        if (pick.featureId === 'block_wall') {
          return {
            ok: false,
            feedback:
              'Burası jeolojik blok yan duvarı. Üst yüzeydeki dar V vadisinin en derin tabanındaki su kanalına tıklayın.',
          };
        }
        return {
          ok: false,
          feedback:
            'Burası yüksek yamaç veya plato yüzeyi. İpucu: Arazinin ortasından geçen dar mavi akarsu kanalına (V tabanına) tıklayın.',
        };
      },
    },
    quiz: {
      question:
        'Yatak eğiminin yüksek olduğu gençlik aşamasında akarsuyun baskın şekillendirme süreci ve oluşturduğu enine profil aşağıdakilerden hangisidir?',
      options: [
        'Yana aşındırma — geniş tabanlı taşkın ovası',
        'Derine aşındırma — dik yamaçlı V profilli vadi',
        'Alüvyon birikimi — kopuk menderes gölü',
      ],
      correctIndex: 1,
      explanation:
        'Gençlik aşamasında potansiyel enerji yüksek olduğu için derine aşındırma baskındır; bu durum keskin V profilli vadi oluşturur.',
    },
  },
  {
    stage: 2,
    name: '2. Geçiş Aşaması',
    shortName: '2. Geçiş',
    defaultCamera: 'meander',
    summary:
      'Yatak eğimi azalmaya başlar. Derine kazma yavaşlarken yana aşındırma belirginleşir; akarsu hafif kıvrımlar çizer ve vadi tabanı genişler.',
    keyFeatureIds: ['lateral_erosion', 'widening_floor'],
    clickTask: {
      prompt: 'Akarsuyun kıvrılmaya başladığı dış kıyıdaki yana aşındırma bölgesine veya genişleyen vadi tabanına tıklayın.',
      focusPreset: 'meander',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const m = pick.masks || {};
        const hitZone =
          pick.featureId === 'cut_bank' ||
          pick.featureId === 'point_bar' ||
          pick.featureId === 'floodplain' ||
          pick.featureId === 'active_channel' ||
          m.erosion > 0.2 ||
          m.deposition > 0.2 ||
          m.floodplain > 0.28 ||
          m.channel > 0.3;
        if (hitZone) {
          const detail =
            pick.featureId === 'cut_bank' || m.erosion > 0.25
              ? 'Dış kıyıdaki yana aşındırma zonunu tam isabetle buldunuz!'
              : 'Genişlemeye başlayan vadi tabanını doğru tespit ettiniz!';
          return {
            ok: true,
            feedback: `${detail} A–A' kesitinde tabanın düzleşmeye ve ilk alüvyon örtüsünün belirmeye başladığına dikkat edin.`,
          };
        }
        return {
          ok: false,
          feedback:
            'Burası vadi dışındaki yüksek yamaç. İpucu: Kırmızı erozyon oklarının gösterdiği kıvrımlı akarsu kıyılarına veya taban düzlüğüne tıklayın.',
        };
      },
    },
    quiz: {
      question:
        "Yatak eğimi azalmaya başladığında derine kazma yavaşlar ve yana aşındırma belirginleşir. Bu geçiş sürecinin A–A' enine kesitine doğrudan yansıması hangisidir?",
      options: [
        'Vadi tabanı genişlemeye başlar ve tabanda ince alüvyon dolgusu oluşur',
        'Ana kaya tamamen yükselir ve vadi daha dar bir kanyona dönüşür',
        'Akarsu akışı tamamen durur ve tüm vadi göle dönüşür',
      ],
      correctIndex: 0,
      explanation:
        'Yana aşındırma yamaçları geriletir; genişleyen tabanda akarsuyun taşıdığı malzemenin bir kısmı çökelerek ilk alüvyon tabakasını oluşturur.',
    },
  },
  {
    stage: 3,
    name: '3. Olgunluk Aşaması',
    shortName: '3. Olgunluk',
    defaultCamera: 'meander',
    summary:
      'Kıvrımlılık belirgin biçimde artar ve olgun menderesler gelişir. Dış kıyıda (çarpak) dik aşındırma, iç kıyıda (yığınak) ise kumlu alüvyon birikimi görülür.',
    keyFeatureIds: ['meander_bend', 'cut_bank', 'point_bar'],
    clickTask: {
      prompt:
        'Bir menderes büklümünde dış kıyıdaki aşındırma yamacına (çarpak) veya iç kıyıdaki kumlu birikme alanına (yığınak) tıklayın.',
      focusPreset: 'meander',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const m = pick.masks || {};
        const isCutBank = pick.featureId === 'cut_bank' || m.erosion > 0.12;
        const isPointBar = pick.featureId === 'point_bar' || m.deposition > 0.12;
        if (isCutBank) {
          return {
            ok: true,
            feedback:
              'Harika! Dış kıyı (çarpak) aşındırma yamacını buldunuz. Burada akış hızı yüksek olduğu için kıyı sürekli oyulur ve dikleşir.',
          };
        }
        if (isPointBar) {
          return {
            ok: true,
            feedback:
              'Harika! İç kıyı (yığınak / kum barı) birikme alanını buldunuz. Burada akış yavaşladığı için kum ve ince çakıllar birikir.',
          };
        }
        return {
          ok: false,
          feedback:
            'Burası menderes kıyı şeridi dışında. İpucu: "Aşındırma / Birikme" görünüm modunu açarak kiremit rengi dış kıyıya veya kum rengi iç kıyıya tıklayabilirsiniz.',
        };
      },
    },
    quiz: {
      question:
        'Menderes çizen olgun bir akarsu büklümünde akış hızının arttığı dış kıyı (çarpak) ile hızın azaldığı iç kıyı (yığınak) için hangi eşleştirme doğrudur?',
      options: [
        'Dış kıyıda birikme — iç kıyıda dik aşındırma yamacı',
        'Dış kıyıda aşındırma ve dik yamaç — iç kıyıda alüvyon birikimi',
        'Her iki kıyıda yalnızca derine kazma ve anakaya aşınması',
      ],
      correctIndex: 1,
      explanation:
        'Mendereslerde su akımı dış kıyıya çarparak aşındırma yapar; iç kıyıda ise hız düşerek taşınan alüvyonların çökelmesine yol açar.',
    },
  },
  {
    stage: 4,
    name: '4. İleri Gelişim Aşaması',
    shortName: '4. İleri Gelişim',
    defaultCamera: 'oxbow',
    summary:
      'Geniş alüvyal taşkın ovası oluşur. İyice daralan menderes boynu yarılarak kopar; giriş-çıkışı alüvyon tıkaçlarıyla kapanan eski kol Menderes Gölü haline gelir.',
    keyFeatureIds: ['floodplain', 'alluvium', 'oxbow_lake'],
    clickTask: {
      prompt: "Ana akarsudan boyun kopmasıyla ayrılmış at nalı biçimli Menderes Gölü'ne tıklayın.",
      focusPreset: 'oxbow',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const m = pick.masks || {};
        if (pick.featureId === 'oxbow_lake' || m.oxbow > 0.22) {
          return {
            ok: true,
            feedback:
              'Tebrikler! Boyun kopması ve alüvyon tıkaçlarıyla ana kanaldan ayrılan at nalı biçimli Menderes Gölü’nü doğru buldunuz.',
          };
        }
        if (pick.featureId === 'active_channel' || m.channel > 0.35) {
          return {
            ok: false,
            feedback:
              'Burası boyun kopması sonrası kestirme yolu izleyen aktif akarsu yatağı. Hemen kuzeyindeki (+Y) kapalı at nalı göl çanağına tıklayın.',
          };
        }
        return {
          ok: false,
          feedback:
            'Burası taşkın ovası veya yamaç. İpucu: "Menderes Gölü" kamera açısına geçerek ana akarsudan ayrılmış turkuaz-yeşil at nalı göle tıklayın.',
        };
      },
    },
    quiz: {
      question:
        'İleri gelişim aşamasında menderes boynunun yüksek akım sırasında yarılmasıyla ana akarsudan kopan eski büklüm kolunun ağızları alüvyon tıkaçlarıyla kapanırsa hangi yerşekli oluşur?',
      options: [
        'Çentik (V profilli) vadi',
        'Kanyon basamaklı seki',
        'Menderes gölü (kopuk menderes)',
      ],
      correctIndex: 2,
      explanation:
        'Kestirme yola geçen akarsuyun terk ettiği yay biçimli kolun uçları alüvyonla dolduğunda durgun sulu menderes gölü (kopuk menderes) ortaya çıkar.',
    },
  },
];

function createEmptyProgress() {
  return {
    activeStage: 1,
    stages: {
      1: { clickDone: false, quizDone: false },
      2: { clickDone: false, quizDone: false },
      3: { clickDone: false, quizDone: false },
      4: { clickDone: false, quizDone: false },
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
      if (parsed.activeStage >= 1 && parsed.activeStage <= 4) {
        base.activeStage = parsed.activeStage;
      }
      for (const s of [1, 2, 3, 4]) {
        const st = parsed.stages?.[s];
        if (st && typeof st === 'object') {
          base.stages[s] = {
            clickDone: Boolean(st.clickDone),
            quizDone: Boolean(st.quizDone),
          };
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
    // Ignore storage quota/private mode errors gracefully
  }
}

export function createProgressionController({
  mountEl,
  modeBadgeEl,
  bannerEl,
  bannerTextEl,
  onSelectStage,
  onFocusPreset,
  onOpenHotspot,
  onTargetModeChange,
  onAnnounce,
  onSwitchToExplore,
}) {
  let mode = 'explore'; // 'explore' | 'task'
  let currentTimelineStage = 1;
  let progress = loadSavedProgress();
  let transientClickFeedback = null; // { stage, ok, text }
  let transientQuizChoice = {}; // { [stage]: { idx, isCorrect } }

  function computeCompletion() {
    let subDone = 0;
    let stagesDone = 0;
    for (const s of [1, 2, 3, 4]) {
      const st = progress.stages[s];
      if (st.clickDone) subDone += 1;
      if (st.quizDone) subDone += 1;
      if (st.clickDone && st.quizDone) stagesDone += 1;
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
    if (mode !== 'task') return false;
    const comp = computeCompletion();
    if (comp.allDone) return false;
    const st = progress.stages[progress.activeStage];
    return !st.clickDone;
  }

  function syncTargetModeUI() {
    const awaiting = isAwaitingTerrainClick();
    onTargetModeChange?.(awaiting);
    if (bannerEl) {
      bannerEl.hidden = !awaiting;
      if (awaiting && bannerTextEl) {
        const content = STAGE_CONTENT[progress.activeStage - 1];
        bannerTextEl.textContent = `Görev ${progress.activeStage}/4: ${content.clickTask.prompt}`;
      }
    }
  }

  function updateBadge() {
    const comp = computeCompletion();
    if (modeBadgeEl) {
      modeBadgeEl.textContent = `${comp.stagesDone}/4`;
    }
  }

  function escapeHtml(str) {
    return String(str)
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;');
  }

  function renderExplore() {
    const content = STAGE_CONTENT[currentTimelineStage - 1] || STAGE_CONTENT[0];
    const comp = computeCompletion();
    const chipsHtml = content.keyFeatureIds
      .map((fid) => {
        const info = HOTSPOT_INFO[fid];
        if (!info) return '';
        return `<button type="button" class="explore-chip" data-open-hotspot="${escapeHtml(fid)}">${escapeHtml(info.label)}</button>`;
      })
      .join('');

    mountEl.innerHTML = `
      <div class="prog-head">
        <span class="stage-chip">${escapeHtml(content.shortName)}</span>
        <span class="task-status-tag">Keşif Rehberi</span>
      </div>
      <h2 id="prog-heading" class="prog-title">${escapeHtml(content.name)}</h2>
      <p class="prog-summary">${escapeHtml(content.summary)}</p>
      <div class="explore-chips" aria-label="Bu aşamanın temel yerşekilleri">${chipsHtml}</div>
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

    const stepperHtml = STAGE_CONTENT.map((sc) => {
      const st = progress.stages[sc.stage];
      const done = st.clickDone && st.quizDone;
      const isCurrent = !comp.allDone && sc.stage === progress.activeStage;
      const cls = `step-pill${done ? ' is-done' : ''}`;
      return `
        <button
          type="button"
          class="${cls}"
          data-task-stage="${sc.stage}"
          ${isCurrent ? 'aria-current="step"' : ''}
          aria-label="${sc.stage}. Aşama ${done ? '(Tamamlandı)' : ''}"
        >
          ${done ? '✓ ' : ''}${sc.stage}/4
        </button>
      `;
    }).join('');

    if (comp.allDone) {
      mountEl.innerHTML = `
        <div class="prog-head">
          <h2 id="prog-heading" class="card-title">Öğrenci Görev İlerlemesi</h2>
          <button type="button" class="btn-ghost-danger" data-action="reset-progress">Sıfırla</button>
        </div>
        <div class="progress-meta">
          <span>4/4 Aşama Tamamlandı</span>
          <span class="progress-pct">%100</span>
        </div>
        <div class="progress-track" role="progressbar" aria-valuenow="100" aria-valuemin="0" aria-valuemax="100" aria-label="Görev ilerleme durumu">
          <div class="progress-fill is-complete" style="width: 100%"></div>
        </div>
        <div class="task-stepper">${stepperHtml}</div>
        <div class="completion-box">
          <h3 class="completion-title">%100 Tamamlandı — Temel Çıkarımlar</h3>
          <ul class="takeaway-list">
            <li><strong>Gençlik:</strong> Yüksek eğimde derine aşındırma baskındır; keskin V profilli vadi gelişir.</li>
            <li><strong>Geçiş:</strong> Eğim azaldıkça yana aşındırma başlar, vadi tabanı genişler ve alüvyon birikir.</li>
            <li><strong>Olgunluk:</strong> Mendereslerde dış kıyıda (çarpak) aşındırma, iç kıyıda (yığınak) birikme görülür.</li>
            <li><strong>İleri Gelişim:</strong> Geniş taşkın ovası şekillenir; boyun kopmasıyla Menderes Gölü ayrılır.</li>
          </ul>
          <p class="model-disclaimer">
            <strong>Bilimsel Model Notu:</strong> Bu etkileşimli çalışma, tek tip kayaç direnci ve kesintisiz taban seviyesi varsayımı altında kurgulanan idealize edilmiş bir akarsu vadisi gelişim modelidir. Doğada tektonik hareketler, iklim değişimleri ve kayaç farkları bu süreci yenileyebilir veya değiştirebilir.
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
    const content = STAGE_CONTENT[activeStage - 1];
    const st = progress.stages[activeStage];
    const stageComplete = st.clickDone && st.quizDone;

    const clickFb =
      transientClickFeedback && transientClickFeedback.stage === activeStage
        ? transientClickFeedback
        : st.clickDone
          ? { ok: true, text: '3B arazi hedefi doğrulandı. Şimdi kavrama sorusunu yanıtlayın.' }
          : null;

    const quizChoice = transientQuizChoice[activeStage];
    const letters = ['A', 'B', 'C'];
    const optionsHtml = content.quiz.options
      .map((opt, idx) => {
        let extraCls = '';
        if (st.quizDone && idx === content.quiz.correctIndex) {
          extraCls = ' is-correct';
        } else if (quizChoice && quizChoice.idx === idx) {
          extraCls = quizChoice.isCorrect ? ' is-correct' : ' is-wrong';
        }
        return `
          <button
            type="button"
            class="quiz-option${extraCls}"
            data-quiz-option="${idx}"
            aria-pressed="${st.quizDone && idx === content.quiz.correctIndex ? 'true' : 'false'}"
          >
            <span class="quiz-opt-letter" aria-hidden="true">${letters[idx]}</span>
            <span>${escapeHtml(opt)}</span>
          </button>
        `;
      })
      .join('');

    let quizFeedbackHtml = '';
    if (st.quizDone) {
      quizFeedbackHtml = `<div class="task-feedback is-success">${escapeHtml(content.quiz.explanation)}</div>`;
    } else if (quizChoice && !quizChoice.isCorrect) {
      quizFeedbackHtml = `<div class="task-feedback is-hint">Tekrar deneyin: ${escapeHtml(content.summary)}</div>`;
    }

    const nextStageBtnHtml =
      stageComplete && activeStage < 4
        ? `<button type="button" class="btn-primary" data-action="next-stage">${activeStage + 1}. Aşamaya Geç</button>`
        : '';

    mountEl.innerHTML = `
      <div class="prog-head">
        <h2 id="prog-heading" class="card-title">Görev ${activeStage}/4 · ${escapeHtml(content.shortName.replace(/^\d+\.\s*/, ''))}</h2>
        <button type="button" class="btn-ghost-danger" data-action="reset-progress" title="Tüm görev ilerlemesini sıfırla">Sıfırla</button>
      </div>
      <div class="progress-meta">
        <span>İlerleme (${comp.stagesDone}/4 aşama)</span>
        <span class="progress-pct">%${comp.percent}</span>
      </div>
      <div class="progress-track" role="progressbar" aria-valuenow="${comp.percent}" aria-valuemin="0" aria-valuemax="100" aria-label="Görev ilerleme durumu">
        <div class="progress-fill" style="width: ${comp.percent}%"></div>
      </div>
      <div class="task-stepper">${stepperHtml}</div>

      <p class="prog-summary">${escapeHtml(content.summary)}</p>

      <!-- Sub-task A: 3D Terrain Raycast Discovery -->
      <div class="task-block ${st.clickDone ? 'is-done' : 'is-active'}">
        <div class="task-block-head">
          <span class="task-kicker">Adım 1 · 3B Arazi Keşfi</span>
          <span class="task-status-tag">${st.clickDone ? 'Tamamlandı ✓' : 'Araziye Tıkla'}</span>
        </div>
        <p class="task-prompt">${escapeHtml(content.clickTask.prompt)}</p>
        ${
          clickFb
            ? `<div class="task-feedback ${clickFb.ok ? 'is-success' : 'is-hint'}">${escapeHtml(clickFb.text)}</div>`
            : ''
        }
        ${
          !st.clickDone
            ? `<div class="task-footer-actions">
                 <button type="button" class="btn-subtle" data-action="focus-task-camera">Hedef Açıya Odakla</button>
               </div>`
            : ''
        }
      </div>

      <!-- Sub-task B: ÖSYM/MEBİ Comprehension Check -->
      <div class="task-block ${st.quizDone ? 'is-done' : st.clickDone ? 'is-active' : ''}">
        <div class="task-block-head">
          <span class="task-kicker">Adım 2 · Kavrama Kontrolü</span>
          <span class="task-status-tag">${st.quizDone ? 'Doğru ✓' : '1 Soru'}</span>
        </div>
        <p class="task-prompt">${escapeHtml(content.quiz.question)}</p>
        <div class="quiz-options">${optionsHtml}</div>
        ${quizFeedbackHtml}
      </div>

      ${nextStageBtnHtml ? `<div class="task-footer-actions"><span></span>${nextStageBtnHtml}</div>` : ''}
    `;
  }

  function render() {
    updateBadge();
    if (mode === 'explore') {
      renderExplore();
    } else {
      renderTaskMode();
    }
    syncTargetModeUI();
  }

  function selectTaskStage(stageNum, { animateScene = true } = {}) {
    progress.activeStage = Math.max(1, Math.min(4, stageNum));
    transientClickFeedback = null;
    saveProgress(progress);
    if (animateScene) {
      onSelectStage?.(progress.activeStage);
      const sc = STAGE_CONTENT[progress.activeStage - 1];
      if (sc?.clickTask?.focusPreset) {
        onFocusPreset?.(sc.clickTask.focusPreset);
      }
    }
    render();
  }

  function setMode(nextMode) {
    if (nextMode !== 'explore' && nextMode !== 'task') return;
    mode = nextMode;
    if (mode === 'task') {
      // Jump to first incomplete stage automatically if current activeStage is already done
      const comp = computeCompletion();
      if (!comp.allDone) {
        const cur = progress.stages[progress.activeStage];
        if (cur.clickDone && cur.quizDone) {
          const firstOpen = [1, 2, 3, 4].find((s) => !(progress.stages[s].clickDone && progress.stages[s].quizDone));
          if (firstOpen) progress.activeStage = firstOpen;
        }
        onSelectStage?.(progress.activeStage);
        const sc = STAGE_CONTENT[progress.activeStage - 1];
        if (sc?.clickTask?.focusPreset) {
          onFocusPreset?.(sc.clickTask.focusPreset);
        }
      }
    }
    render();
  }

  function setTimelineStage(stageNum) {
    const clamped = Math.max(1, Math.min(4, stageNum));
    if (clamped !== currentTimelineStage) {
      currentTimelineStage = clamped;
      if (mode === 'explore') {
        renderExplore();
      }
    }
  }

  function handleTerrainPick(pickResult) {
    if (!isAwaitingTerrainClick()) return null;
    const activeStage = progress.activeStage;
    const content = STAGE_CONTENT[activeStage - 1];
    const evalRes = content.clickTask.evaluate(pickResult);

    transientClickFeedback = {
      stage: activeStage,
      ok: evalRes.ok,
      text: evalRes.feedback,
    };

    if (evalRes.ok) {
      progress.stages[activeStage].clickDone = true;
      saveProgress(progress);
      onAnnounce?.(`Görev ${activeStage} arazi keşfi tamamlandı. ${evalRes.feedback}`);
    } else {
      onAnnounce?.(evalRes.feedback);
    }

    render();
    return evalRes;
  }

  function focusActiveTaskCamera() {
    const content = STAGE_CONTENT[progress.activeStage - 1];
    if (content) {
      onSelectStage?.(progress.activeStage);
      onFocusPreset?.(content.clickTask.focusPreset || content.defaultCamera);
    }
  }

  function resetProgress() {
    progress = createEmptyProgress();
    transientClickFeedback = null;
    transientQuizChoice = {};
    saveProgress(progress);
    onSelectStage?.(1);
    onFocusPreset?.('isometric');
    onAnnounce?.('Görev ilerlemesi sıfırlandı. 1. Aşama ile başlayabilirsiniz.');
    render();
  }

  // Event delegation on mountEl
  mountEl.addEventListener('click', (event) => {
    const target = event.target.closest('button');
    if (!target || !mountEl.contains(target)) return;

    const hotspotId = target.dataset.openHotspot;
    if (hotspotId) {
      onOpenHotspot?.(hotspotId);
      return;
    }

    const taskStage = target.dataset.taskStage;
    if (taskStage) {
      selectTaskStage(Number(taskStage));
      return;
    }

    const quizOpt = target.dataset.quizOption;
    if (quizOpt !== undefined) {
      const idx = Number(quizOpt);
      const activeStage = progress.activeStage;
      const content = STAGE_CONTENT[activeStage - 1];
      const isCorrect = idx === content.quiz.correctIndex;
      transientQuizChoice[activeStage] = { idx, isCorrect };
      if (isCorrect) {
        progress.stages[activeStage].quizDone = true;
        saveProgress(progress);
        onAnnounce?.(`Doğru yanıt! ${content.quiz.explanation}`);
      } else {
        onAnnounce?.('Yanıt doğru değil, açıklamayı inceleyip tekrar deneyin.');
      }
      render();
      return;
    }

    const action = target.dataset.action;
    if (action === 'start-tasks') {
      onSwitchToExplore?.('task');
    } else if (action === 'go-explore') {
      onSwitchToExplore?.('explore');
    } else if (action === 'reset-progress') {
      resetProgress();
    } else if (action === 'focus-task-camera') {
      focusActiveTaskCamera();
    } else if (action === 'next-stage') {
      if (progress.activeStage < 4) {
        selectTaskStage(progress.activeStage + 1);
      }
    }
  });

  render();

  return {
    getMode: () => mode,
    setMode,
    setTimelineStage,
    handleTerrainPick,
    isAwaitingTerrainClick,
    focusActiveTaskCamera,
    resetProgress,
    getCompletion: computeCompletion,
    getActiveTaskStage: () => progress.activeStage,
  };
}
