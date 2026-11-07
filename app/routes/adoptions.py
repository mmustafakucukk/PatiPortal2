"""
Çift onaylı sahiplendirme teslimi, takip güncellemeleri ve değerlendirmeler – PatiPortal 2

POST /api/adoptions/complete               Doğrulanmış taraf  İki aşamalı teslim onayı (teslim ettim / aldım)
GET  /api/adoptions/me                     Giriş yapmış       Kullanıcının sahiplendirmeleri (aşı karnesi dahil)
GET  /api/adoptions/<id>                   Taraf / Moderatör  Sahiplendirme kaydı detayı
GET  /api/adoptions/<id>/guncellemeler     Taraf / Moderatör  Teslim sonrası güncellemeler
POST /api/adoptions/<id>/guncellemeler     Yeni sahip         Güncelleme ekler (JSON veya multipart + fotograf)
POST /api/adoptions/<id>/degerlendirme     Doğrulanmış taraf  Karşı tarafa 1–5 puan ve yorum verir
GET  /api/users/<id>/degerlendirmeler      Herkes             Kullanıcının aldığı değerlendirmeler
"""

from flask import Blueprint, request

from app.sabitler import SahiplendirmeDurumu
from app.schemas.communication import (
    DegerlendirmeSemasi,
    GuncellemeSemasi,
    TeslimOnaySemasi,
)
from app.schemas.ortak import dogrula
from app.services import sahiplendirme_servisi
from app.utils.decorators import dogrulanmis_kullanici, giris_gerekli
from app.utils.responses import basarili_yanit

adoptions_bp = Blueprint("adoptions", __name__, url_prefix="/api")


@adoptions_bp.post("/adoptions/complete")
@dogrulanmis_kullanici
def teslim_onayla():
    veri = dogrula(TeslimOnaySemasi, request.get_json(silent=True))
    kayit = sahiplendirme_servisi.teslim_onayla(veri)
    kod = 200 if kayit.durum == SahiplendirmeDurumu.TAMAMLANDI else 201
    return basarili_yanit(sahiplendirme_servisi.kayit_sozluge_cevir(kayit), kod)


@adoptions_bp.get("/adoptions/me")
@giris_gerekli
def sahiplendirmelerim():
    kayitlar = sahiplendirme_servisi.sahiplendirmelerim()
    return basarili_yanit(
        [sahiplendirme_servisi.kayit_sozluge_cevir(k, karne=True) for k in kayitlar]
    )


@adoptions_bp.get("/adoptions/<int:kayit_id>")
@giris_gerekli
def sahiplendirme_detay(kayit_id):
    kayit = sahiplendirme_servisi.sahiplendirme_detay(kayit_id)
    return basarili_yanit(sahiplendirme_servisi.kayit_sozluge_cevir(kayit, karne=True))


@adoptions_bp.get("/adoptions/<int:kayit_id>/guncellemeler")
@giris_gerekli
def guncellemeleri_listele(kayit_id):
    return basarili_yanit(sahiplendirme_servisi.guncellemeleri_listele(kayit_id))


@adoptions_bp.post("/adoptions/<int:kayit_id>/guncellemeler")
@dogrulanmis_kullanici
def guncelleme_ekle(kayit_id):
    if request.content_type and "multipart/form-data" in request.content_type:
        ham = {"metin": request.form.get("metin")}
        foto = request.files.get("fotograf")
    else:
        ham = request.get_json(silent=True)
        foto = None

    veri = dogrula(GuncellemeSemasi, ham)
    guncelleme = sahiplendirme_servisi.guncelleme_ekle(kayit_id, veri["metin"], foto)
    return basarili_yanit(guncelleme.to_dict(), 201)


@adoptions_bp.post("/adoptions/<int:kayit_id>/degerlendirme")
@dogrulanmis_kullanici
def degerlendirme_ekle(kayit_id):
    veri = dogrula(DegerlendirmeSemasi, request.get_json(silent=True))
    degerlendirme = sahiplendirme_servisi.degerlendirme_ekle(kayit_id, veri)
    return basarili_yanit(degerlendirme.to_dict(), 201)


@adoptions_bp.get("/users/<int:kullanici_id>/degerlendirmeler")
def kullanici_degerlendirmeleri(kullanici_id):
    return basarili_yanit(sahiplendirme_servisi.kullanici_degerlendirmeleri(kullanici_id))