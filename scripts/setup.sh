#!/usr/bin/env bash
# Prepara o ambiente virtual no Linux ou macOS.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OS="$(uname -s)"
echo "Click Guide — setup em ${OS}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 não encontrado. Instale Python 3.10+ e tente de novo." >&2
  exit 1
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"
"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "É necessário Python 3.10 ou superior." >&2
  exit 1
}

case "$OS" in
  Linux)
    if ! "$PYTHON_BIN" -c 'import tkinter' >/dev/null 2>&1; then
      echo "Tkinter ausente. No Debian/Ubuntu: sudo apt install python3-tk" >&2
    fi
    ;;
  Darwin)
    if ! "$PYTHON_BIN" -c 'import tkinter' >/dev/null 2>&1; then
      echo "Tkinter ausente. No macOS, use o instalador oficial de python.org ou: brew install python-tk" >&2
    fi
    if ! command -v brew >/dev/null 2>&1; then
      echo "Opcional: Homebrew ajuda a instalar portaudio e ffmpeg (brew install portaudio ffmpeg)."
    else
      if ! brew list portaudio >/dev/null 2>&1; then
        echo "Sugestão: brew install portaudio"
      fi
      if ! brew list ffmpeg >/dev/null 2>&1; then
        echo "Sugestão: brew install ffmpeg   # só para exportar MP3"
      fi
    fi
    ;;
esac

"$PYTHON_BIN" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

echo
echo "Pronto. Para executar:"
echo "  ./scripts/run.sh"
echo "ou:"
echo "  source .venv/bin/activate && python app.py"
