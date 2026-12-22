#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PYTHON_EXE="./venv/bin/python"

if [[ ! -x "$PYTHON_EXE" ]]; then
  echo "[HATA] Sanal ortam bulunamadi: $PYTHON_EXE"
  echo "Once asagidaki komutlarla kurulum yapin:"
  echo "  python3 -m venv venv"
  echo "  ./venv/bin/pip install -r requirements.txt"
  exit 1
fi

echo "=================================================="
echo "[1/2] Birim testleri calistiriliyor..."
echo "=================================================="
"$PYTHON_EXE" -m unittest discover -s tests -v

if [[ "${1:-}" == "test" ]]; then
  echo ""
  echo "[OK] Tum testler basariyla gecti."
  exit 0
fi

echo ""
echo "=================================================="
echo "[2/2] Kamera uygulamasi baslatiliyor..."
echo "Duraklat/Devam: 'p'  |  Komutlar: 'c'  |  Cizim: 'd'  |  Cikis: 'q'"
echo "=================================================="
"$PYTHON_EXE" -m src.kamera
