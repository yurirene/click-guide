#!/usr/bin/env bash
# Gera o pacote PyInstaller no Linux ou macOS.
# O executável fica em dist/ClickGuide/ e precisa das pastas de dados ao lado.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  echo "Ambiente virtual não encontrado. Rode ./scripts/setup.sh primeiro." >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -q -r requirements-dev.txt
pyinstaller --noconfirm click_guide.spec

OS="$(uname -s)"
TARGET="dist/ClickGuide"
mkdir -p "$TARGET"
for dir in audios configuracoes musicas playlists; do
  if [[ -d "$dir" ]]; then
    rsync -a --exclude '__pycache__' "$dir/" "$TARGET/$dir/" 2>/dev/null \
      || cp -R "$dir" "$TARGET/"
  else
    mkdir -p "$TARGET/$dir"
  fi
done
mkdir -p "$TARGET/logs"

echo
echo "Pacote gerado em ${TARGET}/"
case "$OS" in
  Darwin)
    echo "macOS: execute ${TARGET}/ClickGuide"
    echo "Se o Gatekeeper bloquear: clique com o botão direito → Abrir."
    ;;
  *)
    echo "Linux: execute ${TARGET}/ClickGuide"
    ;;
esac
echo "Distribua a pasta inteira (executável + audios/ + configuracoes/ + musicas/ + playlists/)."
