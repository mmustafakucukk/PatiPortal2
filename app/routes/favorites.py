"""
Favori ilanlar ve kayıtlı aramalar – PatiPortal 2

POST   /api/animals/<id>/favori     Giriş yapmış  İlanı favorilere ekler
DELETE /api/animals/<id>/favori     Giriş yapmış  İlanı favorilerden çıkarır
GET    /api/favoriler               Giriş yapmış  Favori ilanlarım
GET    /api/kayitli-aramalar        Giriş yapmış  Kayıtlı aramalarım
POST   /api/kayitli-aramalar        Giriş yapmış  Yeni kayıtlı arama ekler
DELETE /api/kayitli-aramalar/<id>   Giriş yapmış  Kayıtlı aramayı siler
"""

from flask import Blueprint, request

from app.schemas.communication import KayitliAramaSemasi
from app.schemas.ortak import dogrula
from app.services import favori_servisi
from app.utils.decorators import giris_gerekli
from app.utils.responses import basarili_yanit

favorites_bp = Blueprint("favorites", __name__, url_prefix="/api")


@favorites_bp.post("/animals/<int:hayvan_id>/favori")
@giris_gerekli
def favori_ekle(hayvan_id):
    favori_servisi.favori_ekle(hayvan_id)
    return basarili_yanit({"mesaj": "İlan favorilere eklendi."}, 201)


@favorites_bp.delete("/animals/<int:hayvan_id>/favori")
@giris_gerekli
def favori_cikar(hayvan_id):
    favori_servisi.favori_cikar(hayvan_id)
    return basarili_yanit({"mesaj": "İlan favorilerden çıkarıldı."})


@favorites_bp.get("/favoriler")
@giris_gerekli
def favorilerim():
    return basarili_yanit(favori_servisi.favorilerim())


@favorites_bp.get("/kayitli-aramalar")
@giris_gerekli
def kayitli_aramalarim():
    return basarili_yanit(favori_servisi.kayitli_aramalarim())


@favorites_bp.post("/kayitli-aramalar")
@giris_gerekli
def kayitli_arama_ekle():
    veri = dogrula(KayitliAramaSemasi, request.get_json(silent=True))
    arama = favori_servisi.kayitli_arama_ekle(veri)
    return basarili_yanit(arama.to_dict(), 201)


@favorites_bp.delete("/kayitli-aramalar/<int:arama_id>")
@giris_gerekli
def kayitli_arama_sil(arama_id):
    favori_servisi.kayitli_arama_sil(arama_id)
    return basarili_yanit({"mesaj": "Kayıtlı arama silindi."})