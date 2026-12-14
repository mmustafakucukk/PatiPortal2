"""
PatiPortal 2 veritabanı modelleri – 23 tablo (kurumsuz, kullanıcıdan kullanıcıya sahiplendirme).

Kullanıcı ve hesap
 1 Kullanici                   kullanicilar
 2 KullaniciDeneyimi           kullanici_deneyimleri       (daha önce hangi türe, ne kadar baktı)
 3 EpostaTokeni                eposta_tokenlari            (e-posta doğrulama, şifre sıfırlama)
 4 Engelleme                   engellemeler
 5 KaraListe                   kara_liste                  (kalıcı engellenen e-postaların özeti)
İlan
 6 HayvanTuru                  hayvan_turleri
 7 Hayvan                      hayvanlar                   (ilanın kendisi; sahip_id ile kullanıcıya bağlı)
 8 HayvanFotografi             hayvan_fotograflari
 9 Favori                      favoriler
Aşı
10 AsiTuru                     asi_turleri
11 AsiGerekliligi              asi_gereklilikleri
12 HayvanAsisi                 hayvan_asilari
Başvuru ve teslim
13 SahiplendirmeBasvurusu      sahiplendirme_basvurulari
14 SahiplendirmeKaydi          sahiplendirme_kayitlari     (çift onaylı teslim)
15 SahiplendirmeGuncellemesi   sahiplendirme_guncellemeleri
16 Degerlendirme               degerlendirmeler
İletişim
17 Konusma                     konusmalar
18 Mesaj                       mesajlar
19 BulusmaOnerisi              bulusma_onerileri
20 Bildirim                    bildirimler
Moderasyon ve kayıt
21 Sikayet                     sikayetler
22 IslemKaydi                  islem_kayitlari
23 KayitliArama                kayitli_aramalar

Kurallar:
- Tarih-saat alanları UTC olarak, saat dilimi bilgisi olmadan saklanır (simdi()).
- Kişisel telefon numarası şifreli saklanır; modeldeki `telefon` özelliği otomatik şifreler/çözer.
- to_dict() şifre hash'ini ASLA dışarı vermez. Telefon sadece iletisim=True ile eklenir;
  e-posta sadece kullanıcının kendisine ve admin'e giden çıktılarda vardır.
- Kullanıcı silinmez, anonimleştirilir (ilan, mesaj, değerlendirme geçmişi bozulmasın).
  Bu yüzden kullanıcıya bağlı çoğu yabancı anahtar silmeyi engeller (RESTRICT).
- İlan (hayvan) başvurusu, konuşması veya sahiplendirme kaydı varsa silinmez, kapatılır.
"""

import hashlib
import json
import sqlite3
from datetime import date, datetime, timezone

from flask_login import UserMixin
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.sabitler import (
    AKTIF_BASVURU_DURUMLARI, AsiBeyani, BasvuruDurumu, BulusmaDurumu, Cinsiyet, IletisimTercihi,
    IlanDurumu, KapanmaNedeni, MesajTuru, Rol, SahiplendirmeDurumu, SikayetDurumu, SikayetHedefi,
    SikayetNedeni, TelefonGorunurluk, TokenTuru, Uyum,
)
from app.utils.crypto import coz, sifrele

FOTO_URL_ONEKI = "/uploads/hayvanlar"
PROFIL_URL_ONEKI = "/uploads/profiller"
GUNCELLEME_URL_ONEKI = "/uploads/guncellemeler"


@event.listens_for(Engine, "connect")
def _sqlite_yabanci_anahtarlari_ac(dbapi_baglantisi, _):
    """SQLite yabancı anahtar (FK) kurallarını varsayılan olarak uygulamaz; PostgreSQL gibi davransın."""
    if isinstance(dbapi_baglantisi, sqlite3.Connection):
        imlec = dbapi_baglantisi.cursor()
        imlec.execute("PRAGMA foreign_keys=ON")
        imlec.close()


# ------------------------------------------------------------------ Yardımcılar
def simdi():
    """Şu anki zaman (UTC, saat dilimi bilgisi olmadan)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(deger):
    return deger.isoformat() if deger else None


def _tr_buyuk(harf):
    """Türkçe büyük harf: i → İ, ı → I."""
    return harf.translate(str.maketrans({"i": "İ", "ı": "I"})).upper()


def enum_tipi(enum_sinifi):
    """Enum değerlerini veritabanında düz metin (VARCHAR) olarak saklar; SQLite ve PostgreSQL'de aynı çalışır."""
    return db.Enum(
        enum_sinifi,
        native_enum=False,
        length=20,
        values_callable=lambda enum: [uye.value for uye in enum],
        validate_strings=True,
    )


def _kullanici_fk(ondelete=None, **kwargs):
    return db.Column(db.Integer, db.ForeignKey("kullanicilar.id", ondelete=ondelete), **kwargs)


