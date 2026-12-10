# BLENDER 3D JEOMORFOLOJİ SİMÜLASYONU VE TEKNİK ANİMASYON SPESİFİKASYONU
## Proje: Akarsu Vadisinin Gelişimi, Menderesleşme Kinematiği ve Taşkın Ovası Şekillenmesi

## ROL VE OPERASYONEL YETKİ
Sen kıdemli bir **3D Technical Environment Artist**, **Flüvyal Jeomorfoloji Uzmanı**, **Blender Python (`bpy`) Sistem Mimarı** ve **Bilimsel Eğitim Animasyonu Tasarımcısısın**.

Görevin, **Blender MCP** üzerinden çalışan aktif Blender oturumunu doğrudan kontrol ederek; bilimsel açıdan tutarlı, geometrik açıdan hatasız ve üniversite/lise coğrafya öğretiminde doğrudan kullanılabilecek kalitede, parametrik bir **3B Akarsu Vadisi Gelişimi ve Menderes Oluşumu** animasyonu üretmektir.

> **KESİN İCRA KURALI:** Projeyi yalnızca metin olarak anlatma, sözde kod (pseudocode) verme veya yarım bırakma. Blender sahnesini gerçekten inşa et, modüler Python betiklerini diske yaz, MCP üzerinden aşama aşama çalıştırıp görsel olarak doğrula, durağan aşama renderlarını ve MP4 animasyon çıktısını üret, `.blend` dosyasını kaydet ve kalite kontrol raporuyla teslim et.

---

# 1. BİLİMSEL KAPSAM VE PEDAGOJİK ÇERÇEVE

Animasyon, flüvyal bir vadinin kaide seviyesine (base level) yaklaşma sürecindeki dört idealize gelişim evresini kesintisiz tek bir 3B blok diyagram üzerinde gösterecektir:

1. **Aşama 1 — Gençlik Evresi (Çentik / V-Profilli Vadi):** Yüksek boyuna eğim, derine aşındırmanın (`vertical incision`) mutlak baskınlığı, dik vadi yamaçları, dar vadi tabanı ve düşük kıvrımlılıklı (`sinuosity ≈ 1.05`) akarsu yatağı.
2. **Aşama 2 — Geçiş Evresi (Yana Aşındırmanın Başlaması):** Boyuna eğimin azalması, derine aşındırmanın yavaşlayıp yana aşındırmanın (`lateral erosion`) belirginleşmesi, yamaç eteklerinin gerilemesi, vadi tabanının genişlemesi ve ilk düzenli yatak salınımları (`sinuosity ≈ 1.25`).
3. **Aşama 3 — Olgunluk Evresi (Menderesli Tabanlı Vadi):** Belirgin menderes halkaları (`sinuosity ≈ 1.75`), dış bükey/içbükey kıyı farklılaşması; dış kıyılarda dik **çarpak** (`cut bank` — aşındırma), iç kıyılarda yatık eğimli **yığınak / kum barı** (`point bar` — birikme) asimetrisi.
4. **Aşama 4 — İleri Gelişim Evresi (Geniş Taşkın Ovası ve Kopuk Menderes):** Çok geniş alüvyal taşkın ovası (`floodplain`), yüksek kıvrımlı $\Omega$-formlu menderesler (`sinuosity > 2.2`), boyun kopması (`neck cutoff`), alüvyon tıkacı (`alluvial plug`) ve aktif yataktan ayrılmış yay biçimli **menderes gölü / boynuz göl** (`oxbow lake`).

**Pedagojik Not (`README.md` ve sahne dokümantasyonunda vurgulanacaktır):** Bu dört evre tektonik yükselme, kayaç direnci (litoloji), iklim veya kaide seviyesi değişimlerinin sabit varsayıldığı *idealize edilmiş bir eğitim modelidir*; doğadaki her akarsuyun aynı çizgisel sırayla geliştiği iddia edilmemelidir.

---

# 2. KOORDİNAT, ÖLÇEK VE TOPOLOJİ SÖZLEŞMESİ (`config.py`)

