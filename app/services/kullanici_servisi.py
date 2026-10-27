"""
Profil, hayvan bakım deneyimleri, engelleme, KVKK hesap kapatma ve admin kullanıcı yönetimi.
"""

import re
import uuid

from flask_login import current_user, logout_user
from sqlalchemy import exists, func, or_
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (
    BulusmaOnerisi,
    Degerlendirme,
    Engelleme,
    Hayvan,
    HayvanTuru,
    Konusma,
    Kullanici,
    KullaniciDeneyimi,
    SahiplendirmeBasvurusu,
    SahiplendirmeKaydi,
)
from app.sabitler import (
    BasvuruDurumu,
    IlanDurumu,
    Islem,
    KapanmaNedeni,
    Rol,
    SahiplendirmeDurumu,
    TelefonGorunurluk,
)
from app.services import dosyalar
from app.services.ortak import bul_veya_404, logla, sayfala
from app.utils.audit import islem_kaydet
from app.utils.hatalar import ApiHatasi

YUKLEME = (
    selectinload(Kullanici.deneyimler).joinedload(KullaniciDeneyimi.hayvan_turu),
)


def _telefon_temizle(telefon):
    if telefon is None:
        return None
    temiz = re.sub(r"[\s\-()]", "", telefon.strip())
    return temiz or None


# ------------------------------------------------------------------ Profil ve deneyimler
def profil_getir(kullanici_id=None):
    kid = kullanici_id if kullanici_id is not None else current_user.id
    return bul_veya_404(Kullanici, kid, "Kullanıcı bulunamadı.", secenekler=list(YUKLEME))


def profil_guncelle(degisiklikler):
    kullanici = profil_getir()
    degisenler = []

    for alan in ("ad_soyad", "sehir", "ilce", "hakkinda", "onceden_hayvan_bakti"):
        if alan in degisiklikler:
            setattr(kullanici, alan, degisiklikler[alan])
            degisenler.append(alan)

    if "telefon" in degisiklikler:
        kullanici.telefon = _telefon_temizle(degisiklikler["telefon"])
        degisenler.append("telefon")

    if "telefon_gorunurluk" in degisiklikler and degisiklikler["telefon_gorunurluk"] is not None:
        kullanici.telefon_gorunurluk = TelefonGorunurluk(degisiklikler["telefon_gorunurluk"])
        degisenler.append("telefon_gorunurluk")

    if degisenler:
        logla(
            Islem.PROFIL_GUNCELLENDI,
            kullanici,
            f"Kullanıcı #{kullanici.id}: {', '.join(degisenler)}",
        )
        db.session.commit()

    return kullanici


def profil_foto_yukle(dosya):
    if dosya is None or not dosya.filename:
        raise ApiHatasi.alan("fotograf", "Bir fotoğraf seçin.")
    kullanici = profil_getir()
    resim = dosyalar.resmi_ac(dosya, alan="fotograf")
    eski = kullanici.profil_foto
    yeni = dosyalar.tek_fotograf_kaydet(resim, "profiller", maks_piksel=512)
    try:
        kullanici.profil_foto = yeni
        logla(Islem.PROFIL_GUNCELLENDI, kullanici, f"Kullanıcı #{kullanici.id}: profil_foto")
        db.session.commit()
    except Exception:
        db.session.rollback()
        dosyalar.tek_fotograf_sil("profiller", yeni)
        raise
    dosyalar.tek_fotograf_sil("profiller", eski)
    return kullanici


def profil_foto_sil():
    kullanici = profil_getir()
    eski = kullanici.profil_foto
    if eski:
        kullanici.profil_foto = None
        logla(Islem.PROFIL_GUNCELLENDI, kullanici, f"Kullanıcı #{kullanici.id}: profil_foto silindi")
        db.session.commit()
        dosyalar.tek_fotograf_sil("profiller", eski)
    return kullanici


def deneyim_ekle(veri):
    kullanici = profil_getir()
    if veri.get("hayvan_turu_id") is not None:
        if db.session.get(HayvanTuru, veri["hayvan_turu_id"]) is None:
            raise ApiHatasi.alan("hayvan_turu_id", "Böyle bir hayvan türü yok.")

    deneyim = KullaniciDeneyimi(
        kullanici_id=kullanici.id,
        hayvan_turu_id=veri.get("hayvan_turu_id"),
        diger_tur=veri.get("diger_tur"),
        sure_ay=veri["sure_ay"],
        hala_yaninda=veri.get("hala_yaninda", False),
        aciklama=veri.get("aciklama"),
    )
    kullanici.onceden_hayvan_bakti = True
    db.session.add(deneyim)
    db.session.commit()
    return bul_veya_404(
        KullaniciDeneyimi,
        deneyim.id,
        secenekler=[selectinload(KullaniciDeneyimi.hayvan_turu)],
    )


