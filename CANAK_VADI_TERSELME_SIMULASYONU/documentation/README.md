# Çanak Vadide Sanayi Kirliliği ve Sıcaklık Terselmesi Kapanı (3B Simülasyon & Öğrenci Laboratuvarı)

**Türkiye Yüzyılı Maarif Modeli · 11. Sınıf Coğrafya · 5. Ünite · `COĞ.11.5.5`** öğrenme çıktısıyla uyumlu olarak; çanak vadi (*kapalı tektonik havza*) topografyasının sanayi kaynaklı hava kirliliği ve **sıcaklık terselmesi (*thermal inversion*)** üzerindeki etkisini görselleştiren, **Blender 5.3.1 (`bpy`)** bilimsel 3B sahne paketi ve internet bağlantısı gerektirmeden yerel çalışan **etkileşimli 3B WebGL (Three.js) öğrenci laboratuvarıdır**.

---

## 1. Bilimsel Kapsam ve Müfredat Çerçevesi (`COĞ.11.5.5`)

Simülasyon, `10 km × 7 km` gerçek dünya alanını temsil eden su sızdırmaz bir **3B Jeomorfolojik ve Atmosferik Blok Diyagram** (`20.0 × 14.0 BU`, yatay ölçek `1 BU = 500 m`, düşey ölçek `1 BU = 350 m`, blok tabanı `Z = -1.6 BU`) üzerinde kuruludur:
- **Çanak Vadi Topografyası:** Düz alüvyal taban (`~122 m`), her yönden kuşatan karlı-kayalık dağ sıraları (`1155–1460 m`), soğuk havanın aktığı 8 ışınsal dağ yarıntısı (*gully*) ve doğu (`+X`) kenarında korunaklı tek bir rüzgâr geçidi (`~496 m`).
- **Beşerî ve Ekonomik Yerleşim:** Havzanın batı-orta tabanında 4 kırmızı-beyaz yüksek bacalı, 2 hiperbolik soğutma kuleli ve fabrika hollerinden oluşan **Sanayi Bölgesi**; arada yeşil park tampon kuşağı ve doğu-orta tabanda 43 bloklu **Kent Yerleşimi** yer alır.

Günlük-meteorolojik döngü (`240 kare / 24 FPS / 10.0 sn`) dört temel aşamayı kesintisiz olarak canlandırır:

| Aşama | Saat | Kare Aralığı | Taban / `580 m` Sıcaklığı (`ΔT`) | Rüzgâr | `PM2.5` & `HKİ (AQI)` | Atmosferik Süreç ve Kirlilik Davranışı | Kanonik Render |
|---|---|---|---|---|---|---|---|
| **1. Normal Gündüz** | `13:00` | `1–42` | `+18,0 °C` / `+15,0 °C` (`-3,0 °C`) | `14 km/sa` | `11 µg/m³` · **38 (İyi)** | Normal çevre düşüm oranı (`-6,5 °C/km`); baca gazları serbestçe yükselip dağ sırtlarını aşarak dağılır | **F25** (`stage_01_normal_day.png`) |
| **2. Katabatik Soğuma** | `20:30` | `66–107` | `+4,5 °C` / `+8,2 °C` (`+3,7 °C`, `520 m`) | `4 km/sa` | `48 µg/m³` · **124 (Hassas)** | Açık gökyüzünde ışıma kaybı; soğuyan ağır dağ yamacı havası (*katabatik rüzgâr*) çanağa çöker, duman alçalır | **F85** (`stage_02_katabatic_cooling.png`) |
| **3. Terselme Kapanı** | `06:30` | `131–172` | `-2,5 °C` / `+7,7 °C` (`+10,2 °C`) | `1,5 km/sa` | `172 µg/m³` · **265 (Çok Sağlıksız)** | Şiddetli kış sabahı terselmesi; `~580 m` sıcak hava katmanı görünmez kapak kurar, sanayi dumanı yoğun smog olarak kente hapsolur | **F150** (`stage_03_inversion_trap.png`) |
| **4. Rüzgârla Dağılma** | `11:30` | `196–240` | `+14,5 °C` / `+11,5 °C` (`-3,0 °C`) | `26 km/sa` | `18 µg/m³` · **59 (Orta)** | Güneşin zemini ısıtması ve kuvvetlenen vadi rüzgârı kapağı parçalar; kirli hava doğu geçidinden dışarı sürüklenir | **F220** (`stage_04_dispersion.png`) |

