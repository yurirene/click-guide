"""Carrega amostras uma vez, no sample rate do dispositivo."""

from __future__ import annotations

import logging
import shutil
import subprocess
import threading
from pathlib import Path

import numpy as np
import soundfile as sf

from click_guide.errors import AudioFileError
from click_guide.paths import resolve_stored_path

logger = logging.getLogger(__name__)

CHANNELS = 2


def load_audio(path: str | Path, sample_rate: int) -> np.ndarray:
    source = Path(path)
    if not source.is_file():
        raise AudioFileError(f"Arquivo não encontrado: {source}")
    try:
        data, rate = sf.read(str(source), dtype="float32", always_2d=True)
    except Exception:
        data, rate = _decode_with_ffmpeg(source, sample_rate)
    data = _to_stereo(np.asarray(data, dtype=np.float32))
    if int(rate) != int(sample_rate) and len(data):
        data = _resample(data, int(rate), int(sample_rate))
    if data.size == 0:
        raise AudioFileError(f"Arquivo de áudio vazio: {source.name}")
    peak = float(np.max(np.abs(data)))
    if peak > 1.0:
        data *= np.float32(1.0 / peak)
    return np.ascontiguousarray(data, dtype=np.float32)


def _decode_with_ffmpeg(source: Path, sample_rate: int) -> tuple[np.ndarray, int]:
    if not shutil.which("ffmpeg"):
        raise AudioFileError(
            f"Não foi possível abrir {source.name}. Para MP3 ou outros formatos, instale o FFmpeg."
        )
    command = [
        "ffmpeg", "-v", "error", "-i", str(source),
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", str(CHANNELS),
        "-ar", str(sample_rate), "pipe:1",
    ]
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, check=False)
    except subprocess.TimeoutExpired as exc:
        raise AudioFileError(f"O FFmpeg demorou demais para ler {source.name}.") from exc
    if result.returncode != 0:
        detail = result.stderr.decode(errors="ignore").strip()
        raise AudioFileError(f"Não foi possível decodificar {source.name}. {detail}")
    frames = np.frombuffer(result.stdout, dtype="<f4")
    if frames.size % CHANNELS:
        raise AudioFileError(f"Áudio incompleto depois da decodificação: {source.name}")
    return frames.reshape(-1, CHANNELS).copy(), sample_rate


def _to_stereo(data: np.ndarray) -> np.ndarray:
    if data.ndim != 2 or data.shape[1] == 0:
        raise AudioFileError("O áudio não contém canais utilizáveis.")
    if data.shape[1] == 1:
        return np.repeat(data, 2, axis=1)
    if data.shape[1] > 2:
        return data[:, :2]
    return data


def _resample(data: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    new_length = max(1, int(round(len(data) * target_rate / source_rate)))
    old_x = np.arange(len(data), dtype=np.float64)
    new_x = np.linspace(0, len(data) - 1, new_length)
    return np.column_stack([
        np.interp(new_x, old_x, data[:, channel]).astype(np.float32)
        for channel in range(CHANNELS)
    ])


class SampleLibrary:
    """Cache limitado de amostras já convertidas para o sample rate ativo."""

    def __init__(self, capacity: int = 32) -> None:
        self.ready = threading.Event()
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, int, int], np.ndarray] = {}
        self._order: list[tuple[str, int, int]] = []
        self._capacity = capacity
        self.loaded: dict[str, np.ndarray] = {}
        self.errors: dict[str, str] = {}
        self.max_length = 1

    def load_paths(self, mapping: dict[str, str], sample_rate: int) -> None:
        loaded: dict[str, np.ndarray] = {}
        errors: dict[str, str] = {}
        max_length = 1
        for key, stored in mapping.items():
            if not stored:
                continue
            path = resolve_stored_path(stored)
            try:
                audio = self._cached(path, sample_rate)
            except (AudioFileError, OSError) as exc:
                errors[key] = str(exc)
                logger.error("Falha ao carregar %s (%s): %s", key, stored, exc)
                continue
            loaded[key] = audio
            max_length = max(max_length, len(audio))
        with self._lock:
            self.loaded = loaded
            self.errors = errors
            self.max_length = max_length
        logger.info(
            "Amostras prontas em %s Hz: %s",
            sample_rate,
            ", ".join(sorted(loaded)) or "nenhuma",
        )

    def snapshot(self) -> tuple[dict[str, np.ndarray], dict[str, str], int]:
        with self._lock:
            return dict(self.loaded), dict(self.errors), self.max_length

    def _cached(self, path: Path, sample_rate: int) -> np.ndarray:
        stat = path.stat()
        key = (str(path.resolve()), int(stat.st_mtime_ns), int(sample_rate))
        with self._lock:
            cached = self._cache.get(key)
        if cached is not None:
            return cached
        audio = load_audio(path, sample_rate)
        with self._lock:
            self._cache[key] = audio
            self._order.append(key)
            while len(self._order) > self._capacity:
                self._cache.pop(self._order.pop(0), None)
        return audio
