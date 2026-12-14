import json

from marshmallow import ValidationError, fields, validate

from app.sabitler import (
    IlanDurumu,
    SikayetDurumu,
    SikayetHedefi,
    SikayetNedeni,
)
from app.schemas.ortak import (
    Sema,
    mantiksal,
    metin,
    secim,
    tam_sayi,
    tarih,
    tarih_saat,
)


def _sozlesme_onay_dogrula(deger):
    if deger is not True:
        raise ValidationError("Teslim onayı için sahiplendirme taahhüdünü onaylamanız gerekiyor.")


# ------------------------------------------------------------------ Mesajlaşma ve buluşma
class KonusmaBaslatSemasi(Sema):
    animal_id = tam_sayi(zorunlu=True, en_az=1)


class MesajGonderSemasi(Sema):
    metin = metin(1000, zorunlu=True, en_az=1)


class DestekMesajiSemasi(Sema):
    """İletişim sayfasından yöneticiye yazılan ilk mesaj (isteğe bağlı)."""
    metin = metin(1000, en_az=1)


class SohbetTeslimSemasi(Sema):
    """Sohbetteki "Teslim ettim / Teslim aldım" düğmesi."""
    sozlesme_onay = fields.Boolean(
        required=True,
        validate=_sozlesme_onay_dogrula,
        error_messages={
            "required": "Sahiplendirme taahhüdü onayı zorunludur.",
            "null": "Sahiplendirme taahhüdü onayı zorunludur.",
            "invalid": "Geçersiz onay değeri.",
        },
    )
    teslim_notu = metin(1000)


class SayfalamaSemasi(Sema):
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=100, varsayilan=30)


class YeniMesajSemasi(Sema):
    """Akıllı yoklama: `sonra_id`'den sonra gelen mesajları ister."""
    sonra_id = tam_sayi(zorunlu=True, en_az=0)


class BulusmaOnerisiSemasi(Sema):
    tarih_saat = tarih_saat(zorunlu=True)
    yer = metin(200, zorunlu=True, en_az=3)
    not_metni = metin(500)


# ------------------------------------------------------------------ Çift onaylı teslim ve takip
class TeslimOnaySemasi(Sema):
    application_id = tam_sayi(zorunlu=True, en_az=1)
    sozlesme_onay = fields.Boolean(
        required=True,
        validate=_sozlesme_onay_dogrula,
        error_messages={
            "required": "Sahiplendirme taahhüdü onayı zorunludur.",
            "null": "Sahiplendirme taahhüdü onayı zorunludur.",
            "invalid": "Geçersiz onay değeri.",
        },
    )
    teslim_notu = metin(1000)


class GuncellemeSemasi(Sema):
    metin = metin(1000, zorunlu=True, en_az=5)


class DegerlendirmeSemasi(Sema):
    puan = tam_sayi(zorunlu=True, en_az=1, en_fazla=5)
    yorum = metin(500)


# ------------------------------------------------------------------ Bildirim ve kayıtlı arama
class BildirimFiltreSemasi(Sema):
    sadece_okunmamis = mantiksal(varsayilan=False)
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=50, varsayilan=20)


def _filtre_boyutu(deger):
    if len(deger) > 20 or len(json.dumps(deger, ensure_ascii=False, default=str)) > 2000:
        raise ValidationError("Filtre çok büyük.")


class KayitliAramaSemasi(Sema):
    ad = metin(100)
    filtre = fields.Dict(
        required=True,
        validate=_filtre_boyutu,
        error_messages={
            "required": "Filtre nesnesi zorunludur.",
            "null": "Filtre boş bırakılamaz.",
            "invalid": "JSON nesnesi olmalıdır.",
        },
    )
    bildirim_istiyor = mantiksal(varsayilan=True)


# ------------------------------------------------------------------ Şikayet ve moderasyon
class SikayetOlusturSemasi(Sema):
    hedef_tur = secim(SikayetHedefi, zorunlu=True)
    hedef_id = tam_sayi(zorunlu=True, en_az=1)
    neden = secim(SikayetNedeni, zorunlu=True)
    aciklama = metin(1000)


class SikayetFiltreSemasi(Sema):
    durum = secim(SikayetDurumu)
    hedef_tur = secim(SikayetHedefi)
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=100, varsayilan=20)


class SikayetSonuclandirSemasi(Sema):
    durum = fields.String(
        required=True,
        validate=validate.OneOf(
            [SikayetDurumu.INCELENIYOR.value, SikayetDurumu.SONUCLANDI.value, SikayetDurumu.REDDEDILDI.value],
            error="Geçerli durumlar: inceleniyor, sonuclandi, reddedildi.",
        ),
        error_messages={"required": "Durum zorunludur.", "null": "Durum boş bırakılamaz."},
    )
    karar = metin(1000)


class ModerasyonNotuSemasi(Sema):
    not_metni = metin(1000)


class KullaniciAskiSemasi(Sema):
    neden = metin(500, zorunlu=True, en_az=3)
    kara_listeye_ekle = mantiksal(varsayilan=False)


class ModerasyonIlanFiltreSemasi(Sema):
    durum = secim(IlanDurumu, varsayilan=IlanDurumu.ONAY_BEKLIYOR)
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=50, varsayilan=20)


class IslemKaydiFiltreSemasi(Sema):
    baslangic = tarih()
    bitis = tarih()
    kullanici_id = tam_sayi(en_az=1)
    islem_turu = metin(50)
    hedef_tablo = metin(50)
    sayfa = tam_sayi(en_az=1, varsayilan=1)
    limit = tam_sayi(en_az=1, en_fazla=100, varsayilan=20)