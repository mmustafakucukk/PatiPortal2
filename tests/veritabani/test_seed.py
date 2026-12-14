"""Örnek verilerin (seed) tüm tabloları tutarlı biçimde doldurduğunu kontrol eder."""

from sqlalchemy import func, text

from app.extensions import db
from app.models import (
    AsiGerekliligi, Bildirim, Degerlendirme, Hayvan, HayvanAsisi, IslemKaydi, KayitliArama,
    Konusma, Kullanici, Mesaj, SahiplendirmeBasvurusu, SahiplendirmeGuncellemesi,
    SahiplendirmeKaydi, Sikayet,
)
from app.sabitler import AKTIF_BASVURU_DURUMLARI, IlanDurumu, Rol
from app.seed import SEED_HESAPLARI, cli_komutlarini_kaydet, veritabanini_doldur


# Fotoğraf kaydı dosyasız anlamsız olduğu için seed foto eklemez; arayüz yer tutucu gösterir.
BOS_KALABILIR = {"hayvan_fotograflari"}


def test_seed_tum_tablolari_doldurur(oturum):
    assert veritabanini_doldur() is True
    bos = {t.name for t in db.metadata.sorted_tables
           if oturum.execute(text(f"SELECT COUNT(*) FROM {t.name}")).scalar() == 0}
    assert bos == BOS_KALABILIR


def test_seed_iki_kez_calismaz(oturum):
    assert veritabanini_doldur() is True
    sayi = oturum.scalar(db.select(func.count(Kullanici.id)))
    assert veritabanini_doldur() is False
    assert oturum.scalar(db.select(func.count(Kullanici.id))) == sayi


def test_seed_yabanci_anahtarlar_tutarli(oturum):
    veritabanini_doldur()
    assert oturum.execute(text("PRAGMA foreign_key_check")).fetchall() == []


def test_seed_hesaplari_giris_yapabilir(oturum):
    veritabanini_doldur()
    for _, email, sifre in SEED_HESAPLARI:
        k = oturum.scalar(db.select(Kullanici).where(Kullanici.email == email))
        assert k is not None and k.sifre_dogru_mu(sifre), email
    roller = {k.email: k.rol for k in oturum.scalars(db.select(Kullanici))}
    assert roller["admin@patiportal.local"] == Rol.ADMIN
    assert roller["moderator@patiportal.local"] == Rol.MODERATOR


def test_seed_is_kurallarina_uygun(oturum):
    veritabanini_doldur()
    # Her ilan durumu en az bir kez örneklenmiş (ilanlar artık onay beklemiyor)
    durumlar = set(oturum.scalars(db.select(Hayvan.durum)))
    assert durumlar == set(IlanDurumu) - {IlanDurumu.ONAY_BEKLIYOR}
    # Kimse kendi ilanına başvurmamış, başvurudaki sahip_id ilan sahibiyle aynı
    for b in oturum.scalars(db.select(SahiplendirmeBasvurusu)):
        assert b.kullanici_id != b.sahip_id and b.sahip_id == b.hayvan.sahip_id
    # Rezerve ilanın onaylı başvurusu var; sahiplendirilen ilanın kaydı tamamlanmış
    for h in oturum.scalars(db.select(Hayvan).where(Hayvan.durum == IlanDurumu.REZERVE)):
        assert any(b.durum == "onaylandi" for b in oturum.scalars(
            db.select(SahiplendirmeBasvurusu).where(SahiplendirmeBasvurusu.hayvan_id == h.id)))
    for kayit in oturum.scalars(db.select(SahiplendirmeKaydi).where(SahiplendirmeKaydi.durum == "tamamlandi")):
        assert kayit.iki_taraf_onayladi_mi and kayit.hayvan.durum == IlanDurumu.SAHIPLENDIRILDI
    # Konuşmalarda kullanıcı sırası doğru ve iki taraf ilanla ilgili
    for k in oturum.scalars(db.select(Konusma)):
        assert k.kullanici_a_id < k.kullanici_b_id and k.hayvan.sahip_id in (k.kullanici_a_id, k.kullanici_b_id)
    # Yayındaki ilanların bitiş tarihi var
    for h in oturum.scalars(db.select(Hayvan).where(Hayvan.durum == IlanDurumu.YAYINDA)):
        assert h.yayin_tarihi and h.bitis_tarihi > h.yayin_tarihi
    assert AKTIF_BASVURU_DURUMLARI  # sabit içe aktarılabiliyor


def test_seed_verisiyle_tum_to_dict_calisir(oturum):
    """Arayüze gidecek sözlüklerin hiçbiri hata vermemeli (ilişki/alan adı yanlışlarını yakalar)."""
    veritabanini_doldur()
    for k in oturum.scalars(db.select(Kullanici)):
        k.to_dict(iletisim=True), k.herkese_acik_dict(), k.ozet()
    for h in oturum.scalars(db.select(Hayvan)):
        h.to_dict(detay=True, asilari_tam=True, sahip_gorunumu=True), h.ozet()
    for model, cagri in (
        (HayvanAsisi, lambda x: x.to_dict(durum="zamaninda")),
        (SahiplendirmeBasvurusu, lambda x: x.to_dict(iletisim=True)),
        (SahiplendirmeKaydi, lambda x: x.to_dict()),
        (SahiplendirmeGuncellemesi, lambda x: x.to_dict()),
        (Degerlendirme, lambda x: x.to_dict()),
        (Konusma, lambda x: x.to_dict(bakan_id=x.kullanici_a_id)),
        (Mesaj, lambda x: x.to_dict()),
        (Bildirim, lambda x: x.to_dict()),
        (Sikayet, lambda x: x.to_dict()),
        (IslemKaydi, lambda x: x.to_dict()),
        (KayitliArama, lambda x: x.to_dict()),
    ):
        kayitlar = oturum.scalars(db.select(model)).all()
        assert kayitlar, model.__name__
        for kayit in kayitlar:
            assert isinstance(cagri(kayit), dict)
    assert all(g.asi_turu for g in oturum.scalars(db.select(AsiGerekliligi)))


def test_seed_komutu(db_app):
    cli_komutlarini_kaydet(db_app)
    sonuc = db_app.test_cli_runner().invoke(args=["seed", "--fotografsiz"])
    assert sonuc.exit_code == 0 and "ayse@patiportal.local" in sonuc.output
    sonuc = db_app.test_cli_runner().invoke(args=["seed", "--fotografsiz"])
    assert "zaten kayıt var" in sonuc.output
