"""
PatiPortal – tek komutla kurulum ve başlatma.

    Windows : baslat.bat dosyasına çift tıklayın
    macOS / Linux : ./baslat.sh
    (ya da doğrudan)  python baslat.py

Her çalıştırmada sırasıyla:
  1. Python sürümünü kontrol eder (3.11 veya üstü gerekir).
  2. Proje klasöründe sanal ortam (venv/) kurar; kütüphaneleri requirements.txt'ten indirir.
     requirements.txt değişmediyse bu adım atlanır (ikinci açılış hızlıdır).
  3. .env dosyası yoksa .env.example'dan oluşturur; SECRET_KEY ve FERNET_KEY anahtarlarını
     rastgele üretir. Var olan .env'deki doldurulmuş değerlere dokunmaz.
  4. Veritabanı tablolarını kurar/günceller (flask db upgrade).
  5. Veritabanı boşsa örnek verileri yükler (flask seed); doluysa eksik örnek ilanları ve
     fotoğrafları ekler (flask guncelle).
  6. Siteyi başlatır ve tarayıcıda açar. Durdurmak için bu pencerede Ctrl+C.

Seçenekler:
  --sifirla          Veritabanını silip örnek verilerle baştan kurar (sorar).
  --sadece-kurulum   Her şeyi kurar ama siteyi başlatmaz.
  --test             Test kütüphanelerini de kurar ve testleri çalıştırır.
  --tarayicisiz      Siteyi başlatır ama tarayıcıyı açmaz.

Bu dosya yalnızca Python'un standart kütüphanesini kullanır; kütüphaneler kurulmadan çalışır.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

KOK = Path(__file__).resolve().parent
VENV = KOK / "venv"
ENV_DOSYASI = KOK / ".env"
ENV_ORNEGI = KOK / ".env.example"
DURUM_DOSYASI = VENV / ".patiportal_kurulum.json"
EN_DUSUK_PYTHON = (3, 11)
WINDOWS = os.name == "nt"

# Derlenmiş (binary) paketler: yeni bir Python sürümünde sabit sürümün hazır paketi yoksa
# bu paketler için daha yeni sürüme izin verilir. Diğer paketlerin sürümü sabit kalır.
ESNEK_PAKETLER = ("pillow", "cryptography", "psycopg2-binary")

YER_TUTUCU_ANAHTARLAR = ("buraya-", "degistir", "change-me", "gelistirme-icin-gecici-anahtar")


# ------------------------------------------------------------------ çıktı
def _konsolu_hazirla():
    for akis in (sys.stdout, sys.stderr):
        try:
            akis.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if WINDOWS:
        os.system("")  # Windows konsolunda renk kodlarını açar


RENKLI = sys.stdout.isatty()


def _renk(kod, metin):
    return f"\033[{kod}m{metin}\033[0m" if RENKLI else metin


def adim(no, metin):
    print()
    print(_renk("1;36", f"[{no}/6] {metin}"))


def bilgi(metin):
    print(f"      {metin}")


def tamam(metin):
    print(_renk("32", f"      ✓ {metin}"))


def uyari(metin):
    print(_renk("33", f"      ! {metin}"))


def hata_ve_cik(metin, ipucu=None):
    print()
    print(_renk("1;31", f"HATA: {metin}"))
    if ipucu:
        print(ipucu)
    print()
    if WINDOWS and sys.stdin.isatty():
        input("Kapatmak için Enter'a basın…")
    sys.exit(1)


# ------------------------------------------------------------------ yardımcılar
def venv_python():
    return VENV / ("Scripts/python.exe" if WINDOWS else "bin/python")


def alt_ortam():
    """Alt süreçler için ortam: UTF-8 çıktı ve Flask uygulama adı."""
    ortam = dict(os.environ)
    ortam.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", FLASK_APP="app:create_app")
    ortam.pop("VIRTUAL_ENV", None)
    return ortam


def calistir(komut, sessiz=False, yakala=False):
    """Komutu proje klasöründe çalıştırır. yakala=True ise (kod, çıktı) döndürür."""
    if yakala:
        sonuc = subprocess.run(
            komut, cwd=KOK, env=alt_ortam(), text=True, encoding="utf-8", errors="replace",
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        return sonuc.returncode, sonuc.stdout
    sonuc = subprocess.run(
        komut, cwd=KOK, env=alt_ortam(),
        stdout=subprocess.DEVNULL if sessiz else None, stderr=subprocess.STDOUT if sessiz else None,
    )
    return sonuc.returncode, ""


def flask(*argumanlar, yakala=True):
    return calistir([str(venv_python()), "-m", "flask", *argumanlar], yakala=yakala)


def dosya_ozeti(*yollar):
    h = hashlib.sha256()
    for yol in yollar:
        if yol.exists():
            h.update(yol.read_bytes())
    return h.hexdigest()


def durum_oku():
    try:
        return json.loads(DURUM_DOSYASI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def durum_yaz(**alanlar):
    durum = durum_oku()
    durum.update(alanlar)
    try:
        DURUM_DOSYASI.write_text(json.dumps(durum, indent=2), encoding="utf-8")
    except OSError:
        pass


# ------------------------------------------------------------------ 1. Python
def python_kontrol():
    adim(1, "Python kontrol ediliyor")
    surum = sys.version_info
    if surum < EN_DUSUK_PYTHON:
        hata_ve_cik(
            f"Python {surum.major}.{surum.minor} bulundu; PatiPortal için Python 3.11 veya üstü gerekir.",
            "Python 3.12'yi https://www.python.org/downloads/ adresinden kurun "
            "(Windows'ta kurulumda 'Add python.exe to PATH' kutusunu işaretleyin) ve tekrar deneyin.",
        )
    tamam(f"Python {surum.major}.{surum.minor}.{surum.micro} ({sys.executable})")


# ------------------------------------------------------------------ 2. Sanal ortam ve kütüphaneler
def _venv_saglam_mi():
    py = venv_python()
    if not py.exists():
        return False
    kod, cikti = calistir(
        [str(py), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], yakala=True
    )
    if kod != 0:
        return False
    try:
        ana, alt = (int(x) for x in cikti.strip().split(".")[:2])
    except ValueError:
        return False
    return (ana, alt) >= EN_DUSUK_PYTHON


def _esnek_gereksinimler(kaynak):
    """requirements.txt'in derlenmiş paketler için '==' yerine '>=' kullanan kopyası."""
    satirlar = []
    for satir in kaynak.read_text(encoding="utf-8").splitlines():
        ad = re.split(r"[=<>!~; ]", satir.strip(), maxsplit=1)[0].lower()
        if ad in ESNEK_PAKETLER:
            satir = satir.replace("==", ">=", 1)
        satirlar.append(satir)
    hedef = VENV / "requirements-esnek.txt"
    hedef.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return hedef


