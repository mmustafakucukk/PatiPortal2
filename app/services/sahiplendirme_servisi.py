"""
Çift onaylı teslim, sahiplendirme sonrası güncellemeler ve karşılıklı değerlendirmeler.
"""

from flask_login import current_user
from sqlalchemy import exists, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (
    BulusmaOnerisi,
    Degerlendirme,
    Hayvan,
    HayvanAsisi,
    Konusma,
    Kullanici,
    KullaniciDeneyimi,
    Mesaj,
    SahiplendirmeBasvurusu,
    SahiplendirmeGuncellemesi,
    SahiplendirmeKaydi,
    simdi,
)
from app.sabitler import (
    AKTIF_BASVURU_DURUMLARI,
    BasvuruDurumu,
    BildirimTuru,
    BulusmaDurumu,
    HedefTuru,
    IlanDurumu,
    Islem,
    MesajTuru,
    SAHIPLENDIRME_SOZLESMESI_SURUMU,
    SahiplendirmeDurumu,
)
from app.services import dosyalar
from app.services.asi_servisi import asi_karnesi
from app.services.basvuru_servisi import basvuru_onay_islemleri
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
    İki aşamalı teslim onayı (başvuru üzerinden):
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

    return _teslimi_kaydet(basvuru, veri.get("teslim_notu"))


def _yeni_sahibe_deneyim_ekle(kayit):
    """Sahiplendirme tamamlanınca hayvan, yeni sahibin "Hayvan bakım deneyimi" listesine eklenir."""
    hayvan = kayit.hayvan
    aciklama = f"PatiPortal'dan sahiplendi: {hayvan.ad}" + (f" ({hayvan.cins})" if hayvan.cins else "")
    db.session.add(KullaniciDeneyimi(
        kullanici_id=kayit.kullanici_id,
        hayvan_turu_id=hayvan.tur_id,
        sure_ay=1,
        hala_yaninda=True,
        aciklama=aciklama[:300],
    ))
    yeni_sahip = db.session.get(Kullanici, kayit.kullanici_id)
    if yeni_sahip is not None:
        yeni_sahip.onceden_hayvan_bakti = True


def _sohbete_sistem_mesaji(basvuru, metin, zaman):
    """Tarafların konuşmasına teslim bilgisini sistem mesajı olarak yazar (commit etmez)."""
    a_id, b_id = Konusma.sirala(basvuru.kullanici_id, basvuru.sahip_id)
    konusma = db.session.scalar(
        db.select(Konusma).where(
            Konusma.hayvan_id == basvuru.hayvan_id,
            Konusma.kullanici_a_id == a_id,
            Konusma.kullanici_b_id == b_id,
        )
    )
    if konusma is None:
        return
    db.session.add(Mesaj(
        konusma_id=konusma.id, gonderen_id=None, tur=MesajTuru.SISTEM, metin=metin,
        okundu=False, tarih=zaman,
    ))
    konusma.son_mesaj_tarihi = zaman


