# PatiPortal – Aralık 2026 düzeltmeleri

## Kurulumdan sonra bir kez çalıştır

```bash
flask db upgrade      # destek (iletişim) konuşmaları için konusmalar.hayvan_id artık boş olabilir
flask guncelle        # mevcut veritabanını yeni sürüme taşır (birden çok kez çalıştırılabilir)
```

`flask guncelle` şunları yapar:
- Onay bekleyen ilanları yayına alır (ilanlar artık moderatör onayı beklemez).
- Kedi, köpek, kuş ve tavşan için ayrı aşı listeleri kurar (aşı karnesi türe göre).
- Örnek "Karabaş" köpek ilanını kuş ilanına çevirir: **Cıvıl (Sultan papağanı)**.
- Fotoğrafı olmayan örnek ilanlara (Pamuk, Duman, Cıvıl) Wikimedia Commons'tan fotoğraf indirir;
  anasayfa fotoğrafını `static/img/anasayfa-kediler.jpg` olarak kaydeder. İnternet yoksa atlanır
  (`--fotografsiz` ile bilerek atlanabilir).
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

Not: `tests/` altındaki moderasyon onayı testleri eski davranışı (ilk ilan onay bekler) sınıyor;
ilanlar artık doğrudan yayına girdiği için bu testler güncellenmeli.
