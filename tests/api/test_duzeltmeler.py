"""Test raporunda bulunan eksiklerin düzeltmelerini doğrulayan testler."""

import pytest

from config import VARSAYILAN_SECRET_KEY, canli_ayarlari_dogrula

ASIRI_BUYUK = 99999999999999999999


# ------------------------------------------------------------------ Sınır dışı sayılar (500 yerine 400/404)
def test_asiri_buyuk_sayilar_500_vermez(ayse_istemci, ziyaretci):
    for yol in [
        f"/api/animals/{ASIRI_BUYUK}",
        f"/api/users/{ASIRI_BUYUK}/public",
        f"/api/applications/{ASIRI_BUYUK}",
        f"/api/conversations/{ASIRI_BUYUK}/messages",
        f"/api/notifications/{ASIRI_BUYUK}/okundu",
    ]:
        assert ayse_istemci.get(yol).status_code == 404, yol

    for yol in [
        f"/api/animals?tur_id={ASIRI_BUYUK}",
        f"/api/animals?sayfa={ASIRI_BUYUK}",
        f"/api/animals?sahip_id={ASIRI_BUYUK}",
    ]:
        assert ziyaretci.get(yol).status_code == 400, yol

    for yol, govde in [
        ("/api/applications", {"animal_id": ASIRI_BUYUK, "ev_tipi": "Daire", "aciklama": "yeterince uzun açıklama", "kvkk_onay": True}),
        ("/api/conversations", {"animal_id": ASIRI_BUYUK}),
        ("/api/reports", {"hedef_tur": "ilan", "hedef_id": ASIRI_BUYUK, "neden": "spam"}),
        ("/api/adoptions/complete", {"application_id": ASIRI_BUYUK, "sozlesme_onay": True}),
    ]:
        assert ayse_istemci.post(yol, json=govde).status_code == 400, yol


def test_cok_derin_json_500_vermez(ayse_istemci):
    yanit = ayse_istemci.post("/api/animals", data=b"[" * 100000, content_type="application/json")
    assert yanit.status_code == 400


# ------------------------------------------------------------------ Profil: boş ad
@pytest.mark.parametrize("ad", ["", "   ", None, "A"])
def test_profilde_bos_ad_kabul_edilmez(ayse_istemci, ad):
    yanit = ayse_istemci.put("/api/users/me", json={"ad_soyad": ad})
    assert yanit.status_code == 400
    assert ayse_istemci.get("/api/users/me").get_json()["veri"]["ad_soyad"] == "Ayşe Kaya"


# ------------------------------------------------------------------ Şifre politikası
@pytest.mark.parametrize("sifre", ["12345678", "aaaaaaaa", "abcdefgh", "password1", "11112222"])
def test_zayif_sifreyle_kayit_olunamaz(ziyaretci, sifre):
    yanit = ziyaretci.post("/api/auth/register", json={
        "ad_soyad": "Zayıf Şifre", "email": "zayif@test.local", "sifre": sifre,
        "kvkk_onay": True, "sartlar_onay": True,
    })
    assert yanit.status_code == 400
    assert "sifre" in yanit.get_json()["alanlar"]


def test_guclu_sifreyle_kayit_olunur(ziyaretci):
    yanit = ziyaretci.post("/api/auth/register", json={
        "ad_soyad": "Güçlü Şifre", "email": "guclu@test.local", "sifre": "Kedi-Mama-2026",
        "kvkk_onay": True, "sartlar_onay": True,
    })
    assert yanit.status_code == 201


def test_yeni_sifre_da_kurallara_tabidir(app, veri):
    istemci = app.test_client()
    assert istemci.post("/api/auth/login", json={"email": "ayse@test.local", "sifre": "Test1234!"}).status_code == 200
    for yeni in ["12345678", "Test1234!"]:
        yanit = istemci.put("/api/auth/password", json={"mevcut_sifre": "Test1234!", "yeni_sifre": yeni})
        assert yanit.status_code == 400, yeni


# ------------------------------------------------------------------ Şifre değişince diğer oturumlar kapanır
def test_sifre_degisince_diger_oturumlar_kapanir(app, veri):
    a, b = app.test_client(), app.test_client()
    for c in (a, b):
        assert c.post("/api/auth/login", json={"email": "ayse@test.local", "sifre": "Test1234!"}).status_code == 200
        assert c.get("/api/auth/me").status_code == 200

    yanit = a.put("/api/auth/password", json={"mevcut_sifre": "Test1234!", "yeni_sifre": "Yeni-Sifre-77"})
    assert yanit.status_code == 200

    assert a.get("/api/auth/me").status_code == 200   # değiştiren oturum açık kalır
    assert b.get("/api/auth/me").status_code == 401   # diğer cihaz çıkış yapmış olur


def test_sifre_sifirlayinca_eski_oturum_kapanir(app, veri):
    eski = app.test_client()
    assert eski.post("/api/auth/login", json={"email": "ayse@test.local", "sifre": "Test1234!"}).status_code == 200

    token = app.test_client().post("/api/auth/sifre-sifirla-iste", json={"email": "ayse@test.local"}).get_json()["veri"]["sifirlama_tokeni"]
    sifirla = app.test_client().post("/api/auth/sifre-sifirla", json={"token": token, "yeni_sifre": "Sifirla-Yeni-55"})
    assert sifirla.status_code == 200
    assert eski.get("/api/auth/me").status_code == 401


