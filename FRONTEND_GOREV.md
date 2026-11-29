# PatiPortal – Frontend Görev Tanımı (Claude Code için) · v2

Bu dosya projenin frontend bağlamıdır. Her oturumda baştan sona oku. Hangi fazı yapacağını sana ayrıca söyleyeceğim. Bir fazı bitirince dur, yaptıklarını özetle ve onayımı bekle.

---

## 1. Proje hakkında

PatiPortal, hayvan barınakları ve veteriner klinikleri için geliştirilen bir sahiplendirme ve takip portalıdır (Selçuk Üniversitesi, Topluma Hizmet Uygulamaları dersi projesi). Sistemde birden fazla **kurum** (barınak veya klinik) vardır.

Kullanıcı grupları:

| Grup | Ne yapar |
|---|---|
| **Ziyaretçi** (giriş yapmamış) | Hayvanları, kurumları ve acil ihtiyaçları görür. |
| **Kullanıcı** (kayıtlı) | Sahiplenme başvurusu yapar, başvurusu onaylanınca teslim alma randevusu alır, sahiplendiği hayvanları ve aşı karnelerini hesabında görür, acil ihtiyaçlara destek sözü verir. |
| **Kurum görevlisi** | Bağlı olduğu kurumda hayvan ekler, aşı girer, ihtiyaç yayınlar, destek sözlerini takip eder, başvuruları değerlendirir, randevuda hayvanı teslim eder. Telefondan çalışır. |
| **Kurum yöneticisi** | Görevlinin yapabildiği her şey + kurumun görevlilerini ve teslim alma saatlerini yönetir. |
| **Sistem yöneticisi** | Kurumları, kullanıcıları, hayvan türlerini, aşı türlerini ve aşı gerekliliklerini yönetir, işlem kayıtlarını görür. |

Bir kişi birden fazla kurumda görevli olabilir. Görevli panelinde **aktif kurum** seçilir ve tüm panel işlemleri o kurum için yapılır.

Ekip 4 kişidir. **Sen sadece frontend'i yapıyorsun.** Backend (Flask REST API) ve veritabanı başka ekip üyeleri tarafından paralel olarak geliştiriliyor. Backend hazır olana kadar mock verilerle çalışacaksın.

---

## 2. Kesin kurallar

1. **Sadece şu klasörlere yaz:** `static/`, `pages/`, `mock/`. `app/`, `tests/`, `migrations/`, `API.md`, `CLAUDE.md` dosyalarına **dokunma**. Backend'de bir sorun görürsen düzeltme, bana rapor et.
2. **Framework ve derleme adımı yok.** Düz HTML, CSS ve JavaScript (ES modülleri, `<script type="module">`). React, Vue, Bootstrap, Tailwind, jQuery, npm paketi kullanma. Tek dış kaynak Google Fonts.
3. **API sözleşmesine uy.** Repoda `API.md` varsa endpoint'ler, alan adları ve parametreler için tek kaynak odur. Yoksa veya eksikse bu dosyanın 6. bölümünü kullan. Listede olmayan bir endpoint uydurma, gerekiyorsa sor.
4. **Güvenlik:** Kullanıcıdan veya API'den gelen hiçbir metni `innerHTML` ile sayfaya basma. `textContent` ya da `dom.js`'teki güvenli eleman oluşturucu kullanılır. URL parametreleri doğrulanır. Arayüzde bir butonu gizlemek yetki kontrolü değildir, asıl kontrol backend'dedir, ama yetkisi olmayan kullanıcıya o butonları gösterme.
5. **Arayüz dili Türkçe.** Yorumlar Türkçe. Değişken ve fonksiyon adlarında dosya genelinde tutarlı ol.
6. **Mobil öncelikli** yaz: önce 375px, sonra 768px ve 1024px kırılımları. Görevli paneli neredeyse tamamen telefondan kullanılacak.
7. **Türetilen bilgiyi frontend hesaplar:** Yaş doğum tarihinden, aşının "güncel / yaklaşıyor / gecikmiş" durumu tarihlerden, ihtiyacın karşılanma oranı destek sözlerinin toplamından hesaplanır. API bunları hazır gönderirse onu kullan, göndermezse hesapla.
8. Emin olmadığın bir konuda varsayım yapma, sor. Küçük kararları kendin ver ve fazın sonundaki özette belirt.

---

## 3. Tasarım sistemi

Referans görseller `docs/tasarim/` klasöründe: `anasayfa.png`, `hayvanlar.png`, `hayvan-detay.png`, `panel-ana.png`, `hizli-ekle.png`, `basvurular.png`. Bu ekranları mümkün olduğunca birebir uygula. Görseli olmayan ekranları aynı tarzda tasarla.

### Renkler (CSS değişkeni olarak tanımla)
| Kullanım | Değer |
|---|---|
| Ana renk / hover | `#1F5F5B` / `#174744` |
| Sayfa zemini | `#FBF8F4` |
| Kart arka planı | `#FFFFFF` |
| Metin / ikincil metin | `#1E2523` / `#4F5856` |
| Çizgi / form kenarlığı | `#E7E1D8` / `#D9D1C5` |
| Acil (metin / zemin) | `#B42318` / `#FDE2DF` |
| Uyarı (metin / zemin) | `#8A4B0F` / `#FCE9D2` |
| Başarı (metin / zemin) | `#17603F` / `#DCEFE6` |
| Bilgi (metin / zemin) | `#24507A` / `#E6EEF6` |

### Tipografi
- Başlıklar: **Nunito** 800. Gövde metni: **Inter** 400/500/600.
- Google Fonts'tan `display=swap` ile yükle. Türkçe karakterleri test et (ı, İ, ş, ğ, ü, ö, ç).

