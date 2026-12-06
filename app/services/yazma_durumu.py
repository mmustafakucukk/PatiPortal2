"""
"Yazıyor…" göstergesi için kısa ömürlü durum – PatiPortal 2.

Veritabanına yazılmaz: yazıyor bilgisi birkaç saniye geçerli, geçici bir bilgidir.
Kayıtlar süresi dolunca kendiliğinden geçersiz olur.

Not: durum işlem (process) belleğinde tutulur. Canlıda birden çok işçi *işlem* (gunicorn -w 3)
çalıştırılırsa gösterge güvenilir olmaz; tek işlem + çok iş parçacığı kullanın
(gunicorn -w 1 --threads 8 / waitress) ya da bu modülü Redis'e taşıyın.
"""

import threading
import time

YAZIYOR_SURESI_SN = 5      # son bildirimden sonra bu kadar süre "yazıyor" sayılır
TEMIZLIK_ESIGI = 2000      # bu kadar kayıt birikirse süresi dolanlar silinir

_kayitlar = {}             # (konusma_id, kullanici_id) -> son bildirim zamanı (monotonic)
_kilit = threading.Lock()


def _simdi():
    return time.monotonic()


def isaretle(konusma_id, kullanici_id):
    with _kilit:
        _kayitlar[(konusma_id, kullanici_id)] = _simdi()
        if len(_kayitlar) > TEMIZLIK_ESIGI:
            sinir = _simdi() - YAZIYOR_SURESI_SN
            for anahtar in [a for a, z in _kayitlar.items() if z < sinir]:
                del _kayitlar[anahtar]


def temizle(konusma_id, kullanici_id):
    """Mesaj gönderilince gösterge hemen kapanır."""
    with _kilit:
        _kayitlar.pop((konusma_id, kullanici_id), None)


def yaziyor_mu(konusma_id, kullanici_id):
    with _kilit:
        zaman = _kayitlar.get((konusma_id, kullanici_id))
    return zaman is not None and (_simdi() - zaman) <= YAZIYOR_SURESI_SN
