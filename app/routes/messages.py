"""
Uygulama içi mesajlaşma ve buluşma önerileri – PatiPortal 2

POST /api/conversations                    Doğrulanmış kull.  İlan için konuşma başlatır (veya mevcut olanı döner)
GET  /api/conversations                    Giriş yapmış       Kullanıcının konuşmaları (okunmamış sayısı dahil)
GET  /api/conversations/<id>/messages      Katılımcı          Konuşma mesajları (sayfalı); ?sonra_id=N → yalnızca N'den yeni mesajlar
POST /api/conversations/<id>/messages      Doğrulanmış kat.   Mesaj gönderir (dakikada en fazla 20)
POST /api/conversations/<id>/yaziyor       Katılımcı          "Yazıyor…" bildirir (yoklama yanıtında karsi_yaziyor olarak görünür)
PUT  /api/conversations/<id>/okundu        Katılımcı          Karşı tarafın mesajlarını okundu işaretler
POST /api/conversations/<id>/bulusma       Doğrulanmış kat.   Buluşma önerisi kartı gönderir
PUT  /api/bulusmalar/<id>/kabul            Karşı taraf        Buluşma önerisini kabul eder
PUT  /api/bulusmalar/<id>/reddet           Karşı taraf        Buluşma önerisini reddeder
PUT  /api/bulusmalar/<id>/iptal            Öneren             Buluşma önerisini iptal eder
POST /api/conversations/destek             Doğrulanmış kull.  İletişim: yöneticiyle konuşma açar, ilk mesajı gönderir
GET  /api/conversations/<id>/teslim        Katılımcı          Sohbetteki teslim kartının durumu
POST /api/conversations/<id>/teslim        Doğrulanmış kat.   "Teslim ettim" / "Teslim aldım" (buluşma kabulünden sonra)
"""

from flask import Blueprint, request

from app.extensions import limiter
from app.sabitler import BulusmaDurumu
from app.schemas.communication import (
    BulusmaOnerisiSemasi,
    DestekMesajiSemasi,
    KonusmaBaslatSemasi,
    MesajGonderSemasi,
    SayfalamaSemasi,
    SohbetTeslimSemasi,
    YeniMesajSemasi,
)
from app.schemas.ortak import dogrula, sorgu_parametreleri
from app.services import mesaj_servisi, sahiplendirme_servisi
from app.utils.decorators import dogrulanmis_kullanici, giris_gerekli
from app.utils.responses import basarili_yanit

messages_bp = Blueprint("messages", __name__, url_prefix="/api")


@messages_bp.post("/conversations")
@dogrulanmis_kullanici
def konusma_baslat():
    veri = dogrula(KonusmaBaslatSemasi, request.get_json(silent=True))
    konusma, olusturuldu = mesaj_servisi.konusma_baslat(veri["animal_id"])
    return basarili_yanit(konusma, 201 if olusturuldu else 200)


@messages_bp.get("/conversations")
@giris_gerekli
def konusmalarim():
    return basarili_yanit(mesaj_servisi.konusmalarim())


@messages_bp.get("/conversations/<int:konusma_id>/messages")
@giris_gerekli
def mesajlari_listele(konusma_id):
    if "sonra_id" in request.args:  # akıllı yoklama: yalnızca yeni mesajlar
        yeni = dogrula(YeniMesajSemasi, sorgu_parametreleri(request.args))
        return basarili_yanit(mesaj_servisi.yeni_mesajlar(konusma_id, yeni["sonra_id"]))
    sayfalama = dogrula(SayfalamaSemasi, sorgu_parametreleri(request.args))
    return basarili_yanit(
        mesaj_servisi.mesajlari_listele(konusma_id, sayfalama["sayfa"], sayfalama["limit"])
    )


@messages_bp.post("/conversations/<int:konusma_id>/messages")
@dogrulanmis_kullanici
@limiter.limit("20 per minute")
def mesaj_gonder(konusma_id):
    veri = dogrula(MesajGonderSemasi, request.get_json(silent=True))
    mesaj = mesaj_servisi.mesaj_gonder(konusma_id, veri["metin"])
    return basarili_yanit(mesaj.to_dict(), 201)


@messages_bp.post("/conversations/<int:konusma_id>/yaziyor")
@giris_gerekli
@limiter.limit("40 per minute")
def yaziyor(konusma_id):
    mesaj_servisi.yazma_bildir(konusma_id)
    return basarili_yanit({"mesaj": "Tamam."})


@messages_bp.put("/conversations/<int:konusma_id>/okundu")
@giris_gerekli
def konusma_okundu(konusma_id):
    mesaj_servisi.konusma_okundu(konusma_id)
    return basarili_yanit({"mesaj": "Mesajlar okundu olarak işaretlendi."})


@messages_bp.post("/conversations/<int:konusma_id>/bulusma")
@dogrulanmis_kullanici
def bulusma_oner(konusma_id):
    veri = dogrula(BulusmaOnerisiSemasi, request.get_json(silent=True))
    mesaj = mesaj_servisi.bulusma_oner(konusma_id, veri)
    return basarili_yanit(mesaj.to_dict(), 201)


@messages_bp.put("/bulusmalar/<int:bulusma_id>/kabul")
@dogrulanmis_kullanici
def bulusma_kabul(bulusma_id):
    bulusma = mesaj_servisi.bulusma_yanitla(bulusma_id, BulusmaDurumu.KABUL_EDILDI)
    return basarili_yanit(bulusma.to_dict())


@messages_bp.put("/bulusmalar/<int:bulusma_id>/reddet")
@dogrulanmis_kullanici
def bulusma_reddet(bulusma_id):
    bulusma = mesaj_servisi.bulusma_yanitla(bulusma_id, BulusmaDurumu.REDDEDILDI)
    return basarili_yanit(bulusma.to_dict())


@messages_bp.put("/bulusmalar/<int:bulusma_id>/iptal")
@dogrulanmis_kullanici
def bulusma_iptal(bulusma_id):
    bulusma = mesaj_servisi.bulusma_yanitla(bulusma_id, BulusmaDurumu.IPTAL)
    return basarili_yanit(bulusma.to_dict())


@messages_bp.post("/conversations/destek")
@dogrulanmis_kullanici
@limiter.limit("10 per minute")
def destek_konusmasi():
    veri = dogrula(DestekMesajiSemasi, request.get_json(silent=True))
    konusma, olusturuldu = mesaj_servisi.destek_konusmasi_baslat(veri.get("metin"))
    return basarili_yanit(konusma, 201 if olusturuldu else 200)


@messages_bp.get("/conversations/<int:konusma_id>/teslim")
@giris_gerekli
def teslim_durumu(konusma_id):
    return basarili_yanit(sahiplendirme_servisi.konusma_teslim_durumu(konusma_id))


@messages_bp.post("/conversations/<int:konusma_id>/teslim")
@dogrulanmis_kullanici
def teslim_onayla(konusma_id):
    veri = dogrula(SohbetTeslimSemasi, request.get_json(silent=True))
    kayit = sahiplendirme_servisi.konusmadan_teslim_onayla(konusma_id, veri)
    return basarili_yanit(sahiplendirme_servisi.kayit_sozluge_cevir(kayit))