def _paketleri_kur(dosya):
    py = str(venv_python())
    kod, cikti = calistir([py, "-m", "pip", "install", "--disable-pip-version-check", "-r", str(dosya)], yakala=True)
    if kod != 0:
        esnek = _esnek_gereksinimler(dosya)
        uyari("Sabit sürümlerle kurulamadı; Pillow/cryptography/psycopg2 için daha yeni sürüm deneniyor…")
        kod, cikti = calistir([py, "-m", "pip", "install", "--disable-pip-version-check", "-r", str(esnek)], yakala=True)
    return kod, cikti


def ortam_kur(test=False):
    adim(2, "Sanal ortam ve kütüphaneler")
    if not _venv_saglam_mi():
        if VENV.exists():
            uyari("Mevcut venv klasörü bozuk ya da eski bir Python ile kurulmuş; yeniden kuruluyor.")
            shutil.rmtree(VENV, ignore_errors=True)
        bilgi("Sanal ortam oluşturuluyor (venv/)…")
        kod, cikti = calistir([sys.executable, "-m", "venv", str(VENV)], yakala=True)
        if kod != 0 or not venv_python().exists():
            ipucu = cikti.strip()[-800:]
            if not WINDOWS:
                ipucu += "\n\nUbuntu/Debian'da önce şunu çalıştırın:  sudo apt install python3-venv"
            hata_ve_cik("Sanal ortam oluşturulamadı.", ipucu)
        tamam("Sanal ortam oluşturuldu")
    else:
        tamam("Sanal ortam hazır")

    gereksinim_dosyalari = [KOK / "requirements.txt"] + ([KOK / "requirements-dev.txt"] if test else [])
    ozet = dosya_ozeti(*gereksinim_dosyalari)
    anahtar = "gereksinim_ozeti_test" if test else "gereksinim_ozeti"
    if durum_oku().get(anahtar) == ozet:
        tamam("Kütüphaneler güncel (indirme gerekmedi)")
        return

    bilgi("pip güncelleniyor…")
    calistir([str(venv_python()), "-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip"], sessiz=True)
    for dosya in gereksinim_dosyalari:
        bilgi(f"{dosya.name} içindeki kütüphaneler indiriliyor (ilk seferde birkaç dakika sürebilir)…")
        kod, cikti = _paketleri_kur(dosya)
        if kod != 0:
            hata_ve_cik(
                f"{dosya.name} kurulamadı.",
                cikti.strip()[-1500:] + "\n\nİnternet bağlantınızı kontrol edin. Sorun sürerse Python 3.12 kurup tekrar deneyin.",
            )
    durum_yaz(**{anahtar: ozet})
    tamam("Kütüphaneler kuruldu")


