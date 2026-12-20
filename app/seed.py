"""
Geliştirme ve demo ortamı için örnek veri (seed) – PatiPortal 2 (kurumsuz).

Kullanım:
    flask --app app:create_app seed
    flask --app app:create_app seed --sifirla      (sadece geliştirme/test ortamında)

Senaryo (örnek ilan fotoğrafları app/ornek_fotograflar/ klasöründen eklenir; --fotografsiz ile atlanır):
- Ayşe (Konya) ilan veriyor: Pamuk (yayında), Duman (acil), Pofuduk (tavşan, yayında), Fındık (rezerve,
  teslim onayı bekleniyor), Badem (kapatıldı). Zeynep'ten Boncuk'u, Mehmet'ten Karamel'i sahiplenmiş;
  Minnoş'u Mehmet'e sahiplendirmiş.
- Zeynep (İstanbul) ilan veriyor: Cıvıl (sultan papağanı, yayında), Melek (yayında),
  Boncuk (sahiplendirildi), Tarçın (taslak). Pamuk'a başvurmuş.
- Mehmet (Konya) başvuran: Fındık'a başvurusu onaylandı, buluşma kabul edildi; Cıvıl'a başvurdu.
  Paşa (köpek) ilanı yayında.
- Can (Ankara) yeni kullanıcı: Limon moderatör onayı bekliyor, ücretli satış ilanı reddedildi ve şikayet edildi.
- Yeni ilanlar moderatör onayından sonra yayına girer (bkz. config.ILAN_ONAYI_ATLA).
- Elif e-postasını henüz doğrulamamış (doğrulama token'ı var).
Aşı türleri ve türlere göre aşı karnesi listesi app/ornek_veri.py → ASI_PLANI'ndan gelir.
"""

from datetime import date, timedelta

import click

from app.extensions import db
from app.models import (
    Bildirim, BulusmaOnerisi, Degerlendirme, Engelleme, EpostaTokeni,
    Favori, Hayvan, HayvanAsisi, HayvanTuru, IslemKaydi, KaraListe, KayitliArama, Konusma,
    Kullanici, KullaniciDeneyimi, Mesaj, SahiplendirmeBasvurusu, SahiplendirmeGuncellemesi,
    SahiplendirmeKaydi, Sikayet, simdi,
)
from app.ornek_veri import (
    asi_planini_uygula, asi_turu, ornek_fotograflarini_ekle,
    ornek_ilanlari_ekle, sahiplendirme_deneyimlerini_tamamla,
)
from app.sabitler import (
    KULLANIM_SARTLARI_SURUMU, SAHIPLENDIRME_SOZLESMESI_SURUMU, AsiBeyani, BasvuruDurumu,
    BildirimTuru, BulusmaDurumu, Cinsiyet, HedefTuru, IlanDurumu, IletisimTercihi, Islem,
    KapanmaNedeni, MesajTuru, Rol, SahiplendirmeDurumu, SikayetDurumu, SikayetHedefi,
    SikayetNedeni, TokenTuru, Uyum,
)
from app.utils.crypto import email_ozeti, yeni_token

ILAN_SURESI_GUN = 60

# flask seed çıktısında gösterilen test hesapları
SEED_HESAPLARI = (
    ("Admin", "admin@patiportal.local", "Admin1234!"),
    ("Moderatör", "moderator@patiportal.local", "Moderator1234!"),
    ("Ayşe (ilan veren)", "ayse@patiportal.local", "Kullanici1234!"),
    ("Zeynep (ilan veren)", "zeynep@patiportal.local", "Kullanici1234!"),
    ("Mehmet (başvuran)", "mehmet@patiportal.local", "Kullanici1234!"),
    ("Can (yeni kullanıcı)", "can@patiportal.local", "Kullanici1234!"),
    ("Elif (e-posta doğrulanmamış)", "elif@patiportal.local", "Kullanici1234!"),
)


# ------------------------------------------------------------------ yardımcılar
def _ay_once(tarih, ay):
    toplam = tarih.year * 12 + (tarih.month - 1) - ay
    yil, ay_indeksi = divmod(toplam, 12)
    return date(yil, ay_indeksi + 1, min(tarih.day, 28))