def _teslimi_kaydet(basvuru, teslim_notu=None):
    """Onaylı başvuru için giriş yapan tarafın teslim onayını kaydeder ve commit eder."""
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
            teslim_notu=teslim_notu,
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
        if teslim_notu and not kayit.teslim_notu:
            kayit.teslim_notu = teslim_notu

    if veren_mi:
        kayit.sahip_onay_tarihi = zaman
        karsi_id = basvuru.kullanici_id
    else:
        kayit.yeni_sahip_onay_tarihi = zaman
        karsi_id = basvuru.sahip_id

    # İlk onayla birlikte ilan hayvanlar listesinden düşer (rezerve)
    if basvuru.hayvan.durum == IlanDurumu.YAYINDA:
        hayvan_durumunu_degistir(basvuru.hayvan, IlanDurumu.REZERVE)

    db.session.flush()
    logla(
        Islem.TESLIM_ONAYLANDI,
        kayit,
        f"Teslim onayı verildi ({'ilan sahibi' if veren_mi else 'yeni sahip'})",
    )
    _sohbete_sistem_mesaji(
        basvuru,
        f"{current_user.gorunen_ad} {'teslim ettiğini' if veren_mi else 'teslim aldığını'} onayladı."
        + (" Sahiplendirme tamamlandı." if kayit.iki_taraf_onayladi_mi else ""),
        zaman,
    )

    if kayit.iki_taraf_onayladi_mi:
        kayit.durum = SahiplendirmeDurumu.TAMAMLANDI
        kayit.teslim_tarihi = zaman
        hayvan_durumunu_degistir(basvuru.hayvan, IlanDurumu.SAHIPLENDIRILDI)
        _yeni_sahibe_deneyim_ekle(kayit)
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
            "Karşı taraf teslimi onayladı. Mesajlar sayfasındaki teslim düğmesinden siz de onaylayın.",
            HedefTuru.SAHIPLENDIRME,
            kayit.id,
        )

    db.session.commit()
    return bul_veya_404(SahiplendirmeKaydi, kayit.id, secenekler=list(KAYIT_YUKLEME))


# ------------------------------------------------------------------ Sohbetten teslim
def _konusma_teslim_baglami(konusma_id):
    """Sohbetteki teslim düğmeleri için gerekli kayıtları toplar (yazmaz)."""
    konusma = bul_veya_404(
        Konusma,
        konusma_id,
        "Konuşma bulunamadı.",
        secenekler=[joinedload(Konusma.hayvan), joinedload(Konusma.basvuru)],
    )
    if not konusma.katilimci_mi(current_user.id):
        raise ApiHatasi("Bu konuşmaya erişim yetkiniz yok.", 403)

    hayvan = konusma.hayvan
    if hayvan is None:  # yöneticiyle iletişim konuşması
        return konusma, None, None, None

    alan_id = konusma.kullanici_b_id if hayvan.sahip_id == konusma.kullanici_a_id else konusma.kullanici_a_id
    basvuru = konusma.basvuru
    if basvuru is None or basvuru.kullanici_id != alan_id:
        # Konuşma başvurudan önce açılmış olabilir: aynı kişinin bu ilana son başvurusunu bul
        basvuru = db.session.scalar(
            db.select(SahiplendirmeBasvurusu)
            .where(
                SahiplendirmeBasvurusu.hayvan_id == hayvan.id,
                SahiplendirmeBasvurusu.kullanici_id == alan_id,
            )
            .order_by(SahiplendirmeBasvurusu.basvuru_tarihi.desc(), SahiplendirmeBasvurusu.id.desc())
        )
    return konusma, hayvan, alan_id, basvuru


def _kabul_edilmis_bulusma_var_mi(konusma_id):
    return bool(db.session.scalar(
        db.select(exists().where(
            BulusmaOnerisi.konusma_id == konusma_id,
            BulusmaOnerisi.durum == BulusmaDurumu.KABUL_EDILDI,
        ))
    ))


