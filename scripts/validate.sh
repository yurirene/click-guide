#!/usr/bin/env bash
# Valida dependências, --check e a suíte de testes.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  echo "Ambiente virtual não encontrado. Rode ./scripts/setup.sh primeiro." >&2
  exit 1
fi

PY=".venv/bin/python"
echo "== Dependências =="
"$PY" -c "import sys, numpy, sounddevice, soundfile, mido, customtkinter; print(sys.version.split()[0]); print('ok')"

echo
echo "== Auto-checagem =="
"$PY" app.py --check

echo
echo "== Testes =="
# Sem display gráfico, o teste de UI é ignorado.
if ! "$PY" -c "import tkinter as tk; r=tk.Tk(); r.destroy()" >/dev/null 2>&1; then
  export CLICK_GUIDE_SKIP_UI=1
  echo "Display gráfico indisponível: teste de UI será ignorado."
fi
"$PY" -m unittest discover -s tests -v

echo
echo "Validação concluída."
