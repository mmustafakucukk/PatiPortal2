"""
İlan (hayvan) iş kuralları – PatiPortal 2.
"""

import calendar
from datetime import date, timedelta

from flask import current_app
from flask_login import current_user
from sqlalchemy import exists, func, not_, or_
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (
    Hayvan,
    HayvanTuru,
    Konusma,
    SahiplendirmeBasvurusu,
    SahiplendirmeKaydi,
    simdi,
)
from app.sabitler import (
    BasvuruDurumu,
    BildirimTuru,
    HayvanSiralama,
    HedefTuru,
    IlanDurumu,
    Islem,
    KapanmaNedeni,
    SahiplendirmeDurumu,
)
from app.services import dosyalar
from app.services.asi_servisi import asilari_tam_haritasi, asilari_tam_ifadesi
from app.services.bildirim_servisi import bildirim_olustur
from app.services.ortak import bul_veya_404, logla, sayfala
from app.services.sahiplik_yetkisi import ilan_sahibi_kontrol, ilan_sahibi_mi
from app.utils.hatalar import ApiHatasi

ILAN_SURESI_GUN = 60
GUNLUK_ILAN_LIMITI = 5

YUKLEME_SECENEKLERI = (
    joinedload(Hayvan.tur),
    joinedload(Hayvan.sahip),
    selectinload(Hayvan.fotograflar),
)

SIRALAMALAR = {
    HayvanSiralama.YENI: (
        func.coalesce(Hayvan.yayin_tarihi, Hayvan.olusturma_tarihi).desc(),
        Hayvan.id.desc(),
    ),
    HayvanSiralama.ESKI: (
        func.coalesce(Hayvan.yayin_tarihi, Hayvan.olusturma_tarihi).asc(),
        Hayvan.id.asc(),
    ),
    HayvanSiralama.AD: (func.lower(Hayvan.ad), Hayvan.id),
    HayvanSiralama.GENC: (Hayvan.dogum_tarihi.is_(None), Hayvan.dogum_tarihi.desc(), Hayvan.id.desc()),
    HayvanSiralama.YASLI: (Hayvan.dogum_tarihi.is_(None), Hayvan.dogum_tarihi.asc(), Hayvan.id.asc()),
}


# ------------------------------------------------------------------ Yardımcılar
def yil_once(tarih_degeri, yil):
    try:
        return tarih_degeri.replace(year=tarih_degeri.year - yil)
    except ValueError:  # 29 Şubat
        return tarih_degeri.replace(year=tarih_degeri.year - yil, day=28)


def ay_once(tarih_degeri, ay):
    toplam_ay = tarih_degeri.year * 12 + (tarih_degeri.month - 1) - ay
    yil, ay_indeksi = divmod(toplam_ay, 12)
    gun = min(tarih_degeri.day, calendar.monthrange(yil, ay_indeksi + 1)[1])
    return date(yil, ay_indeksi + 1, gun)


def _onay_atlanir_mi():
    """ILAN_ONAYI_ATLA açıksa veya ilanı moderatör/yönetici veriyorsa onay beklenmez."""
    if current_app.config.get("ILAN_ONAYI_ATLA", False):
        return True
    return bool(current_user.is_authenticated and current_user.moderator_mu)


def _yayina_al(hayvan):
    """İlanı hemen yayına alır (commit etmez)."""
    zaman = simdi()
    hayvan.durum = IlanDurumu.YAYINDA
    hayvan.yayin_tarihi = zaman
    hayvan.bitis_tarihi = zaman + timedelta(days=ILAN_SURESI_GUN)
    hayvan.hatirlatma_gonderildi = False
    hayvan.moderasyon_notu = None
    logla(Islem.ILAN_ONAYLANDI, hayvan, f"{hayvan.ad} yayına alındı")


