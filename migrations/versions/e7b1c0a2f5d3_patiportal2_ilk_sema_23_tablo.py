"""PatiPortal 2 ilk şema: kurumsuz, kullanıcıdan kullanıcıya sahiplendirme (23 tablo)

Saklanacak gerçek veri olmadığı için eski migration zinciri (kurumlu 16 tablo) silindi;
şema bu dosyayla sıfırdan kurulur. Kısıt adları app/extensions.py → ISIM_KURALI ile aynıdır,
bu yüzden modeller ile bu dosya birebir eşleşir (bkz. tests/veritabani/test_migration.py).

Enum değerleri buraya bilerek düz metin olarak yazıldı: migration, app/sabitler.py sonradan
değişse bile o günkü şemayı anlatmalıdır.

Revision ID: e7b1c0a2f5d3
Revises:
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op

revision = "e7b1c0a2f5d3"
down_revision = None
branch_labels = None
depends_on = None


def _enum(*degerler):
    """Modellerdeki enum_tipi() ile aynı: düz VARCHAR(20), veritabanı enum'u ve CHECK yok."""
    return sa.Enum(*degerler, native_enum=False, length=20)


def _fk(tablo, sutun, hedef, ondelete=None, ad=None):
    return sa.ForeignKeyConstraint(
        [sutun], [f"{hedef}.id"], ondelete=ondelete,
        name=op.f(ad or f"fk_{tablo}_{sutun}_{hedef}"),
    )


def _pk(tablo, *sutunlar):
    return sa.PrimaryKeyConstraint(*(sutunlar or ("id",)), name=op.f(f"pk_{tablo}"))


def _uq(tablo, *sutunlar):
    return sa.UniqueConstraint(*sutunlar, name=op.f(f"uq_{tablo}_{'_'.join(sutunlar)}"))


def _ck(tablo, ad, kosul):
    return sa.CheckConstraint(kosul, name=op.f(f"ck_{tablo}_{ad}"))


def _ix(tablo, *sutunlar, ad=None, unique=False, **kwargs):
    op.create_index(op.f(ad or f"ix_{tablo}_{sutunlar[0]}"), tablo, list(sutunlar), unique=unique, **kwargs)


def _id():
    return sa.Column("id", sa.Integer(), nullable=False)


def _tarih(ad, zorunlu=True):
    return sa.Column(ad, sa.DateTime(), nullable=not zorunlu)


def _bool(ad, zorunlu=True):
    return sa.Column(ad, sa.Boolean(), nullable=not zorunlu)


