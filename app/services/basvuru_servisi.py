"""
Sahiplendirme başvuruları iş kuralları – PatiPortal 2.
"""

from flask_login import current_user
from sqlalchemy import exists, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (
    Hayvan,
    Konusma,
    Kullanici,
    KullaniciDeneyimi,
    SahiplendirmeBasvurusu,
    SahiplendirmeKaydi,
    simdi,
)
from app.sabitler import (
    AKTIF_BASVURU_DURUMLARI,
    BasvuruDurumu,
    BildirimTuru,
    HedefTuru,
    IlanDurumu,
    IletisimTercihi,
    Islem,
)
from app.services.bildirim_servisi import bildirim_olustur
from app.services.hayvan_servisi import hayvan_durumunu_degistir
from app.services.ortak import bul_veya_404, logla
from app.services.sahiplik_yetkisi import engelleme_kontrol
from app.utils.hatalar import ApiHatasi

OTOMATIK_KAPANMA_NEDENI = "İlan başkasına verildi"
ILAN_MAKS_BEKLEYEN = 20
KULLANICI_MAKS_BEKLEYEN = 10

YUKLEME = (
    joinedload(SahiplendirmeBasvurusu.hayvan).joinedload(Hayvan.tur),
    joinedload(SahiplendirmeBasvurusu.hayvan).joinedload(Hayvan.sahip),
    joinedload(SahiplendirmeBasvurusu.hayvan).selectinload(Hayvan.fotograflar),
    joinedload(SahiplendirmeBasvurusu.kullanici)
    .selectinload(Kullanici.deneyimler)
    .joinedload(KullaniciDeneyimi.hayvan_turu),
    joinedload(SahiplendirmeBasvurusu.sahip),
    joinedload(SahiplendirmeBasvurusu.kayit),
)


def basvuru_sozluge_cevir(basvuru, bakan_kullanici_id=None):
    """
    Telefon yalnızca başvuru onaylandıktan sonra ve kullanıcının görünürlük tercihi
    izin veriyorsa karşı tarafa eklenir.
    """
    onayli = basvuru.durum == BasvuruDurumu.ONAYLANDI
    taraf_mi = bakan_kullanici_id in (basvuru.kullanici_id, basvuru.sahip_id)
    iletisim_acik = onayli and taraf_mi

    veri = basvuru.to_dict(iletisim=iletisim_acik)

    sahip_bilgi = basvuru.sahip.ozet()
    if (
        iletisim_acik
        and basvuru.sahip.telefon_paylasilabilir
        and basvuru.hayvan.iletisim_tercihi == IletisimTercihi.MESAJ_VE_TELEFON
    ):
        sahip_bilgi["telefon"] = basvuru.sahip.telefon
    veri["sahip"] = sahip_bilgi

    if basvuru.kayit is not None:
        veri["sahiplendirme_kaydi"] = {
            "id": basvuru.kayit.id,
            "durum": basvuru.kayit.durum,
            "sahip_onay_tarihi": (
                basvuru.kayit.sahip_onay_tarihi.isoformat()
                if basvuru.kayit.sahip_onay_tarihi
                else None
            ),
            "yeni_sahip_onay_tarihi": (
                basvuru.kayit.yeni_sahip_onay_tarihi.isoformat()
                if basvuru.kayit.yeni_sahip_onay_tarihi
                else None
            ),
        }
    else:
        veri["sahiplendirme_kaydi"] = None

    return veri


def _konusma_bagla(basvuru):
    """Başvuru için konuşma yoksa açar, varsa basvuru_id ile ilişkilendirir (commit etmez)."""
    a_id, b_id = Konusma.sirala(basvuru.kullanici_id, basvuru.sahip_id)
    konusma = db.session.scalar(
        db.select(Konusma).where(
            Konusma.hayvan_id == basvuru.hayvan_id,
            Konusma.kullanici_a_id == a_id,
            Konusma.kullanici_b_id == b_id,
        )
    )
    if konusma is None:
        konusma = Konusma(
            hayvan_id=basvuru.hayvan_id,
            basvuru_id=basvuru.id,
            kullanici_a_id=a_id,
            kullanici_b_id=b_id,
        )
        db.session.add(konusma)
    elif konusma.basvuru_id is None:
        konusma.basvuru_id = basvuru.id
    return konusma