def _onaya_gonder(hayvan):
    """
    İlanı moderatör onayına gönderir (commit etmez). İlan onaylanana kadar yalnızca sahibi
    ve moderatörler görür; moderatör onaylayınca yayına girer (moderasyon_servisi.ilan_onayla).
    """
    if _onay_atlanir_mi():
        _yayina_al(hayvan)
        return
    hayvan.durum = IlanDurumu.ONAY_BEKLIYOR
    hayvan.moderasyon_notu = None
    hayvan.moderator_id = None
    logla(Islem.ILAN_ONAYA_GONDERILDI, hayvan, f"{hayvan.ad} ilanı moderatör onayına gönderildi")


def _tur_kontrol(tur_id):
    if db.session.get(HayvanTuru, tur_id) is None:
        raise ApiHatasi.alan("tur_id", "Böyle bir hayvan türü yok.")


def ilan_kapatma_yan_etkileri(hayvan, kapanma_nedeni, aciklama_metni="İlan kapatıldı"):
    """İlan kapandığında/kaldırıldığında bekleyen başvuruları ve açık konuşmaları kapatır (commit etmez)."""
    zaman = simdi()
    hayvan.durum = IlanDurumu.KAPATILDI
    hayvan.kapanma_nedeni = kapanma_nedeni

    bekleyenler = db.session.scalars(
        db.select(SahiplendirmeBasvurusu).where(
            SahiplendirmeBasvurusu.hayvan_id == hayvan.id,
            SahiplendirmeBasvurusu.durum == BasvuruDurumu.BEKLEMEDE,
        )
    ).all()
    for basvuru in bekleyenler:
        basvuru.durum = BasvuruDurumu.ILAN_KAPANDI
        basvuru.otomatik_kapanma_nedeni = aciklama_metni
        basvuru.degerlendirme_tarihi = zaman
        logla(Islem.BASVURU_OTOMATIK_KAPANDI, basvuru, aciklama_metni)
        bildirim_olustur(
            basvuru.kullanici_id,
            BildirimTuru.BASVURU_KAPANDI,
            f"{hayvan.ad} başvurusu kapandı",
            aciklama_metni,
            HedefTuru.BASVURU,
            basvuru.id,
        )

    db.session.execute(
        db.update(Konusma)
        .where(Konusma.hayvan_id == hayvan.id, Konusma.kapanma_tarihi.is_(None))
        .values(kapanma_tarihi=zaman)
    )


# ------------------------------------------------------------------ Okuma
def hayvani_yukle(hayvan_id):
    return bul_veya_404(Hayvan, hayvan_id, "İlan bulunamadı.", secenekler=list(YUKLEME_SECENEKLERI))


def hayvan_listesi(filtre, moderator_mu=False):
    sorgu = db.select(Hayvan)

    if not moderator_mu:
        sorgu = sorgu.where(Hayvan.durum == IlanDurumu.YAYINDA)
    elif filtre.get("durum"):
        sorgu = sorgu.where(Hayvan.durum == IlanDurumu(filtre["durum"]))

    if filtre.get("sehir"):
        sorgu = sorgu.where(Hayvan.sehir == filtre["sehir"])
    if filtre.get("ilce"):
        sorgu = sorgu.where(Hayvan.ilce.ilike(f"%{filtre['ilce']}%"))
    if filtre.get("tur_id"):
        sorgu = sorgu.where(Hayvan.tur_id == filtre["tur_id"])
    if filtre.get("cinsiyet"):
        sorgu = sorgu.where(Hayvan.cinsiyet == filtre["cinsiyet"])
    if filtre.get("sahip_id"):
        sorgu = sorgu.where(Hayvan.sahip_id == filtre["sahip_id"])
    if filtre.get("kisir") is not None:
        sorgu = sorgu.where(Hayvan.kisirlastirildi == filtre["kisir"])
    if filtre.get("acil") is not None:
        sorgu = sorgu.where(Hayvan.acil == filtre["acil"])
    if filtre.get("uyum_cocuk"):
        sorgu = sorgu.where(Hayvan.uyum_cocuk == filtre["uyum_cocuk"])
    if filtre.get("uyum_diger_hayvan"):
        sorgu = sorgu.where(Hayvan.uyum_diger_hayvan == filtre["uyum_diger_hayvan"])
    if filtre.get("arama"):
        aranan = f"%{filtre['arama']}%"
        sorgu = sorgu.where(or_(Hayvan.ad.ilike(aranan), Hayvan.cins.ilike(aranan)))

    bugun = date.today()
    if filtre.get("yas_min") is not None:
        sorgu = sorgu.where(Hayvan.dogum_tarihi <= yil_once(bugun, filtre["yas_min"]))
    if filtre.get("yas_max") is not None:
        sorgu = sorgu.where(Hayvan.dogum_tarihi > yil_once(bugun, filtre["yas_max"] + 1))

    if filtre.get("asilar_tam") is not None:
        tam = asilari_tam_ifadesi()
        sorgu = sorgu.where(tam if filtre["asilar_tam"] else not_(tam))

    sorgu = sorgu.order_by(*SIRALAMALAR[HayvanSiralama(filtre["siralama"])])
    hayvanlar, sayfalama = sayfala(sorgu, filtre["sayfa"], filtre["limit"], YUKLEME_SECENEKLERI)
    return {
        "kayitlar": hayvanlari_sozluge_cevir(hayvanlar, sahip_gorunumu=moderator_mu),
        "sayfalama": sayfalama,
    }


