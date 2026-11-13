"""Modellerin kısıtları, varsayılanları ve yardımcı özellikleri."""

from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import (
    AsiTuru, Bildirim, BulusmaOnerisi, Degerlendirme, Engelleme, EpostaTokeni, Favori, Hayvan,
    HayvanAsisi, HayvanFotografi, KayitliArama, Konusma, Kullanici, KullaniciDeneyimi, Mesaj,
    SahiplendirmeBasvurusu, SahiplendirmeKaydi, simdi,
)
from app.sabitler import (
    SAHIPLENDIRME_SOZLESMESI_SURUMU, AsiBeyani, BasvuruDurumu, IlanDurumu, IletisimTercihi,
    MesajTuru, Rol, SahiplendirmeDurumu, TelefonGorunurluk, TokenTuru, Uyum,
)


def _hata_bekle(oturum, *kayitlar):
    oturum.add_all(kayitlar)
    with pytest.raises(IntegrityError):
        oturum.commit()
    oturum.rollback()


def _basvuru(hayvan, kisi, durum=BasvuruDurumu.BEKLEMEDE, sahip_id=None):
    return SahiplendirmeBasvurusu(
        hayvan_id=hayvan.id, kullanici_id=kisi.id, sahip_id=sahip_id or hayvan.sahip_id,
        aciklama="Bu hayvana iyi bakarım.", kvkk_onay_tarihi=simdi(), durum=durum,
    )


# ------------------------------------------------------------------ Kullanıcı
def test_telefon_veritabaninda_sifreli(oturum, kullanici_yap):
    k = kullanici_yap(telefon_gorunurluk=TelefonGorunurluk.ONAYDAN_SONRA)
    ham = oturum.execute(text("SELECT telefon FROM kullanicilar WHERE id = :i"), {"i": k.id}).scalar()
    assert ham and "0555" not in ham
    assert oturum.get(Kullanici, k.id).telefon == "05550000000"


def test_varsayilanlar_ve_rol(kullanici_yap):
    k = kullanici_yap()
    assert k.rol == Rol.KULLANICI == "kullanici"
    assert k.eposta_dogrulandi is False and k.askiya_alindi is False and k.aktif is True
    assert k.puan_sayisi == 0 and k.telefon_gorunurluk == TelefonGorunurluk.ONAYDAN_SONRA
    assert k.sifre_dogru_mu("Sifre1234") and not k.sifre_dogru_mu("yanlis")


def test_email_benzersiz(oturum, kullanici_yap):
    kullanici_yap(email="ayni@test.local")
    with pytest.raises(IntegrityError):
        kullanici_yap(email="ayni@test.local")
    oturum.rollback()


def test_is_active_askiya_ve_pasif(oturum, kullanici_yap):
    k = kullanici_yap()
    assert k.is_active and k.get_id().startswith(f"{k.id}.")
    k.askiya_alindi = True
    assert not k.is_active
    k.askiya_alindi, k.aktif = False, False
    assert not k.is_active


def test_rol_yardimcilari(kullanici_yap):
    assert kullanici_yap(rol=Rol.ADMIN).moderator_mu
    moderator = kullanici_yap(rol=Rol.MODERATOR)
    assert moderator.moderator_mu and not moderator.admin_mi
    assert not kullanici_yap().moderator_mu


@pytest.mark.parametrize("ad, beklenen", [
    ("Ayşe Yılmaz", "Ayşe Y."),
    ("Mehmet Ali İnce", "Mehmet Ali İ."),
    ("ali ince", "ali İ."),
    ("Cem ılgaz", "Cem I."),
    ("Tekad", "Tekad"),
])
def test_gorunen_ad(kullanici_yap, ad, beklenen):
    assert kullanici_yap(ad_soyad=ad).gorunen_ad == beklenen


def test_herkese_acik_bilgide_email_ve_telefon_yok(kullanici_yap):
    veri = kullanici_yap().herkese_acik_dict()
    assert "email" not in veri and "telefon" not in veri
    assert "telefon" not in kullanici_yap().to_dict()
    assert kullanici_yap().to_dict(iletisim=True)["telefon"] == "05550000000"