### Ölçüler
- Köşe yuvarlaklığı: kart 18px, buton ve input 12px, rozet 999px
- İçerik genişliği en fazla 1200px, kenar boşluğu 24px (mobilde 16px)
- Dokunma alanları en az 44×44px
- İkonlar: satır içi SVG, çizgi stili (stroke), 1.8 kalınlık. Emoji kullanma.
- Logo: pati ikonu + "PatiPortal" yazısı (Nunito 800, ana renk)

### Bileşenler (`static/css/style.css` içinde)
`.btn` (`.btn-ana`, `.btn-cerceve`, `.btn-tehlike`, `.btn-blok`), `.kart`, `.hayvan-karti`, `.kurum-karti`, `.ihtiyac-karti`, `.rozet` (`-basari`, `-uyari`, `-acil`, `-bilgi`, `-notr`), `.form-alan` (label + input + yardım metni + hata mesajı), `.secim-grubu` (yan yana seçim butonları), `.ilerleme`, `.toast`, `.iskelet` (yükleniyor animasyonu), `.bos-durum`, `.modal`, `.cekmece` (mobilde alttan açılan panel), `.sekme`, `.tablo` (mobilde karta dönüşen), `.saat-secici` (randevu saatleri ızgarası), `.zaman-cizelgesi` (başvuru → randevu → teslim adımları), `.konteyner`.

---

## 4. Klasör yapısı

```
static/
  css/style.css
  img/                      → logo.svg, fotograf-yok.svg, kurum-yok.svg, favicon
  js/
    api.js                  → tüm backend çağrıları (MOCK desteğiyle)
    auth.js                 → oturum, rol ve kurum yetkisi kontrolü
    kurum.js                → paneldeki aktif kurum seçimi
    ui.js                   → toast, yükleniyor, hata, boş durum, form hataları, modal, biçimlendirme
    dom.js                  → güvenli eleman oluşturucu: el('div', {class: 'kart'}, [çocuklar])
    layout.js               → üst menü, alt bilgi, panel alt menüsü, yönetim menüsü
    sayfalar/*.js           → her sayfanın kendi kodu
pages/
  index.html, hayvanlar.html, hayvan.html, kurumlar.html, kurum.html,
  ihtiyaclar.html, basvuru.html, randevu-al.html, hesabim.html,
  giris.html, kayit.html, kvkk.html
  panel/                    → kurum görevlisi ve kurum yöneticisi
    index.html, hayvan-ekle.html, hayvanlar.html, hayvan-duzenle.html,
    asi.html, ihtiyaclar.html, basvurular.html, randevular.html,
    sahiplendirmeler.html, teslim-saatleri.html, gorevliler.html
  yonetim/                  → sistem yöneticisi
    index.html, kurumlar.html, kullanicilar.html, hayvan-turleri.html,
    asi-turleri.html, islem-kayitlari.html
mock/
  *.json
```

Her HTML sayfası ince olsun: `<head>`, `<div id="ust-menu">`, sayfanın iskelet alanları, `<div id="alt-bilgi">` ve kendi `sayfalar/x.js` modülü.

---

## 5. Veritabanı tabloları (bilgi amaçlı)

Frontend'in göstereceği veriler bu 16 tablodan gelir:

1. **Kullanıcılar** – kayıtlı kişiler. `rol`: `sistem_yoneticisi` veya `kullanici`
2. **Kurumlar** – barınak ve klinikler: ad, `tur` (`barinak` / `klinik`), adres, il, ilçe, telefon, e-posta
3. **Kurum Görevlileri** – kullanıcı ↔ kurum bağlantısı. `yetki`: `yonetici` veya `gorevli`
4. **Hayvan Türleri** – kedi, köpek, kuş… (sabit liste değil, yönetimden eklenir)
5. **Hayvanlar** – ad, tür, cins, **doğum tarihi** (+ tahmini mi), cinsiyet, sağlık durumu, kısırlaştırıldı mı, kurum, durum
6. **Hayvan Fotoğrafları** – birden çok fotoğraf, biri kapak
7. **Aşı Türleri** – ad, açıklama
8. **Aşı Gereklilikleri** – hangi hayvan türüne hangi aşının gerektiği ve tekrar aralığı (gün)
9. **Hayvan Aşıları** – yapılma tarihi, sonraki doz tarihi, uygulayan klinik, belge (PDF/fotoğraf), not
10. **Acil İhtiyaçlar** – kurum, tür, başlık, açıklama, gereken miktar, birim, aciliyet, durum
11. **Destek Talepleri** – kullanıcının verdiği destek sözü: miktar, not, durum
12. **Sahiplendirme Başvuruları** – başvuru cevapları ve durumu
13. **Teslim Alma Saatleri** – kurumun belirlediği tarih, saat ve kapasite
14. **Teslim Alma Randevuları** – onaylanmış başvuru için seçilen saat
15. **Sahiplendirme Kayıtları** – teslim tarihi ve teslim eden görevli
16. **İşlem Kayıtları** – kim, ne zaman, hangi işlemi yaptı

### Sahiplendirme süreci (frontend'in tamamı bu akışa göre kurulur)
```
Başvuru (beklemede)
   → görevli onaylar → Başvuru (onaylandi), Hayvan (rezerve), diğer bekleyen başvurular (reddedildi)
   → kullanıcı teslim saati seçer → Randevu (bekliyor)
   → görevli teslim eder → Randevu (tamamlandi), Sahiplendirme kaydı oluşur, Hayvan (sahiplendirildi)
```
Randevuya gelinmezse görevli randevuyu "gelmedi" olarak işaretler, kullanıcı yeni saat seçebilir.

---

## 6. API sözleşmesi (API.md yoksa veya eksikse bunu kullan)

