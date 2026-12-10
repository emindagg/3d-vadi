# Mavi Vatan Deniz Yetki Alanları ve Sınıraşan Sular Laboratuvarı (3B Simülasyon & WebGL)

**2026 Türkiye Yüzyılı Maarif Modeli (TYMM) · 11. Sınıf Coğrafya · 3. Ünite · `COĞ.11.3.2`** öğrenme çıktısı doğrultusunda geliştirilmiş çift modlu **Blender 5.3.1 (`bpy`)** bilimsel 3B sahne paketi ve internet bağlantısı gerektirmeden yerel çalışan **etkileşimli 3B WebGL (Three.js) öğrenci laboratuvarıdır**.

---

## 1. Bilimsel Kapsam ve Müfredat Çerçevesi (`COĞ.11.3.2`)

Simülasyon, ortak bir `24.0 × 14.0 BU` (`X ∈ [-12, +12], Y ∈ [-7, +7]`, taban `Z = -2.6 BU`) 3B stratigrafik blok diyagram üzerinde Türkiye'nin su varlıkları ve deniz stratejisi açısından kritik iki coğrafi temayı birleştirir:

### 1.1 Mod 1 — Mavi Vatan: Kıyı Batimetrisi ve Deniz Yetki Alanları (`F1–120`)
- **Kıyı ve Denizaltı Batimetrisi:** Toros tipi Anadolu kıyı dağları (`+840 m`) ve kapalı kıyı körfezinden (*İç Sular*) düz **Esas Hat (`X = -5,60`)** boyunca denize açılan kesit; `0 → -200 m` derinliğindeki güneşli **Kıta Sahanlığı**, `-200 → -2500 m` arasında denizaltı kanyonlarıyla yarılmış dik **Kıta Yamacı** ve `-2500 → -3200 m` derinliğindeki **Abisal Düzlük** morfolojisini kesintisiz gösterir.
- **6 Deniz Yetki Kuşağı ve Haklar Matrisi (1982 BMDHS ve Hakkaniyet İlkeleri):**

| Yetki Kuşağı | Ölçüm Sınırı | Kapsanan Ortam | Kıyı Devletinin Yetki ve Hakları |
|---|---|---|---|
| **İç Sular** | Esas hattın kara tarafı | Hava sahası + su sütunu + deniz tabanı | Tam egemenlik (limanlar, körfezler, boğaz içi sular) |
| **Kara Suları** | Esas hattan `3–12 Deniz Mili` | Hava sahası + su sütunu + deniz tabanı | Tam egemenlik; yabancı gemilerin **zararsız geçiş hakkı** saklıdır |
| **Bitişik Bölge** | Esas hattan `24 Deniz Mili` | Su yüzeyi / idari denetim | Gümrük, maliye, göç ve sağlık mevzuatını denetleme yetkisi |
| **Kıta Sahanlığı** | Doğal uzantı (`≤ 200 Mil`) | **Yalnızca deniz tabanı ve toprak altı** | Maden, petrol ve doğal gaz gibi cansız kaynaklarda doğrudan (ab initio) egemen haklar |
| **Münhasır Ekonomik Bölge (MEB)** | İlan ile `200 Deniz Mili` | Su sütunu + deniz tabanı + rüzgâr/akıntı | Balıkçılık, deniz üstü rüzgâr, bilimsel araştırma ve enerji hakları; uluslararası seyrüsefer serbesttir |
| **Açık Deniz** | `> 200 Deniz Mili` | Tüm deniz ortamı | Hiçbir devletin egemenliğine tabi olmayan ortak kullanım alanı |

- **Yarı Kapalı Deniz Dinamiği (`6 Mil → 12 Mil`):** Yarı kapalı denizlerde (Ege ve Doğu Akdeniz örneği) kara sularının genişletilmesi açık deniz koridorunu hızla daraltır (`3 Mil: %74,0` açık deniz koridoru → `6 Mil: %56,1` → `12 Mil: %28,5`). Bu nedenle uluslararası deniz hukukunda kıyıdaş devletler arasında **hakkaniyet (*equity*) ilkesi**, kıyı uzunluklarının orantısı ve ana karanın doğal uzantısı temel alınır.

