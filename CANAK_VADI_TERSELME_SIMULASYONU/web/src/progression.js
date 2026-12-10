/**
 * progression.js — COĞ.11.5.5 Student Progression, Interactive 3D Identification Tasks,
 * Live Stage-4 Air-Quality Mitigation Experiment (HKİ < 80), ÖSYM/TYMM Checks,
 * and 3D Atmospheric/Topographic Feature Knowledge Base.
 */

const STORAGE_KEY = 'canak_vadi_terselme_progress_v1';

/**
 * Rich Turkish atmospheric & geomorphological knowledge base for clickable 3D hotspots.
 */
export const HOTSPOT_INFO = {
  industrial_stacks: {
    id: 'industrial_stacks',
    label: 'Sanayi Bacaları',
    stage: 1,
    stageLabel: '1. Aşama · Normal Gündüz',
    description:
      'Çanak vadi tabanının batı kesiminde yer alan sanayi tesisleri, üretim süreçlerinde kükürt/azot oksitleri ve ince partikül madde (PM2.5) salar.',
    tzNote:
      'Normal gündüz koşullarında yükselen sıcak baca gazları yüksekliğe bağlı soğuyan havada kaldırma kuvvetini koruyarak dağ eşiklerinin üzerine çıkar.',
    cameraPreset: 'industry',
  },
  rising_plume: {
    id: 'rising_plume',
    label: 'Yükselen Baca Gazları',
    stage: 1,
    stageLabel: '1. Aşama · Normal Gündüz',
    description:
      'Güneşle ısınan zemin dikey konveksiyon hareketlerini güçlendirir; kirleticiler geniş bir hava sütununa karışarak seyrelir.',
    tzNote:
      'T–Z grafiğinde sıcaklık yükseklikle düzenli azaldığı (-6,5°C/km) için dikey hava karışımı serbesttir ve HKİ iyi düzeyde kalır.',
    cameraPreset: 'isometric',
  },
  basin_rim: {
    id: 'basin_rim',
    label: 'Çanak Vadi (Kapalı Havza)',
    stage: 1,
    stageLabel: '1. Aşama · Normal Gündüz',
    description:
      'Dört bir yanı 1100–1450 m yüksekliğindeki dağ sırtlarıyla kuşatılmış tektonik çanak topografyası, yatay hava akımlarını sınırlar.',
    tzNote:
      'Rüzgârın zayıfladığı açık kış akşamlarında bu kapalı çanak biçimi, soğuk havanın ve kirleticilerin havza tabanında birikmesine yol açar.',
    cameraPreset: 'top',
  },
  katabatic_slope: {
    id: 'katabatic_slope',
    label: 'Katabatik Soğuk Hava Akışı',
    stage: 2,
    stageLabel: '2. Aşama · Katabatik Soğuma',
    description:
      'Güneş battıktan sonra açık gökyüzü altında hızla radyasyonla soğuyan dağ yamaçlarındaki yoğun soğuk hava, yerçekimiyle vadi tabanına süzülür.',
    tzNote:
      'Tabana dolan soğuk hava yüzeyi hızla soğuturken 450–550 m üzerindeki hava daha ılık kalır; T–Z eğrisi sağa kıvrılmaya başlar.',
    cameraPreset: 'inversion_side',
  },
  cold_pool: {
    id: 'cold_pool',
    label: 'Soğuk Hava Havuzu',
    stage: 2,
    stageLabel: '2. Aşama · Katabatik Soğuma',
    description:
      'Katabatik akışla dağ yamaçlarından süzülen yoğun ve soğuk hava, kapalı çanak tabanında birikerek soğuk hava havuzu oluşturur.',
    tzNote:
      'Taban sıcaklığı hızla düşerken (4,5 °C → -2,5 °C) üst katman ılık kaldığı için terselme derinleşir.',
    cameraPreset: 'city',
  },
  inversion_lid: {
    id: 'inversion_lid',
    label: 'Sıcaklık Terselmesi Kapağı',
    stage: 3,
    stageLabel: '3. Aşama · Terselme Kapanı',
    description:
      'Yaklaşık 580 m yükseklikte soğuk taban havasının üzerinde uzanan daha sıcak (+7,8°C) hava katmanı, yükselen baca gazlarını durduran görünmez bir tavan görevi görür.',
    tzNote:
      'T–Z profilinde eğrinin belirgin biçimde sağa kıvrılması (ΔT ≈ +10°C) atmosferin kararlı hâle geldiğini ve dikey karışımın kilitlendiğini kanıtlar.',
    cameraPreset: 'inversion_side',
  },
  smog_pool: {
    id: 'smog_pool',
    label: 'Kapanmış Kirli Hava (Smog)',
    stage: 3,
    stageLabel: '3. Aşama · Terselme Kapanı',
    description:
      'Terselme kapağını aşamayan sanayi dumanları yatayda yayılarak soğuk hava havuzu içinde yoğun kahverengi-kehribar pus (smog) katmanı oluşturur.',
    tzNote:
      'PM2.5 değeri 170 µg/m³ üzerine, HKİ ise 250+ (Çok Sağlıksız) düzeyine tırmanır; kentin tamamı kapağın altında kalır.',
    cameraPreset: 'city',
  },
  urban_city: {
    id: 'urban_city',
    label: 'Kent Yerleşimi (Soğuk Hava Havuzu)',
    stage: 3,
    stageLabel: '3. Aşama · Terselme Kapanı',
    description:
      'Vadi tabanındaki konut alanları hem gece en düşük sıcaklıklara (-2,5°C) maruz kalır hem de terselme altında sanayi salımlarından doğrudan etkilenir.',
    tzNote:
      'Doğal çanak topografyası ile yanlış sanayi yer seçiminin birleşmesi (doğal + beşerî etkenler) kent sağlığı riskini katlar.',
    cameraPreset: 'city',
  },
  wind_saddle: {
    id: 'wind_saddle',
    label: 'Doğu Rüzgâr Geçidi',
    stage: 4,
    stageLabel: '4. Aşama · Rüzgârla Dağılma',
    description:
      'Doğu dağ kuşağındaki alçak boyun geçidi (~500 m), kuvvetlenen vadi rüzgârlarıyla kirli havanın havza dışına tahliye edildiği doğal koridordur.',
    tzNote:
      'Rüzgâr hızı arttıkça biriken kirleticiler geçitten dışarı taşınır ve HKİ hızla düşer.',
    cameraPreset: 'isometric',
  },
  clean_air_zone: {
    id: 'clean_air_zone',
    label: 'Rüzgârla Dağılma',
    stage: 4,
    stageLabel: '4. Aşama · Rüzgârla Dağılma',
    description:
      'Öğleye doğru güneşin zemini ısıtması ve kuvvetlenen vadi rüzgârı (26 km/sa), terselme kapağını parçalayarak hava kalitesini hızla iyileştirir.',
    tzNote:
      'T–Z eğrisi yeniden normal sola yatık düzene döner; taban +14,5 °C düzeyine ısınır ve dikey karışım açılır.',
    cameraPreset: 'isometric',
  },
};

