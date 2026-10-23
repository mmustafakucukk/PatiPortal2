import re
from marshmallow import Schema, EXCLUDE, ValidationError, validate
from app.utils.responses import hata_yaniti

# Türkiye telefon numarası için temel kontrol (ör. 05551234567 veya +905551234567)
TELEFON_REGEX = re.compile(r"^(\+90|0)?5\d{9}$")


def telefon_dogrula(deger):
    temiz = re.sub(r"[\s\-()]", "", deger or "")
    if not TELEFON_REGEX.match(temiz):
        raise ValidationError("Geçerli bir cep telefonu numarası giriniz (ör. 05551234567).")


# Sık kullanılan, tahmin edilmesi kolay şifreler (harf+rakam kuralını geçenler dahil)
YAYGIN_SIFRELER = frozenset({
    "password1", "password12", "password123", "parola123", "parola1234", "sifre1234", "sifre12345",
    "qwerty123", "qwerty1234", "abc12345", "abcd1234", "abcd12345", "a1234567", "a12345678",
    "12345678a", "123456789a", "1q2w3e4r", "1q2w3e4r5t", "iloveyou1", "admin1234", "admin12345",
    "test1234", "welcome1", "welcome123", "galatasaray1", "fenerbahce1", "besiktas1", "trabzonspor1",
})


def sifre_gucu_dogrula(deger):
    """En az bir harf ve bir rakam; tek karakter tekrarı ve yaygın şifreler kabul edilmez."""
    deger = deger or ""
    if not any(k.isalpha() for k in deger) or not any(k.isdigit() for k in deger):
        raise ValidationError("Şifre en az bir harf ve bir rakam içermelidir.")
    if len(set(deger)) < 4:
        raise ValidationError("Şifre çok kolay tahmin edilebilir; farklı karakterler kullanın.")
    if deger.lower() in YAYGIN_SIFRELER:
        raise ValidationError("Bu şifre çok yaygın; lütfen daha özgün bir şifre seçin.")


def kvkk_onay_dogrula(deger):
    if deger is not True:
        raise ValidationError("Devam etmek için KVKK aydınlatma metnini onaylamanız gerekiyor.")


class TemelSema(Schema):
    class Meta:
        unknown = EXCLUDE


def veriyi_dogrula(sema_sinifi, ham_veri):
    """
    Gelen JSON verisini verilen Marshmallow şemasıyla doğrular.
    Dönüş: (temiz_veri, hata_yaniti_tuple)
    """
    if not isinstance(ham_veri, dict):
        return None, hata_yaniti("Geçerli bir JSON nesnesi gönderilmelidir.", 400)

    sema = sema_sinifi()
    try:
        temiz_veri = sema.load(ham_veri)
        return temiz_veri, None
    except ValidationError as err:
        return None, hata_yaniti(
            "Girilen bilgilerde doğrulama hatası var.",
            400,
            alanlar=err.messages,
        )