### 1.2 Mod 2 — Sınıraşan Sular, 4 Boyutlu Denge ve KKTC Deniz Altı Su Hattı (`F121–240`)
- **Kavramsal Ayrım:** *Sınıraşan sular* bir ülkede doğup uluslararası sınırı aşarak komşu ülkelere akan akarsulardır (ör. Fırat ve Dicle); *sınır oluşturan sular* ise iki devlet arasındaki siyasi sınırı doğrudan çizer (ör. Meriç).
- **4 Boyutlu `COĞ.11.3.2` Su Yönetimi Dengesi:** `config.evaluate_water_balance()` modeli (Blender ve WebGL'de özdeş formül) havza kararlarını **Ekonomik** (*HES MW & Tarımsal Verim*), **Çevresel** (*Sınır Debisi & Sulak Alan Sağlığı*), **Politik** (*Sınıraşan Su Diplomasisi*) ve **Sosyokültürel** (*Gıda/Enerji/İçme Suyu Güvencesi*) boyutlarda anlık ölçer:
  - *Kurak Yıl Krizi (`%70` yağış, `%72` baraj tutma, `%48` Salma Sulama [`%45` kayıp]):* Sınır debisi `147,9 m³/s`'ye düşer; aşağı çığır sulak alanı kurur (**Ekonomik `80,9` · Çevresel `9,1` · Politik `15,5` · Sosyokültürel `47,2` → Yüksek Gerilim**).
  - *Sürdürülebilir Kurak Yıl Yönetimi (`%70` yağış, `%42` baraj tutma, `%30` Damla Sulama [`%10` kayıp], KKTC aktif):* Sınır debisi `255,3 m³/s` düzeyinde korunur (**Ekonomik `90,4` · Çevresel `94,1` · Politik `97,0` · Sosyokültürel `92,0` → Sürdürülebilir İş Birliği**).
- **KKTC Su Temin Projesi (Asrın Projesi):** Güney kıyı körfezinde Anadolu kıyısındaki `Alaköprü` alma yapısından çıkıp Akdeniz'de `~250 m` derinlikte deniz tabanına gergi halatlarıyla askıda sabitlenen çelik boru hattı, `KKTC Geçitköy` barajına yılda `75 milyon m³` su ulaştırır.

### 1.3 Dört Aşamalı Blender 5.3.1 Zaman Çizelgesi (`240 Kare / 24 FPS`)

| Aşama | Mod | Kare Aralığı | Kanonik Render | Odak İçeriği |
|---|---|---|---|---|
| **1. Kıyı Batimetrisi (6 Mil)** | `mavi_vatan` | `1–55` | **F25** (`stage_01_mavi_vatan_batimetri.png`) | İç sular & esas hat, `6 Deniz Mili` kara suları, `0–200 m` kıta sahanlığı, kıta yamacı & abisal düzlük |
| **2. Deniz Yetki Katmanları (12 Mil)** | `mavi_vatan` | `65–118` | **F85** (`stage_02_mavi_vatan_yetki_katmanlari.png`) | `12 Deniz Mili` kara suları, `24 Mil` bitişik bölge, `200 Mil` MEB su sütunu ve deniz tabanı kıta sahanlığı |
| **3. Sınıraşan Havza Su Krizi** | `sinirasan` | `125–178` | **F150** (`stage_03_sinirasan_havza_kriz.png`) | Yukarı çığır baraj/HES, yüksek kayıplı salma sulama, uluslararası sınır hattı ve aşağı çığırda debi düşüşü |
| **4. Sürdürülebilir Yönetim & KKTC** | `sinirasan` | `185–240` | **F220** (`stage_04_surdurulebilir_su_kktc.png`) | Damla sulama ile su tasarrufu, dengeli sınıraşan debi, canlanan sulak alan ve `250 m` askılı KKTC su hattı |

> **Pedagojik ve Bilimsel Sınırlılık Notu (İdealize Model Uyarısı):**
> Bu simülasyon; deniz yetki alanları hukukunun düşey/yatay katmanlarını, kıta sahanlığı batimetrisini ve sınıraşan havza su bütçesini tek bir pedagojik ölçekte somutlaştırmak amacıyla hazırlanmış **idealize edilmiş bir eğitim modelidir**. Gerçek dünyadaki deniz yetki sınırlandırmaları ve sınıraşan su paylaşımı; ikili/çok taraflı uluslararası antlaşmalar, kıyı uzunlukları, adaların coğrafi konumu, mevsimsel akım rejimleri, yeraltı suyu akiferleri ve bölgesel iklim değişkenliğine göre çok boyutlu biçimde şekillenir.

---

## 2. Modüler Proje Yapısı

```text
MAVI_VATAN_SU_YONETIMI_SIMULASYONU/
├── blender/
│   └── mavi_vatan_su_yonetimi.blend          # Paketlenmiş çift modlu Blender 5.3.1 sahnesi
├── scripts/
│   ├── config.py                             # Ortak 24x14 BU ölçek, batimetri, deniz yetki & 4 boyutlu su bütçesi fiziği
│   ├── terrain_dual.py                       # Su sızdırmaz Terrain_MaviVatan (F1-120) & Terrain_SinirasanHavza (F121-240)
│   ├── maritime_zones.py                     # Okyanus kesiti, 5 yetki hacmi/perdesi, sondaj/yük gemisi, türbinler & 3B Batimetri Paneli
│   ├── basin_structures.py                   # Baraj/HES, sınıraşan nehir, sulama, sınır hattı, 250 m KKTC boru hattı & 3B Havza Paneli
│   ├── materials.py                          # Blender 5.3.1 gölge-geçirgen okyanus/yetki, kıyı/havza PBR & panel/etiket materyalleri
│   ├── camera_lighting.py                    # 70mm Cam_Main, engelsiz ortografik Cam_Profile (3.8 BU), Akdeniz gün ışığı stüdyosu
│   ├── educational_labels.py                 # 16 Türkçe Unicode (segoeuib.ttf) 3B etiket, 4 aşama bandı & 2 geçişli panel başlığı
│   ├── export_web_data.py                    # WebGL için çift modlu ikili DEM/maske tamponu (sim_data.vdem) ve JSON aktarıcısı
│   └── main.py                               # Koleksiyon temizliği, importlib.reload() orkestrasyonu, doğrulama ve kayıt
├── renders/
│   ├── stage_01_mavi_vatan_batimetri.png     # Aşama 1 kanonik render (F25, 1920x1080)
│   ├── stage_02_mavi_vatan_yetki_katmanlari.png # Aşama 2 kanonik render (F85, 1920x1080)
│   ├── stage_03_sinirasan_havza_kriz.png     # Aşama 3 kanonik render (F150, 1920x1080)
│   └── stage_04_surdurulebilir_su_kktc.png   # Aşama 4 kanonik render (F220, 1920x1080)
├── web/
│   ├── baslat.bat                            # Windows tek tıkla yerel WebGL öğrenci laboratuvarı başlatıcı
│   ├── start_server.py                       # Sıfır bağımlılıklı yerel HTTP sunucusu (.vdem MIME destekli)
│   ├── package.json & vite.config.js         # Three.js + Vite bağımsız statik derleme yapılandırması
│   ├── index.html                            # Semantik Türkçe arayüz (sıfır harici CDN)
│   ├── src/
│   │   ├── scene3d.js                        # Çift modlu Three.js WebGL motoru, 10 kamera önayarı, 3B ışın taraması
│   │   ├── shaders.js                        # Akdeniz batimetrisi, saydam su sütunu, havza ovası ve KKTC kıyı GLSL gölgelendiricileri
│   │   ├── hydro_maritime3d.js               # Canlı 3B yetki perdeleri, dönen rüzgâr türbinleri, baraj/nehir/sulama ve askılı KKTC hattı
│   │   ├── diagrams_2d.js                    # Canlı 2B SVG Batimetri & Haklar Matrisi (Mod 1) + Debi Profili & 4 Boyutlu Denge (Mod 2)
│   │   ├── progression.js                    # Keşif Modu, 4 aşamalı COĞ.11.3.2 Görev Modu (3B tıklama + canlı kurak yıl deneyi + sorular)
│   │   ├── app.js                            # Mod değiştirici, kara suları / baraj / sulama / iklim / KKTC kontrolleri ve kısayollar
│   │   └── styles.css                        # Denizcilik-atlas estetiğinde yüksek okunurluklu HUD arayüzü
│   ├── data/
│   │   ├── sim_meta.json                     # Batimetri/havza profilleri, 10 kamera önayarı, 12 pin ve fizik katsayıları
│   │   └── sim_data.vdem                     # 4-bayt hizalı ikili çift modlu DEM yükseklik, ana kaya ve biyom tamponu
│   └── dist/                                 # Harici internet gerektirmeyen derlenmiş nihai statik web paketi
└── documentation/
    └── README.md                             # Bu bilimsel, pedagojik ve teknik dokümantasyon
```

Blender sahnesi beş koleksiyonla düzenlenmiştir: `COL_Terrain`, `COL_MaviVatan`, `COL_HavzaYapi`, `COL_Labels` ve `COL_Studio`.

---

## 3. Blender 5.3.1 Yeniden Üretim Komutları (Windows PowerShell)

Blender 5.3.1 sahnesinde `'BLENDER_EEVEE'` (yumuşak gölgeler, raytracing, Fast GI), `AgX - Medium High Contrast`, Slotted Actions (`anim_utils.animdata_get_channelbag_for_assigned_slot`) ve Windows Unicode TTF (`segoeuib.ttf`) kullanılır.

1. **Çift Modlu Sahneyi Sıfırdan Kur, `.blend` Kaydet ve 4 Kanonik `1920×1080` PNG Üret:**
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python "MAVI_VATAN_SU_YONETIMI_SIMULASYONU\scripts\main.py"
```

2. **İkincil Ortografik Profil Kamerası (`Cam_Profile`):**
Blender arayüzünde `blender/mavi_vatan_su_yonetimi.blend` dosyasını açtıktan sonra `COL_Studio` altındaki `Cam_Profile` kamerasını aktif kamera (`Ctrl + Numpad 0`) yaparak `F1–120` aralığında `Batimetri & Deniz Yetki Kesiti` panelini, `F121–240` aralığında ise `Havza Debi & 4 Boyutlu Denge` panelini engelsiz ortografik görünümle inceleyebilirsiniz.

---

## 4. Çift Modlu Etkileşimli 3B WebGL Öğrenci Laboratuvarı (`web/`)

### 4.1 Nasıl Başlatılır?
- **Windows Tek Tıkla Başlatma (Önerilen):** `MAVI_VATAN_SU_YONETIMI_SIMULASYONU\web\baslat.bat` dosyasına çift tıklayın. Betik yerel HTTP sunucusunu (`start_server.py`) boş bir portta açar ve uygulamayı tarayıcıda başlatır (sıfır internet / sıfır CDN).
- **PowerShell / Terminal ile Başlatma:**
```powershell
cd "MAVI_VATAN_SU_YONETIMI_SIMULASYONU\web"
python start_server.py
```
- **Veri Yenileme ve Geliştirici Derlemesi (İsteğe Bağlı):**
```powershell
python "MAVI_VATAN_SU_YONETIMI_SIMULASYONU\scripts\export_web_data.py"
cd "MAVI_VATAN_SU_YONETIMI_SIMULASYONU\web"
npm install
npm run build
```

> **Teknik Not (`.vdem` Uzantısı):** İkili batimetri ve havza tamponu (`sim_data.vdem`), Windows/Chrome indirme yöneticisinin yerel `.bin` isteklerini kesmesini önlemek amacıyla özel `.vdem` (`application/octet-stream`) uzantısıyla sunulur.

### 4.2 Öğrenci Etkileşimleri ve Laboratuvar Araçları
- **Mod 1 (`Mavi Vatan`):** `3 – 6 – 12 Deniz Mili` **Kara Suları Genişliği** kaydırıcısı ile yarı kapalı deniz açık koridor oranının canlı değişimi, 6 deniz yetki katmanı anahtarı, dönen deniz üstü rüzgâr türbinleri, sondaj ve transit yük gemileri, canlı **2B SVG Batimetri Kesiti** ve **Haklar Matrisi**.
- **Mod 2 (`Sınıraşan Sular & KKTC`):** **Baraj Tutma / HES (`%10–%80`)**, **Tarımsal Sulama (`%5–%60`)**, **Salma ↔ Damla Sulama** geçişi, **İklim / Yağış (`%65–%130`)** ve **KKTC Deniz Altı Su Hattı** anahtarıyla 3B baraj gölü, nehir genişliği, ova yeşilliği ve sulak alan sağlığının anlık değişimi; canlı **Boyuna Debi SVG Profili** ve **4 Boyutlu Denge Kartı**.
- **10 Kamera Önayarı (Her Modda 5 Açı):** Mod 1 (*3/4 Görünüm*, *Kıta Sahanlığı Kesit*, *Kara Suları Kuşbakışı*, *Sondaj Gemisi*, *Ada & Koridor*); Mod 2 (*3/4 Görünüm*, *Baraj & HES*, *Sınır & Aşağı Çığır*, *KKTC Su Hattı*, *Havza Kuşbakışı*).
- **Keşif Modu ve 4 Aşamalı `COĞ.11.3.2` Görev Modu (`localStorage`):** 3B sahne üzerinde ışın taramalı tıklama görevleri (Kıta Sahanlığı, Sınır/Aşağı Çığır veya KKTC Hattı), `6 → 12 Mil` gözlem görevi, kurak yıl (`%70` yağış) koşullarında Damla Sulama ile aynı anda **Ekonomik `≥ %75` · Çevresel `≥ %70` · Politik `≥ %75`** hedeflerini tutturma canlı deneyi ve 4 ÖSYM/TYMM kavrama sorusu.

---

## 5. Teslim Edilen Çıktı Envanteri

| Çıktı Dosyası | Biçim / Özellikler | Açıklama |
|---|---|---|
| `blender/mavi_vatan_su_yonetimi.blend` | Blender 5.3.1, paketli | Çift modlu `24×14 BU` sahne, 5 koleksiyon, deniz yetki hacimleri, baraj/KKTC hattı, 3B paneller ve 16 Türkçe etiket |
| `renders/stage_01_mavi_vatan_batimetri.png` | `1920×1080` PNG (Frame 25) | Mod 1 / Aşama 1 — Kıyı batimetrisi, iç sular, esas hat ve `6 Deniz Mili` kara suları |
| `renders/stage_02_mavi_vatan_yetki_katmanlari.png` | `1920×1080` PNG (Frame 85) | Mod 1 / Aşama 2 — `12 Mil` kara suları, `24 Mil` bitişik bölge, `200 Mil` MEB ve kıta sahanlığı |
| `renders/stage_03_sinirasan_havza_kriz.png` | `1920×1080` PNG (Frame 150) | Mod 2 / Aşama 3 — Yüksek tutma, salma sulama ve sınır ötesi aşağı çığırda su stresi krizi |
| `renders/stage_04_surdurulebilir_su_kktc.png` | `1920×1080` PNG (Frame 220) | Mod 2 / Aşama 4 — Damla sulama, dengeli sınıraşan debi ve `250 m` askılı KKTC deniz altı su hattı |
| `web/dist/` + `web/baslat.bat` | Yerel Three.js + Vite paketi (`sim_data.vdem`) | Çift modlu etkileşimli 3B WebGL `COĞ.11.3.2` laboratuvarı, canlı SVG diyagramları ve 4 aşamalı Görev Modu |
| `scripts/*.py` (`9` modül) | Python 3 / `bpy` / `numpy` | Tekrar çalıştırılabilir (`idempotent`) Blender üretim hattı ve WebGL ikili veri aktarıcısı |
| `documentation/README.md` | Markdown | `COĞ.11.3.2` bilimsel kapsam, idealize model uyarısı, haklar matrisi, su bütçesi ve kullanım rehberi |
