"""
İlan (hayvan) uç noktaları – PatiPortal 2

GET    /api/animals              Herkes               Yayındaki ilanları filtreler/listeler
GET    /api/animals/benim        Giriş yapmış         Kullanıcının kendi ilanları (tüm durumlar)
GET    /api/animals/yuvasini-bulanlar Herkes          Sahiplendirilmiş hayvanlar (anasayfa, ?limit=1–12)
GET    /api/animals/<id>         Herkes               İlan detayı
POST   /api/animals              Doğrulanmış kull.    Yeni ilan oluşturur (taslak veya moderatör onayına)
PUT    /api/animals/<id>         İlan sahibi          İlanı günceller
POST   /api/animals/<id>/yayinla İlan sahibi          Taslak/reddedilmiş ilanı moderatör onayına gönderir
POST   /api/animals/<id>/kapat   İlan sahibi          İlanı kapatır
POST   /api/animals/<id>/yenile  İlan sahibi          İlan süresini 60 gün uzatır
DELETE /api/animals/<id>         İlan sahibi          Başvurusu/konuşması yoksa kalıcı siler
"""

from flask import Blueprint, request
from flask_login import current_user

from app.schemas.animal import HayvanFiltreSemasi, HayvanSemasi
from app.schemas.ortak import dogrula, sorgu_parametreleri
from app.services import hayvan_servisi
from app.utils.decorators import dogrulanmis_kullanici, giris_gerekli
from app.utils.responses import basarili_yanit

animals_bp = Blueprint("animals", __name__, url_prefix="/api/animals")


@animals_bp.get("")
def hayvan_listele():
    filtre = dogrula(HayvanFiltreSemasi, sorgu_parametreleri(request.args))
    moderator_mu = current_user.is_authenticated and current_user.moderator_mu
    return basarili_yanit(hayvan_servisi.hayvan_listesi(filtre, moderator_mu=moderator_mu))


@animals_bp.get("/benim")
@giris_gerekli
def benim_ilanlarim():
    filtre = dogrula(HayvanFiltreSemasi, sorgu_parametreleri(request.args))
    return basarili_yanit(hayvan_servisi.benim_ilanlarim(filtre))


@animals_bp.get("/yuvasini-bulanlar")
def yuvasini_bulanlar():
    try:
        limit = int(request.args.get("limit", 8))
    except (TypeError, ValueError):
        limit = 8
    limit = max(1, min(limit, 12))
    return basarili_yanit(hayvan_servisi.yuvasini_bulanlar(limit))


@animals_bp.get("/<int:hayvan_id>")
def hayvan_detay(hayvan_id):
    hayvan = hayvan_servisi.hayvani_yukle(hayvan_id)
    return basarili_yanit(hayvan_servisi.hayvan_detayi(hayvan))


@animals_bp.post("")
@dogrulanmis_kullanici
def hayvan_ekle():
    veri = dogrula(HayvanSemasi, request.get_json(silent=True))
    hayvan = hayvan_servisi.hayvan_ekle(veri)
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0],
        201,
    )


@animals_bp.put("/<int:hayvan_id>")
@dogrulanmis_kullanici
def hayvan_guncelle(hayvan_id):
    hayvan = hayvan_servisi.hayvani_yukle(hayvan_id)
    degisiklikler = dogrula(HayvanSemasi, request.get_json(silent=True), kismi=True)
    hayvan = hayvan_servisi.hayvan_guncelle(hayvan, degisiklikler)
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@animals_bp.post("/<int:hayvan_id>/yayinla")
@dogrulanmis_kullanici
def ilan_yayinla(hayvan_id):
    hayvan = hayvan_servisi.ilan_yayinla(hayvan_servisi.hayvani_yukle(hayvan_id))
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@animals_bp.post("/<int:hayvan_id>/kapat")
@dogrulanmis_kullanici
def ilan_kapat(hayvan_id):
    hayvan = hayvan_servisi.ilan_kapat(hayvan_servisi.hayvani_yukle(hayvan_id))
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@animals_bp.post("/<int:hayvan_id>/yenile")
@dogrulanmis_kullanici
def ilan_yenile(hayvan_id):
    hayvan = hayvan_servisi.ilan_yenile(hayvan_servisi.hayvani_yukle(hayvan_id))
    return basarili_yanit(
        hayvan_servisi.hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=True)[0]
    )


@animals_bp.delete("/<int:hayvan_id>")
@dogrulanmis_kullanici
def hayvan_sil(hayvan_id):
    hayvan_servisi.hayvan_sil(hayvan_servisi.hayvani_yukle(hayvan_id))
    return basarili_yanit({"mesaj": "İlan silindi."})