// Alias normalization across meta & raycast IDs
export function resolveHotspotInfo(id) {
  if (HOTSPOT_INFO[id]) return HOTSPOT_INFO[id];
  const map = {
    mountain_rim: 'basin_rim',
    basin_bowl: 'basin_rim',
    dispersion_pass: 'wind_saddle',
    city_center: 'urban_city',
    smokestacks: 'industrial_stacks',
  };
  return HOTSPOT_INFO[map[id]] || null;
}

/**
 * 4-Stage COĞ.11.5.5 Guided Curriculum (S1–S3: 3D Click + Question; S4: Live HKİ < 80 Mitigation Experiment + Question).
 */
export const STAGE_CONTENT = [
  {
    stage: 1,
    name: '1. Normal Gündüz (Dikey Karışım)',
    shortName: '1. Normal Gündüz',
    clock: '13:00',
    defaultCamera: 'isometric',
    summary:
      'Güneşli gündüz saatlerinde sıcaklık yükseklikle düzenli azalır (-6,5°C/km). Baca gazları kaldırma kuvvetiyle dağ eşiklerini aşar ve rüzgârla dağılır.',
    keyFeatureIds: ['industrial_stacks', 'rising_plume', 'basin_rim'],
    taskType: 'click',
    clickTask: {
      prompt: '3B sahnede sanayi tesislerinin bacalarına veya bacalardan serbestçe gökyüzüne yükselen duman sütununa tıklayın.',
      focusPreset: 'industry',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const fid = pick.featureId;
        if (fid === 'industrial_stacks' || fid === 'rising_plume') {
          return {
            ok: true,
            feedback:
              'Doğru! Normal gündüz koşullarında yükselen sıcak baca gazları dikey karışımla dağ sırtlarının üzerine çıkarak kentten uzaklaşır.',
          };
        }
        if (fid === 'urban_city') {
          return {
            ok: false,
            feedback:
              'Burası kent yerleşimi. İpucu: Kırmızı-beyaz uyarı şeritli yüksek sanayi bacalarına veya üzerindeki yükselen duman sütununa tıklayın.',
          };
        }
        return {
          ok: false,
          feedback:
            'Burası dağ yamacı veya boş taban. İpucu: "Hedefe Odakla" düğmesiyle sanayi bölgesindeki yüksek bacalara yaklaşıp tıklayın.',
        };
      },
    },
    quiz: {
      question:
        'Normal gündüz koşullarında (13:00) çanak vadideki sanayi bacalarından çıkan gazların kenti boğmadan dağılabilmesinin temel meteorolojik nedeni nedir?',
      options: [
        'Sıcaklığın yükseklikle artması ve kapağın havayı bastırması',
        'Sıcaklığın yükseklikle düzenli azalması sayesinde dikey hava karışımının serbest olması',
        'Dağ yamaçlarından aşağı inen katabatik soğuk hava akışı',
      ],
      correctIndex: 1,
      explanation:
        'Yükseklikle sıcaklığın normal hızda (-6,5°C/km) azalması atmosferi kararsız/karışabilir kılar; sıcak baca gazları rahatça yükselerek dağılır.',
    },
  },
  {
    stage: 2,
    name: '2. Katabatik Soğuma (Akşam Geçişi)',
    shortName: '2. Katabatik Soğuma',
    clock: '20:30',
    defaultCamera: 'inversion_side',
    summary:
      'Açık akşamda dağ yamaçları radyasyonla hızla soğur. Yoğunlaşan soğuk hava katabatik akışla çanak tabanına inerek terselmeyi başlatır.',
    keyFeatureIds: ['katabatic_slope', 'cold_pool'],
    taskType: 'click',
    clickTask: {
      prompt: 'Soğuk havanın aşağı doğru aktığı dağ yamaçlarına (katabatik akış bölgesi) veya soğumaya başlayan vadi tabanındaki kent yerleşimine tıklayın.',
      focusPreset: 'inversion_side',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const fid = pick.featureId;
        if (fid === 'katabatic_slope' || fid === 'urban_city' || fid === 'basin_floor' || fid === 'mountain_rim') {
          const msg =
            fid === 'katabatic_slope' || fid === 'mountain_rim'
              ? 'Katabatik soğuk hava akışının gerçekleştiği dağ yamacını doğru buldunuz!'
              : 'Soğuk havanın birikmeye başladığı çanak vadi tabanını doğru tespit ettiniz!';
          return {
            ok: true,
            feedback: `${msg} Mavi oklar, yoğunlaşan soğuk havanın yamaçlardan tabana nasıl süzüldüğünü gösterir.`,
          };
        }
        return {
          ok: false,
          feedback:
            'İpucu: Mavi katabatik okların uzandığı çevredeki dağ yamaçlarından birine veya çanak tabanındaki kente tıklayın.',
        };
      },
    },
    quiz: {
      question:
        'Açık ve rüzgârsız bir kış akşamında çanak vadi tabanının çevredeki orta yamaçlardan daha hızlı soğumasının temel nedeni aşağıdakilerden hangisidir?',
      options: [
        'Yamaçlarda radyasyonla soğuyup yoğunlaşan soğuk havanın yerçekimiyle çanak tabanına akması',
        'Vadi tabanında rüzgâr hızının dağ zirvelerinden çok daha yüksek olması',
        'Sanayi bacalarının yer yüzeyini doğrudan dondurması',
      ],
      correctIndex: 0,
      explanation:
        'Soğuyan hava yoğunlaşarak ağırlaşır ve yamaçlar boyunca (katabatik akışla) kapalı çanağın en alçak yerine çöker.',
    },
  },
  {
    stage: 3,
    name: '3. Sıcaklık Terselmesi Kapanı',
    shortName: '3. Terselme Kapanı',
    clock: '06:30',
    defaultCamera: 'inversion_side',
    summary:
      'Taban -2,5°C iken 580 m yükseklikte +7,8°C sıcak tavan oluşur. Bu görünmez kapak dumanları bastırır; kent yoğun smog altında kalır (HKİ > 250).',
    keyFeatureIds: ['inversion_lid', 'smog_pool', 'urban_city'],
    taskType: 'click',
    clickTask: {
      prompt: 'Kentin üzerini kapatan sıcak terselme kapağına veya kapağın altında hapsolan yoğun kirli hava (smog) katmanına tıklayın.',
      focusPreset: 'inversion_side',
      evaluate(pick) {
        if (!pick || !pick.hit) return { ok: false, feedback: 'Önce 3B vadi modeli üzerine tıklayın.' };
        const fid = pick.featureId;
        if (fid === 'inversion_lid' || fid === 'smog_pool' || fid === 'urban_city' || fid === 'basin_floor') {
          const hitWhat =
            fid === 'inversion_lid'
              ? 'Sıcaklık terselmesi kapağını (yaklaşık 580 m tavanı) tam isabetle buldunuz!'
              : 'Terselme kapağı altında hapsolan kirli hava (smog) havuzunu doğru tespit ettiniz!';
          return {
            ok: true,
            feedback: `${hitWhat} T–Z grafiğinin 580 m yüksekliğe kadar sağa doğru kıvrıldığına (ΔT > +10°C) dikkat edin.`,
          };
        }
        return {
          ok: false,
          feedback:
            'Burası terselme kapağının üzerindeki yüksek dağ sırtı. İpucu: Çanağın ortasındaki turuncu-kehribar terselme kapağına veya altındaki sisli kent havuzuna tıklayın.',
        };
      },
    },
    quiz: {
      question:
        'Şiddetli sıcaklık terselmesi (06:30) sırasında T–Z grafiğinin alt katmanda sağa doğru kıvrılması aşağıdakilerden hangisini doğrudan gösterir?',
      options: [
        'Yükseklik arttıkça havanın beklenenden hızlı soğuduğunu',
        'Soğuk taban havasının üzerinde daha sıcak bir katman bulunduğunu ve dikey yükselimin kilitlendiğini',
        'Rüzgârın tüm kirleticileri vadi dışına taşıdığını',
      ],
      correctIndex: 1,
      explanation:
        'Normalde yükseklikle sıcaklık düşerken terselmede artar (T–Z sağa kıvrılır); üstteki sıcak katman dumanların yükselmesini kapak gibi engeller.',
    },
  },
  {
    stage: 4,
    name: '4. Hava Kalitesi İyileştirme Deneyi',
    shortName: '4. Çözüm Deneyi',
    clock: '06:30 → 11:30',
    defaultCamera: 'isometric',
    summary:
      'Hava kirliliği hem doğal (topografya + terselme) hem beşerî (sanayi salımı + yer seçimi) etkenlerin sonucudur. Şimdi canlı müdahale ile kirliliği kırın!',
    keyFeatureIds: ['wind_saddle', 'clean_air_zone'],
    taskType: 'mitigation',
    mitigationTargetAqi: 80,
    mitigationPrompt:
      'Terselme kapanı altındaki kentin hava kalitesini sol paneldeki Baca Filtresi (%0–%85) ve/veya Rüzgâr Hızı (0–35 km/sa) kaydırıcılarıyla HKİ < 80 düzeyine indirin!',
    quiz: {
      question:
        'COĞ.11.5.5 kazanımı açısından, sık sıcaklık terselmesi görülen kapalı bir çanak vadide sanayi kaynaklı hava kirliliğini kalıcı biçimde önlemek için en etkili planlama yaklaşımı hangisidir?',
      options: [
        'Sanayi tesislerini kentin hemen yanına ve vadi tabanının en çukur yerine kurmak',
        'Ağır sanayiyi kapalı çanak dışındaki iyi havalanan alanlara planlamak ve mevcut tesislerde yüksek verimli baca filtresi ile temiz enerji kullanmak',
        'Yalnızca rüzgârın kendiliğinden esmesini bekleyip önlem almamak',
      ],
      correctIndex: 1,
      explanation:
        'Doğal çanak topografyası değiştirilemez; kalıcı çözüm doğru mekânsal yer seçimi, sıkı baca filtrelemesi ve temiz enerji dönüşümüdür.',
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
      if (parsed.activeStage >= 1 && parsed.activeStage <= 4) {
        base.activeStage = parsed.activeStage;
      }
      for (const s of [1, 2, 3, 4]) {
        const st = parsed.stages?.[s];
        if (st && typeof st === 'object') {
          base.stages[s] = {
            actionDone: Boolean(st.actionDone),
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
    // Ignore storage quota/privacy restrictions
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
  bannerEl,
  bannerTextEl,
  onSelectStage,
  onFocusPreset,
  onOpenHotspot,
  onTargetModeChange,
  onSetupMitigationLab,
  onApplySampleMitigation,
  onAnnounce,
  onSwitchMode,
}) {
  let mode = 'explore';
  let currentTimelineStage = 1;
  let latestAtm = { aqi: 38, pm25: 11, windKmh: 14, filterPct: 0 };
  let progress = loadSavedProgress();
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
    if (mode !== 'task') return false;
    const comp = computeCompletion();
    if (comp.allDone) return false;
    const content = STAGE_CONTENT[progress.activeStage - 1];
    if (content.taskType !== 'click') return false;
    return !progress.stages[progress.activeStage].actionDone;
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
    if (modeBadgeEl) modeBadgeEl.textContent = `${comp.stagesDone}/4`;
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
        <span class="task-status-tag">COĞ.11.5.5 Rehberi</span>
      </div>
      <h2 id="prog-heading" class="prog-title">${escapeHtml(content.name)}</h2>
      <p class="prog-summary">${escapeHtml(content.summary)}</p>
      <div class="explore-chips" aria-label="Bu aşamanın temel unsurları">${chipsHtml}</div>
      <div class="explore-cta-row">
        <span class="explore-tip">Sol panelden rüzgâr ve filtre deneyin</span>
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
      const done = st.actionDone && st.quizDone;
      const isCurrent = !comp.allDone && sc.stage === progress.activeStage;
      return `
        <button
          type="button"
          class="step-pill${done ? ' is-done' : ''}"
          data-task-stage="${sc.stage}"
          ${isCurrent ? 'aria-current="step"' : ''}
          aria-label="${sc.stage}. Görev ${done ? '(Tamamlandı)' : ''}"
        >
          ${done ? '✓ ' : ''}${sc.stage}/4
        </button>
      `;
    }).join('');

    if (comp.allDone) {
      mountEl.innerHTML = `
        <div class="prog-head">
          <h2 id="prog-heading" class="card-title">COĞ.11.5.5 Görev İlerlemesi</h2>
          <button type="button" class="btn-ghost-danger" data-action="reset-progress">Sıfırla</button>
        </div>
        <div class="progress-meta">
          <span>4/4 Görev Tamamlandı</span>
          <span class="progress-pct">%100</span>
        </div>
        <div class="progress-track" role="progressbar" aria-valuenow="100" aria-valuemin="0" aria-valuemax="100" aria-label="Görev ilerleme durumu">
          <div class="progress-fill is-complete" style="width: 100%"></div>
        </div>
        <div class="task-stepper">${stepperHtml}</div>
        <div class="completion-box">
          <h3 class="completion-title">%100 Tamamlandı — COĞ.11.5.5 Çıkarımları</h3>
          <ul class="takeaway-list">
            <li><strong>Doğal Etkenler:</strong> Kapalı çanak topografyası, gece katabatik soğuma ve 580 m sıcak terselme kapağı kirleticileri hapseder.</li>
            <li><strong>Beşerî Etkenler:</strong> Havza tabanına plansız kurulan sanayi tesisleri ve filtresiz baca salımı kentsel HKİ krizini tetikler.</li>
            <li><strong>Çözüm &amp; Sürdürülebilirlik:</strong> Yüksek verimli baca filtreleri, temiz enerji dönüşümü ve doğru sanayi yer seçimi havayı korur.</li>
          </ul>
          <p class="model-disclaimer">
            <strong>Bilimsel Model Notu:</strong> Bu etkileşimli laboratuvar, kapalı bir çanak vadide radyasyon terselmesi ve sanayi salımı mekanizmasını öğretmek için idealize edilmiştir. Doğada cephe sistemleri, nem ve ulaşım emisyonları da hava kalitesini etkiler.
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
    const stageComplete = st.actionDone && st.quizDone;

    // Sub-task 1 HTML (either 3D Click Identification OR Stage-4 Live HKİ < 80 Mitigation Experiment)
    let actionBlockHtml = '';
    if (content.taskType === 'click') {
      const clickFb =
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
          <p class="task-prompt">${escapeHtml(content.clickTask.prompt)}</p>
          ${
            clickFb
              ? `<div class="task-feedback ${clickFb.ok ? 'is-success' : 'is-hint'}">${escapeHtml(clickFb.text)}</div>`
              : ''
          }
          ${
            !st.actionDone
              ? `<div class="task-footer-actions">
                   <button type="button" class="btn-subtle" data-action="focus-task-camera">Hedef Açıya Odakla</button>
                 </div>`
              : ''
          }
        </div>
      `;
    } else {
      const curAqi = Math.round(latestAtm?.aqi ?? 272);
      const targetAqi = content.mitigationTargetAqi || 80;
      const isMet = st.actionDone || curAqi < targetAqi;
      actionBlockHtml = `
        <div class="task-block ${st.actionDone ? 'is-done' : 'is-active'}">
          <div class="task-block-head">
            <span class="task-kicker">Adım 1 · Canlı Müdahale Deneyi</span>
            <span class="task-status-tag">${st.actionDone ? 'Başarıldı ✓' : `Hedef: HKİ < ${targetAqi}`}</span>
          </div>
          <p class="task-prompt">${escapeHtml(content.mitigationPrompt)}</p>
          <div class="mitigation-meter ${isMet ? 'is-met' : ''}" id="mitigation-meter">
            <span>Güncel HKİ: <strong id="mitigation-aqi-val">${curAqi}</strong></span>
            <span>Hedef: &lt; ${targetAqi}</span>
          </div>
          ${
            st.actionDone
              ? `<div class="task-feedback is-success">Harika! Baca filtresi ve/veya rüzgâr müdahalesiyle kentsel hava kalitesini güvenli bölgeye (HKİ &lt; ${targetAqi}) çektiniz.</div>`
              : `<div class="task-footer-actions">
                   <button type="button" class="btn-subtle" data-action="apply-sample-mitigation">Örnek Müdahaleyi Uygula</button>
                 </div>`
          }
        </div>
      `;
    }

    // Sub-task 2 HTML: ÖSYM / TYMM COĞ.11.5.5 3-option check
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
        ? `<button type="button" class="btn-primary" data-action="next-stage">${activeStage + 1}. Göreve Geç</button>`
        : '';

    mountEl.innerHTML = `
      <div class="prog-head">
        <h2 id="prog-heading" class="card-title">Görev ${activeStage}/4 · ${escapeHtml(content.shortName.replace(/^\d+\.\s*/, ''))}</h2>
        <button type="button" class="btn-ghost-danger" data-action="reset-progress" title="Görev ilerlemesini sıfırla">Sıfırla</button>
      </div>
      <div class="progress-meta">
        <span>COĞ.11.5.5 İlerleme (${comp.stagesDone}/4)</span>
        <span class="progress-pct">%${comp.percent}</span>
      </div>
      <div class="progress-track" role="progressbar" aria-valuenow="${comp.percent}" aria-valuemin="0" aria-valuemax="100" aria-label="Görev ilerleme durumu">
        <div class="progress-fill" style="width: ${comp.percent}%"></div>
      </div>
      <div class="task-stepper">${stepperHtml}</div>

      ${actionBlockHtml}

      <div class="task-block ${st.quizDone ? 'is-done' : st.actionDone ? 'is-active' : ''}">
        <div class="task-block-head">
          <span class="task-kicker">Adım 2 · COĞ.11.5.5 Kontrolü</span>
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
      const sc = STAGE_CONTENT[progress.activeStage - 1];
      if (sc.taskType === 'mitigation') {
        // Place student right inside Stage-3 severe inversion trap so they actively break HKİ < 80!
        if (!progress.stages[4].actionDone) {
          onSetupMitigationLab?.();
        } else {
          onSelectStage?.(4);
        }
      } else {
        onSelectStage?.(progress.activeStage);
        if (sc.clickTask?.focusPreset) {
          onFocusPreset?.(sc.clickTask.focusPreset);
        }
      }
    }
    render();
  }

  function setMode(nextMode) {
    if (nextMode !== 'explore' && nextMode !== 'task') return;
    mode = nextMode;
    if (mode === 'task') {
      const comp = computeCompletion();
      if (!comp.allDone) {
        const cur = progress.stages[progress.activeStage];
        if (cur.actionDone && cur.quizDone) {
          const firstOpen = [1, 2, 3, 4].find((s) => !(progress.stages[s].actionDone && progress.stages[s].quizDone));
          if (firstOpen) progress.activeStage = firstOpen;
        }
        selectTaskStage(progress.activeStage, { animateScene: true });
        return;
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

  /**
   * Called on every live atmosphere update (`u`, `windKmh`, `filterPct`) so Stage 4's
   * interactive mitigation experiment reacts instantly as the student drags the sliders!
   */
  function updateAtmosphere(atm) {
    if (!atm) return;
    latestAtm = atm;
    if (mode !== 'task' || progress.activeStage !== 4) return;
    const st4 = progress.stages[4];
    const target = STAGE_CONTENT[3].mitigationTargetAqi || 80;
    const curAqi = Math.round(atm.aqi ?? 999);

    if (!st4.actionDone && curAqi < target) {
      st4.actionDone = true;
      saveProgress(progress);
      onAnnounce?.(`Tebrikler! Hava Kalitesi İndeksi ${curAqi} seviyesine indi ve 4. görev deneyi tamamlandı.`);
      render();
      return;
    }

    // Fast in-place update of live HKİ readout inside Stage 4 meter (zero DOM rebuild during slider drag)
    const meterVal = mountEl.querySelector('#mitigation-aqi-val');
    if (meterVal) {
      meterVal.textContent = String(curAqi);
    }
  }

  function handleTerrainPick(pickResult) {
    if (!isAwaitingTerrainClick()) return null;
    const activeStage = progress.activeStage;
    const content = STAGE_CONTENT[activeStage - 1];
    if (content.taskType !== 'click') return null;

    const evalRes = content.clickTask.evaluate(pickResult);
    transientClickFeedback = {
      stage: activeStage,
      ok: evalRes.ok,
      text: evalRes.feedback,
    };

    if (evalRes.ok) {
      progress.stages[activeStage].actionDone = true;
      saveProgress(progress);
      onAnnounce?.(`Görev ${activeStage} sahne keşfi tamamlandı. ${evalRes.feedback}`);
    } else {
      onAnnounce?.(evalRes.feedback);
    }

    render();
    return evalRes;
  }

  function focusActiveTaskCamera() {
    const content = STAGE_CONTENT[progress.activeStage - 1];
    if (!content) return;
    if (content.taskType === 'click') {
      onSelectStage?.(progress.activeStage);
      onFocusPreset?.(content.clickTask.focusPreset || content.defaultCamera);
    } else {
      onFocusPreset?.('isometric');
    }
  }

  function resetProgress() {
    progress = createEmptyProgress();
    transientClickFeedback = null;
    transientQuizChoice = {};
    saveProgress(progress);
    onSelectStage?.(1);
    onFocusPreset?.('isometric');
    onAnnounce?.('Görev ilerlemesi sıfırlandı.');
    render();
  }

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
        onAnnounce?.('Yanıt doğru değil, tekrar deneyin.');
      }
      render();
      return;
    }

    const action = target.dataset.action;
    if (action === 'start-tasks') {
      onSwitchMode?.('task');
    } else if (action === 'go-explore') {
      onSwitchMode?.('explore');
    } else if (action === 'reset-progress') {
      resetProgress();
    } else if (action === 'focus-task-camera') {
      focusActiveTaskCamera();
    } else if (action === 'apply-sample-mitigation') {
      onApplySampleMitigation?.();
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
    updateAtmosphere,
    handleTerrainPick,
    isAwaitingTerrainClick,
    focusActiveTaskCamera,
    resetProgress,
    getCompletion: computeCompletion,
    getActiveTaskStage: () => progress.activeStage,
  };
}
