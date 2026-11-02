from marshmallow import ValidationError, fields, validate, validates_schema

from app.sabitler import (
    AsiBeyani,
    Cinsiyet,
    HayvanSiralama,
    IlanDurumu,
    IletisimTercihi,
    Uyum,
)
from app.schemas.ortak import (
    ZORUNLU,
    Sema,
    mantiksal,
    metin,
    secim,
    sehir,
    tam_sayi,
    tarih,
)


class HayvanFiltreSemasi(Sema):
    sehir = sehir()
    ilce = metin(50)
    tur_id = tam_sayi(en_az=1)
    cinsiyet = secim(Cinsiyet)
    yas_min = tam_sayi(en_az=0, en_fazla=30)
    yas_max = tam_sayi(en_az=0, en_fazla=30)
    asilar_tam = mantiksal()
    kisir = mantiksal()
    acil = mantiksal()
    uyum_cocuk = secim(Uyum)
    uyum_diger_hayvan = secim(Uyum)
    sahip_id = tam_sayi(en_az=1)
    durum = secim(IlanDurumu)  # sadece moderatör/admin veya sahip listesinde
    aktif = mantiksal()  # /benim: true ise yuvasını bulmuş ilanlar listeden çıkar
    arama = metin(50)
    siralama = secim(HayvanSiralama, varsayilan=HayvanSiralama.YENI)
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=50, varsayilan=12)

    @validates_schema
    def _yas_araligi(self, veri, **kwargs):
        if (
            veri.get("yas_min") is not None
            and veri.get("yas_max") is not None
            and veri["yas_min"] > veri["yas_max"]
        ):
            raise ValidationError("En küçük yaş, en büyük yaştan büyük olamaz.", "yas_min")


class HayvanSemasi(Sema):
    ad = metin(50, zorunlu=True, en_az=2)
    tur_id = tam_sayi(zorunlu=True, en_az=1)
    cins = metin(50)
    cinsiyet = secim(Cinsiyet, zorunlu=True)
    dogum_tarihi = tarih(gelecek_olabilir=False)
    dogum_tarihi_tahmini = mantiksal(varsayilan=False)
    yaklasik_yas_ay = tam_sayi(en_az=0, en_fazla=360)
    saglik_durumu = metin(2000)
    karakter_notu = metin(1000)
    kisirlastirildi = mantiksal(varsayilan=False)
    asi_beyani = secim(AsiBeyani, varsayilan=AsiBeyani.BILINMIYOR)
    uyum_cocuk = secim(Uyum, varsayilan=Uyum.BILINMIYOR)
    uyum_diger_hayvan = secim(Uyum, varsayilan=Uyum.BILINMIYOR)
    sehir = sehir(zorunlu=True)
    ilce = metin(50)
    sahiplendirme_nedeni = metin(1000)
    ev_ortami_notu = metin(1000)
    acil = mantiksal(varsayilan=False)
    iletisim_tercihi = secim(IletisimTercihi, varsayilan=IletisimTercihi.SADECE_MESAJ)
    taslak = mantiksal(varsayilan=False)

    @validates_schema
    def _yas_tek_yoldan(self, veri, **kwargs):
        if veri.get("dogum_tarihi") is not None and veri.get("yaklasik_yas_ay") is not None:
            raise ValidationError(
                "Doğum tarihi ile yaklaşık yaş aynı anda gönderilemez.",
                "yaklasik_yas_ay",
            )


class HayvanTuruSemasi(Sema):
    ad = metin(30, zorunlu=True)


_EN_FAZLA_30 = validate.Length(max=30, error="En fazla 30 aşı seçilebilir.")
_LISTE_MESAJLARI = {"required": ZORUNLU, "null": ZORUNLU, "invalid": "Liste olmalıdır."}


class ZorunluAsiSemasi(Sema):
    asi_turu_id = tam_sayi(zorunlu=True, en_az=1)
    tekrar_araligi_gun = tam_sayi(en_az=1, en_fazla=3650)


class ZorunluAsilarSemasi(Sema):
    """
    PUT /api/hayvan-turleri/<id>/zorunlu-asilar – iki biçimden biri gönderilir:
      {"asi_turu_idleri": [1, 2]}
      {"asilar": [{"asi_turu_id": 1, "tekrar_araligi_gun": 365}]}
    """
    asi_turu_idleri = fields.List(
        fields.Integer(
            strict=True,
            validate=validate.Range(min=1, error="Geçerli bir aşı türü ID giriniz."),
            error_messages={"invalid": "Tam sayı olmalıdır."},
        ),
        validate=_EN_FAZLA_30,
        error_messages=_LISTE_MESAJLARI,
    )
    asilar = fields.List(
        fields.Nested(ZorunluAsiSemasi),
        validate=_EN_FAZLA_30,
        error_messages=_LISTE_MESAJLARI,
    )

    @validates_schema
    def _bir_bicim_secilmeli(self, veri, **kwargs):
        if ("asi_turu_idleri" in veri) == ("asilar" in veri):
            raise ValidationError("asi_turu_idleri veya asilar alanlarından birini gönderin.", "asilar")