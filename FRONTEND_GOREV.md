# PatiPortal 2 – Frontend Bağlamı · v3

Bu dosya frontend'in güncel durumunu ve kurallarını anlatır. Eski sürüm kurumlu sistemi (barınak/klinik paneli, randevu, acil ihtiyaç) anlatıyordu; o sistem **tamamen kaldırıldı**. Bu dosyayı oturum başında oku.

---

## 1. Proje

PatiPortal 2, kayıtlı kullanıcıların birbirine **ücretsiz** hayvan sahiplendirdiği bir web sitesidir. Kurum, görevli, randevu ve bağış kavramı yoktur.

Akış: kayıt → e-posta doğrulama → ilan aç (ilk ilan moderatör onayından geçer) → başka kullanıcı başvurur → ilan sahibi onaylar → site içinden mesajlaşma ve buluşma önerisi → iki tarafın teslimi onaylaması → karşılıklı değerlendirme ve sahiplendirme sonrası takip.

| Rol | Yapabildikleri |
|---|---|
| Ziyaretçi | İlanları, aşı karnelerini, herkese açık profilleri görür. |
| `kullanici` | E-postasını doğrulayınca ilan açar, başvurur, mesajlaşır, favorileyip kayıtlı arama yapar, şikayet eder, engeller. |
| `moderator` | İlan onay kuyruğu, şikayetler, kullanıcı askıya alma. |
| `admin` | Moderatör yetkileri + kullanıcı rolleri, hayvan/aşı türleri, işlem kayıtları. |

Sözleşmenin tek kaynağı **`API.md`**. Listede olmayan uç nokta uydurma; gerekiyorsa backend ekibine sor.

---

## 2. Kurallar

1. Frontend yalnızca `pages/` ve `static/` altına yazar. `app/`, `tests/`, `migrations/`, `API.md` backend/veritabanı ekibinindir; sorun görürsen düzeltme, bildir.
2. **Framework ve derleme yok.** Düz HTML, CSS, JavaScript (ES modülleri). Tek dış kaynak Google Fonts.
3. **Güvenlik:** API'den veya kullanıcıdan gelen metin hiçbir zaman `innerHTML` ile basılmaz; `static/js/dom.js` içindeki `el()` (textContent) kullanılır. `href`/`src` `dom.js` tarafından doğrulanır. Butonu gizlemek yetki kontrolü değildir; asıl kontrol backend'dedir, ama yetkisi olmayana buton gösterme.
4. Arayüz dili Türkçe, yorumlar Türkçe.
5. **Mobil öncelikli:** önce 375 px, sonra 768 ve 1024 px. Yatay kaydırma olmamalı.
6. Erişilebilirlik: her girdinin etiketi, her sayfada tek `h1`, `main`, görünür odak, `aria-live` ile durum bildirimi, `prefers-reduced-motion` desteği.
7. Sunucu zamanları **UTC ve saat dilimsiz** gelir (`2026-11-29T19:47:12`). Kullanıcıya gösterirken `ui.js` → `sunucuZamaniYerel()` kullan. Kullanıcının kendi girdiği tarih-saat (ör. buluşma zamanı) çevrilmez.
8. Telefon ve e-posta başkasına hiçbir zaman gösterilmez; telefon yalnızca onaylanmış başvuruda ve sahibinin ayarı izin verirse API'den gelir.

---

## 3. Dosya yapısı

```
pages/                 Her sayfa bir HTML + bir sayfa betiği
  index, hayvanlar, hayvan, profil, kvkk, yardim, kurallar      (herkese açık)
  giris, kayit, eposta-dogrula, sifre-sifirla-iste, sifre-sifirla
  ilan-ver, ilan-duzenle, ilanlarim, basvuru, hesabim,
  mesajlar, bildirimler, favoriler                              (giriş gerekir)
  yonetim/  index, ilan-kuyrugu, sikayetler                     (moderatör)
            kullanicilar, hayvan-turleri, asi-turleri, islem-kayitlari  (yalnızca admin)
  robots.txt
static/css/style.css   Tek stil dosyası; renk/ölçü değişkenleri :root içinde
static/js/
  api.js        fetch sarmalayıcıları, CSRF, ApiHatasi, sayfaliYanit()
  auth.js       oturum, rol, girisGerekli(), dogrulanmisKullaniciGerekli(), moderatorGerekli()
  dom.js        güvenli el(), ikon(), icerikDegistir()
  ui.js         toast, modal, çekmece, onayIste, form hataları, tarih/yaş yardımcıları,
                etiket()/etiketRozeti() (enum → Türkçe), sayfaMetasiniGuncelle()
  layout.js     üst menü (mesaj/bildirim rozetleri), alt bilgi, yönetim menüsü
  kartlar.js    hayvanKarti, aşı karnesi tablosu, sayfalama, ekmek kırıntısı
  favori.js, sikayet.js, kayitli-arama.js, teslim.js, ilan-formu.js, asi-bolumu.js,
  fotograf.js (istemci tarafında küçültme), sehirler.js (81 il, backend ile aynı yazım)
  sayfalar/     Sayfaya özel betikler (sayfa adıyla aynı)
```

## 4. Sık kullanılan kalıplar

- Sayfa betiği önce `ustMenuyuYerlestir()` ve `altBilgiyiYerlestir()` çağırır, sonra veriyi yükler.
- Giriş gereken sayfa: `girisGerekli()`; ilan açma, başvuru, mesaj için e-postası doğrulanmış kullanıcı: `dogrulanmisKullaniciGerekli()`.
- Liste yanıtları `{ kayitlar, sayfalama }` gelir → `sayfaliYanit()`. Bazı listeler düz dizidir (konuşmalar, favoriler, kayıtlı aramalar, başvurular); kodda `Array.isArray` ile ikisi de karşılanır.
- Herkese açık ilan listelerinde moderatör/admin için `yayindakiIlanParametresi()` eklenir (backend onlara tüm durumları döner).
- Enum değerleri (`ilan durumu`, `başvuru durumu`…) formlarda ve rozetlerde veritabanındaki değerlerle aynı olmalı; Türkçe karşılıklar `ui.js` içindeki `ETIKETLER` tablosunda.
- Geliştirmede backend e-posta göndermez: kayıt/şifre sıfırlama yanıtında `dogrulama_tokeni` / `sifirlama_tokeni` döner (yalnızca debug/test ortamında) ve sayfalar bunu bağlantı olarak kullanır.

## 5. Yerel çalıştırma

```
venv\Scripts\activate
flask db upgrade
flask seed          # test hesapları seed çıktısında yazar
python run.py       # http://localhost:5000
```

Frontend'i ayrı sunucuyla açma; sayfaları ve API'yi aynı Flask uygulaması sunar (CSRF ve oturum çerezi için).

## 6. Bilinen sınırlar

- Mesajlaşma gerçek zamanlı değildir; açık sohbet 8 sn'de bir yoklanır.
- Sayfalar istemcide çizilir; paylaşım önizlemesi (`og:*`) için ilan sayfasında meta etiketleri JS ile güncellenir, bunu çalıştırmayan tarayıcılar/botlar varsayılan metni görür. Gerçek SEO için sunucu tarafı meta üretimi gerekir (backend işi).
- `og:image` yolu göreli; mutlak adres için canlı alan adı gerekir.
- 404 sayfası backend'de JSON döner; özel 404 sayfası backend'de tanımlanmalı.
