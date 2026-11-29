"""PatiPortal 2 uçtan uca API ve güvenlik testleri."""

from datetime import datetime, timedelta, timezone
from io import BytesIO

from PIL import Image

from app.extensions import db
from app.models import Hayvan, KullaniciDeneyimi
from app.sabitler import (
    BasvuruDurumu,
    BulusmaDurumu,
    IlanDurumu,
    SahiplendirmeDurumu,
    SikayetDurumu,
)


def _sahte_resim():
    tampon = BytesIO()
    Image.new("RGB", (64, 64), (120, 180, 200)).save(tampon, format="PNG")
    tampon.seek(0)
    return (tampon, "pati.png")


# ------------------------------------------------------------------ 1. Auth, e-posta doğrulama, şifre sıfırlama
def test_kayit_dogrulama_ve_sifre_sifirlama(ziyaretci, veri):
    # Kullanım şartları onayı olmadan kayıt olamaz
    eksik = ziyaretci.post(
        "/api/auth/register",
        json={
            "ad_soyad": "Can Yıldız",
            "email": "can@test.local",
            "sehir": "Konya",
            "sifre": "GucluSifre123",
            "kvkk_onay": True,
            "sartlar_onay": False,
        },
    )
    assert eksik.status_code == 400
    assert "sartlar_onay" in eksik.get_json()["alanlar"]

    # Geçersiz şehir reddedilir
    gecersiz_sehir = ziyaretci.post(
        "/api/auth/register",
        json={
            "ad_soyad": "Can Yıldız",
            "email": "can@test.local",
            "sehir": "OlmayanSehir",
            "sifre": "GucluSifre123",
            "kvkk_onay": True,
            "sartlar_onay": True,
        },
    )
    assert gecersiz_sehir.status_code == 400

    # Geçerli kayıt otomatik oturum açar ve doğrulama token'ı üretir
    kayit = ziyaretci.post(
        "/api/auth/register",
        json={
            "ad_soyad": "Can Yıldız",
            "email": "can@test.local",
            "telefon": "05551234567",
            "sehir": "Konya",
            "sifre": "GucluSifre123",
            "kvkk_onay": True,
            "sartlar_onay": True,
        },
    )
    assert kayit.status_code == 201
    token = kayit.get_json()["veri"]["dogrulama_tokeni"]
    assert kayit.get_json()["veri"]["eposta_dogrulandi"] is False

    # E-posta doğrulanmadan ilan açılamaz
    assert ziyaretci.post(
        "/api/animals",
        json={"ad": "Limon", "tur_id": veri.kedi_id, "cinsiyet": "disi", "sehir": "Konya"},
    ).status_code == 403

    # Token ile doğrulama
    assert ziyaretci.post("/api/auth/eposta-dogrula", json={"token": token}).status_code == 200
    assert ziyaretci.get("/api/auth/me").get_json()["veri"]["eposta_dogrulandi"] is True

    # Şifre sıfırlama akışı
    ziyaretci.post("/api/auth/logout")
    istek = ziyaretci.post("/api/auth/sifre-sifirla-iste", json={"email": "can@test.local"})
    assert istek.status_code == 200
    sifirlama_tokeni = istek.get_json()["veri"]["sifirlama_tokeni"]

    assert ziyaretci.post(
        "/api/auth/sifre-sifirla",
        json={"token": sifirlama_tokeni, "yeni_sifre": "YeniGuclu123"},
    ).status_code == 200
    assert ziyaretci.post(
        "/api/auth/login", json={"email": "can@test.local", "sifre": "YeniGuclu123"}
    ).status_code == 200


