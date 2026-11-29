"""
Çift onaylı teslim, sahiplendirme sonrası güncellemeler ve karşılıklı değerlendirmeler.
"""

from flask_login import current_user
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (
    Degerlendirme,
    Hayvan,
    HayvanAsisi,
    Konusma,
    Kullanici,
    SahiplendirmeBasvurusu,
    SahiplendirmeGuncellemesi,
    SahiplendirmeKaydi,
    simdi,
)
from app.sabitler import (
    BasvuruDurumu,
    BildirimTuru,
    HedefTuru,
    IlanDurumu,
    Islem,
    SAHIPLENDIRME_SOZLESMESI_SURUMU,
    SahiplendirmeDurumu,
)
from app.services import dosyalar
from app.services.asi_servisi import asi_karnesi
from app.services.bildirim_servisi import bildirim_olustur
from app.services.hayvan_servisi import hayvan_durumunu_degistir
from app.services.ortak import bul_veya_404, logla
from app.utils.hatalar import ApiHatasi

KAYIT_YUKLEME = (
    joinedload(SahiplendirmeKaydi.hayvan).joinedload(Hayvan.tur),
    joinedload(SahiplendirmeKaydi.hayvan).selectinload(Hayvan.fotograflar),
    joinedload(SahiplendirmeKaydi.hayvan)
    .selectinload(Hayvan.asilar)
    .joinedload(HayvanAsisi.asi_turu),
    joinedload(SahiplendirmeKaydi.veren),
    joinedload(SahiplendirmeKaydi.kullanici),
    selectinload(SahiplendirmeKaydi.guncellemeler),
)


def kayit_sozluge_cevir(kayit, karne=False):
    veri = kayit.to_dict()
    if karne:
        veri["asi_karnesi"] = asi_karnesi(kayit.hayvan)
    return veri