# ------------------------------------------------------------------ 3. .env
def _env_oku(metin):
    degerler = {}
    for satir in metin.splitlines():
        satir = satir.strip()
        if satir and not satir.startswith("#") and "=" in satir:
            ad, deger = satir.split("=", 1)
            degerler[ad.strip()] = deger.strip().strip('"').strip("'")
    return degerler


def _env_ayarla(metin, ad, deger):
    desen = re.compile(rf"^\s*{re.escape(ad)}\s*=.*$", re.MULTILINE)
    if desen.search(metin):
        return desen.sub(lambda _: f"{ad}={deger}", metin, count=1)
    return metin.rstrip("\n") + f"\n{ad}={deger}\n"


def _yer_tutucu_mu(deger):
    return not deger or any(p in deger.lower() for p in YER_TUTUCU_ANAHTARLAR)


def _fernet_gecerli_mi(deger):
    for parca in (deger or "").split(","):
        parca = parca.strip()
        try:
            if parca and len(base64.urlsafe_b64decode(parca.encode())) == 32:
                continue
        except (ValueError, TypeError):
            pass
        return False
    return bool(deger)


def _yeni_fernet_anahtari():
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


def _gelistirme_fernet_anahtari(secret_key):
    """Uygulama FERNET_KEY yokken geliştirmede SECRET_KEY'den bu anahtarı türetir (app/utils/crypto.py)."""
    return base64.urlsafe_b64encode(hashlib.sha256(secret_key.encode()).digest()).decode()


def env_hazirla(veritabani_var):
    adim(3, "Ayar dosyası (.env)")
    yeni = not ENV_DOSYASI.exists()
    if yeni:
        if not ENV_ORNEGI.exists():
            hata_ve_cik(".env.example bulunamadı; proje dosyaları eksik görünüyor.")
        metin = ENV_ORNEGI.read_text(encoding="utf-8")
    else:
        metin = ENV_DOSYASI.read_text(encoding="utf-8")
    degerler = _env_oku(metin)
    degisenler = []

    eski_secret = degerler.get("SECRET_KEY") or "gelistirme-icin-gecici-anahtar"
    if _yer_tutucu_mu(degerler.get("SECRET_KEY")) or len(degerler.get("SECRET_KEY", "")) < 24:
        metin = _env_ayarla(metin, "SECRET_KEY", secrets.token_urlsafe(48))
        degisenler.append("SECRET_KEY üretildi")

    if not _fernet_gecerli_mi(degerler.get("FERNET_KEY")):
        anahtar = _yeni_fernet_anahtari()
        if veritabani_var:
            # Eski kayıtlardaki telefonlar SECRET_KEY'den türetilen anahtarla şifrelenmiş olabilir;
            # okunmaya devam etsinler diye o anahtar da ikinci sıraya eklenir (anahtar rotasyonu).
            anahtar += "," + _gelistirme_fernet_anahtari(eski_secret)
        metin = _env_ayarla(metin, "FERNET_KEY", anahtar)
        degisenler.append("FERNET_KEY üretildi")

    if not degerler.get("FLASK_ENV"):
        metin = _env_ayarla(metin, "FLASK_ENV", "development")
    if not degerler.get("DATABASE_URL"):
        metin = _env_ayarla(metin, "DATABASE_URL", "sqlite:///patiportal.db")
        degisenler.append("DATABASE_URL eklendi (SQLite)")
    if degerler.get("ILAN_ONAYI_ATLA", "").lower() in ("1", "true", "evet", "yes"):
        metin = _env_ayarla(metin, "ILAN_ONAYI_ATLA", "false")
        degisenler.append("ILAN_ONAYI_ATLA=false yapıldı (ilanlar moderatör onayından geçer)")
    elif "ILAN_ONAYI_ATLA" not in degerler:
        metin = _env_ayarla(metin, "ILAN_ONAYI_ATLA", "false")

    if yeni or degisenler:
        ENV_DOSYASI.write_text(metin, encoding="utf-8")
    if yeni:
        tamam(".env oluşturuldu (anahtarlar rastgele üretildi)")
    elif degisenler:
        for degisen in degisenler:
            tamam(degisen)
    else:
        tamam(".env hazır")
    return _env_oku(metin)


