"""app/utils/crypto.py ve app/sabitler.py."""

from enum import StrEnum

import pytest
from cryptography.fernet import Fernet
from flask import Flask

from app import sabitler
from app.utils import crypto


def _uygulama(**ayar):
    app = Flask("crypto_testi")
    app.config.update({"SECRET_KEY": "test", "FERNET_KEY": None, **ayar})
    return app


# ------------------------------------------------------------------ crypto
def test_sifrele_coz(db_app):
    sifreli = crypto.sifrele("05551234567")
    assert sifreli != "05551234567" and crypto.coz(sifreli) == "05551234567"
    assert crypto.sifrele(None) is None and crypto.sifrele("") is None and crypto.coz(None) is None


def test_canlida_anahtarsiz_calismaz(monkeypatch):
    monkeypatch.delenv("FERNET_KEY", raising=False)
    with _uygulama().app_context(), pytest.raises(RuntimeError):
        crypto.sifrele("x")


def test_anahtar_rotasyonu():
    eski, yeni = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    app = _uygulama(FERNET_KEY=eski)
    with app.app_context():
        eski_sifreli = crypto.sifrele("gizli")
    app.config["FERNET_KEY"] = f"{yeni},{eski}"
    with app.app_context():
        assert crypto.coz(eski_sifreli) == "gizli"   # eski anahtarla şifrelenmiş veri okunur
        yeniden = crypto.yeniden_sifrele(eski_sifreli)
    app.config["FERNET_KEY"] = yeni
    with app.app_context():
        assert crypto.coz(yeniden) == "gizli"
        assert crypto.coz(eski_sifreli) is None      # eski anahtar kaldırılınca eski veri okunmaz


def test_ozet_ve_token():
    assert crypto.email_ozeti("  Ali@Ornek.COM ") == crypto.ozet("ali@ornek.com")
    assert len(crypto.ozet("x")) == 64
    token, ozet = crypto.yeni_token()
    assert crypto.ozet(token) == ozet and len(token) >= 40
    assert crypto.yeni_token()[0] != token


# ------------------------------------------------------------------ sabitler
def test_rol_degerleri():
    assert [r.value for r in sabitler.Rol] == ["kullanici", "moderator", "admin"]


def test_81_il():
    assert len(sabitler.SEHIRLER) == 81 == len(set(sabitler.SEHIRLER))
    assert sabitler.SEHIRLER[5] == "Ankara" and sabitler.SEHIRLER[33] == "İstanbul"
    assert sabitler.SEHIRLER[41] == "Konya" and sabitler.SEHIRLER[80] == "Düzce"


def test_enum_degerleri_sutuna_sigar():
    """Veritabanında enum sütunları VARCHAR(20); bildirim türü 40, işlem türü 50 karakter."""
    sinirlar = {sabitler.BildirimTuru: 40, sabitler.Islem: 50, sabitler.HedefTuru: 30}
    for enum in vars(sabitler).values():
        if isinstance(enum, type) and issubclass(enum, StrEnum) and enum is not StrEnum:
            for uye in enum:
                assert len(uye.value) <= sinirlar.get(enum, 20), (enum.__name__, uye.value)
