# Yamaç–Cephe–Yükselim Yağışı ve Föhn Rüzgârı 3B Tüneli (Blender & WebGL Laboratuvarı)

**2026 Türkiye Yüzyılı Maarif Modeli (TYMM) · 9. Sınıf Coğrafya · 3. Ünite · `COĞ.9.3.2`** öğrenme çıktısı doğrultusunda geliştirilmiş üç rejimli **Blender 5.3.1 (`bpy`)** bilimsel 3B sahne paketi ve internet bağlantısı gerektirmeden yerel çalışan **minimalist etkileşimli 3B WebGL (Three.js) rüzgâr tüneli laboratuvarıdır**.

---

## 1. Bilimsel Kapsam ve Termodinamik Çerçeve (`COĞ.9.3.2`)

Simülasyon, `24.0 × 14.0 BU` (`X ∈ [-12, +12], Y ∈ [-7, +7]`, blok tabanı `Z = -1.6 BU`, deniz seviyesi `Z = 0.0 BU`, düşey ölçek `1 BU = 800 m`) boyutlu su sızdırmaz bir 3B rüzgâr tüneli üzerinde üç temel yağış oluşum mekanizmasını ve **Föhn rüzgârı** termodinamiğini birebir fiziksel denklemlerle görselleştirir:

### 1.1 Adyabatik Termodinamik ve Föhn Fiziği (`config.evaluate_orographic_physics`)
Deniz yüzeyinden (`T_0`, `RH_0`) kıyı dağına doğru sürüklenen nemli hava kütlesi yükseldikçe genleşerek soğur:
- **Çiy Noktası Sıcaklığı:** $T_{\text{çiy}} = T_0 - \dfrac{100 - \text{RH}_0}{5}$
- **Yoğunlaşma Seviyesi (*Lifting Condensation Level*):** $z_{\text{LCL}} = \max\!\bigl(120,\; 125\,(T_0 - T_{\text{çiy}})\bigr)\text{ m}$
- **Kuru Adyabatik Soğuma (*DALR*, $z \le z_{\text{LCL}}$):** Yükselen doymamış hava her `100 m`'de **$-1,0\text{ °C}$** soğur; bağıl nem `%100`'e ulaşır.
- **Nemli Adyabatik Soğuma (*SALR*, $z > z_{\text{LCL}}$):** Yoğunlaşma başladığında açığa çıkan gizli ısı soğumayı yavaşlatır; bulut içinde sıcaklık her `100 m`'de **$-0,5\text{ °C}$** düşer. `T > 0 °C` katmanında **yağmur**, `T ≤ 0 °C` donma sınırı üzerinde **kar** oluşur.
- **Rüzgâr Altı Föhn Isınması (*DALR İniş*):** Nemini rüzgâr üstü yamaçta bırakan kuru hava dağ sırtını aşıp iç vadiye (`220 m`) inerken sıkışarak her `100 m`'de **$+1,0\text{ °C}$** ısınır!
  - *Standart `2400 m` Senaryosu (`T_0 = 16,0 °C`, `RH_0 = %85`):* `z_LCL = 375 m`, zirve sıcaklığı `+2,1 °C`, iç vadi sıcaklığı `+23,9 °C` (**`ΔT_föhn = +10,1 °C`**), vadi bağıl nemi `%24,0`, yamaç yağışı `32,4 mm/sa`, rüzgâr altı kar erimesi `%93,7`.

### 1.2 Üç Yağış Rejimi ve Türkiye'deki Dağılışı

| Rejim | Mekanizma ve Kritik Fiziksel Eşik | Türkiye'deki Başlıca Örnekler | Kanonik Blender Renderları |
|---|---|---|---|
| **1. Yamaç (Orografik) Yağışı & Föhn** | Nemli deniz havasının kıyı dağına çarpıp yükselmesi (`LCL`), rüzgâr üstünde bol yağış ve gür orman; rüzgâr altında sıcak-kuru **Föhn** (`+1,0 °C/100 m`), yağmur gölgesi ve hızlı kar erimesi | Doğu Karadeniz (Rize–Artvin, Kaçkarlar), Batı Karadeniz, Toroslar (Antalya–Mersin) | **F25** (`stage_01_yamac_yagisi.png`) & **F85** (`stage_02_fohn_ruzgari.png`) |
| **2. Cephe (Frontal) Yağışı** | Yoğun soğuk hava kütlesinin (`4 °C`) kama gibi ilerleyerek sıcak-nemli hava kütlesini (`22 °C`, `RH %82`) eğik cephe yüzeyi boyunca yukarı itmesi ve geniş bulut/yağış kuşağı (`16,6 mm/sa`) oluşturması | Orta kuşak geneli; Akdeniz, Ege, Marmara ve kış mevsiminde Türkiye genelindeki cephesel sistemler | **F150** (`stage_03_cephe_yagisi.png`) |
| **3. Yükselim (Konveksiyonel / Kırkikindi) Yağışı** | Güneşle şiddetli ısınan step ovasından (`34 °C`, `RH %74`) yükselen dikey termik akımların `~10,7 km` yüksekliğinde **Kümülonimbus (*Cb*) örs bulutu**, şimşek ve yoğun sağanak (`41,1 mm/sa`) üretmesi | İlkbahar–yaz öğleden sonraları İç Anadolu (Ankara–Konya) ve Doğu Anadolu (Erzurum–Kars) | **F220** (`stage_04_yukselim_yagisi.png`) |

