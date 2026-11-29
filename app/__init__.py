import os
from flask import Flask, abort, send_from_directory
from config import CONFIG_MAP
from app.extensions import db, migrate, login_manager, limiter, csrf
from app.utils.responses import basarili_yanit, hata_yaniti


def create_app(ortam=None):
    secili_ortam = ortam or os.getenv("FLASK_ENV", "development")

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

    # Eklentileri uygulamaya bağla
    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    login_manager.init_app(app)
    limiter.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def kullanici_yukle(user_id):
        from app.models import Kullanici

        try:
            kid = int(user_id)
        except (TypeError, ValueError):
            return None
        return db.session.get(Kullanici, kid)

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

    @app.errorhandler(500)
    def internal_error(err):
        return hata_yaniti("Sunucu tarafında beklenmeyen bir hata oluştu.", 500)