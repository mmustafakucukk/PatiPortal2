"""
Şifreleme ve özet (hash) yardımcıları.

1) Kişisel veriyi (telefon) şifreleme – Fernet
   Anahtar .env'deki FERNET_KEY'dir. Üretmek için:
       python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

   Anahtar değiştirme (rotasyon): FERNET_KEY'e virgülle birden fazla anahtar yazılabilir.
       FERNET_KEY=yeni_anahtar,eski_anahtar
   Yeni veriler İLK anahtarla şifrelenir; eski anahtarla şifrelenmiş veriler okunmaya devam eder.

   Geliştirme ve testte anahtar yoksa veya geçersizse SECRET_KEY'den türetilir.
   Canlıda (production) anahtar yoksa uygulama hata verir; sessizce zayıf anahtar kullanılmaz.

2) Özet (SHA-256)
   - Tek kullanımlık e-posta token'ları veritabanına özet olarak yazılır (eposta_tokenlari.token_hash).
   - Kara listedeki e-postalar düz metin değil özet olarak tutulur (kara_liste.email_hash).
"""

import base64
import hashlib
import os
import secrets

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from flask import current_app

TOKEN_BAYT = 32  # secrets.token_urlsafe(32) → 43 karakterlik URL güvenli metin


# ------------------------------------------------------------------ Fernet
def _anahtar_listesi():
    ham = current_app.config.get("FERNET_KEY") or os.getenv("FERNET_KEY") or ""
    return [parca.strip() for parca in ham.split(",") if parca.strip()]


def _gelistirme_anahtari():
    ozet_bayt = hashlib.sha256(current_app.config["SECRET_KEY"].encode()).digest()
    return Fernet(base64.urlsafe_b64encode(ozet_bayt))


def _fernet():
    try:
        anahtarlar = [Fernet(anahtar) for anahtar in _anahtar_listesi()]
    except (TypeError, ValueError):
        anahtarlar = []

    if anahtarlar:
        return MultiFernet(anahtarlar)
    if not (current_app.debug or current_app.testing):
        raise RuntimeError("FERNET_KEY .env dosyasında tanımlı değil veya geçersiz.")
    return MultiFernet([_gelistirme_anahtari()])


def sifrele(metin):
    """Metni şifreler. None → None, boş metin → None (boş telefon saklanmaz)."""
    if metin is None or metin == "":
        return None
    return _fernet().encrypt(str(metin).encode()).decode()


def coz(sifreli_metin):
    """Şifreli metni çözer. Çözülemezse (anahtar değişmiş) None döner ve hatayı loglar."""
    if not sifreli_metin:
        return None
    try:
        return _fernet().decrypt(sifreli_metin.encode()).decode()
    except InvalidToken:
        current_app.logger.error("Şifreli alan çözülemedi (FERNET_KEY değişmiş olabilir).")
        return None


def yeniden_sifrele(sifreli_metin):
    """
    Anahtar rotasyonunda eski anahtarla şifrelenmiş veriyi ilk (yeni) anahtarla yeniden şifreler.
    Bir bakım betiğinde tüm telefon alanları için çağrılır.
    """
    if not sifreli_metin:
        return sifreli_metin
    return _fernet().rotate(sifreli_metin.encode()).decode()


# ------------------------------------------------------------------ Özet ve token
def ozet(metin):
    """Metnin SHA-256 özeti (64 karakter, küçük harf hex)."""
    return hashlib.sha256(metin.encode()).hexdigest()


def email_normalize(email):
    return (email or "").strip().lower()


def email_ozeti(email):
    """Kara liste için: küçük harfe çevrilmiş e-postanın özeti."""
    return ozet(email_normalize(email))


def yeni_token():
    """
    E-posta doğrulama / şifre sıfırlama bağlantısı için rastgele token üretir.
    Dönüş: (token, token_ozeti) – token bağlantıya konur, sadece özeti veritabanına yazılır.
    """
    token = secrets.token_urlsafe(TOKEN_BAYT)
    return token, ozet(token)
