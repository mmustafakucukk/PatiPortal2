"""
Kimlik doğrulama, e-posta doğrulama ve şifre sıfırlama iş kuralları – PatiPortal 2.
"""

import re
from datetime import timedelta

from flask import current_app
from flask_login import current_user, login_user, logout_user
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import EpostaTokeni, KaraListe, Kullanici, KullaniciDeneyimi, simdi
from app.sabitler import Islem, KULLANIM_SARTLARI_SURUMU, Rol, TokenTuru
from app.services import eposta_servisi
from app.services.ortak import bul_veya_404, logla
from app.utils.crypto import email_normalize, email_ozeti, ozet, yeni_token
from app.utils.hatalar import ApiHatasi

KULLANICI_YUKLEME = (
    selectinload(Kullanici.deneyimler).joinedload(KullaniciDeneyimi.hayvan_turu),
)

DOGRULAMA_SURESI_SAAT = 24
SIFIRLAMA_SURESI_SAAT = 1


def _telefon_temizle(telefon):
    temiz = re.sub(r"[\s\-()]", "", (telefon or "").strip())
    return temiz or None


def _token_olustur(kullanici_id, tur, gecerlilik_saat):
    zaman = simdi()
    # Aynı türdeki kullanılmamış eski token'ları geçersiz kıl
    db.session.execute(
        db.update(EpostaTokeni)
        .where(
            EpostaTokeni.kullanici_id == kullanici_id,
            EpostaTokeni.tur == tur,
            EpostaTokeni.kullanildi.is_(None),
        )
        .values(kullanildi=zaman)
    )
    ham_token, token_ozeti = yeni_token()
    db.session.add(
        EpostaTokeni(
            kullanici_id=kullanici_id,
            tur=tur,
            token_hash=token_ozeti,
            son_kullanma=zaman + timedelta(hours=gecerlilik_saat),
        )
    )
    return ham_token


def kullanici_kayit(veri):
    ad_soyad = veri["ad_soyad"].strip()
    if len(ad_soyad) < 2:
        raise ApiHatasi.alan("ad_soyad", "Ad soyad en az 2 karakter olmalıdır.")

    email = email_normalize(veri["email"])

    # Kara liste kontrolü (e-postanın SHA-256 özeti)
    if db.session.scalar(db.select(KaraListe.id).where(KaraListe.email_hash == email_ozeti(email))) is not None:
        raise ApiHatasi("Bu e-posta adresi ile kayıt yapılamaz.", 403)

    if db.session.scalar(db.select(Kullanici.id).where(Kullanici.email == email)) is not None:
        raise ApiHatasi(
            "Bu e-posta adresi zaten kayıtlı.",
            409,
            {"email": ["Bu e-posta adresi zaten kayıtlı."]},
        )

    zaman = simdi()
    kullanici = Kullanici(
        ad_soyad=ad_soyad,
        email=email,
        rol=Rol.KULLANICI,
        sehir=veri.get("sehir"),
        ilce=(veri.get("ilce") or "").strip() or None,
        eposta_dogrulandi=False,
        kvkk_onay_tarihi=zaman,
        sartlar_surumu=KULLANIM_SARTLARI_SURUMU,
        sartlar_onay_tarihi=zaman,
        aktif=True,
    )
    kullanici.telefon = _telefon_temizle(veri.get("telefon"))
    kullanici.sifre_belirle(veri["sifre"])

    db.session.add(kullanici)
    db.session.flush()

    dogrulama_tokeni = _token_olustur(kullanici.id, TokenTuru.DOGRULAMA, DOGRULAMA_SURESI_SAAT)
    logla(Islem.KULLANICI_KAYIT_OLDU, kullanici, f"Kullanıcı #{kullanici.id} kayıt oldu")
    db.session.commit()

    login_user(kullanici)
    eposta_servisi.dogrulama_epostasi_gonder(kullanici, dogrulama_tokeni)
    current_app.logger.info("E-posta doğrulama tokeni üretildi: kullanıcı #%s", kullanici.id)
    return kullanici, dogrulama_tokeni