# ------------------------------------------------------------------ Çift onaylı teslim
def teslim_onayla(veri):
    """
    İki aşamalı teslim onayı:
    - İlk onay (ilan sahibi 'teslim ettim' veya başvuran 'teslim aldım') kaydı onay_bekliyor açar.
    - İkinci onay gelince kayıt tamamlandi, ilan sahiplendirildi, konuşma kapalı olur.
    """
    basvuru = bul_veya_404(
        SahiplendirmeBasvurusu,
        veri["application_id"],
        "Başvuru bulunamadı.",
        secenekler=[
            joinedload(SahiplendirmeBasvurusu.hayvan),
            joinedload(SahiplendirmeBasvurusu.kayit),
        ],
    )

    if current_user.id not in (basvuru.sahip_id, basvuru.kullanici_id):
        raise ApiHatasi("Bu sahiplendirme işlemini sadece taraflar onaylayabilir.", 403)

    if basvuru.durum != BasvuruDurumu.ONAYLANDI:
        raise ApiHatasi("Sadece onaylanmış başvurular için teslim onayı verilebilir.", 409)

    zaman = simdi()
    veren_mi = current_user.id == basvuru.sahip_id
    kayit = basvuru.kayit

    if kayit is None:
        kayit = SahiplendirmeKaydi(
            hayvan_id=basvuru.hayvan_id,
            basvuru_id=basvuru.id,
            veren_id=basvuru.sahip_id,
            kullanici_id=basvuru.kullanici_id,
            durum=SahiplendirmeDurumu.ONAY_BEKLIYOR,
            sozlesme_surumu=SAHIPLENDIRME_SOZLESMESI_SURUMU,
            teslim_notu=veri.get("teslim_notu"),
            olusturma_tarihi=zaman,
        )
        db.session.add(kayit)
    else:
        if kayit.durum == SahiplendirmeDurumu.TAMAMLANDI:
            raise ApiHatasi("Bu sahiplendirme zaten tamamlanmış.", 409)
        if veren_mi and kayit.sahip_onay_tarihi is not None:
            raise ApiHatasi("Teslim onayınızı zaten verdiniz, karşı tarafın onayı bekleniyor.", 409)
        if not veren_mi and kayit.yeni_sahip_onay_tarihi is not None:
            raise ApiHatasi("Teslim alma onayınızı zaten verdiniz, ilan sahibinin onayı bekleniyor.", 409)
        if veri.get("teslim_notu") and not kayit.teslim_notu:
            kayit.teslim_notu = veri["teslim_notu"]

    if veren_mi:
        kayit.sahip_onay_tarihi = zaman
        karsi_id = basvuru.kullanici_id
    else:
        kayit.yeni_sahip_onay_tarihi = zaman
        karsi_id = basvuru.sahip_id

    db.session.flush()
    logla(
        Islem.TESLIM_ONAYLANDI,
        kayit,
        f"Teslim onayı verildi ({'ilan sahibi' if veren_mi else 'yeni sahip'})",
    )

    if kayit.iki_taraf_onayladi_mi:
        kayit.durum = SahiplendirmeDurumu.TAMAMLANDI
        kayit.teslim_tarihi = zaman
        hayvan_durumunu_degistir(basvuru.hayvan, IlanDurumu.SAHIPLENDIRILDI)
        db.session.execute(
            db.update(Konusma)
            .where(Konusma.hayvan_id == basvuru.hayvan_id, Konusma.kapanma_tarihi.is_(None))
            .values(kapanma_tarihi=zaman)
        )
        logla(
            Islem.SAHIPLENDIRME_TAMAMLANDI,
            kayit,
            f"İlan #{basvuru.hayvan_id} ({basvuru.hayvan.ad}) teslimi iki tarafça onaylandı",
        )
        for hedef_id in (kayit.veren_id, kayit.kullanici_id):
            bildirim_olustur(
                hedef_id,
                BildirimTuru.SAHIPLENDIRME_TAMAMLANDI,
                f"{basvuru.hayvan.ad} sahiplendirmesi tamamlandı",
                "İki tarafın onayıyla teslim kaydı tamamlandı. Birbirinizi değerlendirebilirsiniz.",
                HedefTuru.SAHIPLENDIRME,
                kayit.id,
            )
    else:
        bildirim_olustur(
            karsi_id,
            BildirimTuru.TESLIM_ONAYI_BEKLENIYOR,
            f"{basvuru.hayvan.ad} için teslim onayınız bekleniyor",
            "Karşı taraf teslimi onayladı. Sahiplendirmeyi tamamlamak için 7 gün içinde onaylayın.",
            HedefTuru.SAHIPLENDIRME,
            kayit.id,
        )

    db.session.commit()
    return bul_veya_404(SahiplendirmeKaydi, kayit.id, secenekler=list(KAYIT_YUKLEME))


def sahiplendirmelerim():
    sorgu = (
        db.select(SahiplendirmeKaydi)
        .options(*KAYIT_YUKLEME)
        .where(
            or_(
                SahiplendirmeKaydi.kullanici_id == current_user.id,
                SahiplendirmeKaydi.veren_id == current_user.id,
            )
        )
        .order_by(SahiplendirmeKaydi.olusturma_tarihi.desc(), SahiplendirmeKaydi.id.desc())
    )
    return db.session.scalars(sorgu).all()


def sahiplendirme_detay(kayit_id):
    kayit = bul_veya_404(
        SahiplendirmeKaydi, kayit_id, "Sahiplendirme kaydı bulunamadı.", secenekler=list(KAYIT_YUKLEME)
    )
    if not kayit.taraf_mi(current_user.id) and not current_user.moderator_mu:
        raise ApiHatasi("Bu sahiplendirme kaydını görüntüleme yetkiniz yok.", 403)
    return kayit


# ------------------------------------------------------------------ Sahiplendirme sonrası güncellemeler
def guncellemeleri_listele(kayit_id):
    kayit = sahiplendirme_detay(kayit_id)
    return [g.to_dict() for g in kayit.guncellemeler]