def _kullanici(ad_soyad, email, sifre, rol=Rol.KULLANICI, telefon=None, sehir=None, ilce=None,
               hakkinda=None, onceden_hayvan_bakti=None, dogrulandi=True, zaman=None):
    zaman = zaman or simdi()
    k = Kullanici(
        ad_soyad=ad_soyad,
        email=email,
        rol=rol,
        sehir=sehir,
        ilce=ilce,
        hakkinda=hakkinda,
        onceden_hayvan_bakti=onceden_hayvan_bakti,
        eposta_dogrulandi=dogrulandi,
        eposta_dogrulama_tarihi=zaman if dogrulandi else None,
        kvkk_onay_tarihi=zaman,
        sartlar_surumu=KULLANIM_SARTLARI_SURUMU,
        sartlar_onay_tarihi=zaman,
        aktif=True,
        puan_sayisi=0,
    )
    k.telefon = telefon
    k.sifre_belirle(sifre)
    return k


def _ilan(sahip, tur, ad, durum, zaman, yayin_gun_once=None, **alanlar):
    """Yayına girmiş ilanlarda yayın ve bitiş tarihini doldurur."""
    hayvan = Hayvan(sahip=sahip, tur=tur, ad=ad, durum=durum, **alanlar)
    if yayin_gun_once is not None:
        hayvan.yayin_tarihi = zaman - timedelta(days=yayin_gun_once)
        hayvan.bitis_tarihi = hayvan.yayin_tarihi + timedelta(days=ILAN_SURESI_GUN)
    return hayvan


def _mesaj(konusma, gonderen, metin, zaman, tur=MesajTuru.METIN, okundu=True, uyari_var=False):
    mesaj = Mesaj(
        konusma=konusma, gonderen_id=gonderen.id if gonderen else None, tur=tur,
        metin=metin, okundu=okundu, uyari_var=uyari_var, tarih=zaman,
    )
    db.session.add(mesaj)
    konusma.son_mesaj_tarihi = zaman
    return mesaj


def _konusma(hayvan, kisi_1, kisi_2, zaman, basvuru=None):
    a, b = Konusma.sirala(kisi_1.id, kisi_2.id)
    konusma = Konusma(
        hayvan=hayvan, basvuru=basvuru, kullanici_a_id=a, kullanici_b_id=b, olusturma_tarihi=zaman
    )
    db.session.add(konusma)
    return konusma


