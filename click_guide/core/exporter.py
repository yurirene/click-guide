"""Exportação offline. Não usa o stream ao vivo."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from click_guide.core.audio_scheduler import build_timeline
from click_guide.core.block_source import iterate_blocks
from click_guide.errors import AudioEngineError
from click_guide.models.music import Music


def export_wav(
    music: Music,
    samples: dict[str, np.ndarray],
    destination: str | Path,
    sample_rate: int,
    count_map_6_8,
    max_sample_frames: int,
) -> None:
    timeline = build_timeline(music, sample_rate, count_map_6_8, max_sample_frames)
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(str(path), "w", samplerate=sample_rate, channels=2, subtype="PCM_16") as handle:
        for block, _is_last in iterate_blocks(timeline, samples, 4096, should_stop=lambda: False, limiter=True):
            handle.write(block)


def export_mp3(
    music: Music,
    samples: dict[str, np.ndarray],
    destination: str | Path,
    sample_rate: int,
    count_map_6_8,
    max_sample_frames: int,
) -> None:
    if not shutil.which("ffmpeg"):
        raise AudioEngineError("O FFmpeg não está instalado. A exportação WAV não precisa dele.")
    timeline = build_timeline(music, sample_rate, count_map_6_8, max_sample_frames)
    command = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "f32le", "-ar", str(sample_rate), "-ac", "2", "-i", "pipe:0",
        "-codec:a", "libmp3lame", "-b:a", "192k", str(destination),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for block, _is_last in iterate_blocks(timeline, samples, 4096, should_stop=lambda: False, limiter=True):
            process.stdin.write(np.ascontiguousarray(block, dtype="<f4").tobytes())
        process.stdin.close()
        _stdout, stderr = process.communicate(timeout=600)
    except Exception:
        process.kill()
        raise
    if process.returncode != 0:
        detail = stderr.decode(errors="ignore").strip()
        raise AudioEngineError(f"Falha ao exportar MP3. {detail}")
