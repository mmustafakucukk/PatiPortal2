@echo off
rem ======================================================================
rem  PatiPortal - tek tikla kurulum ve baslatma (Windows)
rem  Cift tiklayin. Python yoksa kurar, kutuphaneleri indirir,
rem  veritabanini hazirlar ve siteyi tarayicida acar.
rem  Secenekler: baslat.bat --sifirla | --sadece-kurulum | --test
rem ======================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title PatiPortal

set "PY="
rem Once uyumlu surumleri dene (3.12 en sorunsuz olanidir)
for %%V in (3.12 3.13 3.11) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=py -3"
)
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""

if not defined PY (
  echo Python 3.11 veya ustu bulunamadi.
  where winget >nul 2>&1
  if errorlevel 1 (
    echo.
    echo Lutfen Python 3.12'yi https://www.python.org/downloads/ adresinden kurun.
    echo Kurulumda "Add python.exe to PATH" kutusunu isaretleyin, sonra bu dosyayi tekrar calistirin.
    pause
    exit /b 1
  )
  echo Python 3.12 winget ile kuruluyor, lutfen bekleyin...
  winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
  ) else (
    echo.
    echo Python kurulamadi. https://www.python.org/downloads/ adresinden elle kurup tekrar deneyin.
    pause
    exit /b 1
  )
)

%PY% baslat.py %*
if errorlevel 1 (
  echo.
  pause
)
endlocal