> **Pedagojik ve Bilimsel Sınırlılık Notu (İdealize Model Uyarısı):**
> Bu simülasyon; kuru/nemli adyabatik sıcaklık değişim oranlarını (`1,0 °C` ve `0,5 °C / 100 m`), yoğunlaşma düzeyini (`LCL`) ve üç temel yağış mekanizmasını somutlaştırmak üzere kurgulanmış **idealize edilmiş bir öğretim tünelidir**. Gerçek atmosferde yağış şiddeti ve föhn etkisi; büyük ölçekli basınç merkezleri, rüzgâr kayması (*wind shear*), türbülanslı karışım, bulut mikrofiziği ve yerel topoğrafik engellere bağlı olarak farklılık gösterebilir.

---

## 2. Modüler Proje Yapısı

```text
YAGIS_FOHN_3D_TUNELI/
├── blender/
│   └── yagis_fohn_tuneli.blend          # Paketlenmiş 3 rejimli Blender 5.3.1 sahnesi
├── scripts/
│   ├── config.py                        # 24x14 BU rüzgâr tüneli DEM'i, DALR/SALR/Föhn/Cephe/Cb termodinamiği & 3B prob
│   ├── terrain_tunnel.py                # Su sızdırmaz Terrain_Orografik (F1-120) & Terrain_Ova (F121-240) blokları
│   ├── weather_systems.py               # Hacimsel bulutlar, yağmur/kar perdeleri, adyabatik oklar, cephe kaması, Cb örsü & 3B Prob
│   ├── profile_panels.py                # Üç geçişli 3B diyagram paneli (Orografik/Föhn, Cephe Kesiti, Konveksiyonel Yükselim)
│   ├── materials.py                     # Blender 5.3.1 gölge-geçirgen bulut/yağış/kama, animasyonlu kar erimesi & PBR materyaller
│   ├── camera_lighting.py               # 70mm Cam_Main, engelsiz ortografik Cam_Profile (3.8 BU), 3 noktalı gün ışığı stüdyosu
│   ├── educational_labels.py            # 16 Türkçe Unicode (segoeuib.ttf) 3B etiket, 4 aşama bandı & 3 geçişli panel başlığı
│   ├── export_web_data.py               # Canlı dağ yüksekliği morflamalı ikili WebGL verisi (sim_data.vdem) aktarıcısı
│   └── main.py                          # Koleksiyon temizliği, importlib.reload() orkestrasyonu, doğrulama ve kayıt
├── renders/
│   ├── stage_01_yamac_yagisi.png        # Aşama 1 kanonik render (F25, 1920x1080)
│   ├── stage_02_fohn_ruzgari.png        # Aşama 2 kanonik render (F85, 1920x1080)
│   ├── stage_03_cephe_yagisi.png        # Aşama 3 kanonik render (F150, 1920x1080)
│   └── stage_04_yukselim_yagisi.png     # Aşama 4 kanonik render (F220, 1920x1080)
├── web/
│   ├── baslat.bat                       # Windows tek tıkla yerel WebGL rüzgâr tüneli başlatıcı
│   ├── start_server.py                  # Sıfır bağımlılıklı yerel HTTP sunucusu (.vdem MIME destekli)
│   ├── package.json & vite.config.js    # Three.js + Vite bağımsız statik paket yapılandırması
│   ├── index.html                       # Minimalist müze HUD arayüzü (sıfır harici CDN)
│   ├── src/
│   │   ├── scene3d.js                   # 3 rejimli Three.js WebGL motoru, canlı 800-3200 m dağ morflama, sürüklenebilir 3B prob
│   │   ├── shaders.js                   # Dinamik kar erimeli orografik arazi, step ovası, deniz ve hacimsel bulut shader'ları
│   │   ├── meteo_engine3d.js            # 60 FPS yağmur/kar parçacıkları, adyabatik akım çizgileri, cephe kaması, Cb şimşek motoru
│   │   ├── diagrams_2d.js               # Canlı 2B SVG adyabatik kesit + hareketli dikey 3B Prob izleme çizgisi
│   │   ├── progression.js               # Keşif Modu, 4 aşamalı COĞ.9.3.2 Görev Modu (prob, canlı Föhn & Kırkikindi deneyleri)
│   │   ├── app.js                       # 3 rejim geçişi, kompakt alt deney kapsülü, sol ikon şeridi ve klavye kısayolları
│   │   └── styles.css                   # ≥ %83 açık 3B sahneli minimalist bilimsel enstrüman tasarımı
│   ├── data/
│   │   ├── sim_meta.json                # 3 rejim profilleri, kamera önayarları, pin konumları ve fizik katsayıları
│   │   └── sim_data.vdem                # 4-bayt hizalı ikili normalize dağ yüksekliği, step ovası ve biyom tamponu
│   └── dist/                            # Harici internet gerektirmeyen derlenmiş nihai statik web paketi
└── documentation/
    └── README.md                        # Bu bilimsel, pedagojik ve teknik dokümantasyon
```

