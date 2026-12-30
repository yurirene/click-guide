"""Configurações gerais compartilhadas por todas as músicas."""

from __future__ import annotations

import re
import sys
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


def midi_device_key(port: str) -> str:
    """Nome do aparelho sem o índice da porta, que muda entre conexões.

    Windows: "SMC-Mixer-bt 0" → "SMC-Mixer-bt". Linux (ALSA): "Pedal MIDI 1 20:0" → "Pedal MIDI 1".
    """
    suffix = r"\s+\d+$" if sys.platform == "win32" else r"\s+\d+:\d+$"
    return re.sub(suffix, "", port.strip())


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
    # Aparelho (ver midi_device_key) → função → controle.
    midi_devices: dict[str, dict[str, dict]] = field(default_factory=dict)
    volume: float = 0.85
    last_playlist: str | None = "playlists/exemplo.json"
    version: int = FORMAT_VERSION_SETTINGS

    def mappings_for(self, port: str | None) -> dict[str, dict]:
        saved = self.midi_devices.get(midi_device_key(port), {}) if port else {}
        return {name: dict(spec) for name, spec in saved.items()}

    def set_mappings_for(self, port: str | None, mappings: dict[str, dict]) -> None:
        if port:
            self.midi_devices[midi_device_key(port)] = {name: dict(spec) for name, spec in mappings.items()}

    def pick_midi_port(self, available: list[str]) -> str | None:
        """Porta do último aparelho usado; na falta dele, outro que já tenha mapeamento."""
        if self.midi_port in available:
            return self.midi_port
        last = midi_device_key(self.midi_port) if self.midi_port else None
        for port in available:
            if midi_device_key(port) == last:
                return port
        for port in available:
            if self.midi_devices.get(midi_device_key(port)):
                return port
        return None

    def to_dict(self) -> dict:
        files = {key: self.audio_files.get(key, "") for key in SAMPLE_KEYS}
        devices = {device: _mappings(mappings) for device, mappings in self.midi_devices.items()}
        return {
            "version": FORMAT_VERSION_SETTINGS,
            "audio_files": files,
            "count_map_6_8": list(self.count_map_6_8),
            "device": self.device.to_dict(),
            "midi": {"port": self.midi_port, "devices": devices},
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
        devices = midi.get("devices")
        if isinstance(devices, dict):
            settings.midi_devices = {str(device): _mappings(saved) for device, saved in devices.items()}
        elif midi.get("mappings"):
            # Formato anterior: um único mapeamento, que passa a ser do aparelho salvo.
            settings.set_mappings_for(settings.midi_port, _mappings(midi["mappings"]))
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


def _mappings(value: object) -> dict[str, dict]:
    if not isinstance(value, dict):
        return {}
    parsed = {str(name): _mapping(spec) for name, spec in value.items()}
    return {name: spec for name, spec in parsed.items() if spec}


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