# ================================================================== KULLANICI VE HESAP
# ---------------------------------------------------------------- 1. Kullanıcılar
class Kullanici(UserMixin, db.Model):
    __tablename__ = "kullanicilar"

    id = db.Column(db.Integer, primary_key=True)
    ad_soyad = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True, index=True)  # küçük harfle saklanır
    _telefon = db.Column("telefon", db.Text)  # şifreli
    sifre_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(enum_tipi(Rol), nullable=False, default=Rol.KULLANICI)

    sehir = db.Column(db.String(50))
    ilce = db.Column(db.String(50))
    hakkinda = db.Column(db.Text)            # kısa tanıtım (en fazla 500 karakter, şemada)
    profil_foto = db.Column(db.String(64))   # rastgele kök ad; diskte <kok>.webp
    onceden_hayvan_bakti = db.Column(db.Boolean)  # boş = belirtmedi
    telefon_gorunurluk = db.Column(
        enum_tipi(TelefonGorunurluk), nullable=False, default=TelefonGorunurluk.ONAYDAN_SONRA
    )

    eposta_dogrulandi = db.Column(db.Boolean, nullable=False, default=False)
    eposta_dogrulama_tarihi = db.Column(db.DateTime)
    kvkk_onay_tarihi = db.Column(db.DateTime, nullable=False)
    sartlar_surumu = db.Column(db.String(20), nullable=False)
    sartlar_onay_tarihi = db.Column(db.DateTime, nullable=False)

    aktif = db.Column(db.Boolean, nullable=False, default=True)  # false: hesap kapatıldı/anonimleştirildi
    askiya_alindi = db.Column(db.Boolean, nullable=False, default=False)
    askiya_nedeni = db.Column(db.Text)
    askiya_alinma_tarihi = db.Column(db.DateTime)

    puan_ortalamasi = db.Column(db.Float)  # degerlendirmeler'den hesaplanıp yazılır
    puan_sayisi = db.Column(db.Integer, nullable=False, default=0)
    son_giris = db.Column(db.DateTime)
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    deneyimler = db.relationship(
        "KullaniciDeneyimi", back_populates="kullanici",
        cascade="all, delete-orphan", order_by="KullaniciDeneyimi.id",
    )

    # -- şifreli telefon
    @property
    def telefon(self):
        return coz(self._telefon)

    @telefon.setter
    def telefon(self, deger):
        self._telefon = sifrele(deger)

    # -- Flask-Login
    @property
    def is_active(self):
        """Pasif (kapatılmış) veya askıya alınmış kullanıcı giriş yapamaz."""
        return bool(self.aktif) and not self.askiya_alindi

    # get_id() UserMixin'den gelir: str(self.id)

    # -- rol yardımcıları
    @property
    def admin_mi(self):
        return self.rol == Rol.ADMIN

    @property
    def moderator_mu(self):
        """Moderatör veya admin (admin moderatörün yapabildiği her şeyi yapabilir)."""
        return self.rol in (Rol.MODERATOR, Rol.ADMIN)

    @property
    def telefon_paylasilabilir(self):
        return self.telefon_gorunurluk == TelefonGorunurluk.ONAYDAN_SONRA

    # -- şifre
    def sifre_belirle(self, sifre):
        self.sifre_hash = generate_password_hash(sifre)

    def sifre_dogru_mu(self, sifre):
        return check_password_hash(self.sifre_hash, sifre)

    def oturum_imzasi(self):
        """Şifreye bağlı kısa imza: şifre değişince eski oturumlar geçersiz olur."""
        return hashlib.sha256(self.sifre_hash.encode("utf-8")).hexdigest()[:16]

    def get_id(self):  # Flask-Login oturum kimliği: "<id>.<imza>"
        return f"{self.id}.{self.oturum_imzasi()}"

    # -- gösterim
    @property
    def gorunen_ad(self):
        """Herkese açık yerlerde soyadın sadece baş harfi: 'Ayşe Kaya' → 'Ayşe K.'"""
        parcalar = (self.ad_soyad or "").split()
        if len(parcalar) < 2 or not self.aktif:
            return self.ad_soyad
        return f"{' '.join(parcalar[:-1])} {_tr_buyuk(parcalar[-1][0])}."

    @property
    def profil_foto_url(self):
        return f"{PROFIL_URL_ONEKI}/{self.profil_foto}.webp" if self.profil_foto else None

    def ozet(self):
        """İlan sahibi kartı, mesaj listesi gibi yerlerde gösterilen kısa bilgi."""
        return {
            "id": self.id,
            "ad": self.gorunen_ad,
            "profil_foto_url": self.profil_foto_url,
            "eposta_dogrulandi": self.eposta_dogrulandi,
            "puan_ortalamasi": self.puan_ortalamasi,
            "puan_sayisi": self.puan_sayisi,
        }

    def herkese_acik_dict(self):
        """GET /api/users/<id>/public – e-posta ve telefon ASLA yoktur."""
        return {
            **self.ozet(),
            "sehir": self.sehir,
            "ilce": self.ilce,
            "hakkinda": self.hakkinda,
            "onceden_hayvan_bakti": self.onceden_hayvan_bakti,
            "deneyimler": [d.to_dict() for d in self.deneyimler],
            "katilma_tarihi": _iso(self.olusturma_tarihi),
        }

    def to_dict(self, iletisim=False):
        """/api/auth/me ve admin kullanıcı listesi. Başka kullanıcılara herkese_acik_dict() verilir."""
        veri = {
            "id": self.id,
            "ad_soyad": self.ad_soyad,
            "email": self.email,
            "rol": self.rol,
            "sehir": self.sehir,
            "ilce": self.ilce,
            "hakkinda": self.hakkinda,
            "profil_foto_url": self.profil_foto_url,
            "onceden_hayvan_bakti": self.onceden_hayvan_bakti,
            "deneyimler": [d.to_dict() for d in self.deneyimler],
            "telefon_gorunurluk": self.telefon_gorunurluk,
            "eposta_dogrulandi": self.eposta_dogrulandi,
            "aktif": self.aktif,
            "askiya_alindi": self.askiya_alindi,
            "puan_ortalamasi": self.puan_ortalamasi,
            "puan_sayisi": self.puan_sayisi,
            "olusturma_tarihi": _iso(self.olusturma_tarihi),
        }
        if iletisim:
            veri["telefon"] = self.telefon
        return veri


# ---------------------------------------------------------------- 2. Kullanıcı deneyimleri
class KullaniciDeneyimi(db.Model):
    """Kayıtta 'daha önce hayvan baktın mı?' sorusunun listesi: her tür için bir satır."""
    __tablename__ = "kullanici_deneyimleri"
    __table_args__ = (
        # hayvan_turu_id ile diger_tur'dan tam olarak biri dolu olmalı
        db.CheckConstraint(
            "(hayvan_turu_id IS NULL) <> (diger_tur IS NULL)", name="tur_veya_diger_tur"
        ),
        db.CheckConstraint("sure_ay BETWEEN 1 AND 600", name="sure_ay_araligi"),
    )

    id = db.Column(db.Integer, primary_key=True)
    kullanici_id = _kullanici_fk("CASCADE", nullable=False, index=True)
    # Silme engellenir (RESTRICT): tür silinirken servis bu satırları diger_tur = tür adı yapmalı.
    hayvan_turu_id = db.Column(db.Integer, db.ForeignKey("hayvan_turleri.id"))
    diger_tur = db.Column(db.String(30))          # listede olmayan tür (hamster, kaplumbağa...)
    sure_ay = db.Column(db.Integer, nullable=False)
    hala_yaninda = db.Column(db.Boolean, nullable=False, default=False)
    aciklama = db.Column(db.String(300))
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    kullanici = db.relationship("Kullanici", back_populates="deneyimler")
    hayvan_turu = db.relationship("HayvanTuru")

    @property
    def tur_adi(self):
        return self.hayvan_turu.ad if self.hayvan_turu else self.diger_tur

    @property
    def sure_metni(self):
        yil, ay = divmod(self.sure_ay or 0, 12)
        parcalar = []
        if yil:
            parcalar.append(f"{yil} yıl")
        if ay:
            parcalar.append(f"{ay} ay")
        return " ".join(parcalar) or "1 aydan az"

    def to_dict(self):
        return {
            "id": self.id,
            "hayvan_turu_id": self.hayvan_turu_id,
            "tur": self.tur_adi,
            "sure_ay": self.sure_ay,
            "sure_metni": self.sure_metni,
            "hala_yaninda": self.hala_yaninda,
            "aciklama": self.aciklama,
        }


