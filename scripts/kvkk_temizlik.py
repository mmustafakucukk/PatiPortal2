"""
KVKK veri saklama temizliği – PatiPortal 2.

Saklama süresi (varsayılan 365 gün) dolan kişisel verileri siler veya anonimleştirir:
  1. Mesajlar: kapanmış konuşmalarda (konusmalar.kapanma_tarihi) süre dolunca mesaj metinleri ve
     buluşma önerileri silinir; konuşma kaydı (kim, hangi ilan) kalır.
  2. Sonuçlanmış başvurular (reddedildi / geri_cekildi / ilan_kapandi): başvuru metni anonimleştirilir.
     Onaylı başvurular sahiplendirme kaydının parçası olduğu için dokunulmaz.
  3. E-posta token'ları: süresi geçmiş veya kullanılmış token'lar silinir (saklama süresinden bağımsız).
  4. Okunmuş bildirimler: süre dolunca silinir.

Kullanım:
    python scripts/kvkk_temizlik.py                  # önizleme, değişiklik yapmaz
    python scripts/kvkk_temizlik.py --uygula         # uygular
    python scripts/kvkk_temizlik.py --gun 180 --uygula

Cron ile günde bir kez çalıştırılması önerilir.
"""

import argparse
import sys
from datetime import timedelta
from pathlib import Path

PROJE_KOKU = Path(__file__).resolve().parent.parent
if str(PROJE_KOKU) not in sys.path:
    sys.path.insert(0, str(PROJE_KOKU))

from sqlalchemy import func, or_  # noqa: E402

from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    Bildirim, EpostaTokeni, IslemKaydi, Konusma, Mesaj, SahiplendirmeBasvurusu, simdi,
)
from app.sabitler import BasvuruDurumu, Islem  # noqa: E402

ANONIM_METIN = "[KVKK kapsamında anonimleştirildi]"
SONUCLANMIS_BASVURU = (BasvuruDurumu.REDDEDILDI, BasvuruDurumu.GERI_CEKILDI, BasvuruDurumu.ILAN_KAPANDI)


def temizle(saklama_gun=365, uygula=False, simdi_zaman=None):
    """
    Uygulama bağlamı (app context) içinde çağrılır. Ne yapıldığını (veya önizlemede ne yapılacağını)
    sayılarla döndürür. `uygula=False` iken veritabanı değişmez.
    """
    zaman = simdi_zaman or simdi()
    sinir = zaman - timedelta(days=saklama_gun)

    eski_konusmalar = db.select(Konusma.id).where(Konusma.kapanma_tarihi < sinir)
    mesaj_kosulu = Mesaj.konusma_id.in_(eski_konusmalar)
    basvuru_kosulu = (
        SahiplendirmeBasvurusu.durum.in_(SONUCLANMIS_BASVURU),
        SahiplendirmeBasvurusu.basvuru_tarihi < sinir,
        SahiplendirmeBasvurusu.aciklama != ANONIM_METIN,
    )
    token_kosulu = or_(EpostaTokeni.son_kullanma < zaman, EpostaTokeni.kullanildi.is_not(None))
    bildirim_kosulu = (Bildirim.okundu.is_(True), Bildirim.tarih < sinir)

    def say(model, *kosul):
        return db.session.scalar(db.select(func.count()).select_from(model).where(*kosul))

    sonuc = {
        "sinir": sinir,
        "mesaj": say(Mesaj, mesaj_kosulu),
        "basvuru": say(SahiplendirmeBasvurusu, *basvuru_kosulu),
        "token": say(EpostaTokeni, token_kosulu),
        "bildirim": say(Bildirim, *bildirim_kosulu),
    }
    if not uygula:
        return sonuc

    # Buluşma önerileri mesaja ON DELETE CASCADE ile bağlı; mesajla birlikte silinir.
    db.session.execute(db.delete(Mesaj).where(mesaj_kosulu), execution_options={"synchronize_session": False})
    db.session.execute(
        db.update(SahiplendirmeBasvurusu)
        .where(*basvuru_kosulu)
        .values(aciklama=ANONIM_METIN, ev_tipi=None, evde_cocuk_var=None,
                evde_baska_hayvan_var=None, degerlendirme_notu=None),
        execution_options={"synchronize_session": False},
    )
    db.session.execute(db.delete(EpostaTokeni).where(token_kosulu), execution_options={"synchronize_session": False})
    db.session.execute(db.delete(Bildirim).where(*bildirim_kosulu), execution_options={"synchronize_session": False})
    db.session.add(IslemKaydi(
        islem_turu=str(Islem.KVKK_TEMIZLIGI),
        detay=(f"{saklama_gun} gün: {sonuc['mesaj']} mesaj silindi, {sonuc['basvuru']} başvuru "
               f"anonimleştirildi, {sonuc['token']} token ve {sonuc['bildirim']} bildirim silindi"),
    ))
    db.session.commit()
    return sonuc


def main():
    parser = argparse.ArgumentParser(description="PatiPortal KVKK veri saklama temizliği")
    parser.add_argument("--gun", type=int, default=365, help="Saklama süresi (gün)")
    parser.add_argument("--uygula", action="store_true", help="Değişiklikleri veritabanına uygula")
    args = parser.parse_args()

    from app import create_app

    with create_app().app_context():
        sonuc = temizle(saklama_gun=args.gun, uygula=args.uygula)

    print(f"Eşik tarih ({args.gun} gün öncesi): {sonuc['sinir']:%Y-%m-%d %H:%M}")
    print(f"Silinecek mesaj (kapanmış konuşmalar) : {sonuc['mesaj']}")
    print(f"Anonimleştirilecek başvuru           : {sonuc['basvuru']}")
    print(f"Silinecek e-posta token'ı            : {sonuc['token']}")
    print(f"Silinecek okunmuş bildirim           : {sonuc['bildirim']}")
    print("Uygulandı." if args.uygula else "Önizleme: değişiklik yapılmadı (--uygula ile çalıştırın).")


if __name__ == "__main__":
    main()
