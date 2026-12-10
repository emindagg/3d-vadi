# 3B Akarsu Vadisi Gelişimi, Menderesleşme Kinematiği ve Taşkın Ovası Şekillenmesi Simülasyonu

Üniversite ve lise coğrafya / jeomorfoloji öğretimi için **Blender 5.3.1 (`bpy`)** ortamında tamamen parametrik ve modüler Python mimarisiyle geliştirilmiş bilimsel 3B jeomorfoloji blok diyagramı, eğitim animasyonu ve internet bağlantısı gerektirmeden yerel çalışan **etkileşimli 3B WebGL (Three.js) öğrenci simülasyonu** paketidir.

---

## 1. Bilimsel Kapsam ve Pedagojik Çerçeve

Simülasyon, tek bir su sızdırmaz **3B Jeomorfolojik Blok Diyagram** (`2000 m × 1400 m` gerçek dünya dilimi; Blender ölçeği `1 BU = 100 m` → `20.0 × 14.0 BU`, taban kotu `Z = -1.8 BU`, akış yönü memba `X = -10.0` → mansap `X = +10.0`) üzerinde flüvyal bir vadinin kaide seviyesine (*base level*) yaklaşma sürecindeki dört idealize gelişim evresini kesintisiz biçimde görselleştirir:

| Evre | Kare Aralığı (24 FPS) | Gelişim Parametresi ($u$) | Kıvrımlılık (*Sinuosity*) | Temel Jeomorfolojik Süreçler ve Yer Şekilleri | Kanonik Render Karesi |
|---|---|---|---|---|---|
| **1. Gençlik Evresi** (*V-Profilli Vadi*) | `1–42` (Gözlem) | `u = 0.00` | `≈ 1.04` | Yüksek boyuna eğim, derine aşındırmanın (*vertical incision*) mutlak baskınlığı, dik vadi yamaçları, dar taban, ince alüvyon | **Frame 25** (`stage_01_young_valley.png`) |
| *Geçiş 1 → 2* | `43–65` (Yumuşak Geçiş) | `0.00 → 0.34375` | — | $C^2$ S-eğrisi geçişi; vadi tabanı açılır, ilk düzenli yanal salınımlar başlar | *Ara kontrol: F54* |
| **2. Geçiş Evresi** (*Yana Aşındırma*) | `66–107` (Gözlem) | `u = 0.34375` (`11/32`) | `≈ 1.31` | Boyuna eğimin azalması, yana aşındırmanın (*lateral erosion*) belirginleşmesi, yamaç eteklerinin gerilemesi ve vadi tabanının genişlemesi | **Frame 85** (`stage_02_lateral_erosion.png`) |
| *Geçiş 2 → 3* | `108–130` (Yumuşak Geçiş) | `0.34375 → 0.65625` | — | Kıvrım genliği artar, dış kıyı aşındırması ve iç kıyı birikimi ayrışır | *Ara kontrol: F119* |
| **3. Olgunluk Evresi** (*Menderes Oluşumu*) | `131–172` (Gözlem) | `u = 0.65625` (`21/32`) | `≈ 1.89` | Belirgin asimetrik menderes halkaları; dış kıyılarda dik **çarpak** (*cut bank* — koyu terakota aşındırma şevi ve 3B erozyon vektör okları), iç kıyılarda yatık **yığınak / kum barı** (*point bar* — açık kum sarısı birikme) | **Frame 150** (`stage_03_meanders.png`) |
| *Geçiş 3 → 4* | `173–195` (Yumuşak Geçiş) | `0.65625 → 1.00` | — | $\Omega$-biçimli menderes boynu daralır, boyun kopması (*neck cutoff*) ve alüvyon tıkaçları (*alluvial plugs*) gelişir | *Ara kontrol: F184* |
| **4. İleri Gelişim Evresi** (*Taşkın Ovası ve Kopuk Menderes*) | `196–240` (Gözlem) | `u = 1.00` | `≈ 2.48` *(kopma öncesi)* | Geniş ve verimli alüvyal **taşkın ovası** (*floodplain*), kalınlaşan alüvyon dolgu, kestirme yeni aktif yatak, alüvyon tıkaçlarıyla ayrılmış durgun **menderes gölü / boynuz göl** (*oxbow lake*) | **Frame 220** (`stage_04_floodplain.png`) |