# ---------------------------------------------------------------- 3. E-posta token'ları
class EpostaTokeni(db.Model):
    """Token'ın kendisi saklanmaz, SHA-256 özeti saklanır (bkz. crypto.yeni_token)."""
    __tablename__ = "eposta_tokenlari"

    id = db.Column(db.Integer, primary_key=True)
    kullanici_id = _kullanici_fk("CASCADE", nullable=False, index=True)
    tur = db.Column(enum_tipi(TokenTuru), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    son_kullanma = db.Column(db.DateTime, nullable=False)
    kullanildi = db.Column(db.DateTime)  # kullanıldığı an; boş = kullanılmadı
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    kullanici = db.relationship("Kullanici")

    @property
    def gecerli_mi(self):
        return self.kullanildi is None and self.son_kullanma > simdi()


# ---------------------------------------------------------------- 4. Engellemeler
class Engelleme(db.Model):
    """Engellenen kişi engelleyene mesaj atamaz ve onun ilanlarına başvuramaz."""
    __tablename__ = "engellemeler"
    __table_args__ = (
        db.CheckConstraint("engelleyen_id <> engellenen_id", name="kendini_engelleyemez"),
    )

    engelleyen_id = _kullanici_fk("CASCADE", primary_key=True)
    engellenen_id = _kullanici_fk("CASCADE", primary_key=True, index=True)
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)


# ---------------------------------------------------------------- 5. Kara liste
class KaraListe(db.Model):
    """Kalıcı engellenen kullanıcının e-postası (özet olarak). Bu e-postayla yeniden kayıt olunamaz."""
    __tablename__ = "kara_liste"

    id = db.Column(db.Integer, primary_key=True)
    email_hash = db.Column(db.String(64), nullable=False, unique=True)  # crypto.email_ozeti()
    neden = db.Column(db.Text)
    ekleyen_id = _kullanici_fk("SET NULL")
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)


# ================================================================== İLAN
# ---------------------------------------------------------------- 6. Hayvan türleri
class HayvanTuru(db.Model):
    __tablename__ = "hayvan_turleri"

    id = db.Column(db.Integer, primary_key=True)
    ad = db.Column(db.String(30), nullable=False, unique=True)

    asi_gereklilikleri = db.relationship(
        "AsiGerekliligi", back_populates="hayvan_turu", cascade="all, delete-orphan"
    )

    def ozet(self):
        return {"id": self.id, "ad": self.ad}

    def to_dict(self):
        return {
            **self.ozet(),
            "zorunlu_asilar": [
                {**g.asi_turu.ozet(), "tekrar_araligi_gun": g.tekrar_araligi_gun}
                for g in self.asi_gereklilikleri
            ],
        }