def konusma_teslim_durumu(konusma_id):
    """
    Sohbet ekranındaki teslim kartı için durum:
      gorunur   – buluşma kabul edildiyse (veya teslim başladıysa) kart gösterilir
      rol       – 'veren' (ilan sahibi, "Teslim ettim") | 'alan' ("Teslim aldım")
      kayit     – sahiplendirme kaydı (yoksa None)
      engel     – düğme kullanılamıyorsa nedeni
    """
    konusma, hayvan, alan_id, basvuru = _konusma_teslim_baglami(konusma_id)
    if hayvan is None:
        return {"gorunur": False}

    kayit = basvuru.kayit if basvuru is not None else None
    bulusma_var = _kabul_edilmis_bulusma_var_mi(konusma.id)
    rol = "veren" if current_user.id == hayvan.sahip_id else "alan"

    engel = None
    if kayit is None:
        aktif_basvuru = basvuru is not None and basvuru.durum in AKTIF_BASVURU_DURUMLARI
        if hayvan.durum == IlanDurumu.SAHIPLENDIRILDI:
            engel = "Bu hayvan başka bir yuvaya sahiplendirildi."
        elif hayvan.durum == IlanDurumu.REZERVE and not (aktif_basvuru and basvuru.durum == BasvuruDurumu.ONAYLANDI):
            engel = "Bu hayvan başka biri için ayrıldı."
        elif hayvan.durum not in (IlanDurumu.YAYINDA, IlanDurumu.REZERVE):
            engel = "İlan şu an teslim için uygun değil."

    kayit_ozeti = None
    if kayit is not None:
        kayit_ozeti = {
            "id": kayit.id,
            "durum": kayit.durum,
            "sahip_onay_tarihi": kayit.sahip_onay_tarihi.isoformat() if kayit.sahip_onay_tarihi else None,
            "yeni_sahip_onay_tarihi": (
                kayit.yeni_sahip_onay_tarihi.isoformat() if kayit.yeni_sahip_onay_tarihi else None
            ),
            "teslim_tarihi": kayit.teslim_tarihi.isoformat() if kayit.teslim_tarihi else None,
        }

    return {
        "gorunur": bool(
            bulusma_var
            or kayit is not None
            or (basvuru is not None and basvuru.durum == BasvuruDurumu.ONAYLANDI)
        ),
        "rol": rol,
        "hayvan": {"id": hayvan.id, "ad": hayvan.ad, "durum": hayvan.durum},
        "kayit": kayit_ozeti,
        "engel": engel,
    }


def konusmadan_teslim_onayla(konusma_id, veri):
    """
    Sohbetteki "Teslim ettim" / "Teslim aldım" düğmesi.
    Buluşma kabul edilmiş olmalıdır. Başvuru yoksa açılır, beklemedeyse onaylanır;
    ardından teslim onayı kaydedilir. İlk onayla ilan hayvanlar listesinden düşer.
    """
    konusma, hayvan, alan_id, basvuru = _konusma_teslim_baglami(konusma_id)
    if hayvan is None:
        raise ApiHatasi("Bu konuşma bir ilana bağlı değil.", 409)
    if konusma.kapanma_tarihi is not None and (basvuru is None or basvuru.kayit is None):
        raise ApiHatasi("Bu konuşma kapandığı için teslim kaydedilemez.", 409)
    teslim_basladi = basvuru is not None and basvuru.kayit is not None
    onayli = basvuru is not None and basvuru.durum == BasvuruDurumu.ONAYLANDI
    if not teslim_basladi and not onayli:
        if not _kabul_edilmis_bulusma_var_mi(konusma.id):
            raise ApiHatasi("Teslim için önce bir buluşma önerisinin kabul edilmesi gerekir.", 409)

    if basvuru is None or basvuru.durum not in AKTIF_BASVURU_DURUMLARI:
        if hayvan.durum != IlanDurumu.YAYINDA:
            raise ApiHatasi("Bu hayvan başka biri için ayrıldı veya ilan kapandı.", 409)
        alan = db.session.get(Kullanici, alan_id)
        basvuru = SahiplendirmeBasvurusu(
            hayvan_id=hayvan.id,
            kullanici_id=alan_id,
            sahip_id=hayvan.sahip_id,
            aciklama="Mesajlaşma ve buluşma üzerinden anlaşıldı.",
            kvkk_onay_tarihi=(alan.kvkk_onay_tarihi if alan else None) or simdi(),
            durum=BasvuruDurumu.BEKLEMEDE,
        )
        db.session.add(basvuru)
        db.session.flush()
        if konusma.basvuru_id is None:
            konusma.basvuru_id = basvuru.id
        logla(Islem.BASVURU_OLUSTURULDU, basvuru, f"Sohbetten teslim: İlan #{hayvan.id} ({hayvan.ad})")

    if basvuru.durum == BasvuruDurumu.BEKLEMEDE:
        basvuru_onay_islemleri(basvuru, hayvan.sahip_id)
        db.session.flush()

    return _teslimi_kaydet(basvuru, veri.get("teslim_notu"))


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