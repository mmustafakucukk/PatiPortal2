"""
Sabit değer listeleri (enum'lar) ve sürüm sabitleri – PatiPortal 2.

Enum değerleri veritabanında düz metin olarak saklanır ("yayinda", "kullanici" gibi).
Hem modeller hem de doğrulama şemaları buradan okur; izin verilen değerler tek yerde tanımlıdır.

PatiPortal 2'de kaldırılanlar: KurumTuru, IhtiyacTuru, Aciliyet, IhtiyacDurumu, DestekDurumu,
RandevuDurumu, HayvanDurumu (yerine IlanDurumu).
"""

from enum import StrEnum

# Kayıtta onaylatılan kullanım şartları ve teslimde onaylatılan sahiplendirme taahhüdü.
# Metin değişince sürüm artırılır; kim hangi sürümü onayladı veritabanında tutulur.
KULLANIM_SARTLARI_SURUMU = "1.0"
SAHIPLENDIRME_SOZLESMESI_SURUMU = "1.0"


# ------------------------------------------------------------------ Kullanıcı
class Rol(StrEnum):
    """
    Giriş yapmamış ziyaretçinin rolü yoktur (current_user anonimdir).
    app/utils/decorators.py içindeki ROL_* sabitleri bu değerlerle birebir aynı olmalı.
    """
    KULLANICI = "kullanici"   # kayıt olan herkes: ilan açar, başvurur, mesajlaşır
    MODERATOR = "moderator"   # ilan onaylar/kaldırır, şikayetlere bakar; ilan düzenleyemez
    ADMIN = "admin"           # sistem yöneticisi


class TelefonGorunurluk(StrEnum):
    ONAYDAN_SONRA = "onaydan_sonra"   # başvuru onaylanınca karşı taraf görür (varsayılan)
    GIZLI = "gizli"                   # hiç gösterilmez, sadece mesajlaşma


class TokenTuru(StrEnum):
    DOGRULAMA = "dogrulama"
    SIFRE_SIFIRLAMA = "sifre_sifirlama"


# ------------------------------------------------------------------ İlan (hayvan)
class Cinsiyet(StrEnum):
    ERKEK = "erkek"
    DISI = "disi"
    BILINMIYOR = "bilinmiyor"


class IlanDurumu(StrEnum):
    """
    taslak → onay_bekliyor → yayinda → rezerve → sahiplendirildi
    Yan yollar: onay_bekliyor → reddedildi, yayinda/rezerve → kapatildi, rezerve → yayinda.
    """
    TASLAK = "taslak"
    ONAY_BEKLIYOR = "onay_bekliyor"
    YAYINDA = "yayinda"
    REZERVE = "rezerve"
    SAHIPLENDIRILDI = "sahiplendirildi"
    KAPATILDI = "kapatildi"
    REDDEDILDI = "reddedildi"


class KapanmaNedeni(StrEnum):
    SAHIBI_KAPATTI = "sahibi_kapatti"
    SURE_DOLDU = "sure_doldu"
    MODERATOR_KALDIRDI = "moderator_kaldirdi"


class Uyum(StrEnum):
    """Çocuklarla / diğer hayvanlarla uyum."""
    EVET = "evet"
    HAYIR = "hayir"
    BILINMIYOR = "bilinmiyor"


class AsiBeyani(StrEnum):
    """Aşı kaydı girilmemiş ilanlar için ilan sahibinin beyanı."""
    TAM = "tam"
    EKSIK = "eksik"
    BILINMIYOR = "bilinmiyor"


class IletisimTercihi(StrEnum):
    SADECE_MESAJ = "sadece_mesaj"
    MESAJ_VE_TELEFON = "mesaj_ve_telefon"


class HayvanSiralama(StrEnum):
    """GET /api/animals?siralama=..."""
    YENI = "yeni"      # en son yayına giren önce (varsayılan)
    ESKI = "eski"      # en uzun süredir bekleyen önce
    AD = "ad"          # ada göre A→Z
    GENC = "genc"      # en genç önce (doğum tarihi bilinmeyenler sonda)
    YASLI = "yasli"    # en yaşlı önce (doğum tarihi bilinmeyenler sonda)


class AsiDurumu(StrEnum):
    """Hesaplanan bir değerdir, veritabanında saklanmaz (bkz. asi_servisi.asi_durumu)."""
    TAMAMLANDI = "tamamlandi"    # sonraki doz yok ya da sonraki doz zaten yapılmış
    ZAMANINDA = "zamaninda"      # sonraki doza daha çok var
    YAKLASIYOR = "yaklasiyor"    # sonraki doz önümüzdeki günlerde
    GECIKTI = "gecikti"          # sonraki dozun tarihi geçmiş


