"""
Türlere göre aşı planı, örnek ilan fotoğrafları ve mevcut veritabanını yeni sürüme taşıyan
`flask guncelle` komutu.

    flask --app app:create_app guncelle            (aynı komut birden çok kez çalıştırılabilir)
    flask --app app:create_app guncelle --fotografsiz

Komut şunları yapar (hepsi idempotent):
  1. Onay bekleyen ilanları yayına alır (ilanlar artık moderatör onayı beklemez).
  2. Kedi, Köpek, Kuş ve Tavşan için aşı türlerini ve aşı karnesi listesini düzenler.
  3. Örnek "Karabaş" köpek ilanını kuş ilanına (Cıvıl, Sultan papağanı) çevirir.
  4. Fotoğrafı olmayan örnek ilanlara (Pamuk, Duman, Cıvıl) internetten fotoğraf indirir.
  5. Tamamlanmış sahiplendirmelerdeki hayvanları yeni sahibin "Hayvan bakım deneyimi"ne ekler.
"""

import io
import urllib.request
from datetime import date, timedelta

import click
from PIL import Image

from app.extensions import db
from app.models import (
    AsiGerekliligi, AsiTuru, Hayvan, HayvanAsisi, HayvanFotografi, HayvanTuru, Konusma,
    KullaniciDeneyimi, Mesaj, SahiplendirmeKaydi, simdi,
)
from app.sabitler import Cinsiyet, IlanDurumu, SahiplendirmeDurumu, Uyum

# ------------------------------------------------------------------ Aşı planı
# Tür adı → [(aşı adı, açıklama, tekrar aralığı gün)]
# Aynı ada sahip aşı (Kuduz, İç/Dış Parazit) türler arasında paylaşılır; aralık türe göre değişir.
ASI_PLANI = {
    "Kedi": [
        ("Kedi Karma (FVRCP)", "Panlökopeni, herpes (rinotrakeit) ve calici virüslerine karşı karma aşı.", 365),
        ("Kedi Lösemisi (FeLV)", "Kedi lösemi virüsüne karşı.", 365),
        ("Kuduz", "Kedi ve köpeklerde yasal olarak zorunlu kuduz aşısı.", 365),
        ("İç Parazit", "İç parazit (solucan) ilacı.", 90),
        ("Dış Parazit", "Pire, kene ve bit uygulaması.", 60),
    ],
    "Köpek": [
        ("Köpek Karma (DHPPi+L)", "Distemper, hepatit, parvovirüs, parainfluenza ve leptospiroza karşı.", 365),
        ("Corona (Köpek)", "Köpek koronavirüs ishaline karşı.", 365),
        ("Bronşin (Kennel Cough)", "Bulaşıcı köpek öksürüğüne (trakeobronşit) karşı.", 365),
        ("Kuduz", "Kedi ve köpeklerde yasal olarak zorunlu kuduz aşısı.", 365),
        ("İç Parazit", "İç parazit (solucan) ilacı.", 90),
        ("Dış Parazit", "Pire, kene ve bit uygulaması.", 30),
    ],
    "Kuş": [
        ("Polyomavirüs (Kuş)", "Papağangillerde polyomavirüs enfeksiyonuna karşı.", 365),
        ("İç Parazit", "İç parazit (solucan) ilacı.", 180),
        ("Dış Parazit", "Akar ve bit uygulaması.", 90),
    ],
    "Tavşan": [
        ("Miksomatozis", "Tavşanlarda miksomatozis virüsüne karşı.", 365),
        ("Tavşan Hemorajik Hastalığı (RHD)", "Tavşan viral hemorajik hastalığına (RHDV1 ve RHDV2) karşı.", 365),
        ("İç Parazit", "İç parazit (solucan) ilacı.", 90),
        ("Dış Parazit", "Pire, akar ve bit uygulaması.", 90),
    ],
}

# Eski sürümdeki aşı adları → yeni adları (kayıtlı aşılar korunur)
ESKI_ASI_ADLARI = {
    "Kedi Karma": "Kedi Karma (FVRCP)",
    "Köpek Karma": "Köpek Karma (DHPPi+L)",
    "Lösemi (FeLV)": "Kedi Lösemisi (FeLV)",
}


