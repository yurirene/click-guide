"""Configurações gerais compartilhadas por todas as músicas."""

from __future__ import annotations

from dataclasses import dataclass, field

from click_guide.constants import (
    DEFAULT_BLOCKSIZE,
    DEFAULT_BUFFER_MS,
    DEFAULT_COUNT_MAP_6_8,
    DEFAULT_SAMPLE_RATE,
    FORMAT_VERSION_SETTINGS,
    MAX_BUFFER_MS,
    MIN_BUFFER_MS,
    SAMPLE_KEYS,
    COUNT_TOKENS,
)
from click_guide.errors import ClickGuideError


class SettingsError(ClickGuideError):
    """Configuração geral inválida."""


@dataclass
class DeviceSettings:
    name: str | None = None
    sample_rate: int = DEFAULT_SAMPLE_RATE
    blocksize: int = DEFAULT_BLOCKSIZE
    buffer_ms: int = DEFAULT_BUFFER_MS

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "sample_rate": int(self.sample_rate),
            "blocksize": int(self.blocksize),
            "buffer_ms": int(self.buffer_ms),
        }


@dataclass
class AppSettings:
    audio_files: dict[str, str] = field(default_factory=dict)
    count_map_6_8: tuple[str, ...] = DEFAULT_COUNT_MAP_6_8
    device: DeviceSettings = field(default_factory=DeviceSettings)
    midi_port: str | None = None
    midi_mappings: dict[str, dict] = field(default_factory=dict)
    volume: float = 0.85
    last_playlist: str | None = "playlists/exemplo.json"
    version: int = FORMAT_VERSION_SETTINGS

    def to_dict(self) -> dict:
        files = {key: self.audio_files.get(key, "") for key in SAMPLE_KEYS}
        mappings = {}
        for name, spec in self.midi_mappings.items():
            if isinstance(spec, dict):
                mappings[name] = {
                    "type": spec.get("type"),
                    "channel": int(spec.get("channel", 0)),
                    "number": int(spec.get("number", 0)),
                }
        return {
            "version": FORMAT_VERSION_SETTINGS,
            "audio_files": files,
            "count_map_6_8": list(self.count_map_6_8),
            "device": self.device.to_dict(),
            "midi": {"port": self.midi_port, "mappings": mappings},
            "volume": round(float(self.volume), 4),
            "last_playlist": self.last_playlist,
        }


def default_settings() -> AppSettings:
    return AppSettings(
        audio_files={
            "click_1": "audios/tempo_1.wav",
            "click_2": "audios/tempo_2.wav",
            "intro": "audios/Portugese - Intro.wav",
            "count_1": "audios/Portugese - 1.wav",
            "count_2": "audios/Portugese - 2.wav",
            "count_3": "audios/Portugese - 3.wav",
            "count_4": "audios/Portugese - 4.wav",
            "count_5": "audios/Portugese - 5.wav",
            "count_6": "audios/Portugese - 6.wav",
        },
        count_map_6_8=DEFAULT_COUNT_MAP_6_8,
        device=DeviceSettings(),
        volume=0.85,
        last_playlist="playlists/exemplo.json",
    )


def parse_settings(data: object) -> AppSettings:
    if not isinstance(data, dict):
        raise SettingsError("O arquivo de configurações está inválido.")
    version = data.get("version", 1)
    if version != 1:
        raise SettingsError(f"Versão de configurações não suportada: {version}.")
    settings = default_settings()
    files = data.get("audio_files") or {}
    if isinstance(files, dict):
        for key in SAMPLE_KEYS:
            if key in files and files[key]:
                settings.audio_files[key] = str(files[key])
    settings.count_map_6_8 = _count_map(data.get("count_map_6_8"))
    device = data.get("device") or {}
    if isinstance(device, dict):
        settings.device = DeviceSettings(
            name=device.get("name") or None,
            sample_rate=_choice(device.get("sample_rate"), (44100, 48000, 96000), DEFAULT_SAMPLE_RATE),
            blocksize=_choice(device.get("blocksize"), (128, 256, 512, 1024, 2048), DEFAULT_BLOCKSIZE),
            buffer_ms=_buffer(device.get("buffer_ms")),
        )
    midi = data.get("midi") or {}
    if isinstance(midi, dict):
        port = midi.get("port")
        settings.midi_port = str(port) if port else None
        mappings = midi.get("mappings") or {}
        if isinstance(mappings, dict):
            settings.midi_mappings = {
                str(name): _mapping(spec) for name, spec in mappings.items() if _mapping(spec)
            }
    try:
        volume = float(data.get("volume", settings.volume))
    except (TypeError, ValueError):
        volume = settings.volume
    settings.volume = min(1.0, max(0.0, volume))
    playlist = data.get("last_playlist")
    settings.last_playlist = str(playlist) if playlist else None
    return settings


def _count_map(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) != 6:
        return DEFAULT_COUNT_MAP_6_8
    tokens = tuple(str(item) for item in value)
    if any(token not in COUNT_TOKENS for token in tokens):
        return DEFAULT_COUNT_MAP_6_8
    return tokens


def _mapping(spec: object) -> dict | None:
    if not isinstance(spec, dict):
        return None
    kind = spec.get("type")
    if kind not in ("control_change", "note_on"):
        return None
    try:
        channel = int(spec.get("channel", 0))
        number = int(spec.get("number", 0))
    except (TypeError, ValueError):
        return None
    if not 0 <= channel <= 15 or not 0 <= number <= 127:
        return None
    return {"type": kind, "channel": channel, "number": number}


def _choice(value: object, allowed: tuple[int, ...], fallback: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return number if number in allowed else fallback


def _buffer(value: object) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_BUFFER_MS
    return min(MAX_BUFFER_MS, max(MIN_BUFFER_MS, number))