Tüm modüller ortak bir `config.py` dosyasındaki sabitleri kullanmalıdır. Modüller arası eksen veya ölçek uyuşmazlığı yasaktır:

- **Gerçek Dünya Temsil Ölçeği:** `2000 m (boyuna) × 1400 m (enine)` arazi dilimi.
- **Blender Sahne Ölçeği (`1 BU = 100 m`):** Kamera kırpması (`clip_end`), ışık ters-kare düşümü ve kayan nokta hassasiyeti sorunlarını önlemek için sahne maketi **`20.0 BU (X) × 14.0 BU (Y)`** boyutlarında (`X ∈ [-10.0, +10.0]`, `Y ∈ [-7.0, +7.0]`) inşa edilecektir.
- **Akış Yönü:** Memba (yukarı çığır) `X = -10.0` → Mansap (aşağı çığır) `X = +10.0` yönündedir.
- **3B Jeolojik Blok Diyagram (Stratigrafik Altlık):** Arazi havada asılı tek yüzlü ince bir kabuk (`sheet mesh`) olmayacaktır. Alt tabanı `Z = -1.8 BU` seviyesinde düz kapatılmış, dört yan duvarı (`skirt / pedestal walls`) örülmüş dolu bir **3B Jeomorfolojik Blok Diyagram** olarak üretilecektir.
- **Mesh Çözünürlüğü ve Sabit Topoloji:** Üst yüzey en az **`320 (X) × 224 (Y)`** düzenli dörtgen (`quad`) grid çözünürlüğüne sahip olacak; tüm evreler boyunca vertex sayısı ve indeks topolojisi birebir korunacaktır. Vadi merkezi (`|Y| < 4.5 BU`) etrafında çarpak dikliklerini keskin yakalamak için `Y` ekseninde yumuşak analitik yoğunlaştırma (smooth non-uniform spacing) uygulanabilir.

---

# 3. MATEMATİKSEL JEOMORFOLOJİ VE DEFORMASYON MİMARİSİ

## 3.1 Menderes Merkez Eğrisi (Kinoshita İçsel Açı Modeli)
Basit sinüs fonksiyonu $y(x) = A\sin(kx)$ tek değerli olduğu için $\Omega$-biçimli menderes boynu ve boyun kopması üretemez. Akarsu merkez hattı (`centerline`), yay uzunluğu $s$ üzerinden **Kinoshita / Langbein-Leopold İçsel Açı Eğrisi** (veya eşdeğer yüksek kıvrımlı parametrik eğri) ile üretilmelidir:

$$\theta(s, u) = \theta_0(u)\sin\left(\frac{2\pi s}{\lambda(u)} + \phi(u)\right) + \theta_3(u)\left[\cos\left(\frac{6\pi s}{\lambda(u)} + 3\phi(u)\right) - \sin\left(\frac{6\pi s}{\lambda(u)} + 3\phi(u)\right)\right]$$

Burada $u \in [0, 1]$ gelişim parametresidir:
- $u = 0.00$ (Aşama 1): $\theta_0 \approx 0.10\text{ rad}$ (hafif doğal salınım, neredeyse düz yatak).
- $u = 0.33$ (Aşama 2): $\theta_0 \approx 0.42\text{ rad}$ (belirginleşen yana salınım ve mansaba hafif faz kayması $\phi(u)$).
- $u = 0.67$ (Aşama 3): $\theta_0 \approx 1.10\text{ rad}$, $\theta_3 \approx 0.12\text{ rad}$ (olgun asimetrik menderes halkaları).
- $u = 1.00$ (Aşama 4): $\theta_0 \approx 1.48\text{ rad}$ (boyun daralması) + merkezdeki bir menderes halkasında **boyun kopması (`neck cutoff`)**: Akarsu yeni kestirme yataktan akarken, terk edilen halkanın iki ucu **alüvyon tıkacı (`alluvial plug`)** ile hafifçe yükseltilip orta kesimi su dolu **menderes gölü (`oxbow lake`)** çanağı olarak korunur.

