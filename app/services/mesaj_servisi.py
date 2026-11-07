"""
Uygulama içi mesajlaşma ve buluşma önerileri – PatiPortal 2.
"""

import re
from datetime import timezone

from flask_login import current_user
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import BulusmaOnerisi, Hayvan, Konusma, Kullanici, Mesaj, simdi
from app.sabitler import (
    BildirimTuru,
    BulusmaDurumu,
    HedefTuru,
    IlanDurumu,
    Islem,
    MesajTuru,
    Rol,
)
from app.services import yazma_durumu
from app.services.bildirim_servisi import bildirim_olustur
from app.services.ortak import bul_veya_404, logla, sayfala
from app.services.sahiplik_yetkisi import engelleme_kontrol
from app.utils.hatalar import ApiHatasi

# Dolandırıcılık / ücretli satış önlemi için uyarı kalıpları
_UYARI_KALIPLARI = (
    re.compile(r"\bTR\d{2}[\s\-]?(?:\d[\s\-]?){22,26}\b", re.IGNORECASE),  # IBAN
    re.compile(r"\b(?:\+90|0)?5\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b"),  # cep telefonu
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),  # e-posta
    re.compile(r"\b(kapora|ücret|ucret|fiyat|tl\b|iban|havale|eft|ödeme|odeme)\b", re.IGNORECASE),
)

KONUSMA_YUKLEME = (
    joinedload(Konusma.hayvan).joinedload(Hayvan.tur),
    joinedload(Konusma.hayvan).selectinload(Hayvan.fotograflar),
    joinedload(Konusma.kullanici_a),
    joinedload(Konusma.kullanici_b),
)


def _dolandiricilik_uyarisi_var_mi(metin):
    return any(kalip.search(metin or "") for kalip in _UYARI_KALIPLARI)


def _utc_naive(dt):
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _konusma_getir_ve_kontrol(konusma_id):
    konusma = bul_veya_404(
        Konusma, konusma_id, "Konuşma bulunamadı.", secenekler=list(KONUSMA_YUKLEME)
    )
    if not konusma.katilimci_mi(current_user.id):
        raise ApiHatasi("Bu konuşmaya erişim yetkiniz yok.", 403)
    return konusma


def _okunmamis_haritasi(konusma_idleri, kullanici_id):
    if not konusma_idleri:
        return {}
    satirlar = db.session.execute(
        db.select(Mesaj.konusma_id, func.count(Mesaj.id))
        .where(
            Mesaj.konusma_id.in_(konusma_idleri),
            Mesaj.okundu.is_(False),
            Mesaj.gonderen_id.is_not(None),
            Mesaj.gonderen_id != kullanici_id,
        )
        .group_by(Mesaj.konusma_id)
    ).all()
    return {kid: int(sayi) for kid, sayi in satirlar}


# ------------------------------------------------------------------ Konuşmalar
def konusma_baslat(animal_id):
    hayvan = bul_veya_404(Hayvan, animal_id, "İlan bulunamadı.")
    if hayvan.sahip_id == current_user.id:
        raise ApiHatasi("Kendi ilanınız için konuşma başlatamazsınız.", 400)
    if hayvan.durum not in (IlanDurumu.YAYINDA, IlanDurumu.REZERVE):
        raise ApiHatasi("Bu ilan şu an mesajlaşmaya açık değil.", 409)

    engelleme_kontrol(hayvan.sahip_id, "Bu kullanıcıya mesaj gönderemezsiniz.")

    a_id, b_id = Konusma.sirala(current_user.id, hayvan.sahip_id)
    konusma = db.session.scalar(
        db.select(Konusma)
        .options(*KONUSMA_YUKLEME)
        .where(
            Konusma.hayvan_id == hayvan.id,
            Konusma.kullanici_a_id == a_id,
            Konusma.kullanici_b_id == b_id,
        )
    )
    olusturuldu = False
    if konusma is None:
        konusma = Konusma(
            hayvan_id=hayvan.id,
            kullanici_a_id=a_id,
            kullanici_b_id=b_id,
        )
        db.session.add(konusma)
        db.session.commit()
        konusma = _konusma_getir_ve_kontrol(konusma.id)
        olusturuldu = True

    okunmamis = _okunmamis_haritasi([konusma.id], current_user.id).get(konusma.id, 0)
    return konusma.to_dict(current_user.id, okunmamis=okunmamis), olusturuldu