# ------------------------------------------------------------------ 2. Profil, deneyimler, herkese açık profil, KVKK
def test_profil_deneyim_ve_herkese_acik_gizlilik(app, ayse_istemci, admin_istemci, ziyaretci, veri):
    guncel = ayse_istemci.put(
        "/api/users/me",
        json={"sehir": "Ankara", "ilce": "Çankaya", "hakkinda": "Hayvanseverim."},
    )
    assert guncel.status_code == 200
    assert guncel.get_json()["veri"]["sehir"] == "Ankara"

    # Deneyim ekle (Kuş türüyle)
    deneyim = ayse_istemci.post(
        "/api/users/me/deneyimler",
        json={"hayvan_turu_id": veri.kus_id, "sure_ay": 18, "hala_yaninda": True},
    )
    assert deneyim.status_code == 201
    deneyim_id = deneyim.get_json()["veri"]["id"]

    # Herkese açık profilde e-posta/telefon ASLA yok ve soyad kısaltılmış
    acik = ziyaretci.get(f"/api/users/{veri.ayse_id}/public")
    assert acik.status_code == 200
    p = acik.get_json()["veri"]
    assert p["ad"] == "Ayşe K."
    assert "email" not in p and "telefon" not in p
    assert len(p["deneyimler"]) == 1

    # Hayvan türü silinirken deneyim kaydı diger_tur'a çevrilir (RESTRICT patlamaz)
    assert admin_istemci.delete(f"/api/hayvan-turleri/{veri.kus_id}").status_code == 200
    with app.app_context():
        d = db.session.get(KullaniciDeneyimi, deneyim_id)
        assert d.hayvan_turu_id is None
        assert d.diger_tur == "Kuş"


# ------------------------------------------------------------------ 3. İlan yaşam döngüsü, moderasyon, fotoğraf, aşı
def test_ilan_sahiplik_yetkisi_foto_ve_asi(
    ayse_istemci, mehmet_istemci, moderator_istemci, elif_istemci, veri
):
    # E-postası doğrulanmamış kullanıcı ilan açamaz
    assert elif_istemci.post(
        "/api/animals",
        json={"ad": "Misket", "tur_id": veri.kedi_id, "cinsiyet": "erkek", "sehir": "Konya"},
    ).status_code == 403

    # Yeni kullanıcının ilk ilanı onay_bekliyor düşer
    olustur = ayse_istemci.post(
        "/api/animals",
        json={
            "ad": "Misket",
            "tur_id": veri.kedi_id,
            "cinsiyet": "erkek",
            "sehir": "Konya",
            "ilce": "Selçuklu",
            "acil": True,
        },
    )
    assert olustur.status_code == 201
    ilan_id = olustur.get_json()["veri"]["id"]
    assert olustur.get_json()["veri"]["durum"] == IlanDurumu.ONAY_BEKLIYOR

    # Başkası ve moderatör başkasının ilanını düzenleyemez
    assert mehmet_istemci.put(f"/api/animals/{ilan_id}", json={"ad": "Hack"}).status_code == 403
    assert moderator_istemci.put(f"/api/animals/{ilan_id}", json={"ad": "Hack"}).status_code == 403

    # Moderatör ilanı onaylar → yayinda
    onay = moderator_istemci.put(f"/api/moderation/animals/{ilan_id}/onayla", json={})
    assert onay.status_code == 200
    assert onay.get_json()["veri"]["durum"] == IlanDurumu.YAYINDA

    # Fotoğraf yükleme (sadece sahip)
    foto_yasak = mehmet_istemci.post(
        f"/api/animals/{ilan_id}/photos",
        data={"fotograflar": _sahte_resim()},
        content_type="multipart/form-data",
    )
    assert foto_yasak.status_code == 403

    foto = ayse_istemci.post(
        f"/api/animals/{ilan_id}/photos",
        data={"fotograflar": _sahte_resim()},
        content_type="multipart/form-data",
    )
    assert foto.status_code == 201
    assert foto.get_json()["veri"][0]["kapak_mi"] is True

    # Aşı ekleme (uygulayan_yer serbest metin + otomatik sonraki_tarih)
    asi = ayse_istemci.post(
        f"/api/animals/{ilan_id}/vaccinations",
        json={"asi_turu_id": veri.karma_id, "uygulayan_yer": "Güneş Veteriner Kliniği"},
    )
    assert asi.status_code == 201
    assert asi.get_json()["veri"]["uygulayan_yer"] == "Güneş Veteriner Kliniği"
    assert asi.get_json()["veri"]["belgeli"] is False
    assert asi.get_json()["veri"]["sonraki_tarih"] is not None

    # Listeleme filtresi (şehir + acil)
    liste = mehmet_istemci.get("/api/animals?sehir=Konya&acil=true")
    assert liste.status_code == 200
    assert any(h["id"] == ilan_id for h in liste.get_json()["veri"]["kayitlar"])


