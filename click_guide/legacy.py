"""Importa caminhos de áudio de músicas no formato antigo sem gravá-los na música nova."""

from __future__ import annotations

from pathlib import Path

from click_guide.constants import SAMPLE_KEYS
from click_guide.models.settings import AppSettings
from click_guide.paths import resolve_stored_path, to_storage_path


def adopt_legacy_audio(settings: AppSettings, legacy: dict[str, str]) -> str:
    filled: list[str] = []
    ignored: list[str] = []
    for key, raw in legacy.items():
        if key not in SAMPLE_KEYS or not raw:
            continue
        current = settings.audio_files.get(key, "")
        if not current:
            settings.audio_files[key] = to_storage_path(raw)
            filled.append(key)
            continue
        if not _same_file(current, raw):
            ignored.append(key)
    if filled:
        return (
            "A música estava no formato antigo. Caminhos de áudio foram copiados "
            "apenas para as configurações gerais que ainda estavam vazias."
        )
    if ignored:
        return (
            "A música antiga apontava para áudios próprios. Ela foi convertida "
            "e passa a usar os arquivos gerais, sem alterar esses arquivos."
        )
    return ""


def _same_file(stored: str, raw: str) -> bool:
    try:
        return resolve_stored_path(stored).resolve() == Path(raw).expanduser().resolve()
    except OSError:
        return stored == raw