def _destek_yoneticisi():
    """İletişim mesajlarını alan yönetici: ilk etkin admin (yoksa ilk etkin moderatör)."""
    for rol in (Rol.ADMIN, Rol.MODERATOR):
        yonetici = db.session.scalar(
            db.select(Kullanici)
            .where(Kullanici.rol == rol, Kullanici.aktif.is_(True), Kullanici.askiya_alindi.is_(False))
            .order_by(Kullanici.id)
            .limit(1)
        )
        if yonetici is not None:
            return yonetici
    return None


def destek_konusmasi_baslat(metin=None):
    """
    İletişim sayfası: kullanıcı ile yönetici arasında ilana bağlı olmayan konuşmayı açar
    (varsa mevcut olanı döner). `metin` verilirse ilk mesaj olarak gönderilir.
    """
    if current_user.moderator_mu:
        raise ApiHatasi("Yöneticiler iletişim mesajlarını Mesajlar sayfasından yanıtlar.", 400)
    yonetici = _destek_yoneticisi()
    if yonetici is None:
        raise ApiHatasi("Şu an mesaj alabilecek bir yönetici bulunamadı.", 503)

    a_id, b_id = Konusma.sirala(current_user.id, yonetici.id)
    konusma = db.session.scalar(
        db.select(Konusma).where(
            Konusma.hayvan_id.is_(None),
            Konusma.kullanici_a_id == a_id,
            Konusma.kullanici_b_id == b_id,
        )
    )
    olusturuldu = False
    if konusma is None:
        konusma = Konusma(hayvan_id=None, kullanici_a_id=a_id, kullanici_b_id=b_id)
        db.session.add(konusma)
        db.session.commit()
        olusturuldu = True
    elif konusma.kapanma_tarihi is not None:
        konusma.kapanma_tarihi = None  # yeni soru: eski iletişim konuşması yeniden açılır
        db.session.commit()

    if metin:
        mesaj_gonder(konusma.id, metin)

    konusma = _konusma_getir_ve_kontrol(konusma.id)
    okunmamis = _okunmamis_haritasi([konusma.id], current_user.id).get(konusma.id, 0)
    return konusma.to_dict(current_user.id, okunmamis=okunmamis), olusturuldu


def konusmalarim():
    konusmalar = db.session.scalars(
        db.select(Konusma)
        .options(*KONUSMA_YUKLEME)
        .where(
            or_(
                Konusma.kullanici_a_id == current_user.id,
                Konusma.kullanici_b_id == current_user.id,
            )
        )
        .order_by(
            func.coalesce(Konusma.son_mesaj_tarihi, Konusma.olusturma_tarihi).desc(),
            Konusma.id.desc(),
        )
    ).all()
    okunmamislar = _okunmamis_haritasi([k.id for k in konusmalar], current_user.id)
    return [k.to_dict(current_user.id, okunmamis=okunmamislar.get(k.id, 0)) for k in konusmalar]


# ------------------------------------------------------------------ Mesajlar
def mesajlari_listele(konusma_id, sayfa=1, limit=30):
    _konusma_getir_ve_kontrol(konusma_id)
    sorgu = (
        db.select(Mesaj)
        .where(Mesaj.konusma_id == konusma_id)
        .order_by(Mesaj.tarih.asc(), Mesaj.id.asc())
    )
    kayitlar, sayfalama = sayfala(
        sorgu, sayfa, limit, secenekler=(selectinload(Mesaj.bulusma),)
    )
    return {"kayitlar": [m.to_dict() for m in kayitlar], "sayfalama": sayfalama}


