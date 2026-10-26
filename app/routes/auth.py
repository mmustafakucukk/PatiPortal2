"""
Kimlik doğrulama – PatiPortal 2

POST /api/auth/register                Herkes        Kayıt (KVKK + kullanım şartları, otomatik oturum)
POST /api/auth/login                   Herkes        Giriş (dakikada en fazla 5 deneme)
POST /api/auth/logout                  Giriş yapmış  Çıkış
GET  /api/auth/me                      Giriş yapmış  Aktif kullanıcı profili
PUT  /api/auth/password                Giriş yapmış  Şifre değiştirir
POST /api/auth/eposta-dogrula          Herkes        Token ile e-postayı doğrular
POST /api/auth/eposta-dogrula-gonder   Giriş yapmış  Yeni doğrulama token'ı üretir
POST /api/auth/sifre-sifirla-iste      Herkes        Şifre sıfırlama token'ı ister
POST /api/auth/sifre-sifirla           Herkes        Token ile yeni şifre belirler
GET  /api/auth/csrf-token              Herkes        X-CSRFToken değeri
"""

from flask import Blueprint, current_app, request
from flask_login import current_user
from flask_wtf.csrf import generate_csrf

from app.extensions import limiter
from app.schemas.auth import (
    EpostaDogrulaSemasi,
    GirisSemasi,
    KayitSemasi,
    SifreDegistirSemasi,
    SifreSifirlaIsteSemasi,
    SifreSifirlaSemasi,
)
from app.schemas.ortak import dogrula
from app.services import auth_servisi, kullanici_servisi
from app.utils.decorators import giris_gerekli
from app.utils.responses import basarili_yanit

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
@limiter.limit("10 per minute")
def kayit_ol():
    veri = dogrula(KayitSemasi, request.get_json(silent=True))
    kullanici, dogrulama_tokeni = auth_servisi.kullanici_kayit(veri)
    yanit = kullanici.to_dict(iletisim=True)
    # Geliştirme ve testte SMTP olmadan doğrulama akışını test edebilmek için
    if current_app.debug or current_app.testing:
        yanit["dogrulama_tokeni"] = dogrulama_tokeni
    return basarili_yanit(yanit, 201)


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def giris_yap():
    veri = dogrula(GirisSemasi, request.get_json(silent=True))
    kullanici = auth_servisi.kullanici_giris(veri)
    return basarili_yanit(kullanici.to_dict(iletisim=True))


@auth_bp.post("/logout")
@giris_gerekli
def cikis_yap():
    auth_servisi.kullanici_cikis()
    return basarili_yanit({"mesaj": "Çıkış yapıldı."})


@auth_bp.get("/me")
@giris_gerekli
def profilim():
    kullanici = kullanici_servisi.profil_getir()
    return basarili_yanit(kullanici.to_dict(iletisim=True))


@auth_bp.get("/oturum")
def oturum_durumu():
    """Oturum yoksa 401 yerine `veri: null` döner (tarayıcı konsolu hata gürültüsü olmasın)."""
    if not current_user.is_authenticated:
        return basarili_yanit(None)
    return profilim()


@auth_bp.put("/password")
@giris_gerekli
def sifre_degistir():
    veri = dogrula(SifreDegistirSemasi, request.get_json(silent=True))
    auth_servisi.sifre_degistir(veri)
    return basarili_yanit({"mesaj": "Şifreniz güncellendi."})


@auth_bp.post("/eposta-dogrula")
def eposta_dogrula():
    veri = dogrula(EpostaDogrulaSemasi, request.get_json(silent=True))
    auth_servisi.eposta_dogrula(veri["token"])
    return basarili_yanit({"mesaj": "E-posta adresiniz doğrulandı."})


@auth_bp.post("/eposta-dogrula-gonder")
@giris_gerekli
@limiter.limit("3 per minute")
def dogrulama_gonder():
    token = auth_servisi.dogrulama_yeniden_gonder()
    yanit = {"mesaj": "Doğrulama bağlantısı gönderildi."}
    if current_app.debug or current_app.testing:
        yanit["dogrulama_tokeni"] = token
    return basarili_yanit(yanit)


@auth_bp.post("/sifre-sifirla-iste")
@limiter.limit("5 per minute")
def sifre_sifirla_iste():
    veri = dogrula(SifreSifirlaIsteSemasi, request.get_json(silent=True))
    token = auth_servisi.sifre_sifirla_iste(veri["email"])
    yanit = {"mesaj": "E-posta kayıtlıysa şifre sıfırlama bağlantısı gönderildi."}
    if token and (current_app.debug or current_app.testing):
        yanit["sifirlama_tokeni"] = token
    return basarili_yanit(yanit)


@auth_bp.post("/sifre-sifirla")
@limiter.limit("5 per minute")
def sifre_sifirla():
    veri = dogrula(SifreSifirlaSemasi, request.get_json(silent=True))
    auth_servisi.sifre_sifirla(veri)
    return basarili_yanit({"mesaj": "Şifreniz başarıyla sıfırlandı."})


@auth_bp.get("/csrf-token")
def csrf_token_al():
    return basarili_yanit({"csrf_token": generate_csrf()})