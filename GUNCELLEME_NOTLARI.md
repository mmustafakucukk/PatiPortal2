# Hızlı başlangıç (tek tıkla)

- **Windows:** `baslat.bat` dosyasına çift tıklayın.
- **macOS / Linux:** terminalde `./baslat.sh`

İlk çalıştırmada Python yoksa (Windows'ta winget ile) Python 3.12'yi kurar, `venv/` sanal ortamını
oluşturup kütüphaneleri indirir, `.env` dosyasını anahtarlarıyla oluşturur, veritabanını kurar,
örnek verileri ve fotoğrafları yükler, siteyi tarayıcıda açar. Sonraki açılışlarda yalnızca
eksik olanı yapar ve hızlı açılır. Durdurmak için pencerede Ctrl+C.

| Komut | Ne yapar |
|---|---|
| `baslat.bat --sifirla` | Veritabanını yedekleyip örnek verilerle baştan kurar |
| `baslat.bat --sadece-kurulum` | Kurar ama siteyi açmaz |
| `baslat.bat --test` | Test kütüphanelerini kurar, testleri çalıştırır |

(macOS/Linux'ta `./baslat.sh` ile aynı seçenekler.) Kurulum adımları `baslat.py` içindedir.

---

# PatiPortal – Aralık 2026 düzeltmeleri (2. tur)

## Bu turda değişenler
- **İlanlar yeniden moderatör onayından geçiyor.** Yeni ilan "Onay bekliyor" durumunda açılır, yalnızca
  sahibi ve moderatörler görür. Moderatör *Yönetim → İlanlar* sayfasından onaylayınca yayına girer
  (sahibine bildirim gider); reddedilen ilan düzeltilip yeniden onaya gönderilebilir.
  Moderatör/yöneticinin kendi açtığı ilanlar onay beklemez.
  Ayar: `.env` içinde `ILAN_ONAYI_ATLA=false` (varsayılan). **Eski `.env` dosyanızda `ILAN_ONAYI_ATLA=true`
  yazıyorsa `false` yapın**, yoksa ilanlar yine onaysız yayına girer.
- **Anasayfada "Yuvasını bulanlar" bölümü.** Sahiplendirilmiş hayvanlar fotoğraflı kartlarla, yuvasına
  kavuştuğu ay ile gösterilir (`GET /api/animals/yuvasini-bulanlar`). Sahiplendirilmiş hayvan yoksa
  bölüm görünmez.
- **Örnek ilanlara fotoğraf.** Fotoğraflar artık projenin içinde (`app/ornek_fotograflar/`); internetten
  indirilmez. Yeni örnekler: yayında Melek (kedi), Paşa (köpek), Pofuduk (tavşan); yuvasını bulmuş
  Minnoş (kedi) ve Karamel (köpek). Örnek Limon ilanı moderatör onayı bekliyor.

## Mevcut veritabanını güncellemek için

```bash
flask guncelle        # eksik örnek ilanları ve fotoğrafları ekler (birden çok kez çalıştırılabilir)
```

Sıfırdan kurulum: `flask seed --sifirla`

---

# PatiPortal – Aralık 2026 düzeltmeleri (1. tur)

## Kurulumdan sonra bir kez çalıştır

```bash
flask db upgrade      # destek (iletişim) konuşmaları için konusmalar.hayvan_id artık boş olabilir
flask guncelle        # mevcut veritabanını yeni sürüme taşır (birden çok kez çalıştırılabilir)
```

`flask guncelle` şunları yapar:
- Kedi, köpek, kuş ve tavşan için ayrı aşı listeleri kurar (aşı karnesi türe göre).
- Örnek "Karabaş" köpek ilanını kuş ilanına çevirir: **Cıvıl (Sultan papağanı)**.
- Fotoğrafı olmayan örnek ilanlara `app/ornek_fotograflar/` klasöründen fotoğraf ekler
  (`--fotografsiz` ile atlanabilir). Anasayfa fotoğrafı projede: `static/img/anasayfa-kediler.jpg`.
- Tamamlanmış sahiplendirmelerdeki hayvanları yeni sahibin "Hayvan bakım deneyimi"ne ekler.

Sıfırdan kurulumda `flask seed --sifirla` aynı verileri doğrudan yeni haliyle oluşturur.

## Yeni / değişen API uçları

| Uç | Açıklama |
|---|---|
| `POST /api/conversations/destek` `{metin}` | İletişim sayfası: yöneticiye mesaj (konuşma yoksa açılır) |
| `GET /api/conversations/<id>/teslim` | Sohbetteki teslim düğmesinin durumu |
| `POST /api/conversations/<id>/teslim` `{sozlesme_onay: true}` | "Teslim ettim" / "Teslim aldım" |
| `GET /api/users/<id>/public` | Yanıta `sahiplendigi_hayvanlar` eklendi |

## Teslim akışı
Sohbette buluşma önerisi kabul edilince üstte teslim şeridi çıkar. İlan sahibi "Teslim ettim",
diğer kişi "Teslim aldım" der. İlk onayla ilan rezerve olur ve hayvanlar sayfasından kalkar
(başvuru yoksa otomatik açılır, beklemedeyse onaylanır). İkinci onayla sahiplendirme tamamlanır;
hayvan yeni sahibin profilinde bakım deneyimi olarak görünür.

Not: Moderasyon onayı testleri yeniden geçiyor (ilanlar onay bekliyor).
