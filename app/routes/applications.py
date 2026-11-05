"""
Sahiplendirme başvuruları – PatiPortal 2

POST /api/applications                  Doğrulanmış kull.  Yeni başvuru oluşturur
GET  /api/applications/giden            Giriş yapmış       Kullanıcının yaptığı başvurular (alias: /me)
GET  /api/applications/gelen            Giriş yapmış       Kullanıcının ilanlarına gelen başvurular
GET  /api/applications/<id>             Taraf / Moderatör  Başvuru detayı (telefon yalnızca onay sonrası)
PUT  /api/applications/<id>/onayla      İlan sahibi        Başvuruyu onaylar, ilanı rezerve yapar
PUT  /api/applications/<id>/reddet      İlan sahibi        Başvuruyu reddeder
PUT  /api/applications/<id>/geri-cek    Başvuran           Başvuruyu geri çeker
"""

from flask import Blueprint, request
from flask_login import current_user

from app.extensions import limiter
from app.schemas.application import (
    BasvuruFiltreSemasi,
    BasvuruOlusturSemasi,
    BasvuruReddetSemasi,
)
from app.schemas.ortak import dogrula, sorgu_parametreleri
from app.services import basvuru_servisi
from app.utils.decorators import dogrulanmis_kullanici, giris_gerekli
from app.utils.responses import basarili_yanit

applications_bp = Blueprint("applications", __name__, url_prefix="/api/applications")


@applications_bp.post("")
@dogrulanmis_kullanici
@limiter.limit("20 per hour")
def basvuru_olustur():
    veri = dogrula(BasvuruOlusturSemasi, request.get_json(silent=True))
    basvuru = basvuru_servisi.basvuru_olustur(veri)
    return basarili_yanit(basvuru_servisi.basvuru_sozluge_cevir(basvuru, current_user.id), 201)


@applications_bp.get("/giden")
@applications_bp.get("/me")
@giris_gerekli
def giden_basvurular():
    filtre = dogrula(BasvuruFiltreSemasi, sorgu_parametreleri(request.args))
    basvurular = basvuru_servisi.giden_basvurular(filtre)
    return basarili_yanit(
        [basvuru_servisi.basvuru_sozluge_cevir(b, current_user.id) for b in basvurular]
    )


@applications_bp.get("/gelen")
@giris_gerekli
def gelen_basvurular():
    filtre = dogrula(BasvuruFiltreSemasi, sorgu_parametreleri(request.args))
    basvurular = basvuru_servisi.gelen_basvurular(filtre)
    return basarili_yanit(
        [basvuru_servisi.basvuru_sozluge_cevir(b, current_user.id) for b in basvurular]
    )


@applications_bp.get("/<int:basvuru_id>")
@giris_gerekli
def basvuru_detay(basvuru_id):
    basvuru = basvuru_servisi.basvuru_detay(basvuru_id)
    return basarili_yanit(basvuru_servisi.basvuru_sozluge_cevir(basvuru, current_user.id))


@applications_bp.put("/<int:basvuru_id>/onayla")
@dogrulanmis_kullanici
def basvuru_onayla(basvuru_id):
    basvuru = basvuru_servisi.basvuru_onayla(basvuru_id)
    return basarili_yanit(basvuru_servisi.basvuru_sozluge_cevir(basvuru, current_user.id))


@applications_bp.put("/<int:basvuru_id>/reddet")
@dogrulanmis_kullanici
def basvuru_reddet(basvuru_id):
    veri = dogrula(BasvuruReddetSemasi, request.get_json(silent=True) or {})
    basvuru = basvuru_servisi.basvuru_reddet(basvuru_id, veri)
    return basarili_yanit(basvuru_servisi.basvuru_sozluge_cevir(basvuru, current_user.id))


@applications_bp.put("/<int:basvuru_id>/geri-cek")
@giris_gerekli
def basvuru_geri_cek(basvuru_id):
    basvuru = basvuru_servisi.basvuru_geri_cek(basvuru_id)
    return basarili_yanit(basvuru_servisi.basvuru_sozluge_cevir(basvuru, current_user.id))