def deneyim_sil(deneyim_id):
    deneyim = bul_veya_404(KullaniciDeneyimi, deneyim_id, "Deneyim kaydı bulunamadı.")
    if deneyim.kullanici_id != current_user.id:
        raise ApiHatasi("Bu kayıt üzerinde işlem yapma yetkiniz yok.", 403)
    db.session.delete(deneyim)
    db.session.commit()


def herkese_acik_profil(kullanici_id):
    kullanici = bul_veya_404(
        Kullanici, kullanici_id, "Kullanıcı bulunamadı.", secenekler=list(YUKLEME)
    )
    if not kullanici.is_active:
        raise ApiHatasi("Kullanıcı bulunamadı.", 404)

    aktif_ilan = int(
        db.session.scalar(
            db.select(func.count(Hayvan.id)).where(
                Hayvan.sahip_id == kullanici.id,
                Hayvan.durum == IlanDurumu.YAYINDA,
            )
        )
        or 0
    )
    tamamlanan = int(
        db.session.scalar(
            db.select(func.count(SahiplendirmeKaydi.id)).where(
                SahiplendirmeKaydi.durum == SahiplendirmeDurumu.TAMAMLANDI,
                or_(
                    SahiplendirmeKaydi.veren_id == kullanici.id,
                    SahiplendirmeKaydi.kullanici_id == kullanici.id,
                ),
            )
        )
        or 0
    )
    sahiplendikleri = db.session.scalars(
        db.select(SahiplendirmeKaydi)
        .options(
            joinedload(SahiplendirmeKaydi.hayvan).joinedload(Hayvan.tur),
            joinedload(SahiplendirmeKaydi.hayvan).selectinload(Hayvan.fotograflar),
        )
        .where(
            SahiplendirmeKaydi.kullanici_id == kullanici.id,
            SahiplendirmeKaydi.durum == SahiplendirmeDurumu.TAMAMLANDI,
        )
        .order_by(SahiplendirmeKaydi.teslim_tarihi.desc(), SahiplendirmeKaydi.id.desc())
    ).all()
    return {
        **kullanici.herkese_acik_dict(),
        "aktif_ilan_sayisi": aktif_ilan,
        "tamamlanan_sahiplendirme_sayisi": tamamlanan,
        # PatiPortal üzerinden sahiplendiği (yanına aldığı) hayvanlar
        "sahiplendigi_hayvanlar": [
            {
                **k.hayvan.ozet(),
                "cins": k.hayvan.cins,
                "teslim_tarihi": k.teslim_tarihi.isoformat() if k.teslim_tarihi else None,
            }
            for k in sahiplendikleri
        ],
    }


# ------------------------------------------------------------------ Engelleme
def engelle(hedef_id):
    if hedef_id == current_user.id:
        raise ApiHatasi("Kendinizi engelleyemezsiniz.", 400)
    bul_veya_404(Kullanici, hedef_id, "Kullanıcı bulunamadı.")

    mevcut = db.session.get(Engelleme, (current_user.id, hedef_id))
    if mevcut is not None:
        raise ApiHatasi("Bu kullanıcı zaten engellenmiş.", 409)

    kayit = Engelleme(engelleyen_id=current_user.id, engellenen_id=hedef_id)
    db.session.add(kayit)
    islem_kaydet(
        str(Islem.KULLANICI_ENGELLEDI),
        "engellemeler",
        hedef_id,
        f"Kullanıcı #{current_user.id} → #{hedef_id} engellendi",
    )
    db.session.commit()


def engel_kaldir(hedef_id):
    kayit = db.session.get(Engelleme, (current_user.id, hedef_id))
    if kayit is None:
        raise ApiHatasi("Engelleme kaydı bulunamadı.", 404)
    db.session.delete(kayit)
    db.session.commit()


def engellediklerim():
    kullanicilar = db.session.scalars(
        db.select(Kullanici)
        .join(Engelleme, Engelleme.engellenen_id == Kullanici.id)
        .where(Engelleme.engelleyen_id == current_user.id)
        .order_by(Engelleme.tarih.desc())
    ).all()
    return [k.ozet() for k in kullanicilar]