# ------------------------------------------------------------------ Başvuru ve teslim
class BasvuruDurumu(StrEnum):
    BEKLEMEDE = "beklemede"
    ONAYLANDI = "onaylandi"
    REDDEDILDI = "reddedildi"
    GERI_CEKILDI = "geri_cekildi"   # başvuran vazgeçti (eski "iptal")
    ILAN_KAPANDI = "ilan_kapandi"   # ilan başkasına verildi / kapatıldı, otomatik kapandı


# Aynı hayvana aynı kullanıcıdan en fazla bir "aktif" başvuru olabilir.
AKTIF_BASVURU_DURUMLARI = (BasvuruDurumu.BEKLEMEDE, BasvuruDurumu.ONAYLANDI)


class SahiplendirmeDurumu(StrEnum):
    """Çift onaylı teslim: bir taraf onaylayınca kayıt açılır, ikincisi gelince tamamlanır."""
    ONAY_BEKLIYOR = "onay_bekliyor"
    TAMAMLANDI = "tamamlandi"
    MODERATORDE = "moderatorde"     # 7 gün içinde ikinci onay gelmedi


# ------------------------------------------------------------------ İletişim
class MesajTuru(StrEnum):
    METIN = "metin"
    BULUSMA_ONERISI = "bulusma_onerisi"
    SISTEM = "sistem"


class BulusmaDurumu(StrEnum):
    ONERILDI = "onerildi"
    KABUL_EDILDI = "kabul_edildi"
    REDDEDILDI = "reddedildi"
    IPTAL = "iptal"


class BildirimTuru(StrEnum):
    """
    bildirimler.tur sütununa yazılır. Sütun düz String(40) olduğundan yeni tür eklemek
    migration gerektirmez; yine de değerler buradan kullanılmalı.
    """
    YENI_BASVURU = "yeni_basvuru"
    BASVURU_ONAYLANDI = "basvuru_onaylandi"
    BASVURU_REDDEDILDI = "basvuru_reddedildi"
    BASVURU_KAPANDI = "basvuru_kapandi"
    YENI_MESAJ = "yeni_mesaj"
    BULUSMA_ONERISI = "bulusma_onerisi"
    ILAN_ONAYLANDI = "ilan_onaylandi"
    ILAN_REDDEDILDI = "ilan_reddedildi"
    ILAN_KALDIRILDI = "ilan_kaldirildi"
    ILAN_SURESI_DOLUYOR = "ilan_suresi_doluyor"
    TESLIM_ONAYI_BEKLENIYOR = "teslim_onayi_bekleniyor"
    SAHIPLENDIRME_TAMAMLANDI = "sahiplendirme_tamamlandi"
    SAHIPLENDIRME_TAKIBI = "sahiplendirme_takibi"     # 7. ve 30. gün "hayvan nasıl?"
    YENI_DEGERLENDIRME = "yeni_degerlendirme"
    KAYITLI_ARAMA_ESLESTI = "kayitli_arama_eslesti"
    FAVORI_GUNCELLENDI = "favori_guncellendi"


class HedefTuru(StrEnum):
    """bildirimler.hedef_tur: bildirime tıklanınca açılacak kaydın türü."""
    HAYVAN = "hayvan"
    BASVURU = "basvuru"
    KONUSMA = "konusma"
    SAHIPLENDIRME = "sahiplendirme"
    KULLANICI = "kullanici"


# ------------------------------------------------------------------ Moderasyon
class SikayetHedefi(StrEnum):
    ILAN = "ilan"
    KULLANICI = "kullanici"
    MESAJ = "mesaj"


class SikayetNedeni(StrEnum):
    SATIS_UCRET = "satis_ucret"
    SAHTE_ILAN = "sahte_ilan"
    KOTU_MUAMELE = "kotu_muamele"
    TACIZ = "taciz"
    SPAM = "spam"
    DIGER = "diger"


class SikayetDurumu(StrEnum):
    ACIK = "acik"
    INCELENIYOR = "inceleniyor"
    SONUCLANDI = "sonuclandi"
    REDDEDILDI = "reddedildi"