# ------------------------------------------------------------------ 4. Başvuru, telefon gizliliği, mesaj, buluşma, çift onay, değerlendirme
def test_uctan_uca_basvuru_mesaj_cift_onay_ve_degerlendirme(
    app, ayse_istemci, mehmet_istemci, zeynep_istemci, veri, ilan_ekle
):
    ilan_id = ilan_ekle(sahip_id=veri.ayse_id, ad="Fındık")

    # Kendi ilanına başvuramaz
    assert ayse_istemci.post(
        "/api/applications",
        json={
            "animal_id": ilan_id,
            "ev_tipi": "Daire",
            "aciklama": "Kendi ilanım için test açıklaması.",
            "kvkk_onay": True,
        },
    ).status_code == 400

    # Mehmet ve Zeynep başvurur
    b_mehmet = mehmet_istemci.post(
        "/api/applications",
        json={
            "animal_id": ilan_id,
            "ev_tipi": "Bahçeli ev",
            "evde_cocuk_var": False,
            "aciklama": "Fındık için çok uygun bir evimiz var.",
            "kvkk_onay": True,
        },
    )
    assert b_mehmet.status_code == 201
    b1_id = b_mehmet.get_json()["veri"]["id"]

    # Aynı ilana ikinci aktif başvuru 409
    assert mehmet_istemci.post(
        "/api/applications",
        json={
            "animal_id": ilan_id,
            "ev_tipi": "Daire",
            "aciklama": "Tekrar başvuruyorum bakalım ne olacak.",
            "kvkk_onay": True,
        },
    ).status_code == 409

    b_zeynep = zeynep_istemci.post(
        "/api/applications",
        json={
            "animal_id": ilan_id,
            "ev_tipi": "Daire",
            "aciklama": "Ben de Fındık'a iyi bakabilirim.",
            "kvkk_onay": True,
        },
    )
    assert b_zeynep.status_code == 201
    b2_id = b_zeynep.get_json()["veri"]["id"]

    # Onaydan önce telefon SIZMAZ
    detay_once = ayse_istemci.get(f"/api/applications/{b1_id}").get_json()["veri"]
    assert "telefon" not in detay_once["basvuran"]
    assert "telefon" not in detay_once["sahip"]

    # Başkası (Mehmet) onaylayamaz
    assert mehmet_istemci.put(f"/api/applications/{b1_id}/onayla").status_code == 403

    # Ayşe Mehmet'i onaylar → ilan rezerve, Zeynep'in başvurusu ilan_kapandi, telefon açılır
    onay = ayse_istemci.put(f"/api/applications/{b1_id}/onayla")
    assert onay.status_code == 200
    v = onay.get_json()["veri"]
    assert v["durum"] == BasvuruDurumu.ONAYLANDI
    assert v["hayvan"]["durum"] == IlanDurumu.REZERVE
    assert v["basvuran"]["telefon"] == "05554445566"
    assert v["sahip"]["telefon"] == "05551112233"

    zeynep_durum = zeynep_istemci.get(f"/api/applications/{b2_id}").get_json()["veri"]
    assert zeynep_durum["durum"] == BasvuruDurumu.ILAN_KAPANDI

    # Konuşma + mesaj + dolandırıcılık uyarısı + buluşma önerisi
    konusmalar = mehmet_istemci.get("/api/conversations").get_json()["veri"]
    assert len(konusmalar) == 1
    konusma_id = konusmalar[0]["id"]

    uyarili = mehmet_istemci.post(
        f"/api/conversations/{konusma_id}/messages",
        json={"metin": "Kapora olarak TR330006100519786457841326 hesabına gönderelim mi?"},
    )
    assert uyarili.status_code == 201
    assert uyarili.get_json()["veri"]["uyari_var"] is True

    yarin = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=2)).isoformat(timespec="minutes")
    bulusma_msj = mehmet_istemci.post(
        f"/api/conversations/{konusma_id}/bulusma",
        json={"tarih_saat": yarin, "yer": "Kültürpark Girişi", "not_metni": "Taşıma kutusuyla geleceğim."},
    )
    assert bulusma_msj.status_code == 201
    bulusma_id = bulusma_msj.get_json()["veri"]["bulusma"]["id"]

    # Kendi önerisini kabul edemez, Ayşe kabul eder
    assert mehmet_istemci.put(f"/api/bulusmalar/{bulusma_id}/kabul").status_code == 403
    kabul = ayse_istemci.put(f"/api/bulusmalar/{bulusma_id}/kabul")
    assert kabul.status_code == 200
    assert kabul.get_json()["veri"]["durum"] == BulusmaDurumu.KABUL_EDILDI

    # Çift onaylı teslim: 1. onay (Ayşe) → onay_bekliyor
    onay1 = ayse_istemci.post(
        "/api/adoptions/complete",
        json={"application_id": b1_id, "sozlesme_onay": True, "teslim_notu": "Aşı karnesi verildi."},
    )
    assert onay1.status_code == 201
    kayit_id = onay1.get_json()["veri"]["id"]
    assert onay1.get_json()["veri"]["durum"] == SahiplendirmeDurumu.ONAY_BEKLIYOR

    # Aynı taraf ikinci kez onaylayamaz
    assert ayse_istemci.post(
        "/api/adoptions/complete",
        json={"application_id": b1_id, "sozlesme_onay": True},
    ).status_code == 409

    # 2. onay (Mehmet) → tamamlandi ve ilan sahiplendirildi
    onay2 = mehmet_istemci.post(
        "/api/adoptions/complete",
        json={"application_id": b1_id, "sozlesme_onay": True},
    )
    assert onay2.status_code == 200
    assert onay2.get_json()["veri"]["durum"] == SahiplendirmeDurumu.TAMAMLANDI

    with app.app_context():
        assert db.session.get(Hayvan, ilan_id).durum == IlanDurumu.SAHIPLENDIRILDI

    # Teslim sonrası takip güncellemesi (sadece yeni sahip)
    assert ayse_istemci.post(
        f"/api/adoptions/{kayit_id}/guncellemeler",
        json={"metin": "Ben eski sahibim, yazamam."},
    ).status_code == 403
    guncelleme = mehmet_istemci.post(
        f"/api/adoptions/{kayit_id}/guncellemeler",
        json={"metin": "Fındık yeni evine hemen alıştı, çok mutlu!"},
    )
    assert guncelleme.status_code == 201

    # Karşılıklı değerlendirme (1–5 puan + profil puanı güncellenir)
    assert zeynep_istemci.post(
        f"/api/adoptions/{kayit_id}/degerlendirme", json={"puan": 5, "yorum": "Taraf değilim."}
    ).status_code == 403

    assert mehmet_istemci.post(
        f"/api/adoptions/{kayit_id}/degerlendirme", json={"puan": 5, "yorum": "Çok ilgiliydi."}
    ).status_code == 201
    assert mehmet_istemci.post(
        f"/api/adoptions/{kayit_id}/degerlendirme", json={"puan": 4}
    ).status_code == 409

    ayse_profil = mehmet_istemci.get(f"/api/users/{veri.ayse_id}/public").get_json()["veri"]
    assert ayse_profil["puan_ortalamasi"] == 5.0
    assert ayse_profil["puan_sayisi"] == 1


