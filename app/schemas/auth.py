from marshmallow import ValidationError, fields, validate

from app.sabitler import SEHIRLER
from app.schemas.base import TemelSema, kvkk_onay_dogrula, sifre_gucu_dogrula, telefon_dogrula
from app.schemas.ortak import Sema, metin


def sartlar_onay_dogrula(deger):
    if deger is not True:
        raise ValidationError("Devam etmek için kullanım şartlarını onaylamanız gerekiyor.")


class KayitSemasi(TemelSema):
    ad_soyad = fields.String(
        required=True,
        validate=validate.Length(min=2, max=100, error="Ad soyad 2 ile 100 karakter arasında olmalıdır."),
        error_messages={"required": "Ad soyad zorunludur.", "null": "Ad soyad boş bırakılamaz."},
    )
    email = fields.Email(
        required=True,
        validate=validate.Length(max=120, error="E-posta en fazla 120 karakter olabilir."),
        error_messages={
            "required": "E-posta zorunludur.",
            "null": "E-posta boş bırakılamaz.",
            "invalid": "Geçerli bir e-posta adresi giriniz.",
        },
    )
    telefon = fields.String(
        allow_none=True,
        validate=telefon_dogrula,
        error_messages={"invalid": "Metin olmalıdır."},
    )
    sehir = fields.String(
        allow_none=True,
        validate=validate.OneOf(SEHIRLER, error="Geçerli bir il seçiniz."),
        error_messages={"invalid": "Metin olmalıdır."},
    )
    ilce = fields.String(
        allow_none=True,
        validate=validate.Length(max=50, error="İlçe en fazla 50 karakter olabilir."),
        error_messages={"invalid": "Metin olmalıdır."},
    )
    sifre = fields.String(
        required=True,
        validate=[validate.Length(min=8, max=128, error="Şifre en az 8 karakter olmalıdır."), sifre_gucu_dogrula],
        error_messages={"required": "Şifre zorunludur.", "null": "Şifre boş bırakılamaz."},
    )
    kvkk_onay = fields.Boolean(
        required=True,
        validate=kvkk_onay_dogrula,
        error_messages={
            "required": "KVKK onayı zorunludur.",
            "null": "KVKK onayı zorunludur.",
            "invalid": "Geçersiz onay değeri.",
        },
    )
    sartlar_onay = fields.Boolean(
        required=True,
        validate=sartlar_onay_dogrula,
        error_messages={
            "required": "Kullanım şartları onayı zorunludur.",
            "null": "Kullanım şartları onayı zorunludur.",
            "invalid": "Geçersiz onay değeri.",
        },
    )


class GirisSemasi(TemelSema):
    email = fields.Email(
        required=True,
        error_messages={
            "required": "E-posta zorunludur.",
            "null": "E-posta boş bırakılamaz.",
            "invalid": "Geçerli bir e-posta adresi giriniz.",
        },
    )
    sifre = fields.String(
        required=True,
        validate=validate.Length(min=1, error="Şifre boş bırakılamaz."),
        error_messages={"required": "Şifre zorunludur.", "null": "Şifre boş bırakılamaz."},
    )


class SifreDegistirSemasi(TemelSema):
    mevcut_sifre = fields.String(
        required=True,
        validate=validate.Length(min=1, error="Mevcut şifre boş bırakılamaz."),
        error_messages={"required": "Mevcut şifre zorunludur.", "null": "Mevcut şifre boş bırakılamaz."},
    )
    yeni_sifre = fields.String(
        required=True,
        validate=[validate.Length(min=8, max=128, error="Yeni şifre en az 8 karakter olmalıdır."), sifre_gucu_dogrula],
        error_messages={"required": "Yeni şifre zorunludur.", "null": "Yeni şifre boş bırakılamaz."},
    )


class EpostaDogrulaSemasi(Sema):
    token = metin(128, zorunlu=True)


class SifreSifirlaIsteSemasi(Sema):
    email = fields.Email(
        required=True,
        error_messages={
            "required": "E-posta zorunludur.",
            "null": "E-posta boş bırakılamaz.",
            "invalid": "Geçerli bir e-posta adresi giriniz.",
        },
    )


class SifreSifirlaSemasi(TemelSema):
    token = fields.String(
        required=True,
        validate=validate.Length(min=1, max=128, error="Geçerli bir sıfırlama kodu giriniz."),
        error_messages={"required": "Sıfırlama kodu zorunludur.", "null": "Sıfırlama kodu boş bırakılamaz."},
    )
    yeni_sifre = fields.String(
        required=True,
        validate=[validate.Length(min=8, max=128, error="Yeni şifre en az 8 karakter olmalıdır."), sifre_gucu_dogrula],
        error_messages={"required": "Yeni şifre zorunludur.", "null": "Yeni şifre boş bırakılamaz."},
    )