def upgrade():
    # ============================================================ bağımsız tablolar
    op.create_table(
        "kullanicilar",
        _id(),
        sa.Column("ad_soyad", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("telefon", sa.Text(), nullable=True),
        sa.Column("sifre_hash", sa.String(length=255), nullable=False),
        sa.Column("rol", _enum("kullanici", "moderator", "admin"), nullable=False),
        sa.Column("sehir", sa.String(length=50), nullable=True),
        sa.Column("ilce", sa.String(length=50), nullable=True),
        sa.Column("hakkinda", sa.Text(), nullable=True),
        sa.Column("profil_foto", sa.String(length=64), nullable=True),
        _bool("onceden_hayvan_bakti", zorunlu=False),
        sa.Column("telefon_gorunurluk", _enum("onaydan_sonra", "gizli"), nullable=False),
        _bool("eposta_dogrulandi"),
        _tarih("eposta_dogrulama_tarihi", zorunlu=False),
        _tarih("kvkk_onay_tarihi"),
        sa.Column("sartlar_surumu", sa.String(length=20), nullable=False),
        _tarih("sartlar_onay_tarihi"),
        _bool("aktif"),
        _bool("askiya_alindi"),
        sa.Column("askiya_nedeni", sa.Text(), nullable=True),
        _tarih("askiya_alinma_tarihi", zorunlu=False),
        sa.Column("puan_ortalamasi", sa.Float(), nullable=True),
        sa.Column("puan_sayisi", sa.Integer(), nullable=False),
        _tarih("son_giris", zorunlu=False),
        _tarih("olusturma_tarihi"),
        _pk("kullanicilar"),
    )
    _ix("kullanicilar", "email", unique=True)

    op.create_table(
        "hayvan_turleri",
        _id(),
        sa.Column("ad", sa.String(length=30), nullable=False),
        _pk("hayvan_turleri"),
        _uq("hayvan_turleri", "ad"),
    )

    op.create_table(
        "asi_turleri",
        _id(),
        sa.Column("ad", sa.String(length=50), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=True),
        _pk("asi_turleri"),
        _uq("asi_turleri", "ad"),
    )

    # ============================================================ kullanıcıya bağlı tablolar
    op.create_table(
        "kullanici_deneyimleri",
        _id(),
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("hayvan_turu_id", sa.Integer(), nullable=True),
        sa.Column("diger_tur", sa.String(length=30), nullable=True),
        sa.Column("sure_ay", sa.Integer(), nullable=False),
        _bool("hala_yaninda"),
        sa.Column("aciklama", sa.String(length=300), nullable=True),
        _tarih("olusturma_tarihi"),
        _pk("kullanici_deneyimleri"),
        _fk("kullanici_deneyimleri", "kullanici_id", "kullanicilar", "CASCADE"),
        _fk("kullanici_deneyimleri", "hayvan_turu_id", "hayvan_turleri"),
        _ck("kullanici_deneyimleri", "tur_veya_diger_tur", "(hayvan_turu_id IS NULL) <> (diger_tur IS NULL)"),
        _ck("kullanici_deneyimleri", "sure_ay_araligi", "sure_ay BETWEEN 1 AND 600"),
    )
    _ix("kullanici_deneyimleri", "kullanici_id")

    op.create_table(
        "eposta_tokenlari",
        _id(),
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("tur", _enum("dogrulama", "sifre_sifirlama"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        _tarih("son_kullanma"),
        _tarih("kullanildi", zorunlu=False),
        _tarih("olusturma_tarihi"),
        _pk("eposta_tokenlari"),
        _fk("eposta_tokenlari", "kullanici_id", "kullanicilar", "CASCADE"),
        _uq("eposta_tokenlari", "token_hash"),
    )
    _ix("eposta_tokenlari", "kullanici_id")

    op.create_table(
        "engellemeler",
        sa.Column("engelleyen_id", sa.Integer(), nullable=False),
        sa.Column("engellenen_id", sa.Integer(), nullable=False),
        _tarih("tarih"),
        _pk("engellemeler", "engelleyen_id", "engellenen_id"),
        _fk("engellemeler", "engelleyen_id", "kullanicilar", "CASCADE"),
        _fk("engellemeler", "engellenen_id", "kullanicilar", "CASCADE"),
        _ck("engellemeler", "kendini_engelleyemez", "engelleyen_id <> engellenen_id"),
    )
    _ix("engellemeler", "engellenen_id")

    op.create_table(
        "kara_liste",
        _id(),
        sa.Column("email_hash", sa.String(length=64), nullable=False),
        sa.Column("neden", sa.Text(), nullable=True),
        sa.Column("ekleyen_id", sa.Integer(), nullable=True),
        _tarih("tarih"),
        _pk("kara_liste"),
        _fk("kara_liste", "ekleyen_id", "kullanicilar", "SET NULL"),
        _uq("kara_liste", "email_hash"),
    )

    op.create_table(
        "bildirimler",
        _id(),
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("tur", sa.String(length=40), nullable=False),
        sa.Column("baslik", sa.String(length=150), nullable=False),
        sa.Column("metin", sa.String(length=500), nullable=True),
        sa.Column("hedef_tur", sa.String(length=30), nullable=True),
        sa.Column("hedef_id", sa.Integer(), nullable=True),
        _bool("okundu"),
        _bool("eposta_gonderildi"),
        _tarih("tarih"),
        _pk("bildirimler"),
        _fk("bildirimler", "kullanici_id", "kullanicilar", "CASCADE"),
    )
    _ix("bildirimler", "kullanici_id", "okundu", "tarih", ad="ix_bildirimler_kullanici_okundu_tarih")

    op.create_table(
        "sikayetler",
        _id(),
        sa.Column("bildiren_id", sa.Integer(), nullable=True),
        sa.Column("hedef_tur", _enum("ilan", "kullanici", "mesaj"), nullable=False),
        sa.Column("hedef_id", sa.Integer(), nullable=False),
        sa.Column(
            "neden",
            _enum("satis_ucret", "sahte_ilan", "kotu_muamele", "taciz", "spam", "diger"),
            nullable=False,
        ),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("durum", _enum("acik", "inceleniyor", "sonuclandi", "reddedildi"), nullable=False),
        sa.Column("ilgilenen_id", sa.Integer(), nullable=True),
        sa.Column("karar", sa.Text(), nullable=True),
        _tarih("karar_tarihi", zorunlu=False),
        _tarih("tarih"),
        _pk("sikayetler"),
        _fk("sikayetler", "bildiren_id", "kullanicilar", "SET NULL"),
        _fk("sikayetler", "ilgilenen_id", "kullanicilar", "SET NULL"),
    )
    _ix("sikayetler", "hedef_tur", "hedef_id", ad="ix_sikayetler_hedef")
    _ix("sikayetler", "durum", "tarih", ad="ix_sikayetler_durum_tarih")

    op.create_table(
        "islem_kayitlari",
        _id(),
        sa.Column("kullanici_id", sa.Integer(), nullable=True),
        sa.Column("islem_turu", sa.String(length=50), nullable=False),
        sa.Column("hedef_tablo", sa.String(length=50), nullable=True),
        sa.Column("hedef_id", sa.Integer(), nullable=True),
        sa.Column("detay", sa.Text(), nullable=True),
        sa.Column("ip_adresi", sa.String(length=45), nullable=True),
        _tarih("tarih"),
        _pk("islem_kayitlari"),
        _fk("islem_kayitlari", "kullanici_id", "kullanicilar", "SET NULL"),
    )
    _ix("islem_kayitlari", "islem_turu")
    _ix("islem_kayitlari", "tarih")

    op.create_table(
        "kayitli_aramalar",
        _id(),
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("ad", sa.String(length=100), nullable=True),
        sa.Column("filtre_json", sa.Text(), nullable=False),
        _bool("bildirim_istiyor"),
        _tarih("son_bildirim_tarihi", zorunlu=False),
        _tarih("olusturma_tarihi"),
        _pk("kayitli_aramalar"),
        _fk("kayitli_aramalar", "kullanici_id", "kullanicilar", "CASCADE"),
    )
    _ix("kayitli_aramalar", "kullanici_id")

    # ============================================================ ilan ve aşı
    op.create_table(
        "hayvanlar",
        _id(),
        sa.Column("sahip_id", sa.Integer(), nullable=False),
        sa.Column("ad", sa.String(length=50), nullable=False),
        sa.Column("tur_id", sa.Integer(), nullable=False),
        sa.Column("cins", sa.String(length=50), nullable=True),
        sa.Column("cinsiyet", _enum("erkek", "disi", "bilinmiyor"), nullable=False),
        sa.Column("dogum_tarihi", sa.Date(), nullable=True),
        _bool("dogum_tarihi_tahmini"),
        sa.Column("saglik_durumu", sa.Text(), nullable=True),
        sa.Column("karakter_notu", sa.Text(), nullable=True),
        _bool("kisirlastirildi"),
        sa.Column("asi_beyani", _enum("tam", "eksik", "bilinmiyor"), nullable=False),
        sa.Column("uyum_cocuk", _enum("evet", "hayir", "bilinmiyor"), nullable=False),
        sa.Column("uyum_diger_hayvan", _enum("evet", "hayir", "bilinmiyor"), nullable=False),
        sa.Column("sehir", sa.String(length=50), nullable=False),
        sa.Column("ilce", sa.String(length=50), nullable=True),
        sa.Column("sahiplendirme_nedeni", sa.Text(), nullable=True),
        sa.Column("ev_ortami_notu", sa.Text(), nullable=True),
        _bool("acil"),
        sa.Column("iletisim_tercihi", _enum("sadece_mesaj", "mesaj_ve_telefon"), nullable=False),
        sa.Column(
            "durum",
            _enum("taslak", "onay_bekliyor", "yayinda", "rezerve", "sahiplendirildi", "kapatildi", "reddedildi"),
            nullable=False,
        ),
        sa.Column("kapanma_nedeni", _enum("sahibi_kapatti", "sure_doldu", "moderator_kaldirdi"), nullable=True),
        sa.Column("moderasyon_notu", sa.Text(), nullable=True),
        sa.Column("moderator_id", sa.Integer(), nullable=True),
        _tarih("yayin_tarihi", zorunlu=False),
        _tarih("bitis_tarihi", zorunlu=False),
        _bool("hatirlatma_gonderildi"),
        sa.Column("goruntulenme_sayisi", sa.Integer(), nullable=False),
        _tarih("olusturma_tarihi"),
        _tarih("guncelleme_tarihi"),
        _pk("hayvanlar"),
        _fk("hayvanlar", "sahip_id", "kullanicilar"),
        _fk("hayvanlar", "moderator_id", "kullanicilar", "SET NULL"),
        _fk("hayvanlar", "tur_id", "hayvan_turleri"),
    )
    _ix("hayvanlar", "durum", "sehir", "tur_id", "yayin_tarihi", ad="ix_hayvanlar_liste")
    _ix("hayvanlar", "sahip_id")
    _ix("hayvanlar", "bitis_tarihi")

    op.create_table(
        "asi_gereklilikleri",
        _id(),
        sa.Column("hayvan_turu_id", sa.Integer(), nullable=False),
        sa.Column("asi_turu_id", sa.Integer(), nullable=False),
        sa.Column("tekrar_araligi_gun", sa.Integer(), nullable=True),
        _pk("asi_gereklilikleri"),
        _fk("asi_gereklilikleri", "hayvan_turu_id", "hayvan_turleri", "CASCADE"),
        _fk("asi_gereklilikleri", "asi_turu_id", "asi_turleri", "CASCADE"),
        _uq("asi_gereklilikleri", "hayvan_turu_id", "asi_turu_id"),
    )

    op.create_table(
        "hayvan_fotograflari",
        _id(),
        sa.Column("hayvan_id", sa.Integer(), nullable=False),
        sa.Column("dosya_adi", sa.String(length=64), nullable=False),
        _bool("kapak_mi"),
        sa.Column("sira", sa.Integer(), nullable=False),
        _tarih("yukleme_tarihi"),
        _pk("hayvan_fotograflari"),
        _fk("hayvan_fotograflari", "hayvan_id", "hayvanlar", "CASCADE"),
        _uq("hayvan_fotograflari", "dosya_adi"),
    )
    _ix("hayvan_fotograflari", "hayvan_id")

    op.create_table(
        "favoriler",
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("hayvan_id", sa.Integer(), nullable=False),
        _tarih("tarih"),
        _pk("favoriler", "kullanici_id", "hayvan_id"),
        _fk("favoriler", "kullanici_id", "kullanicilar", "CASCADE"),
        _fk("favoriler", "hayvan_id", "hayvanlar", "CASCADE"),
    )
    _ix("favoriler", "hayvan_id")

    op.create_table(
        "hayvan_asilari",
        _id(),
        sa.Column("hayvan_id", sa.Integer(), nullable=False),
        sa.Column("asi_turu_id", sa.Integer(), nullable=False),
        sa.Column("uygulama_tarihi", sa.Date(), nullable=False),
        sa.Column("sonraki_tarih", sa.Date(), nullable=True),
        sa.Column("uygulayan_yer", sa.String(length=150), nullable=True),
        sa.Column("belge_dosyasi", sa.String(length=80), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("giren_id", sa.Integer(), nullable=True),
        _tarih("olusturma_tarihi"),
        _pk("hayvan_asilari"),
        _fk("hayvan_asilari", "hayvan_id", "hayvanlar", "CASCADE"),
        _fk("hayvan_asilari", "asi_turu_id", "asi_turleri"),
        _fk("hayvan_asilari", "giren_id", "kullanicilar", "SET NULL"),
    )
    _ix("hayvan_asilari", "hayvan_id")
    _ix("hayvan_asilari", "sonraki_tarih")

    # ============================================================ başvuru ve teslim
    op.create_table(
        "sahiplendirme_basvurulari",
        _id(),
        sa.Column("hayvan_id", sa.Integer(), nullable=False),
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("sahip_id", sa.Integer(), nullable=False),
        sa.Column("ev_tipi", sa.String(length=100), nullable=True),
        _bool("evde_cocuk_var", zorunlu=False),
        _bool("evde_baska_hayvan_var", zorunlu=False),
        sa.Column("aciklama", sa.Text(), nullable=False),
        _tarih("kvkk_onay_tarihi"),
        sa.Column(
            "durum",
            _enum("beklemede", "onaylandi", "reddedildi", "geri_cekildi", "ilan_kapandi"),
            nullable=False,
        ),
        sa.Column("otomatik_kapanma_nedeni", sa.String(length=200), nullable=True),
        sa.Column("degerlendiren_id", sa.Integer(), nullable=True),
        sa.Column("degerlendirme_notu", sa.Text(), nullable=True),
        _tarih("basvuru_tarihi"),
        _tarih("degerlendirme_tarihi", zorunlu=False),
        _pk("sahiplendirme_basvurulari"),
        _fk("sahiplendirme_basvurulari", "hayvan_id", "hayvanlar"),
        _fk("sahiplendirme_basvurulari", "kullanici_id", "kullanicilar"),
        _fk("sahiplendirme_basvurulari", "sahip_id", "kullanicilar"),
        _fk("sahiplendirme_basvurulari", "degerlendiren_id", "kullanicilar", "SET NULL"),
        _ck("sahiplendirme_basvurulari", "kendi_ilanina_basvuramaz", "kullanici_id <> sahip_id"),
    )
    _ix("sahiplendirme_basvurulari", "hayvan_id")
    _ix("sahiplendirme_basvurulari", "kullanici_id")
    _ix("sahiplendirme_basvurulari", "durum")
    _ix("sahiplendirme_basvurulari", "sahip_id", "durum", ad="ix_sahiplendirme_basvurulari_sahip_durum")
    # Bir kullanıcının aynı hayvana en fazla bir aktif (beklemede/onaylandi) başvurusu olur.
    _ix(
        "sahiplendirme_basvurulari", "hayvan_id", "kullanici_id",
        ad="uq_sahiplendirme_basvurulari_aktif", unique=True,
        sqlite_where=sa.text("durum IN ('beklemede', 'onaylandi')"),
        postgresql_where=sa.text("durum IN ('beklemede', 'onaylandi')"),
    )

    op.create_table(
        "sahiplendirme_kayitlari",
        _id(),
        sa.Column("hayvan_id", sa.Integer(), nullable=False),
        sa.Column("basvuru_id", sa.Integer(), nullable=False),
        sa.Column("veren_id", sa.Integer(), nullable=False),
        sa.Column("kullanici_id", sa.Integer(), nullable=False),
        sa.Column("durum", _enum("onay_bekliyor", "tamamlandi", "moderatorde"), nullable=False),
        _tarih("sahip_onay_tarihi", zorunlu=False),
        _tarih("yeni_sahip_onay_tarihi", zorunlu=False),
        _tarih("teslim_tarihi", zorunlu=False),
        sa.Column("sozlesme_surumu", sa.String(length=20), nullable=False),
        sa.Column("teslim_notu", sa.Text(), nullable=True),
        _bool("takip_7_gonderildi"),
        _bool("takip_30_gonderildi"),
        _tarih("olusturma_tarihi"),
        _pk("sahiplendirme_kayitlari"),
        _fk("sahiplendirme_kayitlari", "hayvan_id", "hayvanlar"),
        _fk("sahiplendirme_kayitlari", "basvuru_id", "sahiplendirme_basvurulari"),
        _fk("sahiplendirme_kayitlari", "veren_id", "kullanicilar"),
        _fk("sahiplendirme_kayitlari", "kullanici_id", "kullanicilar"),
        _uq("sahiplendirme_kayitlari", "basvuru_id"),
    )
    _ix("sahiplendirme_kayitlari", "hayvan_id")
    _ix("sahiplendirme_kayitlari", "kullanici_id")

    op.create_table(
        "sahiplendirme_guncellemeleri",
        _id(),
        sa.Column("kayit_id", sa.Integer(), nullable=False),
        sa.Column("yazan_id", sa.Integer(), nullable=True),
        sa.Column("metin", sa.Text(), nullable=False),
        sa.Column("foto_dosyasi", sa.String(length=64), nullable=True),
        _tarih("tarih"),
        _pk("sahiplendirme_guncellemeleri"),
        # Otomatik ad 64 karakter olurdu (PostgreSQL sınırı 63); modeldeki kısa adla aynı.
        _fk("sahiplendirme_guncellemeleri", "kayit_id", "sahiplendirme_kayitlari", "CASCADE",
            ad="fk_sahiplendirme_guncellemeleri_kayit_id"),
        _fk("sahiplendirme_guncellemeleri", "yazan_id", "kullanicilar", "SET NULL"),
    )
    _ix("sahiplendirme_guncellemeleri", "kayit_id")

    op.create_table(
        "degerlendirmeler",
        _id(),
        sa.Column("kayit_id", sa.Integer(), nullable=False),
        sa.Column("degerlendiren_id", sa.Integer(), nullable=False),
        sa.Column("degerlendirilen_id", sa.Integer(), nullable=False),
        sa.Column("puan", sa.Integer(), nullable=False),
        sa.Column("yorum", sa.String(length=500), nullable=True),
        _tarih("tarih"),
        _pk("degerlendirmeler"),
        _fk("degerlendirmeler", "kayit_id", "sahiplendirme_kayitlari"),
        _fk("degerlendirmeler", "degerlendiren_id", "kullanicilar"),
        _fk("degerlendirmeler", "degerlendirilen_id", "kullanicilar"),
        _uq("degerlendirmeler", "kayit_id", "degerlendiren_id"),
        _ck("degerlendirmeler", "puan_araligi", "puan BETWEEN 1 AND 5"),
        _ck("degerlendirmeler", "kendini_degerlendiremez", "degerlendiren_id <> degerlendirilen_id"),
    )
    _ix("degerlendirmeler", "degerlendirilen_id")

    # ============================================================ iletişim
    op.create_table(
        "konusmalar",
        _id(),
        sa.Column("hayvan_id", sa.Integer(), nullable=False),
        sa.Column("basvuru_id", sa.Integer(), nullable=True),
        sa.Column("kullanici_a_id", sa.Integer(), nullable=False),
        sa.Column("kullanici_b_id", sa.Integer(), nullable=False),
        _tarih("son_mesaj_tarihi", zorunlu=False),
        _tarih("kapanma_tarihi", zorunlu=False),
        _tarih("olusturma_tarihi"),
        _pk("konusmalar"),
        _fk("konusmalar", "hayvan_id", "hayvanlar"),
        _fk("konusmalar", "basvuru_id", "sahiplendirme_basvurulari"),
        _fk("konusmalar", "kullanici_a_id", "kullanicilar"),
        _fk("konusmalar", "kullanici_b_id", "kullanicilar"),
        _uq("konusmalar", "basvuru_id"),
        _uq("konusmalar", "hayvan_id", "kullanici_a_id", "kullanici_b_id"),
        _ck("konusmalar", "kullanici_sirasi", "kullanici_a_id < kullanici_b_id"),
    )
    _ix("konusmalar", "hayvan_id")
    _ix("konusmalar", "kullanici_a_id")
    _ix("konusmalar", "kullanici_b_id")
    _ix("konusmalar", "son_mesaj_tarihi")
    _ix("konusmalar", "kapanma_tarihi")

    op.create_table(
        "mesajlar",
        _id(),
        sa.Column("konusma_id", sa.Integer(), nullable=False),
        sa.Column("gonderen_id", sa.Integer(), nullable=True),
        sa.Column("tur", _enum("metin", "bulusma_onerisi", "sistem"), nullable=False),
        sa.Column("metin", sa.Text(), nullable=False),
        _bool("uyari_var"),
        _bool("okundu"),
        _tarih("tarih"),
        _pk("mesajlar"),
        _fk("mesajlar", "konusma_id", "konusmalar", "CASCADE"),
        _fk("mesajlar", "gonderen_id", "kullanicilar", "SET NULL"),
    )
    _ix("mesajlar", "konusma_id", "tarih", ad="ix_mesajlar_konusma_tarih")

    op.create_table(
        "bulusma_onerileri",
        _id(),
        sa.Column("konusma_id", sa.Integer(), nullable=False),
        sa.Column("mesaj_id", sa.Integer(), nullable=False),
        sa.Column("oneren_id", sa.Integer(), nullable=False),
        _tarih("tarih_saat"),
        sa.Column("yer", sa.String(length=200), nullable=False),
        sa.Column("not_metni", sa.String(length=500), nullable=True),
        sa.Column("durum", _enum("onerildi", "kabul_edildi", "reddedildi", "iptal"), nullable=False),
        _tarih("yanit_tarihi", zorunlu=False),
        _pk("bulusma_onerileri"),
        _fk("bulusma_onerileri", "konusma_id", "konusmalar", "CASCADE"),
        _fk("bulusma_onerileri", "mesaj_id", "mesajlar", "CASCADE"),
        _fk("bulusma_onerileri", "oneren_id", "kullanicilar"),
        _uq("bulusma_onerileri", "mesaj_id"),
    )
    _ix("bulusma_onerileri", "konusma_id")


def downgrade():
    # Bağımlı tablolar önce silinir (indeksler tabloyla birlikte gider).
    for tablo in (
        "bulusma_onerileri", "mesajlar", "konusmalar",
        "degerlendirmeler", "sahiplendirme_guncellemeleri", "sahiplendirme_kayitlari",
        "sahiplendirme_basvurulari", "hayvan_asilari", "favoriler", "hayvan_fotograflari",
        "asi_gereklilikleri", "hayvanlar",
        "kayitli_aramalar", "islem_kayitlari", "sikayetler", "bildirimler", "kara_liste",
        "engellemeler", "eposta_tokenlari", "kullanici_deneyimleri",
        "asi_turleri", "hayvan_turleri", "kullanicilar",
    ):
        op.drop_table(tablo)