# ------------------------------------------------------------------ 4–5. Veritabanı
def _sqlite_yolu(database_url):
    """sqlite:///patiportal.db → instance/patiportal.db (Flask-SQLAlchemy göreli yolu instance/ içine koyar)."""
    if not database_url.startswith("sqlite:///"):
        return None
    yol = database_url[len("sqlite:///"):]
    if yol in ("", ":memory:"):
        return None
    yol = Path(yol)
    return yol if yol.is_absolute() else KOK / "instance" / yol


def veritabani_dosyasi_var_mi():
    url = _env_oku(ENV_DOSYASI.read_text(encoding="utf-8")).get("DATABASE_URL", "") if ENV_DOSYASI.exists() else ""
    yol = _sqlite_yolu(url or "sqlite:///patiportal.db")
    return bool(yol and yol.exists() and yol.stat().st_size > 0)


def veritabani_kur(ayarlar, sifirla=False):
    adim(4, "Veritabanı tabloları")
    url = ayarlar.get("DATABASE_URL", "sqlite:///patiportal.db")
    sqlite = _sqlite_yolu(url)
    if sqlite:
        sqlite.parent.mkdir(parents=True, exist_ok=True)
        bilgi(f"SQLite: {sqlite.relative_to(KOK) if KOK in sqlite.parents else sqlite}")
    else:
        bilgi(f"Veritabanı: {url.split('@')[-1]}")

    if sifirla and sqlite and sqlite.exists():
        yedek = sqlite.with_name(sqlite.stem + time.strftime("-yedek-%Y%m%d-%H%M%S") + sqlite.suffix)
        shutil.move(str(sqlite), str(yedek))
        tamam(f"Eski veritabanı yedeklendi: {yedek.name}")

    kod, cikti = flask("db", "upgrade")
    if kod != 0 and "already exists" in cikti:
        # Tablolar migration kullanılmadan (db.create_all ile) kurulmuş: mevcut şemayı güncel say
        uyari("Tablolar daha önce migration'sız kurulmuş; şema sürümü işaretleniyor.")
        flask("db", "stamp", "head")
        kod, cikti = flask("db", "upgrade")
    if kod != 0:
        ipucu = cikti.strip()[-1500:]
        if not sqlite:
            ipucu += "\n\nVeritabanı sunucusunun çalıştığını ve .env'deki DATABASE_URL'in doğru olduğunu kontrol edin."
        hata_ve_cik("Veritabanı tabloları kurulamadı.", ipucu)
    tamam("Tablolar güncel")

    adim(5, "Örnek veriler")
    kod, cikti = flask("seed", "--sifirla") if (sifirla and not sqlite) else flask("seed")
    if kod != 0:
        hata_ve_cik("Örnek veriler yüklenemedi.", cikti.strip()[-1500:])
    if "zaten kayıt var" in cikti:
        ornek_ozeti = dosya_ozeti(KOK / "app" / "ornek_veri.py", KOK / "app" / "seed.py")
        if durum_oku().get("ornek_veri_ozeti") == ornek_ozeti:
            tamam("Veritabanında kayıtlar var, örnek veriler güncel")
        else:
            bilgi("Veritabanında kayıtlar var; eksik örnek ilanlar ve fotoğraflar ekleniyor…")
            kod, cikti = flask("guncelle")
            if kod != 0:
                hata_ve_cik("Veritabanı güncellenemedi (flask guncelle).", cikti.strip()[-1500:])
            durum_yaz(ornek_veri_ozeti=ornek_ozeti)
            tamam("Veritabanı güncellendi")
    else:
        durum_yaz(ornek_veri_ozeti=dosya_ozeti(KOK / "app" / "ornek_veri.py", KOK / "app" / "seed.py"))
        tamam("Örnek veriler ve fotoğraflar yüklendi")
        print()
        for satir in cikti.splitlines():
            if "@patiportal.local" in satir:
                print("      " + satir.strip())