def kullanici_giris(veri):
    email = email_normalize(veri["email"])
    sifre = veri["sifre"]

    kullanici = db.session.scalar(
        db.select(Kullanici).options(*KULLANICI_YUKLEME).where(Kullanici.email == email)
    )
    if kullanici is None or not kullanici.sifre_dogru_mu(sifre):
        raise ApiHatasi("E-posta veya şifre hatalı.", 401)

    if kullanici.askiya_alindi:
        raise ApiHatasi("Hesabınız askıya alınmıştır.", 403)
    if not kullanici.aktif:
        raise ApiHatasi("Hesabınız pasif durumdadır.", 403)

    kullanici.son_giris = simdi()
    login_user(kullanici)
    logla(Islem.KULLANICI_GIRIS_YAPTI, kullanici, f"Kullanıcı #{kullanici.id} giriş yaptı")
    db.session.commit()
    return kullanici


def eposta_dogrula(token_metni):
    kayit = db.session.scalar(
        db.select(EpostaTokeni)
        .options(joinedload(EpostaTokeni.kullanici))
        .where(
            EpostaTokeni.token_hash == ozet(token_metni),
            EpostaTokeni.tur == TokenTuru.DOGRULAMA,
        )
    )
    if kayit is None or not kayit.gecerli_mi:
        raise ApiHatasi("Doğrulama bağlantısı geçersiz veya süresi dolmuş.", 400)

    zaman = simdi()
    kullanici = kayit.kullanici
    kayit.kullanildi = zaman
    kullanici.eposta_dogrulandi = True
    kullanici.eposta_dogrulama_tarihi = zaman
    logla(Islem.EPOSTA_DOGRULANDI, kullanici, f"Kullanıcı #{kullanici.id} e-postasını doğruladı")
    db.session.commit()
    return kullanici


def dogrulama_yeniden_gonder():
    kullanici = bul_veya_404(Kullanici, current_user.id, "Kullanıcı bulunamadı.")
    if kullanici.eposta_dogrulandi:
        raise ApiHatasi("E-posta adresiniz zaten doğrulanmış.", 409)

    token = _token_olustur(kullanici.id, TokenTuru.DOGRULAMA, DOGRULAMA_SURESI_SAAT)
    db.session.commit()
    eposta_servisi.dogrulama_epostasi_gonder(kullanici, token)
    return token


def sifre_degistir(veri):
    kullanici = bul_veya_404(Kullanici, current_user.id, "Kullanıcı bulunamadı.")
    if not kullanici.sifre_dogru_mu(veri["mevcut_sifre"]):
        raise ApiHatasi.alan("mevcut_sifre", "Mevcut şifreniz hatalı.")

    if kullanici.sifre_dogru_mu(veri["yeni_sifre"]):
        raise ApiHatasi.alan("yeni_sifre", "Yeni şifre mevcut şifrenizden farklı olmalıdır.")

    kullanici.sifre_belirle(veri["yeni_sifre"])
    logla(Islem.SIFRE_DEGISTIRILDI, kullanici, f"Kullanıcı #{kullanici.id} şifresini değiştirdi")
    db.session.commit()
    # Oturum imzası şifreye bağlı: diğer cihazlardaki oturumlar kapanır, bu oturum yenilenir.
    login_user(kullanici, fresh=True)


def sifre_sifirla_iste(email_ham):
    email = email_normalize(email_ham)
    kullanici = db.session.scalar(db.select(Kullanici).where(Kullanici.email == email))
    if kullanici is None or not kullanici.is_active:
        return None

    token = _token_olustur(kullanici.id, TokenTuru.SIFRE_SIFIRLAMA, SIFIRLAMA_SURESI_SAAT)
    db.session.commit()
    eposta_servisi.sifre_sifirlama_epostasi_gonder(kullanici, token)
    return token


def sifre_sifirla(veri):
    kayit = db.session.scalar(
        db.select(EpostaTokeni)
        .options(joinedload(EpostaTokeni.kullanici))
        .where(
            EpostaTokeni.token_hash == ozet(veri["token"]),
            EpostaTokeni.tur == TokenTuru.SIFRE_SIFIRLAMA,
        )
    )
    if kayit is None or not kayit.gecerli_mi:
        raise ApiHatasi("Şifre sıfırlama bağlantısı geçersiz veya süresi dolmuş.", 400)

    kullanici = kayit.kullanici
    if not kullanici.is_active:
        raise ApiHatasi("Bu hesap aktif değil.", 403)

    kayit.kullanildi = simdi()
    kullanici.sifre_belirle(veri["yeni_sifre"])
    logla(Islem.SIFRE_SIFIRLANDI, kullanici, f"Kullanıcı #{kullanici.id} şifresini sıfırladı")
    db.session.commit()


def kullanici_cikis():
    logout_user()