# ------------------------------------------------------------------ E-posta gönderimi
def test_kayit_ve_sifirlama_eposta_gonderir(app, ziyaretci, veri):
    kutu = app.extensions.setdefault("eposta_kutusu", [])
    kutu.clear()

    yanit = ziyaretci.post("/api/auth/register", json={
        "ad_soyad": "Posta Testi", "email": "posta@test.local", "sifre": "Posta-Test-12",
        "kvkk_onay": True, "sartlar_onay": True,
    })
    token = yanit.get_json()["veri"]["dogrulama_tokeni"]
    assert len(kutu) == 1
    assert kutu[0]["alici"] == "posta@test.local"
    assert f"/eposta-dogrula.html?token={token}" in kutu[0]["metin"]

    ziyaretci.post("/api/auth/sifre-sifirla-iste", json={"email": "ayse@test.local"})
    assert len(kutu) == 2 and "/sifre-sifirla.html?token=" in kutu[1]["metin"]

    # Kayıtlı olmayan adrese e-posta gitmez, yanıt yine aynıdır (hesap varlığı sızmaz)
    bilinmeyen = ziyaretci.post("/api/auth/sifre-sifirla-iste", json={"email": "yok@test.local"})
    assert bilinmeyen.status_code == 200 and len(kutu) == 2


def test_dogrulama_yeniden_gonder_eposta_yollar(app, elif_istemci):
    kutu = app.extensions.setdefault("eposta_kutusu", [])
    kutu.clear()
    assert elif_istemci.post("/api/auth/eposta-dogrula-gonder").status_code == 200
    assert len(kutu) == 1 and kutu[0]["alici"] == "elif@test.local"