### Yanıt formatı
```json
{ "basarili": true, "veri": ... }
{ "basarili": false, "hata": "Mesaj", "alanlar": { "email": "Geçersiz e-posta" } }
```
Sayfalı listelerde `veri`: `{ "kayitlar": [...], "toplam": 34, "sayfa": 1, "sayfa_sayisi": 3 }`

### Kimlik doğrulama
Oturum çerezle tutulur, tüm isteklerde `credentials: 'same-origin'`. Backend bir CSRF token'ı verirse (`<meta name="csrf-token">` veya `/api/auth/me` yanıtında) yazma isteklerinde `X-CSRFToken` başlığıyla gönder.

`GET /api/auth/me` yanıtı:
```json
{ "id": 7, "ad_soyad": "Ayşe Yılmaz", "email": "...", "rol": "kullanici",
  "kurumlar": [ { "kurum_id": 2, "ad": "Merkez Barınak", "tur": "barinak", "yetki": "yonetici" } ] }
```
`kurumlar` boşsa kişi görevli değildir.

### Endpoint'ler
Panel endpoint'lerinde kurum, `kurum_id` parametresiyle gönderilir.

**Oturum**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `POST /api/auth/register` | — | ad_soyad, email, telefon, sifre, kvkk_onay |
| `POST /api/auth/login` / `logout` | — / giriş | |
| `GET /api/auth/me` | — | Giriş yoksa 401 |

**Kurumlar ve görevliler**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `GET /api/institutions?tur=&il=` | — | Kurum listesi |
| `GET /api/institutions/<id>` | — | Kurum detayı |
| `POST` / `PUT` / `DELETE /api/institutions/<id>` | sistem yön. | |
| `GET /api/institutions/<id>/staff` | kurum yön. | Görevliler |
| `POST /api/institutions/<id>/staff` | kurum yön. | email, yetki (kayıtlı kullanıcı e-postayla eklenir) |
| `PUT` / `DELETE /api/staff/<id>` | kurum yön. | Yetki değiştir / kaldır |

**Türler ve aşı tanımları**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `GET /api/species` | — | Hayvan türleri |
| `POST` / `PUT` / `DELETE /api/species/<id>` | sistem yön. | |
| `GET /api/vaccine-types` | — | Aşı türleri |
| `POST` / `PUT` / `DELETE /api/vaccine-types/<id>` | sistem yön. | ad, aciklama |
| `GET /api/vaccine-requirements?tur_id=` | — | Türe göre zorunlu aşılar ve tekrar_araligi_gun |
| `POST` / `DELETE /api/vaccine-requirements/<id>` | sistem yön. | tur_id, asi_turu_id, tekrar_araligi_gun |

**Hayvanlar ve fotoğraflar**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `GET /api/animals` | — | Filtreler: tur_id, kurum_id, il, cinsiyet, yas_min, yas_max, asilar_tam, kisir, durum, arama, siralama, sayfa, limit. Halka varsayılan olarak `sahiplendirilebilir` olanlar döner. |
| `GET /api/animals/<id>` | — | Detay, fotoğraflar ve kurum bilgisi |
| `POST /api/animals` | görevli | kurum_id, ad, tur_id, cinsiyet zorunlu. dogum_tarihi, dogum_tarihi_tahmini, cins, kisirlastirildi, saglik_durumu, aciklama isteğe bağlı |
| `PUT /api/animals/<id>` | görevli | |
| `PATCH /api/animals/<id>/durum` | görevli | durum |
| `DELETE /api/animals/<id>` | görevli | |
| `POST /api/animals/<id>/photos` | görevli | multipart, alan adı `fotograflar` |
| `PUT /api/photos/<id>/kapak` · `DELETE /api/photos/<id>` | görevli | |

**Aşılar**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `GET /api/animals/<id>/vaccinations` | — | Geçmiş + türün zorunlu aşılarından eksik olanlar |
| `POST /api/animals/<id>/vaccinations` | görevli | multipart: asi_turu_id, yapilma_tarihi, sonraki_doz_tarihi, klinik_id, not, belge (isteğe bağlı) |
| `PUT` / `DELETE /api/vaccinations/<id>` | görevli | |
| `GET /api/vaccinations/yaklasan?kurum_id=&gun=7` | görevli | |
| `GET /api/vaccinations/gecikmis?kurum_id=` | görevli | |

**İhtiyaçlar ve destek talepleri**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `GET /api/needs?durum=acik&kurum_id=` | — | Her kayıtta `soz_verilen_miktar` ve `teslim_alinan_miktar` |
| `POST` / `PUT /api/needs/<id>` | görevli | kurum_id, tur, baslik, aciklama, miktar, birim, aciliyet |
| `PATCH /api/needs/<id>/karsilandi` | görevli | |
| `POST /api/needs/<id>/pledges` | giriş | miktar, not |
| `GET /api/needs/<id>/pledges` | görevli | Söz verenlerin adı ve telefonu |
| `GET /api/pledges/me` | giriş | Kendi destek sözleri |
| `PATCH /api/pledges/<id>/durum` | görevli | durum |
| `PATCH /api/pledges/<id>/iptal` | giriş | Kullanıcı kendi sözünü iptal eder |