def asi_planini_uygula():
    """Aşı türlerini ve türlere göre aşı karnesi listesini ASI_PLANI'na göre düzenler (commit etmez)."""
    for eski, yeni in ESKI_ASI_ADLARI.items():
        kayit = db.session.scalar(db.select(AsiTuru).where(AsiTuru.ad == eski))
        if kayit is not None and db.session.scalar(db.select(AsiTuru.id).where(AsiTuru.ad == yeni)) is None:
            kayit.ad = yeni
    db.session.flush()

    plan_adlari = {ad for liste in ASI_PLANI.values() for ad, _, _ in liste}
    asi_turleri = {}
    for liste in ASI_PLANI.values():
        for ad, aciklama, _ in liste:
            if ad in asi_turleri:
                continue
            asi_turu = db.session.scalar(db.select(AsiTuru).where(AsiTuru.ad == ad))
            if asi_turu is None:
                asi_turu = AsiTuru(ad=ad, aciklama=aciklama)
                db.session.add(asi_turu)
            else:
                asi_turu.aciklama = aciklama
            asi_turleri[ad] = asi_turu
    db.session.flush()

    for tur_adi, liste in ASI_PLANI.items():
        hayvan_turu = db.session.scalar(db.select(HayvanTuru).where(HayvanTuru.ad == tur_adi))
        if hayvan_turu is None:
            continue
        istenen = {asi_turleri[ad].id: aralik for ad, _, aralik in liste}
        mevcutlar = db.session.scalars(
            db.select(AsiGerekliligi).where(AsiGerekliligi.hayvan_turu_id == hayvan_turu.id)
        ).all()
        for g in mevcutlar:
            ad = db.session.get(AsiTuru, g.asi_turu_id).ad
            if g.asi_turu_id in istenen:
                g.tekrar_araligi_gun = istenen.pop(g.asi_turu_id)
            elif ad in plan_adlari:  # başka türe ait plan aşısı (ör. kuşta Kuduz) kaldırılır
                db.session.delete(g)
        for asi_turu_id, aralik in istenen.items():
            db.session.add(AsiGerekliligi(
                hayvan_turu_id=hayvan_turu.id, asi_turu_id=asi_turu_id, tekrar_araligi_gun=aralik,
            ))
    db.session.flush()


def asi_turu(ad):
    return db.session.scalar(db.select(AsiTuru).where(AsiTuru.ad == ad))


# ------------------------------------------------------------------ Örnek fotoğraflar
# Wikimedia Commons (serbest lisanslı) dosyaları; ilk indirilebilen kullanılır.
_COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/{}?width=1200"
ORNEK_FOTOGRAFLAR = {
    "Pamuk": ["Cat_November_2010-1a.jpg", "Tabby_Kitten_on_Blue_Throw.jpg", "Cat_August_2010-4.jpg"],
    "Duman": ["Gentle_Kitty_Grey_(17329152843).jpg", "Britishblue.jpg", "Surprised_young_cat.JPG"],
    "Cıvıl": ["Cockatiel_3.jpg", "Bird-4years.jpg", "Nymphicus_hollandicus_-perching_on_wires_-Australia-6a.jpg"],
}
_TARAYICI = "PatiPortal/2.1 (yerel kurulum; ornek ilan fotografi indirme)"
ANASAYFA_FOTOGRAFI = "https://catrescues.org/wp-content/uploads/AllysKittensAdjusted.jpg"


def anasayfa_fotografini_indir(yazdir=print):
    """Anasayfadaki giriş fotoğrafını static/img/anasayfa-kediler.jpg olarak indirir (yoksa)."""
    from pathlib import Path
    from flask import current_app

    hedef = Path(current_app.static_folder) / "img" / "anasayfa-kediler.jpg"
    if hedef.exists():
        return True
    try:
        resim = _resim_indir(ANASAYFA_FOTOGRAFI)
        resim = resim.convert("RGB")
        resim.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
        resim.save(hedef, "JPEG", quality=85)
        yazdir("  + Anasayfa fotoğrafı indirildi")
        return True
    except Exception as hata:
        yazdir(f"  ! Anasayfa fotoğrafı indirilemedi ({hata.__class__.__name__}); sayfa asıl adresten gösterecek")
        return False


