"""
Favori ilanlar ve kayıtlı aramalar – PatiPortal 2.
"""

from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import Favori, Hayvan, KayitliArama
from app.sabitler import IlanDurumu
from app.services.hayvan_servisi import hayvanlari_sozluge_cevir
from app.services.ortak import bul_veya_404
from app.utils.hatalar import ApiHatasi

MAKS_KAYITLI_ARAMA = 15


# ------------------------------------------------------------------ Favoriler
def favori_ekle(hayvan_id):
    hayvan = bul_veya_404(Hayvan, hayvan_id, "İlan bulunamadı.")
    if hayvan.durum not in (IlanDurumu.YAYINDA, IlanDurumu.REZERVE):
        raise ApiHatasi("Bu ilan favorilere eklenemez.", 409)

    mevcut = db.session.get(Favori, (current_user.id, hayvan.id))
    if mevcut is None:
        db.session.add(Favori(kullanici_id=current_user.id, hayvan_id=hayvan.id))
        db.session.commit()


def favori_cikar(hayvan_id):
    kayit = db.session.get(Favori, (current_user.id, hayvan_id))
    if kayit is None:
        raise ApiHatasi("Favori kaydı bulunamadı.", 404)
    db.session.delete(kayit)
    db.session.commit()


def favorilerim():
    hayvanlar = db.session.scalars(
        db.select(Hayvan)
        .join(Favori, Favori.hayvan_id == Hayvan.id)
        .options(
            joinedload(Hayvan.tur),
            joinedload(Hayvan.sahip),
            selectinload(Hayvan.fotograflar),
        )
        .where(Favori.kullanici_id == current_user.id)
        .order_by(Favori.tarih.desc())
    ).all()
    return hayvanlari_sozluge_cevir(hayvanlar)


# ------------------------------------------------------------------ Kayıtlı aramalar
def kayitli_aramalarim():
    aramalar = db.session.scalars(
        db.select(KayitliArama)
        .where(KayitliArama.kullanici_id == current_user.id)
        .order_by(KayitliArama.olusturma_tarihi.desc(), KayitliArama.id.desc())
    ).all()
    return [a.to_dict() for a in aramalar]


def kayitli_arama_ekle(veri):
    mevcut_sayi = int(
        db.session.scalar(
            db.select(func.count(KayitliArama.id)).where(
                KayitliArama.kullanici_id == current_user.id
            )
        )
        or 0
    )
    if mevcut_sayi >= MAKS_KAYITLI_ARAMA:
        raise ApiHatasi(f"En fazla {MAKS_KAYITLI_ARAMA} kayıtlı arama oluşturabilirsiniz.", 409)

    arama = KayitliArama(
        kullanici_id=current_user.id,
        ad=veri.get("ad"),
        bildirim_istiyor=veri.get("bildirim_istiyor", True),
    )
    arama.filtre = veri["filtre"]
    db.session.add(arama)
    db.session.commit()
    return arama


def kayitli_arama_sil(arama_id):
    arama = bul_veya_404(KayitliArama, arama_id, "Kayıtlı arama bulunamadı.")
    if arama.kullanici_id != current_user.id:
        raise ApiHatasi("Bu kayıtlı aramayı silme yetkiniz yok.", 403)
    db.session.delete(arama)
    db.session.commit()