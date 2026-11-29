"""
Hayvan fotoğrafları ve yüklenen görsellerin servis edilmesi – PatiPortal 2

POST   /api/animals/<id>/photos     İlan sahibi  Fotoğraf ekler (multipart, alan: "fotograflar")
PUT    /api/photos/<id>/kapak       İlan sahibi  Kapak fotoğrafı yapar
DELETE /api/photos/<id>             İlan sahibi  Siler
GET    /uploads/hayvanlar/<dosya>   Herkes       İlan görseli
GET    /uploads/profiller/<dosya>   Herkes       Profil fotoğrafı
GET    /uploads/guncellemeler/<d>   Herkes       Sahiplendirme güncelleme fotoğrafı
"""

from flask import Blueprint, request, send_from_directory
from sqlalchemy.orm import selectinload

from app.models import Hayvan, HayvanFotografi
from app.services import dosyalar, fotograf_servisi
from app.services.ortak import bul_veya_404
from app.utils.decorators import dogrulanmis_kullanici
from app.utils.responses import basarili_yanit

photos_bp = Blueprint("photos", __name__, url_prefix="/api")
uploads_bp = Blueprint("uploads", __name__, url_prefix="/uploads")


def _fotografi_yukle(foto_id):
    return bul_veya_404(
        HayvanFotografi,
        foto_id,
        "Fotoğraf bulunamadı.",
        secenekler=[selectinload(HayvanFotografi.hayvan).selectinload(Hayvan.fotograflar)],
    )


@photos_bp.post("/animals/<int:hayvan_id>/photos")
@dogrulanmis_kullanici
def fotograf_ekle(hayvan_id):
    hayvan = bul_veya_404(
        Hayvan,
        hayvan_id,
        "İlan bulunamadı.",
        secenekler=[selectinload(Hayvan.fotograflar)],
    )
    dosya_listesi = [d for d in request.files.getlist("fotograflar") if d and d.filename]
    fotolar = fotograf_servisi.fotograflari_ekle(hayvan, dosya_listesi)
    return basarili_yanit([f.to_dict() for f in fotolar], 201)


@photos_bp.put("/photos/<int:foto_id>/kapak")
@dogrulanmis_kullanici
def kapak_yap(foto_id):
    foto = fotograf_servisi.kapak_yap(_fotografi_yukle(foto_id))
    return basarili_yanit(foto.to_dict())


@photos_bp.delete("/photos/<int:foto_id>")
@dogrulanmis_kullanici
def fotograf_sil(foto_id):
    fotograf_servisi.fotograf_sil(_fotografi_yukle(foto_id))
    return basarili_yanit({"mesaj": "Fotoğraf silindi."})


@uploads_bp.get("/hayvanlar/<path:dosya_adi>")
def hayvan_fotografi_sun(dosya_adi):
    return send_from_directory(dosyalar.klasor("hayvanlar"), dosya_adi)


@uploads_bp.get("/profiller/<path:dosya_adi>")
def profil_fotografi_sun(dosya_adi):
    return send_from_directory(dosyalar.klasor("profiller"), dosya_adi)


@uploads_bp.get("/guncellemeler/<path:dosya_adi>")
def guncelleme_fotografi_sun(dosya_adi):
    return send_from_directory(dosyalar.klasor("guncellemeler"), dosya_adi)