"""
Kamu ve moderasyon/yönetim istatistikleri – PatiPortal 2.
"""

from datetime import date, datetime

from sqlalchemy import func

from app.extensions import db
from app.models import (
    Hayvan,
    Kullanici,
    SahiplendirmeBasvurusu,
    SahiplendirmeKaydi,
    Sikayet,
)
from app.sabitler import (
    BasvuruDurumu,
    IlanDurumu,
    SahiplendirmeDurumu,
    SikayetDurumu,
)


def _say(sorgu):
    return int(db.session.scalar(sorgu) or 0)


def kamu_istatistikleri():
    yayindaki = _say(db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.YAYINDA))
    sahiplendirilen = _say(
        db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.SAHIPLENDIRILDI)
    )
    aktif_kullanici = _say(
        db.select(func.count(Kullanici.id)).where(
            Kullanici.aktif.is_(True), Kullanici.askiya_alindi.is_(False)
        )
    )
    acil_ilan = _say(
        db.select(func.count(Hayvan.id)).where(
            Hayvan.durum == IlanDurumu.YAYINDA, Hayvan.acil.is_(True)
        )
    )
    return {
        "yayindaki_ilan": yayindaki,
        "sahiplendirilen_hayvan": sahiplendirilen,
        "aktif_kullanici": aktif_kullanici,
        "acil_ilan": acil_ilan,
    }


def yonetim_istatistikleri():
    bugun = date.today()
    ay_basi = datetime(bugun.year, bugun.month, 1)

    return {
        "toplam_ilan": _say(db.select(func.count(Hayvan.id))),
        "yayindaki_ilan": _say(
            db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.YAYINDA)
        ),
        "onay_bekleyen_ilan": _say(
            db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.ONAY_BEKLIYOR)
        ),
        "rezerve_ilan": _say(
            db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.REZERVE)
        ),
        "sahiplendirilen_hayvan": _say(
            db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.SAHIPLENDIRILDI)
        ),
        "toplam_kullanici": _say(
            db.select(func.count(Kullanici.id)).where(Kullanici.aktif.is_(True))
        ),
        "askidaki_kullanici": _say(
            db.select(func.count(Kullanici.id)).where(Kullanici.askiya_alindi.is_(True))
        ),
        "bekleyen_basvuru": _say(
            db.select(func.count(SahiplendirmeBasvurusu.id)).where(
                SahiplendirmeBasvurusu.durum == BasvuruDurumu.BEKLEMEDE
            )
        ),
        "onay_bekleyen_teslim": _say(
            db.select(func.count(SahiplendirmeKaydi.id)).where(
                SahiplendirmeKaydi.durum == SahiplendirmeDurumu.ONAY_BEKLIYOR
            )
        ),
        "acik_sikayet": _say(
            db.select(func.count(Sikayet.id)).where(
                Sikayet.durum.in_([SikayetDurumu.ACIK, SikayetDurumu.INCELENIYOR])
            )
        ),
        "aylik_basvuru": _say(
            db.select(func.count(SahiplendirmeBasvurusu.id)).where(
                SahiplendirmeBasvurusu.basvuru_tarihi >= ay_basi
            )
        ),
        "aylik_sahiplendirme": _say(
            db.select(func.count(SahiplendirmeKaydi.id)).where(
                SahiplendirmeKaydi.durum == SahiplendirmeDurumu.TAMAMLANDI,
                SahiplendirmeKaydi.teslim_tarihi >= ay_basi,
            )
        ),
    }