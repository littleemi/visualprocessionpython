#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PYTHON_EXE="./venv/bin/python"
RUFF_EXE="./venv/bin/ruff"

if [[ ! -x "$PYTHON_EXE" ]]; then
  echo "[HATA] Sanal ortam bulunamadi: $PYTHON_EXE"
  echo "Once asagidaki komutlarla kurulum yapin:"
  echo "  python3 -m venv venv"
  echo "  ./venv/bin/pip install -r requirements.txt -r requirements-dev.txt"
  exit 1
fi

run_lint() {
  if [[ -x "$RUFF_EXE" ]]; then
    echo "=================================================="
    echo "[Lint] Ruff kontrol ve format dogrulamasi..."
    echo "=================================================="
    "$RUFF_EXE" check .
    "$RUFF_EXE" format --check .
  else
    echo "[BILGI] ruff kurulu degil (istege bagli: ./venv/bin/pip install -r requirements-dev.txt)"
  fi
}

if [[ "${1:-}" == "lint" ]]; then
  run_lint
  echo ""
  echo "[OK] Lint kontrolleri basariyla gecti."
  exit 0
fi

run_lint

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
echo "Duraklat/Devam: 'p'  |  Jest Komut: 'c'  |  Cizim: 'd'  |  Cikis: 'q'"
echo "=================================================="
"$PYTHON_EXE" -m src.kamera