Blender sahnesi beş koleksiyonla düzenlenmiştir: `COL_Terrain`, `COL_Weather`, `COL_Panels`, `COL_Labels` ve `COL_Studio`.

---

## 3. Blender 5.3.1 Yeniden Üretim Komutları (Windows PowerShell)

Blender 5.3.1 sahnesinde `'BLENDER_EEVEE'` (yumuşak gölgeler, raytracing, Fast GI), `AgX - Medium High Contrast`, Slotted Actions (`anim_utils.animdata_get_channelbag_for_assigned_slot`) ve Windows Unicode TTF (`segoeuib.ttf`) kullanılır.

1. **Üç Rejimli Sahneyi Sıfırdan Kur, `.blend` Kaydet ve 4 Kanonik `1920×1080` PNG Üret:**
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python "YAGIS_FOHN_3D_TUNELI\scripts\main.py"
```

2. **İkincil Ortografik Profil Kamerası (`Cam_Profile`):**
Blender arayüzünde `blender/yagis_fohn_tuneli.blend` dosyasını açtıktan sonra `COL_Studio` altındaki `Cam_Profile` kamerasını aktif kamera (`Ctrl + Numpad 0`) yaparak `F1–120` aralığında *Adyabatik Sıcaklık & Föhn Profili*, `F121–180` aralığında *Cephe Kesiti* ve `F181–240` aralığında *Konveksiyonel Yükselim Profili* panellerini engelsiz ortografik görünümle inceleyebilirsiniz.

---

## 4. Minimalist Etkileşimli 3B WebGL Rüzgâr Tüneli (`web/`)

### 4.1 Nasıl Başlatılır?
- **Windows Tek Tıkla Başlatma (Önerilen):** `YAGIS_FOHN_3D_TUNELI\web\baslat.bat` dosyasına çift tıklayın. Betik yerel HTTP sunucusunu (`start_server.py`) boş bir portta açar ve uygulamayı tarayıcıda başlatır (sıfır internet / sıfır CDN).
- **PowerShell / Terminal ile Başlatma:**
```powershell
cd "YAGIS_FOHN_3D_TUNELI\web"
python start_server.py
```
- **Veri Yenileme ve Geliştirici Derlemesi (İsteğe Bağlı):**
```powershell
python "YAGIS_FOHN_3D_TUNELI\scripts\export_web_data.py"
cd "YAGIS_FOHN_3D_TUNELI\web"
npm install
npm run build
```

> **Teknik Not (`.vdem` Uzantısı):** İkili arazi ve normalize dağ tamponu (`sim_data.vdem`), Windows/Chrome indirme yöneticisinin yerel `.bin` isteklerini kesmesini önlemek amacıyla özel `.vdem` (`application/octet-stream`) uzantısıyla sunulur.

### 4.2 Öğrenci Etkileşimleri ve Laboratuvar Araçları
- **Minimalist Müze Arayüzü (`≥ %83` Açık 3B Sahne):** Sabit sol yan panel olmadan `40 px` ikon şeridi (*Kamera*, *Katmanlar*, *Sıfırla*, *Etiket İsimleri `L`*, *Yardım*), tek bir katlanabilir sağ inceleme kartı (*Profil & Prob* | *Görevler `0/4`*) ve sahneyi kapatmayan `14 px` mücevher-nokta 3B yer şekli pinleri.
- **Canlı 60 FPS Fiziksel Rüzgâr Tüneli:**
  - *Mod 1 (Yamaç & Föhn):* **Dağ Yüksekliği (`800–3200 m`)** sürgüsüyle 3B dağ sırtı gerçek zamanlı yükselir/alçalır; **Deniz Sıcaklığı** ve **Nem (%)** değiştikçe bulut tabanı (`z_LCL`), yağmur/kar ayrımı, Föhn ısınması (`+ΔT`) ve rüzgâr altı kar erimesi anlık güncellenir.
  - *Mod 2 (Cephe):* **Soğuk Hava** ve **Sıcak Hava** sıcaklık farkı ile nem değiştikçe eğik soğuk kama, cephe bulut tabanı ve frontal yağış yoğunluğu değişir.
  - *Mod 3 (Yükselim / Kırkikindi):* **Zemin Sıcaklığı** ve **Nem** artırıldıkça termik yükselim okları kuvvetlenir, Kümülonimbus (*Cb*) örs bulutu yükselir, sağanak şiddetlenir ve şimşek parlamaları başlar.
- **Sürüklenebilir 3B Sıcaklık & Nem Probu:** 3B sahne üzerinde doğrudan sürüklenebilen (veya alt kapsülden kaydırılabilen) atmosfer sondası; bulunduğu yükseklikteki anlık sıcaklık (`°C`), bağıl nem (`%`), çiy noktası, bulut içi durumu ve yağış türünü hem 3B etiketinde hem de sağdaki 2B SVG profilindeki dikey imleçte canlı raporlar.
- **4 Aşamalı `COĞ.9.3.2` Görev Modu (`localStorage`):** Prob ile `LCL` bulut kuşağını (`Nem ≥ %98`) keşfetme, canlı `ΔT_föhn ≥ +6,0 °C` Föhn deneyi, 3B Cephe yüzeyi tespiti, canlı `≥ 25 mm/sa` Kırkikindi sağanağı oluşturma deneyi ve her aşamada 1 kavrama sorusu.

---

## 5. Teslim Edilen Çıktı Envanteri

| Çıktı Dosyası | Biçim / Özellikler | Açıklama |
|---|---|---|
| `blender/yagis_fohn_tuneli.blend` | Blender 5.3.1, paketli | Üç rejimli `24×14 BU` rüzgâr tüneli, 5 koleksiyon, bulut/yağış/Föhn/cephe/Cb sistemleri, 3B paneller ve 16 Türkçe etiket |
| `renders/stage_01_yamac_yagisi.png` | `1920×1080` PNG (Frame 25) | Aşama 1 — Yamaç (Orografik) yağışı, nemli yükselim, `LCL` bulut tabanı ve `-0,5 °C/100 m` soğuma |
| `renders/stage_02_fohn_ruzgari.png` | `1920×1080` PNG (Frame 85) | Aşama 2 — Föhn rüzgârı (`+1,0 °C/100 m`), eriyen kar örtüsü, yağmur gölgesi ve 3B sıcaklık/nem probu |
| `renders/stage_03_cephe_yagisi.png` | `1920×1080` PNG (Frame 150) | Aşama 3 — Soğuk hava kaması, yükselen sıcak nemli hava, eğik cephe bulutu ve frontal yağış |
| `renders/stage_04_yukselim_yagisi.png` | `1920×1080` PNG (Frame 220) | Aşama 4 — Isınan step zemini, dikey termik yükselim, Kümülonimbus (*Cb*) örsü ve kırkikindi sağanağı |
| `web/dist/` + `web/baslat.bat` | Yerel Three.js + Vite paketi (`sim_data.vdem`) | Minimalist etkileşimli 3B WebGL `COĞ.9.3.2` rüzgâr tüneli, canlı SVG profilleri, 3B prob ve 4 aşamalı Görev Modu |
| `scripts/*.py` (`9` modül) | Python 3 / `bpy` / `numpy` | Tekrar çalıştırılabilir (`idempotent`) Blender üretim hattı ve WebGL ikili veri aktarıcısı |
| `documentation/README.md` | Markdown | `COĞ.9.3.2` bilimsel kapsam, adyabatik denklemler, idealize model uyarısı, Blender ve WebGL rehberi |
