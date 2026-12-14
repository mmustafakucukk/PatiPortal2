import hmac
import os
from flask import Flask, abort, request, send_from_directory
from werkzeug.routing import IntegerConverter
from config import CONFIG_MAP, canli_ayarlari_dogrula
from app.extensions import db, migrate, login_manager, limiter, csrf
from app.utils.responses import basarili_yanit, hata_yaniti


class GuvenliInt(IntegerConverter):
    """Yoldaki sayıları veritabanı tam sayı sınırıyla kısıtlar (aşırı büyük sayı → 404, 500 değil)."""

    def __init__(self, map, fixed_digits=0, min=None, max=9223372036854775807, signed=False):
        super().__init__(map, fixed_digits=fixed_digits, min=min, max=max, signed=signed)


def _guvenlik_basliklari(app):
    csp = "; ".join([
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' https://fonts.gstatic.com",
        "img-src 'self' data: blob: https://catrescues.org",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])

    @app.after_request
    def basliklari_ekle(yanit):
        yanit.headers.setdefault("Content-Security-Policy", csp)
        yanit.headers.setdefault("X-Content-Type-Options", "nosniff")
        yanit.headers.setdefault("X-Frame-Options", "DENY")
        yanit.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        yanit.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        yanit.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if app.config.get("SESSION_COOKIE_SECURE"):
            yanit.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.path.startswith("/api/"):
            yanit.headers.setdefault("Cache-Control", "no-store")
        return yanit


def create_app(ortam=None):
    ortam_belirtildi = ortam or os.getenv("FLASK_ENV")
    secili_ortam = ortam_belirtildi or "development"

    proje_koku = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    static_dizini = os.path.join(proje_koku, "static")
    pages_dizini = os.path.join(proje_koku, "pages")

    app = Flask(
        __name__,
        static_folder=static_dizini,
        static_url_path="/static",
    )
    app.json.ensure_ascii = False
    app.config.from_object(CONFIG_MAP.get(secili_ortam, CONFIG_MAP["development"]))
    if secili_ortam == "production":
        canli_ayarlari_dogrula(app.config)
    elif not ortam_belirtildi:
        app.logger.warning("FLASK_ENV tanımlı değil; geliştirme modunda çalışılıyor. Canlıda FLASK_ENV=production kullanın.")

    if app.config.get("ILAN_ONAYI_ATLA") and not app.testing:
        app.logger.warning("ILAN_ONAYI_ATLA açık: yeni ilanlar moderatör onayı OLMADAN yayınlanıyor.")

    app.url_map.converters["int"] = GuvenliInt
    _guvenlik_basliklari(app)

    # Eklentileri uygulamaya bağla
    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    login_manager.init_app(app)
    limiter.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def kullanici_yukle(user_id):
        from app.models import Kullanici

        kimlik, _, imza = str(user_id).partition(".")
        try:
            kid = int(kimlik)
        except (TypeError, ValueError):
            return None
        kullanici = db.session.get(Kullanici, kid)
        if kullanici is None:
            return None
        if imza:
            return kullanici if hmac.compare_digest(imza, kullanici.oturum_imzasi()) else None
        # İmzasız kimlik yalnızca testlerde (oturumu elle kuran yardımcılar) kabul edilir.
        return kullanici if app.testing else None

    # Yetkisiz isteklerde HTML yönlendirmesi yerine JSON 401 döndür
    @login_manager.unauthorized_handler
    def yetkisiz_erisim():
        return hata_yaniti("Bu işlem için giriş yapmanız gerekiyor.", 401)

    # Global hata yakalayıcılar (HTML yerine her zaman JSON)
    _hata_yakalayicilari_kaydet(app)

    from app.utils.hatalar import hata_yakalayicilarini_kaydet
    from app.routes.auth import auth_bp
    from app.routes.users import users_bp
    from app.routes.animals import animals_bp
    from app.routes.photos import photos_bp, uploads_bp
    from app.routes.vaccinations import vaccinations_bp
    from app.routes.species import species_bp
    from app.routes.applications import applications_bp
    from app.routes.adoptions import adoptions_bp
    from app.routes.messages import messages_bp
    from app.routes.notifications import notifications_bp
    from app.routes.favorites import favorites_bp
    from app.routes.moderation import moderation_bp
    from app.routes.stats import stats_bp
    from app.routes.audit_logs import audit_logs_bp

    hata_yakalayicilarini_kaydet(app)
    for blueprint in (
        auth_bp,
        users_bp,
        animals_bp,
        photos_bp,
        uploads_bp,
        vaccinations_bp,
        species_bp,
        applications_bp,
        adoptions_bp,
        messages_bp,
        notifications_bp,
        favorites_bp,
        moderation_bp,
        stats_bp,
        audit_logs_bp,
    ):
        app.register_blueprint(blueprint)

    # Sağlık kontrolü
    @app.get("/api/health")
    def saglik_kontrolu():
        return basarili_yanit({"durum": "calisiyor", "ortam": secili_ortam})

    # Frontend sayfalarını sun
    @app.get("/")
    def anasayfa():
        if os.path.exists(os.path.join(pages_dizini, "index.html")):
            return send_from_directory(pages_dizini, "index.html")
        return basarili_yanit({"mesaj": "PatiPortal 2 API çalışıyor."})

    @app.get("/<path:dosya_yolu>")
    def sayfa_sun(dosya_yolu):
        if dosya_yolu.startswith("api/"):
            abort(404)
        tam_yol = os.path.join(pages_dizini, dosya_yolu)
        if os.path.isfile(tam_yol):
            return send_from_directory(pages_dizini, dosya_yolu)
        abort(404)

    # CLI komutları (flask seed)
    from app.seed import cli_komutlarini_kaydet
    cli_komutlarini_kaydet(app)

    return app


def _hata_yakalayicilari_kaydet(app):
    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def csrf_hatasi(err):
        return hata_yaniti("Güvenlik doğrulaması (CSRF) başarısız. Sayfayı yenileyip tekrar deneyin.", 400)

    @app.errorhandler(400)
    def bad_request(err):
        return hata_yaniti("Geçersiz istek.", 400)

    @app.errorhandler(401)
    def unauthorized(err):
        return hata_yaniti("Kimlik doğrulama gerekli.", 401)

    @app.errorhandler(403)
    def forbidden(err):
        return hata_yaniti("Bu işlem için yetkiniz yok.", 403)

    @app.errorhandler(404)
    def not_found(err):
        return hata_yaniti("İstenen kaynak bulunamadı.", 404)

    @app.errorhandler(429)
    def too_many_requests(err):
        return hata_yaniti("Çok fazla istek gönderildi. Lütfen biraz bekleyin.", 429)

    @app.errorhandler(OverflowError)
    def cok_buyuk_sayi(err):
        return hata_yaniti("Gönderilen sayı izin verilen aralığın dışında.", 400)

    @app.errorhandler(RecursionError)
    def cok_derin_veri(err):
        return hata_yaniti("Gönderilen veri çok karmaşık.", 400)

    @app.errorhandler(500)
    def internal_error(err):
        return hata_yaniti("Sunucu tarafında beklenmeyen bir hata oluştu.", 500)