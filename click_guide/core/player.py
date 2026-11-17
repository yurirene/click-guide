"""Comandos de reprodução. Não mexe em widgets."""

from __future__ import annotations

import logging
import threading
from dataclasses import replace
from typing import Callable

import numpy as np

from click_guide.core.audio_engine import AudioEngine
from click_guide.core.audio_scheduler import OneshotTimeline, build_timeline
from click_guide.core.playlist_manager import PlaylistManager
from click_guide.core.samples import SampleLibrary
from click_guide.errors import AudioEngineError, PlayerError
from click_guide.models.music import CountIn, Music, required_sample_keys

logger = logging.getLogger(__name__)


class Player:
    def __init__(
        self,
        engine: AudioEngine,
        library: SampleLibrary,
        playlist: PlaylistManager,
        settings_provider: Callable,
    ) -> None:
        self.engine = engine
        self.library = library
        self.playlist = playlist
        self.settings_provider = settings_provider
        self.state = "stopped"
        self.previewing = False
        self.current_name = ""
        self.current_music: Music | None = None
        self.volume = 0.85
        self.on_volume: Callable[[float, str], None] | None = None
        self._command = threading.Lock()

    def phase(self) -> str:
        if self.state != "playing":
            return "stopped"
        if self.engine.frames_played < self.engine.music_origin:
            return "count_in"
        return "playing"

    def progress(self) -> float:
        if self.state != "playing":
            return 0.0
        duration = self.engine.duration_samples
        if duration <= 0:
            return 0.0
        musical = self.engine.frames_played - self.engine.music_origin
        if musical <= 0:
            return 0.0
        if musical >= duration:
            return 1.0
        return musical / duration

    def select(self, index: int) -> None:
        with self._command:
            if index == self.playlist.index:
                return
            self._stop_locked()
            self.playlist.select(index)
            self.previewing = False
            self._remember_current()
            logger.info("Música selecionada: %s", self.current_name or "nenhuma")

    def play(self, include_lead_in: bool = True) -> None:
        """Play normal inclui intro e contagem; sem lead-in toca só o click."""
        with self._command:
            music = self.playlist.current()
            if music is None:
                raise PlayerError("Nenhuma música selecionada.")
            self.previewing = False
            self._start_locked(music, include_lead_in=include_lead_in)

    def play_without_intro(self) -> None:
        self.play(include_lead_in=False)

    def preview(self, music: Music) -> None:
        with self._command:
            self.previewing = True
            self._start_locked(music, include_lead_in=True)

    def play_array(self, audio: np.ndarray, label: str) -> None:
        with self._command:
            if audio.ndim != 2 or audio.shape[1] != 2:
                raise PlayerError("O áudio de teste precisa ter dois canais.")
            if not self.engine.stream_ready and not self.engine.allow_without_device:
                raise PlayerError(self.engine.last_error or "A saída de áudio não está disponível.")
            self.previewing = True
            timeline = OneshotTimeline(len(audio), self.engine.actual_sample_rate)
            self.current_name = label
            self.current_music = None
            self._run_engine(timeline, {"oneshot": np.ascontiguousarray(audio, dtype=np.float32)})

    def stop(self) -> None:
        with self._command:
            self._stop_locked()

    def next_song(self) -> None:
        self._move(1)

    def previous_song(self) -> None:
        self._move(-1)

    def set_volume(self, value: float, source: str = "ui") -> None:
        value = 0.0 if value < 0 else 1.0 if value > 1 else float(value)
        self.volume = value
        self.engine.set_volume(value)
        if self.on_volume is not None:
            self.on_volume(value, source)

    def poll(self) -> None:
        if not self.engine.consume_natural_end():
            return
        with self._command:
            if self.engine.stats().playing:
                return
            if self.state != "playing":
                return
            self.state = "stopped"
            self.previewing = False
            logger.info("Reprodução concluída: %s", self.current_name)

    def _move(self, delta: int) -> None:
        with self._command:
            target = self.playlist.index + delta
            if target < 0 or target >= len(self.playlist.entries):
                return
            self._stop_locked()
            self.playlist.select(target)
            self.previewing = False
            self._remember_current()
            logger.info("Troca de música: %s", self.current_name or "nenhuma")

    def _start_locked(self, music: Music, include_lead_in: bool = True) -> None:
        if not self.library.ready.wait(5):
            raise PlayerError("As amostras ainda estão sendo preparadas. Aguarde um instante.")
        playback = (
            music
            if include_lead_in
            else replace(music, count_in=CountIn(enabled=False, intro_enabled=False))
        )
        settings = self.settings_provider()
        bank, errors, max_length = self.library.snapshot()
        missing = []
        for key in required_sample_keys(playback, settings.count_map_6_8):
            if key not in bank:
                missing.append(f"{key}: {errors.get(key, 'arquivo não configurado')}")
        if missing:
            raise PlayerError("Não é possível iniciar.\n" + "\n".join(missing))
        if not self.engine.stream_ready and not self.engine.allow_without_device:
            detail = self.engine.last_error or "A saída de áudio não está disponível."
            raise PlayerError(detail)
        timeline = build_timeline(
            playback,
            self.engine.actual_sample_rate,
            settings.count_map_6_8,
            max_length,
        )
        self.current_music = music
        self.current_name = music.name
        self._run_engine(timeline, bank)
        if self.state == "playing":
            mode = "com intro/contagem" if include_lead_in else "só click"
            logger.info(
                "Play (%s): %s | %s BPM | %s | %.3f min",
                mode,
                music.name,
                music.bpm,
                music.time_signature,
                music.duration_minutes,
            )

    def _run_engine(self, timeline, bank: dict) -> None:
        self.engine.set_volume(self.volume)
        try:
            started = self.engine.play(timeline, bank)
        except AudioEngineError as exc:
            self.state = "stopped"
            raise PlayerError(str(exc)) from exc
        self.state = "playing" if started else "stopped"

    def _stop_locked(self) -> None:
        was_playing = self.state == "playing"
        self.engine.stop()
        self.state = "stopped"
        if was_playing:
            self.previewing = False
            logger.info("Reprodução interrompida.")

    def _remember_current(self) -> None:
        music = self.playlist.current()
        self.current_music = music
        self.current_name = music.name if music is not None else ""