def yuvasini_bulanlar(limit=8):
    """
    Anasayfadaki "Yuvasını bulanlar" bölümü: sahiplendirilmiş hayvanlar, en son yuvasına
    kavuşan önce. Her kayda yuvaya_kavusma_tarihi (tamamlanan teslimin tarihi) eklenir.
    """
    teslimler = (
        db.select(
            SahiplendirmeKaydi.hayvan_id.label("hayvan_id"),
            func.max(SahiplendirmeKaydi.teslim_tarihi).label("teslim_tarihi"),
        )
        .where(SahiplendirmeKaydi.durum == SahiplendirmeDurumu.TAMAMLANDI)
        .group_by(SahiplendirmeKaydi.hayvan_id)
        .subquery()
    )
    kavusma = func.coalesce(teslimler.c.teslim_tarihi, Hayvan.guncelleme_tarihi)
    satirlar = db.session.execute(
        db.select(Hayvan, kavusma.label("kavusma"))
        .outerjoin(teslimler, teslimler.c.hayvan_id == Hayvan.id)
        .where(Hayvan.durum == IlanDurumu.SAHIPLENDIRILDI)
        .order_by(kavusma.desc(), Hayvan.id.desc())
        .limit(limit)
        .options(*YUKLEME_SECENEKLERI)
    ).unique().all()
    toplam = int(
        db.session.scalar(
            db.select(func.count(Hayvan.id)).where(Hayvan.durum == IlanDurumu.SAHIPLENDIRILDI)
        )
        or 0
    )

    hayvanlar = [satir[0] for satir in satirlar]
    sozlukler = hayvanlari_sozluge_cevir(hayvanlar)
    for sozluk, satir in zip(sozlukler, satirlar):
        sozluk["yuvaya_kavusma_tarihi"] = satir[1].isoformat() if satir[1] else None
    return {"kayitlar": sozlukler, "toplam": toplam}


def benim_ilanlarim(filtre):
    sorgu = db.select(Hayvan).where(Hayvan.sahip_id == current_user.id)
    if filtre.get("durum"):
        sorgu = sorgu.where(Hayvan.durum == IlanDurumu(filtre["durum"]))
    elif filtre.get("aktif"):
        sorgu = sorgu.where(Hayvan.durum != IlanDurumu.SAHIPLENDIRILDI)
    # Yuvasını bulan ilanlar listenin en sonunda durur
    sorgu = sorgu.order_by(
        db.case((Hayvan.durum == IlanDurumu.SAHIPLENDIRILDI, 1), else_=0),
        Hayvan.olusturma_tarihi.desc(),
        Hayvan.id.desc(),
    )
    hayvanlar, sayfalama = sayfala(sorgu, filtre["sayfa"], filtre["limit"], YUKLEME_SECENEKLERI)
    return {
        "kayitlar": hayvanlari_sozluge_cevir(hayvanlar, sahip_gorunumu=True),
        "sayfalama": sayfalama,
    }


