"""
Uygulama içi bildirimler – PatiPortal 2

GET /api/notifications                 Giriş yapmış  Bildirimlerim (sayfalı + okunmamış sayısı)
PUT /api/notifications/<id>/okundu     Giriş yapmış  Tek bildirimi okundu işaretler
PUT /api/notifications/hepsi-okundu    Giriş yapmış  Tüm bildirimleri okundu işaretler
"""

from flask import Blueprint, request

from app.schemas.communication import BildirimFiltreSemasi
from app.schemas.ortak import dogrula, sorgu_parametreleri
from app.services import bildirim_servisi
from app.utils.decorators import giris_gerekli
from app.utils.responses import basarili_yanit

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.get("")
@giris_gerekli
def bildirimlerim():
    filtre = dogrula(BildirimFiltreSemasi, sorgu_parametreleri(request.args))
    return basarili_yanit(
        bildirim_servisi.bildirimlerim(
            filtre["sadece_okunmamis"], filtre["sayfa"], filtre["limit"]
        )
    )


@notifications_bp.put("/<int:bildirim_id>/okundu")
@giris_gerekli
def bildirim_okundu(bildirim_id):
    bildirim = bildirim_servisi.bildirim_okundu(bildirim_id)
    return basarili_yanit(bildirim.to_dict())


@notifications_bp.put("/hepsi-okundu")
@giris_gerekli
def tum_bildirimler_okundu():
    bildirim_servisi.tum_bildirimler_okundu()
    return basarili_yanit({"mesaj": "Tüm bildirimler okundu olarak işaretlendi."})