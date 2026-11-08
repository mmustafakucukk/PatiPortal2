"""
Şikayetler, ilan moderasyon kuyruğu, kullanıcı askıya alma ve kara liste – PatiPortal 2.
"""

from datetime import timedelta

from flask_login import current_user
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Hayvan, KaraListe, Konusma, Kullanici, Mesaj, Sikayet, simdi
from app.sabitler import (
    BildirimTuru,
    HedefTuru,
    IlanDurumu,
    Islem,
    KapanmaNedeni,
    SikayetDurumu,
    SikayetHedefi,
)
from app.services.bildirim_servisi import bildirim_olustur
from app.services.hayvan_servisi import (
    ILAN_SURESI_GUN,
    YUKLEME_SECENEKLERI,
    hayvanlari_sozluge_cevir,
    ilan_kapatma_yan_etkileri,
)
from app.services.ortak import bul_veya_404, logla, sayfala
from app.utils.crypto import email_ozeti
from app.utils.hatalar import ApiHatasi


# ------------------------------------------------------------------ Şikayetler
def _hedef_var_mi(hedef_tur, hedef_id):
    model_haritasi = {
        SikayetHedefi.ILAN: Hayvan,
        SikayetHedefi.KULLANICI: Kullanici,
        SikayetHedefi.MESAJ: Mesaj,
    }
    model = model_haritasi[hedef_tur]
    kayit = bul_veya_404(model, hedef_id, "Şikayet edilen kayıt bulunamadı.")
    if hedef_tur == SikayetHedefi.MESAJ:
        # Yalnızca mesajın geçtiği konuşmanın tarafları o mesajı şikayet edebilir.
        konusma = db.session.get(Konusma, kayit.konusma_id)
        if konusma is None or current_user.id not in (konusma.kullanici_a_id, konusma.kullanici_b_id):
            raise ApiHatasi("Şikayet edilen kayıt bulunamadı.", 404)


def sikayet_olustur(veri):
    hedef_tur = SikayetHedefi(veri["hedef_tur"])
    hedef_id = veri["hedef_id"]
    _hedef_var_mi(hedef_tur, hedef_id)

    if hedef_tur == SikayetHedefi.KULLANICI and hedef_id == current_user.id:
        raise ApiHatasi("Kendinizi şikayet edemezsiniz.", 400)

    sikayet = Sikayet(
        bildiren_id=current_user.id,
        hedef_tur=hedef_tur,
        hedef_id=hedef_id,
        neden=veri["neden"],
        aciklama=veri.get("aciklama"),
        durum=SikayetDurumu.ACIK,
    )
    db.session.add(sikayet)
    logla(
        Islem.SIKAYET_OLUSTURULDU,
        sikayet,
        f"Şikayet: {hedef_tur.value} #{hedef_id} ({veri['neden']})",
    )
    db.session.commit()
    return bul_veya_404(
        Sikayet,
        sikayet.id,
        secenekler=[joinedload(Sikayet.bildiren), joinedload(Sikayet.ilgilenen)],
    )


def sikayetleri_listele(filtre):
    sorgu = db.select(Sikayet)
    if filtre.get("durum"):
        sorgu = sorgu.where(Sikayet.durum == SikayetDurumu(filtre["durum"]))
    if filtre.get("hedef_tur"):
        sorgu = sorgu.where(Sikayet.hedef_tur == SikayetHedefi(filtre["hedef_tur"]))
    sorgu = sorgu.order_by(Sikayet.tarih.desc(), Sikayet.id.desc())

    kayitlar, sayfalama = sayfala(
        sorgu,
        filtre["sayfa"],
        filtre["limit"],
        secenekler=(joinedload(Sikayet.bildiren), joinedload(Sikayet.ilgilenen)),
    )
    return {"kayitlar": [s.to_dict() for s in kayitlar], "sayfalama": sayfalama}


def sikayet_sonuclandir(sikayet_id, veri):
    sikayet = bul_veya_404(
        Sikayet,
        sikayet_id,
        "Şikayet bulunamadı.",
        secenekler=[joinedload(Sikayet.bildiren), joinedload(Sikayet.ilgilenen)],
    )
    yeni_durum = SikayetDurumu(veri["durum"])
    sikayet.durum = yeni_durum
    sikayet.ilgilenen_id = current_user.id
    if "karar" in veri:
        sikayet.karar = veri["karar"]
    if yeni_durum in (SikayetDurumu.SONUCLANDI, SikayetDurumu.REDDEDILDI):
        sikayet.karar_tarihi = simdi()

    logla(Islem.SIKAYET_SONUCLANDI, sikayet, f"Şikayet #{sikayet.id} → {yeni_durum.value}")
    db.session.commit()
    return sikayet


# ------------------------------------------------------------------ İlan moderasyonu
def moderasyon_ilan_listesi(filtre):
    sorgu = db.select(Hayvan).where(Hayvan.durum == IlanDurumu(filtre["durum"]))
    sorgu = sorgu.order_by(Hayvan.olusturma_tarihi.asc(), Hayvan.id.asc())
    hayvanlar, sayfalama = sayfala(sorgu, filtre["sayfa"], filtre["limit"], YUKLEME_SECENEKLERI)
    return {
        "kayitlar": hayvanlari_sozluge_cevir(hayvanlar, detay=True, sahip_gorunumu=True),
        "sayfalama": sayfalama,
    }