# ------------------------------------------------------------------ Deneyimler
def test_deneyim_tur_veya_diger_tur(oturum, kullanici_yap, kedi):
    k = kullanici_yap()
    _hata_bekle(oturum, KullaniciDeneyimi(kullanici_id=k.id, sure_ay=12))  # ikisi de boş
    _hata_bekle(oturum, KullaniciDeneyimi(kullanici_id=k.id, hayvan_turu_id=kedi.id, diger_tur="Hamster", sure_ay=12))
    _hata_bekle(oturum, KullaniciDeneyimi(kullanici_id=k.id, diger_tur="Hamster", sure_ay=0))

    oturum.add_all([
        KullaniciDeneyimi(kullanici_id=k.id, hayvan_turu_id=kedi.id, sure_ay=18, hala_yaninda=True),
        KullaniciDeneyimi(kullanici_id=k.id, diger_tur="Hamster", sure_ay=6),
    ])
    oturum.commit()
    oturum.refresh(k)
    assert [(d.tur_adi, d.sure_metni) for d in k.deneyimler] == [("Kedi", "1 yıl 6 ay"), ("Hamster", "6 ay")]
    assert k.herkese_acik_dict()["deneyimler"][0]["tur"] == "Kedi"


def test_hayvan_turu_deneyimde_kullaniliyorsa_silinemez(oturum, kullanici_yap, kedi):
    oturum.add(KullaniciDeneyimi(kullanici_id=kullanici_yap().id, hayvan_turu_id=kedi.id, sure_ay=3))
    oturum.commit()
    oturum.delete(kedi)
    with pytest.raises(IntegrityError):
        oturum.commit()
    oturum.rollback()


# ------------------------------------------------------------------ Engelleme, token, kayıtlı arama
def test_kendini_engelleyemez(oturum, kullanici_yap):
    a, b = kullanici_yap(), kullanici_yap()
    _hata_bekle(oturum, Engelleme(engelleyen_id=a.id, engellenen_id=a.id))
    oturum.add(Engelleme(engelleyen_id=a.id, engellenen_id=b.id))
    oturum.commit()
    _hata_bekle(oturum, Engelleme(engelleyen_id=a.id, engellenen_id=b.id))  # aynı çift iki kez


def test_eposta_tokeni_gecerlilik(oturum, kullanici_yap):
    k = kullanici_yap()
    token = EpostaTokeni(kullanici_id=k.id, tur=TokenTuru.DOGRULAMA, token_hash="a" * 64,
                         son_kullanma=simdi() + timedelta(hours=1))
    oturum.add(token)
    oturum.commit()
    assert token.gecerli_mi
    token.kullanildi = simdi()
    assert not token.gecerli_mi
    token.kullanildi, token.son_kullanma = None, simdi() - timedelta(seconds=1)
    assert not token.gecerli_mi


def test_kayitli_arama_filtre(oturum, kullanici_yap):
    arama = KayitliArama(kullanici_id=kullanici_yap().id)
    arama.filtre = {"sehir": "İzmir", "tur_id": 1}
    oturum.add(arama)
    oturum.commit()
    assert oturum.get(KayitliArama, arama.id).filtre == {"sehir": "İzmir", "tur_id": 1}
    assert arama.bildirim_istiyor is True


# ------------------------------------------------------------------ Hayvan (ilan)
def test_ilan_varsayilanlari(kullanici_yap, hayvan_yap):
    h = hayvan_yap(kullanici_yap(), durum=IlanDurumu.TASLAK)
    assert h.durum == IlanDurumu.TASLAK and not h.basvuruya_acik_mi
    assert h.asi_beyani == AsiBeyani.BILINMIYOR
    assert h.uyum_cocuk == h.uyum_diger_hayvan == Uyum.BILINMIYOR
    assert h.iletisim_tercihi == IletisimTercihi.SADECE_MESAJ
    assert h.acil is False and h.goruntulenme_sayisi == 0 and h.hatirlatma_gonderildi is False


def test_yas_metni(kullanici_yap, hayvan_yap):
    sahip = kullanici_yap()
    bugun = date.today()
    iki_yas = bugun.replace(year=bugun.year - 2) if not (bugun.month == 2 and bugun.day == 29) else date(bugun.year - 2, 2, 28)
    assert hayvan_yap(sahip, dogum_tarihi=iki_yas).yas_metni == "2 yaşında"
    assert hayvan_yap(sahip, dogum_tarihi=iki_yas, dogum_tarihi_tahmini=True).yas_metni == "yaklaşık 2 yaşında"
    assert hayvan_yap(sahip).yas_metni == "Bilinmiyor"


def test_ilan_to_dict_sahip_ozeti(kullanici_yap, hayvan_yap):
    h = hayvan_yap(kullanici_yap(ad_soyad="Ayşe Yılmaz"))
    veri = h.to_dict(detay=True)
    assert veri["sahip"]["ad"] == "Ayşe Y." and "email" not in veri["sahip"]
    assert "moderasyon_notu" not in veri
    assert "moderasyon_notu" in h.to_dict(sahip_gorunumu=True)