def hayvanlari_sozluge_cevir(hayvanlar, detay=False, sahip_gorunumu=False):
    tamlik = asilari_tam_haritasi([h.id for h in hayvanlar])
    return [
        h.to_dict(
            detay=detay,
            asilari_tam=tamlik.get(h.id, False),
            sahip_gorunumu=sahip_gorunumu,
        )
        for h in hayvanlar
    ]


def hayvan_detayi(hayvan):
    sahip_veya_mod = ilan_sahibi_mi(hayvan) or (
        current_user.is_authenticated and current_user.moderator_mu
    )
    herkese_acik_durumlar = (IlanDurumu.YAYINDA, IlanDurumu.REZERVE, IlanDurumu.SAHIPLENDIRILDI)
    if hayvan.durum not in herkese_acik_durumlar and not sahip_veya_mod:
        raise ApiHatasi("İlan bulunamadı.", 404)

    if hayvan.durum == IlanDurumu.YAYINDA and not ilan_sahibi_mi(hayvan):
        hayvan.goruntulenme_sayisi = (hayvan.goruntulenme_sayisi or 0) + 1
        db.session.commit()

    return hayvanlari_sozluge_cevir([hayvan], detay=True, sahip_gorunumu=sahip_veya_mod)[0]


# ------------------------------------------------------------------ Ekleme / güncelleme / yaşam döngüsü
def hayvan_ekle(veri):
    veri = dict(veri)
    _tur_kontrol(veri["tur_id"])

    # Günlük ilan açma limiti (son 24 saat)
    son_gun = simdi() - timedelta(days=1)
    gunluk_sayi = int(
        db.session.scalar(
            db.select(func.count(Hayvan.id)).where(
                Hayvan.sahip_id == current_user.id,
                Hayvan.olusturma_tarihi >= son_gun,
            )
        )
        or 0
    )
    if not current_user.moderator_mu and gunluk_sayi >= GUNLUK_ILAN_LIMITI:
        raise ApiHatasi(f"Günde en fazla {GUNLUK_ILAN_LIMITI} ilan oluşturabilirsiniz.", 429)

    taslak = veri.pop("taslak", False)
    yas_ay = veri.pop("yaklasik_yas_ay", None)
    if yas_ay is not None:
        veri["dogum_tarihi"] = ay_once(date.today(), yas_ay)
        veri["dogum_tarihi_tahmini"] = True

    hayvan = Hayvan(**veri, sahip_id=current_user.id, durum=IlanDurumu.TASLAK)
    db.session.add(hayvan)
    logla(Islem.HAYVAN_EKLENDI, hayvan, f"{hayvan.ad} ilanı oluşturuldu")

    if not taslak:
        _onaya_gonder(hayvan)

    db.session.commit()
    return hayvani_yukle(hayvan.id)


def hayvan_guncelle(hayvan, degisiklikler):
    ilan_sahibi_kontrol(hayvan)
    if hayvan.durum == IlanDurumu.SAHIPLENDIRILDI:
        raise ApiHatasi("Sahiplendirilmiş bir ilan düzenlenemez.", 409)

    degisiklikler = dict(degisiklikler)
    degisiklikler.pop("taslak", None)

    if "tur_id" in degisiklikler:
        _tur_kontrol(degisiklikler["tur_id"])

    yas_ay = degisiklikler.pop("yaklasik_yas_ay", None)
    if yas_ay is not None:
        degisiklikler["dogum_tarihi"] = ay_once(date.today(), yas_ay)
        degisiklikler["dogum_tarihi_tahmini"] = True

    for alan, deger in degisiklikler.items():
        setattr(hayvan, alan, deger)

    if degisiklikler:
        logla(Islem.HAYVAN_GUNCELLENDI, hayvan, f"Değişen alanlar: {', '.join(degisiklikler)}")
    db.session.commit()
    return hayvan


