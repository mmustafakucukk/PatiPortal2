"""PatiPortal 2 API testleri için ortak fixture'lar."""

from types import SimpleNamespace

import pytest

from app import create_app
from app.extensions import db
from app.models import AsiGerekliligi, AsiTuru, Hayvan, HayvanTuru, Kullanici, simdi
from app.sabitler import (
    Cinsiyet,
    IlanDurumu,
    IletisimTercihi,
    KULLANIM_SARTLARI_SURUMU,
    Rol,
    TelefonGorunurluk,
)


def _kullanici_ekle(
    ad_soyad,
    email,
    rol=Rol.KULLANICI,
    dogrulandi=True,
    telefon="05551112233",
    sehir="Konya",
    telefon_gorunurluk=TelefonGorunurluk.ONAYDAN_SONRA,
):
    zaman = simdi()
    k = Kullanici(
        ad_soyad=ad_soyad,
        email=email,
        rol=rol,
        sehir=sehir,
        eposta_dogrulandi=dogrulandi,
        eposta_dogrulama_tarihi=zaman if dogrulandi else None,
        telefon_gorunurluk=telefon_gorunurluk,
        kvkk_onay_tarihi=zaman,
        sartlar_surumu=KULLANIM_SARTLARI_SURUMU,
        sartlar_onay_tarihi=zaman,
        aktif=True,
    )
    k.telefon = telefon
    k.sifre_belirle("Test1234!")
    db.session.add(k)
    return k


def _girisli_istemci(app, kullanici_id):
    istemci = app.test_client()
    with istemci.session_transaction() as oturum:
        oturum["_user_id"] = str(kullanici_id)
        oturum["_fresh"] = True
    return istemci


@pytest.fixture
def app(tmp_path):
    uygulama = create_app("testing")
    uygulama.config["UPLOAD_KLASORU"] = str(tmp_path / "uploads")
    with uygulama.app_context():
        db.create_all()
    yield uygulama
    with uygulama.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def veri(app):
    with app.app_context():
        admin = _kullanici_ekle("Sistem Yöneticisi", "admin@test.local", Rol.ADMIN, telefon="05550000001")
        moderator = _kullanici_ekle("Moderatör Test", "mod@test.local", Rol.MODERATOR, telefon="05550000002")
        ayse = _kullanici_ekle("Ayşe Kaya", "ayse@test.local", Rol.KULLANICI, telefon="05551112233")
        mehmet = _kullanici_ekle("Mehmet Çelik", "mehmet@test.local", Rol.KULLANICI, telefon="05554445566")
        zeynep = _kullanici_ekle(
            "Zeynep Demir",
            "zeynep@test.local",
            Rol.KULLANICI,
            telefon="05557778899",
            telefon_gorunurluk=TelefonGorunurluk.GIZLI,
        )
        elif_dogrulanmamis = _kullanici_ekle(
            "Elif Acar", "elif@test.local", Rol.KULLANICI, dogrulandi=False, telefon="05553334455"
        )

        kedi = HayvanTuru(ad="Kedi")
        kopek = HayvanTuru(ad="Köpek")
        kus = HayvanTuru(ad="Kuş")
        karma = AsiTuru(ad="Karma", aciklama="Karma aşı")
        kuduz = AsiTuru(ad="Kuduz", aciklama="Kuduz aşısı")
        db.session.add_all([kedi, kopek, kus, karma, kuduz])
        db.session.flush()

        db.session.add_all([
            AsiGerekliligi(hayvan_turu=kedi, asi_turu=karma, tekrar_araligi_gun=365),
            AsiGerekliligi(hayvan_turu=kedi, asi_turu=kuduz, tekrar_araligi_gun=365),
        ])
        db.session.commit()

        return SimpleNamespace(
            admin_id=admin.id,
            moderator_id=moderator.id,
            ayse_id=ayse.id,
            mehmet_id=mehmet.id,
            zeynep_id=zeynep.id,
            elif_id=elif_dogrulanmamis.id,
            kedi_id=kedi.id,
            kopek_id=kopek.id,
            kus_id=kus.id,
            karma_id=karma.id,
            kuduz_id=kuduz.id,
        )


@pytest.fixture
def ziyaretci(app):
    return app.test_client()


@pytest.fixture
def admin_istemci(app, veri):
    return _girisli_istemci(app, veri.admin_id)


@pytest.fixture
def moderator_istemci(app, veri):
    return _girisli_istemci(app, veri.moderator_id)


@pytest.fixture
def ayse_istemci(app, veri):
    return _girisli_istemci(app, veri.ayse_id)


@pytest.fixture
def mehmet_istemci(app, veri):
    return _girisli_istemci(app, veri.mehmet_id)


@pytest.fixture
def zeynep_istemci(app, veri):
    return _girisli_istemci(app, veri.zeynep_id)


@pytest.fixture
def elif_istemci(app, veri):
    return _girisli_istemci(app, veri.elif_id)


@pytest.fixture
def ilan_ekle(app, veri):
    """Doğrudan yayında (veya istenen durumda) test ilanı açar."""
    def _ekle(
        sahip_id=None,
        ad="Pamuk",
        tur_id=None,
        sehir="Konya",
        durum=IlanDurumu.YAYINDA,
        acil=False,
        iletisim_tercihi=IletisimTercihi.MESAJ_VE_TELEFON,
    ):
        with app.app_context():
            zaman = simdi()
            h = Hayvan(
                sahip_id=sahip_id or veri.ayse_id,
                ad=ad,
                tur_id=tur_id or veri.kedi_id,
                cinsiyet=Cinsiyet.DISI,
                sehir=sehir,
                acil=acil,
                iletisim_tercihi=iletisim_tercihi,
                durum=durum,
                yayin_tarihi=zaman if durum == IlanDurumu.YAYINDA else None,
            )
            db.session.add(h)
            db.session.commit()
            return h.id

    return _ekle