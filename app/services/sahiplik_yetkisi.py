"""
İlan sahipliği ve kullanıcı engelleme kontrolleri (kurum_yetkisi.py yerine).

Kural:
- İlanı sadece sahibi düzenleyebilir, fotoğraf/aşı ekleyebilir, kapatabilir.
- Moderatör/admin her ilanı onaylayabilir, reddedebilir veya yayından kaldırabilir;
  ancak başkasının ilanını düzenleyemez.
- İki kullanıcı arasında herhangi bir yönde engelleme varsa mesajlaşma ve başvuru kapalıdır.
"""

from flask_login import current_user
from sqlalchemy import and_, exists, or_

from app.extensions import db
from app.models import Engelleme
from app.utils.hatalar import ApiHatasi


def ilan_sahibi_mi(hayvan, kullanici=None):
    kisi = kullanici if kullanici is not None else current_user
    return bool(kisi and kisi.is_authenticated and hayvan.sahip_id == kisi.id)


def ilan_sahibi_kontrol(hayvan):
    if not ilan_sahibi_mi(hayvan):
        raise ApiHatasi("Bu ilan üzerinde işlem yapma yetkiniz yok.", 403)


def engelli_mi(kullanici_a_id, kullanici_b_id):
    """İki kullanıcı arasında tek veya çift yönlü engelleme var mı?"""
    if not kullanici_a_id or not kullanici_b_id or kullanici_a_id == kullanici_b_id:
        return False
    return bool(
        db.session.scalar(
            db.select(
                exists().where(
                    or_(
                        and_(
                            Engelleme.engelleyen_id == kullanici_a_id,
                            Engelleme.engellenen_id == kullanici_b_id,
                        ),
                        and_(
                            Engelleme.engelleyen_id == kullanici_b_id,
                            Engelleme.engellenen_id == kullanici_a_id,
                        ),
                    )
                )
            )
        )
    )


def engelleme_kontrol(diger_kullanici_id, mesaj="Bu kullanıcıyla etkileşim kurulamaz."):
    if engelli_mi(current_user.id, diger_kullanici_id):
        raise ApiHatasi(mesaj, 403)