def hayvan_durumunu_degistir(hayvan, yeni_durum):
    """İlanın durumunu değiştirir ve loglar. COMMIT ETMEZ."""
    if hayvan.durum == yeni_durum:
        return False
    eski_durum = hayvan.durum
    hayvan.durum = yeni_durum
    logla(Islem.HAYVAN_DURUMU_DEGISTI, hayvan, f"{hayvan.ad}: {eski_durum} → {yeni_durum}")
    return True


def ilan_yayinla(hayvan):
    ilan_sahibi_kontrol(hayvan)
    if hayvan.durum == IlanDurumu.ONAY_BEKLIYOR:
        raise ApiHatasi("Bu ilan zaten moderatör onayı bekliyor.", 409)
    if hayvan.durum not in (IlanDurumu.TASLAK, IlanDurumu.REDDEDILDI):
        raise ApiHatasi("Sadece taslak veya reddedilmiş ilanlar yayına gönderilebilir.", 409)

    _onaya_gonder(hayvan)
    db.session.commit()
    return hayvan


def ilan_kapat(hayvan):
    ilan_sahibi_kontrol(hayvan)
    if hayvan.durum not in (
        IlanDurumu.TASLAK,
        IlanDurumu.ONAY_BEKLIYOR,
        IlanDurumu.YAYINDA,
        IlanDurumu.REZERVE,
    ):
        raise ApiHatasi("Bu ilan kapatılamaz.", 409)

    if hayvan.durum == IlanDurumu.REZERVE:
        onayli_teslim_var = db.session.scalar(
            db.select(exists().where(SahiplendirmeKaydi.hayvan_id == hayvan.id))
        )
        if onayli_teslim_var:
            raise ApiHatasi("Teslim süreci başlamış bir ilan kapatılamaz.", 409)

    ilan_kapatma_yan_etkileri(hayvan, KapanmaNedeni.SAHIBI_KAPATTI, "İlan sahibi tarafından kapatıldı")
    logla(Islem.HAYVAN_DURUMU_DEGISTI, hayvan, f"{hayvan.ad} sahibi tarafından kapatıldı")
    db.session.commit()
    return hayvan


def ilan_yenile(hayvan):
    ilan_sahibi_kontrol(hayvan)
    if hayvan.durum != IlanDurumu.YAYINDA:
        raise ApiHatasi("Sadece yayındaki ilanlar yenilenebilir.", 409)

    zaman = simdi()
    hayvan.bitis_tarihi = zaman + timedelta(days=ILAN_SURESI_GUN)
    hayvan.hatirlatma_gonderildi = False
    logla(Islem.ILAN_YENILENDI, hayvan, f"{hayvan.ad} ilan süresi {ILAN_SURESI_GUN} gün uzatıldı")
    db.session.commit()
    return hayvan


# ------------------------------------------------------------------ Silme
def hayvan_sil(hayvan):
    """
    Başvurusu, konuşması veya sahiplendirme kaydı olan ilan silinmez; kapatılır.
    Diğer ilanlar fotoğraf ve aşılarıyla birlikte silinir.
    """
    ilan_sahibi_kontrol(hayvan)

    bagli_kayit_var = db.session.scalar(
        db.select(
            or_(
                exists().where(SahiplendirmeBasvurusu.hayvan_id == hayvan.id),
                exists().where(SahiplendirmeKaydi.hayvan_id == hayvan.id),
                exists().where(Konusma.hayvan_id == hayvan.id),
            )
        )
    )
    if bagli_kayit_var:
        raise ApiHatasi(
            "Bu ilana ait başvuru, konuşma veya sahiplendirme kaydı olduğu için silinemez. "
            "Bunun yerine ilanı kapatabilirsiniz.",
            409,
        )

    fotograflar = [f.dosya_adi for f in hayvan.fotograflar]
    belgeler = [a.belge_dosyasi for a in hayvan.asilar if a.belge_dosyasi]

    logla(Islem.HAYVAN_SILINDI, hayvan, f"{hayvan.ad} (#{hayvan.id}) silindi")
    db.session.delete(hayvan)
    db.session.commit()

    for kok in fotograflar:
        dosyalar.hayvan_fotografi_dosyalarini_sil(kok)
    for belge in belgeler:
        dosyalar.belge_sil(belge)