> **Pedagojik ve Bilimsel Sınırlılık Notu (İdealize Model Uyarısı):**
> Bu simülasyon; yüksek basınç (antisiklon), açık gökyüzü ve sakin kış gecesi koşullarında kapalı bir çanak havzada gelişen **idealize edilmiş bir eğitim modelidir**. Gerçek yerleşimlerde hava kirliliği dağılımı; cephesel hava sistemleri, yağışla yıkanma (*wet deposition*), kentsel ısı adası, ısınma/ulaşım kaynaklı ikincil emisyonlar ve yerel mikro-topografyaya göre önemli farklılıklar gösterebilir. Amaç, doğal (yer şekilleri ve meteorolojik terselme) ile beşerî (sanayi yer seçimi, filtreleme ve temiz enerji) etkenlerin birlikte oluşturduğu mekanizmayı somutlaştırmaktır.

---

## 2. Atmosfer Fiziği, `T–Z` Sondajı ve Azaltım Mekanizması

### 2.1 Sıcaklık–Yükseklik (`T–Z`) Profili ve Terselme Kapağı
Normal atmosfer koşullarında (Aşama 1 ve 4) sıcaklık yükseklikle ortalama `-6,5 °C / 1000 m` oranında düşer (`T(z)` eğrisi yukarı çıktıkça sola eğilir). Aşama 2–3'te açık gökyüzü altındaki hızlı radyatif soğuma ve çevredeki dağ yamaçlarından vadi tabanına süzülen yoğun **katabatik soğuk hava**, çanak tabanında `-2,5 °C`'lik bir **soğuk hava havuzu** oluşturur. Bu katmanın üzerinde (`~580 m` düzeyinde) `+7,7 °C`'lik daha sıcak ve daha hafif hava kütlesi yer aldığında **`T–Z` eğrisi keskin biçimde sağa bükülür (`ΔT = +10,2 °C`)**. Dikey konveksiyon durur; bacalardan çıkan dumanlar yükselme sınırına (`z_lid`) çarparak yatayda kentin üzerine yayılır.