def basvuru_olustur(veri):
    hayvan = bul_veya_404(Hayvan, veri["animal_id"], "İlan bulunamadı.")

    if hayvan.sahip_id == current_user.id:
        raise ApiHatasi("Kendi ilanınıza başvuru yapamazsınız.", 400)

    engelleme_kontrol(hayvan.sahip_id, "Bu ilana başvuru yapılamaz.")

    if not hayvan.basvuruya_acik_mi:
        raise ApiHatasi("Bu ilan şu an sahiplendirme başvurusuna açık değil.", 409)

    aktif_var = db.session.scalar(
        db.select(SahiplendirmeBasvurusu.id).where(
            SahiplendirmeBasvurusu.hayvan_id == hayvan.id,
            SahiplendirmeBasvurusu.kullanici_id == current_user.id,
            SahiplendirmeBasvurusu.durum.in_(AKTIF_BASVURU_DURUMLARI),
        )
    )
    if aktif_var is not None:
        raise ApiHatasi("Bu ilan için zaten aktif bir başvurunuz var.", 409)

    ilan_bekleyen = int(
        db.session.scalar(
            db.select(func.count(SahiplendirmeBasvurusu.id)).where(
                SahiplendirmeBasvurusu.hayvan_id == hayvan.id,
                SahiplendirmeBasvurusu.durum == BasvuruDurumu.BEKLEMEDE,
            )
        )
        or 0
    )
    if ilan_bekleyen >= ILAN_MAKS_BEKLEYEN:
        raise ApiHatasi("Bu ilan şu an en fazla bekleyen başvuru sınırına ulaşmış.", 409)

    kullanici_bekleyen = int(
        db.session.scalar(
            db.select(func.count(SahiplendirmeBasvurusu.id)).where(
                SahiplendirmeBasvurusu.kullanici_id == current_user.id,
                SahiplendirmeBasvurusu.durum == BasvuruDurumu.BEKLEMEDE,
            )
        )
        or 0
    )
    if kullanici_bekleyen >= KULLANICI_MAKS_BEKLEYEN:
        raise ApiHatasi(
            f"Aynı anda en fazla {KULLANICI_MAKS_BEKLEYEN} bekleyen başvurunuz olabilir.", 409
        )

    basvuru = SahiplendirmeBasvurusu(
        hayvan_id=hayvan.id,
        kullanici_id=current_user.id,
        sahip_id=hayvan.sahip_id,
        ev_tipi=veri["ev_tipi"],
        evde_cocuk_var=veri.get("evde_cocuk_var"),
        evde_baska_hayvan_var=veri.get("evde_baska_hayvan_var"),
        aciklama=veri["aciklama"],
        kvkk_onay_tarihi=simdi(),
        durum=BasvuruDurumu.BEKLEMEDE,
    )
    try:
        db.session.add(basvuru)
        db.session.flush()
        _konusma_bagla(basvuru)
        logla(
            Islem.BASVURU_OLUSTURULDU,
            basvuru,
            f"Kullanıcı #{current_user.id} → İlan #{hayvan.id} ({hayvan.ad}) başvurusu",
        )
        bildirim_olustur(
            hayvan.sahip_id,
            BildirimTuru.YENI_BASVURU,
            f"{hayvan.ad} için yeni başvuru",
            f"{current_user.gorunen_ad} ilanınıza başvurdu.",
            HedefTuru.BASVURU,
            basvuru.id,
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiHatasi("Bu ilan için zaten aktif bir başvurunuz var.", 409) from None

    return bul_veya_404(SahiplendirmeBasvurusu, basvuru.id, secenekler=list(YUKLEME))


def giden_basvurular(filtre):
    sorgu = (
        db.select(SahiplendirmeBasvurusu)
        .options(*YUKLEME)
        .where(SahiplendirmeBasvurusu.kullanici_id == current_user.id)
    )
    if filtre.get("durum"):
        sorgu = sorgu.where(SahiplendirmeBasvurusu.durum == BasvuruDurumu(filtre["durum"]))
    if filtre.get("animal_id"):
        sorgu = sorgu.where(SahiplendirmeBasvurusu.hayvan_id == filtre["animal_id"])
    sorgu = sorgu.order_by(SahiplendirmeBasvurusu.basvuru_tarihi.desc(), SahiplendirmeBasvurusu.id.desc())
    return db.session.scalars(sorgu).all()


def gelen_basvurular(filtre):
    sorgu = (
        db.select(SahiplendirmeBasvurusu)
        .options(*YUKLEME)
        .where(SahiplendirmeBasvurusu.sahip_id == current_user.id)
    )
    if filtre.get("durum"):
        sorgu = sorgu.where(SahiplendirmeBasvurusu.durum == BasvuruDurumu(filtre["durum"]))
    if filtre.get("animal_id"):
        sorgu = sorgu.where(SahiplendirmeBasvurusu.hayvan_id == filtre["animal_id"])
    sorgu = sorgu.order_by(SahiplendirmeBasvurusu.basvuru_tarihi.desc(), SahiplendirmeBasvurusu.id.desc())
    return db.session.scalars(sorgu).all()


def basvuru_detay(basvuru_id):
    basvuru = bul_veya_404(
        SahiplendirmeBasvurusu, basvuru_id, "Başvuru bulunamadı.", secenekler=list(YUKLEME)
    )
    if current_user.id not in (basvuru.kullanici_id, basvuru.sahip_id) and not current_user.moderator_mu:
        raise ApiHatasi("Bu başvuruyu görüntüleme yetkiniz yok.", 403)
    return basvuru


def _sahip_basvurusu_getir(basvuru_id):
    basvuru = bul_veya_404(
        SahiplendirmeBasvurusu, basvuru_id, "Başvuru bulunamadı.", secenekler=list(YUKLEME)
    )
    if basvuru.sahip_id != current_user.id:
        raise ApiHatasi("Bu başvuruyu yalnızca ilan sahibi değerlendirebilir.", 403)
    return basvuru


def basvuru_onay_islemleri(basvuru, degerlendiren_id):
    """
    Başvuruyu onaylar: ilan rezerve olur (hayvanlar listesinden düşer), diğer bekleyen
    başvurular kapanır, başvurana bildirim gider. COMMIT ETMEZ.
    Hem "Onayla" düğmesi hem de sohbetteki "Teslim ettim / aldım" akışı bunu kullanır.
    """
    if basvuru.durum != BasvuruDurumu.BEKLEMEDE:
        raise ApiHatasi("Sadece beklemedeki başvurular onaylanabilir.", 409)

    hayvan = basvuru.hayvan
    if hayvan.durum != IlanDurumu.YAYINDA:
        raise ApiHatasi("Bu ilan şu an onaylamaya uygun değil.", 409)

    zaman = simdi()
    basvuru.durum = BasvuruDurumu.ONAYLANDI
    basvuru.degerlendiren_id = degerlendiren_id
    basvuru.degerlendirme_tarihi = zaman

    hayvan_durumunu_degistir(hayvan, IlanDurumu.REZERVE)
    _konusma_bagla(basvuru)
    logla(
        Islem.BASVURU_ONAYLANDI,
        basvuru,
        f"Başvuru #{basvuru.id} onaylandı (İlan #{hayvan.id} - {hayvan.ad})",
    )
    bildirim_olustur(
        basvuru.kullanici_id,
        BildirimTuru.BASVURU_ONAYLANDI,
        f"{hayvan.ad} başvurunuz onaylandı",
        "İlan sahibi başvurunuzu onayladı. Mesajlaşma üzerinden buluşma planlayabilirsiniz.",
        HedefTuru.BASVURU,
        basvuru.id,
    )

    diger_basvurular = db.session.scalars(
        db.select(SahiplendirmeBasvurusu).where(
            SahiplendirmeBasvurusu.hayvan_id == hayvan.id,
            SahiplendirmeBasvurusu.id != basvuru.id,
            SahiplendirmeBasvurusu.durum == BasvuruDurumu.BEKLEMEDE,
        )
    ).all()
    for diger in diger_basvurular:
        diger.durum = BasvuruDurumu.ILAN_KAPANDI
        diger.otomatik_kapanma_nedeni = OTOMATIK_KAPANMA_NEDENI
        diger.degerlendiren_id = degerlendiren_id
        diger.degerlendirme_tarihi = zaman
        logla(Islem.BASVURU_OTOMATIK_KAPANDI, diger, f"Otomatik kapanma: {OTOMATIK_KAPANMA_NEDENI}")
        bildirim_olustur(
            diger.kullanici_id,
            BildirimTuru.BASVURU_KAPANDI,
            f"{hayvan.ad} başvurunuz kapandı",
            OTOMATIK_KAPANMA_NEDENI,
            HedefTuru.BASVURU,
            diger.id,
        )
    return basvuru


def basvuru_onayla(basvuru_id):
    basvuru = _sahip_basvurusu_getir(basvuru_id)
    basvuru_onay_islemleri(basvuru, current_user.id)
    db.session.commit()
    return basvuru


def basvuru_reddet(basvuru_id, veri):
    basvuru = _sahip_basvurusu_getir(basvuru_id)

    if basvuru.durum != BasvuruDurumu.BEKLEMEDE:
        raise ApiHatasi("Sadece beklemedeki başvurular reddedilebilir.", 409)

    not_metni = veri.get("degerlendirme_notu")
    basvuru.durum = BasvuruDurumu.REDDEDILDI
    basvuru.degerlendirme_notu = not_metni
    basvuru.degerlendiren_id = current_user.id
    basvuru.degerlendirme_tarihi = simdi()

    logla(
        Islem.BASVURU_REDDEDILDI,
        basvuru,
        f"Başvuru #{basvuru.id} reddedildi" + (f" ({not_metni})" if not_metni else ""),
    )
    bildirim_olustur(
        basvuru.kullanici_id,
        BildirimTuru.BASVURU_REDDEDILDI,
        f"{basvuru.hayvan.ad} başvurunuz reddedildi",
        not_metni or "İlan sahibi başvurunuzu onaylamadı.",
        HedefTuru.BASVURU,
        basvuru.id,
    )
    db.session.commit()
    return basvuru


def basvuru_geri_cek(basvuru_id):
    basvuru = bul_veya_404(
        SahiplendirmeBasvurusu, basvuru_id, "Başvuru bulunamadı.", secenekler=list(YUKLEME)
    )
    if basvuru.kullanici_id != current_user.id:
        raise ApiHatasi("Sadece kendi başvurunuzu geri çekebilirsiniz.", 403)

    if basvuru.durum not in AKTIF_BASVURU_DURUMLARI:
        raise ApiHatasi("Sadece beklemedeki veya onaylı başvurular geri çekilebilir.", 409)

    if basvuru.durum == BasvuruDurumu.ONAYLANDI:
        teslim_basladi = db.session.scalar(
            db.select(exists().where(SahiplendirmeKaydi.basvuru_id == basvuru.id))
        )
        if teslim_basladi:
            raise ApiHatasi("Teslim onayı başlamış bir başvuru geri çekilemez.", 409)
        if basvuru.hayvan.durum == IlanDurumu.REZERVE:
            hayvan_durumunu_degistir(basvuru.hayvan, IlanDurumu.YAYINDA)

    basvuru.durum = BasvuruDurumu.GERI_CEKILDI
    logla(Islem.BASVURU_GERI_CEKILDI, basvuru, f"Başvuru #{basvuru.id} geri çekildi")
    db.session.commit()
    return basvuru