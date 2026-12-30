"""Repositórios de música, playlist e configurações."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from click_guide.errors import MusicConfigError, PlaylistError
from click_guide.models.music import Music, ParsedMusic, parse_music_document
from click_guide.models.setlist import Playlist
from click_guide.models.settings import AppSettings, SettingsError, default_settings, parse_settings
from click_guide.paths import data_path
from click_guide.storage.json_io import atomic_write_json, read_json

SETTINGS_PATH = data_path("configuracoes", "audio_config.json")
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {f"{port}{n}" for port in ("com", "lpt") for n in range(1, 10)}


def load_music(path: str | Path) -> ParsedMusic:
    source = Path(path)
    if not source.is_file():
        raise MusicConfigError(f"Música não encontrada: {source}")
    try:
        data = read_json(source)
    except (OSError, ValueError) as exc:
        raise MusicConfigError(f"Não foi possível ler {source.name}.") from exc
    return parse_music_document(data)


def music_file_name(name: str) -> str:
    """Nome de arquivo sem acentos nem símbolos: "Noite de Paz" → "noite_de_paz.json"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    stem = re.sub(r"[^a-z0-9]+", "_", plain)[:80].strip("_") or "musica"
    if stem in WINDOWS_RESERVED:
        stem = f"musica_{stem}"
    return f"{stem}.json"


def save_music(path: str | Path, music: Music) -> None:
    atomic_write_json(path, music.to_dict())


def load_playlist(path: str | Path) -> Playlist:
    source = Path(path)
    if not source.is_file():
        raise PlaylistError(f"Playlist não encontrada: {source}")
    try:
        data = read_json(source)
    except (OSError, ValueError) as exc:
        raise PlaylistError(f"Não foi possível ler a playlist {source.name}.") from exc
    if not isinstance(data, dict):
        raise PlaylistError("A playlist precisa ser um objeto JSON.")
    version = data.get("version", 1)
    if version != 1:
        raise PlaylistError(f"Versão de playlist não suportada: {version}.")
    songs = data.get("songs", [])
    if not isinstance(songs, list) or any(not isinstance(item, str) for item in songs):
        raise PlaylistError("A lista de músicas da playlist está inválida.")
    name = str(data.get("name") or "Playlist").strip() or "Playlist"
    return Playlist(name=name, songs=list(songs), version=1)


def save_playlist(path: str | Path, playlist: Playlist) -> None:
    atomic_write_json(path, playlist.to_dict())


def load_settings(path: str | Path | None = None) -> AppSettings:
    source = Path(path) if path else SETTINGS_PATH
    if not source.is_file():
        settings = default_settings()
        save_settings(settings, source)
        return settings
    try:
        return parse_settings(read_json(source))
    except (OSError, ValueError, SettingsError) as exc:
        raise SettingsError(
            f"Não foi possível ler {source.name}. O arquivo foi mantido como está."
        ) from exc


def save_settings(settings: AppSettings, path: str | Path | None = None) -> None:
    atomic_write_json(path or SETTINGS_PATH, settings.to_dict())
