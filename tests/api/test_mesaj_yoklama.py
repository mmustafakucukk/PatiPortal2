"""Akıllı yoklama: GET /api/conversations/<id>/messages?sonra_id=N yalnızca yeni mesajları döner."""

from datetime import datetime, timedelta, timezone

import pytest


@pytest.fixture(autouse=True)
def _yazma_durumu_temizle():
    from app.services import yazma_durumu

    with yazma_durumu._kilit:
        yazma_durumu._kayitlar.clear()
    yield
    with yazma_durumu._kilit:
        yazma_durumu._kayitlar.clear()


@pytest.fixture
def konusma(ilan_ekle, mehmet_istemci):
    """Ayşe'nin ilanı için Mehmet'in başvurusuyla açılmış konuşma; konuşma id'sini döner."""
    ilan = ilan_ekle()
    yanit = mehmet_istemci.post("/api/applications", json={
        "animal_id": ilan, "ev_tipi": "Daire", "aciklama": "Evim uygun, bakabilirim.", "kvkk_onay": True,
    })
    assert yanit.status_code == 201
    return mehmet_istemci.get("/api/conversations").get_json()["veri"][0]["id"]


def _yoklama(istemci, konusma_id, sonra_id):
    return istemci.get(f"/api/conversations/{konusma_id}/messages?sonra_id={sonra_id}")


def test_yeni_mesaj_yoksa_bos_doner(mehmet_istemci, konusma):
    yanit = _yoklama(mehmet_istemci, konusma, 10**6)
    veri = yanit.get_json()["veri"]
    assert yanit.status_code == 200
    assert veri["kayitlar"] == [] and veri["son_id"] == 10**6 and veri["devami_var"] is False


def test_yalnizca_sonra_gelen_mesajlar_doner(mehmet_istemci, ayse_istemci, konusma):
    ilk = mehmet_istemci.post(f"/api/conversations/{konusma}/messages", json={"metin": "Merhaba"}).get_json()["veri"]["id"]

    # Ayşe sohbet açıkken yoklar: baştan itibaren her şeyi alır
    hepsi = _yoklama(ayse_istemci, konusma, 0).get_json()["veri"]
    assert [m["metin"] for m in hepsi["kayitlar"]][-1] == "Merhaba" and hepsi["son_id"] == ilk

    # Yeni bir şey yok
    assert _yoklama(ayse_istemci, konusma, ilk).get_json()["veri"]["kayitlar"] == []

    # Mehmet ikinci mesajı atar: Ayşe'nin bir sonraki yoklaması yalnızca onu getirir
    ikinci = mehmet_istemci.post(f"/api/conversations/{konusma}/messages", json={"metin": "Müsait misiniz?"}).get_json()["veri"]["id"]
    yeni = _yoklama(ayse_istemci, konusma, ilk).get_json()["veri"]
    assert [m["metin"] for m in yeni["kayitlar"]] == ["Müsait misiniz?"]
    assert yeni["son_id"] == ikinci


def test_yoklama_yalniz_konusma_taraflarina_acik(zeynep_istemci, ziyaretci, konusma):
    assert _yoklama(zeynep_istemci, konusma, 0).status_code in (403, 404)
    assert _yoklama(ziyaretci, konusma, 0).status_code == 401


@pytest.mark.parametrize("deger", ["-1", "abc", "99999999999999999999", "1.5"])
def test_gecersiz_sonra_id_reddedilir(mehmet_istemci, konusma, deger):
    assert _yoklama(mehmet_istemci, konusma, deger).status_code == 400


def test_bulusma_durumu_yoklamada_gorunur(mehmet_istemci, ayse_istemci, konusma):
    gelecek = (datetime.now(timezone.utc) + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%S")
    oneri = mehmet_istemci.post(f"/api/conversations/{konusma}/bulusma", json={"tarih_saat": gelecek, "yer": "Kent Parkı"}).get_json()["veri"]
    bulusma_id = str(oneri["bulusma"]["id"])

    once = _yoklama(ayse_istemci, konusma, oneri["id"]).get_json()["veri"]
    assert once["bulusmalar"][bulusma_id] == "onerildi"

    assert ayse_istemci.put(f"/api/bulusmalar/{bulusma_id}/kabul").status_code == 200
    sonra = _yoklama(mehmet_istemci, konusma, oneri["id"]).get_json()["veri"]
    assert sonra["bulusmalar"][bulusma_id] == "kabul_edildi"
    assert sonra["kayitlar"] == []  # yeni mesaj yok; arayüz durum değişikliğini buradan anlar


def test_normal_sayfali_liste_degismedi(mehmet_istemci, konusma):
    mehmet_istemci.post(f"/api/conversations/{konusma}/messages", json={"metin": "Merhaba"})
    veri = mehmet_istemci.get(f"/api/conversations/{konusma}/messages").get_json()["veri"]
    assert "sayfalama" in veri and veri["kayitlar"][-1]["metin"] == "Merhaba"


# ------------------------------------------------------------------ "Yazıyor…" göstergesi
def _yaziyor_mu(istemci, konusma_id):
    return _yoklama(istemci, konusma_id, 10**6).get_json()["veri"]["karsi_yaziyor"]


def test_yaziyor_gostergesi_karsi_tarafa_gorunur(mehmet_istemci, ayse_istemci, konusma):
    assert _yaziyor_mu(ayse_istemci, konusma) is False

    assert mehmet_istemci.post(f"/api/conversations/{konusma}/yaziyor").status_code == 200
    assert _yaziyor_mu(ayse_istemci, konusma) is True    # karşı taraf görür
    assert _yaziyor_mu(mehmet_istemci, konusma) is False  # yazan kendi göstergesini görmez


def test_mesaj_gonderilince_yaziyor_kapanir(mehmet_istemci, ayse_istemci, konusma):
    mehmet_istemci.post(f"/api/conversations/{konusma}/yaziyor")
    assert _yaziyor_mu(ayse_istemci, konusma) is True
    mehmet_istemci.post(f"/api/conversations/{konusma}/messages", json={"metin": "Merhaba"})
    assert _yaziyor_mu(ayse_istemci, konusma) is False


def test_yaziyor_bilgisi_zamanla_sona_erer(monkeypatch, mehmet_istemci, ayse_istemci, konusma):
    from app.services import yazma_durumu

    an = [1000.0]
    monkeypatch.setattr(yazma_durumu, "_simdi", lambda: an[0])
    mehmet_istemci.post(f"/api/conversations/{konusma}/yaziyor")
    an[0] += yazma_durumu.YAZIYOR_SURESI_SN - 0.5
    assert _yaziyor_mu(ayse_istemci, konusma) is True
    an[0] += 1
    assert _yaziyor_mu(ayse_istemci, konusma) is False


def test_yaziyor_yalniz_taraflara_acik(zeynep_istemci, ziyaretci, ayse_istemci, konusma):
    assert zeynep_istemci.post(f"/api/conversations/{konusma}/yaziyor").status_code in (403, 404)
    assert ziyaretci.post(f"/api/conversations/{konusma}/yaziyor").status_code == 401
    assert _yaziyor_mu(ayse_istemci, konusma) is False


def test_engelli_veya_kapali_konusmada_yaziyor_yok_sayilir(mehmet_istemci, ayse_istemci, konusma, veri):
    ayse_istemci.post(f"/api/users/{veri.mehmet_id}/engelle")
    assert mehmet_istemci.post(f"/api/conversations/{konusma}/yaziyor").status_code == 200  # hata sızdırmaz
    assert _yaziyor_mu(ayse_istemci, konusma) is False