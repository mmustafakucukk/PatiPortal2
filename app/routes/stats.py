"""
İstatistikler – PatiPortal 2

GET /api/stats/public  Herkes     Anasayfa sayaçları (yayındaki/acil ilan, sahiplendirilen, kullanıcı)
GET /api/stats         Moderatör  Yönetim ve moderasyon özet istatistikleri
"""

from flask import Blueprint

from app.services import istatistik_servisi
from app.utils.decorators import moderator_gerekli
from app.utils.responses import basarili_yanit

stats_bp = Blueprint("stats", __name__, url_prefix="/api/stats")


@stats_bp.get("/public")
def kamu_istatistikleri():
    return basarili_yanit(istatistik_servisi.kamu_istatistikleri())


@stats_bp.get("")
@moderator_gerekli
def yonetim_istatistikleri():
    return basarili_yanit(istatistik_servisi.yonetim_istatistikleri())