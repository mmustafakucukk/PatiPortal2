"""
Türlere göre aşı planı, örnek ilanlar/fotoğraflar ve mevcut veritabanını yeni sürüme taşıyan
`flask guncelle` komutu.

    flask --app app:create_app guncelle            (aynı komut birden çok kez çalıştırılabilir)
    flask --app app:create_app guncelle --fotografsiz

Komut şunları yapar (hepsi idempotent):
  1. Kedi, Köpek, Kuş ve Tavşan için aşı türlerini ve aşı karnesi listesini düzenler.
  2. Örnek "Karabaş" köpek ilanını kuş ilanına (Cıvıl, Sultan papağanı) çevirir.
  3. Eksik örnek ilanları ekler: yayında Melek, Paşa, Pofuduk; yuvasını bulmuş Minnoş ve Karamel.
  4. Fotoğrafı olmayan örnek ilanlara app/ornek_fotograflar/ klasöründen fotoğraf ekler
     (internet gerekmez).
  5. Tamamlanmış sahiplendirmelerdeki hayvanları yeni sahibin "Hayvan bakım deneyimi"ne ekler.

Not: Onay bekleyen ilanlara dokunmaz; ilanlar moderatör onayından sonra yayına girer.
"""

from datetime import date, timedelta
from pathlib import Path

import click
from PIL import Image

from app.extensions import db
from app.models import (
    AsiGerekliligi, AsiTuru, Hayvan, HayvanAsisi, HayvanFotografi, HayvanTuru, Konusma,
    Kullanici, KullaniciDeneyimi, Mesaj, SahiplendirmeBasvurusu, SahiplendirmeGuncellemesi,
    SahiplendirmeKaydi, simdi,
)
from app.sabitler import (
    SAHIPLENDIRME_SOZLESMESI_SURUMU, AsiBeyani, BasvuruDurumu, Cinsiyet, IlanDurumu,
    SahiplendirmeDurumu, Uyum,
)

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
# Örnek ilanların fotoğrafları proje içinde durur (app/ornek_fotograflar/, kaynaklar KAYNAKLAR.md'de).
# İlan adı → dosya adı (uzantısız)
ORNEK_FOTOGRAF_KLASORU = Path(__file__).resolve().parent / "ornek_fotograflar"
ORNEK_FOTOGRAFLAR = {
    "Pamuk": "pamuk",
    "Duman": "duman",
    "Cıvıl": "civil",
    "Fındık": "findik",
    "Melek": "melek",
    "Paşa": "pasa",
    "Pofuduk": "pofuduk",
    "Boncuk": "boncuk",
    "Minnoş": "minnos",
    "Karamel": "karamel",
}
ORNEK_EPOSTA_UZANTISI = "@patiportal.local"  # seed hesapları; gerçek kullanıcı ilanlarına dokunulmaz
def ornek_fotograf_ekle(hayvan, yazdir=print):
    """Fotoğrafı olmayan örnek ilana app/ornek_fotograflar/ klasöründen kapak fotoğrafı ekler."""
    from app.services import dosyalar  # uygulama bağlamı gerekir

    if hayvan.fotograflar:
        return False
    dosya_adi = ORNEK_FOTOGRAFLAR.get(hayvan.ad)
    if dosya_adi is None:
        return False
    yol = ORNEK_FOTOGRAF_KLASORU / f"{dosya_adi}.jpg"
    if not yol.exists():
        yazdir(f"  ! {hayvan.ad}: {yol.name} bulunamadı")
        return False
    try:
        with Image.open(yol) as resim:
            resim.load()
            kok = dosyalar.hayvan_fotografi_kaydet(resim)
    except Exception as hata:  # yükleme klasörü yok/yazılamıyor vb.: ilan fotoğrafsız kalır
        yazdir(f"  ! {hayvan.ad}: fotoğraf eklenemedi ({hata.__class__.__name__})")
        return False
    hayvan.fotograflar.append(HayvanFotografi(dosya_adi=kok, kapak_mi=True, sira=0))
    yazdir(f"  + {hayvan.ad}: fotoğraf eklendi")
    return True