# ------------------------------------------------------------------ 5. Engelleme, favori, kayıtlı arama, bildirim, şikayet, kara liste, stats, audit
def test_engelleme_favori_moderasyon_ve_denetim(
    ayse_istemci, mehmet_istemci, moderator_istemci, admin_istemci, ziyaretci, veri, ilan_ekle
):
    ilan_id = ilan_ekle(sahip_id=veri.ayse_id, ad="Duman")

    # Engelleme: Ayşe Mehmet'i engeller → Mehmet başvuramaz ve konuşma başlatamaz
    assert ayse_istemci.post(f"/api/users/{veri.mehmet_id}/engelle").status_code == 201
    assert mehmet_istemci.post(
        "/api/applications",
        json={
            "animal_id": ilan_id,
            "ev_tipi": "Daire",
            "aciklama": "Engelli başvuru denemesi uzun metin.",
            "kvkk_onay": True,
        },
    ).status_code == 403
    assert mehmet_istemci.post("/api/conversations", json={"animal_id": ilan_id}).status_code == 403
    assert ayse_istemci.delete(f"/api/users/{veri.mehmet_id}/engelle").status_code == 200

    # Favori + kayıtlı arama
    assert mehmet_istemci.post(f"/api/animals/{ilan_id}/favori").status_code == 201
    assert len(mehmet_istemci.get("/api/favoriler").get_json()["veri"]) == 1
    assert mehmet_istemci.delete(f"/api/animals/{ilan_id}/favori").status_code == 200

    arama = mehmet_istemci.post(
        "/api/kayitli-aramalar",
        json={"ad": "Konya Kedileri", "filtre": {"sehir": "Konya", "tur_id": veri.kedi_id}},
    )
    assert arama.status_code == 201
    arama_id = arama.get_json()["veri"]["id"]
    assert mehmet_istemci.delete(f"/api/kayitli-aramalar/{arama_id}").status_code == 200

    # Şikayet → moderatör sonuçlandırır + ilanı kaldırır
    sikayet = mehmet_istemci.post(
        "/api/reports",
        json={"hedef_tur": "ilan", "hedef_id": ilan_id, "neden": "satis_ucret", "aciklama": "Ücret istendi."},
    )
    assert sikayet.status_code == 201
    sikayet_id = sikayet.get_json()["veri"]["id"]

    sonuc = moderator_istemci.put(
        f"/api/reports/{sikayet_id}",
        json={"durum": SikayetDurumu.SONUCLANDI.value, "karar": "İlan kaldırıldı."},
    )
    assert sonuc.status_code == 200
    assert moderator_istemci.put(
        f"/api/moderation/animals/{ilan_id}/kaldir", json={"not_metni": "Ücretli satış yasaktır."}
    ).status_code == 200

    # Ayşe'ye ilan kaldırıldı bildirimi düşmüş olmalı
    bildirimler = ayse_istemci.get("/api/notifications").get_json()["veri"]
    assert bildirimler["okunmamis_sayisi"] >= 1
    assert ayse_istemci.put("/api/notifications/hepsi-okundu").status_code == 200

    # Askıya alma + kara liste → aynı e-posta ile yeniden kayıt engellenir
    aski = moderator_istemci.put(
        f"/api/moderation/users/{veri.zeynep_id}/askiya-al",
        json={"neden": "Kural ihlali", "kara_listeye_ekle": True},
    )
    assert aski.status_code == 200
    assert ziyaretci.post(
        "/api/auth/register",
        json={
            "ad_soyad": "Zeynep Yeni",
            "email": "zeynep@test.local",
            "sehir": "Konya",
            "sifre": "GucluSifre123",
            "kvkk_onay": True,
            "sartlar_onay": True,
        },
    ).status_code == 403

    # İstatistikler ve işlem kayıtları
    assert ziyaretci.get("/api/stats/public").status_code == 200
    assert moderator_istemci.get("/api/stats").status_code == 200
    assert moderator_istemci.get("/api/audit-logs").status_code == 403
    loglar = admin_istemci.get("/api/audit-logs?limit=10")
    assert loglar.status_code == 200
    assert loglar.get_json()["veri"]["sayfalama"]["toplam"] >= 1