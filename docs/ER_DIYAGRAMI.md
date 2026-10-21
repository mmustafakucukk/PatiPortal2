# PatiPortal 2 Veritabanı ER Diyagramı (23 Tablo)

Kurumsuz, kullanıcıdan kullanıcıya sahiplendirme. Kaynak: `app/models.py`, şema:
`migrations/versions/e7b1c0a2f5d3_patiportal2_ilk_sema_23_tablo.py`.

```mermaid
erDiagram
    KULLANICILAR ||--o{ KULLANICI_DENEYIMLERI : "deneyimi"
    HAYVAN_TURLERI |o--o{ KULLANICI_DENEYIMLERI : "turu"
    KULLANICILAR ||--o{ EPOSTA_TOKENLARI : "dogrular"
    KULLANICILAR ||--o{ ENGELLEMELER : "engeller"
    KULLANICILAR ||--o{ KAYITLI_ARAMALAR : "kaydeder"
    KULLANICILAR ||--o{ BILDIRIMLER : "alir"

    KULLANICILAR ||--o{ HAYVANLAR : "ilan_verir"
    HAYVAN_TURLERI ||--o{ HAYVANLAR : "siniflandirir"
    HAYVANLAR ||--o{ HAYVAN_FOTOGRAFLARI : "fotografi"
    KULLANICILAR ||--o{ FAVORILER : "begenir"
    HAYVANLAR ||--o{ FAVORILER : "favorisi"

    HAYVAN_TURLERI ||--o{ ASI_GEREKLILIKLERI : "zorunlu_tutar"
    ASI_TURLERI ||--o{ ASI_GEREKLILIKLERI : "eslesir"
    HAYVANLAR ||--o{ HAYVAN_ASILARI : "asisi"
    ASI_TURLERI ||--o{ HAYVAN_ASILARI : "turu"

    HAYVANLAR ||--o{ SAHIPLENDIRME_BASVURULARI : "basvurulur"
    KULLANICILAR ||--o{ SAHIPLENDIRME_BASVURULARI : "basvurur"
    SAHIPLENDIRME_BASVURULARI ||--o| SAHIPLENDIRME_KAYITLARI : "sonuclanir"
    KULLANICILAR ||--o{ SAHIPLENDIRME_KAYITLARI : "verir_alir"
    SAHIPLENDIRME_KAYITLARI ||--o{ SAHIPLENDIRME_GUNCELLEMELERI : "takip"
    SAHIPLENDIRME_KAYITLARI ||--o{ DEGERLENDIRMELER : "puanlanir"

    HAYVANLAR ||--o{ KONUSMALAR : "hakkinda"
    SAHIPLENDIRME_BASVURULARI |o--o| KONUSMALAR : "baglanir"
    KULLANICILAR ||--o{ KONUSMALAR : "katilir"
    KONUSMALAR ||--o{ MESAJLAR : "icerir"
    MESAJLAR ||--o| BULUSMA_ONERILERI : "kart"

    KULLANICILAR ||--o{ SIKAYETLER : "sikayet_eder"
    KULLANICILAR ||--o{ ISLEM_KAYITLARI : "loglar"
    KULLANICILAR |o--o{ KARA_LISTE : "ekler"
```

`sikayetler.hedef_id`, `islem_kayitlari.hedef_id` ve `bildirimler.hedef_id` bilerek yabancı anahtar
değildir: hedef kayıt silinse ya da anonimleşse de şikayet, log ve bildirim kalır.

## Tablo özeti

| # | Tablo | Ne tutar |
| --- | --- | --- |
| 1 | `kullanicilar` | Herkes (ilan veren ve başvuran aynı tabloda); rol `kullanici` / `moderator` / `admin`. Telefon Fernet ile şifreli. |
| 2 | `kullanici_deneyimleri` | Daha önce hangi türe, kaç ay baktığı, hayvan hâlâ yanında mı. |
| 3 | `eposta_tokenlari` | E-posta doğrulama / şifre sıfırlama token'larının SHA-256 özeti. |
| 4 | `engellemeler` | Kim kimi engelledi (engellenen mesaj atamaz, başvuramaz). |
| 5 | `kara_liste` | Kalıcı engellenen e-postaların özeti; aynı e-postayla yeniden kayıt kapalı. |
| 6 | `hayvan_turleri` | Kedi, köpek, kuş... |
| 7 | `hayvanlar` | İlanın kendisi: sahip, konum, sağlık/uyum bilgisi, ilan durumu ve yayın süresi. |
| 8 | `hayvan_fotograflari` | WEBP büyük/küçük dosya kökü, kapak ve sıra. |
| 9 | `favoriler` | Kullanıcının kaydettiği ilanlar. |
| 10 | `asi_turleri` | Kuduz, karma... |
| 11 | `asi_gereklilikleri` | Hangi türe hangi aşı zorunlu ve kaç günde bir. |
| 12 | `hayvan_asilari` | Aşı karnesi; uygulayan yer serbest metin, belge varsa "belgeli". |
| 13 | `sahiplendirme_basvurulari` | Başvurular; ilan sahibi değerlendirir. Aynı hayvana tek aktif başvuru (kısmi benzersiz indeks). |
| 14 | `sahiplendirme_kayitlari` | Çift onaylı teslim (ilk onayda açılır, ikinci onayda tamamlanır). |
| 15 | `sahiplendirme_guncellemeleri` | Teslim sonrası "hayvan nasıl?" paylaşımları. |
| 16 | `degerlendirmeler` | Teslimden sonra iki tarafın birbirine 1-5 puanı. |
| 17 | `konusmalar` | Bir ilan hakkında iki kişi arasındaki yazışma; kapanınca 1 yıl sonra mesajları silinir. |
| 18 | `mesajlar` | Tek tek mesajlar; telefon/IBAN/kapora kalıbı için uyarı bayrağı. |
| 19 | `bulusma_onerileri` | Mesajlaşmadaki buluşma kartı: tarih, yer, kabul/ret. |
| 20 | `bildirimler` | Uygulama içi bildirimler (zil). |
| 21 | `sikayetler` | İlan / kullanıcı / mesaj şikayetleri ve moderatör kararı. |
| 22 | `islem_kayitlari` | Kritik işlemlerin denetim kaydı. |
| 23 | `kayitli_aramalar` | "Bu aramaya yeni ilan gelince haber ver." |

## Silinenler (PatiPortal 1'den)

`kurumlar`, `kurum_gorevlileri`, `teslim_saatleri`, `teslim_randevulari`, `acil_ihtiyaclar`,
`destek_talepleri` ve `hayvanlar.kurum_id`, `hayvan_asilari.uygulayan_kurum_id` sütunları.
