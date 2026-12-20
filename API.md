# PatiPortal 2 REST API Sözleşmesi

Kurumsuz, tamamen kullanıcıdan kullanıcıya hayvan sahiplendirme platformunun JSON REST API sözleşmesidir.

---

## 1. Ortak Yanıt Formatı ve HTTP Kodları

**Başarılı yanıt:**
```json
{
  "basarili": true,
  "veri": {}
}
```

**Hatalı yanıt:**
```json
{
  "basarili": false,
  "hata": "Anlaşılır hata mesajı",
  "alanlar": {
    "email": ["Geçerli bir e-posta adresi giriniz."]
  }
}
```

| Kod | Anlamı |
| :--- | :--- |
| `200` / `201` | Başarılı işlem / Yeni kayıt oluşturuldu |
| `400` | Geçersiz istek, CSRF hatası veya doğrulama hatası (`alanlar` dolu döner). Sınır dışı sayılar (ör. 2³¹'den büyük `id`/`sayfa`) da `400`; yolda ise `404` döner. |
| `401` | Oturum açılmamış |
| `403` | Yetki yetersiz, e-posta doğrulanmamış, hesap askıda/pasif, kara liste veya engelleme |
| `404` | Kaynak bulunamadı |
| `409` | Çakışma veya geçersiz durum geçişi |
| `429` | İstek hız sınırı veya günlük ilan kotası aşıldı |
| `500` | Beklenmeyen sunucu hatası |

---

## 2. Roller ve Erişim Kuralları

* **Ziyaretçi (Oturumsuz):** Yayındaki ilanları, aşı karnelerini, herkese açık profilleri ve kamu istatistiklerini görüntüler.
* **Kullanıcı (`kullanici`):** Kayıt olan herkes. E-posta doğrulaması yapılmadan ilan açma, fotoğraf/aşı ekleme, başvuru yapma ve mesaj gönderme kapalıdır (`403`).
* **Moderatör (`moderator`):** İlan onay/red/yayından kaldırma, şikayet sonuçlandırma, kullanıcı askıya alma ve yönetim istatistiklerine erişir; başkasının ilanını düzenleyemez.
* **Admin (`admin`):** Moderatör yetkilerinin tamamı + kullanıcı listesi/rol yönetimi, hayvan/aşı türleri ve işlem kayıtları (`/api/audit-logs`).

---

## 3. Kimlik Doğrulama (`/api/auth`)

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Herkes | Kayıt olur ve otomatik oturum açar (10/dk). `ad_soyad`*, `email`*, `sifre`* (8–128 karakter, en az bir harf ve bir rakam, yaygın şifreler reddedilir), `kvkk_onay: true`*, `sartlar_onay: true`*; opsiyonel `telefon`, `sehir` (81 il), `ilce`. Kara listedeki e-posta `403`, mevcut e-posta `409`. Doğrulama bağlantısı e-posta ile gönderilir (SMTP ayarları `.env.example` içinde); geliştirme/test ortamında yanıtta ayrıca `dogrulama_tokeni` döner. |
| `POST` | `/api/auth/login` | Herkes | Giriş yapar (5/dk): `email`*, `sifre`*. Askıdaki/pasif hesap `403`. |
| `POST` | `/api/auth/logout` | Giriş yapmış | Oturumu kapatır. |
| `GET` | `/api/auth/me` | Giriş yapmış | Aktif kullanıcının profili (`telefon` ve `deneyimler` dahil). |
| `GET` | `/api/auth/oturum` | Herkes | Oturum varsa `/api/auth/me` ile aynı profili, yoksa `401` yerine `veri: null` döner (arayüzün oturum kontrolü için). |
| `PUT` | `/api/auth/password` | Giriş yapmış | Şifre değiştirir: `mevcut_sifre`*, `yeni_sifre`* (kayıttaki kurallar; mevcut şifreyle aynı olamaz). Diğer cihazlardaki oturumlar kapanır, bu oturum açık kalır. |
| `POST` | `/api/auth/eposta-dogrula` | Herkes | Tek kullanımlık token ile e-postayı doğrular: `{"token": "..."}`. |
| `POST` | `/api/auth/eposta-dogrula-gonder` | Giriş yapmış | Yeni doğrulama bağlantısı gönderir (3/dk). |
| `POST` | `/api/auth/sifre-sifirla-iste` | Herkes | Şifre sıfırlama bağlantısını e-posta ile gönderir (5/dk): `{"email": "..."}`. E-posta kayıtlı olsun olmasın aynı yanıt döner. |
| `POST` | `/api/auth/sifre-sifirla` | Herkes | Token ile yeni şifre belirler (5/dk): `{"token": "...", "yeni_sifre": "..."}`. |
| `GET` | `/api/auth/csrf-token` | Herkes | `X-CSRFToken` başlığı için `{"csrf_token": "..."}` döner. |

---

## 4. Kullanıcı Profili, Deneyimler ve Engelleme (`/api/users`)

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/users/me` | Giriş yapmış | Kendi profil bilgileri (`telefon`, `deneyimler`, `puan_ortalamasi`). |
| `PUT` | `/api/users/me` | Giriş yapmış | Kısmi güncelleme: `ad_soyad`, `telefon`, `sehir`, `ilce`, `hakkinda`, `onceden_hayvan_bakti`, `telefon_gorunurluk` (`onaydan_sonra`/`gizli`). |
| `DELETE` | `/api/users/me` | Giriş yapmış | KVKK hesap kapatma. Bağlı ilan/başvuru/konuşma/teslim varsa anonimleştirir, açık ilanları kapatır ve bekleyen başvuruları geri çeker; yoksa kalıcı siler. |
| `POST` | `/api/users/me/profil-foto` | Giriş yapmış | Profil fotoğrafı yükler (`multipart/form-data`, alan: `fotograf`). |
| `DELETE` | `/api/users/me/profil-foto` | Giriş yapmış | Profil fotoğrafını kaldırır. |
| `POST` | `/api/users/me/deneyimler` | Giriş yapmış | Hayvan bakım deneyimi ekler: `hayvan_turu_id` **veya** `diger_tur` (tam biri), `sure_ay`* (1–600), `hala_yaninda`, `aciklama`. |
| `DELETE` | `/api/users/me/deneyimler/<id>` | Giriş yapmış | Deneyim kaydını siler. |
| `GET` | `/api/users/me/engeller` | Giriş yapmış | Engellenen kullanıcıların özeti. |
| `POST` | `/api/users/<id>/engelle` | Giriş yapmış | Kullanıcıyı engeller (karşılıklı başvuru ve mesajlaşma kapanır). |
| `DELETE` | `/api/users/<id>/engelle` | Giriş yapmış | Engeli kaldırır. |
| `GET` | `/api/users/<id>/public` | Herkes | Herkese açık profil (`Ayşe K.`, şehir, deneyimler, aktif ilan ve tamamlanan sahiplendirme sayısı, puan). E-posta ve telefon **asla** dönmez. |
| `GET` | `/api/users/<id>/degerlendirmeler` | Herkes | Kullanıcının tamamlanmış sahiplendirmelerden aldığı 1–5 değerlendirmeler. |
| `GET` | `/api/users` | Admin | Sayfalı kullanıcı listesi (`?rol`, `?aktif`, `?askiya_alindi`, `?arama`, `?sayfa`, `?limit`). |
| `PUT` | `/api/users/<id>` | Admin | Rol (`kullanici`/`moderator`/`admin`) veya `aktif` durumunu günceller. |

---

## 5. İlanlar, Fotoğraflar, Aşılar ve Türler

### 5.1 İlanlar (`/api/animals`)
| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/animals` | Herkes | Yayındaki ilanları listeler (sayfalı). Filtreler: `sehir`, `ilce`, `tur_id`, `cinsiyet`, `yas_min`, `yas_max`, `asilar_tam`, `kisir`, `acil`, `uyum_cocuk`, `uyum_diger_hayvan`, `sahip_id`, `arama`, `siralama` (`yeni`/`eski`/`ad`/`genc`/`yasli`), `sayfa`, `limit` (≤50). Moderatör/admin ek olarak `durum` filtresi kullanabilir. |
| `GET` | `/api/animals/benim` | Giriş yapmış | Kullanıcının tüm durumlardaki kendi ilanları (sayfalı, `?durum`). |
| `GET` | `/api/animals/yuvasini-bulanlar` | Herkes | Sahiplendirilmiş hayvanlar, en son yuvasına kavuşan önce (`?limit` 1–12, varsayılan 8). Yanıt: `kayitlar` (her birinde `yuvaya_kavusma_tarihi`), `toplam`. |
| `GET` | `/api/animals/<id>` | Herkes | İlan detayı (galeri, sağlık/uyum/ortam notları, ilan sahibi özeti). |
| `POST` | `/api/animals` | Doğrulanmış kull. | Yeni ilan açar (günde en fazla 5): `ad`*, `tur_id`*, `cinsiyet`*, `sehir`*; opsiyonel `ilce`, `cins`, `dogum_tarihi` **veya** `yaklasik_yas_ay`, `dogum_tarihi_tahmini`, `saglik_durumu`, `karakter_notu`, `kisirlastirildi`, `asi_beyani`, `uyum_cocuk`, `uyum_diger_hayvan`, `sahiplendirme_nedeni`, `ev_ortami_notu`, `acil`, `iletisim_tercihi` (`sadece_mesaj`/`mesaj_ve_telefon`), `taslak`. Yeni ilan `onay_bekliyor` durumunda açılır ve moderatör onaylayınca `yayinda` olur (moderatör/admin ilanları ve `ILAN_ONAYI_ATLA=true` ayarı hariç). |
| `PUT` | `/api/animals/<id>` | İlan sahibi | İlanı kısmi günceller (`sahiplendirildi` ilan düzenlenemez). |
| `POST` | `/api/animals/<id>/yayinla` | İlan sahibi | `taslak` veya `reddedildi` ilanı moderatör onayına gönderir (zaten onay bekleyen ilanda `409`). |
| `POST` | `/api/animals/<id>/kapat` | İlan sahibi | İlanı kapatır; bekleyen başvurular `ilan_kapandi` olur ve açık konuşmalar kapanır. |
| `POST` | `/api/animals/<id>/yenile` | İlan sahibi | Yayındaki ilanın bitiş tarihini 60 gün uzatır. |
| `DELETE` | `/api/animals/<id>` | İlan sahibi | Başvurusu, konuşması veya sahiplendirme kaydı yoksa kalıcı siler (varsa `409`). |

### 5.2 Fotoğraflar ve Dosya Sunumu
| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/animals/<id>/photos` | İlan sahibi | `multipart/form-data`, alan: `fotograflar` (ilan başına toplam en fazla 8, JPG/PNG/WEBP, EXIF temizlenir, WEBP büyük/küçük kaydedilir). |
| `PUT` | `/api/photos/<id>/kapak` | İlan sahibi | Kapak fotoğrafı yapar. |
| `DELETE` | `/api/photos/<id>` | İlan sahibi | Fotoğrafı siler. |
| `GET` | `/uploads/hayvanlar/<dosya>` | Herkes | İlan fotoğrafı. |
| `GET` | `/uploads/profiller/<dosya>` | Herkes | Profil fotoğrafı. |
| `GET` | `/uploads/guncellemeler/<dosya>` | Herkes | Sahiplendirme takip güncelleme fotoğrafı. |

### 5.3 Aşı Karnesi (`/api/vaccinations`) ve Türler (`/api/hayvan-turleri`)
| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/animals/<id>/vaccinations` | Herkes | Hayvanın aşı karnesi (`asilari_tam`, `eksik_zorunlu_asilar`, `asilar`). |
| `POST` | `/api/animals/<id>/vaccinations` | İlan sahibi | Aşı ekler: `asi_turu_id`*, `uygulama_tarihi` (varsayılan bugün), `sonraki_tarih` (boşsa tür tekrar aralığından otomatik hesaplanır), `uygulayan_yer` (serbest metin), `aciklama`. Favorileyen kullanıcılara bildirim gider. |
| `PUT` / `DELETE` | `/api/vaccinations/<id>` | İlan sahibi | Aşı kaydını günceller veya siler. |
| `POST` / `GET` | `/api/vaccinations/<id>/belge` | İlan sahibi / Herkes | Aşı belgesi (PDF/JPG/PNG/WEBP, alan: `belge`) yükler (`belgeli: true` olur) veya indirir. |
| `GET` | `/api/vaccinations/yaklasan` | Giriş yapmış | Kendi ilanlarında önümüzdeki `gun` (1–90, varsayılan 7) içinde dozu gelen aşılar. |
| `GET` | `/api/vaccinations/gecikmis` | Giriş yapmış | Kendi ilanlarında gecikmiş aşılar. |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/vaccinations/turler` (`/<id>`) | Herkes / Admin | Aşı türlerini listeler (`?hayvan_turu_id=`) veya yönetir. |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/hayvan-turleri` (`/<id>`) | Herkes / Admin | Hayvan türlerini listeler veya yönetir (silinirken `kullanici_deneyimleri` satırları otomatik `diger_tur` yapılır). |
| `PUT` | `/api/hayvan-turleri/<id>/zorunlu-asilar` | Admin | Türün zorunlu aşılarını ve tekrar aralıklarını belirler (`asi_turu_idleri` veya `asilar`). |

---

## 6. Başvurular (`/api/applications`)

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/applications` | Doğrulanmış kull. | Başvuru oluşturur (20/saat): `animal_id`*, `ev_tipi`*, `aciklama`* (≥10), `kvkk_onay: true`*, `evde_cocuk_var`, `evde_baska_hayvan_var`. Kendi ilanına başvuramaz (`400`); engelli kullanıcı `403`; aynı ilana ikinci aktif başvuru `409`; ilan başına 20 / kullanıcı başına 10 bekleyen başvuru sınırı (`409`). Otomatik konuşma açılır ve ilan sahibine bildirim gider. |
| `GET` | `/api/applications/giden` (`/me`) | Giriş yapmış | Kullanıcının yaptığı başvurular (`?durum`, `?animal_id`). |
| `GET` | `/api/applications/gelen` | Giriş yapmış | Kullanıcının ilanlarına gelen başvurular (`?durum`, `?animal_id`). |
| `GET` | `/api/applications/<id>` | Taraf / Moderatör | Başvuru detayı. Telefon numaraları **yalnızca başvuru `onaylandi` olduktan sonra** ve kullanıcının görünürlük/iletişim tercihi izin veriyorsa döner. |
| `PUT` | `/api/applications/<id>/onayla` | İlan sahibi | Başvuruyu onaylar, ilanı `rezerve` yapar, diğer bekleyen başvuruları `ilan_kapandi` olarak kapatır ve bildirim gönderir. |
| `PUT` | `/api/applications/<id>/reddet` | İlan sahibi | Opsiyonel `{"degerlendirme_notu": "..."}` ile reddeder. |
| `PUT` | `/api/applications/<id>/geri-cek` | Başvuran | Başvuruyu `geri_cekildi` yapar. Teslim başlamamış onaylı başvuruda ilan tekrar `yayinda` olur. |

---

## 7. Mesajlaşma ve Buluşma Önerileri (`/api/conversations`, `/api/bulusmalar`)

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/conversations` | Doğrulanmış kull. | İlan için konuşma başlatır veya mevcut konuşmayı döner: `{"animal_id": 5}`. |
| `GET` | `/api/conversations` | Giriş yapmış | Kullanıcının konuşmaları (`karsi_taraf`, `okunmamis`, `son_mesaj_tarihi`, `kapanma_tarihi`). |
| `GET` | `/api/conversations/<id>/messages` | Katılımcı | Konuşma mesajlarını sayfalı listeler (`?sayfa`, `?limit`). `?sonra_id=N` verilirse yalnızca N'den yeni mesajları, buluşma durumlarını (`bulusmalar`) ve karşı tarafın yazıp yazmadığını (`karsi_yaziyor`) döner (arayüzün akıllı yoklaması). |
| `POST` | `/api/conversations/<id>/messages` | Doğrulanmış kat. | Mesaj gönderir (20/dk, ≤1000 karakter): `{"metin": "..."}`. IBAN/telefon/e-posta/kapora/ücret kalıbı tespit edilirse `uyari_var: true` işaretlenir. |
| `POST` | `/api/conversations/<id>/yaziyor` | Katılımcı | "Yazıyor…" bildirir (40/dk). Bilgi 5 saniye geçerlidir, veritabanına yazılmaz; mesaj gönderilince kapanır. Kapalı konuşmada ve engel varsa yok sayılır. |
| `PUT` | `/api/conversations/<id>/okundu` | Katılımcı | Karşı tarafın mesajlarını okundu yapar. |
| `POST` | `/api/conversations/<id>/bulusma` | Doğrulanmış kat. | Buluşma önerisi kartı oluşturur: `tarih_saat`* (gelecek ISO tarih-saat), `yer`*, `not_metni`. |
| `PUT` | `/api/bulusmalar/<id>/kabul` | Karşı taraf | Öneriyi `kabul_edildi` yapar. |
| `PUT` | `/api/bulusmalar/<id>/reddet` | Karşı taraf | Öneriyi `reddedildi` yapar. |
| `PUT` | `/api/bulusmalar/<id>/iptal` | Öneren | Öneriyi `iptal` yapar. |

---

## 8. Çift Onaylı Teslim, Takip ve Değerlendirmeler (`/api/adoptions`)

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/adoptions/complete` | Doğrulanmış taraf | İki aşamalı teslim onayı: `{"application_id": 4, "sozlesme_onay": true, "teslim_notu": "..."}`. İlk onayda kayıt `onay_bekliyor` açılır (`201`) ve karşı tarafa bildirim gider; ikinci onayda `tamamlandi` olur (`200`), ilan `sahiplendirildi` durumuna geçer ve ilgili konuşmalar kapanır. |
| `GET` | `/api/adoptions/me` | Giriş yapmış | Kullanıcının verdiği veya sahiplendiği kayıtlar (`asi_karnesi` dahil). |
| `GET` | `/api/adoptions/<id>` | Taraf / Moderatör | Sahiplendirme kaydı detayı. |
| `GET` | `/api/adoptions/<id>/guncellemeler` | Taraf / Moderatör | Teslim sonrası "hayvan nasıl?" güncellemeleri. |
| `POST` | `/api/adoptions/<id>/guncellemeler` | Yeni sahip | Güncelleme paylaşır (JSON `{"metin": "..."}` veya `multipart/form-data` `metin` + `fotograf`). |
| `POST` | `/api/adoptions/<id>/degerlendirme` | Doğrulanmış taraf | Tamamlanmış sahiplendirmede karşı tarafa 1–5 puan ve opsiyonel yorum verir (`{"puan": 5, "yorum": "..."}`); karşı tarafın `puan_ortalamasi` otomatik güncellenir. |

---

## 9. Bildirimler, Favoriler ve Kayıtlı Aramalar

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/notifications` | Giriş yapmış | Bildirimler (`?sadece_okunmamis=true`, `?sayfa`, `?limit`, `okunmamis_sayisi` dahil). |
| `PUT` | `/api/notifications/<id>/okundu` | Giriş yapmış | Tek bildirimi okundu işaretler. |
| `PUT` | `/api/notifications/hepsi-okundu` | Giriş yapmış | Tüm bildirimleri okundu işaretler. |
| `POST` / `DELETE` | `/api/animals/<id>/favori` | Giriş yapmış | İlanı favorilere ekler veya çıkarır. |
| `GET` | `/api/favoriler` | Giriş yapmış | Kullanıcının favori ilanları. |
| `GET` / `POST` / `DELETE` | `/api/kayitli-aramalar` (`/<id>`) | Giriş yapmış | Kayıtlı arama listeler, ekler (en fazla 15: `ad`, `filtre` (en çok 20 anahtar, 2000 karakter), `bildirim_istiyor`) veya siler. |

---

## 10. Şikayetler, Moderasyon, İstatistikler ve Denetim

| Metot | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/reports` | Giriş yapmış | Şikayet oluşturur (10/saat): `hedef_tur`* (`ilan`/`kullanici`/`mesaj`), `hedef_id`*, `neden`* (`satis_ucret`/`sahte_ilan`/`kotu_muamele`/`taciz`/`spam`/`diger`), `aciklama`. Mesaj şikayetini yalnızca o konuşmanın tarafları yapabilir (diğerleri `404`). |
| `GET` | `/api/reports` | Moderatör | Şikayet listesi (`?durum`, `?hedef_tur`, sayfalı). |
| `PUT` | `/api/reports/<id>` | Moderatör | Şikayeti günceller/sonuçlandırır: `durum`* (`inceleniyor`/`sonuclandi`/`reddedildi`), `karar`. |
| `GET` | `/api/moderation/animals` | Moderatör | Moderasyon ilan kuyruğu (`?durum`, varsayılan `onay_bekliyor`, sayfalı). |
| `PUT` | `/api/moderation/animals/<id>/onayla` | Moderatör | Onay bekleyen ilanı yayına alır (opsiyonel `not_metni`). |
| `PUT` | `/api/moderation/animals/<id>/reddet` | Moderatör | Onay bekleyen ilanı reddeder (opsiyonel `not_metni`). |
| `PUT` | `/api/moderation/animals/<id>/kaldir` | Moderatör | İlanı yayından kaldırır, bekleyen başvuruları ve konuşmaları kapatır. |
| `PUT` | `/api/moderation/users/<id>/askiya-al` | Moderatör | Kullanıcıyı askıya alır: `neden`*, `kara_listeye_ekle` (`true` ise e-posta özeti `kara_liste` tablosuna eklenir). |
| `PUT` | `/api/moderation/users/<id>/askidan-cikar` | Moderatör | Kullanıcının askısını kaldırır. |
| `GET` | `/api/stats/public` | Herkes | Anasayfa sayaçları (`yayindaki_ilan`, `sahiplendirilen_hayvan`, `aktif_kullanici`, `acil_ilan`). |
| `GET` | `/api/stats` | Moderatör | Yönetim/moderasyon özet istatistikleri. |
| `GET` | `/api/audit-logs` | Admin | Sayfalı işlem kayıtları (`?baslangic`, `?bitis`, `?kullanici_id`, `?islem_turu`, `?hedef_tablo`, `?sayfa`, `?limit`). |
| `GET` | `/api/health` | Herkes | Sağlık kontrolü. |