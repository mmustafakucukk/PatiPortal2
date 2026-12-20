#!/usr/bin/env bash
# =====================================================================
#  PatiPortal - tek komutla kurulum ve başlatma (macOS / Linux)
#      ./baslat.sh                 kurar ve siteyi açar
#      ./baslat.sh --sifirla       veritabanını örnek verilerle baştan kurar
#      ./baslat.sh --sadece-kurulum | --test
# =====================================================================
cd "$(dirname "$0")" || exit 1

for aday in python3.12 python3.13 python3.11 python3 python; do
  if command -v "$aday" >/dev/null 2>&1 && \
     "$aday" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
    exec "$aday" baslat.py "$@"
  fi
done

echo "Python 3.11 veya üstü bulunamadı."
if [ "$(uname)" = "Darwin" ]; then
  echo "Kurmak için:  brew install python@3.12   (ya da https://www.python.org/downloads/)"
else
  echo "Kurmak için (Ubuntu/Debian):  sudo apt install python3.12 python3.12-venv"
fi
exit 1
