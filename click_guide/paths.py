"""Caminhos portáveis do aplicativo.

Arquivos gravados pelo usuário ficam junto do projeto (ou do executável),
com caminhos relativos sempre que o arquivo está dentro dessa pasta.
"""

from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def data_path(*parts: str) -> Path:
    return app_root().joinpath(*parts)


def resolve_stored_path(stored: str) -> Path:
    raw = Path(stored)
    if raw.is_absolute():
        return raw
    return app_root() / raw


def to_storage_path(path: str | Path) -> str:
    raw = Path(path)
    try:
        absolute = raw.expanduser().resolve()
    except OSError:
        absolute = raw.expanduser()
    root = app_root().resolve()
    try:
        relative = absolute.relative_to(root)
    except ValueError:
        return str(absolute)
    return relative.as_posix()


def ensure_runtime_dirs() -> None:
    for name in ("configuracoes", "musicas", "playlists", "logs", "audios"):
        data_path(name).mkdir(parents=True, exist_ok=True)
