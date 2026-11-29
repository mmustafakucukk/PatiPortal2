"""
Uygulama içi bildirim üretimi ve okuma servisi.

`bildirim_olustur()` commit ETMEZ; çağıran servisin transaction'ıyla birlikte kaydedilir.
"""

from flask_login import current_user
from sqlalchemy import func

from app.extensions import db
from app.models import Bildirim
from app.services.ortak import bul_veya_404, sayfala
from app.utils.hatalar import ApiHatasi


def bildirim_olustur(kullanici_id, tur, baslik, metin=None, hedef_tur=None, hedef_id=None):
    """Yeni bildirim kaydı ekler (commit etmez)."""
    if not kullanici_id:
        return None
    bildirim = Bildirim(
        kullanici_id=kullanici_id,
        tur=str(tur),
        baslik=baslik[:150],
        metin=metin[:500] if metin else None,
        hedef_tur=str(hedef_tur) if hedef_tur is not None else None,
        hedef_id=hedef_id,
    )
    db.session.add(bildirim)
    return bildirim


def bildirimlerim(sadece_okunmamis=False, sayfa=1, limit=20):
    sorgu = db.select(Bildirim).where(Bildirim.kullanici_id == current_user.id)
    if sadece_okunmamis:
        sorgu = sorgu.where(Bildirim.okundu.is_(False))
    sorgu = sorgu.order_by(Bildirim.tarih.desc(), Bildirim.id.desc())

    kayitlar, sayfalama = sayfala(sorgu, sayfa, limit)
    okunmamis = int(
        db.session.scalar(
            db.select(func.count(Bildirim.id)).where(
                Bildirim.kullanici_id == current_user.id,
                Bildirim.okundu.is_(False),
            )
        )
        or 0
    )
    return {
        "kayitlar": [b.to_dict() for b in kayitlar],
        "okunmamis_sayisi": okunmamis,
        "sayfalama": sayfalama,
    }


def bildirim_okundu(bildirim_id):
    bildirim = bul_veya_404(Bildirim, bildirim_id, "Bildirim bulunamadı.")
    if bildirim.kullanici_id != current_user.id:
        raise ApiHatasi("Bu bildirim üzerinde işlem yapma yetkiniz yok.", 403)
    if not bildirim.okundu:
        bildirim.okundu = True
        db.session.commit()
    return bildirim


def tum_bildirimler_okundu():
    db.session.execute(
        db.update(Bildirim)
        .where(Bildirim.kullanici_id == current_user.id, Bildirim.okundu.is_(False))
        .values(okundu=True)
    )
    db.session.commit()