**Başvurular, randevular, sahiplendirmeler**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `POST /api/applications` | giriş | animal_id, sehir, ev_tipi, baska_hayvan, onceki_deneyim, aciklama, kvkk_onay |
| `GET /api/applications/me` | giriş | Kendi başvuruları (varsa randevusuyla birlikte) |
| `GET /api/applications?kurum_id=&durum=` | görevli | |
| `GET /api/applications/<id>` | görevli | Cevaplar ve başvuranın iletişim bilgisi |
| `PUT /api/applications/<id>/onayla` | görevli | |
| `PUT /api/applications/<id>/reddet` | görevli | degerlendirme_notu |
| `GET /api/pickup-slots?kurum_id=&baslangic=&bitis=` | — | Boş kapasitesiyle birlikte |
| `POST /api/pickup-slots` | kurum yön. | kurum_id, tarih, baslangic_saati, bitis_saati, kapasite (toplu ekleme için dizi kabul eder) |
| `DELETE /api/pickup-slots/<id>` | kurum yön. | Randevusu olan saat silinemez |
| `POST /api/appointments` | giriş | basvuru_id, saat_id |
| `GET /api/appointments/me` | giriş | |
| `PATCH /api/appointments/<id>/iptal` | giriş / görevli | |
| `GET /api/appointments?kurum_id=&tarih=` | görevli | |
| `POST /api/appointments/<id>/teslim` | görevli | not. Sahiplendirme kaydını oluşturur. |
| `PATCH /api/appointments/<id>/gelmedi` | görevli | |
| `GET /api/adoptions/me` | giriş | Sahiplendiklerim (hayvan + aşı karnesi) |
| `GET /api/adoptions?kurum_id=` | görevli | Sahiplendirme kayıtları |

**İstatistik, kullanıcılar, işlem kayıtları**
| Yöntem ve yol | Yetki | Açıklama |
|---|---|---|
| `GET /api/stats/public` | — | sahiplendirilebilir, sahiplendirilen, acik_ihtiyac, kurum_sayisi |
| `GET /api/stats?kurum_id=` | görevli | Panel özeti: hayvan, bekleyen başvuru, bugünkü randevu, açık ihtiyaç, bu hafta aşı |
| `GET /api/users?arama=` · `PUT /api/users/<id>` | sistem yön. | Rol değiştirme, pasifleştirme |
| `GET /api/audit-logs` | sistem yön. | Filtreler: kullanici_id, kurum_id, islem, baslangic, bitis, sayfa |

### Alan değerleri
- cinsiyet: `erkek`, `disi`, `bilinmiyor`
- Hayvan durumu: `sahiplendirilebilir`, `tedavide`, `rezerve`, `sahiplendirildi`
- Kurum türü: `barinak`, `klinik`
- İhtiyaç türü: `mama`, `ilac`, `malzeme`, `diger` · aciliyet: `dusuk`, `orta`, `yuksek` · durum: `acik`, `karsilandi`
- Destek talebi durumu: `soz_verildi`, `teslim_alindi`, `iptal`
- Başvuru durumu: `beklemede`, `onaylandi`, `reddedildi`, `iptal`
- Randevu durumu: `bekliyor`, `tamamlandi`, `gelmedi`, `iptal`
- Tarihler ISO formatında gelir (`2026-11-20`, `14:30`), ekranda `20.11.2026` ve `14:30` olarak göster.

---

## 7. Ortak JavaScript dosyaları

### api.js
- `apiGet(yol, parametreler)`, `apiPost`, `apiPut`, `apiPatch`, `apiDelete`, `apiUpload(yol, formData)`
- En üstte `export const MOCK = true;`. Mock açıkken istekler `mock/` klasöründeki JSON'lardan cevaplanır. Yol → dosya eşlemesi tek tabloda durur. Filtreleme, sayfalama ve id ile kayıt seçme JS ile taklit edilir. Yazma istekleri bellekte uygulanır ve sayfa içinde tutarlı sonuç verir (örneğin başvuru onaylanınca hayvan `rezerve` görünür). 300ms yapay gecikme.
- 401 → `giris.html?donus=<mevcut sayfa>` (`/api/auth/me` hariç). Diğer hatalarda `hata` ve `alanlar` taşıyan `ApiHatasi` fırlatılır. Ağ hatasında "Bağlantı kurulamadı, tekrar deneyin".

### auth.js
`mevcutKullanici()` (önbellekli), `girisGerekli()`, `gorevliGerekli()` (en az bir kurumda görevli), `kurumYoneticisiGerekli(kurumId)`, `sistemYoneticisiGerekli()`, `yetkiVarMi(kurumId, 'yonetici')`, `cikisYap()`. Mock modunda kullanıcı `mock/me.json`'dan gelir; dosyada farklı rolleri denemek için hazır örnekler olsun.

### kurum.js
- `aktifKurum()`: localStorage'dan okunur (try/catch ile), geçersizse kullanıcının ilk kurumu seçilir.
- `aktifKurumuDegistir(id)`.
- `kurumSeciciyiYerlestir(kap)`: kullanıcının birden fazla kurumu varsa panel üst barında açılır liste, tek kurumu varsa sadece kurum adı.

### ui.js
`toast(mesaj, tur)`, `yukleniyorGoster(kap, adet)`, `hataGoster(kap, mesaj, tekrarDene)`, `bosDurumGoster(kap, mesaj, link)`, `formHatalariniGoster(form, alanlar)`, `formHatalariniTemizle(form)`, `modalAc(icerik)` / `modalKapat()` (Esc ile kapanır, odak modal içinde kalır), `onayIste(mesaj)` (Promise), `tarihFormatla(iso)`, `saatFormatla(iso)`, `yasMetni(dogumTarihi, tahminiMi)` ("2 yaş", "Yaklaşık 2 yaş", "6 aylık", "Bilinmiyor"), `yasSecimindenTarih(secim)` (yaş seçimini doğum tarihine çevirir), `asiDurumu(sonrakiDoz)` (`guncel` / `yaklasiyor` (14 gün) / `gecikmis`), `etiket(alan, deger)` (Türkçe karşılıklar: `sahiplendirilebilir` → "Yuva arıyor", `rezerve` → "Rezerve" vb.), `debounce(fn, ms)`.

