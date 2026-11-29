"""
İşlem kayıtları (audit log) okuma ve filtreleme – PatiPortal 2.
"""

from datetime import datetime, time, timedelta

from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import IslemKaydi
from app.services.ortak import sayfala


def islem_kayitlari_listesi(filtre):
    sorgu = db.select(IslemKaydi)

    if filtre.get("baslangic"):
        sorgu = sorgu.where(
            IslemKaydi.tarih >= datetime.combine(filtre["baslangic"], time.min)
        )
    if filtre.get("bitis"):
        bitis_sonu = datetime.combine(filtre["bitis"] + timedelta(days=1), time.min)
        sorgu = sorgu.where(IslemKaydi.tarih < bitis_sonu)
    if filtre.get("kullanici_id"):
        sorgu = sorgu.where(IslemKaydi.kullanici_id == filtre["kullanici_id"])
    if filtre.get("islem_turu"):
        sorgu = sorgu.where(IslemKaydi.islem_turu == filtre["islem_turu"])
    if filtre.get("hedef_tablo"):
        sorgu = sorgu.where(IslemKaydi.hedef_tablo == filtre["hedef_tablo"])

    sorgu = sorgu.order_by(IslemKaydi.tarih.desc(), IslemKaydi.id.desc())
    kayitlar, sayfalama = sayfala(
        sorgu,
        filtre["sayfa"],
        filtre["limit"],
        secenekler=(joinedload(IslemKaydi.kullanici),),
    )
    return {
        "kayitlar": [k.to_dict() for k in kayitlar],
        "sayfalama": sayfalama,
    }