# ------------------------------------------------------------------ 6. Sunucu
def _port_bos_mu(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        # Windows'ta SO_REUSEADDR dolu porta da bağlanmaya izin verir; orada kullanılmaz.
        if not WINDOWS:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def _bos_port(host, baslangic):
    for port in range(baslangic, baslangic + 20):
        if _port_bos_mu(host, port):
            return port
    return None


def _hazir_olunca_ac(adres, tarayici):
    for _ in range(60):
        try:
            with socket.create_connection((adres.split("//")[1].split(":")[0], int(adres.rsplit(":", 1)[1])), timeout=1):
                break
        except OSError:
            time.sleep(0.5)
    else:
        return
    if tarayici:
        webbrowser.open(adres)


def sunucuyu_baslat(ayarlar, tarayici=True):
    adim(6, "Site başlatılıyor")
    host = ayarlar.get("HOST") or "127.0.0.1"
    istenen = int(ayarlar.get("PORT") or 5000)
    port = _bos_port(host, istenen)
    if port is None:
        hata_ve_cik(f"{istenen} ve sonraki portların hepsi dolu.", "Açık kalan başka bir PatiPortal penceresini kapatın.")
    if port != istenen:
        uyari(f"{istenen} portu kullanımda; {port} portu kullanılacak.")
    adres = f"http://{'127.0.0.1' if host in ('0.0.0.0', '::') else host}:{port}"

    print()
    print(_renk("1;32", f"  PatiPortal çalışıyor →  {adres}"))
    print("  Örnek hesaplar: moderator@patiportal.local / Moderator1234!   ayse@patiportal.local / Kullanici1234!")
    print("  Durdurmak için bu pencerede Ctrl+C'ye basın.")
    print()

    ortam = alt_ortam()
    ortam["PORT"] = str(port)
    ortam["HOST"] = host
    threading.Thread(target=_hazir_olunca_ac, args=(adres, tarayici), daemon=True).start()
    try:
        surec = subprocess.Popen([str(venv_python()), "run.py"], cwd=KOK, env=ortam)
        surec.wait()
    except KeyboardInterrupt:
        try:
            surec.terminate()
            surec.wait(timeout=5)
        except Exception:
            pass
        print("\nPatiPortal durduruldu.")


# ------------------------------------------------------------------ test
def testleri_calistir():
    print()
    print(_renk("1;36", "Testler çalıştırılıyor…"))
    kod, _ = calistir([str(venv_python()), "-m", "pytest", "-q"])
    sys.exit(kod)


# ------------------------------------------------------------------ ana akış
def main():
    _konsolu_hazirla()
    os.chdir(KOK)
    secenekler = argparse.ArgumentParser(description="PatiPortal kurulum ve başlatma")
    secenekler.add_argument("--sifirla", action="store_true", help="Veritabanını yedekleyip örnek verilerle baştan kurar")
    secenekler.add_argument("--sadece-kurulum", action="store_true", help="Kurar ama siteyi başlatmaz")
    secenekler.add_argument("--test", action="store_true", help="Test kütüphanelerini kurar ve testleri çalıştırır")
    secenekler.add_argument("--tarayicisiz", action="store_true", help="Tarayıcıyı otomatik açmaz")
    arg = secenekler.parse_args()

    print(_renk("1", "PatiPortal – kurulum ve başlatma"))

    if arg.sifirla:
        cevap = input("Veritabanı sıfırlanacak (eskisi yedeklenir). Emin misiniz? [e/H] ").strip().lower()
        if cevap not in ("e", "evet", "y", "yes"):
            print("Vazgeçildi.")
            return

    python_kontrol()
    ortam_kur(test=arg.test)
    ayarlar = env_hazirla(veritabani_var=veritabani_dosyasi_var_mi())
    veritabani_kur(ayarlar, sifirla=arg.sifirla)

    if arg.test:
        testleri_calistir()
    if arg.sadece_kurulum:
        print()
        tamam("Kurulum tamamlandı. Siteyi açmak için baslat dosyasını tekrar çalıştırın.")
        return
    sunucuyu_baslat(ayarlar, tarayici=not arg.tarayicisiz)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nİptal edildi.")