# ------------------------------------------------------------------ ana fonksiyon
def veritabanini_doldur(sifirla=False):
    """Örnek verileri ekler. Veritabanında kullanıcı varsa hiçbir şey yapmaz ve False döner."""
    if sifirla:
        db.drop_all()
        db.create_all()

    if db.session.scalar(db.select(Kullanici.id).limit(1)) is not None:
        return False

    bugun = date.today()
    zaman = simdi()
    gun = lambda n: zaman - timedelta(days=n)  # noqa: E731

    # ---------------------------------------------------------- türler ve aşılar
    kedi, kopek, kus, tavsan = (HayvanTuru(ad=a) for a in ("Kedi", "Köpek", "Kuş", "Tavşan"))
    db.session.add_all([kedi, kopek, kus, tavsan])
    db.session.flush()
    asi_planini_uygula()  # türlere göre aşı karnesi (Kedi, Köpek, Kuş, Tavşan)
    kedi_karma = asi_turu("Kedi Karma (FVRCP)")
    kopek_karma = asi_turu("Köpek Karma (DHPPi+L)")
    kuduz = asi_turu("Kuduz")
    ic_parazit = asi_turu("İç Parazit")
    dis_parazit = asi_turu("Dış Parazit")

    # ---------------------------------------------------------- kullanıcılar
    admin = _kullanici("Sistem Yöneticisi", "admin@patiportal.local", "Admin1234!", Rol.ADMIN,
                       telefon="05550000001", zaman=gun(120))
    moderator = _kullanici("Selin Moderatör", "moderator@patiportal.local", "Moderator1234!", Rol.MODERATOR,
                           telefon="05550000002", zaman=gun(120))
    ayse = _kullanici(
        "Ayşe Yılmaz", "ayse@patiportal.local", "Kullanici1234!", telefon="05551112233",
        sehir="Konya", ilce="Selçuklu", onceden_hayvan_bakti=True, zaman=gun(90),
        hakkinda="Bahçeli evde yaşıyorum, sokaktan aldığım kedilere yuva arıyorum.",
    )
    zeynep = _kullanici(
        "Zeynep Kaya", "zeynep@patiportal.local", "Kullanici1234!", telefon="05552223344",
        sehir="İstanbul", ilce="Kadıköy", onceden_hayvan_bakti=False, zaman=gun(80),
        hakkinda="Daireye taşındığım için köpeğime bahçeli bir yuva arıyorum.",
    )
    mehmet = _kullanici(
        "Mehmet Demir", "mehmet@patiportal.local", "Kullanici1234!", telefon="05553334455",
        sehir="Konya", ilce="Meram", onceden_hayvan_bakti=True, zaman=gun(60),
        hakkinda="Evden çalışıyorum, gün boyu evdeyim. Çocukluğumdan beri hayvanlarla büyüdüm.",
    )
    can = _kullanici(
        "Can Öztürk", "can@patiportal.local", "Kullanici1234!", telefon="05554445566",
        sehir="Ankara", ilce="Çankaya", onceden_hayvan_bakti=True, zaman=gun(5),
    )
    elif_ = _kullanici(
        "Elif Şahin", "elif@patiportal.local", "Kullanici1234!", telefon="05555556677",
        sehir="İzmir", ilce="Bornova", dogrulandi=False, zaman=gun(1),
    )
    db.session.add_all([admin, moderator, ayse, zeynep, mehmet, can, elif_])
    db.session.add_all([
        KullaniciDeneyimi(kullanici=ayse, hayvan_turu=kedi, sure_ay=48, hala_yaninda=True,
                          aciklama="İki kedim var, ikisi de kısırlaştırılmış."),
        KullaniciDeneyimi(kullanici=mehmet, hayvan_turu=kopek, sure_ay=36, hala_yaninda=False,
                          aciklama="Ailemin köpeğine yıllarca baktım."),
        KullaniciDeneyimi(kullanici=mehmet, hayvan_turu=kedi, sure_ay=12, hala_yaninda=False),
        KullaniciDeneyimi(kullanici=can, diger_tur="Hamster", sure_ay=18, hala_yaninda=True),
        # Tamamlanan sahiplendirme: Boncuk, Ayşe'nin bakım deneyimine eklenir
        KullaniciDeneyimi(kullanici=ayse, hayvan_turu=kopek, sure_ay=1, hala_yaninda=True,
                          aciklama="PatiPortal'dan sahiplendi: Boncuk (Terrier kırması)"),
    ])
    db.session.flush()  # konuşmalar için kullanıcı id'leri gerekiyor

    # ---------------------------------------------------------- ilanlar
    pamuk = _ilan(
        ayse, kedi, "Pamuk", IlanDurumu.YAYINDA, zaman, yayin_gun_once=10,
        cins="Tekir", cinsiyet=Cinsiyet.DISI, dogum_tarihi=_ay_once(bugun, 24), dogum_tarihi_tahmini=True,
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.EVET,
        sehir="Konya", ilce="Selçuklu", saglik_durumu="Sağlıklı, düzenli veteriner kontrolünde.",
        karakter_notu="Sakin, kucağa gelmeyi seven bir kedi.",
        sahiplendirme_nedeni="Sokaktan aldım, evimde yeterli yer yok.",
        ev_ortami_notu="Balkonu filelenmiş bir ev arıyorum.",
        iletisim_tercihi=IletisimTercihi.MESAJ_VE_TELEFON, goruntulenme_sayisi=134,
    )
    duman = _ilan(
        ayse, kedi, "Duman", IlanDurumu.YAYINDA, zaman, yayin_gun_once=3,
        cins="British Shorthair", cinsiyet=Cinsiyet.ERKEK, dogum_tarihi=_ay_once(bugun, 36), dogum_tarihi_tahmini=True,
        kisirlastirildi=True, asi_beyani=AsiBeyani.EKSIK, sehir="Konya", ilce="Selçuklu", acil=True,
        sahiplendirme_nedeni="Yeni ev sahibim evcil hayvan istemiyor; ay sonuna kadar yuva bulmam gerekiyor.",
        karakter_notu="Sakin, uysal ve kucak seven bir erkek kedi.", goruntulenme_sayisi=58,
    )
    findik = _ilan(
        ayse, kedi, "Fındık", IlanDurumu.REZERVE, zaman, yayin_gun_once=25,
        cins="Van kedisi", cinsiyet=Cinsiyet.DISI, dogum_tarihi=_ay_once(bugun, 5), dogum_tarihi_tahmini=True,
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, sehir="Konya", ilce="Selçuklu",
        sahiplendirme_nedeni="Alerji nedeniyle bakamıyoruz.", goruntulenme_sayisi=210,
    )
    badem = _ilan(
        ayse, tavsan, "Badem", IlanDurumu.KAPATILDI, zaman, yayin_gun_once=70,
        cinsiyet=Cinsiyet.BILINMIYOR, sehir="Konya", ilce="Selçuklu",
        kapanma_nedeni=KapanmaNedeni.SAHIBI_KAPATTI, goruntulenme_sayisi=40,
    )
    civil = _ilan(
        zeynep, kus, "Cıvıl", IlanDurumu.YAYINDA, zaman, yayin_gun_once=15,
        cins="Sultan papağanı", cinsiyet=Cinsiyet.ERKEK, dogum_tarihi=_ay_once(bugun, 30),
        dogum_tarihi_tahmini=True, asi_beyani=AsiBeyani.TAM,
        uyum_cocuk=Uyum.EVET, uyum_diger_hayvan=Uyum.BILINMIYOR, sehir="İstanbul", ilce="Kadıköy",
        saglik_durumu="Sağlıklı, tüyleri parlak. Düzenli veteriner kontrolünde.",
        karakter_notu="Islık çalmayı ve omuza konmayı seven, insana alışkın bir sultan papağanı.",
        sahiplendirme_nedeni="Yurt dışına taşınıyorum, yanımda götüremiyorum.",
        ev_ortami_notu="Geniş kafesi ve oyuncaklarıyla birlikte veriyorum; gün içinde kafes dışında vakit geçirebileceği bir ev arıyorum.",
        goruntulenme_sayisi=95,
    )
    boncuk = _ilan(
        zeynep, kopek, "Boncuk", IlanDurumu.SAHIPLENDIRILDI, zaman, yayin_gun_once=45,
        cins="Terrier kırması", cinsiyet=Cinsiyet.DISI, dogum_tarihi=_ay_once(bugun, 60),
        kisirlastirildi=True, asi_beyani=AsiBeyani.TAM, sehir="İstanbul", ilce="Kadıköy",
        goruntulenme_sayisi=310,
    )
    tarcin = _ilan(
        zeynep, kedi, "Tarçın", IlanDurumu.TASLAK, zaman,
        cinsiyet=Cinsiyet.ERKEK, sehir="İstanbul", ilce="Kadıköy",
    )
    limon = _ilan(  # yeni ilan: moderatör onayı bekliyor
        can, kus, "Limon", IlanDurumu.ONAY_BEKLIYOR, zaman,
        cins="Muhabbet kuşu", cinsiyet=Cinsiyet.ERKEK, dogum_tarihi=_ay_once(bugun, 8),
        sehir="Ankara", ilce="Çankaya", sahiplendirme_nedeni="Taşınıyorum.",
    )
    satilik = _ilan(
        can, kopek, "Golden yavru", IlanDurumu.REDDEDILDI, zaman,
        cins="Golden Retriever", cinsiyet=Cinsiyet.BILINMIYOR, sehir="Ankara", ilce="Çankaya",
        sahiplendirme_nedeni="Yavrular 5.000 TL, kapora ile ayırtılır.",
        moderator=moderator, moderasyon_notu="Ücretli satış ilanları yasaktır.",
    )
    db.session.add_all([pamuk, duman, findik, badem, civil, boncuk, tarcin, limon, satilik])

    # ---------------------------------------------------------- aşı kayıtları
    def asi(hayvan, tur, gun_once, aralik, yer="Selçuklu Veteriner Kliniği"):
        uygulama = bugun - timedelta(days=gun_once)
        return HayvanAsisi(
            hayvan=hayvan, asi_turu=tur, uygulama_tarihi=uygulama, uygulayan_yer=yer,
            sonraki_tarih=uygulama + timedelta(days=aralik) if aralik else None, giren_id=hayvan.sahip.id,
        )

    db.session.add_all([
        asi(pamuk, kedi_karma, 100, 365),
        asi(pamuk, kuduz, 100, 365),
        asi(pamuk, ic_parazit, 85, 90),             # 5 gün sonra: "yaklaşıyor"
        asi(duman, ic_parazit, 2, 90),
        asi(findik, kedi_karma, 60, 365),
        asi(findik, kuduz, 45, 365),
        asi(findik, ic_parazit, 30, 90),
        asi(civil, ic_parazit, 40, 180, yer="Kadıköy Hayvan Hastanesi"),
        asi(civil, dis_parazit, 40, 90, yer="Kadıköy Hayvan Hastanesi"),
        asi(boncuk, kuduz, 150, 365, yer="Kadıköy Hayvan Hastanesi"),
        asi(boncuk, kopek_karma, 150, 365, yer="Kadıköy Hayvan Hastanesi"),
    ])
    db.session.flush()

    # ---------------------------------------------------------- başvurular
    def basvuru(hayvan, kisi, durum, gun_once, aciklama, **alanlar):
        b = SahiplendirmeBasvurusu(
            hayvan=hayvan, kullanici=kisi, sahip_id=hayvan.sahip.id, durum=durum,
            aciklama=aciklama, kvkk_onay_tarihi=gun(gun_once), basvuru_tarihi=gun(gun_once), **alanlar,
        )
        if durum in (BasvuruDurumu.ONAYLANDI, BasvuruDurumu.REDDEDILDI):
            b.degerlendiren_id = hayvan.sahip.id
            b.degerlendirme_tarihi = gun(max(gun_once - 2, 0))
        db.session.add(b)
        return b

    pamuk_zeynep = basvuru(
        pamuk, zeynep, BasvuruDurumu.BEKLEMEDE, 2,
        "Pamuk'un fotoğraflarını görünce çok sevdim, filelenmiş balkonlu bir evde yaşıyorum.",
        ev_tipi="Daire", evde_cocuk_var=False, evde_baska_hayvan_var=False,
    )
    basvuru(
        pamuk, can, BasvuruDurumu.GERI_CEKILDI, 4, "Kedi sahiplenmek istiyorum, evim uygun.",
        ev_tipi="Daire",
    )
    civil_mehmet = basvuru(
        civil, mehmet, BasvuruDurumu.BEKLEMEDE, 1,
        "Evden çalışıyorum, Cıvıl gün boyu yalnız kalmaz. Geniş ve aydınlık bir salonum var.",
        ev_tipi="Daire", evde_cocuk_var=True, evde_baska_hayvan_var=False,
    )
    findik_mehmet = basvuru(
        findik, mehmet, BasvuruDurumu.ONAYLANDI, 12,
        "Evden çalıştığım için Fındık'la gün boyu ilgilenebilirim.",
        ev_tipi="Daire", evde_cocuk_var=True, evde_baska_hayvan_var=False,
    )
    basvuru(
        findik, can, BasvuruDurumu.ILAN_KAPANDI, 11, "Fındık'a yuva olmak isterim.",
        ev_tipi="Daire", otomatik_kapanma_nedeni="İlan başkasına verildi",
    )
    boncuk_ayse = basvuru(
        boncuk, ayse, BasvuruDurumu.ONAYLANDI, 30,
        "Bahçeli evimde Boncuk rahat eder, kedilerim köpeklere alışık.",
        ev_tipi="Bahçeli ev", evde_cocuk_var=False, evde_baska_hayvan_var=True,
    )
    db.session.flush()

    # ---------------------------------------------------------- sahiplendirme kayıtları
    boncuk_kayit = SahiplendirmeKaydi(
        hayvan=boncuk, basvuru=boncuk_ayse, veren_id=zeynep.id, kullanici_id=ayse.id,
        durum=SahiplendirmeDurumu.TAMAMLANDI, sahip_onay_tarihi=gun(21), yeni_sahip_onay_tarihi=gun(20),
        teslim_tarihi=gun(20), sozlesme_surumu=SAHIPLENDIRME_SOZLESMESI_SURUMU,
        teslim_notu="Kadıköy sahilde teslim edildi.", takip_7_gonderildi=True, olusturma_tarihi=gun(21),
    )
    findik_kayit = SahiplendirmeKaydi(  # Ayşe "teslim ettim" dedi, Mehmet'in onayı bekleniyor
        hayvan=findik, basvuru=findik_mehmet, veren_id=ayse.id, kullanici_id=mehmet.id,
        durum=SahiplendirmeDurumu.ONAY_BEKLIYOR, sahip_onay_tarihi=gun(1),
        sozlesme_surumu=SAHIPLENDIRME_SOZLESMESI_SURUMU, olusturma_tarihi=gun(1),
    )
    db.session.add_all([boncuk_kayit, findik_kayit])
    db.session.flush()
    db.session.add(SahiplendirmeGuncellemesi(
        kayit=boncuk_kayit, yazan_id=ayse.id, tarih=gun(13),
        metin="Boncuk evine çok çabuk alıştı, kedilerle de arkadaş oldular.",
    ))
    db.session.add_all([
        Degerlendirme(kayit_id=boncuk_kayit.id, degerlendiren_id=ayse.id, degerlendirilen_id=zeynep.id,
                      puan=5, yorum="Çok ilgili ve dürüst bir ilan sahibiydi.", tarih=gun(19)),
        Degerlendirme(kayit_id=boncuk_kayit.id, degerlendiren_id=zeynep.id, degerlendirilen_id=ayse.id,
                      puan=5, yorum="Boncuk'u gönül rahatlığıyla teslim ettim.", tarih=gun(19)),
    ])
    for kisi in (ayse, zeynep):
        kisi.puan_ortalamasi, kisi.puan_sayisi = 5.0, 1

    # ---------------------------------------------------------- konuşmalar ve mesajlar
    k_findik = _konusma(findik, ayse, mehmet, gun(12), basvuru=findik_mehmet)
    _mesaj(k_findik, mehmet, "Merhaba, Fındık'a başvurdum. Kendisi tuvalet eğitimli mi?", gun(12))
    _mesaj(k_findik, ayse, "Merhaba Mehmet Bey, evet kum kabını kullanıyor.", gun(12) + timedelta(hours=2))
    _mesaj(k_findik, None, "Başvuru onaylandı. Artık iletişim bilgileriniz karşılıklı görünür.",
           gun(10), tur=MesajTuru.SISTEM)
    oneri_mesaji = _mesaj(k_findik, ayse, "Cumartesi öğleden sonra buluşabilir miyiz?", gun(9),
                          tur=MesajTuru.BULUSMA_ONERISI)
    _mesaj(k_findik, mehmet, "Olur, görüşmek üzere.", gun(9) + timedelta(hours=1))
    _mesaj(k_findik, None, "Ayşe teslimi onayladı. Teslim aldıysanız siz de onaylayın.",
           gun(1), tur=MesajTuru.SISTEM, okundu=False)
    db.session.flush()
    db.session.add(BulusmaOnerisi(
        konusma_id=k_findik.id, mesaj=oneri_mesaji, oneren_id=ayse.id,
        tarih_saat=gun(2).replace(hour=14, minute=0, second=0, microsecond=0),
        yer="Kent Plaza AVM girişi, Selçuklu", not_metni="Taşıma çantasını ben getireceğim.",
        durum=BulusmaDurumu.KABUL_EDILDI, yanit_tarihi=gun(9) + timedelta(hours=1),
    ))

    k_pamuk = _konusma(pamuk, ayse, zeynep, gun(2), basvuru=pamuk_zeynep)
    _mesaj(k_pamuk, zeynep, "Merhaba, Pamuk diğer kedilerle anlaşır mı?", gun(2))
    _mesaj(k_pamuk, zeynep, "Bu arada isterseniz 0555 222 33 44'ten de arayabilirsiniz.",
           gun(2) + timedelta(minutes=5), okundu=False, uyari_var=True)  # onaydan önce telefon paylaşımı

    k_civil = _konusma(civil, zeynep, mehmet, gun(1), basvuru=civil_mehmet)
    _mesaj(k_civil, mehmet, "Cıvıl'ı hafta sonu görmeye gelebilir miyim?", gun(1), okundu=False)

    k_boncuk = _konusma(boncuk, ayse, zeynep, gun(32), basvuru=boncuk_ayse)
    _mesaj(k_boncuk, ayse, "Boncuk için başvurdum, sorularınız varsa yanıtlarım.", gun(30))
    _mesaj(k_boncuk, zeynep, "Teşekkürler, başvurunuzu onayladım.", gun(28))
    k_boncuk.kapanma_tarihi = gun(20)  # sahiplendirme tamamlandı; 1 yıl sonra mesajlar silinir
    db.session.flush()  # bildirimler konuşma id'lerini kullanıyor

    # ---------------------------------------------------------- favoriler, aramalar, engelleme
    db.session.add_all([
        Favori(kullanici_id=mehmet.id, hayvan=pamuk, tarih=gun(5)),
        Favori(kullanici_id=mehmet.id, hayvan=civil, tarih=gun(4)),
        Favori(kullanici_id=zeynep.id, hayvan=duman, tarih=gun(2)),
    ])
    arama = KayitliArama(kullanici_id=mehmet.id, ad="Konya'da kedi", son_bildirim_tarihi=gun(3))
    arama.filtre = {"sehir": "Konya", "tur_id": kedi.id}
    db.session.add(arama)
    db.session.add(Engelleme(engelleyen_id=zeynep.id, engellenen_id=can.id, tarih=gun(3)))

    # ---------------------------------------------------------- moderasyon
    db.session.add(Sikayet(
        bildiren_id=zeynep.id, hedef_tur=SikayetHedefi.ILAN, hedef_id=satilik.id,
        neden=SikayetNedeni.SATIS_UCRET, aciklama="İlanda yavrular için ücret ve kapora isteniyor.",
        durum=SikayetDurumu.SONUCLANDI, ilgilenen_id=moderator.id,
        karar="İlan reddedildi, kullanıcı uyarıldı.", karar_tarihi=gun(3), tarih=gun(4),
    ))
    db.session.add(KaraListe(
        email_hash=email_ozeti("dolandirici@ornek.com"), neden="Kapora isteyen sahte ilanlar.",
        ekleyen_id=admin.id, tarih=gun(30),
    ))
    _, token_ozeti = yeni_token()
    db.session.add(EpostaTokeni(
        kullanici=elif_, tur=TokenTuru.DOGRULAMA, token_hash=token_ozeti, son_kullanma=zaman + timedelta(hours=48),
    ))

    # ---------------------------------------------------------- bildirimler
    def bildirim(kisi, tur, baslik, hedef_tur, hedef_id, okundu=False, gun_once=0):
        db.session.add(Bildirim(
            kullanici_id=kisi.id, tur=tur, baslik=baslik, hedef_tur=hedef_tur, hedef_id=hedef_id,
            okundu=okundu, tarih=gun(gun_once),
        ))

    bildirim(ayse, BildirimTuru.YENI_BASVURU, "Pamuk için yeni bir başvuru var", HedefTuru.BASVURU, pamuk_zeynep.id, gun_once=2)
    bildirim(ayse, BildirimTuru.YENI_MESAJ, "Zeynep size mesaj gönderdi", HedefTuru.KONUSMA, k_pamuk.id, gun_once=2)
    bildirim(mehmet, BildirimTuru.BASVURU_ONAYLANDI, "Fındık için başvurunuz onaylandı",
             HedefTuru.BASVURU, findik_mehmet.id, okundu=True, gun_once=10)
    bildirim(mehmet, BildirimTuru.TESLIM_ONAYI_BEKLENIYOR, "Fındık'ı teslim aldıysanız onaylayın",
             HedefTuru.SAHIPLENDIRME, findik_kayit.id, gun_once=1)
    bildirim(zeynep, BildirimTuru.YENI_MESAJ, "Mehmet size mesaj gönderdi", HedefTuru.KONUSMA, k_civil.id, gun_once=1)
    bildirim(zeynep, BildirimTuru.YENI_DEGERLENDIRME, "Ayşe sizi değerlendirdi", HedefTuru.KULLANICI,
             zeynep.id, okundu=True, gun_once=19)
    bildirim(can, BildirimTuru.BASVURU_KAPANDI, "Fındık başka bir aileye verildi", HedefTuru.HAYVAN, findik.id, gun_once=10)
    bildirim(can, BildirimTuru.ILAN_REDDEDILDI, "İlanınız yayına alınmadı", HedefTuru.HAYVAN, satilik.id, gun_once=3)

    # ---------------------------------------------------------- işlem kayıtları
    db.session.add_all([
        IslemKaydi(kullanici_id=moderator.id, islem_turu=str(Islem.ILAN_REDDEDILDI), hedef_tablo="hayvanlar",
                   hedef_id=satilik.id, detay="Ücretli satış ilanı", tarih=gun(3)),
        IslemKaydi(kullanici_id=moderator.id, islem_turu=str(Islem.SIKAYET_SONUCLANDI), hedef_tablo="sikayetler",
                   detay="Satış şikayeti sonuçlandı", tarih=gun(3)),
        IslemKaydi(kullanici_id=zeynep.id, islem_turu=str(Islem.SAHIPLENDIRME_TAMAMLANDI),
                   hedef_tablo="sahiplendirme_kayitlari", hedef_id=boncuk_kayit.id, tarih=gun(20)),
        IslemKaydi(kullanici_id=admin.id, islem_turu=str(Islem.KARA_LISTEYE_EKLENDI), hedef_tablo="kara_liste",
                   detay="Seed verisi", tarih=gun(30)),
    ])

    db.session.commit()

    # Yayındaki diğer örnek ilanlar (Melek, Paşa, Pofuduk) ve yuvasını bulan hayvanlar (Minnoş, Karamel)
    ornek_ilanlari_ekle(yazdir=lambda *_: None)
    sahiplendirme_deneyimlerini_tamamla()
    db.session.commit()
    return True