class Islem(StrEnum):
    """İşlem kayıtları tablosuna (islem_turu) yazılan işlem adları."""
    # Hesap
    KULLANICI_KAYIT_OLDU = "kullanici_kayit_oldu"
    KULLANICI_GIRIS_YAPTI = "kullanici_giris_yapti"
    EPOSTA_DOGRULANDI = "eposta_dogrulandi"
    SIFRE_DEGISTIRILDI = "sifre_degistirildi"
    SIFRE_SIFIRLANDI = "sifre_sifirlandi"
    PROFIL_GUNCELLENDI = "profil_guncellendi"
    KULLANICI_GUNCELLENDI = "kullanici_guncellendi"   # admin: rol vb.
    KULLANICI_SILINDI = "kullanici_silindi"
    KULLANICI_ENGELLEDI = "kullanici_engelledi"
    KULLANICI_ASKIYA_ALINDI = "kullanici_askiya_alindi"
    KULLANICI_ASKIDAN_CIKARILDI = "kullanici_askidan_cikarildi"
    KARA_LISTEYE_EKLENDI = "kara_listeye_eklendi"

    # İlan
    HAYVAN_EKLENDI = "hayvan_eklendi"
    HAYVAN_GUNCELLENDI = "hayvan_guncellendi"
    HAYVAN_DURUMU_DEGISTI = "hayvan_durumu_degisti"
    HAYVAN_SILINDI = "hayvan_silindi"
    ILAN_ONAYA_GONDERILDI = "ilan_onaya_gonderildi"
    ILAN_ONAYLANDI = "ilan_onaylandi"
    ILAN_REDDEDILDI = "ilan_reddedildi"
    ILAN_KALDIRILDI = "ilan_kaldirildi"
    ILAN_YENILENDI = "ilan_yenilendi"
    ILAN_SURESI_DOLDU = "ilan_suresi_doldu"
    FOTOGRAF_EKLENDI = "fotograf_eklendi"
    FOTOGRAF_SILINDI = "fotograf_silindi"

    # Aşı ve türler
    ASI_EKLENDI = "asi_eklendi"
    ASI_GUNCELLENDI = "asi_guncellendi"
    ASI_SILINDI = "asi_silindi"
    TUR_EKLENDI = "tur_eklendi"          # hayvan türü veya aşı türü (hedef_tablo'dan anlaşılır)
    TUR_GUNCELLENDI = "tur_guncellendi"
    TUR_SILINDI = "tur_silindi"
    ZORUNLU_ASILAR_DEGISTI = "zorunlu_asilar_degisti"

    # Başvuru ve teslim
    BASVURU_OLUSTURULDU = "basvuru_olusturuldu"
    BASVURU_ONAYLANDI = "basvuru_onaylandi"
    BASVURU_REDDEDILDI = "basvuru_reddedildi"
    BASVURU_GERI_CEKILDI = "basvuru_geri_cekildi"
    BASVURU_OTOMATIK_KAPANDI = "basvuru_otomatik_kapandi"
    TESLIM_ONAYLANDI = "teslim_onaylandi"              # taraflardan biri onayladı
    SAHIPLENDIRME_TAMAMLANDI = "sahiplendirme_tamamlandi"
    SAHIPLENDIRME_MODERATORE_DUSTU = "sahiplendirme_moderatore_dustu"
    DEGERLENDIRME_YAPILDI = "degerlendirme_yapildi"

    # İletişim
    BULUSMA_ONERILDI = "bulusma_onerildi"
    BULUSMA_YANITLANDI = "bulusma_yanitlandi"
    MESAJLAR_SILINDI = "mesajlar_silindi"              # saklama süresi doldu
    KVKK_TEMIZLIGI = "kvkk_temizligi"                  # scripts/kvkk_temizlik.py çalıştı

    # Moderasyon
    SIKAYET_OLUSTURULDU = "sikayet_olusturuldu"
    SIKAYET_SONUCLANDI = "sikayet_sonuclandi"


# ------------------------------------------------------------------ Konum
# Plaka sırasıyla 81 il. sehir alanları bu listeden biri olmalı (şemada kontrol edilir).
SEHIRLER = (
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Amasya", "Ankara", "Antalya", "Artvin",
    "Aydın", "Balıkesir", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale",
    "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Edirne", "Elazığ", "Erzincan", "Erzurum",
    "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Isparta", "Mersin",
    "İstanbul", "İzmir", "Kars", "Kastamonu", "Kayseri", "Kırklareli", "Kırşehir", "Kocaeli",
    "Konya", "Kütahya", "Malatya", "Manisa", "Kahramanmaraş", "Mardin", "Muğla", "Muş",
    "Nevşehir", "Niğde", "Ordu", "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas",
    "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Şanlıurfa", "Uşak", "Van", "Yozgat", "Zonguldak",
    "Aksaray", "Bayburt", "Karaman", "Kırıkkale", "Batman", "Şırnak", "Bartın", "Ardahan",
    "Iğdır", "Yalova", "Karabük", "Kilis", "Osmaniye", "Düzce",
)
