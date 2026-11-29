"""
Veritabanı testleri için hazırlık.

Bu testler create_app() kullanmaz: route ve servisler yeniden yazılırken de çalışabilsinler diye
sadece veritabanı eklentileriyle (db, migrate) kurulmuş küçük bir Flask uygulaması kullanılır.
Her test boş bir bellek-içi SQLite veritabanıyla başlar ve app context test boyunca açıktır.

Fikstürler:
    db_app        Flask uygulaması (tablolar db.create_all ile kurulu)
    oturum        db.session
    kullanici_yap Yeni kullanıcı üreten fonksiyon (zorunlu alanlar dolu)
    hayvan_yap    Yeni ilan (hayvan) üreten fonksiyon
    kedi          "Kedi" hayvan türü
"""

from pathlib import Path

import pytest
from flask import Flask

from app.extensions import db, migrate
from app.models import Hayvan, HayvanTuru, Kullanici, simdi
from app.sabitler import KULLANIM_SARTLARI_SURUMU, IlanDurumu, Rol

PROJE_KOKU = Path(__file__).resolve().parents[2]
MIGRATION_KLASORU = str(PROJE_KOKU / "migrations")


def veritabani_uygulamasi(veritabani_url="sqlite:///:memory:"):
    """Sadece veritabanı eklentileriyle kurulmuş Flask uygulaması (route yok)."""
    app = Flask("patiportal_veritabani_testi")
    app.config.update(
        TESTING=True,
        SECRET_KEY="test-anahtari",
        FERNET_KEY=None,  # testte anahtar SECRET_KEY'den türetilir (bkz. app/utils/crypto.py)
        SQLALCHEMY_DATABASE_URI=veritabani_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    db.init_app(app)
    migrate.init_app(app, db, directory=MIGRATION_KLASORU, render_as_batch=True)
    return app


@pytest.fixture
def db_app():
    app = veritabani_uygulamasi()
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def oturum(db_app):
    return db.session


@pytest.fixture
def kedi(oturum):
    tur = HayvanTuru(ad="Kedi")
    oturum.add(tur)
    oturum.commit()
    return tur


@pytest.fixture
def kullanici_yap(oturum):
    sayac = {"n": 0}

    def yap(ad_soyad="Test Kullanıcı", email=None, rol=Rol.KULLANICI, **alanlar):
        sayac["n"] += 1
        zaman = simdi()
        k = Kullanici(
            ad_soyad=ad_soyad,
            email=email or f"kullanici{sayac['n']}@test.local",
            rol=rol,
            kvkk_onay_tarihi=zaman,
            sartlar_surumu=KULLANIM_SARTLARI_SURUMU,
            sartlar_onay_tarihi=zaman,
            **alanlar,
        )
        k.sifre_belirle("Sifre1234")
        k.telefon = "05550000000"
        oturum.add(k)
        oturum.commit()
        return k

    return yap


@pytest.fixture
def hayvan_yap(oturum, kedi):
    def yap(sahip, ad="Pamuk", durum=IlanDurumu.YAYINDA, **alanlar):
        h = Hayvan(sahip=sahip, tur=kedi, ad=ad, sehir="Konya", durum=durum, **alanlar)
        oturum.add(h)
        oturum.commit()
        return h

    return yap
