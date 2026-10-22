from functools import wraps
from flask_login import current_user

from app.sabitler import Rol
from app.utils.responses import hata_yaniti

ROL_KULLANICI = Rol.KULLANICI.value
ROL_MODERATOR = Rol.MODERATOR.value
ROL_ADMIN = Rol.ADMIN.value


def _aktif_oturum_kontrolu():
    """Kullanıcının giriş yapmış, aktif ve askıya alınmamış olduğunu doğrular."""
    if not current_user.is_authenticated:
        return hata_yaniti("Bu işlem için giriş yapmanız gerekiyor.", 401)
    if getattr(current_user, "askiya_alindi", False):
        return hata_yaniti("Hesabınız askıya alınmıştır.", 403)
    if not current_user.is_active:
        return hata_yaniti("Hesabınız pasif durumdadır.", 403)
    return None


def giris_gerekli(f):
    """Giriş yapmış, aktif herhangi bir kullanıcı."""
    @wraps(f)
    def sarici(*args, **kwargs):
        hata = _aktif_oturum_kontrolu()
        if hata:
            return hata
        return f(*args, **kwargs)
    return sarici


def dogrulanmis_kullanici(f):
    """E-posta adresini doğrulamış, aktif kullanıcı (ilan açma, başvuru, mesajlaşma)."""
    @wraps(f)
    def sarici(*args, **kwargs):
        hata = _aktif_oturum_kontrolu()
        if hata:
            return hata
        if not getattr(current_user, "eposta_dogrulandi", False):
            return hata_yaniti(
                "Bu işlem için önce e-posta adresinizi doğrulamanız gerekiyor.", 403
            )
        return f(*args, **kwargs)
    return sarici


def moderator_gerekli(f):
    """Moderatör veya sistem yöneticisi."""
    @wraps(f)
    def sarici(*args, **kwargs):
        hata = _aktif_oturum_kontrolu()
        if hata:
            return hata
        if not getattr(current_user, "moderator_mu", False):
            return hata_yaniti("Bu işlem sadece moderatörler ve yöneticiler içindir.", 403)
        return f(*args, **kwargs)
    return sarici


def admin_gerekli(f):
    """Sadece sistem yöneticisi."""
    @wraps(f)
    def sarici(*args, **kwargs):
        hata = _aktif_oturum_kontrolu()
        if hata:
            return hata
        if not getattr(current_user, "admin_mi", False):
            return hata_yaniti("Bu işlem sadece sistem yöneticileri içindir.", 403)
        return f(*args, **kwargs)
    return sarici