def _resim_indir(url, zaman_asimi=20):
    istek = urllib.request.Request(url, headers={"User-Agent": _TARAYICI})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:  # noqa: S310 (sabit https adresleri)
        veri = yanit.read(12 * 1024 * 1024)
    resim = Image.open(io.BytesIO(veri))
    resim.load()
    return resim


def ornek_fotograf_ekle(hayvan, yazdir=print):
    """Fotoğrafı olmayan örnek ilana Commons'tan fotoğraf indirip kapak yapar. Başarılıysa True."""
    from app.services import dosyalar  # uygulama bağlamı gerekir

    if hayvan.fotograflar:
        return False
    for dosya in ORNEK_FOTOGRAFLAR.get(hayvan.ad, []):
        try:
            resim = _resim_indir(_COMMONS.format(dosya))
        except Exception as hata:  # ağ yok, dosya taşınmış vb.: sıradakini dene
            yazdir(f"  ! {hayvan.ad}: {dosya} indirilemedi ({hata.__class__.__name__})")
            continue
        kok = dosyalar.hayvan_fotografi_kaydet(resim)
        hayvan.fotograflar.append(HayvanFotografi(dosya_adi=kok, kapak_mi=True, sira=0))
        yazdir(f"  + {hayvan.ad}: fotoğraf eklendi ({dosya})")
        return True
    return False


# ------------------------------------------------------------------ Karabaş → kuş ilanı
KUS_ILANI = {
    "ad": "Cıvıl",
    "cins": "Sultan papağanı",
    "cinsiyet": Cinsiyet.ERKEK,
    "kisirlastirildi": False,
    "uyum_cocuk": Uyum.EVET,
    "uyum_diger_hayvan": Uyum.BILINMIYOR,
    "saglik_durumu": "Sağlıklı, tüyleri parlak. Düzenli veteriner kontrolünde.",
    "karakter_notu": "Islık çalmayı ve omuza konmayı seven, insana alışkın bir sultan papağanı.",
    "sahiplendirme_nedeni": "Yurt dışına taşınıyorum, yanımda götüremiyorum.",
    "ev_ortami_notu": "Geniş kafesi ve oyuncaklarıyla birlikte veriyorum; gün içinde kafes dışında vakit geçirebileceği bir ev arıyorum.",
}


def karabasi_kusa_cevir(yazdir=print):
    """Örnek veri: 'Karabaş' adlı köpek ilanını kuş ilanına çevirir. Çevrildiyse True."""
    kus = db.session.scalar(db.select(HayvanTuru).where(HayvanTuru.ad == "Kuş"))
    kopek = db.session.scalar(db.select(HayvanTuru).where(HayvanTuru.ad == "Köpek"))
    if kus is None or kopek is None:
        return False
    karabas = db.session.scalar(
        db.select(Hayvan).where(Hayvan.ad == "Karabaş", Hayvan.tur_id == kopek.id)
    )
    if karabas is None:
        return False

    for alan, deger in KUS_ILANI.items():
        setattr(karabas, alan, deger)
    karabas.tur_id = kus.id
    karabas.dogum_tarihi_tahmini = True

    # Köpeğe ait aşı kayıtları silinir, kuşa uygun bir kayıt eklenir
    karabas.asilar.clear()  # delete-orphan: köpek aşı kayıtları silinir
    karabas.acil = False
    ic_parazit = asi_turu("İç Parazit")
    if ic_parazit is not None:
        uygulama = date.today() - timedelta(days=40)
        karabas.asilar.append(HayvanAsisi(
            asi_turu=ic_parazit, uygulama_tarihi=uygulama,
            sonraki_tarih=uygulama + timedelta(days=180), uygulayan_yer="Kadıköy Hayvan Hastanesi",
            giren_id=karabas.sahip_id,
        ))

    # Konuşmalardaki eski ad
    konusma_idleri = db.session.scalars(db.select(Konusma.id).where(Konusma.hayvan_id == karabas.id)).all()
    if konusma_idleri:
        for mesaj in db.session.scalars(db.select(Mesaj).where(Mesaj.konusma_id.in_(konusma_idleri))):
            mesaj.metin = mesaj.metin.replace("Karabaş", "Cıvıl")
    yazdir("  + Karabaş (köpek) ilanı kuş ilanına çevrildi: Cıvıl (Sultan papağanı)")
    return True