# ------------------------------------------------------------------ Güvenlik başlıkları ve oturum ucu
def test_guvenlik_basliklari(ziyaretci):
    for yol in ["/", "/api/health", "/giris.html"]:
        h = ziyaretci.get(yol).headers
        assert "script-src 'self'" in h["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
        assert h["X-Content-Type-Options"] == "nosniff"
        assert h["X-Frame-Options"] == "DENY"
        assert h["Referrer-Policy"]
    assert ziyaretci.get("/api/health").headers["Cache-Control"] == "no-store"


def test_oturum_ucu_ziyaretciye_401_vermez(ziyaretci, ayse_istemci):
    anonim = ziyaretci.get("/api/auth/oturum")
    assert anonim.status_code == 200 and anonim.get_json()["veri"] is None
    giris = ayse_istemci.get("/api/auth/oturum").get_json()["veri"]
    assert giris["email"] == "ayse@test.local"


# ------------------------------------------------------------------ Canlı ayar doğrulaması
def test_canli_ayarlari_dogrula():
    iyi = {
        "SECRET_KEY": "x" * 40, "SQLALCHEMY_DATABASE_URI": "postgresql://a/b",
        "FERNET_KEY": "k", "SITE_URL": "https://patiportal.example",
    }
    canli_ayarlari_dogrula(iyi)  # hata vermemeli

    for bozuk in [
        {**iyi, "SECRET_KEY": VARSAYILAN_SECRET_KEY},
        {**iyi, "SECRET_KEY": "kisa"},
        {**iyi, "SQLALCHEMY_DATABASE_URI": None},
        {**iyi, "FERNET_KEY": None},
        {**iyi, "SITE_URL": "http://patiportal.example"},
    ]:
        with pytest.raises(RuntimeError):
            canli_ayarlari_dogrula(bozuk)


# ------------------------------------------------------------------ Küçük API düzeltmeleri
def test_mesaj_sikayetini_yalniz_konusma_taraflari_yapabilir(ilan_ekle, mehmet_istemci, zeynep_istemci, ayse_istemci, veri):
    ilan = ilan_ekle()
    assert mehmet_istemci.post("/api/applications", json={
        "animal_id": ilan, "ev_tipi": "Daire", "aciklama": "Evim uygun, bakabilirim.", "kvkk_onay": True,
    }).status_code == 201
    konusma = mehmet_istemci.get("/api/conversations").get_json()["veri"][0]["id"]
    mesaj = mehmet_istemci.post(f"/api/conversations/{konusma}/messages", json={"metin": "Merhaba"}).get_json()["veri"]["id"]

    govde = {"hedef_tur": "mesaj", "hedef_id": mesaj, "neden": "spam"}
    assert zeynep_istemci.post("/api/reports", json=govde).status_code == 404   # konuşmada olmayan kişi
    assert ayse_istemci.post("/api/reports", json=govde).status_code == 201     # ilan sahibi (taraf)


def test_kayitli_arama_filtresi_boyut_siniri(ayse_istemci):
    buyuk = ayse_istemci.post("/api/kayitli-aramalar", json={"ad": "x", "filtre": {"a": "B" * 5000}})
    assert buyuk.status_code == 400
    normal = ayse_istemci.post("/api/kayitli-aramalar", json={"ad": "Konya", "filtre": {"sehir": "Konya"}})
    assert normal.status_code == 201


def test_basvuruda_ev_tipine_html_yazilamaz(ilan_ekle, mehmet_istemci):
    ilan = ilan_ekle()
    yanit = mehmet_istemci.post("/api/applications", json={
        "animal_id": ilan, "ev_tipi": "<script>alert(1)</script>", "aciklama": "yeterince uzun açıklama", "kvkk_onay": True,
    })
    assert yanit.status_code == 400


# ------------------------------------------------------------------ İlan onayını atlama ayarı
def _ilan_govdesi(veri):
    return {"ad": "Yeni Dost", "tur_id": veri.kedi_id, "cinsiyet": "erkek", "sehir": "Konya", "yaklasik_yas_ay": 6}


def test_ilan_onayi_varsayilan_olarak_gerekli(mehmet_istemci, ziyaretci, veri):
    yanit = mehmet_istemci.post("/api/animals", json=_ilan_govdesi(veri))
    assert yanit.status_code == 201
    assert yanit.get_json()["veri"]["durum"] == "onay_bekliyor"
    assert ziyaretci.get(f"/api/animals/{yanit.get_json()['veri']['id']}").status_code == 404


def test_ilan_onayi_atlanirsa_ilan_herkese_gorunur(app, mehmet_istemci, zeynep_istemci, ziyaretci, veri):
    app.config["ILAN_ONAYI_ATLA"] = True
    yanit = mehmet_istemci.post("/api/animals", json=_ilan_govdesi(veri))
    assert yanit.status_code == 201
    ilan = yanit.get_json()["veri"]
    assert ilan["durum"] == "yayinda"

    # Giriş yapmamış ve başka bir kullanıcı ilanı listede ve detayda görür
    for istemci in (ziyaretci, zeynep_istemci):
        liste = istemci.get("/api/animals").get_json()["veri"]["kayitlar"]
        assert ilan["id"] in [h["id"] for h in liste]
        assert istemci.get(f"/api/animals/{ilan['id']}").status_code == 200


def test_ilan_onayi_atlanirsa_taslak_yine_yayinlanmaz(app, mehmet_istemci, ziyaretci, veri):
    app.config["ILAN_ONAYI_ATLA"] = True
    yanit = mehmet_istemci.post("/api/animals", json={**_ilan_govdesi(veri), "taslak": True})
    assert yanit.get_json()["veri"]["durum"] == "taslak"
    assert ziyaretci.get(f"/api/animals/{yanit.get_json()['veri']['id']}").status_code == 404


# ------------------------------------------------------------------ Moderatör onayı akışı
def test_onay_bekleyen_ilan_tekrar_onaya_gonderilemez(mehmet_istemci, veri):
    ilan = mehmet_istemci.post("/api/animals", json=_ilan_govdesi(veri)).get_json()["veri"]
    assert ilan["durum"] == "onay_bekliyor"
    assert mehmet_istemci.post(f"/api/animals/{ilan['id']}/yayinla").status_code == 409


def test_taslak_ve_reddedilen_ilan_onaya_gider(mehmet_istemci, moderator_istemci, ziyaretci, veri):
    taslak = mehmet_istemci.post("/api/animals", json={**_ilan_govdesi(veri), "taslak": True}).get_json()["veri"]
    gonder = mehmet_istemci.post(f"/api/animals/{taslak['id']}/yayinla")
    assert gonder.status_code == 200 and gonder.get_json()["veri"]["durum"] == "onay_bekliyor"

    red = moderator_istemci.put(f"/api/moderation/animals/{taslak['id']}/reddet", json={"not_metni": "Fotoğraf ekleyin"})
    assert red.get_json()["veri"]["durum"] == "reddedildi"
    tekrar = mehmet_istemci.post(f"/api/animals/{taslak['id']}/yayinla")
    assert tekrar.get_json()["veri"]["durum"] == "onay_bekliyor"
    assert ziyaretci.get(f"/api/animals/{taslak['id']}").status_code == 404

    onay = moderator_istemci.put(f"/api/moderation/animals/{taslak['id']}/onayla", json={})
    assert onay.get_json()["veri"]["durum"] == "yayinda"
    assert ziyaretci.get(f"/api/animals/{taslak['id']}").status_code == 200


def test_moderatorun_kendi_ilani_onay_beklemez(moderator_istemci, veri):
    yanit = moderator_istemci.post("/api/animals", json=_ilan_govdesi(veri))
    assert yanit.status_code == 201
    assert yanit.get_json()["veri"]["durum"] == "yayinda"


def test_yuvasini_bulanlar_herkese_acik(ziyaretci):
    yanit = ziyaretci.get("/api/animals/yuvasini-bulanlar?limit=50")
    assert yanit.status_code == 200
    veri = yanit.get_json()["veri"]
    assert isinstance(veri["kayitlar"], list) and "toplam" in veri
    assert all(h["durum"] == "sahiplendirildi" for h in veri["kayitlar"])
