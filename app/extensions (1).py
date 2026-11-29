from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import MetaData

# Kısıtlara (FK, UQ, CK, index) sabit isim verilir. SQLite'ta Alembic batch modu isimsiz
# kısıtları sonradan değiştiremez/silemez; isim kuralı migration'ları iki veritabanında da
# (SQLite ve PostgreSQL) aynı ve geri alınabilir yapar.
ISIM_KURALI = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=ISIM_KURALI))
migrate = Migrate()
login_manager = LoginManager()
limiter = Limiter(key_func=get_remote_address)
csrf = CSRFProtect()