# ------------------------------------------------------------------ Sahiplendirilen hayvan → bakım deneyimi
def sahiplendirme_deneyimlerini_tamamla():
    """Tamamlanmış sahiplendirmesi olup deneyim satırı olmayan yeni sahiplere satır ekler."""
    eklenen = 0
    kayitlar = db.session.scalars(
        db.select(SahiplendirmeKaydi).where(SahiplendirmeKaydi.durum == SahiplendirmeDurumu.TAMAMLANDI)
    ).all()
    for kayit in kayitlar:
        hayvan = kayit.hayvan
        aciklama = f"PatiPortal'dan sahiplendi: {hayvan.ad}" + (f" ({hayvan.cins})" if hayvan.cins else "")
        var_mi = db.session.scalar(
            db.select(KullaniciDeneyimi.id).where(
                KullaniciDeneyimi.kullanici_id == kayit.kullanici_id,
                KullaniciDeneyimi.aciklama == aciklama[:300],
            )
        )
        if var_mi is None:
            db.session.add(KullaniciDeneyimi(
                kullanici_id=kayit.kullanici_id, hayvan_turu_id=hayvan.tur_id,
                sure_ay=1, hala_yaninda=True, aciklama=aciklama[:300],
            ))
            kayit.kullanici.onceden_hayvan_bakti = True
            eklenen += 1
    return eklenen


# ------------------------------------------------------------------ flask guncelle
def guncelle(fotograflar=True, yazdir=print):
    zaman = simdi()
    bekleyenler = db.session.scalars(
        db.select(Hayvan).where(Hayvan.durum == IlanDurumu.ONAY_BEKLIYOR)
    ).all()
    for hayvan in bekleyenler:
        hayvan.durum = IlanDurumu.YAYINDA
        hayvan.yayin_tarihi = zaman
        hayvan.bitis_tarihi = zaman + timedelta(days=60)
    yazdir(f"  + Onay bekleyen {len(bekleyenler)} ilan yayına alındı")

    asi_planini_uygula()
    yazdir("  + Aşı türleri ve türlere göre aşı karnesi listesi güncellendi")

    karabasi_kusa_cevir(yazdir)

    duman = db.session.scalar(db.select(Hayvan).where(Hayvan.ad == "Duman", Hayvan.cins.is_(None)))
    if duman is not None:
        duman.cins = "British Shorthair"

    eklenen = sahiplendirme_deneyimlerini_tamamla()
    yazdir(f"  + {eklenen} sahiplendirme, yeni sahibin bakım deneyimine eklendi")
    db.session.commit()

    if fotograflar:
        anasayfa_fotografini_indir(yazdir)
        for ad in ORNEK_FOTOGRAFLAR:
            hayvan = db.session.scalar(
                db.select(Hayvan).where(Hayvan.ad == ad, Hayvan.durum == IlanDurumu.YAYINDA)
            )
            if hayvan is not None and ornek_fotograf_ekle(hayvan, yazdir):
                db.session.commit()


def cli_komutunu_kaydet(app):
    @app.cli.command("guncelle")
    @click.option("--fotografsiz", is_flag=True, help="Örnek ilanlar için fotoğraf indirme.")
    def guncelle_komutu(fotografsiz):
        """Veritabanını yeni sürüme taşır (aşı planı, kuş ilanı, örnek fotoğraflar)."""
        click.echo("PatiPortal güncelleniyor…")
        guncelle(fotograflar=not fotografsiz, yazdir=click.echo)
        click.echo("Tamamlandı.")