def test_ilan_silinince_foto_asi_favori_silinir(oturum, kullanici_yap, hayvan_yap):
    sahip, baska = kullanici_yap(), kullanici_yap()
    h = hayvan_yap(sahip)
    asi_turu = AsiTuru(ad="Kuduz")
    oturum.add_all([
        asi_turu,
        HayvanFotografi(hayvan_id=h.id, dosya_adi="abc"),
        Favori(kullanici_id=baska.id, hayvan_id=h.id),
    ])
    oturum.flush()
    oturum.add(HayvanAsisi(hayvan_id=h.id, asi_turu_id=asi_turu.id, uygulama_tarihi=date.today()))
    oturum.commit()

    oturum.delete(h)
    oturum.commit()
    for tablo in ("hayvan_fotograflari", "hayvan_asilari", "favoriler"):
        assert oturum.execute(text(f"SELECT COUNT(*) FROM {tablo}")).scalar() == 0


def test_ilani_olan_kullanici_silinemez(oturum, kullanici_yap, hayvan_yap):
    sahip = kullanici_yap()
    hayvan_yap(sahip)
    oturum.delete(sahip)
    with pytest.raises(IntegrityError):
        oturum.commit()
    oturum.rollback()


def test_bagli_kaydi_olmayan_kullanici_silinince_kisisel_kayitlari_silinir(oturum, kullanici_yap, kedi):
    k = kullanici_yap()
    oturum.add_all([
        KullaniciDeneyimi(kullanici_id=k.id, hayvan_turu_id=kedi.id, sure_ay=3),
        EpostaTokeni(kullanici_id=k.id, tur=TokenTuru.DOGRULAMA, token_hash="b" * 64, son_kullanma=simdi()),
        Bildirim(kullanici_id=k.id, tur="yeni_mesaj", baslik="Deneme"),
        KayitliArama(kullanici_id=k.id, filtre_json="{}"),
    ])
    oturum.commit()
    oturum.delete(k)
    oturum.commit()
    for tablo in ("kullanici_deneyimleri", "eposta_tokenlari", "bildirimler", "kayitli_aramalar"):
        assert oturum.execute(text(f"SELECT COUNT(*) FROM {tablo}")).scalar() == 0


# ------------------------------------------------------------------ Başvuru
def test_ayni_hayvana_tek_aktif_basvuru(oturum, kullanici_yap, hayvan_yap):
    h, basvuran = hayvan_yap(kullanici_yap()), kullanici_yap()
    ilk = _basvuru(h, basvuran)
    oturum.add(ilk)
    oturum.commit()
    _hata_bekle(oturum, _basvuru(h, basvuran))

    ilk.durum = BasvuruDurumu.GERI_CEKILDI  # aktif olmayan başvuru yenisini engellemez
    oturum.commit()
    oturum.add(_basvuru(h, basvuran))
    oturum.commit()
    assert not ilk.aktif_mi


def test_kendi_ilanina_basvuramaz(oturum, kullanici_yap, hayvan_yap):
    sahip = kullanici_yap()
    h = hayvan_yap(sahip)
    _hata_bekle(oturum, _basvuru(h, sahip))


def test_basvuru_to_dict_telefon_onaydan_sonra(oturum, kullanici_yap, hayvan_yap):
    h = hayvan_yap(kullanici_yap())
    b = _basvuru(h, kullanici_yap(ad_soyad="Mehmet Demir"))
    oturum.add(b)
    oturum.commit()
    assert "telefon" not in b.to_dict()["basvuran"]
    assert b.to_dict(iletisim=True)["basvuran"]["telefon"] == "05550000000"
    b.kullanici.telefon_gorunurluk = TelefonGorunurluk.GIZLI
    assert "telefon" not in b.to_dict(iletisim=True)["basvuran"]


# ------------------------------------------------------------------ Sahiplendirme ve değerlendirme
@pytest.fixture
def sahiplendirme(oturum, kullanici_yap, hayvan_yap):
    veren, alan = kullanici_yap(), kullanici_yap()
    h = hayvan_yap(veren, durum=IlanDurumu.REZERVE)
    b = _basvuru(h, alan, BasvuruDurumu.ONAYLANDI)
    oturum.add(b)
    oturum.flush()
    kayit = SahiplendirmeKaydi(
        hayvan_id=h.id, basvuru_id=b.id, veren_id=veren.id, kullanici_id=alan.id,
        sozlesme_surumu=SAHIPLENDIRME_SOZLESMESI_SURUMU, sahip_onay_tarihi=simdi(),
    )
    oturum.add(kayit)
    oturum.commit()
    return kayit


def test_cift_onay(sahiplendirme):
    assert sahiplendirme.durum == SahiplendirmeDurumu.ONAY_BEKLIYOR
    assert not sahiplendirme.iki_taraf_onayladi_mi
    sahiplendirme.yeni_sahip_onay_tarihi = simdi()
    assert sahiplendirme.iki_taraf_onayladi_mi
    assert sahiplendirme.taraf_mi(sahiplendirme.veren_id) and not sahiplendirme.taraf_mi(-1)