### layout.js
- `ustMenuyuYerlestir()`: logo, Hayvanlar, Kurumlar, Acil İhtiyaçlar, Nasıl Sahiplenirim?, Giriş Yap. Giriş yapılmışsa kullanıcı adı ve "Hesabım" / "Çıkış". Görevliyse "Panel", sistem yöneticisiyse "Yönetim" linki. Mobilde hamburger menü. Aktif sayfa vurgulu.
- `altBilgiyiYerlestir()`: proje adı, KVKK, iletişim.
- `panelMenusunuYerlestir(aktif)`: panelin altındaki sabit 5 sekmeli menü (Ana sayfa, Hayvanlar, Başvurular, Randevular, Daha fazla). "Daha fazla" bir çekmece açar: Aşı gir, İhtiyaçlar, Sahiplendirmeler ve kurum yöneticisiyse Teslim saatleri, Görevliler.
- `yonetimMenusunuYerlestir(aktif)`: yönetim sayfalarında masaüstünde sol menü, mobilde üstte yatay kaydırmalı sekmeler.
- Açık ihtiyaç varsa herkese açık sayfaların üstünde kırmızı acil bandı.

---

## 8. Sayfalar

Her sayfada: yükleniyor durumu (iskelet), hata durumu (tekrar dene butonuyla), boş durum, anlamlı `<title>`.