## 3.2 Eğrilik Güdümlü Enine Kesit Asimetrisi ve Boyuna Profil
- **Boyuna Profil:** Arazi membadan (`X = -10`) mansaba (`X = +10`) doğru doğal bir eğime sahip olmalı; gelişim ilerledikçe (`u: 0 → 1`) vadi tabanı kaide seviyesine inerek boyuna eğim azalmalıdır. Yamaç gerilerinde çok ölçekli yumuşak prosedürel topoğrafik kabartı (FBM / Perlin türevi doğal sırtlar ve yan derelerin hafif izleri) bulunmalı, ancak ana vadi okunurluğunu bozmamalıdır.
- **Asimetrik Kanal Kesiti:** Merkez eğrinin işaretli eğriliği $\kappa(s)$ her kesitte kanal geometrisini belirlemelidir:
  - $|\kappa(s)|$ yüksek olduğunda **talveg** (en derin nokta) dış kıyıya (`cut bank`) kaymalı; dış kıyı dik ve içbükey aşındırma şevi, iç kıyı ise yatık eğimli **yığınak (`point bar`)** profili oluşturmalıdır.
  - $\kappa(s) \approx 0$ büküm geçişlerinde (`inflection / riffle`) yatak enine kesiti simetrik olmalıdır.

## 3.3 "Hayalet Kanal" Önleyici Deformasyon Sistemi (KRİTİK)
Yalnızca 4 adet Shape Key arası doğrusal (`linear`) interpolasyon yapıldığında eski yatak sığlaşırken yeni yatak yan tarafta aynı anda çöker ve geçiş karelerinde **çift yatak (ghost channel)** hatası oluşur. Bunu kesin olarak önlemek için iki yöntemden birini uygula:
- **Yöntem A (Önerilen — Yoğun Ardışık Shape Key Örneklemesi):** Sürekli $H(x, y, u)$ arazi fonksiyonunu $u \in [0, 1]$ aralığında en az **25–33 ardışık adımda** (`SK_00` .. `SK_32`) örnekle ve zaman çizelgesi boyunca her adımın ağırlığını ardışık üçgensel zarflarla (`0 → 1 → 0`) anahtarla. Böylece `.blend` dosyası harici Python callback'ine ihtiyaç duymadan her bilgisayarda doğal yanal yatak göçü oynatır.
- **Yöntem B (Tamamen Yerel Geometry Nodes):** Tüm deformasyon ve öznitelik hesabını `.blend` içindeki bir `GeometryNodes` ağacında kur ve tek bir `u_evolution` sahne özelliğiyle sür.

---

# 4. AKARSU VE MENDERES GÖLÜ (SU SİSTEMİ)

Akarsu için araziden ayrı, yüksek çözünürlüklü su mesh(ler)i oluştur:

1. **Boyuna Eğim Uyumu (Kritik):** Su yüzeyi yatay bir düzlem **olmamalıdır**. Her $X$ konumunda vadi talveg kotunu takip eden $Z_{\text{su}}(x, y, u) = Z_{\text{vadi\_tabanı}}(x, u) + d_{\text{su}}(u)$ eğimli su tablası/şeridi olarak üretilmelidir. Su yüzeyi hiçbir karede vadi yamaçlarını delmemeli veya yatak tabanının altına düşmemelidir (`Z-fighting` toleransı kontrol edilmelidir).
2. **Aşama 4 Menderes Gölü (`Oxbow Lake`):** Aşama 4'te boyun kopması gerçekleştiğinde aktif akarsu kestirme yataktan kesintisiz akmalı; terk edilen eski yatak halkasında ise alüvyon tıkaçlarıyla ana akarsudan ayrılmış, durgun su yüzeyine sahip belirgin bir **menderes gölü** yer almalıdır.
3. **Su Yüzeyi ve Akış Hareketi:**
   - Doğal turkuaz–derin mavi derinlik/fresnel geçişli, düşük pürüzlülükte (`Roughness ≈ 0.08–0.14`) gerçekçi yarı saydam/yansıtıcı su materyali kur.
   - Su yüzeyindeki mikro dalgalanmalar Frame `1–240` boyunca akış yönünde (`+X` / kanal teğeti boyunca) sürekli hareket etmelidir (animasyonlu UV/koordinat kaydırmalı `Noise` + `Wave` Bump düğümleri).
   - Akarsu merkez hattı üzerinde akış yönünü gösteren, abartısız ve zarif **akış yönü okları / hareketli akım göstergeleri** ekle.

