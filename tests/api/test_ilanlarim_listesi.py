"""GET /api/animals/benim: yuvasını bulan ilanlar sona gider ve aktif=1 ile gizlenebilir."""

from app.sabitler import IlanDurumu


def _adlar(yanit):
    assert yanit.status_code == 200
    return [h["ad"] for h in yanit.get_json()["veri"]["kayitlar"]]


def test_sahiplendirilenler_sona_gider_ve_aktifle_gizlenir(ayse_istemci, ilan_ekle):
    ilan_ekle(ad="Bulmus", durum=IlanDurumu.SAHIPLENDIRILDI)  # en eski kayıt
    ilan_ekle(ad="Aktif1")
    ilan_ekle(ad="Aktif2", durum=IlanDurumu.REZERVE)

    hepsi = _adlar(ayse_istemci.get("/api/animals/benim"))
    assert hepsi[-1] == "Bulmus" and set(hepsi) >= {"Aktif1", "Aktif2", "Bulmus"}

    aktif = _adlar(ayse_istemci.get("/api/animals/benim?aktif=1"))
    assert "Bulmus" not in aktif and {"Aktif1", "Aktif2"} <= set(aktif)

    # Açıkça durum seçilirse o durum gelir
    assert _adlar(ayse_istemci.get("/api/animals/benim?durum=sahiplendirildi")) == ["Bulmus"]