def ilan_onayla(hayvan_id, not_metni=None):
    hayvan = bul_veya_404(Hayvan, hayvan_id, "İlan bulunamadı.", secenekler=list(YUKLEME_SECENEKLERI))
    if hayvan.durum != IlanDurumu.ONAY_BEKLIYOR:
        raise ApiHatasi("Sadece onay bekleyen ilanlar onaylanabilir.", 409)

    zaman = simdi()
    hayvan.durum = IlanDurumu.YAYINDA
    hayvan.moderator_id = current_user.id
    hayvan.moderasyon_notu = not_metni
    hayvan.yayin_tarihi = zaman
    hayvan.bitis_tarihi = zaman + timedelta(days=ILAN_SURESI_GUN)
    hayvan.hatirlatma_gonderildi = False

    logla(Islem.ILAN_ONAYLANDI, hayvan, f"İlan #{hayvan.id} ({hayvan.ad}) moderatör tarafından onaylandı")
    bildirim_olustur(
        hayvan.sahip_id,
        BildirimTuru.ILAN_ONAYLANDI,
        f"{hayvan.ad} ilanınız yayınlandı",
        "İlanınız moderasyon onayından geçti ve yayına alındı.",
        HedefTuru.HAYVAN,
        hayvan.id,
    )
    db.session.commit()
    return hayvan


def ilan_reddet(hayvan_id, not_metni=None):
    hayvan = bul_veya_404(Hayvan, hayvan_id, "İlan bulunamadı.", secenekler=list(YUKLEME_SECENEKLERI))
    if hayvan.durum != IlanDurumu.ONAY_BEKLIYOR:
        raise ApiHatasi("Sadece onay bekleyen ilanlar reddedilebilir.", 409)

    hayvan.durum = IlanDurumu.REDDEDILDI
    hayvan.moderator_id = current_user.id
    hayvan.moderasyon_notu = not_metni

    logla(
        Islem.ILAN_REDDEDILDI,
        hayvan,
        f"İlan #{hayvan.id} reddedildi" + (f" ({not_metni})" if not_metni else ""),
    )
    bildirim_olustur(
        hayvan.sahip_id,
        BildirimTuru.ILAN_REDDEDILDI,
        f"{hayvan.ad} ilanınız onaylanmadı",
        not_metni or "İlanınız platform kurallarına uygun bulunmadı.",
        HedefTuru.HAYVAN,
        hayvan.id,
    )
    db.session.commit()
    return hayvan


def ilan_kaldir(hayvan_id, not_metni=None):
    hayvan = bul_veya_404(Hayvan, hayvan_id, "İlan bulunamadı.", secenekler=list(YUKLEME_SECENEKLERI))
    if hayvan.durum == IlanDurumu.KAPATILDI:
        raise ApiHatasi("Bu ilan zaten kapalı.", 409)

    hayvan.moderator_id = current_user.id
    hayvan.moderasyon_notu = not_metni
    ilan_kapatma_yan_etkileri(
        hayvan,
        KapanmaNedeni.MODERATOR_KALDIRDI,
        not_metni or "İlan moderasyon tarafından yayından kaldırıldı",
    )
    logla(
        Islem.ILAN_KALDIRILDI,
        hayvan,
        f"İlan #{hayvan.id} yayından kaldırıldı" + (f" ({not_metni})" if not_metni else ""),
    )
    bildirim_olustur(
        hayvan.sahip_id,
        BildirimTuru.ILAN_KALDIRILDI,
        f"{hayvan.ad} ilanınız yayından kaldırıldı",
        not_metni or "İlanınız topluluk kurallarına aykırılık nedeniyle kaldırıldı.",
        HedefTuru.HAYVAN,
        hayvan.id,
    )
    db.session.commit()
    return hayvan


# ------------------------------------------------------------------ Kullanıcı askıya alma & kara liste
def kullanici_askiya_al(kullanici_id, veri):
    kullanici = bul_veya_404(Kullanici, kullanici_id, "Kullanıcı bulunamadı.")
    if kullanici.id == current_user.id:
        raise ApiHatasi("Kendi hesabınızı askıya alamazsınız.", 400)
    if kullanici.admin_mi:
        raise ApiHatasi("Sistem yöneticisi hesabı askıya alınamaz.", 403)
    if kullanici.moderator_mu and not current_user.admin_mi:
        raise ApiHatasi("Bir moderatörü yalnızca sistem yöneticisi askıya alabilir.", 403)

    zaman = simdi()
    kullanici.askiya_alindi = True
    kullanici.askiya_nedeni = veri["neden"]
    kullanici.askiya_alinma_tarihi = zaman

    logla(Islem.KULLANICI_ASKIYA_ALINDI, kullanici, f"Kullanıcı #{kullanici.id} askıya alındı")

    if veri.get("kara_listeye_ekle"):
        ozet_deger = email_ozeti(kullanici.email)
        mevcut = db.session.scalar(db.select(KaraListe.id).where(KaraListe.email_hash == ozet_deger))
        if mevcut is None:
            kl = KaraListe(
                email_hash=ozet_deger,
                neden=veri["neden"],
                ekleyen_id=current_user.id,
            )
            db.session.add(kl)
            logla(Islem.KARA_LISTEYE_EKLENDI, kl, f"Kullanıcı #{kullanici.id} kara listeye eklendi")

    db.session.commit()
    return kullanici


def kullanici_askidan_cikar(kullanici_id):
    kullanici = bul_veya_404(Kullanici, kullanici_id, "Kullanıcı bulunamadı.")
    if not kullanici.askiya_alindi:
        raise ApiHatasi("Bu kullanıcı zaten askıda değil.", 409)

    kullanici.askiya_alindi = False
    kullanici.askiya_nedeni = None
    kullanici.askiya_alinma_tarihi = None
    logla(Islem.KULLANICI_ASKIDAN_CIKARILDI, kullanici, f"Kullanıcı #{kullanici.id} askıdan çıkarıldı")
    db.session.commit()
    return kullanici