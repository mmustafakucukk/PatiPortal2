from marshmallow import ValidationError, fields, validates_schema

from app.sabitler import Rol, TelefonGorunurluk
from app.schemas.base import telefon_dogrula
from app.schemas.ortak import Sema, mantiksal, metin, secim, sehir, tam_sayi


class ProfilGuncelleSemasi(Sema):
    ad_soyad = metin(100, en_az=2, null_olabilir=False)
    telefon = fields.String(
        allow_none=True,
        validate=telefon_dogrula,
        error_messages={"invalid": "Metin olmalıdır."},
    )
    sehir = sehir()
    ilce = metin(50)
    hakkinda = metin(500)
    onceden_hayvan_bakti = mantiksal()
    telefon_gorunurluk = secim(TelefonGorunurluk)


class DeneyimSemasi(Sema):
    hayvan_turu_id = tam_sayi(en_az=1)
    diger_tur = metin(30, en_az=2)
    sure_ay = tam_sayi(zorunlu=True, en_az=1, en_fazla=600)
    hala_yaninda = mantiksal(varsayilan=False)
    aciklama = metin(300)

    @validates_schema
    def tur_kontrolu(self, veri, **kwargs):
        tur_var = veri.get("hayvan_turu_id") is not None
        diger_var = veri.get("diger_tur") is not None
        if tur_var == diger_var:
            raise ValidationError(
                "hayvan_turu_id veya diger_tur alanlarından tam olarak biri doldurulmalıdır.",
                "hayvan_turu_id",
            )


class KullaniciFiltreSemasi(Sema):
    rol = secim(Rol)
    aktif = mantiksal()
    askiya_alindi = mantiksal()
    arama = metin(100)
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=100, varsayilan=20)


class KullaniciGuncelleSemasi(Sema):
    rol = secim(Rol)
    aktif = mantiksal()