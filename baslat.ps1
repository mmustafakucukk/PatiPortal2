# PatiPortal 2 - tek komutla kurulum ve başlatma
# Kullanım (proje klasöründe):  powershell -ExecutionPolicy Bypass -File .\baslat.ps1
#
# İlk çalıştırmada: sanal ortamı kurar, paketleri yükler, .env dosyasını anahtarlarıyla
# oluşturur, tabloları kurar, örnek verileri yükler, yeni sürüm düzenlemelerini uygular
# ve uygulamayı başlatır.
# Sonraki çalıştırmalarda yapılmış adımları atlar; veritabanındaki kayıtlara dokunmaz.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

function Adim($metin) { Write-Host "`n==> $metin" -ForegroundColor Cyan }
function Kontrol($ne) {
    if ($LASTEXITCODE -ne 0) {
        Write-Host "`nHATA: $ne başarısız oldu. Yukarıdaki çıktıya bakın." -ForegroundColor Red
        exit 1
    }
}

$py = Join-Path $PSScriptRoot "venv\Scripts\python.exe"

# 1) Sanal ortam
if (-not (Test-Path -LiteralPath $py)) {
    Adim "Sanal ortam oluşturuluyor (Python 3.13)"
    if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.13 -m venv venv }
    else { & python -m venv venv }
    Kontrol "Sanal ortam oluşturma"
} else {
    Adim "Sanal ortam hazır"
}

# 2) Paketler (requirements.txt değişmediyse atlanır)
$isaretDosyasi = Join-Path $PSScriptRoot "venv\.requirements-hash"
$guncelHash = (Get-FileHash -LiteralPath "requirements.txt").Hash
$kayitliHash = if (Test-Path -LiteralPath $isaretDosyasi) { (Get-Content -LiteralPath $isaretDosyasi -Raw).Trim() } else { "" }
if ($guncelHash -ne $kayitliHash) {
    Adim "Paketler yükleniyor"
    & $py -m pip install --upgrade pip --quiet
    & $py -m pip install -r requirements.txt
    Kontrol "Paket kurulumu"
    Set-Content -LiteralPath $isaretDosyasi -Value $guncelHash
} else {
    Adim "Paketler güncel"
}

# 3) .env (yoksa örnekten oluşturulur, anahtarlar otomatik üretilir)
$envYolu = Join-Path $PSScriptRoot ".env"
if (-not (Test-Path -LiteralPath $envYolu)) {
    Adim ".env oluşturuluyor"
    $secret = (& $py -c "import secrets;print(secrets.token_urlsafe(48))").Trim()
    Kontrol "SECRET_KEY üretme"
    $fernet = (& $py -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())").Trim()
    Kontrol "FERNET_KEY üretme"
    $ornek = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot ".env.example"))
    $metin = $ornek -replace "(?m)^SECRET_KEY=.*$", "SECRET_KEY=$secret" `
                    -replace "(?m)^FERNET_KEY=.*$", "FERNET_KEY=$fernet"
    [System.IO.File]::WriteAllText($envYolu, $metin, (New-Object System.Text.UTF8Encoding $false))
} else {
    Adim ".env mevcut (dokunulmadı)"
}

# 4) Tablolar (yalnızca eksik migration'lar uygulanır)
Adim "Veritabanı tabloları kontrol ediliyor"
& $py -m flask --app app:create_app db upgrade
Kontrol "Veritabanı kurulumu (flask db upgrade)"

# 5) Örnek veriler (veritabanında kullanıcı varsa hiçbir şey eklemez)
Adim "Örnek veriler kontrol ediliyor"
& $py -m flask --app app:create_app seed
Kontrol "Örnek veri yükleme (flask seed)"

# 6) Yeni sürüm düzenlemeleri (aşı listeleri, kuş ilanı, örnek fotoğraflar).
#    Her çalıştırmada güvenle çalışır; yapılmış olanları atlar. İnternet yoksa fotoğraflar atlanır.
Adim "Veritabanı yeni sürüme göre güncelleniyor"
& $py -m flask --app app:create_app guncelle
Kontrol "Güncelleme (flask guncelle)"

# 7) Uygulama
Adim "Uygulama başlatılıyor: http://127.0.0.1:5000  (durdurmak için Ctrl+C)"
& $py run.py