def ornek_fotograflarini_ekle(yazdir=print):
    """Seed hesaplarına ait, fotoğrafı olmayan örnek ilanlara fotoğraf ekler. Eklenen sayısını döndürür."""
    hayvanlar = db.session.scalars(
        db.select(Hayvan)
        .join(Kullanici, Hayvan.sahip_id == Kullanici.id)
        .where(Hayvan.ad.in_(list(ORNEK_FOTOGRAFLAR)), Kullanici.email.like(f"%{ORNEK_EPOSTA_UZANTISI}"))
    ).all()
    eklenen = 0
    for hayvan in hayvanlar:
        if ornek_fotograf_ekle(hayvan, yazdir):
            eklenen += 1
    db.session.commit()
    return eklenen


# ------------------------------------------------------------------ Örnek ilanlar ve sahiplendirmeler
def _ay_once(gun, ay):
    toplam = gun.year * 12 + gun.month - 1 - ay
    return date(toplam // 12, toplam % 12 + 1, min(gun.day, 28))


def _ornek_kullanici(ad):
    """'ayse' → ayse@patiportal.local hesabı (yoksa None)."""
    eposta = f"{ad}{ORNEK_EPOSTA_UZANTISI}"
    return db.session.scalar(db.select(Kullanici).where(Kullanici.email == eposta))


# Yayındaki yeni örnek ilanlar: (sahip, tür, yayın kaç gün önce, alanlar)
YENI_ORNEK_ILANLAR = [
    ("zeynep", "Kedi", 6, dict(
        ad="Melek", cins="Üç renkli (calico)", cinsiyet=Cinsiyet.DISI, yas_ay=18,
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.EVET,
        sehir="İstanbul", ilce="Kadıköy", saglik_durumu="Sağlıklı, kısırlaştırıldı ve aşıları yapıldı.",
        karakter_notu="Sakin ve insan canlısı; pencere önünde güneşlenmeye bayılıyor.",
        sahiplendirme_nedeni="Sokakta doğdu, kışı evimde geçirdi. Kalıcı ve sevgi dolu bir yuva arıyoruz.",
        ev_ortami_notu="Pencereleri filelenmiş bir ev olması yeterli.", goruntulenme_sayisi=72,
    )),
    ("mehmet", "Köpek", 4, dict(
        ad="Paşa", cins="Melez", cinsiyet=Cinsiyet.ERKEK, yas_ay=36,
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.BILINMIYOR,
        sehir="Konya", ilce="Meram", saglik_durumu="Sağlıklı, veteriner kontrolünden geçti.",
        karakter_notu="Uysal ve sadık; tasmayla yürümeyi biliyor, çocuklarla çok iyi anlaşıyor.",
        sahiplendirme_nedeni="Sitemizde bulduk, sahibini aradık ama çıkmadı.",
        ev_ortami_notu="Bahçeli ya da her gün yürüyüşe çıkarılabileceği bir ev arıyorum.",
        goruntulenme_sayisi=47,
    )),
    ("ayse", "Tavşan", 8, dict(
        ad="Pofuduk", cins=None, cinsiyet=Cinsiyet.ERKEK, yas_ay=12,
        kisirlastirildi=False, asi_beyani=AsiBeyani.EKSIK, uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.BILINMIYOR,
        sehir="Konya", ilce="Selçuklu", saglik_durumu="Sağlıklı, tüyleri düzenli taranıyor.",
        karakter_notu="Havuç ve maydanoza bayılıyor, kucakta sakin duruyor.",
        sahiplendirme_nedeni="Yeğenimin tavşanıydı; taşındıkları evde bakamıyorlar.",
        ev_ortami_notu="Gün içinde kafes dışında dolaşabileceği bir ev.", goruntulenme_sayisi=39,
    )),
]

# Yuvasını bulmuş örnek hayvanlar: (veren, yeni sahip, tür, yayın kaç gün önce, teslim kaç gün önce, alanlar)
YENI_ORNEK_SAHIPLENDIRMELER = [
    ("ayse", "mehmet", "Kedi", 70, 48, dict(
        ad="Minnoş", cins="Sarman", cinsiyet=Cinsiyet.ERKEK, yas_ay=24,
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.EVET,
        sehir="Konya", ilce="Selçuklu", karakter_notu="Meraklı ve oyuncu, mama saatini asla kaçırmaz.",
        sahiplendirme_nedeni="Bahçemize gelen sokak kedisiydi, eve alıştırdık.", goruntulenme_sayisi=186,
    ), "Evden çalışıyorum, Minnoş gün boyu yalnız kalmaz. Çocuklarım da çok heyecanlı.",
       "Minnoş yeni evine ilk günden alıştı, çocuklarla oyun oynamadan uyumuyor."),
    ("mehmet", "ayse", "Köpek", 58, 35, dict(
        ad="Karamel", cins="Labrador kırması", cinsiyet=Cinsiyet.DISI, yas_ay=30,
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.EVET,
        sehir="Konya", ilce="Meram", karakter_notu="Neşeli, top oynamaya ve yüzmeye bayılıyor.",
        sahiplendirme_nedeni="Apartman dairesi onun için küçük kaldı, bahçeli bir ev arıyoruz.",
        goruntulenme_sayisi=241,
    ), "Bahçeli bir evde yaşıyorum, kedilerim köpeklere alışık. Karamel'e geniş bir bahçe bekliyor.",
       "Karamel bahçede koşmaya doyamıyor, kedilerle de barıştı."),
]


def _hayvan_var_mi(sahip, ad):
    return db.session.scalar(
        db.select(Hayvan.id).where(Hayvan.sahip_id == sahip.id, Hayvan.ad == ad)
    ) is not None


def _yeni_hayvan(sahip, tur, alanlar, durum, yayin_gun_once):
    zaman = simdi()
    alanlar = dict(alanlar)
    yas_ay = alanlar.pop("yas_ay", None)
    hayvan = Hayvan(sahip_id=sahip.id, tur_id=tur.id, durum=durum, **alanlar)
    if yas_ay is not None:
        hayvan.dogum_tarihi = _ay_once(date.today(), yas_ay)
        hayvan.dogum_tarihi_tahmini = True
    hayvan.yayin_tarihi = zaman - timedelta(days=yayin_gun_once)
    hayvan.bitis_tarihi = hayvan.yayin_tarihi + timedelta(days=60)
    hayvan.olusturma_tarihi = hayvan.yayin_tarihi - timedelta(hours=3)
    db.session.add(hayvan)
    return hayvan


def ornek_ilanlari_ekle(yazdir=print):
    """
    Eksik örnek ilanları ekler (idempotent; seed hesapları yoksa bir şey yapmaz):
    yayında Melek, Paşa, Pofuduk; yuvasını bulmuş Minnoş ve Karamel (tamamlanmış sahiplendirme kaydıyla).
    """
    turler = {t.ad: t for t in db.session.scalars(db.select(HayvanTuru))}
    eklenen = 0

    for sahip_adi, tur_adi, yayin_gun, alanlar in YENI_ORNEK_ILANLAR:
        sahip, tur = _ornek_kullanici(sahip_adi), turler.get(tur_adi)
        if sahip is None or tur is None or _hayvan_var_mi(sahip, alanlar["ad"]):
            continue
        _yeni_hayvan(sahip, tur, alanlar, IlanDurumu.YAYINDA, yayin_gun)
        yazdir(f"  + Örnek ilan eklendi: {alanlar['ad']} ({tur_adi}, yayında)")
        eklenen += 1

    zaman = simdi()
    for veren_adi, alan_adi, tur_adi, yayin_gun, teslim_gun, alanlar, basvuru_metni, guncelleme in YENI_ORNEK_SAHIPLENDIRMELER:
        veren, yeni_sahip, tur = _ornek_kullanici(veren_adi), _ornek_kullanici(alan_adi), turler.get(tur_adi)
        if veren is None or yeni_sahip is None or tur is None or _hayvan_var_mi(veren, alanlar["ad"]):
            continue
        hayvan = _yeni_hayvan(veren, tur, alanlar, IlanDurumu.SAHIPLENDIRILDI, yayin_gun)
        hayvan.bitis_tarihi = zaman - timedelta(days=teslim_gun)
        db.session.flush()

        basvuru_gunu = zaman - timedelta(days=teslim_gun + 9)
        basvuru = SahiplendirmeBasvurusu(
            hayvan_id=hayvan.id, kullanici_id=yeni_sahip.id, sahip_id=veren.id,
            durum=BasvuruDurumu.ONAYLANDI, aciklama=basvuru_metni, ev_tipi="Bahçeli ev" if tur_adi == "Köpek" else "Daire",
            kvkk_onay_tarihi=basvuru_gunu, basvuru_tarihi=basvuru_gunu,
            degerlendiren_id=veren.id, degerlendirme_tarihi=basvuru_gunu + timedelta(days=2),
        )
        db.session.add(basvuru)
        db.session.flush()

        teslim = zaman - timedelta(days=teslim_gun)
        kayit = SahiplendirmeKaydi(
            hayvan_id=hayvan.id, basvuru_id=basvuru.id, veren_id=veren.id, kullanici_id=yeni_sahip.id,
            durum=SahiplendirmeDurumu.TAMAMLANDI, sahip_onay_tarihi=teslim - timedelta(hours=2),
            yeni_sahip_onay_tarihi=teslim, teslim_tarihi=teslim,
            sozlesme_surumu=SAHIPLENDIRME_SOZLESMESI_SURUMU, olusturma_tarihi=teslim - timedelta(hours=2),
            takip_7_gonderildi=True, takip_30_gonderildi=teslim_gun >= 30,
        )
        db.session.add(kayit)
        db.session.flush()
        db.session.add(SahiplendirmeGuncellemesi(
            kayit=kayit, yazan_id=yeni_sahip.id, tarih=teslim + timedelta(days=8), metin=guncelleme,
        ))
        yazdir(f"  + Örnek sahiplendirme eklendi: {alanlar['ad']} ({tur_adi}, yuvasını buldu)")
        eklenen += 1

    db.session.flush()
    return eklenen


def ornek_ilan_duzeltmeleri():
    """
    Örnek Duman ve Fındık ilanlarını fotoğraflarına uydurur (idempotent):
    Duman yetişkin bir British Shorthair, Fındık yavru bir Van kedisi.
    """
    duman = db.session.scalar(db.select(Hayvan).where(Hayvan.ad == "Duman", Hayvan.cins == "British Shorthair"))
    if duman is not None and (duman.dogum_tarihi is None or duman.dogum_tarihi > _ay_once(date.today(), 12)):
        duman.dogum_tarihi = _ay_once(date.today(), 36)
        duman.dogum_tarihi_tahmini = True
        duman.kisirlastirildi = True
        duman.sahiplendirme_nedeni = "Yeni ev sahibim evcil hayvan istemiyor; ay sonuna kadar yuva bulmam gerekiyor."
        duman.karakter_notu = "Sakin, uysal ve kucak seven bir erkek kedi."
    findik = db.session.scalar(db.select(Hayvan).where(Hayvan.ad == "Fındık", Hayvan.cins == "Van kedisi"))
    if findik is not None and (findik.dogum_tarihi is None or findik.dogum_tarihi < _ay_once(date.today(), 8)):
        findik.dogum_tarihi = _ay_once(date.today(), 5)
        findik.dogum_tarihi_tahmini = True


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
    asi_planini_uygula()
    yazdir("  + Aşı türleri ve türlere göre aşı karnesi listesi güncellendi")

    karabasi_kusa_cevir(yazdir)

    duman = db.session.scalar(db.select(Hayvan).where(Hayvan.ad == "Duman", Hayvan.cins.is_(None)))
    if duman is not None:
        duman.cins = "British Shorthair"
    ornek_ilan_duzeltmeleri()

    eklenen = ornek_ilanlari_ekle(yazdir)
    yazdir(f"  + {eklenen} örnek ilan / sahiplendirme eklendi")

    eklenen = sahiplendirme_deneyimlerini_tamamla()
    yazdir(f"  + {eklenen} sahiplendirme, yeni sahibin bakım deneyimine eklendi")
    db.session.commit()

    if fotograflar:
        eklenen = ornek_fotograflarini_ekle(yazdir)
        yazdir(f"  + {eklenen} örnek ilana fotoğraf eklendi")


def cli_komutunu_kaydet(app):
    @app.cli.command("guncelle")
    @click.option("--fotografsiz", is_flag=True, help="Örnek ilanlara fotoğraf ekleme.")
    def guncelle_komutu(fotografsiz):
        """Veritabanını yeni sürüme taşır (aşı planı, örnek ilanlar ve fotoğraflar)."""
        click.echo("PatiPortal güncelleniyor…")
        guncelle(fotograflar=not fotografsiz, yazdir=click.echo)
        click.echo("Tamamlandı.")