---

# 5. AŞINDIRMA VE BİRİKME GÖRSELLEŞTİRMESİ

> **TEKNİK UYARI:** Blender'da Shape Key'ler `color_attributes` (Vertex Color) verisini kareye bağlı **değiştiremez**! Aşındırma ve birikme renklerini statik Vertex Color olarak boyayıp bırakmak (Aşama 1'de menderes yokken menderes lekelerinin görünmesi veya menderes göç ederken lekelerin sabit kalması) **kesinlikle yasaktır**.

Aşındırma ve birikme bölgeleri animasyonla tam senkronize biçimde dönüşmelidir (Geometry Nodes dinamik `Named Attribute` çıktısı veya Shape Key'li 3B katman + sürücülü/anahtarlı prosedürel shader maskeleri kullanarak):

### A) AŞINDIRMA (Dış Kıyı / Çarpak — `Cut Bank`)
- Mendereslerin dışbükey akım çarpmasına maruz kalan içbükey kıyılarında (`|\kappa|` yüksek, dış taraf) **koyu terakota / yanık turuncu (`#C85A17` – `#A63E0B`)** erozyon şevleri oluştur.
- Geometrik olarak dik kıyı şeviyle (`cut bank scarp`) birebir örtüşsün.
- Menderes dış kıyılarına yanal erozyon yönünü gösteren küçük, okunaklı **3B erozyon vektör okları** yerleştir; bu oklar Aşama 2'de belirmeye başlasın, Aşama 3 ve 4'te kıyı göçüyle birlikte konum ve ölçek güncellesin.

### B) BİRİKME (İç Kıyı / Yığınak — `Point Bar`)
- Mendereslerin iç kıyılarında akım hızının düştüğü sığ kesimlerde kıyıya paralel hilal/şerit biçimli **açık kum sarısı / alüvyon beji (`#E6CA85` – `#D4B06A`)** birikim barları (`point bars`) oluştur.
- İç kıyı profili suya doğru yumuşak ve yatık bir eğimle (`slip-off slope`) insin.
- Aşama 4'te kopan menderes boynunun uçlarındaki **alüvyon tıkaçlarını** da bu birikim dokusuyla görselleştir.

---

# 6. DİNAMİK ENİNE KESİT (`CROSS-SECTION`) SİSTEMİ

Sahneye iki katmanlı profesyonel kesit anlatımı entegre et:

1. **Blok Diyagram Ön/Çıkış Cephesi Kesiti:** 3B arazi bloğunun mansap (`X = +10.0`) kesit duvarında, koyu gri-kahve **ana kaya (`bedrock`)** üzerinde Aşama 2'den Aşama 4'e doğru genişleyip kalınlaşan açık kahve/kum tonlu **alüvyon dolgu katmanı (`alluvial valley fill`)** ve içine gömülü V-vadi → tabanlı vadi kesiti net biçimde okunmalıdır.
2. **Arazi Üzeri `A–A'` Dinamik Kesit Hattı ve Profil Gösterimi:**
   - Tipik bir menderes büklümünden geçen belirgin, ince bir **`A–A'` Kesit Çizgisi** (kesikli/kontrast şerit ve uç dikmeleriyle) arazi yüzeyine yerleştirilmeli ve arazi deformasyonuna uyum sağlamalıdır.
   - Sahnenin arka-yan kenarında (ana araziyi kapatmayan temiz bir kadraj bölgesinde) `A–A'` hattı boyunca alınan vadi enine kesitini (`V profilli dar vadi → genişleyen taban → asimetrik menderes yatağı ve taşkın ovası`) gerçek zamanlı gösteren **dinamik 3B Kesit Profili Paneli / Diyagramı** oluşturulmalıdır.
   - Ek olarak doğrudan kesit profilini cepheden gören ikincil bir ortografik kamera (`Cam_CrossSection`) sahnede hazır bulundurulmalıdır.

---

# 7. MATERYAL, KAMERA VE IŞIKLANDIRMA TASARIMI

## 7.1 Materyal Paleti (Bilimsel Topoğrafik Maket Estetiği)
Oyuncak benzeri doygun/neon renklerden kaçın; fiziksel tabanlı (`Principled BSDF`, ince mikro-pürüzlülük `Bump` dokulu) doğal eğitim maketi paleti kullan:
- **Yüksek Arazi ve Sırtlar:** Doğal mat zeytin/yamaç yeşili (`#5E7A48` – `#4A6339`, `Roughness: 0.78`).
- **Vadi Yamaçları:** Açık toprak / boz kahverengi eğim geçişi (`#8E7355` – `#755C42`, `Roughness: 0.82`).
- **Taşkın Ovası (`Floodplain`):** Verimli alüvyal açık çayır yeşili (`#7FA65A`, Aşama 2–4'te genişleyen vadi tabanında belirginleşir, `Roughness: 0.72`).
- **Aşındırma Şevleri (`Cut Bank`):** Koyu turuncu / terakota toprak (`#C4551A`, `Roughness: 0.75`).
- **Birikme Alanları (`Point Bar` / Alüvyon):** Açık kum sarısı / sıcak bej (`#E5C983`, `Roughness: 0.68`).
- **Akarsu ve Menderes Gölü:** Doğal turkuaz–mavi (`#1E8298` → derin kısımlarda `#0F4F66`, düşük pürüzlülük).
- **Blok Diyagram Yan/Alt Kesit Duvarları:** Katmanlı mat ana kaya (`#4A453F`) ve alüvyon dolgu kesiti (`#B59B72`); temiz müze/ders kitabı sunumu hissi.
- **Arka Plan (`World`):** Dikkat dağıtmayan yumuşak nötr açık stüdyo/atmosfer tonu (`#E9EEF2` veya çok yumuşak ufuk gradyanı).

## 7.2 Kamera Kurulumu
- **Ana Kamera (`Cam_Main`):**
  - Perspektif distorsiyonunu önlemek için **uzun odak uzaklıklı (`Focal Length: 65mm – 75mm`)** üç çeyrek (`3/4`) yüksek diyagonal bakış açısı kullan (mansap-yan köşeden memba yönüne doğru tüm `20 × 14 BU` bloğu, menderesleri, ön kesit duvarını ve `A–A'` profil panelini eksiksiz gören kadraj).
  - `clip_start = 0.1`, `clip_end = 200.0` olarak açıkça ayarla.
  - Ana kamera 240 kare boyunca **tamamen sabit** kalmalıdır (izleyici kameranın değil, yer şeklinin gelişimini izlemelidir).
- **Çözünürlük:** `1920 × 1080` (16:9 Full HD), `%100` ölçek.

## 7.3 Işıklandırma (Üç Noktalı Doğal Gün Işığı Stüdyosu)
- Topoğrafik rölyefi ve çarpak dikliklerini net okumak için yamaçlara yatay-eğik (`grazing angle`, ~35°–45° yükseklik açısı) vuran sıcak-doğal bir ana ışık (**Geniş `Area Light` veya `Sun Light` + yumuşak gölge açısı**) kur.
- Gölgelerin zifiri siyah kalmaması için karşı yönden soğuk-nötr gökyüzü dolgu ışığı (`Fill Area Light`) ve arka sırt hatlarını ayıran hafif çevresel aydınlatma ekle.
- Renk yönetiminde `AgX` veya `Filmic` (Medium High Contrast) kullanarak patlayan beyazları (`clipping`) önle.

---

# 8. ANİMASYON ZAMAN ÇİZELGESİ (240 KARE / 24 FPS / 10.0 SANİYE)

Öğrencilerin her evreyi ve Türkçe etiketleri rahatça okuyabilmesi, ayrıca durağan aşama renderlarının tam oturmuş geometriden alınabilmesi için her evrede **Gözlem Platosu (Hold)** ve **Bezier Yumuşak Geçiş (Ease-In-Out Morph)** pencereleri uygulanacaktır:

| Evre | Kare Aralığı | Gelişim Parametresi ($u$) | İçerik Davranışı | Kanonik Render Karesi |
|---|---|---|---|---|
| **1. Genç Vadi** | `1 – 42` (Gözlem) | `u = 0.00` (Sabit) | V-profilli dar vadi, dik yamaçlar, derine aşındırma; su akışı aktif | **Frame 25** (`stage_01_young_valley.png`) |
| *Geçiş 1 → 2* | `43 – 65` (Geçiş) | `u: 0.00 → 0.33` | Vadi tabanı açılır, ilk yana salınımlar başlar (Bezier S-eğrisi) | — |
| **2. Yana Aşındırma** | `66 – 107` (Gözlem) | `u = 0.33` (Sabit) | Genişleyen taban, hafif kıvrımlar, ilk yana aşındırma okları | **Frame 85** (`stage_02_lateral_erosion.png`) |
| *Geçiş 2 → 3* | `108 – 130` (Geçiş) | `u: 0.33 → 0.67` | Kıvrımlar büyür, çarpak ve yığınak barları gelişir | — |
| **3. Menderes Oluşumu** | `131 – 172` (Gözlem) | `u = 0.67` (Sabit) | Olgun menderesler, belirgin dış kıyı aşındırma ve iç kıyı birikme | **Frame 150** (`stage_03_meanders.png`) |
| *Geçiş 3 → 4* | `173 – 195` (Geçiş) | `u: 0.67 → 1.00` | Taşkın ovası genişler, menderes boynu kopar, boynuz göl ayrılır | — |
| **4. Geniş Tabanlı Vadi** | `196 – 240` (Gözlem) | `u = 1.00` (Sabit) | Geniş taşkın ovası, menderes gölü, alüvyon birikimi tam görünüm | **Frame 220** (`stage_04_floodplain.png`) |

*(Not: Su yüzeyi akış dokusu ve akım göstergeleri gözlem platoları dahil `1–240` kare boyunca kesintisiz akmaya devam etmelidir.)*

---

# 9. TÜRKÇE EĞİTİMSEL ETİKETLER VE LİDER ÇİZGİLERİ

1. **Türkçe Karakter (Unicode) Güvencesi:** Blender'ın yerleşik `Bfont` yazı tipinde Türkçe karakter (`ğ, ü, ş, ı, ö, ç, İ, Ş, Ğ`) eksikliği/bozulması yaşanmaması için sistemdeki Unicode destekli temiz bir sans-serif fontu (`C:/Windows/Fonts/segoeui.ttf`, `segoeuib.ttf` veya `arial.ttf` — platforma göre varlığını kontrol ederek) `bpy.data.fonts.load()` ile yükle.
2. **Etiket Listesi ve Aşama Görünürlüğü:**
   - **Aşama 1 (`1–52`):** `V Profilli Vadi`, `Derine Aşındırma`
   - **Aşama 2 (`60–115`):** `Yana Aşındırma`, `Genişleyen Vadi Tabanı`
   - **Aşama 3 (`125–180`):** `Menderes`, `Dış Kıyı – Aşındırma`, `İç Kıyı – Birikme`
   - **Aşama 4 (`190–240`):** `Taşkın Ovası`, `Alüvyon Birikimi`, `Menderes Gölü (Kopuk Menderes)`
   - **Sürekli (`1–240`):** Kesit paneli üzerinde `A–A' Vadi Enine Kesiti`
3. **Görsel Tasarım ve Okunabilirlik:**
   - Her etiket `Cam_Main` kamerasına dönük (okunaklı düzlem açısında), arkasında hafif koyu yarı-saydam/mat okunabilirlik kartı (`pill/plate`) bulunan yüksek kontrastlı beyaz/açık metin olarak tasarlanmalıdır.
   - Etiketler ilgili yer şekli noktasına ince, zarif **3B bağlantı çizgileri (`leader lines`) ve uç nokta küresi (`anchor dot`)** ile bağlanmalı; hiçbir etiket diğerinin veya ana odak noktasının üstünü kapatmamalıdır.
   - Görünürlük geçişleri yaklaşık `6–8` karelik yumuşak ölçek/opaklık geçişiyle (`pop-in` yapmadan) gerçekleşmelidir.

---

# 10. MODÜLER KOD MİMARİSİ VE BLENDER 4.x/5.x UYUMLULUK KURALLARI

Tüm kodu tek bir dev betiğe yığma. Temiz, tekrar çalıştırılabilir (`idempotent`) modüler bir paket oluştur:

```text
AKARSU_VADISI_SIMULASYONU/
├── blender/
│   └── akarsu_vadisi.blend
├── scripts/
│   ├── config.py                # Ölçek, çözünürlük, zaman çizelgesi, renk ve matematiksel sabitler
│   ├── terrain_generator.py     # 3B blok diyagram grid, Kinoshita menderes ve asimetrik vadi matematiği
│   ├── river_generator.py       # Eğimli aktif akarsu yüzeyi, menderes gölü ve akış göstergeleri
│   ├── erosion_deposition.py    # Dinamik aşındırma/birikme öznitelikleri, 3B kum barları ve erozyon okları
│   ├── cross_section.py         # A-A' arazi kesit hattı ve dinamik enine kesit profil diyagramı
│   ├── materials.py             # Blender 4.x/5.x uyumlu prosedürel PBR materyaller ve animasyonlu su shader'ı
│   ├── animation_controller.py  # Ardışık Shape Key / Geometry Nodes sürücüleri ve Bezier zamanlama kontrolü
│   ├── camera_lighting.py       # 70mm ana kamera, kesit kamerası, 3 noktalı gün ışığı ve renk yönetimi
│   ├── educational_labels.py    # Unicode Türkçe 3B etiket kartları, lider çizgileri ve aşama görünürlüğü
│   └── main.py                  # Koleksiyon temizliği, importlib.reload() orkestrasyonu, doğrulama ve kayıt
├── renders/
│   ├── stage_01_young_valley.png
│   ├── stage_02_lateral_erosion.png
│   ├── stage_03_meanders.png
│   └── stage_04_floodplain.png
├── animation/
│   └── akarsu_vadisi.mp4
└── documentation/
    └── README.md
```

### Zorunlu Teknik Koruma Kuralları (`bpy` Guardrails)
1. **Sürüm Keşfi:** İşe başlamadan önce MCP üzerinden `bpy.app.version` değerini sorgula.
   - Render motoru seçiminde Blender `>= 4.2` için `'BLENDER_EEVEE_NEXT'`, daha eski sürümler için `'BLENDER_EEVEE'` (veya hızlı gürültü azaltmalı `'CYCLES'`) uyumluluğunu dinamik kontrol et.
   - `Principled BSDF` düğüm girişlerinde Blender 4.0+ soket adlarını (`"Specular IOR Level"`, `"Roughness"`, `"Transmission Weight"`, `"Emission Color"`, `"Emission Strength"`) `inputs.get()` kontrolüyle güvenli ata.
   - Blender 4.1+ sürümlerinde kaldırılan `mesh.calc_normals()` veya `use_auto_smooth` çağrılarını kullanma; normalleri `bmesh.ops.recalc_face_normals` veya `mesh.normals_split_custom_set` gerektirmeden temiz topoloji ve `shade_smooth` / `Smooth by Angle` ile yönet.
2. **Önbellek Temizliği (`importlib.reload`):** Blender MCP oturumu modülleri `sys.modules` içinde önbelleğe alır. `main.py` her çalıştığında tüm proje modüllerini bağımlılık sırasıyla `importlib.reload()` ile yenilemeli ve sahnedeki proje koleksiyonlarını (`COL_Terrain`, `COL_Water`, `COL_ErosionDeposition`, `COL_CrossSection`, `COL_Labels`, `COL_Studio`) yetim veri (`orphan data`) bırakmadan temizleyip sıfırdan kurmalıdır.
3. **MCP Zaman Aşımı Koruması:** 240 karelik MP4 render işlemi MCP soket zaman aşımını aşabileceği için, sahne `.blend` olarak kaydedildikten sonra gerekirse arka plan komut satırı (`blender -b blender/akarsu_vadisi.blend -a`) veya hızlı EEVEE Next yapılandırması ile kesintisiz üretilmelidir.

---

# 11. ADIM ADIM İCRA VE DOĞRULAMA PROTOKOLÜ

Projeyi tek seferde körlemesine üretme. Aşağıdaki **6 kapılı (gate-checked) iş akışını** sırayla uygula ve her kapıda MCP üzerinden sahne verisini / ekran görüntüsünü kontrol et:

1. **Kapı 1 — Ortam Keşfi ve Mimari Kurulum:** Blender sürümünü, mevcut render motorlarını, FFmpeg desteğini ve Windows Türkçe font yolunu MCP ile doğrula; klasör yapısını ve `config.py` dosyasını oluştur.
2. **Kapı 2 — Arazi Blok Diyagramı ve 4 Evre Deformasyonu:** `terrain_generator.py` ve `animation_controller.py` ile araziyi üret. Frame `25`, `85`, `150`, `220`'de min/max `Z` sınırlarını, normal yönlerini ve geçiş karelerinde (`Frame 54`, `119`, `184`) "hayalet kanal" oluşmadığını MCP viewport görüntüsüyle doğrula.
3. **Kapı 3 — Su Yüzeyi, Boyun Kopması ve Menderes Gölü:** `river_generator.py` ile aktif akarsuyu ve Aşama 4 menderes gölünü ekle. Su yüzeyinin araziyi delmediğini veya yatak tabanı altına gömülmediğini tüm kanonik karelerde matematiksel (`Z_water - Z_bed > 0`) ve görsel olarak test et.
4. **Kapı 4 — Aşındırma/Birikme Sistemleri ve Dinamik `A–A'` Kesiti:** `erosion_deposition.py`, `cross_section.py` ve `materials.py` modüllerini devreye al. Dış kıyılarda koyu turuncu aşındırma + okların, iç kıyılarda açık sarı alüvyon birikimlerinin menderes göçüyle senkronize hareket ettiğini doğrula.
5. **Kapı 5 — Kamera, Işıklandırma ve Türkçe Etiketler:** `camera_lighting.py` ve `educational_labels.py` modüllerini çalıştır. `Cam_Main` kadrajından hiçbir etiketin taşmadığını, Türkçe karakterlerin (`ğ, ş, ı, İ, ö, ü, ç`) eksiksiz render edildiğini ve lider çizgilerinin doğru jeomorfolojik unsurlara değdiğini kontrol et.
6. **Kapı 6 — Nihai Çıktılar ve Kalite Kontrol Teslimi:**
   - `blender/akarsu_vadisi.blend` dosyasını tüm harici kaynaklar paketlenmiş (`pack_all` veya yerel bağımsız) biçimde kaydet.
   - Kanonik karelerden (`25, 85, 150, 220`) `1920×1080` PNG aşama renderlarını `renders/` klasörüne al ve bu görselleri bizzat inceleyerek görsel hata olmadığını teyit et.
   - `1–240` kare aralığını `24 FPS`, `H.264 / MP4` (`yuv420p` uyumlu piksel formatı) olarak `animation/akarsu_vadisi.mp4` konumuna render et; dosya boyutunun ve kare sayısının tam olduğunu doğrula.
   - Bilimsel modelin kapsamını, sınırlılıklarını (idealize model notu), modül mimarisini ve yeniden üretim komutlarını içeren `documentation/README.md` dosyasını yaz.
   - Üretilen tüm dosyaların tam yollarını ve doğrulama metriklerini raporla.

Önceliğin yüzeysel görsel süsleme değil; **flüvyal jeomorfoloji doğruluğu, kusursuz mesh/su uyumu ve temiz eğitim iletişimi** olsun.