> **Pedagojik ve Bilimsel Sınırlılık Notu (İdealize Model Uyarısı):**
> Bu simülasyonda sunulan dört aşamalı vadi gelişimi; **tektonik yükselme, kayaç direnci (litoloji), iklim, bitki örtüsü ve kaide seviyesi (deniz/göl düzeyi) koşullarının sabit kaldığı varsayımına dayanan idealize edilmiş bir öğretim modelidir**. Doğadaki her akarsuyun bu dört evreyi aynı çizgisel sırayla ve kesintisiz biçimde izlediği iddia edilmemelidir. Tektonik yükselme veya kaide seviyesi düşüşü akarsuyu yeniden gençleştirerek (*rejuvenation*) gömük menderesler (*incised meanders*) ve akarsu sekileri (*fluvial terraces*) oluşturabilir; farklı dirençteki litolojik birimler veya iklim salınımları vadi morfolojisini doğrudan değiştirebilir.

---

## 2. Matematiksel Jeomorfoloji ve 3B Teknik Mimari

### 2.1 Kinoshita İçsel Açı Menderes Modeli ve Boyun Kopması
Basit sinüs eğrileri $y(x) = A\sin(kx)$ tek değerli olduğu için gerçek $\Omega$-biçimli (kaz boynu / *gooseneck*) menderes boynu ve boyun kopması üretemez. Bu nedenle akarsu merkez hattı (`config.compute_centerline(u)`), yay uzunluğu $s$ üzerinden **Kinoshita / Langbein–Leopold içsel açı eğrisi** ile entegre edilir:

$$\theta(s, u) = E(s)\,\bigl(1 + G(s, u)\bigr)\Bigl[-\theta_0(u)\sin(\psi') - \theta_3(u)\bigl(\cos(3\psi') - 0.45\sin(3\psi')\bigr)\Bigr]$$

- $\psi' = \frac{2\pi s}{\lambda(u)} + \phi(u)$ normalize menderes fazı, $\theta_0(u)$ temel bükülme genliği, $\theta_3(u)$ menderes halkalarına memba-mansap asimetrisi (*skewness*) kazandıran 3. harmonik katsayıdır.
- Merkezdeki $+Y$ menderes halkasında $G(s,u)$ yerel kaz-boynu güçlendirmesi ile Aşama 4'te gerçek $\Omega$-boyun daralması elde edilir; $u \in [0.75, 0.96]$ penceresinde $C^1$ kübik Hermite kestirme kanalı (*chute cutoff*) açılır, terk edilen boynun iki giriş-çıkış ağzı alüvyon tıkaçlarıyla (*alluvial plugs*) su seviyesinin üzerine yükselerek kapatılır ve orta yay durgun **menderes gölü** (*oxbow lake*) olarak ayrılır.

### 2.2 Eğrilik Güdümlü Asimetrik Kanal Kesiti ve Eğimli Su Tablası
- **Boyuna Profil ve Fiziksel DEM Kabartısı:** $Z_{\text{base}}(x, u)$ membadan ($X = -10$) mansaba ($X = +10$) doğru içbükey doğal eğimle alçalır; $u: 0 \to 1$ ilerledikçe toplam düşüm `1.45 BU → 0.48 BU` düzeyine gerileyerek denge profiline (*graded profile*) yaklaşır. Yüksek alanlarda 5 oktavlı alan-bükümlü (*domain-warped*) dağ sırtları, ana vadiye `~65°` dar kavuşma açılarıyla bağlanan dallı **yan dere vadileri / sel yarıntıları** (*dendritic gullies* ve Aşama 1'de birbirine kenetlenen burunlar), Aşama 2–4 yamaç eteklerinde doğal **akarsu sekileri** (*river terraces*) ve Aşama 3–4 taşkın ovasında eski menderes göç izlerini yansıtan **eş merkezli göç sırtları** (*scroll-bar ridge-and-swale*) modellenir.
- **Asimetrik Enine Kesit:** Merkez eğrinin işaretli eğriliği $\kappa(s) = \frac{d\theta}{ds}$ her kesitte talveg konumunu belirler: $|\kappa|$ yüksek olduğunda derin talveg dış kıyıya (*cut bank*) kayarak dik aşındırma şevi oluşturur, iç kıyı (*point bar*) ise suya doğru yatık eğimle (*slip-off slope*) iner; büküm geçişlerinde ($\kappa \approx 0$) yatak simetriktir.
- **Eğimli Su Yüzeyi:** `River_Water` kesinlikle yatay bir düzlem değildir; her $X$ konumunda $Z_{\text{su}}(x, u) = Z_{\text{base}}(x, u) - \text{freeboard}(u)$ profilini izleyerek yatağın içine sızdırmaz biçimde oturur ve tüm 240 kare boyunca akış yönünde (`+X`) kayan prosedürel mikro dalgalanma ve akım okları taşır.

### 2.3 "Hayalet Kanal" Önleyici 33 Adımlı Ardışık Shape Key Mimarisi
Yalnızca 4 Shape Key arasında doğrusal interpolasyon yapılması geçiş karelerinde çift yatak (*ghost channel*) hatasına yol açar. Bu proje, üst yüzeyi `320 × 224` düzenli dörtgen (`321 × 225` üst tepe noktası, vadi merkezinde analitik Y-yoğunlaştırmalı; toplam `73,314` tepe noktası ve `73,856` yüzlü kapalı 3B stratigrafik blok) üzerinde **$u_k = k/32$ ($k = 0 \dots 32$) olmak üzere 33 ardışık Shape Key (`SK_00`..`SK_32`)** üretir. Her karede en fazla iki komşu anahtarın toplamı `1.0` olacak şekilde üçgensel ağırlık zarfı (`0 → 1 → 0`) uygulanır. Bu mimari arazi, aktif akarsu, menderes gölü ve dinamik `A–A'` enine kesit profil paneli arasında birebir senkronize çalışır ve harici Python `frame_change` geri çağrısına ihtiyaç duymadan her bilgisayarda yerel `.blend` olarak oynatılır.

### 2.4 Dinamik Aşındırma / Birikme Maskelemesi ve `A–A'` Enine Kesit Sistemi
- **Dinamik Materyal Maskeleri ve Çok-Biyomlu Fotogerçekçi Gölgelendirme:** Blender Shape Key'leri renk özniteliklerini kareye göre değiştirmediği için statik Vertex Color kullanılmaz. Bunun yerine `erosion_deposition.py` ve `materials.py`, 33 gelişim adımına ait `(erosion, deposition, floodplain)`, `z_bedrock / wetness` ve `(rock_slope, gully, terrace)` kanallarını senkronize dinamik Geometry Nodes (`GN_DynamicMasks`) harmanlamasıyla shader'a aktarır. Dik yamaçlarda ve yan dere yarıntılarında aşınmış kayaç yüzlekleri, ıslak kıyı şeritleri, dış kıyılarda koyu terakota çarpak şevleri ile 3B erozyon vektör okları, iç kıyılarda çakıl–kum dokulu yığınak barları menderes göçüyle tam eşzamanlı hareket eder.
- **İki Katmanlı Enine Kesit Anlatımı:**
  1. 3B bloğun mansap (`X = +10.0`) kesit duvarında koyu gri-kahve ana kaya (*bedrock*) üzerinde Aşama 2 → 4 boyunca genişleyip kalınlaşan alüvyon dolgu (*alluvial valley fill*) stratigrafisi izlenir.
  2. Arazi yüzeyinde `X = +0.80 BU` hattına yerleştirilen `Section_Line_AA` (`A–A'`) kesit şeridi, sağ üst stüdyo alanında konumlandırılmış **`CrossSection_Panel`** (`loc=(9.6, 10.0, 6.3)`, `rot_z=+28°`, `8.6 × 4.3 BU`) üzerinde gerçek zamanlı 3B enine kesit profili olarak yansıtılır.

### 2.5 Kamera, Işıklandırma ve Türkçe Unicode Etiket Sistemi
- **Ana Kamera (`Cam_Main`):** Statik 3/4 yüksek açılı tele-diyagram (`Focal Length: 70 mm`, `location=(32.0, -56.0, 44.0)`, `target=(2.4, 1.3, 1.2)`, `clip_start=0.1`, `clip_end=200.0`). 240 kare boyunca tamamen sabittir; tüm blok diyagramı, mansap stratigrafik duvarı, menderesleri, kopuk menderes gölünü ve `CrossSection_Panel`'i taşma veya örtüşme olmadan `1920×1080` kadraja yerleştirir.
- **Kesit Kamerası (`Cam_CrossSection`):** `CrossSection_Panel`'i ve `A–A' Vadi Enine Kesiti` başlığını doğrudan cepheden gören ikincil ortografik kamera.
- **3 Noktalı Doğal Gün Işığı Stüdyosu:** `36.2°` yan-eğik sıcak gün ışığı (`Light_Key_Sun`, dağ sırtlarını, yan dere yarıntılarını ve akarsu sekilerini belirgin kabartı gölgeleriyle ortaya çıkarırken `CrossSection_Panel` gölgesini araziden uzağa yönlendirir), karşı yönden gölgesiz soğuk gökyüzü dolgu ışığı (`Light_Fill_Sky`), arka sırt ayrım ışığı (`Light_Rim_Back`), nötr açık stüdyo arka planı (`#E9EEF2` / `#DCE4EC`) ve `AgX - Medium High Contrast` renk yönetimi.
- **Türkçe Unicode 3B Etiketler (`educational_labels.py`):** Sistemdeki Unicode TTF yazı tipi (`C:/Windows/Fonts/segoeuib.ttf`, yedek `arialbd.ttf`) `bpy.data.fonts.load()` ile yüklenir (`ğ, ü, ş, ı, ö, ç, İ, Ş, Ğ` karakterleri eksiksiz). Kamera düzlemine paralel koyu arduvaz (`#1A222B`) yuvarlatılmış kartlar, yüksek kontrastlı beyaz metin, araziyi delmeyen 3B lider çizgileri, terakota uç noktaları ve her aşamada `7` karelik yumuşak Bezier ölçek geçişi ile sahneye girip çıkar.

---

## 3. Modüler Proje Yapısı

```text
AKARSU_VADISI_SIMULASYONU/
├── blender/
│   └── akarsu_vadisi.blend          # Tüm kaynakları paketlenmiş nihai Blender 5.3.1 sahnesi
├── scripts/
│   ├── config.py                    # Ortak ölçek, zaman çizelgesi, Kinoshita & fiziksel DEM vadi matematiği
│   ├── terrain_generator.py         # Su sızdırmaz 3B stratigrafik blok diyagram ve 33 Shape Key üretimi
│   ├── river_generator.py           # Eğimli aktif akarsu yüzeyi, Aşama 4 menderes gölü ve akış okları
│   ├── erosion_deposition.py        # Dinamik DEM/aşındırma/birikme öznitelikleri, 3B erozyon okları ve kum barları
│   ├── cross_section.py             # A-A' arazi kesit hattı ve dinamik 3B enine kesit profil paneli
│   ├── materials.py                 # Blender 5.3.1 uyumlu fotogerçekçi PBR materyaller ve Fresnel su shader'ı
│   ├── animation_controller.py      # 33 adımlı üçgensel Shape Key zarfları ve Slotted Actions yönetimi
│   ├── camera_lighting.py           # 70mm Cam_Main, ortografik Cam_CrossSection, 3 noktalı ışık ve render ayarları
│   ├── educational_labels.py        # Unicode Türkçe 3B etiket kartları, lider çizgileri ve aşama rozetleri
│   ├── export_web_data.py           # WebGL öğrenci uygulaması için ikili DEM/su/kesit verisi (sim_data.vdem) aktarıcı
│   └── main.py                      # Koleksiyon temizliği, importlib.reload() orkestrasyonu, doğrulama ve kayıt
├── web/
│   ├── baslat.bat                   # Windows için tek tıkla yerel WebGL simülasyonu başlatıcı
│   ├── start_server.py              # Sıfır bağımlılıklı yerel HTTP sunucusu (.vdem MIME destekli)
│   ├── package.json & vite.config.js# Vite + Three.js derleme yapılandırması
│   ├── index.html                   # Semantik Türkçe arayüz giriş noktası (sıfır harici CDN)
│   ├── src/
│   │   ├── scene3d.js               # Three.js WebGL motoru, 60 FPS 33-adım DEM enterpolasyonu, 5 kamera, raycasting
│   │   ├── shaders.js               # Fotogerçekçi arazi/kayaç/katman/Fresnel su GLSL gölgelendiricileri
│   │   ├── overlays3d.js            # Akış okları, erozyon okları, A-A' şeridi, hedef halkaları ve 3B→2B izdüşüm
│   │   ├── cross_section_2d.js      # Canlı 60 FPS yüksek çözünürlüklü 2B SVG A-A' enine kesit ve telemetri
│   │   ├── progression.js           # Keşif Modu, 4 aşamalı Görev Modu (3B tıklama + ÖSYM/MEBİ soruları) ve yer şekli kartları
│   │   ├── app.js                   # Zaman çizelgesi, oynatma, katman kontrolleri ve klavye kısayolları
│   │   └── styles.css               # Bilimsel atlas estetiğinde yüksek okunurluklu HUD tasarımı
│   ├── data/
│   │   ├── sim_meta.json            # 33 adımlı telemetri, A-A' kesit dizileri, kamera önayarları ve 3B pin konumları
│   │   └── sim_data.vdem            # 4-bayt hizalı ikili arazi, katman, maske ve su şeridi tamponları (13.52 MB)
│   └── dist/                        # Harici internet gerektirmeyen derlenmiş nihai statik web paketi
├── renders/
│   ├── stage_01_young_valley.png    # Aşama 1 kanonik render (Frame 25, 1920x1080)
│   ├── stage_02_lateral_erosion.png # Aşama 2 kanonik render (Frame 85, 1920x1080)
│   ├── stage_03_meanders.png        # Aşama 3 kanonik render (Frame 150, 1920x1080)
│   └── stage_04_floodplain.png      # Aşama 4 kanonik render (Frame 220, 1920x1080)
├── animation/
│   └── akarsu_vadisi.mp4            # 240 kare, 24 FPS, 1920x1080, H.264 / MP4 animasyon
└── documentation/
    └── README.md                    # Bu bilimsel ve teknik dokümantasyon
```

Sahne nesneleri altı düzenli Blender koleksiyonuna ayrılmıştır: `COL_Terrain`, `COL_Water`, `COL_ErosionDeposition`, `COL_CrossSection`, `COL_Labels` ve `COL_Studio`.

---

## 4. Blender 5.3.1 Uyumluluk Notları ve Yeniden Üretim Komutları

### Blender 5.3.1 Teknik Uyumluluk
- **Render Motoru:** Blender 5.3.1'de `'BLENDER_EEVEE_NEXT'` kaldırılmıştır; sahne doğrudan `'BLENDER_EEVEE'` ile yumuşak gölgeler, raytracing ve Fast GI açık olarak yapılandırılır.
- **Slotted Actions API:** Blender 5.x'te `action.fcurves` kaldırılmıştır. Tüm F-eğrisi interpolasyon ve tutamaç ayarları `bpy_extras.anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)` üzerinden güvenli biçimde yapılır.
- **FFmpeg / Video Çıktısı:** Blender 5.3.1'de `image_settings.media_type = 'VIDEO'` (otomatik `FFMPEG`), `color_mode = 'RGB'` (`yuv420p` uyumlu), `ffmpeg.format = 'MPEG4'`, `ffmpeg.codec = 'H264'` kullanılır.
- **Mesh & Shader:** `calc_normals` / `use_auto_smooth` kullanılmaz (`bmesh.ops.recalc_face_normals` ve `polygons.foreach_set("use_smooth", ...)` kullanılır); `Principled BSDF` soketleri güvenli `inputs.get()` kontrolüyle, `ShaderNodeMix` (`RGBA`) soketleri ise indeksle (`inputs[0, 6, 7]`, `outputs[2]`) bağlanır.

### Komut Satırından (CLI) Tam Yeniden Üretim (Windows PowerShell)

1. **Sahneyi Sıfırdan İnşa Et ve `akarsu_vadisi.blend` Olarak Kaydet:**
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python "AKARSU_VADISI_SIMULASYONU\scripts\main.py"
```

2. **Kanonik 4 Aşama Görselini (`1920×1080` PNG) Render Al:**
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b "AKARSU_VADISI_SIMULASYONU\blender\akarsu_vadisi.blend" --python-expr "
import sys, bpy
sys.path.insert(0, r'AKARSU_VADISI_SIMULASYONU\scripts')
import config, camera_lighting
scene = bpy.context.scene
for st, frame in config.CANONICAL_FRAMES.items():
    scene.frame_set(frame)
    camera_lighting.configure_png_output(scene, config.STAGE_RENDER_PATHS[st])
    bpy.ops.render.render(write_still=True)
"
```

3. **240 Karelik Tam MP4 Animasyonunu (`24 FPS`, `H.264`, `1920×1080`) Render Al:**
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b "AKARSU_VADISI_SIMULASYONU\blender\akarsu_vadisi.blend" --python-expr "
import sys, bpy
sys.path.insert(0, r'AKARSU_VADISI_SIMULASYONU\scripts')
import config, camera_lighting
camera_lighting.configure_mp4_output(bpy.context.scene, config.MP4_OUTPUT_PATH)
bpy.ops.render.render(animation=True)
"
```

4. **İkincil Enine Kesit Kamerası (`Cam_CrossSection`) ile Doğrudan Profil İnceleme:**
Blender arayüzünde `akarsu_vadisi.blend` dosyasını açtıktan sonra `COL_Studio` altındaki `Cam_CrossSection` kamerasını aktif kamera (`Ctrl + Numpad 0`) yaparak `A–A'` enine kesit profilini ortografik olarak tek başına izleyebilir veya render alabilirsiniz.

---

## 5. Etkileşimli 3B WebGL Öğrenci Simülasyonu (`web/`)

Proje, durağan Blender renderları ve MP4 videosuna ek olarak sınıfta, akıllı tahtada veya bireysel öğrenci bilgisayarlarında **tamamen yerel ve internet bağlantısı gerektirmeden** (sıfır CDN) çalışan yüksek gerçekçilikli bir **Three.js 3B WebGL etkileşimli eğitim uygulaması** içerir.

### 5.1 Nasıl Başlatılır?
- **Windows Tek Tıkla Başlatma (Önerilen):** `AKARSU_VADISI_SIMULASYONU\web\baslat.bat` dosyasına çift tıklayın. Betik yerel Python sunucusunu (`start_server.py`, yoksa `npm run preview`) otomatik boş bir portta açar ve uygulamayı varsayılan tarayıcıda başlatır.
- **PowerShell / Terminal ile Başlatma:**
```powershell
cd "AKARSU_VADISI_SIMULASYONU\web"
python start_server.py
```
- **Veri Yenileme ve Geliştirici Derlemesi (İsteğe Bağlı):**
```powershell
# 1. config.py matematiğinden ikili WebGL DEM/su/kesit verisini yeniden üret
python "AKARSU_VADISI_SIMULASYONU\scripts\export_web_data.py"

# 2. Bağımlılıkları kur ve bağımsız statik paketi (web/dist/) derle
cd "AKARSU_VADISI_SIMULASYONU\web"
npm install
npm run build
```

> **Teknik Not (`.vdem` Uzantısı):** İkili simülasyon tamponu (`sim_data.vdem`, `13.52 MB`), Windows/Chrome indirme yöneticisinin yerel `.bin` isteklerini kesmesini önlemek amacıyla özel `.vdem` (`application/octet-stream`) uzantısıyla sunulur.

### 5.2 Öğrenci Özellikleri ve Etkileşimler
- **Gerçek Zamanlı 3B Fiziksel DEM Motoru (`60 FPS`):** 360° yörünge döndürme, yakınlaştırma/uzaklaştırma, `35.4°` eğik dağ güneşi gölgeleri, Rayleigh/Mie gökyüzü yansımalı Fresnel su yüzeyi, tabakalı stratigrafik blok kesit duvarları ve **Doğal Arazi ↔ Aşındırma / Birikme Vurgusu** yumuşak gölgelendirici geçişi.
- **Zaman Çizelgesi ve 5 Kamera Önayarı:** `%0 → %100` kesintisiz **Gelişim Kaydırıcısı**, 4 aşama hızlı geçiş sekmesi (`1. Gençlik`, `2. Geçiş`, `3. Olgunluk`, `4. İleri Gelişim`), `0.5× / 1× / 2×` oynatma hızı, katman anahtarları (*Erozyon Okları*, *Akış Yönü*, *A–A' Kesit Hattı*, *Etiketler*) ve 5 kamera açısı (*3/4 Görünüm*, *Kuşbakışı*, *Menderes Gölü*, *Çarpak & Yığınak*, *Kesit Cephesi*).
- **Canlı 2B SVG `A–A'` Enine Kesit ve Telemetri:** Kaydırıcı hareket ettikçe anlık güncellenen ana kaya, kalınlaşan alüvyon dolgu, aktif akarsu ve Aşama 4 kopuk menderes gölü kesiti; yanında anlık **Kıvrımlılık Oranı**, **Vadi Tabanı Genişliği (m)**, **Yatak Eğimi (%)** ve **Baskın Süreç** göstergeleri.
- **Keşif Modu ve 4 Aşamalı Görev Modu (`localStorage`):**
  - *Keşif Modu:* 3B sahne üzerinde çakışmasız izdüşürülen 10 Türkçe yer şekli pinine tıklayarak bilimsel açıklamaları ve kesit bağlantılarını inceleyin.
  - *Görev Modu:* Her aşamada doğrudan **3B arazi yüzeyi üzerinde tıklama keşif görevi** (ışın taramasıyla gerçek zamanlı doğrulama, başarı/ipucu 3B halkası) ve ÖSYM/MEBİ düzeyinde 3 seçenekli kavrama sorusu ile `%0 → %100` rehberli ilerleme.
- **Klavye Kısayolları:** `Space` (Oynat/Duraklat), `← / →` (Gelişim kaydırma), `1–4` (Aşamalara geç), `R` (Kamerayı sıfırla), `H` (Aşındırma/Birikme vurgusu), `?` (Kısayol yardımı), `Esc` (Açılır kartı kapat).

---

## 6. Teslim Edilen Çıktı Envanteri

| Çıktı Dosyası | Biçim / Özellikler | Açıklama |
|---|---|---|
| `blender/akarsu_vadisi.blend` | Blender 5.3.1, paketli (`43.26 MB`) | Fotogerçekçi DEM arazi, 6 koleksiyon, 33 Shape Key, 3-kanallı `GN_DynamicMasks` ve 19 PBR materyal |
| `renders/stage_01_young_valley.png` | `1920×1080` PNG (`2.55 MB`, Frame 25) | Aşama 1 — Gençlik Evresi: V-Profilli Vadi, yan dere yarıntıları ve kayaç yüzlekleri |
| `renders/stage_02_lateral_erosion.png` | `1920×1080` PNG (`2.50 MB`, Frame 85) | Aşama 2 — Geçiş Evresi: Yana Aşındırma ve genişleyen vadi tabanı |
| `renders/stage_03_meanders.png` | `1920×1080` PNG (`2.49 MB`, Frame 150) | Aşama 3 — Olgunluk Evresi: Menderes, akarsu sekileri, çarpak ve yığınak barları |
| `renders/stage_04_floodplain.png` | `1920×1080` PNG (`2.45 MB`, Frame 220) | Aşama 4 — Taşkın Ovası, göç sırtları, alüvyon tıkaçları ve kopuk menderes gölü |
| `animation/akarsu_vadisi.mp4` | `1920×1080`, `24 FPS`, `240 kare` (`10.0 sn`), `H.264 / yuv420p` (`3.41 MB`) | Dört evreli kesintisiz jeomorfoloji eğitim animasyonu |
| `web/dist/` + `web/baslat.bat` | Yerel Three.js + Vite paketi (`sim_data.vdem` `13.52 MB`) | Etkileşimli 3B WebGL öğrenci simülasyonu, canlı `A–A'` SVG kesiti ve 4 aşamalı Görev Modu |
| `scripts/*.py` (`11` modül) | Python 3 / `bpy` / `numpy` | Tekrar çalıştırılabilir (`idempotent`) Blender üretim hattı ve WebGL veri aktarıcısı |
| `documentation/README.md` | Markdown | Bilimsel kapsam, idealize model sınırlılığı, matematiksel mimari, Blender ve WebGL rehberi |