# ---------------------------------------------------------------- 7. Hayvanlar (ilan)
class Hayvan(db.Model):
    __tablename__ = "hayvanlar"
    __table_args__ = (
        db.Index("ix_hayvanlar_liste", "durum", "sehir", "tur_id", "yayin_tarihi"),
    )

    id = db.Column(db.Integer, primary_key=True)
    sahip_id = _kullanici_fk(nullable=False, index=True)  # ilan sahibi
    ad = db.Column(db.String(50), nullable=False)
    tur_id = db.Column(db.Integer, db.ForeignKey("hayvan_turleri.id"), nullable=False)
    cins = db.Column(db.String(50))
    cinsiyet = db.Column(enum_tipi(Cinsiyet), nullable=False, default=Cinsiyet.BILINMIYOR)
    dogum_tarihi = db.Column(db.Date)  # yaş bundan hesaplanır
    dogum_tarihi_tahmini = db.Column(db.Boolean, nullable=False, default=False)
    saglik_durumu = db.Column(db.Text)
    karakter_notu = db.Column(db.Text)
    kisirlastirildi = db.Column(db.Boolean, nullable=False, default=False)
    asi_beyani = db.Column(enum_tipi(AsiBeyani), nullable=False, default=AsiBeyani.BILINMIYOR)
    uyum_cocuk = db.Column(enum_tipi(Uyum), nullable=False, default=Uyum.BILINMIYOR)
    uyum_diger_hayvan = db.Column(enum_tipi(Uyum), nullable=False, default=Uyum.BILINMIYOR)

    sehir = db.Column(db.String(50), nullable=False)
    ilce = db.Column(db.String(50))
    sahiplendirme_nedeni = db.Column(db.Text)
    ev_ortami_notu = db.Column(db.Text)
    acil = db.Column(db.Boolean, nullable=False, default=False)  # "Acil yuva aranıyor" rozeti
    iletisim_tercihi = db.Column(
        enum_tipi(IletisimTercihi), nullable=False, default=IletisimTercihi.SADECE_MESAJ
    )

    durum = db.Column(enum_tipi(IlanDurumu), nullable=False, default=IlanDurumu.TASLAK)
    kapanma_nedeni = db.Column(enum_tipi(KapanmaNedeni))
    moderasyon_notu = db.Column(db.Text)
    moderator_id = _kullanici_fk("SET NULL")
    yayin_tarihi = db.Column(db.DateTime)
    bitis_tarihi = db.Column(db.DateTime, index=True)  # yayın + 60 gün; yenilenince uzar
    hatirlatma_gonderildi = db.Column(db.Boolean, nullable=False, default=False)
    goruntulenme_sayisi = db.Column(db.Integer, nullable=False, default=0)
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)
    guncelleme_tarihi = db.Column(db.DateTime, nullable=False, default=simdi, onupdate=simdi)

    sahip = db.relationship("Kullanici", foreign_keys=[sahip_id])
    moderator = db.relationship("Kullanici", foreign_keys=[moderator_id])
    tur = db.relationship("HayvanTuru")
    fotograflar = db.relationship(
        "HayvanFotografi", back_populates="hayvan",
        cascade="all, delete-orphan", order_by="HayvanFotografi.sira",
    )
    asilar = db.relationship("HayvanAsisi", back_populates="hayvan", cascade="all, delete-orphan")

    # -- yaş
    @property
    def yas_ay(self):
        if self.dogum_tarihi is None:
            return None
        bugun, dogum = date.today(), self.dogum_tarihi
        ay = (bugun.year - dogum.year) * 12 + (bugun.month - dogum.month)
        if bugun.day < dogum.day:
            ay -= 1
        return max(ay, 0)

    @property
    def yas(self):
        """Tam yıl olarak yaş; doğum tarihi bilinmiyorsa None."""
        return None if self.yas_ay is None else self.yas_ay // 12

    @property
    def yas_metni(self):
        ay = self.yas_ay
        if ay is None:
            return "Bilinmiyor"
        if ay == 0:
            metin = "1 aylıktan küçük"
        elif ay < 12:
            metin = f"{ay} aylık"
        else:
            metin = f"{ay // 12} yaşında"
        return f"yaklaşık {metin}" if self.dogum_tarihi_tahmini else metin

    # -- durum
    @property
    def basvuruya_acik_mi(self):
        return self.durum == IlanDurumu.YAYINDA

    @property
    def kapak_fotografi(self):
        if not self.fotograflar:
            return None
        return next((f for f in self.fotograflar if f.kapak_mi), self.fotograflar[0])

    def ozet(self):
        """Başvuru, konuşma, favori listelerinde gösterilen kısa bilgi."""
        kapak = self.kapak_fotografi
        return {
            "id": self.id,
            "ad": self.ad,
            "tur": self.tur.ad if self.tur else None,
            "durum": self.durum,
            "sehir": self.sehir,
            "kapak_fotografi": kapak.to_dict() if kapak else None,
        }

    def to_dict(self, detay=False, asilari_tam=None, sahip_gorunumu=False):
        """
        `asilari_tam` toplu sorguyla hesaplanıp dışarıdan verilir (bkz. asi_servisi).
        `sahip_gorunumu`: ilan sahibine / moderatöre giden çıktıda moderasyon alanları da olur.
        """
        kapak = self.kapak_fotografi
        veri = {
            "id": self.id,
            "ad": self.ad,
            "tur": self.tur.ozet(),
            "cins": self.cins,
            "cinsiyet": self.cinsiyet,
            "dogum_tarihi": _iso(self.dogum_tarihi),
            "dogum_tarihi_tahmini": self.dogum_tarihi_tahmini,
            "yas": self.yas,
            "yas_metni": self.yas_metni,
            "kisirlastirildi": self.kisirlastirildi,
            "asi_beyani": self.asi_beyani,
            "asilari_tam": asilari_tam,
            "uyum_cocuk": self.uyum_cocuk,
            "uyum_diger_hayvan": self.uyum_diger_hayvan,
            "sehir": self.sehir,
            "ilce": self.ilce,
            "acil": self.acil,
            "durum": self.durum,
            "yayin_tarihi": _iso(self.yayin_tarihi),
            "sahip": self.sahip.ozet() if self.sahip else None,
            "kapak_fotografi": kapak.to_dict() if kapak else None,
        }
        if detay:
            veri.update({
                "saglik_durumu": self.saglik_durumu,
                "karakter_notu": self.karakter_notu,
                "sahiplendirme_nedeni": self.sahiplendirme_nedeni,
                "ev_ortami_notu": self.ev_ortami_notu,
                "iletisim_tercihi": self.iletisim_tercihi,
                "fotograflar": [f.to_dict() for f in self.fotograflar],
                "goruntulenme_sayisi": self.goruntulenme_sayisi,
                "olusturma_tarihi": _iso(self.olusturma_tarihi),
                "guncelleme_tarihi": _iso(self.guncelleme_tarihi),
            })
        if sahip_gorunumu:
            veri.update({
                "bitis_tarihi": _iso(self.bitis_tarihi),
                "kapanma_nedeni": self.kapanma_nedeni,
                "moderasyon_notu": self.moderasyon_notu,
            })
        return veri


