"""Dispositivos de saída do PortAudio."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from click_guide.constants import DEFAULT_SAMPLE_RATE

logger = logging.getLogger(__name__)

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None


@dataclass(frozen=True)
class OutputDevice:
    index: int | None
    name: str
    sample_rate: int
    channels: int


def list_output_devices() -> list[OutputDevice]:
    devices = [OutputDevice(None, "Padrão do sistema", DEFAULT_SAMPLE_RATE, 2)]
    if sd is None:
        return devices
    try:
        discovered = sd.query_devices()
    except Exception:
        logger.exception("Falha ao listar dispositivos de áudio")
        return devices
    for index, device in enumerate(discovered):
        try:
            channels = int(device["max_output_channels"])
        except (KeyError, TypeError, ValueError):
            continue
        if channels <= 0:
            continue
        try:
            rate = int(device["default_samplerate"])
        except (KeyError, TypeError, ValueError):
            rate = DEFAULT_SAMPLE_RATE
        devices.append(OutputDevice(index, str(device["name"]), rate, channels))
    return devices


def resolve_device(name: str | None) -> tuple[int | None, str, bool]:
    """Retorna índice, nome e se o nome pedido foi encontrado."""
    devices = list_output_devices()
    if not name:
        return None, devices[0].name, True
    for device in devices:
        if device.index is not None and device.name == name:
            return device.index, device.name, True
    return None, devices[0].name, False