def guncelleme_ekle(kayit_id, metin, foto_dosyasi=None):
    kayit = sahiplendirme_detay(kayit_id)
    if kayit.kullanici_id != current_user.id:
        raise ApiHatasi("Sahiplendirme güncellemesini sadece yeni sahip paylaşabilir.", 403)
    if kayit.durum != SahiplendirmeDurumu.TAMAMLANDI:
        raise ApiHatasi("Sadece tamamlanmış sahiplendirmeler için güncelleme eklenebilir.", 409)

    foto_kok = None
    if foto_dosyasi and foto_dosyasi.filename:
        resim = dosyalar.resmi_ac(foto_dosyasi, alan="fotograf")
        foto_kok = dosyalar.tek_fotograf_kaydet(resim, "guncellemeler", maks_piksel=1200)

    try:
        guncelleme = SahiplendirmeGuncellemesi(
            kayit_id=kayit.id,
            yazan_id=current_user.id,
            metin=metin,
            foto_dosyasi=foto_kok,
        )
        db.session.add(guncelleme)
        bildirim_olustur(
            kayit.veren_id,
            BildirimTuru.SAHIPLENDIRME_TAKIBI,
            f"{kayit.hayvan.ad} için yeni güncelleme paylaşıldı",
            metin[:120],
            HedefTuru.SAHIPLENDIRME,
            kayit.id,
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        dosyalar.tek_fotograf_sil("guncellemeler", foto_kok)
        raise

    return guncelleme


# ------------------------------------------------------------------ Karşılıklı değerlendirmeler
def _puan_istatistiklerini_guncelle(kullanici_id):
    ortalama, sayi = db.session.execute(
        db.select(func.avg(Degerlendirme.puan), func.count(Degerlendirme.id)).where(
            Degerlendirme.degerlendirilen_id == kullanici_id
        )
    ).one()
    kullanici = db.session.get(Kullanici, kullanici_id)
    if kullanici is not None:
        kullanici.puan_sayisi = int(sayi or 0)
        kullanici.puan_ortalamasi = round(float(ortalama), 2) if ortalama is not None else None


def degerlendirme_ekle(kayit_id, veri):
    kayit = bul_veya_404(SahiplendirmeKaydi, kayit_id, "Sahiplendirme kaydı bulunamadı.")
    if not kayit.taraf_mi(current_user.id):
        raise ApiHatasi("Yalnızca bu sahiplendirmenin tarafları değerlendirme yapabilir.", 403)
    if kayit.durum != SahiplendirmeDurumu.TAMAMLANDI:
        raise ApiHatasi("Değerlendirme yalnızca tamamlanmış sahiplendirmeler için yapılabilir.", 409)

    hedef_id = kayit.kullanici_id if current_user.id == kayit.veren_id else kayit.veren_id
    degerlendirme = Degerlendirme(
        kayit_id=kayit.id,
        degerlendiren_id=current_user.id,
        degerlendirilen_id=hedef_id,
        puan=veri["puan"],
        yorum=veri.get("yorum"),
    )
    try:
        db.session.add(degerlendirme)
        db.session.flush()
        _puan_istatistiklerini_guncelle(hedef_id)
        logla(
            Islem.DEGERLENDIRME_YAPILDI,
            degerlendirme,
            f"Sahiplendirme #{kayit.id}: {veri['puan']}/5 puan verildi",
        )
        bildirim_olustur(
            hedef_id,
            BildirimTuru.YENI_DEGERLENDIRME,
            "Yeni bir değerlendirme aldınız",
            f"{current_user.gorunen_ad} size {veri['puan']}/5 puan verdi.",
            HedefTuru.KULLANICI,
            hedef_id,
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiHatasi("Bu sahiplendirme için zaten değerlendirme yaptınız.", 409) from None

    return bul_veya_404(
        Degerlendirme,
        degerlendirme.id,
        secenekler=[joinedload(Degerlendirme.degerlendiren)],
    )


def kullanici_degerlendirmeleri(kullanici_id):
    bul_veya_404(Kullanici, kullanici_id, "Kullanıcı bulunamadı.")
    kayitlar = db.session.scalars(
        db.select(Degerlendirme)
        .options(joinedload(Degerlendirme.degerlendiren))
        .where(Degerlendirme.degerlendirilen_id == kullanici_id)
        .order_by(Degerlendirme.tarih.desc(), Degerlendirme.id.desc())
    ).all()
    return [d.to_dict() for d in kayitlar]