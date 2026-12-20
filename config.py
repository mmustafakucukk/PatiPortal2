import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()

PROJE_KOKU = os.path.dirname(os.path.abspath(__file__))


VARSAYILAN_SECRET_KEY = "gelistirme-icin-gecici-anahtar"


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", VARSAYILAN_SECRET_KEY)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    RATELIMIT_STORAGE_URI = "memory://"
    WTF_CSRF_ENABLED = True
    FERNET_KEY = os.getenv("FERNET_KEY")

    # Oturum ve istek sınırları
    PERMANENT_SESSION_LIFETIME = timedelta(days=14)

    # Yeni ilanlar moderatör onayından sonra yayına girer (varsayılan: false = onay gerekir).
    # true yapılırsa ilanlar onay beklemeden doğrudan yayına çıkar (yalnızca deneme için).
    ILAN_ONAYI_ATLA = os.getenv("ILAN_ONAYI_ATLA", "false").strip().lower() in ("1", "true", "evet", "yes")

    # E-posta gönderimi (SMTP). MAIL_SUNUCU boşsa e-posta gönderilmez, bağlantı sunucu günlüğüne yazılır.
    MAIL_SUNUCU = os.getenv("MAIL_SUNUCU")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_KULLANICI = os.getenv("MAIL_KULLANICI")
    MAIL_SIFRE = os.getenv("MAIL_SIFRE")
    MAIL_GONDEREN = os.getenv("MAIL_GONDEREN", "PatiPortal <no-reply@patiportal.local>")
    MAIL_TLS = os.getenv("MAIL_TLS", "starttls")  # starttls | ssl | yok
    # E-postalardaki bağlantıların kökü (sonunda / olmadan)
    SITE_URL = os.getenv("SITE_URL", "http://127.0.0.1:5000").rstrip("/")

    # Bölüm 4 – fotoğraf / belge yükleme ve aşı takibi
    UPLOAD_KLASORU = os.getenv("UPLOAD_KLASORU", os.path.join(PROJE_KOKU, "uploads"))
    MAX_CONTENT_LENGTH = 60 * 1024 * 1024  # tek istekte en fazla 60 MB (birden çok fotoğraf)
    FOTO_MAKS_BAYT = 10 * 1024 * 1024      # fotoğraf başına en fazla 10 MB
    FOTO_MAKS_ADET = 10                    # tek seferde en fazla 10 fotoğraf
    FOTO_BUYUK_PIKSEL = 1200               # detay sayfası
    FOTO_KUCUK_PIKSEL = 400                # kartlar
    BELGE_MAKS_BAYT = 10 * 1024 * 1024     # aşı belgesi (PDF/resim)
    ASI_YAKLASIYOR_GUN = 7                 # aşı durumu "yaklasiyor" sayılacak gün


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///patiportal.db")


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    ILAN_ONAYI_ATLA = False  # .env değerinden etkilenmesin; testler onay akışını sınar


class ProductionConfig(BaseConfig):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


def canli_ayarlari_dogrula(config):
    """Canlıda (production) güvensiz varsayılanlarla açılmayı engeller."""
    eksikler = []
    anahtar = config.get("SECRET_KEY") or ""
    if anahtar == VARSAYILAN_SECRET_KEY or len(anahtar) < 24:
        eksikler.append("SECRET_KEY (en az 24 karakterlik rastgele bir değer olmalı)")
    if not config.get("SQLALCHEMY_DATABASE_URI"):
        eksikler.append("DATABASE_URL")
    if not config.get("FERNET_KEY"):
        eksikler.append("FERNET_KEY")
    if not str(config.get("SITE_URL", "")).startswith("https://"):
        eksikler.append("SITE_URL (https:// ile başlamalı)")
    if eksikler:
        raise RuntimeError("Canlı ortam için eksik/güvensiz ayarlar: " + ", ".join(eksikler))


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}