# ---------------------------------------------------------------- 8. Hayvan fotoğrafları
class HayvanFotografi(db.Model):
    __tablename__ = "hayvan_fotograflari"

    BOYUTLAR = ("buyuk", "kucuk")

    id = db.Column(db.Integer, primary_key=True)
    hayvan_id = db.Column(
        db.Integer, db.ForeignKey("hayvanlar.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Rastgele üretilmiş kök ad. Diskte iki dosya olur: <kok>_buyuk.webp ve <kok>_kucuk.webp
    dosya_adi = db.Column(db.String(64), nullable=False, unique=True)
    kapak_mi = db.Column(db.Boolean, nullable=False, default=False)
    sira = db.Column(db.Integer, nullable=False, default=0)
    yukleme_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    hayvan = db.relationship("Hayvan", back_populates="fotograflar")

    @staticmethod
    def dosya_ismi(kok, boyut):
        return f"{kok}_{boyut}.webp"

    def to_dict(self):
        return {
            "id": self.id,
            "kapak_mi": self.kapak_mi,
            "sira": self.sira,
            "url_buyuk": f"{FOTO_URL_ONEKI}/{self.dosya_ismi(self.dosya_adi, 'buyuk')}",
            "url_kucuk": f"{FOTO_URL_ONEKI}/{self.dosya_ismi(self.dosya_adi, 'kucuk')}",
        }


# ---------------------------------------------------------------- 9. Favoriler
class Favori(db.Model):
    __tablename__ = "favoriler"

    kullanici_id = _kullanici_fk("CASCADE", primary_key=True)
    hayvan_id = db.Column(
        db.Integer, db.ForeignKey("hayvanlar.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)

    hayvan = db.relationship("Hayvan")


# ================================================================== AŞI
# ---------------------------------------------------------------- 10. Aşı türleri
class AsiTuru(db.Model):
    __tablename__ = "asi_turleri"

    id = db.Column(db.Integer, primary_key=True)
    ad = db.Column(db.String(50), nullable=False, unique=True)
    aciklama = db.Column(db.Text)

    def ozet(self):
        return {"id": self.id, "ad": self.ad}

    def to_dict(self):
        return {**self.ozet(), "aciklama": self.aciklama}


# ---------------------------------------------------------------- 11. Aşı gereklilikleri
class AsiGerekliligi(db.Model):
    __tablename__ = "asi_gereklilikleri"
    __table_args__ = (db.UniqueConstraint("hayvan_turu_id", "asi_turu_id"),)

    id = db.Column(db.Integer, primary_key=True)
    hayvan_turu_id = db.Column(
        db.Integer, db.ForeignKey("hayvan_turleri.id", ondelete="CASCADE"), nullable=False
    )
    asi_turu_id = db.Column(
        db.Integer, db.ForeignKey("asi_turleri.id", ondelete="CASCADE"), nullable=False
    )
    # Bu türde aşının kaç günde bir tekrarlanacağı (ör. kuduz 365). Boşsa sonraki doz önerilmez.
    tekrar_araligi_gun = db.Column(db.Integer)

    hayvan_turu = db.relationship("HayvanTuru", back_populates="asi_gereklilikleri")
    asi_turu = db.relationship("AsiTuru")


# ---------------------------------------------------------------- 12. Hayvan aşıları
class HayvanAsisi(db.Model):
    """
    Uygulanmış bir aşı dozu. `sonraki_tarih` bir sonraki dozun tarihidir.
    Aynı aşının daha yeni bir dozu girildiğinde eskisinin "sonraki dozu" yapılmış sayılır.
    Durum (zamanında / yaklaşıyor / gecikti / tamamlandı) bu yüzden hesaplanır, saklanmaz.
    """
    __tablename__ = "hayvan_asilari"

    id = db.Column(db.Integer, primary_key=True)
    hayvan_id = db.Column(
        db.Integer, db.ForeignKey("hayvanlar.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asi_turu_id = db.Column(db.Integer, db.ForeignKey("asi_turleri.id"), nullable=False)
    uygulama_tarihi = db.Column(db.Date, nullable=False)
    sonraki_tarih = db.Column(db.Date, index=True)
    uygulayan_yer = db.Column(db.String(150))  # serbest metin, ör. "Güneş Veteriner Kliniği"
    belge_dosyasi = db.Column(db.String(80))   # rastgele dosya adı (pdf/jpg)
    aciklama = db.Column(db.Text)
    giren_id = _kullanici_fk("SET NULL")
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    hayvan = db.relationship("Hayvan", back_populates="asilar")
    asi_turu = db.relationship("AsiTuru")

    def to_dict(self, durum=None):
        return {
            "id": self.id,
            "hayvan_id": self.hayvan_id,
            "asi_turu": self.asi_turu.ozet(),
            "uygulama_tarihi": _iso(self.uygulama_tarihi),
            "sonraki_tarih": _iso(self.sonraki_tarih),
            "uygulayan_yer": self.uygulayan_yer,
            "belgeli": bool(self.belge_dosyasi),  # false → ekranda "sahibinin beyanı"
            "belge_url": f"/api/vaccinations/{self.id}/belge" if self.belge_dosyasi else None,
            "aciklama": self.aciklama,
            "durum": durum,
        }


# ================================================================== BAŞVURU VE TESLİM
# ---------------------------------------------------------------- 13. Sahiplendirme başvuruları
class SahiplendirmeBasvurusu(db.Model):
    __tablename__ = "sahiplendirme_basvurulari"
    __table_args__ = (
        # Bir kullanıcının aynı hayvana aynı anda sadece bir aktif (beklemede/onaylandi) başvurusu olur.
        db.Index(
            "uq_sahiplendirme_basvurulari_aktif", "hayvan_id", "kullanici_id", unique=True,
            sqlite_where=db.text("durum IN ('beklemede', 'onaylandi')"),
            postgresql_where=db.text("durum IN ('beklemede', 'onaylandi')"),
        ),
        db.Index("ix_sahiplendirme_basvurulari_sahip_durum", "sahip_id", "durum"),
        db.CheckConstraint("kullanici_id <> sahip_id", name="kendi_ilanina_basvuramaz"),
    )

    id = db.Column(db.Integer, primary_key=True)
    hayvan_id = db.Column(db.Integer, db.ForeignKey("hayvanlar.id"), nullable=False, index=True)
    kullanici_id = _kullanici_fk(nullable=False, index=True)  # başvuran
    sahip_id = _kullanici_fk(nullable=False)                   # ilan sahibi ("gelen başvurular")
    ev_tipi = db.Column(db.String(100))
    evde_cocuk_var = db.Column(db.Boolean)
    evde_baska_hayvan_var = db.Column(db.Boolean)
    aciklama = db.Column(db.Text, nullable=False)  # neden bu hayvan, nasıl bir ortam
    kvkk_onay_tarihi = db.Column(db.DateTime, nullable=False)
    durum = db.Column(
        enum_tipi(BasvuruDurumu), nullable=False, default=BasvuruDurumu.BEKLEMEDE, index=True
    )
    otomatik_kapanma_nedeni = db.Column(db.String(200))  # "İlan başkasına verildi" gibi
    degerlendiren_id = _kullanici_fk("SET NULL")
    degerlendirme_notu = db.Column(db.Text)
    basvuru_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)
    degerlendirme_tarihi = db.Column(db.DateTime)

    hayvan = db.relationship("Hayvan")
    kullanici = db.relationship("Kullanici", foreign_keys=[kullanici_id])
    sahip = db.relationship("Kullanici", foreign_keys=[sahip_id])
    kayit = db.relationship("SahiplendirmeKaydi", back_populates="basvuru", uselist=False)

    @property
    def aktif_mi(self):
        return self.durum in AKTIF_BASVURU_DURUMLARI

    def to_dict(self, iletisim=False):
        """
        `iletisim=True` sadece başvuru onaylandıktan sonra, ilan sahibine giden çıktıda verilir;
        başvuranın telefonu yine de onun görünürlük tercihine bağlıdır.
        """
        basvuran = self.kullanici.herkese_acik_dict()
        if iletisim and self.kullanici.telefon_paylasilabilir:
            basvuran["telefon"] = self.kullanici.telefon
        return {
            "id": self.id,
            "hayvan": self.hayvan.ozet(),
            "basvuran": basvuran,
            "sahip_id": self.sahip_id,
            "ev_tipi": self.ev_tipi,
            "evde_cocuk_var": self.evde_cocuk_var,
            "evde_baska_hayvan_var": self.evde_baska_hayvan_var,
            "aciklama": self.aciklama,
            "durum": self.durum,
            "otomatik_kapanma_nedeni": self.otomatik_kapanma_nedeni,
            "degerlendirme_notu": self.degerlendirme_notu,
            "basvuru_tarihi": _iso(self.basvuru_tarihi),
            "degerlendirme_tarihi": _iso(self.degerlendirme_tarihi),
        }


# ---------------------------------------------------------------- 14. Sahiplendirme kayıtları
class SahiplendirmeKaydi(db.Model):
    """
    Çift onaylı teslim. Taraflardan biri "teslim ettim" / "teslim aldım" dediğinde kayıt
    onay_bekliyor olarak açılır; ikinci onay gelince tamamlandi olur ve ilan sahiplendirildi'ye geçer.
    İlk onaydan (olusturma_tarihi) 7 gün içinde ikinci onay gelmezse moderatorde olur.
    """
    __tablename__ = "sahiplendirme_kayitlari"

    id = db.Column(db.Integer, primary_key=True)
    hayvan_id = db.Column(db.Integer, db.ForeignKey("hayvanlar.id"), nullable=False, index=True)
    basvuru_id = db.Column(
        db.Integer, db.ForeignKey("sahiplendirme_basvurulari.id"), nullable=False, unique=True
    )
    veren_id = _kullanici_fk(nullable=False)              # ilan sahibi
    kullanici_id = _kullanici_fk(nullable=False, index=True)  # yeni sahip
    durum = db.Column(
        enum_tipi(SahiplendirmeDurumu), nullable=False, default=SahiplendirmeDurumu.ONAY_BEKLIYOR
    )
    sahip_onay_tarihi = db.Column(db.DateTime)       # "teslim ettim"
    yeni_sahip_onay_tarihi = db.Column(db.DateTime)  # "teslim aldım"
    teslim_tarihi = db.Column(db.DateTime)           # ikinci onayın geldiği an
    sozlesme_surumu = db.Column(db.String(20), nullable=False)
    teslim_notu = db.Column(db.Text)
    takip_7_gonderildi = db.Column(db.Boolean, nullable=False, default=False)
    takip_30_gonderildi = db.Column(db.Boolean, nullable=False, default=False)
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)  # ilk onay

    hayvan = db.relationship("Hayvan")
    basvuru = db.relationship("SahiplendirmeBasvurusu", back_populates="kayit")
    veren = db.relationship("Kullanici", foreign_keys=[veren_id])
    kullanici = db.relationship("Kullanici", foreign_keys=[kullanici_id])
    guncellemeler = db.relationship(
        "SahiplendirmeGuncellemesi", back_populates="kayit",
        cascade="all, delete-orphan", order_by="SahiplendirmeGuncellemesi.tarih",
    )

    @property
    def iki_taraf_onayladi_mi(self):
        return self.sahip_onay_tarihi is not None and self.yeni_sahip_onay_tarihi is not None

    def taraf_mi(self, kullanici_id):
        return kullanici_id in (self.veren_id, self.kullanici_id)

    def to_dict(self):
        return {
            "id": self.id,
            "hayvan": self.hayvan.ozet(),
            "basvuru_id": self.basvuru_id,
            "veren": self.veren.ozet(),
            "yeni_sahip": self.kullanici.ozet(),
            "durum": self.durum,
            "sahip_onay_tarihi": _iso(self.sahip_onay_tarihi),
            "yeni_sahip_onay_tarihi": _iso(self.yeni_sahip_onay_tarihi),
            "teslim_tarihi": _iso(self.teslim_tarihi),
            "sozlesme_surumu": self.sozlesme_surumu,
            "teslim_notu": self.teslim_notu,
            "olusturma_tarihi": _iso(self.olusturma_tarihi),
        }


# ---------------------------------------------------------------- 15. Sahiplendirme güncellemeleri
class SahiplendirmeGuncellemesi(db.Model):
    """Teslimden sonra yeni sahibin paylaştığı 'hayvan nasıl?' güncellemeleri."""
    __tablename__ = "sahiplendirme_guncellemeleri"

    id = db.Column(db.Integer, primary_key=True)
    kayit_id = db.Column(
        db.Integer,
        # Otomatik ad 64 karakter olurdu (PostgreSQL sınırı 63); kısa ad elle verildi.
        db.ForeignKey(
            "sahiplendirme_kayitlari.id", ondelete="CASCADE",
            name="fk_sahiplendirme_guncellemeleri_kayit_id",
        ),
        nullable=False, index=True,
    )
    yazan_id = _kullanici_fk("SET NULL")
    metin = db.Column(db.Text, nullable=False)  # en fazla 1000 karakter (şemada)
    foto_dosyasi = db.Column(db.String(64))     # rastgele kök ad; diskte <kok>.webp
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)

    kayit = db.relationship("SahiplendirmeKaydi", back_populates="guncellemeler")

    def to_dict(self):
        return {
            "id": self.id,
            "kayit_id": self.kayit_id,
            "yazan_id": self.yazan_id,
            "metin": self.metin,
            "foto_url": f"{GUNCELLEME_URL_ONEKI}/{self.foto_dosyasi}.webp" if self.foto_dosyasi else None,
            "tarih": _iso(self.tarih),
        }


# ---------------------------------------------------------------- 16. Değerlendirmeler
class Degerlendirme(db.Model):
    """Tamamlanmış sahiplendirmeden sonra iki taraf birbirini 1-5 puanla değerlendirir."""
    __tablename__ = "degerlendirmeler"
    __table_args__ = (
        db.UniqueConstraint("kayit_id", "degerlendiren_id"),
        db.CheckConstraint("puan BETWEEN 1 AND 5", name="puan_araligi"),
        db.CheckConstraint("degerlendiren_id <> degerlendirilen_id", name="kendini_degerlendiremez"),
    )

    id = db.Column(db.Integer, primary_key=True)
    kayit_id = db.Column(db.Integer, db.ForeignKey("sahiplendirme_kayitlari.id"), nullable=False)
    degerlendiren_id = _kullanici_fk(nullable=False)
    degerlendirilen_id = _kullanici_fk(nullable=False, index=True)
    puan = db.Column(db.Integer, nullable=False)
    yorum = db.Column(db.String(500))
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)

    degerlendiren = db.relationship("Kullanici", foreign_keys=[degerlendiren_id])
    degerlendirilen = db.relationship("Kullanici", foreign_keys=[degerlendirilen_id])

    def to_dict(self):
        return {
            "id": self.id,
            "kayit_id": self.kayit_id,
            "degerlendiren": self.degerlendiren.ozet(),
            "degerlendirilen_id": self.degerlendirilen_id,
            "puan": self.puan,
            "yorum": self.yorum,
            "tarih": _iso(self.tarih),
        }


# ================================================================== İLETİŞİM
# ---------------------------------------------------------------- 17. Konuşmalar
class Konusma(db.Model):
    """
    Bir ilan hakkında tam olarak iki kişi arasındaki yazışma. kullanici_a_id her zaman küçük id'dir
    (aynı iki kişi + aynı ilan için tek satır). Başvuru yapılınca basvuru_id doldurulur.
    Konuşma kapandıktan (kapanma_tarihi) 1 yıl sonra mesajları silinir, konuşma kaydı kalır.
    """
    __tablename__ = "konusmalar"
    __table_args__ = (
        db.UniqueConstraint("hayvan_id", "kullanici_a_id", "kullanici_b_id"),
        db.CheckConstraint("kullanici_a_id < kullanici_b_id", name="kullanici_sirasi"),
    )

    id = db.Column(db.Integer, primary_key=True)
    # Boş (NULL) ise bir ilana bağlı olmayan "destek" konuşmasıdır: kullanıcı ↔ yönetici (İletişim sayfası)
    hayvan_id = db.Column(db.Integer, db.ForeignKey("hayvanlar.id"), nullable=True, index=True)
    basvuru_id = db.Column(db.Integer, db.ForeignKey("sahiplendirme_basvurulari.id"), unique=True)
    kullanici_a_id = _kullanici_fk(nullable=False, index=True)
    kullanici_b_id = _kullanici_fk(nullable=False, index=True)
    son_mesaj_tarihi = db.Column(db.DateTime, index=True)
    kapanma_tarihi = db.Column(db.DateTime, index=True)  # ilan kapandı / başvuru sonuçlandı
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    hayvan = db.relationship("Hayvan")
    basvuru = db.relationship("SahiplendirmeBasvurusu")
    kullanici_a = db.relationship("Kullanici", foreign_keys=[kullanici_a_id])
    kullanici_b = db.relationship("Kullanici", foreign_keys=[kullanici_b_id])
    # Mesajlar listesi servislerde sayfalı sorguyla okunur; bu ilişki sadece silme zinciri içindir.
    mesajlar = db.relationship(
        "Mesaj", back_populates="konusma", cascade="all, delete-orphan", passive_deletes=True,
    )

    @staticmethod
    def sirala(kullanici_id_1, kullanici_id_2):
        """Konuşma oluştururken / ararken kullanılacak (kullanici_a_id, kullanici_b_id) çifti."""
        return min(kullanici_id_1, kullanici_id_2), max(kullanici_id_1, kullanici_id_2)

    def katilimci_mi(self, kullanici_id):
        return kullanici_id in (self.kullanici_a_id, self.kullanici_b_id)

    @property
    def destek_mi(self):
        """İlana bağlı olmayan, yöneticiyle yapılan iletişim konuşması."""
        return self.hayvan_id is None

    @property
    def konu(self):
        """Bildirim metinlerinde kullanılan kısa konu: ilan adı ya da 'İletişim'."""
        return self.hayvan.ad if self.hayvan else "İletişim"

    def karsi_taraf(self, kullanici_id):
        return self.kullanici_b if kullanici_id == self.kullanici_a_id else self.kullanici_a

    def to_dict(self, bakan_id, okunmamis=0):
        """`bakan_id`: listeyi gören kullanıcı (karşı taraf ona göre seçilir)."""
        return {
            "id": self.id,
            "hayvan": self.hayvan.ozet() if self.hayvan else None,
            "destek": self.destek_mi,
            "basvuru_id": self.basvuru_id,
            "karsi_taraf": self.karsi_taraf(bakan_id).ozet(),
            "okunmamis": okunmamis,
            "son_mesaj_tarihi": _iso(self.son_mesaj_tarihi),
            "kapanma_tarihi": _iso(self.kapanma_tarihi),
            "olusturma_tarihi": _iso(self.olusturma_tarihi),
        }


# ---------------------------------------------------------------- 18. Mesajlar
class Mesaj(db.Model):
    __tablename__ = "mesajlar"
    __table_args__ = (db.Index("ix_mesajlar_konusma_tarih", "konusma_id", "tarih"),)

    id = db.Column(db.Integer, primary_key=True)
    konusma_id = db.Column(
        db.Integer, db.ForeignKey("konusmalar.id", ondelete="CASCADE"), nullable=False
    )
    gonderen_id = _kullanici_fk("SET NULL")  # sistem mesajında boş
    tur = db.Column(enum_tipi(MesajTuru), nullable=False, default=MesajTuru.METIN)
    metin = db.Column(db.Text, nullable=False)  # en fazla 1000 karakter (şemada)
    uyari_var = db.Column(db.Boolean, nullable=False, default=False)  # telefon/IBAN/"kapora" kalıbı
    okundu = db.Column(db.Boolean, nullable=False, default=False)
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)

    konusma = db.relationship("Konusma", back_populates="mesajlar")
    bulusma = db.relationship(
        "BulusmaOnerisi", back_populates="mesaj", uselist=False,
        cascade="all, delete-orphan", passive_deletes=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "konusma_id": self.konusma_id,
            "gonderen_id": self.gonderen_id,
            "tur": self.tur,
            "metin": self.metin,
            "uyari_var": self.uyari_var,
            "okundu": self.okundu,
            "tarih": _iso(self.tarih),
            "bulusma": self.bulusma.to_dict() if self.bulusma else None,
        }


# ---------------------------------------------------------------- 19. Buluşma önerileri
class BulusmaOnerisi(db.Model):
    """Mesajlaşmanın içinde gösterilen buluşma kartı; her öneri bir bulusma_onerisi mesajına bağlı."""
    __tablename__ = "bulusma_onerileri"

    id = db.Column(db.Integer, primary_key=True)
    konusma_id = db.Column(
        db.Integer, db.ForeignKey("konusmalar.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mesaj_id = db.Column(
        db.Integer, db.ForeignKey("mesajlar.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    oneren_id = _kullanici_fk(nullable=False)
    tarih_saat = db.Column(db.DateTime, nullable=False)  # gelecekte olmalı (serviste)
    yer = db.Column(db.String(200), nullable=False)
    not_metni = db.Column(db.String(500))
    durum = db.Column(enum_tipi(BulusmaDurumu), nullable=False, default=BulusmaDurumu.ONERILDI)
    yanit_tarihi = db.Column(db.DateTime)

    mesaj = db.relationship("Mesaj", back_populates="bulusma")

    def to_dict(self):
        return {
            "id": self.id,
            "konusma_id": self.konusma_id,
            "oneren_id": self.oneren_id,
            "tarih_saat": _iso(self.tarih_saat),
            "yer": self.yer,
            "not_metni": self.not_metni,
            "durum": self.durum,
            "yanit_tarihi": _iso(self.yanit_tarihi),
        }


# ---------------------------------------------------------------- 20. Bildirimler
class Bildirim(db.Model):
    """`tur` düz metindir; değerler sabitler.BildirimTuru'ndan gelir (yeni tür migration istemez)."""
    __tablename__ = "bildirimler"
    __table_args__ = (
        db.Index("ix_bildirimler_kullanici_okundu_tarih", "kullanici_id", "okundu", "tarih"),
    )

    id = db.Column(db.Integer, primary_key=True)
    kullanici_id = _kullanici_fk("CASCADE", nullable=False)
    tur = db.Column(db.String(40), nullable=False)
    baslik = db.Column(db.String(150), nullable=False)
    metin = db.Column(db.String(500))
    hedef_tur = db.Column(db.String(30))  # sabitler.HedefTuru
    hedef_id = db.Column(db.Integer)
    okundu = db.Column(db.Boolean, nullable=False, default=False)
    eposta_gonderildi = db.Column(db.Boolean, nullable=False, default=False)
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)

    def to_dict(self):
        return {
            "id": self.id,
            "tur": self.tur,
            "baslik": self.baslik,
            "metin": self.metin,
            "hedef_tur": self.hedef_tur,
            "hedef_id": self.hedef_id,
            "okundu": self.okundu,
            "tarih": _iso(self.tarih),
        }


# ================================================================== MODERASYON VE KAYIT
# ---------------------------------------------------------------- 21. Şikayetler
class Sikayet(db.Model):
    """`hedef_id` yabancı anahtar değildir: hedef silinse/anonimleşse de şikayet kalır."""
    __tablename__ = "sikayetler"
    __table_args__ = (
        db.Index("ix_sikayetler_hedef", "hedef_tur", "hedef_id"),
        db.Index("ix_sikayetler_durum_tarih", "durum", "tarih"),
    )

    id = db.Column(db.Integer, primary_key=True)
    bildiren_id = _kullanici_fk("SET NULL")
    hedef_tur = db.Column(enum_tipi(SikayetHedefi), nullable=False)
    hedef_id = db.Column(db.Integer, nullable=False)
    neden = db.Column(enum_tipi(SikayetNedeni), nullable=False)
    aciklama = db.Column(db.Text)
    durum = db.Column(enum_tipi(SikayetDurumu), nullable=False, default=SikayetDurumu.ACIK)
    ilgilenen_id = _kullanici_fk("SET NULL")  # moderatör
    karar = db.Column(db.Text)
    karar_tarihi = db.Column(db.DateTime)
    tarih = db.Column(db.DateTime, nullable=False, default=simdi)

    bildiren = db.relationship("Kullanici", foreign_keys=[bildiren_id])
    ilgilenen = db.relationship("Kullanici", foreign_keys=[ilgilenen_id])

    def to_dict(self):
        return {
            "id": self.id,
            "bildiren": self.bildiren.ozet() if self.bildiren else None,
            "hedef_tur": self.hedef_tur,
            "hedef_id": self.hedef_id,
            "neden": self.neden,
            "aciklama": self.aciklama,
            "durum": self.durum,
            "ilgilenen_id": self.ilgilenen_id,
            "karar": self.karar,
            "karar_tarihi": _iso(self.karar_tarihi),
            "tarih": _iso(self.tarih),
        }


# ---------------------------------------------------------------- 22. İşlem kayıtları
class IslemKaydi(db.Model):
    """
    Önemli işlemlerin geçmişi. app/utils/audit.py → islem_kaydet() yazar.
    `hedef_tablo` + `hedef_id` hangi kayıtla ilgili olduğunu gösterir; kayıt sonradan
    silinse de log kalsın diye yabancı anahtar değildir. `detay`a e-posta/telefon yazılmaz.
    """
    __tablename__ = "islem_kayitlari"

    id = db.Column(db.Integer, primary_key=True)
    kullanici_id = _kullanici_fk("SET NULL")
    islem_turu = db.Column(db.String(50), nullable=False, index=True)
    hedef_tablo = db.Column(db.String(50))
    hedef_id = db.Column(db.Integer)
    detay = db.Column(db.Text)
    ip_adresi = db.Column(db.String(45))
    tarih = db.Column(db.DateTime, nullable=False, default=simdi, index=True)

    kullanici = db.relationship("Kullanici")

    def to_dict(self):
        return {
            "id": self.id,
            "kullanici_id": self.kullanici_id,
            "kullanici": (
                {
                    "id": self.kullanici.id,
                    "ad_soyad": self.kullanici.ad_soyad,
                    "email": self.kullanici.email,
                    "rol": self.kullanici.rol,
                }
                if self.kullanici
                else None
            ),
            "islem_turu": self.islem_turu,
            "hedef_tablo": self.hedef_tablo,
            "hedef_id": self.hedef_id,
            "detay": self.detay,
            "ip_adresi": self.ip_adresi,
            "tarih": _iso(self.tarih),
        }


# ---------------------------------------------------------------- 23. Kayıtlı aramalar
class KayitliArama(db.Model):
    """'Bu aramaya uyan yeni ilan gelince haber ver.' Filtreler GET /api/animals parametreleridir."""
    __tablename__ = "kayitli_aramalar"

    id = db.Column(db.Integer, primary_key=True)
    kullanici_id = _kullanici_fk("CASCADE", nullable=False, index=True)
    ad = db.Column(db.String(100))
    filtre_json = db.Column(db.Text, nullable=False)
    bildirim_istiyor = db.Column(db.Boolean, nullable=False, default=True)
    son_bildirim_tarihi = db.Column(db.DateTime)  # bundan sonra yayına giren ilanlar bildirilir
    olusturma_tarihi = db.Column(db.DateTime, nullable=False, default=simdi)

    @property
    def filtre(self):
        try:
            return json.loads(self.filtre_json or "{}")
        except ValueError:
            return {}

    @filtre.setter
    def filtre(self, deger):
        self.filtre_json = json.dumps(deger or {}, ensure_ascii=False, sort_keys=True)

    def to_dict(self):
        return {
            "id": self.id,
            "ad": self.ad,
            "filtre": self.filtre,
            "bildirim_istiyor": self.bildirim_istiyor,
            "son_bildirim_tarihi": _iso(self.son_bildirim_tarihi),
            "olusturma_tarihi": _iso(self.olusturma_tarihi),
        }