# ------------------------------------------------------------------ KVKK hesap silme / anonimleştirme
def hesabimi_sil():
    kullanici = profil_getir()
    eski_foto = kullanici.profil_foto
    silinen_id = kullanici.id

    bagli_kayit_var = db.session.scalar(
        db.select(
            or_(
                exists().where(Hayvan.sahip_id == silinen_id),
                exists().where(SahiplendirmeBasvurusu.kullanici_id == silinen_id),
                exists().where(SahiplendirmeBasvurusu.sahip_id == silinen_id),
                exists().where(SahiplendirmeKaydi.kullanici_id == silinen_id),
                exists().where(SahiplendirmeKaydi.veren_id == silinen_id),
                exists().where(Degerlendirme.degerlendiren_id == silinen_id),
                exists().where(Degerlendirme.degerlendirilen_id == silinen_id),
                exists().where(Konusma.kullanici_a_id == silinen_id),
                exists().where(Konusma.kullanici_b_id == silinen_id),
                exists().where(BulusmaOnerisi.oneren_id == silinen_id),
            )
        )
    )

    if bagli_kayit_var:
        # Açık ilanları kapat, bekleyen başvuruları geri çek
        db.session.execute(
            db.update(Hayvan)
            .where(
                Hayvan.sahip_id == silinen_id,
                Hayvan.durum.in_([IlanDurumu.TASLAK, IlanDurumu.ONAY_BEKLIYOR, IlanDurumu.YAYINDA]),
            )
            .values(durum=IlanDurumu.KAPATILDI, kapanma_nedeni=KapanmaNedeni.SAHIBI_KAPATTI)
        )
        db.session.execute(
            db.update(SahiplendirmeBasvurusu)
            .where(
                SahiplendirmeBasvurusu.kullanici_id == silinen_id,
                SahiplendirmeBasvurusu.durum == BasvuruDurumu.BEKLEMEDE,
            )
            .values(durum=BasvuruDurumu.GERI_CEKILDI)
        )

        kullanici.ad_soyad = "Silinmiş Kullanıcı"
        kullanici.email = f"silinmis_{silinen_id}_{uuid.uuid4().hex[:8]}@silindi.local"
        kullanici._telefon = None
        kullanici.sehir = None
        kullanici.ilce = None
        kullanici.hakkinda = None
        kullanici.profil_foto = None
        kullanici.sifre_belirle(uuid.uuid4().hex)
        kullanici.aktif = False
        kullanici.deneyimler.clear()
        logla(
            Islem.KULLANICI_SILINDI,
            kullanici,
            "KVKK kapsamında kişisel veriler anonimleştirildi ve hesap kapatıldı",
        )
    else:
        db.session.delete(kullanici)
        islem_kaydet(
            str(Islem.KULLANICI_SILINDI),
            "kullanicilar",
            silinen_id,
            "KVKK kapsamında hesap kalıcı olarak silindi",
            kullanici_id=None,
        )

    db.session.commit()
    dosyalar.tek_fotograf_sil("profiller", eski_foto)
    logout_user()


# ------------------------------------------------------------------ Admin kullanıcı yönetimi
def kullanici_listesi(filtre):
    sorgu = db.select(Kullanici)

    if filtre.get("rol"):
        sorgu = sorgu.where(Kullanici.rol == Rol(filtre["rol"]))
    if filtre.get("aktif") is not None:
        sorgu = sorgu.where(Kullanici.aktif == filtre["aktif"])
    if filtre.get("askiya_alindi") is not None:
        sorgu = sorgu.where(Kullanici.askiya_alindi == filtre["askiya_alindi"])
    if filtre.get("arama"):
        aranan = f"%{filtre['arama']}%"
        sorgu = sorgu.where(
            or_(Kullanici.ad_soyad.ilike(aranan), Kullanici.email.ilike(aranan))
        )

    sorgu = sorgu.order_by(Kullanici.olusturma_tarihi.desc(), Kullanici.id.desc())
    kayitlar, sayfalama = sayfala(sorgu, filtre["sayfa"], filtre["limit"], YUKLEME)
    return {
        "kayitlar": [k.to_dict(iletisim=True) for k in kayitlar],
        "sayfalama": sayfalama,
    }


def kullanici_guncelle(kullanici_id, degisiklikler):
    kullanici = profil_getir(kullanici_id)

    if current_user.id == kullanici.id:
        if degisiklikler.get("aktif") is False:
            raise ApiHatasi("Kendi hesabınızı bu ekrandan pasifleştiremezsiniz.", 400)
        if "rol" in degisiklikler and degisiklikler["rol"] != Rol.ADMIN.value:
            raise ApiHatasi("Kendi yönetici yetkinizi kaldıramazsınız.", 400)

    degisenler = []
    if "rol" in degisiklikler and degisiklikler["rol"] is not None:
        yeni_rol = Rol(degisiklikler["rol"])
        if kullanici.rol != yeni_rol:
            kullanici.rol = yeni_rol
            degisenler.append(f"rol={yeni_rol}")

    if "aktif" in degisiklikler and degisiklikler["aktif"] is not None:
        if kullanici.aktif != degisiklikler["aktif"]:
            kullanici.aktif = degisiklikler["aktif"]
            degisenler.append(f"aktif={kullanici.aktif}")

    if degisenler:
        logla(
            Islem.KULLANICI_GUNCELLENDI,
            kullanici,
            f"Kullanıcı #{kullanici.id}: {', '.join(degisenler)}",
        )
        db.session.commit()

    return kullanici