### 2.2 Doğal ve Beşerî Azaltım (WebGL Etkileşimli Deney Fiziği)
`config.evaluate_atmosphere(u, wind_kmh, filter_pct)` fonksiyonu (Blender ve WebGL'de birebir özdeş formül) iki temel müdahale değişkenini fiziksel olarak birbirine bağlar:
1. **Rüzgâr Hızı (`0–35 km/sa`):** Mekanik türbülanslı karışım artırıldıkça terselme kapağı yükselerek parçalanır ve kirletici yükü doğu geçidinden havza dışına taşınır (Aşama 3'te tek başına `≥ 22 km/sa` rüzgâr `HKİ`'yi `265 → 31` düzeyine düşürür).
2. **Sanayi Baca Filtresi / Temiz Enerji (`%0–%85`):** Elektrostatik filtreleme, baca gazı kükürt giderme ve temiz yakıt dönüşümü toplam emisyon yükünü azaltır (Aşama 3'te tek başına `%85` filtreleme `HKİ`'yi `265 → 73` düzeyine, veya `12 km/sa` rüzgâr + `%55` filtre bileşimi `HKİ 62` düzeyine çeker).
3. **Sürdürülebilir Yer Seçimi (`COĞ.11.5.5`):** Ders çıkarımı olarak ağır sanayi tesislerinin hava dolaşımı kısıtlı kapalı çanak tabanlarına değil, hâkim rüzgâr yönü kent dışına açılan havalandırmalı koridorlara kurulması gerektiği vurgulanır.

---

## 3. Modüler Proje Yapısı

```text
CANAK_VADI_TERSELME_SIMULASYONU/
├── blender/
│   └── canak_vadi_terselme.blend    # Tüm kaynakları paketlenmiş nihai Blender 5.3.1 sahnesi
├── scripts/
│   ├── config.py                    # Ölçek, çanak DEM matematiği, kent/sanayi düzeni ve T-Z / HKİ fiziği
│   ├── terrain_basin.py             # Su sızdırmaz 3B çanak vadi bloğu ve biyom/stratigrafi öznitelikleri
│   ├── urban_industrial.py          # 4 yüksek baca, 2 soğutma kulesi, fabrikalar, 43 kent bloğu, yol ve park kuşağı
│   ├── atmosphere_plumes.py         # Dinamik baca dumanları, smog örtüsü, terselme kapağı, katabatik oklar, 3B T-Z paneli
│   ├── materials.py                 # Blender 5.3.1 PBR arazi, gece yanan kent pencereleri, yarı saydam smog/kapak shader'ları
│   ├── camera_lighting.py           # 70mm Cam_Main, ortografik Cam_ProfileTZ, 4 aşamalı günlük ışık ve gökyüzü döngüsü
│   ├── educational_labels.py        # Türkçe Unicode (segoeuib.ttf) 3B etiket kartları, lider çizgileri ve aşama başlıkları
│   ├── export_web_data.py           # WebGL uygulaması için ikili DEM/katman/maske verisi (sim_data.vdem) aktarıcısı
│   └── main.py                      # Koleksiyon temizliği, importlib.reload() orkestrasyonu, doğrulama ve kayıt
├── renders/
│   ├── stage_01_normal_day.png      # Aşama 1 kanonik render (Frame 25, 1920x1080)
│   ├── stage_02_katabatic_cooling.png # Aşama 2 kanonik render (Frame 85, 1920x1080)
│   ├── stage_03_inversion_trap.png  # Aşama 3 kanonik render (Frame 150, 1920x1080)
│   └── stage_04_dispersion.png      # Aşama 4 kanonik render (Frame 220, 1920x1080)
├── web/
│   ├── baslat.bat                   # Windows için tek tıkla yerel WebGL öğrenci laboratuvarı başlatıcı
│   ├── start_server.py              # Sıfır bağımlılıklı yerel HTTP sunucusu (.vdem MIME destekli)
│   ├── package.json & vite.config.js# Three.js + Vite statik paket yapılandırması
│   ├── index.html                   # Semantik Türkçe arayüz (sıfır harici CDN)
│   ├── src/
│   │   ├── scene3d.js               # Three.js WebGL sahnesi, 5 kamera önayarı, günlük gökyüzü/ışık, 3B ışın taraması
│   │   ├── shaders.js               # Karlı dağ/kayaç/orman arazi, stratigrafik duvar ve gece yanan kent shader'ları
│   │   ├── atmosphere3d.js          # 60 FPS fiziksel baca dumanı parçacıkları, smog örtüsü, terselme kapağı ve katabatik oklar
│   │   ├── profile_tz_2d.js         # Canlı 60 FPS 2B SVG T-Z sondajı + çanak kesiti ve anlık HKİ/PM2.5 göstergeleri
│   │   ├── progression.js           # Keşif Modu, 4 aşamalı COĞ.11.5.5 Görev Modu (3B tıklama + HKİ < 80 deneyi + sorular)
│   │   ├── app.js                   # Döngü kaydırıcısı, rüzgâr/filtre sürgüleri, katmanlar ve klavye kısayolları
│   │   └── styles.css               # Bilimsel atlas estetiğinde yüksek kontrastlı duyarlı arayüz
│   ├── data/
│   │   ├── sim_meta.json            # Kent/sanayi yerleşimi, 33 adımlı T-Z dizileri, kamera önayarları ve pin konumları
│   │   └── sim_data.vdem            # 4-bayt hizalı ikili DEM yükseklik, ana kaya ve biyom maske verisi
│   └── dist/                        # İnternet bağlantısı gerektirmeyen derlenmiş nihai statik web paketi
└── documentation/
    └── README.md                    # Bu bilimsel, pedagojik ve teknik dokümantasyon
```

Blender sahnesi beş koleksiyonla düzenlenmiştir: `COL_Terrain`, `COL_UrbanIndustrial`, `COL_Atmosphere`, `COL_Labels` ve `COL_Studio`.

---

## 4. Blender 5.3.1 Yeniden Üretim ve Render Komutları (Windows PowerShell)

Blender 5.3.1 sahnesinde `'BLENDER_EEVEE'` (yumuşak gölgeler, raytracing, Fast GI), `AgX - Medium High Contrast` renk yönetimi, Slotted Actions (`anim_utils.animdata_get_channelbag_for_assigned_slot`) ve Windows Unicode TTF (`segoeuib.ttf`) kullanılır.

1. **Sahneyi Sıfırdan İnşa Et, `.blend` Kaydet ve 4 Kanonik `1920×1080` PNG Üret:**
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python "CANAK_VADI_TERSELME_SIMULASYONU\scripts\main.py"
```

2. **İkincil Ortografik `T–Z` Profil Kamerası (`Cam_ProfileTZ`):**
Blender arayüzünde `blender/canak_vadi_terselme.blend` dosyasını açtıktan sonra `COL_Studio` altındaki `Cam_ProfileTZ` kamerasını aktif kamera (`Ctrl + Numpad 0`) yaparak 3B `Sıcaklık–Yükseklik (T–Z) Profili` panelini tek başına ortografik olarak inceleyebilirsiniz.

---

## 5. Etkileşimli 3B WebGL Öğrenci Laboratuvarı (`web/`)

### 5.1 Nasıl Başlatılır?
- **Windows Tek Tıkla Başlatma (Önerilen):** `CANAK_VADI_TERSELME_SIMULASYONU\web\baslat.bat` dosyasına çift tıklayın. Betik yerel HTTP sunucusunu (`start_server.py`) boş bir portta başlatır ve uygulamayı tarayıcıda otomatik açar.
- **PowerShell / Terminal ile Başlatma:**
```powershell
cd "CANAK_VADI_TERSELME_SIMULASYONU\web"
python start_server.py
```
- **Veri Yenileme ve Geliştirici Derlemesi (İsteğe Bağlı):**
```powershell
python "CANAK_VADI_TERSELME_SIMULASYONU\scripts\export_web_data.py"
cd "CANAK_VADI_TERSELME_SIMULASYONU\web"
npm install
npm run build
```

> **Teknik Not (`.vdem` İkili Veri Uzantısı):** DEM ve katman verileri (`sim_data.vdem`), Windows/Chrome indirme yöneticisinin yerel `.bin` isteklerini kesmesini önlemek amacıyla özel `.vdem` (`application/octet-stream`) uzantısıyla sunulur.

### 5.2 Öğrenci Etkileşimleri ve Laboratuvar Araçları
- **60 FPS Fiziksel Duman ve Terselme Motoru:** 4 sanayi bacasından yükselen yüzlerce hacimsel duman parçacığı, canlı **Rüzgâr Hızı (`0–35 km/sa`)** ve **Sanayi Baca Filtresi (`%0–%85`)** sürgülerine anlık tepki verir; Aşama 3'te görünmez sıcak kapağa çarpıp kent üzerine yayılan smog bulutu, rüzgâr veya filtre artırıldığında gerçek zamanlı olarak dağılır ve temizlenir.
- **Canlı 2B SVG `T–Z` Sondajı ve HKİ Telemetrisi:** Döngü ve rüzgâr değiştikçe anlık güncellenen `Sıcaklık–Yükseklik` eğrisi, çanak kesiti, renk kodlu **HKİ (AQI)** rozeti (`İyi → Çok Sağlıksız`), **PM2.5 (`µg/m³`)**, **Taban / 580 m Sıcaklığı (`ΔT`)** ve **Terselme Durumu**.
- **5 Kamera Önayarı ve Katman Anahtarları:** *3/4 Görünüm*, *Sanayi Bölgesi*, *Terselme Yan Kesit*, *Kuşbakışı*, *Kent Merkezi* kamera açıları; *Terselme Kapağı*, *Katabatik Akış*, *Hava Kirliliği (Smog)* ve *3B Etiketler* katman anahtarları.
- **Keşif Modu ve `COĞ.11.5.5` Görev Modu (`localStorage`):**
  - *Keşif Modu:* 3B sahne üzerindeki tıklanabilir Türkçe yer şekli ve atmosfer pinleriyle kavram açıklamalarını inceleyin.
  - *Görev Modu (`0/4 → 4/4` · `%100`):* Aşama 1–3'te doğrudan 3B arazi/atmosfer üzerinde ışın taramalı tıklama görevleri, Aşama 4'te ise **canlı azaltım deneyi** (*"Terselme kapanı altındaki kentte Rüzgâr ve/veya Baca Filtresi ile `HKİ < 80` düzeyine in!"*) ve her aşamada 1 adet ÖSYM/TYMM düzeyinde kavrama sorusu.

---

## 6. Teslim Edilen Çıktı Envanteri

| Çıktı Dosyası | Biçim / Özellikler | Açıklama |
|---|---|---|
| `blender/canak_vadi_terselme.blend` | Blender 5.3.1, paketli | Çanak vadi DEM, sanayi/kent kompleksi, duman/smog/kapak, 3B `T–Z` paneli, günlük ışık döngüsü ve Türkçe etiketler |
| `renders/stage_01_normal_day.png` | `1920×1080` PNG (Frame 25) | Aşama 1 — Normal Gündüz: Dikey karışım ve yükselen baca gazları (`HKİ 38`) |
| `renders/stage_02_katabatic_cooling.png` | `1920×1080` PNG (Frame 85) | Aşama 2 — Akşam Soğuması: Katabatik soğuk hava akışı ve terselme başlangıcı (`HKİ 124`) |
| `renders/stage_03_inversion_trap.png` | `1920×1080` PNG (Frame 150) | Aşama 3 — Şiddetli Terselme Kapanı: Sıcak kapak, soğuk havuz ve hapsolmuş smog (`HKİ 265`) |
| `renders/stage_04_dispersion.png` | `1920×1080` PNG (Frame 220) | Aşama 4 — Rüzgârla Dağılma: Çözülme ve hava kalitesi iyileşmesi (`HKİ 59`) |
| `web/dist/` + `web/baslat.bat` | Yerel Three.js + Vite paketi (`sim_data.vdem`) | Etkileşimli 3B WebGL `COĞ.11.5.5` öğrenci laboratuvarı, canlı `T–Z` SVG sondajı ve 4 aşamalı Görev Modu |
| `scripts/*.py` (`9` modül) | Python 3 / `bpy` / `numpy` | Tekrar çalıştırılabilir (`idempotent`) Blender üretim hattı ve WebGL veri aktarıcısı |
| `documentation/README.md` | Markdown | `COĞ.11.5.5` bilimsel kapsam, idealize model uyarısı, fiziksel model ve kullanım rehberi |
