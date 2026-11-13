"""scripts/kvkk_temizlik.py: saklama süresi dolan kişisel verilerin silinmesi / anonimleştirilmesi."""

from datetime import timedelta

import pytest
from sqlalchemy import func

from app.extensions import db
from app.models import (
    Bildirim, BulusmaOnerisi, EpostaTokeni, IslemKaydi, Konusma, Mesaj, SahiplendirmeBasvurusu, simdi,
)
from app.sabitler import BasvuruDurumu, Islem, MesajTuru, TokenTuru
from scripts.kvkk_temizlik import ANONIM_METIN, temizle


def _say(model):
    return db.session.scalar(db.select(func.count()).select_from(model))


@pytest.fixture
def eski_veriler(oturum, kullanici_yap, hayvan_yap):
    zaman = simdi()
    once = lambda gun: zaman - timedelta(days=gun)  # noqa: E731
    sahip, a, b, c = (kullanici_yap() for _ in range(4))
    hayvan = hayvan_yap(sahip)

    def konusma(kisi, kapanma):
        k = Konusma(hayvan_id=hayvan.id, kullanici_a_id=sahip.id, kullanici_b_id=kisi.id, kapanma_tarihi=kapanma)
        oturum.add(k)
        oturum.flush()
        m = Mesaj(konusma_id=k.id, gonderen_id=kisi.id, metin="Merhaba", tur=MesajTuru.BULUSMA_ONERISI)
        oturum.add(m)
        oturum.flush()
        return k, m

    eski, eski_mesaj = konusma(a, once(400))            # silinmeli
    oturum.add(BulusmaOnerisi(konusma_id=eski.id, mesaj_id=eski_mesaj.id, oneren_id=a.id,
                              tarih_saat=once(401), yer="Park"))
    konusma(b, once(10))                                 # süre dolmadı
    konusma(c, None)                                     # konuşma açık

    def basvuru(kisi, durum, gun):
        oturum.add(SahiplendirmeBasvurusu(
            hayvan_id=hayvan.id, kullanici_id=kisi.id, sahip_id=sahip.id, durum=durum,
            aciklama="Kişisel açıklama", ev_tipi="Daire", kvkk_onay_tarihi=once(gun), basvuru_tarihi=once(gun),
        ))

    basvuru(a, BasvuruDurumu.REDDEDILDI, 400)            # anonimleşmeli
    basvuru(b, BasvuruDurumu.ONAYLANDI, 400)             # onaylı: dokunulmaz
    basvuru(c, BasvuruDurumu.REDDEDILDI, 10)             # süre dolmadı

    oturum.add_all([
        EpostaTokeni(kullanici_id=a.id, tur=TokenTuru.DOGRULAMA, token_hash="1" * 64, son_kullanma=once(1)),
        EpostaTokeni(kullanici_id=a.id, tur=TokenTuru.SIFRE_SIFIRLAMA, token_hash="2" * 64,
                     son_kullanma=zaman + timedelta(hours=1), kullanildi=once(0)),
        EpostaTokeni(kullanici_id=b.id, tur=TokenTuru.DOGRULAMA, token_hash="3" * 64,
                     son_kullanma=zaman + timedelta(hours=1)),                       # geçerli: kalır
        Bildirim(kullanici_id=a.id, tur="yeni_mesaj", baslik="eski okunmuş", okundu=True, tarih=once(400)),
        Bildirim(kullanici_id=a.id, tur="yeni_mesaj", baslik="eski okunmamış", tarih=once(400)),
        Bildirim(kullanici_id=a.id, tur="yeni_mesaj", baslik="yeni okunmuş", okundu=True, tarih=once(5)),
    ])
    oturum.commit()
    return {"eski_konusma": eski.id}


def test_onizleme_degisiklik_yapmaz(eski_veriler):
    sonuc = temizle(saklama_gun=365)
    assert (sonuc["mesaj"], sonuc["basvuru"], sonuc["token"], sonuc["bildirim"]) == (1, 1, 2, 1)
    assert (_say(Mesaj), _say(EpostaTokeni), _say(Bildirim), _say(BulusmaOnerisi)) == (3, 3, 3, 1)
    assert _say(IslemKaydi) == 0


def test_uygula(oturum, eski_veriler):
    temizle(saklama_gun=365, uygula=True)
    oturum.expire_all()

    assert _say(Mesaj) == 2 and _say(BulusmaOnerisi) == 0
    assert oturum.get(Konusma, eski_veriler["eski_konusma"]) is not None  # konuşma kaydı kalır
    metinler = {b.durum: b for b in oturum.scalars(db.select(SahiplendirmeBasvurusu))
                if b.basvuru_tarihi < simdi() - timedelta(days=365)}
    assert metinler[BasvuruDurumu.REDDEDILDI].aciklama == ANONIM_METIN
    assert metinler[BasvuruDurumu.REDDEDILDI].ev_tipi is None
    assert metinler[BasvuruDurumu.ONAYLANDI].aciklama == "Kişisel açıklama"
    assert _say(EpostaTokeni) == 1 and _say(Bildirim) == 2
    kayit = oturum.scalar(db.select(IslemKaydi))
    assert kayit.islem_turu == Islem.KVKK_TEMIZLIGI and "1 mesaj" in kayit.detay

    # İkinci çalıştırmada yapılacak bir şey kalmaz
    sonuc = temizle(saklama_gun=365, uygula=True)
    assert (sonuc["mesaj"], sonuc["basvuru"], sonuc["token"], sonuc["bildirim"]) == (0, 0, 0, 0)
