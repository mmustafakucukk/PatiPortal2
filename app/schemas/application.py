from marshmallow import fields

from app.sabitler import BasvuruDurumu
from app.schemas.base import kvkk_onay_dogrula
from app.schemas.ortak import Sema, mantiksal, metin, secim, tam_sayi


class BasvuruOlusturSemasi(Sema):
    animal_id = tam_sayi(zorunlu=True, en_az=1)
    ev_tipi = metin(100, zorunlu=True, en_az=2)
    evde_cocuk_var = mantiksal()
    evde_baska_hayvan_var = mantiksal()
    aciklama = metin(2000, zorunlu=True, en_az=10)
    kvkk_onay = fields.Boolean(
        required=True,
        validate=kvkk_onay_dogrula,
        error_messages={
            "required": "KVKK onayı zorunludur.",
            "null": "KVKK onayı zorunludur.",
            "invalid": "Geçersiz onay değeri.",
        },
    )


class BasvuruReddetSemasi(Sema):
    degerlendirme_notu = metin(1000)


class BasvuruFiltreSemasi(Sema):
    durum = secim(BasvuruDurumu)
    animal_id = tam_sayi(en_az=1)