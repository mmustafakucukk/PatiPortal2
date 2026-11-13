"""
Migration ile modellerin birebir aynı şemayı ürettiğini kontrol eder.

Model değişip migration yazılmazsa (ya da tersi) bu test kırılır ve farkı listeler.
Yeni bir model değişikliğinden sonra:  flask db migrate -m "açıklama"  →  flask db upgrade
"""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect

from app.extensions import db

from .conftest import MIGRATION_KLASORU, veritabani_uygulamasi

KISMI_INDEKS = "uq_sahiplendirme_basvurulari_aktif"


@pytest.fixture
def bos_veritabani(tmp_path):
    app = veritabani_uygulamasi(f"sqlite:///{tmp_path / 'migration_testi.db'}")
    with app.app_context():
        yield app
        db.session.remove()
        db.engine.dispose()


def _farklar():
    with db.engine.connect() as baglanti:
        baglam = MigrationContext.configure(baglanti, opts={"compare_type": True})
        farklar = compare_metadata(baglam, db.metadata)

    def kismi_indeks_mi(fark):
        # SQLite, kısmi indeksin WHERE koşulunu her sürümde aynı yansıtmadığı için bu indeks
        # ayrıca test_kismi_indeks_kuruldu içinde kontrol edilir.
        oge = fark[1] if isinstance(fark, tuple) and len(fark) > 1 else None
        return getattr(oge, "name", None) == KISMI_INDEKS

    return [f for f in farklar if not kismi_indeks_mi(f)]


def test_migration_modellerle_ayni(bos_veritabani):
    upgrade(directory=MIGRATION_KLASORU)
    farklar = _farklar()
    assert farklar == [], "Migration ile modeller arasında fark var:\n" + "\n".join(map(str, farklar))


def test_migration_23_tablo_kurar(bos_veritabani):
    upgrade(directory=MIGRATION_KLASORU)
    tablolar = set(inspect(db.engine).get_table_names()) - {"alembic_version"}
    assert tablolar == set(db.metadata.tables)
    assert len(tablolar) == 23


def test_kismi_indeks_kuruldu(bos_veritabani):
    upgrade(directory=MIGRATION_KLASORU)
    indeksler = {i["name"]: i for i in inspect(db.engine).get_indexes("sahiplendirme_basvurulari")}
    assert KISMI_INDEKS in indeksler
    assert indeksler[KISMI_INDEKS]["unique"]
    assert indeksler[KISMI_INDEKS]["column_names"] == ["hayvan_id", "kullanici_id"]


def test_downgrade_tum_tablolari_siler(bos_veritabani):
    upgrade(directory=MIGRATION_KLASORU)
    downgrade(directory=MIGRATION_KLASORU, revision="base")
    assert set(inspect(db.engine).get_table_names()) <= {"alembic_version"}