### 8.1 Herkese açık
1. **index.html (Anasayfa)** – tasarım: `anasayfa.png`. Acil bandı, giriş bölümü, sayaçlar (`/api/stats/public`: yuva arayan, sahiplendirilen, kurum sayısı, açık ihtiyaç), öne çıkan 6 hayvan, en acil 3 ihtiyaç (kurum adıyla), "Nasıl sahiplenirim?" 4 adım (seç → başvur → onaylanınca randevu al → teslim al).
2. **hayvanlar.html** – tasarım: `hayvanlar.png`. Filtreler: tür (`/api/species`'ten dinamik), kurum, il, cinsiyet, yaş grubu (yavru 0–1, genç 1–3, yetişkin 3+), aşıları tam, kısırlaştırılmış, isimle arama (300ms debounce), sıralama. Filtreler URL'ye yazılır ve URL'den okunur. Sayfalama. Mobilde filtreler alttan açılan çekmecede, aktif filtre sayısı butonda. Kartlarda kurum adı da görünür.
3. **hayvan.html?id=** – tasarım: `hayvan-detay.png`. Galeri, rozetler, bilgi tablosu (yaş doğum tarihinden, tahminiyse "Yaklaşık"), sağlık durumu, açıklama, **bulunduğu kurum kartı** (ad, ilçe/il, telefon, kurum sayfası linki), sahiplenme butonu, aşı karnesi (aşı, tarih, uygulayan klinik, sonraki doz, durum rozeti, belge varsa "Belgeyi gör" linki). Türün zorunlu aşılarından eksik olanlar "Henüz yapılmadı" satırıyla gösterilir. Hayvan `rezerve` ise buton yerine "Bu dostumuz için bir başvuru onaylandı", `sahiplendirildi` ise "Yuvasını buldu". Bulunamazsa 404 mesajı.
4. **kurumlar.html** – Barınak ve klinik kartları: ad, tür rozeti, ilçe/il, telefon, yuva arayan hayvan sayısı, açık ihtiyaç sayısı. Filtre: tür, il, isimle arama.
5. **kurum.html?id=** – Kurum bilgileri (adres, telefon, e-posta, "Haritada aç" linki: `https://www.google.com/maps/search/?api=1&query=<adres>`), kurumun yuva arayan hayvanları, açık ihtiyaçları.
6. **ihtiyaclar.html** – Açık ihtiyaçlar (aciliyete göre), kurum ve tür filtresi. İlerleme çubuğu: teslim alınan (koyu) ve söz verilen (açık) iki katmanlı. "Destek olacağım" → giriş gerekli → modal: miktar (kalan miktarı aşamaz), not, bilgilendirme ("Kurum sizinle iletişime geçecek"). Altta son karşılanan ihtiyaçlar.
7. **basvuru.html?hayvan=** – Giriş gerekli (sonra forma geri dönülür). Üstte hayvanın ve kurumunun küçük kartı. Alanlar: şehir/ilçe, ev tipi (apartman / bahçeli ev / diğer), evde başka hayvan var mı, daha önce hayvan baktı mı, neden sahiplenmek istiyor (en az 30 karakter), KVKK onay kutusu. Telefon kullanıcı profilinden gelir, formda sadece gösterilir. Kullanıcının bu hayvana bekleyen başvurusu varsa form yerine bilgi mesajı. Başarılıysa teşekkür ekranı ve "Hesabım" linki.
8. **randevu-al.html?basvuru=** – Sadece kendi `onaylandi` başvurusu için. Önümüzdeki 14 günün teslim saatleri (`/api/pickup-slots`) gün sekmeleri ve saat ızgarası (`.saat-secici`) olarak gösterilir, dolu saatler pasif. Seçim → özet (hayvan, kurum, adres, tarih, saat, "Kimliğinizi yanınızda getirin" notu) → onayla. Zaten bekleyen randevusu varsa randevu bilgisi ve "Değiştir / İptal et".
9. **hesabim.html** – Sekmeler (URL'de `#basvurular` gibi):
   - **Başvurularım:** her başvuruda zaman çizelgesi (Başvuru → Onay → Randevu → Teslim). Onaylandıysa ve randevu yoksa belirgin "Teslim alma randevusu al" butonu. Reddedildiyse görevli notu. Bekleyen başvuru iptal edilebilir.
   - **Randevularım:** yaklaşan ve geçmiş randevular, iptal.
   - **Sahiplendiklerim:** sahiplenilen hayvanlar, teslim tarihi, kurum ve aşı karnesi (sonraki doz yaklaşıyorsa uyarı).
   - **Destek sözlerim:** ihtiyaç, kurum, miktar, durum, iptal (sadece `soz_verildi` olanlar).
   - **Profil:** ad, telefon, e-posta; "Hesabımı sil" (onay modalıyla).
10. **giris.html / kayit.html** – Giriş: e-posta, şifre, "şifreyi göster". Kayıt: ad soyad, e-posta, telefon, şifre (en az 8 karakter, canlı kontrol), şifre tekrar, KVKK onayı. Girişten sonra `?donus=` varsa oraya, görevliyse `panel/`'e, sistem yöneticisiyse `yonetim/`'e, değilse anasayfaya.
11. **kvkk.html** – Aydınlatma metni iskeleti: veri sorumlusu, işlenen veriler, amaç, saklama süresi, haklar. Metinler `[DOLDURULACAK]` yer tutucusuyla.

### 8.2 Kurum paneli (`pages/panel/`)
Hepsi `gorevliGerekli()` ile korunur. Üstte kurum seçici. Tasarım telefon ekranına göre (390px), masaüstünde ortalanmış ve okunur.

1. **index.html** – tasarım: `panel-ana.png`. Selamlama, kurum seçici, 4 özet kutusu (bekleyen başvuru, **bugünkü randevu**, açık ihtiyaç, bu hafta aşı), büyük "Hayvan Ekle" butonu, "Aşı gir" ve "İhtiyaç ekle" kısayolları, **bugünkü teslimler** listesi, bu hafta yapılacak aşılar, gecikmiş aşı varsa kırmızı uyarı kutusu.
2. **hayvan-ekle.html** – tasarım: `hizli-ekle.png`. **30 saniyede kayıt hedefi.** Fotoğraf: `<input type="file" accept="image/*" capture="environment" multiple>`, önizleme ve silme. Göndermeden önce canvas ile en uzun kenar 1600px, JPEG 0.85. Zorunlu: ad, tür (`/api/species`'ten seçim butonları), cinsiyet. Yaş: "Bilinmiyor / Yavru / Genç / Yetişkin" veya "yaklaşık … yaş" → `yasSecimindenTarih` ile doğum tarihine çevrilir, `dogum_tarihi_tahmini: true`. "Detay ekle" bölümü: kesin doğum tarihi, cins, kısırlaştırma, sağlık durumu, açıklama. Kaydet: önce hayvan, sonra fotoğraflar; işlem sürerken buton pasif. Bitince "Bir tane daha ekle" / "İlk aşısını gir" / "Hayvanı görüntüle". Fotoğraf yüklemesi başarısız olursa hayvan kaydı kaybolmaz, tekrar deneme sunulur.
3. **hayvanlar.html** – Kurumun hayvanları (mobilde kart, geniş ekranda tablo), arama, tür ve durum filtresi. Durum değiştirme (`rezerve` ve `sahiplendirildi` elle seçilemez, süreçle oluşur), Düzenle, Sil (onay modalıyla; açık başvurusu varsa uyarı).
4. **hayvan-duzenle.html?id=** – Dolu form, fotoğraf yönetimi (ekle, sil, kapak yap), hayvanın aşı geçmişi ve "Aşı ekle" linki. Kaydedilmemiş değişiklik varken çıkılırsa uyarı.
5. **asi.html** – Hayvan seçimi (yazdıkça öneri). Hayvan seçilince türünün zorunlu aşıları ve hangilerinin eksik/yaklaşan olduğu gösterilir. Aşı türü seçimi (`/api/vaccine-types`, zorunlu olanlar üstte). Yapılma tarihi (varsayılan bugün, gelecek seçilemez). Sonraki doz tarihi gerekliliğin `tekrar_araligi_gun` değerinden otomatik önerilir, değiştirilebilir. Uygulayan klinik (`/api/institutions?tur=klinik`, aktif kurum klinikse varsayılan o). Belge yükleme (PDF veya fotoğraf, isteğe bağlı). Not. URL'den `?hayvan=&asi=` gelirse form dolu açılır.
6. **ihtiyaclar.html** – "Yeni ihtiyaç" formu (açılır kapanır), açık ihtiyaçlar. Her ihtiyaçta destek talepleri listesi: ad, `tel:` linkli telefon, miktar, not, durum; her talep için "Teslim alındı" ve "İptal" butonları. Teslim alınan miktar ihtiyacı karşılıyorsa "Karşılandı olarak işaretle" önerisi.
7. **basvurular.html** – tasarım: `basvurular.png`. Sekmeler: Bekleyen / Onaylanan / Reddedilen (sayılarıyla). "Detay" modalı: tüm cevaplar ve başvuranın iletişim bilgisi. "Reddet" not yazılan modal açar. "Onayla"dan önce uyarı: "Hayvan rezerve edilecek ve bu hayvana ait diğer bekleyen başvurular otomatik reddedilecek." Onaylanan sekmesinde randevu durumu görünür ("Randevu bekleniyor" / "22.11.2026 14:30").
8. **randevular.html** – Gün seçici (bugün varsayılan, önceki/sonraki gün). Saat sırasıyla randevular: saat, kişi, `tel:` linkli telefon, hayvan. Her randevuda "Teslim et" (onay modalı + not alanı → `POST /teslim`) ve "Gelmedi" butonları. Tamamlananlar soluk gösterilir.
9. **sahiplendirmeler.html** – Sahiplendirme kayıtları: hayvan, sahiplenen, teslim tarihi, teslim eden görevli. Tarih aralığı filtresi ve arama.
10. **teslim-saatleri.html** – Sadece kurum yöneticisi. Haftalık takvim görünümü. **Toplu ekleme formu:** tarih aralığı, haftanın günleri, saat aralığı, slot süresi (30/60 dk), kapasite → oluşacak saatlerin önizlemesi → kaydet. Tek saat silme (randevusu varsa silinemez uyarısı).
11. **gorevliler.html** – Sadece kurum yöneticisi. Görevli listesi (ad, e-posta, yetki), "Görevli ekle" (e-posta + yetki), yetki değiştirme, kaldırma. Kendini kaldıramaz.

### 8.3 Sistem yönetimi (`pages/yonetim/`)
Hepsi `sistemYoneticisiGerekli()` ile korunur. Masaüstü öncelikli, mobilde de kullanılabilir.

1. **index.html** – Özet: kurum, kullanıcı, hayvan, bu ayki sahiplendirme sayıları; son 10 işlem kaydı.
2. **kurumlar.html** – Kurum listesi, ekle/düzenle formu (ad, tür, adres, il, ilçe, telefon, e-posta), silme (hayvanı olan kurum silinemez uyarısı), kurumun görevlilerini görme.
3. **kullanicilar.html** – Arama, kullanıcı listesi, rol değiştirme (`sistem_yoneticisi` / `kullanici`), pasifleştirme, kullanıcının bağlı olduğu kurumlar.
4. **hayvan-turleri.html** – Tür listesi, ekle, adını düzenle, sil (hayvanı olan tür silinemez).
5. **asi-turleri.html** – Aşı türleri listesi (ad, açıklama) ve **aşı gereklilikleri tablosu**: satırlar aşı türleri, sütunlar hayvan türleri. Hücrede onay kutusu + tekrar aralığı (gün) alanı. Değişiklikler "Kaydet" ile toplu gönderilir.
6. **islem-kayitlari.html** – Tablo: tarih/saat, kullanıcı, kurum, işlem, ilgili kayıt. Filtreler: tarih aralığı, kullanıcı, kurum, işlem türü. Sayfalama. Satıra tıklayınca detay modalı.

---

## 9. Mock veriler

`mock/` klasörüne API sözleşmesine birebir uyan dosyalar:
- `me.json`: rolü değiştirilerek denenebilen örnek kullanıcılar (ziyaretçi, kullanıcı, iki kurumda görevli, kurum yöneticisi, sistem yöneticisi). Hangi örneğin aktif olduğu tek bir alanla seçilsin.
- `institutions.json`: 3 barınak, 2 klinik, farklı il/ilçelerde
- `staff.json`, `species.json` (kedi, köpek, kuş, tavşan), `vaccine-types.json`, `vaccine-requirements.json`
- `animals.json`: 16 hayvan, kurumlara dağıtılmış; farklı tür, cinsiyet, durum (en az biri `rezerve`, biri `sahiplendirildi`); bazılarının doğum tarihi tahmini, birinin boş; 2–3 tanesinin fotoğrafı yok
- `vaccinations.json`: bazıları bu hafta, biri gecikmiş, biri belgeli
- `needs.json` (5 ihtiyaç, biri karşılanmış), `pledges.json` (üç durumdan da)
- `applications.json` (8 başvuru, tüm durumlardan), `pickup-slots.json` (önümüzdeki 14 gün, bazıları dolu), `appointments.json` (bugün 3 randevu dahil), `adoptions.json`
- `stats.json`, `stats-public.json`, `users.json`, `audit-logs.json` (30 kayıt)

Mock verideki tarihleri bugüne göre hesapla (örneğin "bugün + 3 gün"), sabit tarih yazma; böylece "bu hafta" ve "bugün" listeleri her zaman dolu görünür. Fotoğraf yerine `static/img/` altındaki sade SVG yer tutucularını kullan, internetten görsel indirme.

---

## 10. Çalışma planı (fazlar)

| Faz | İçerik |
|---|---|
| **1** | Klasör yapısı, `style.css` (tüm değişkenler ve bileşenler), `pages/_bilesenler.html`, logo ve yer tutucu SVG'ler |
| **2** | `dom.js`, `api.js` (mock dahil), `auth.js`, `kurum.js`, `ui.js`, `layout.js` ve tüm mock dosyaları |
| **3** | Anasayfa, hayvanlar, hayvan detay, kurumlar, kurum detay |
| **4** | İhtiyaçlar, giriş, kayıt, başvuru, randevu al, hesabım, KVKK |
| **5** | Panel temel: ana ekran, hızlı hayvan ekleme, hayvan yönetimi, hayvan düzenleme, aşı girişi |
| **6** | Panel süreçleri: ihtiyaçlar ve destek talepleri, başvurular, randevular ve teslim, sahiplendirmeler, teslim saatleri, görevliler |
| **7** | Sistem yönetimi: özet, kurumlar, kullanıcılar, hayvan türleri, aşı türleri ve gereklilikler, işlem kayıtları |
| **8** | Kalite turu |
| **9** | Gerçek backend'e geçiş (ben söyleyince) |

Her fazın sonunda **dur** ve şunları yaz: yapılanların kısa özeti, verdiğin kararlar, açık sorular, test etmem gereken adımlar, önerdiğin commit mesajı.

Sayfaları test etmek için proje kökünde `python -m http.server 8000` çalıştırılır ve `http://localhost:8000/pages/` açılır. Tüm yollar bu yapıda çalışmalı (`/static/...`, `/mock/...`).

---

## 11. Bitti sayılma ölçütleri

- Tüm sayfalar mock veriyle hatasız çalışıyor, tarayıcı konsolunda hata yok.
- Tasarım görsellerindeki ekranlar renk, yazı tipi, boşluk ve düzen olarak görsellere çok yakın.
- 375px, 768px ve 1280px genişliklerde taşma ve üst üste binme yok.
- Her form istemci tarafında doğrulanıyor ve sunucudan gelen alan hatalarını gösterebiliyor.
- Hiçbir yerde API'den gelen metin `innerHTML` ile basılmıyor.
- Her rol yalnızca kendi menülerini ve butonlarını görüyor.
- Şu akışlar mock modunda baştan sona çalışıyor:
  1. Anasayfa → hayvanlar → filtrele → detay → başvur → hesabım'da "beklemede"
  2. Panel → başvuruyu onayla → hayvan rezerve, diğer başvurular reddedildi → kullanıcı randevu alır → panelde randevular → teslim et → hayvan sahiplendirildi, kullanıcının "Sahiplendiklerim" sekmesinde görünür
  3. Panel → hayvan ekle (fotoğraflı, yaklaşık yaşla) → aşı gir (belgeli) → hayvan detayındaki karnede gör
  4. İhtiyaç ekle → anasayfada gör → kullanıcı destek sözü verir → panelde "teslim alındı" → ilerleme çubuğu güncellenir
  5. Kurum yöneticisi teslim saati ekler → kullanıcı o saati seçebilir
  6. Sistem yöneticisi yeni hayvan türü ve aşı gerekliliği ekler → hayvan ekleme ve aşı ekranında görünür
- `MOCK` bayrağını değiştirmek dışında hiçbir kod değişikliği yapmadan gerçek backend'e geçilebiliyor.

---

## 12. Faz promptları

Her faz için Claude Code'a yazılacak metin:

**Faz 1**
> FRONTEND_GOREV.md dosyasını baştan sona oku. Faz 1'i yap: klasör yapısını (bölüm 4) oluştur, `static/css/style.css`'i bölüm 3'teki renkler, tipografi, ölçüler ve tüm bileşenlerle yaz. docs/tasarim/ içindeki görselleri incele ve bileşenleri onlara uygun tasarla. `static/img/` altına logo.svg, fotograf-yok.svg, kurum-yok.svg ve favicon ekle. Tüm bileşenleri durumlarıyla (normal, hover, odak, pasif, hata) gösteren `pages/_bilesenler.html` sayfasını yap. Henüz JavaScript yazma. Bitince dur ve özetle.

**Faz 2**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 2'yi yap: bölüm 7'deki `dom.js`, `api.js`, `auth.js`, `kurum.js`, `ui.js`, `layout.js` dosyalarını ve bölüm 9'daki tüm mock dosyalarını yaz. api.js'deki mock katmanı bölüm 6'daki tüm endpoint'leri karşılamalı ve yazma işlemlerini bellekte tutarlı uygulamalı. `_bilesenler.html`'e üst menü, alt bilgi, panel menüsü, toast, modal, onay penceresi ve kurum seçicinin çalışan örneklerini ekle. me.json'daki rolü değiştirince menülerin değiştiğini göster. Bitince dur ve özetle.

**Faz 3**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 3'ü yap: bölüm 8.1'deki 1–5 numaralı sayfalar (anasayfa, hayvanlar, hayvan detay, kurumlar, kurum detay). Tasarımı olan sayfalarda docs/tasarim/ görsellerine birebir uy. Her sayfada yükleniyor, hata ve boş durumları olsun. Bitince dur, özetle ve test etmem gereken adımları yaz.

**Faz 4**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 4'ü yap: bölüm 8.1'deki 6–11 numaralı sayfalar (ihtiyaçlar, başvuru, randevu al, hesabım, giriş, kayıt, KVKK). Bölüm 5'teki sahiplendirme sürecinin kullanıcı tarafı eksiksiz çalışmalı. Bitince dur, özetle ve test etmem gereken adımları yaz.

**Faz 5**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 5'i yap: bölüm 8.2'deki 1–5 numaralı panel sayfaları (ana ekran, hızlı hayvan ekleme, hayvan yönetimi, hayvan düzenleme, aşı girişi). Panel telefon için tasarlanacak, kurum seçici her sayfada çalışmalı. Hızlı hayvan ekleme ekranına özellikle özen göster. Bitince dur, özetle ve test etmem gereken adımları yaz.

**Faz 6**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 6'yı yap: bölüm 8.2'deki 6–11 numaralı panel sayfaları (ihtiyaçlar ve destek talepleri, başvurular, randevular, sahiplendirmeler, teslim saatleri, görevliler). Kurum yöneticisine özel sayfalar görevliye görünmemeli. Bölüm 11'deki 2, 4 ve 5 numaralı akışlar mock modunda baştan sona çalışmalı. Bitince dur, özetle ve test etmem gereken adımları yaz.

**Faz 7**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 7'yi yap: bölüm 8.3'teki tüm sistem yönetimi sayfaları. Aşı gereklilikleri tablosuna özen göster. Bölüm 11'deki 6 numaralı akış çalışmalı. Bitince dur, özetle ve test etmem gereken adımları yaz.

**Faz 8**
> FRONTEND_GOREV.md'yi tekrar oku. Faz 8 kalite turunu yap: (1) tüm sayfaları 375px, 768px ve 1280px'te incele, taşma ve üst üste binmeleri düzelt; (2) erişilebilirlik: tüm inputlarda label, görsellerde alt, ikon butonlarda aria-label, kontrast en az 4.5:1, Tab ile gezinme, görünür odak çerçevesi; (3) tüm formların doğrulamalarını gözden geçir; (4) innerHTML kullanımı kalmadığını kontrol et; (5) her rolün sadece kendi menü ve butonlarını gördüğünü kontrol et; (6) tekrar eden kodu ortak dosyalara taşı, kullanılmayan CSS'i sil; (7) bölüm 11'deki tüm akışları dene. Bulduklarını ve düzelttiklerini listele.

**Faz 9** (backend `main`'e birleşince)
> FRONTEND_GOREV.md'yi ve API.md'yi oku. api.js'de `MOCK = false` yap. Tüm sayfaları gerçek backend ile tek tek dene. API.md ile bu dosyanın 6. bölümü arasındaki farkları ve backend yanıtlarındaki uyumsuzlukları listele. Frontend tarafındakileri düzelt, backend tarafındakileri değiştirme, sadece hangi endpoint'te ne sorun olduğunu raporla. Sonunda bölüm 11'deki tüm akışları gerçek backend ile dene.