YENI_MESAJ_LIMITI = 100


def yeni_mesajlar(konusma_id, sonra_id):
    """
    Akıllı yoklama: `sonra_id`'den sonraki mesajları döner (çoğu zaman boş liste, çok ucuz).
    `bulusmalar`: konuşmadaki buluşma önerilerinin güncel durumu; arayüz bir kartın
    durumu (kabul/ret/iptal) değiştiyse sohbeti yeniden çizer.
    """
    konusma = _konusma_getir_ve_kontrol(konusma_id)
    karsi_taraf = konusma.karsi_taraf(current_user.id)
    mesajlar = db.session.scalars(
        db.select(Mesaj)
        .where(Mesaj.konusma_id == konusma_id, Mesaj.id > sonra_id)
        .order_by(Mesaj.id.asc())
        .limit(YENI_MESAJ_LIMITI)
        .options(selectinload(Mesaj.bulusma))
    ).all()
    bulusma_durumlari = db.session.execute(
        db.select(BulusmaOnerisi.id, BulusmaOnerisi.durum).where(BulusmaOnerisi.konusma_id == konusma_id)
    ).all()
    return {
        "kayitlar": [m.to_dict() for m in mesajlar],
        "son_id": mesajlar[-1].id if mesajlar else sonra_id,
        "devami_var": len(mesajlar) == YENI_MESAJ_LIMITI,
        "karsi_yaziyor": yazma_durumu.yaziyor_mu(konusma_id, karsi_taraf.id),
        "bulusmalar": {str(bid): getattr(durum, "value", durum) for bid, durum in bulusma_durumlari},
    }


def yazma_bildir(konusma_id):
    """Kullanıcı bu konuşmada şu an yazıyor. Kapalı konuşmada veya engel varsa sessizce yok sayılır."""
    konusma = _konusma_getir_ve_kontrol(konusma_id)
    if konusma.kapanma_tarihi is not None:
        return
    try:
        engelleme_kontrol(konusma.karsi_taraf(current_user.id).id, "Bu kullanıcıya mesaj gönderemezsiniz.")
    except ApiHatasi:
        return
    yazma_durumu.isaretle(konusma.id, current_user.id)


def mesaj_gonder(konusma_id, metin):
    konusma = _konusma_getir_ve_kontrol(konusma_id)
    if konusma.kapanma_tarihi is not None:
        raise ApiHatasi("Bu konuşma kapandığı için yeni mesaj gönderilemez.", 409)

    karsi_taraf = konusma.karsi_taraf(current_user.id)
    engelleme_kontrol(karsi_taraf.id, "Bu kullanıcıya mesaj gönderemezsiniz.")

    zaman = simdi()
    uyari = _dolandiricilik_uyarisi_var_mi(metin)
    mesaj = Mesaj(
        konusma_id=konusma.id,
        gonderen_id=current_user.id,
        tur=MesajTuru.METIN,
        metin=metin,
        uyari_var=uyari,
        okundu=False,
        tarih=zaman,
    )
    konusma.son_mesaj_tarihi = zaman
    db.session.add(mesaj)
    bildirim_olustur(
        karsi_taraf.id,
        BildirimTuru.YENI_MESAJ,
        f"{current_user.gorunen_ad} yeni mesaj gönderdi",
        metin[:120],
        HedefTuru.KONUSMA,
        konusma.id,
    )
    db.session.commit()
    yazma_durumu.temizle(konusma.id, current_user.id)  # mesaj gitti: "yazıyor" göstergesi kapanır
    return mesaj


def konusma_okundu(konusma_id):
    _konusma_getir_ve_kontrol(konusma_id)
    db.session.execute(
        db.update(Mesaj)
        .where(
            Mesaj.konusma_id == konusma_id,
            Mesaj.okundu.is_(False),
            Mesaj.gonderen_id.is_not(None),
            Mesaj.gonderen_id != current_user.id,
        )
        .values(okundu=True)
    )
    db.session.commit()


