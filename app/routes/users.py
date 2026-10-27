"""
Kullanıcı profili, deneyimler, engelleme ve admin kullanıcı yönetimi – PatiPortal 2

GET    /api/users/me                    Giriş yapmış  Kendi profil bilgileri
PUT    /api/users/me                    Giriş yapmış  Profil güncelleme
DELETE /api/users/me                    Giriş yapmış  KVKK hesap silme / anonimleştirme
POST   /api/users/me/profil-foto        Giriş yapmış  Profil fotoğrafı yükler (alan: "fotograf")
DELETE /api/users/me/profil-foto        Giriş yapmış  Profil fotoğrafını kaldırır
POST   /api/users/me/deneyimler         Giriş yapmış  Hayvan bakım deneyimi ekler
DELETE /api/users/me/deneyimler/<id>    Giriş yapmış  Hayvan bakım deneyimini siler
GET    /api/users/me/engeller           Giriş yapmış  Engellenen kullanıcılar
POST   /api/users/<id>/engelle          Giriş yapmış  Kullanıcıyı engeller
DELETE /api/users/<id>/engelle          Giriş yapmış  Engeli kaldırır
GET    /api/users/<id>/public           Herkes        Herkese açık profil (e-posta/telefon yok)
GET    /api/users                       Admin         Kullanıcı listesi (sayfalı)
PUT    /api/users/<id>                  Admin         Rol / aktiflik güncelleme
"""

from flask import Blueprint, request

from app.schemas.ortak import dogrula, sorgu_parametreleri
from app.schemas.user import (
    DeneyimSemasi,
    KullaniciFiltreSemasi,
    KullaniciGuncelleSemasi,
    ProfilGuncelleSemasi,
)
from app.services import kullanici_servisi
from app.utils.decorators import admin_gerekli, giris_gerekli
from app.utils.responses import basarili_yanit

users_bp = Blueprint("users", __name__, url_prefix="/api/users")


@users_bp.get("/me")
@giris_gerekli
def profilim():
    return basarili_yanit(kullanici_servisi.profil_getir().to_dict(iletisim=True))


@users_bp.put("/me")
@giris_gerekli
def profilimi_guncelle():
    degisiklikler = dogrula(ProfilGuncelleSemasi, request.get_json(silent=True), kismi=True)
    kullanici = kullanici_servisi.profil_guncelle(degisiklikler)
    return basarili_yanit(kullanici.to_dict(iletisim=True))


@users_bp.delete("/me")
@giris_gerekli
def hesabimi_sil():
    kullanici_servisi.hesabimi_sil()
    return basarili_yanit({"mesaj": "Hesabınız ve kişisel verileriniz KVKK kapsamında kapatıldı."})


@users_bp.post("/me/profil-foto")
@giris_gerekli
def profil_foto_yukle():
    kullanici = kullanici_servisi.profil_foto_yukle(request.files.get("fotograf"))
    return basarili_yanit(kullanici.to_dict(iletisim=True))


@users_bp.delete("/me/profil-foto")
@giris_gerekli
def profil_foto_sil():
    kullanici = kullanici_servisi.profil_foto_sil()
    return basarili_yanit(kullanici.to_dict(iletisim=True))


@users_bp.post("/me/deneyimler")
@giris_gerekli
def deneyim_ekle():
    veri = dogrula(DeneyimSemasi, request.get_json(silent=True))
    deneyim = kullanici_servisi.deneyim_ekle(veri)
    return basarili_yanit(deneyim.to_dict(), 201)


@users_bp.delete("/me/deneyimler/<int:deneyim_id>")
@giris_gerekli
def deneyim_sil(deneyim_id):
    kullanici_servisi.deneyim_sil(deneyim_id)
    return basarili_yanit({"mesaj": "Deneyim kaydı silindi."})


@users_bp.get("/me/engeller")
@giris_gerekli
def engellediklerim():
    return basarili_yanit(kullanici_servisi.engellediklerim())


@users_bp.post("/<int:kullanici_id>/engelle")
@giris_gerekli
def kullanici_engelle(kullanici_id):
    kullanici_servisi.engelle(kullanici_id)
    return basarili_yanit({"mesaj": "Kullanıcı engellendi."}, 201)


@users_bp.delete("/<int:kullanici_id>/engelle")
@giris_gerekli
def engel_kaldir(kullanici_id):
    kullanici_servisi.engel_kaldir(kullanici_id)
    return basarili_yanit({"mesaj": "Engel kaldırıldı."})


@users_bp.get("/<int:kullanici_id>/public")
def herkese_acik_profil(kullanici_id):
    return basarili_yanit(kullanici_servisi.herkese_acik_profil(kullanici_id))


@users_bp.get("")
@admin_gerekli
def kullanici_listele():
    filtre = dogrula(KullaniciFiltreSemasi, sorgu_parametreleri(request.args))
    return basarili_yanit(kullanici_servisi.kullanici_listesi(filtre))


@users_bp.put("/<int:kullanici_id>")
@admin_gerekli
def kullanici_guncelle(kullanici_id):
    degisiklikler = dogrula(KullaniciGuncelleSemasi, request.get_json(silent=True), kismi=True)
    kullanici = kullanici_servisi.kullanici_guncelle(kullanici_id, degisiklikler)
    return basarili_yanit(kullanici.to_dict(iletisim=True))