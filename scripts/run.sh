#!/usr/bin/env bash
# Executa o Click Guide no Linux ou macOS.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  echo "Ambiente virtual não encontrado. Rode ./scripts/setup.sh primeiro." >&2
  exit 1
fi

exec .venv/bin/python app.py "$@"
