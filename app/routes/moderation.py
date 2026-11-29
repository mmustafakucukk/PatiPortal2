"""
Şikayetler ve moderasyon paneli – PatiPortal 2

POST /api/reports                               Giriş yapmış  İlan, kullanıcı veya mesaj şikayet eder
GET  /api/reports                               Moderatör     Şikayetleri filtreli ve sayfalı listeler
PUT  /api/reports/<id>                          Moderatör     Şikayeti inceler / sonuçlandırır
GET  /api/moderation/animals                    Moderatör     Onay bekleyen (veya seçilen durumdaki) ilanlar
PUT  /api/moderation/animals/<id>/onayla        Moderatör     İlanı onaylayıp yayına alır
PUT  /api/moderation/animals/<id>/reddet        Moderatör     Onay bekleyen ilanı reddeder
PUT  /api/moderation/animals/<id>/kaldir        Moderatör     Yayındaki/rezerve ilanı yayından kaldırır
PUT  /api/moderation/users/<id>/askiya-al       Moderatör     Kullanıcıyı askıya alır (opsiyonel kara liste)
PUT  /api/moderation/users/<id>/askidan-cikar   Moderatör     Askıyı kaldırır
"""

from flask import Blueprint, request

from app.extensions import limiter
from app.schemas.communication import (
    KullaniciAskiSemasi,
    ModerasyonIlanFiltreSemasi,
    ModerasyonNotuSemasi,
    SikayetFiltreSemasi,
    SikayetOlusturSemasi,
    SikayetSonuclandirSemasi,
)
from app.schemas.ortak import dogrula, sorgu_parametreleri
from app.services import hayvan_servisi, moderasyon_servisi
from app.utils.decorators import giris_gerekli, moderator_gerekli
from app.utils.responses import basarili_yanit

moderation_bp = Blueprint("moderation", __name__, url_prefix="/api")


@moderation_bp.post("/reports")
@giris_gerekli
@limiter.limit("10 per hour")
def sikayet_olustur():
    veri = dogrula(SikayetOlusturSemasi, request.get_json(silent=True))
    sikayet = moderasyon_servisi.sikayet_olustur(veri)
    return basarili_yanit(sikayet.to_dict(), 201)


@moderation_bp.get("/reports")
@moderator_gerekli
def sikayetleri_listele():
    filtre = dogrula(SikayetFiltreSemasi, sorgu_parametreleri(request.args))
    return basarili_yanit(moderasyon_servisi.sikayetleri_listele(filtre))


@moderation_bp.put("/reports/<int:sikayet_id>")
@moderator_gerekli
def sikayet_sonuclandir(sikayet_id):
    veri = dogrula(SikayetSonuclandirSemasi, request.get_json(silent=True))
    sikayet = moderasyon_servisi.sikayet_sonuclandir(sikayet_id, veri)
    return basarili_yanit(sikayet.to_dict())


@moderation_bp.get("/moderation/animals")
@moderator_gerekli
def moderasyon_ilanlari():
    filtre = dogrula(ModerasyonIlanFiltreSemasi, sorgu_parametreleri(request.args))
    return basarili_yanit(moderasyon_servisi.moderasyon_ilan_listesi(filtre))


@moderation_bp.put("/moderation/animals/<int:hayvan_id>/onayla")
@moderator_gerekli
def ilan_onayla(hayvan_id):
    veri = dogrula(ModerasyonNotuSemasi, request.get_json(silent=True) or {})
    hayvan = moderasyon_servisi.ilan_onayla(hayvan_id, veri.get("not_metni"))
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@moderation_bp.put("/moderation/animals/<int:hayvan_id>/reddet")
@moderator_gerekli
def ilan_reddet(hayvan_id):
    veri = dogrula(ModerasyonNotuSemasi, request.get_json(silent=True) or {})
    hayvan = moderasyon_servisi.ilan_reddet(hayvan_id, veri.get("not_metni"))
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@moderation_bp.put("/moderation/animals/<int:hayvan_id>/kaldir")
@moderator_gerekli
def ilan_kaldir(hayvan_id):
    veri = dogrula(ModerasyonNotuSemasi, request.get_json(silent=True) or {})
    hayvan = moderasyon_servisi.ilan_kaldir(hayvan_id, veri.get("not_metni"))
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@moderation_bp.put("/moderation/users/<int:kullanici_id>/askiya-al")
@moderator_gerekli
def kullanici_askiya_al(kullanici_id):
    veri = dogrula(KullaniciAskiSemasi, request.get_json(silent=True))
    kullanici = moderasyon_servisi.kullanici_askiya_al(kullanici_id, veri)
    return basarili_yanit(kullanici.to_dict(iletisim=False))


@moderation_bp.put("/moderation/users/<int:kullanici_id>/askidan-cikar")
@moderator_gerekli
def kullanici_askidan_cikar(kullanici_id):
    kullanici = moderasyon_servisi.kullanici_askidan_cikar(kullanici_id)
    return basarili_yanit(kullanici.to_dict(iletisim=False))