def test_basvuru_basina_tek_sahiplendirme_kaydi(oturum, sahiplendirme):
    _hata_bekle(oturum, SahiplendirmeKaydi(
        hayvan_id=sahiplendirme.hayvan_id, basvuru_id=sahiplendirme.basvuru_id,
        veren_id=sahiplendirme.veren_id, kullanici_id=sahiplendirme.kullanici_id, sozlesme_surumu="1.0",
    ))


def test_degerlendirme_kurallari(oturum, sahiplendirme):
    kayit, veren, alan = sahiplendirme.id, sahiplendirme.veren_id, sahiplendirme.kullanici_id
    _hata_bekle(oturum, Degerlendirme(kayit_id=kayit, degerlendiren_id=alan, degerlendirilen_id=veren, puan=6))
    _hata_bekle(oturum, Degerlendirme(kayit_id=kayit, degerlendiren_id=alan, degerlendirilen_id=alan, puan=5))
    oturum.add(Degerlendirme(kayit_id=kayit, degerlendiren_id=alan, degerlendirilen_id=veren, puan=5))
    oturum.commit()
    _hata_bekle(oturum, Degerlendirme(kayit_id=kayit, degerlendiren_id=alan, degerlendirilen_id=veren, puan=4))


# ------------------------------------------------------------------ Konuşma ve mesaj
def test_konusma_kullanici_sirasi(oturum, kullanici_yap, hayvan_yap):
    a, b = kullanici_yap(), kullanici_yap()
    h = hayvan_yap(a)
    assert Konusma.sirala(b.id, a.id) == (a.id, b.id)
    _hata_bekle(oturum, Konusma(hayvan_id=h.id, kullanici_a_id=b.id, kullanici_b_id=a.id))  # ters sıra

    k = Konusma(hayvan_id=h.id, kullanici_a_id=a.id, kullanici_b_id=b.id)
    oturum.add(k)
    oturum.commit()
    assert k.katilimci_mi(a.id) and k.karsi_taraf(a.id).id == b.id
    _hata_bekle(oturum, Konusma(hayvan_id=h.id, kullanici_a_id=a.id, kullanici_b_id=b.id))  # aynı ilan + çift


def test_konusma_silinince_mesaj_ve_bulusma_silinir(oturum, kullanici_yap, hayvan_yap):
    a, b = kullanici_yap(), kullanici_yap()
    k = Konusma(hayvan_id=hayvan_yap(a).id, kullanici_a_id=a.id, kullanici_b_id=b.id)
    oturum.add(k)
    oturum.flush()
    m = Mesaj(konusma_id=k.id, gonderen_id=a.id, tur=MesajTuru.BULUSMA_ONERISI, metin="Buluşalım mı?")
    oturum.add(m)
    oturum.flush()
    oturum.add(BulusmaOnerisi(konusma_id=k.id, mesaj_id=m.id, oneren_id=a.id,
                              tarih_saat=simdi() + timedelta(days=1), yer="Park girişi"))
    oturum.commit()
    assert m.to_dict()["bulusma"]["yer"] == "Park girişi"

    oturum.delete(k)
    oturum.commit()
    for tablo in ("mesajlar", "bulusma_onerileri"):
        assert oturum.execute(text(f"SELECT COUNT(*) FROM {tablo}")).scalar() == 0


def test_mesaj_varsayilanlari(oturum, kullanici_yap, hayvan_yap):
    a, b = kullanici_yap(), kullanici_yap()
    k = Konusma(hayvan_id=hayvan_yap(a).id, kullanici_a_id=a.id, kullanici_b_id=b.id)
    oturum.add(k)
    oturum.flush()
    m = Mesaj(konusma_id=k.id, gonderen_id=b.id, metin="Merhaba")
    oturum.add(m)
    oturum.commit()
    assert m.tur == MesajTuru.METIN and m.okundu is False and m.uyari_var is False
    assert k.to_dict(bakan_id=b.id)["karsi_taraf"]["id"] == a.id


def test_hayvan_konusmasi_varsa_silinemez(oturum, kullanici_yap, hayvan_yap):
    a, b = kullanici_yap(), kullanici_yap()
    h = hayvan_yap(a)
    oturum.add(Konusma(hayvan_id=h.id, kullanici_a_id=a.id, kullanici_b_id=b.id))
    oturum.commit()
    oturum.delete(h)
    with pytest.raises(IntegrityError):
        oturum.commit()
    oturum.rollback()
    assert oturum.get(Hayvan, h.id) is not None