# ------------------------------------------------------------------ Buluşma önerileri
def bulusma_oner(konusma_id, veri):
    konusma = _konusma_getir_ve_kontrol(konusma_id)
    if konusma.kapanma_tarihi is not None:
        raise ApiHatasi("Kapalı bir konuşmada buluşma önerilemez.", 409)
    if konusma.destek_mi:
        raise ApiHatasi("İletişim konuşmasında buluşma önerilemez.", 409)

    karsi_taraf = konusma.karsi_taraf(current_user.id)
    engelleme_kontrol(karsi_taraf.id, "Bu kullanıcıyla buluşma planlanamaz.")

    hedef_zaman = _utc_naive(veri["tarih_saat"])
    if hedef_zaman <= simdi():
        raise ApiHatasi.alan("tarih_saat", "Buluşma tarihi gelecekte olmalıdır.")

    zaman = simdi()
    ozet_metin = f"Buluşma önerisi: {hedef_zaman:%d.%m.%Y %H:%M} – {veri['yer']}"
    mesaj = Mesaj(
        konusma_id=konusma.id,
        gonderen_id=current_user.id,
        tur=MesajTuru.BULUSMA_ONERISI,
        metin=ozet_metin,
        uyari_var=False,
        okundu=False,
        tarih=zaman,
    )
    konusma.son_mesaj_tarihi = zaman
    db.session.add(mesaj)
    db.session.flush()

    bulusma = BulusmaOnerisi(
        konusma_id=konusma.id,
        mesaj_id=mesaj.id,
        oneren_id=current_user.id,
        tarih_saat=hedef_zaman,
        yer=veri["yer"],
        not_metni=veri.get("not_metni"),
        durum=BulusmaDurumu.ONERILDI,
    )
    db.session.add(bulusma)
    logla(Islem.BULUSMA_ONERILDI, bulusma, f"Konuşma #{konusma.id} için buluşma önerildi")
    bildirim_olustur(
        karsi_taraf.id,
        BildirimTuru.BULUSMA_ONERISI,
        f"{konusma.konu} için buluşma önerisi",
        ozet_metin,
        HedefTuru.KONUSMA,
        konusma.id,
    )
    db.session.commit()
    return bul_veya_404(Mesaj, mesaj.id, secenekler=[joinedload(Mesaj.bulusma)])


def bulusma_yanitla(bulusma_id, yeni_durum):
    bulusma = bul_veya_404(
        BulusmaOnerisi,
        bulusma_id,
        "Buluşma önerisi bulunamadı.",
        secenekler=[joinedload(BulusmaOnerisi.mesaj)],
    )
    konusma = _konusma_getir_ve_kontrol(bulusma.konusma_id)

    if bulusma.durum != BulusmaDurumu.ONERILDI:
        raise ApiHatasi("Bu buluşma önerisi zaten sonuçlanmış.", 409)

    if yeni_durum == BulusmaDurumu.IPTAL:
        if bulusma.oneren_id != current_user.id:
            raise ApiHatasi("Buluşma önerisini yalnızca öneren kişi iptal edebilir.", 403)
    else:
        if bulusma.oneren_id == current_user.id:
            raise ApiHatasi("Kendi buluşma önerinizi kabul veya reddedemezsiniz.", 403)

    bulusma.durum = yeni_durum
    bulusma.yanit_tarihi = simdi()
    logla(Islem.BULUSMA_YANITLANDI, bulusma, f"Buluşma #{bulusma.id} → {yeni_durum}")

    karsi_taraf = konusma.karsi_taraf(current_user.id)
    bildirim_olustur(
        karsi_taraf.id,
        BildirimTuru.BULUSMA_ONERISI,
        f"Buluşma önerisi güncellendi ({yeni_durum.value})",
        f"{konusma.konu} buluşma önerisinin durumu: {yeni_durum.value}",
        HedefTuru.KONUSMA,
        konusma.id,
    )
    db.session.commit()
    return bulusma