def ornek_fotograflari_ekle(yazdir=print):
    """Örnek ilanlara app/ornek_fotograflar/ klasöründen fotoğraf ekler."""
    ornek_fotograflarini_ekle(yazdir)


def cli_komutlarini_kaydet(app):
    from app.ornek_veri import cli_komutunu_kaydet

    cli_komutunu_kaydet(app)  # flask guncelle

    @app.cli.command("seed")
    @click.option("--sifirla", is_flag=True, help="Tabloları sıfırlayıp örnek verileri yeniden yükler.")
    @click.option("--fotografsiz", is_flag=True, help="Örnek ilanlara fotoğraf ekleme.")
    def seed_komutu(sifirla, fotografsiz):
        """Geliştirme ortamı için örnek veritabanı kayıtlarını oluşturur."""
        if sifirla and not (app.debug or app.testing):
            raise click.ClickException("Canlı (production) ortamda --sifirla kullanılamaz.")

        if not veritabanini_doldur(sifirla=sifirla):
            click.echo("Veritabanında zaten kayıt var. Yeniden yüklemek için --sifirla kullanın.")
            return

        if not fotografsiz:
            click.echo("Örnek ilan fotoğrafları ekleniyor…")
            ornek_fotograflari_ekle(click.echo)
        click.echo("Örnek veriler başarıyla yüklendi. Test hesapları:")
        for rol, email, sifre in SEED_HESAPLARI:
            click.echo(f"  {rol:<30} {email:<30} / {sifre}")
