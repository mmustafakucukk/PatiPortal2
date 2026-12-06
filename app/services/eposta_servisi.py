"""
E-posta gönderimi (SMTP) – PatiPortal 2.

- MAIL_SUNUCU tanımlıysa e-posta gerçekten gönderilir (arka plan iş parçacığında; istek beklemez).
- MAIL_SUNUCU yoksa e-posta gönderilmez: geliştirmede bağlantı sunucu günlüğüne yazılır,
  canlıda ise uyarı düşülür (kullanıcı e-posta alamaz).
- Testte (TESTING) e-postalar app.extensions["eposta_kutusu"] listesinde toplanır.
"""

import smtplib
import ssl
import threading
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from urllib.parse import quote

from flask import current_app


def _gonder(ayar, mesaj):
    """SMTP'ye bağlanıp mesajı yollar. Hata olursa yutar ve günlüğe yazar (istek bozulmasın)."""
    try:
        baglanti_zamani = 15
        if ayar["tls"] == "ssl":
            sunucu = smtplib.SMTP_SSL(ayar["sunucu"], ayar["port"], timeout=baglanti_zamani,
                                      context=ssl.create_default_context())
        else:
            sunucu = smtplib.SMTP(ayar["sunucu"], ayar["port"], timeout=baglanti_zamani)
        with sunucu:
            if ayar["tls"] == "starttls":
                sunucu.starttls(context=ssl.create_default_context())
            if ayar["kullanici"]:
                sunucu.login(ayar["kullanici"], ayar["sifre"] or "")
            sunucu.send_message(mesaj)
    except Exception:  # noqa: BLE001 – gönderim hatası isteği düşürmemeli
        ayar["log"].exception("E-posta gönderilemedi (alıcı: %s)", mesaj["To"])


def eposta_gonder(alici, konu, metin):
    """Tek bir düz metin e-posta gönderir. Gönderildi/kuyruğa alındıysa True döner."""
    uygulama = current_app._get_current_object()
    log = uygulama.logger

    if uygulama.testing:
        kutu = uygulama.extensions.setdefault("eposta_kutusu", [])
        kutu.append({"alici": alici, "konu": konu, "metin": metin})
        return True

    sunucu = uygulama.config.get("MAIL_SUNUCU")
    if not sunucu:
        if uygulama.debug:
            log.info("E-posta (SMTP tanımlı değil) → %s | %s\n%s", alici, konu, metin)
        else:
            log.warning("MAIL_SUNUCU tanımlı değil: e-posta gönderilemedi (alıcı: %s, konu: %s)", alici, konu)
        return False

    mesaj = EmailMessage()
    ad, adres = parseaddr(uygulama.config["MAIL_GONDEREN"])
    mesaj["From"] = formataddr((ad, adres))
    mesaj["To"] = alici
    mesaj["Subject"] = konu
    mesaj.set_content(metin)

    ayar = {
        "sunucu": sunucu,
        "port": uygulama.config["MAIL_PORT"],
        "tls": (uygulama.config.get("MAIL_TLS") or "starttls").lower(),
        "kullanici": uygulama.config.get("MAIL_KULLANICI"),
        "sifre": uygulama.config.get("MAIL_SIFRE"),
        "log": log,
    }
    threading.Thread(target=_gonder, args=(ayar, mesaj), daemon=True).start()
    return True


def _baglanti(yol, token):
    return f"{current_app.config['SITE_URL']}{yol}?token={quote(token)}"


def dogrulama_epostasi_gonder(kullanici, token):
    baglanti = _baglanti("/eposta-dogrula.html", token)
    return eposta_gonder(
        kullanici.email,
        "PatiPortal – E-posta adresinizi doğrulayın",
        f"Merhaba {kullanici.ad_soyad},\n\n"
        "PatiPortal hesabınızı kullanmaya başlamak için e-posta adresinizi doğrulayın:\n"
        f"{baglanti}\n\n"
        "Bağlantı 24 saat geçerlidir. Bu hesabı siz açmadıysanız bu e-postayı yok sayabilirsiniz.\n\n"
        "PatiPortal",
    )


def sifre_sifirlama_epostasi_gonder(kullanici, token):
    baglanti = _baglanti("/sifre-sifirla.html", token)
    return eposta_gonder(
        kullanici.email,
        "PatiPortal – Şifre sıfırlama",
        f"Merhaba {kullanici.ad_soyad},\n\n"
        "Şifrenizi sıfırlamak için aşağıdaki bağlantıyı kullanın:\n"
        f"{baglanti}\n\n"
        "Bağlantı 1 saat geçerlidir ve yalnızca bir kez kullanılabilir. "
        "Bu isteği siz yapmadıysanız bu e-postayı yok sayın; şifreniz değişmez.\n\n"
        "PatiPortal",
    )
