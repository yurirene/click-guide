"""Saída de áudio persistente.

O callback só copia um bloco já misturado, aplica o volume e devolve o
silêncio se o buffer estiver vazio. Play e Stop não esvaziam a fila para
interromper: Stop invalida o buffer na hora.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

import numpy as np

from click_guide.constants import DEFAULT_BLOCKSIZE, DEFAULT_BUFFER_MS, DEFAULT_SAMPLE_RATE
from click_guide.core.block_source import iterate_blocks
from click_guide.core.ring_buffer import SampleRing
from click_guide.errors import AudioEngineError

logger = logging.getLogger(__name__)

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - ambiente sem PortAudio
    sd = None


@dataclass
class EngineStats:
    sample_rate: int
    blocksize: int
    buffer_ms: int
    buffer_frames: int
    buffered_frames: int
    preroll_frames: int
    stream_open: bool
    stream_died: bool
    device_name: str
    output_channels: int
    playing: bool
    frames_played: int
    underruns: int
    xruns: int
    callback_errors: int
    dropped_voices: int
    max_mix_seconds: float
    block_seconds: float
    last_error: str
    last_status: str


class AudioEngine:
    def __init__(self) -> None:
        self.allow_without_device = False
        self.use_limiter = True
        self.actual_sample_rate = DEFAULT_SAMPLE_RATE
        self.blocksize = DEFAULT_BLOCKSIZE
        self.buffer_ms = DEFAULT_BUFFER_MS
        self.device_name = "padrão do sistema"
        self.output_channels = 2
        self.last_error = ""
        self._target_volume = 0.85
        self._applied_volume = 0.85
        self._ring = SampleRing(self._capacity_for(DEFAULT_SAMPLE_RATE, DEFAULT_BLOCKSIZE, DEFAULT_BUFFER_MS))
        self._preroll_frames = self._preroll_for(DEFAULT_SAMPLE_RATE, DEFAULT_BUFFER_MS)
        self._prepare_workspace(DEFAULT_BLOCKSIZE)
        self._stream = None
        self._stream_alive = False
        self._stream_died = False
        self._closing_stream = False
        self._stream_id = 0
        self._active = False
        self._stop = threading.Event()
        self._stop.set()
        self._preroll = threading.Event()
        self._natural_complete = threading.Event()
        self._producer: threading.Thread | None = None
        self._producer_running = False
        self._producer_error = ""
        self._generation = 0
        self._control = threading.Lock()
        self._frames_played = 0
        self._music_origin = 0
        self._duration_samples = 0
        self._underruns = 0
        self._xruns = 0
        self._callback_errors = 0
        self._dropped_voices = 0
        self._max_mix_seconds = 0.0
        self._last_status = ""
        self._mismatch = 0

    @property
    def stream_ready(self) -> bool:
        return self._stream is not None and self._stream_alive and not self._stream_died

    @property
    def music_origin(self) -> int:
        return self._music_origin

    @property
    def duration_samples(self) -> int:
        return self._duration_samples

    @property
    def frames_played(self) -> int:
        return self._frames_played

    def set_volume(self, value: float) -> None:
        self._target_volume = 0.0 if value < 0 else 1.0 if value > 1 else float(value)

    def open_output(
        self,
        device_index: int | None,
        device_name: str,
        sample_rate: int,
        blocksize: int,
        buffer_ms: int,
    ) -> int:
        if sd is None:
            raise AudioEngineError("O PortAudio não está disponível neste sistema.")
        self.stop()
        self.close_stream()
        rates = []
        for rate in (int(sample_rate), int(DEFAULT_SAMPLE_RATE), 48000):
            if rate > 0 and rate not in rates:
                rates.append(rate)
        errors: list[str] = []
        for rate in rates:
            try:
                self._install_buffers(rate, blocksize, buffer_ms)
                self._start_stream(device_index, rate, blocksize)
            except Exception as exc:
                errors.append(f"{rate} Hz: {exc}")
                self.close_stream()
                continue
            self.actual_sample_rate = rate
            self.device_name = device_name or "padrão do sistema"
            self.last_error = ""
            self._stream_died = False
            logger.info(
                "Stream iniciado. dispositivo=%s taxa=%s bloco=%s buffer_ms=%s canais=%s",
                self.device_name,
                rate,
                self.blocksize,
                self.buffer_ms,
                self.output_channels,
            )
            if rate != int(sample_rate):
                logger.warning(
                    "A taxa pedida (%s Hz) foi recusada. Em uso: %s Hz.",
                    sample_rate,
                    rate,
                )
            return rate
        self.last_error = " | ".join(errors)
        logger.error("Falha ao abrir a saída de áudio: %s", self.last_error)
        raise AudioEngineError(
            "Não foi possível abrir a saída de áudio. Verifique o dispositivo e tente reconectar. "
            + self.last_error
        )

    def close_stream(self) -> None:
        stream = self._stream
        self._stream = None
        self._closing_stream = True
        self._stream_alive = False
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                logger.exception("Erro ao fechar o stream de áudio")
        self._closing_stream = False

    def play(self, timeline, samples: dict[str, np.ndarray]) -> bool:
        self.stop()
        with self._control:
            self._generation += 1
            generation = self._generation
            self._stop.clear()
            self._preroll.clear()
            self._natural_complete.clear()
            self._producer_error = ""
            self._music_origin = int(timeline.music_origin)
            self._duration_samples = int(timeline.duration_samples)
            self._frames_played = 0
            self._dropped_voices = 0
            self._max_mix_seconds = 0.0
            with self._ring.lock:
                self._ring.reset_unlocked()
                self._producer_running = True
                self._active = False
                self._applied_volume = self._target_volume
            producer = threading.Thread(
                target=self._produce,
                args=(timeline, samples, generation),
                name="click-guide-audio",
                daemon=True,
            )
            self._producer = producer
            producer.start()
        if not self._preroll.wait(2.0):
            self.stop()
            raise AudioEngineError(
                "O áudio não ficou pronto a tempo. Aumente o buffer ou verifique o dispositivo."
            )
        with self._control:
            if generation != self._generation or self._stop.is_set():
                return False
            if self._producer_error:
                raise AudioEngineError(self._producer_error)
            with self._ring.lock:
                if generation != self._generation or self._stop.is_set():
                    return False
                self._applied_volume = self._target_volume
                self._frames_played = 0
                self._active = True
        logger.info(
            "Reprodução iniciada. origem=%s duração=%s taxa=%s",
            self._music_origin,
            self._duration_samples,
            self.actual_sample_rate,
        )
        return True

    def stop(self) -> None:
        with self._control:
            thread = self._stop_locked()
        if thread is not None and thread is not threading.current_thread() and thread.is_alive():
            thread.join(timeout=2.0)
            if thread.is_alive():
                logger.error("O fio de áudio não encerrou após o Stop.")

    def consume_natural_end(self) -> bool:
        if not self._natural_complete.is_set():
            return False
        self._natural_complete.clear()
        return True

    def stats(self) -> EngineStats:
        with self._ring.lock:
            buffered = self._ring.available_unlocked()
            frames = self._frames_played
            playing = self._active
        block_seconds = self.blocksize / float(self.actual_sample_rate or 1)
        return EngineStats(
            sample_rate=self.actual_sample_rate,
            blocksize=self.blocksize,
            buffer_ms=self.buffer_ms,
            buffer_frames=self._ring.capacity,
            buffered_frames=buffered,
            preroll_frames=self._preroll_frames,
            stream_open=self.stream_ready,
            stream_died=self._stream_died,
            device_name=self.device_name,
            output_channels=self.output_channels,
            playing=playing,
            frames_played=frames,
            underruns=self._underruns,
            xruns=self._xruns,
            callback_errors=self._callback_errors,
            dropped_voices=self._dropped_voices,
            max_mix_seconds=self._max_mix_seconds,
            block_seconds=block_seconds,
            last_error=self.last_error,
            last_status=self._last_status,
        )

    def process_callback(self, outdata: np.ndarray, status=None) -> None:
        """Ponto de entrada do teste e do PortAudio. Não propaga exceções."""
        try:
            self._render(outdata, status)
        except Exception:
            outdata.fill(0)
            self._callback_errors += 1

    def close(self) -> None:
        self.stop()
        self.close_stream()

    def _produce(self, timeline, samples: dict[str, np.ndarray], generation: int) -> None:
        drops = [0]
        try:
            source = iterate_blocks(
                timeline,
                samples,
                self.blocksize,
                should_stop=self._stop.is_set,
                limiter=self.use_limiter,
                drop_counter=drops,
            )
            while generation == self._generation and not self._stop.is_set():
                started = time.perf_counter()
                try:
                    block, is_last = next(source)
                except StopIteration:
                    break
                elapsed = time.perf_counter() - started
                if elapsed > self._max_mix_seconds:
                    self._max_mix_seconds = elapsed
                if not self._publish(block, is_last, generation):
                    break
                if is_last:
                    break
        except Exception as exc:
            self._producer_error = f"Falha durante a preparação do áudio: {exc}"
            logger.exception("Falha no produtor de áudio")
        finally:
            self._dropped_voices = drops[0]
            if drops[0]:
                logger.warning("Vozes descartadas por limite de polifonia: %s", drops[0])
            with self._ring.lock:
                if generation == self._generation:
                    self._producer_running = False
                    self._preroll.set()

    def _publish(self, block: np.ndarray, last: bool, generation: int) -> bool:
        count = int(block.shape[0])
        while generation == self._generation and not self._stop.is_set():
            with self._ring.lock:
                if generation != self._generation:
                    return False
                if self._stop.is_set():
                    self._producer_running = False
                    self._preroll.set()
                    return False
                if self._ring.free_unlocked() >= count:
                    self._ring.blit_unlocked(block)
                    if self._ring.available_unlocked() >= self._preroll_frames or last:
                        self._preroll.set()
                    if last:
                        self._producer_running = False
                    return True
                self._ring.space.wait(timeout=0.05)
        return False

    def _render(self, outdata: np.ndarray, status) -> None:
        if status:
            self._xruns += 1
            self._last_status = str(status)
        frames = int(len(outdata))
        channels = int(outdata.shape[1]) if outdata.ndim == 2 else 1
        with self._ring.lock:
            if not self._active:
                outdata.fill(0)
                return
            if frames > len(self._ramp) or (channels == 1 and frames > len(self._mono_tmp)):
                self._mismatch += 1
                outdata.fill(0)
                return
            if self._ring.available_unlocked() < frames:
                if not self._producer_running:
                    self._active = False
                    if not self._stop.is_set():
                        self._natural_complete.set()
                else:
                    self._underruns += 1
                outdata.fill(0)
                return
            if channels == 2:
                self._ring.read_into_unlocked(outdata)
                self._apply_volume(outdata)
            elif channels == 1:
                stereo = self._stereo_tmp[:frames]
                self._ring.read_into_unlocked(stereo)
                np.add(stereo[:, 0], stereo[:, 1], out=self._mono_tmp[:frames])
                self._mono_tmp[:frames] *= np.float32(0.5)
                np.copyto(outdata[:, 0], self._mono_tmp[:frames])
                self._apply_volume(outdata)
            else:
                self._callback_errors += 1
                outdata.fill(0)
                return
            if not self._active:
                outdata.fill(0)
                return
            self._frames_played += frames

    def _apply_volume(self, outdata: np.ndarray) -> None:
        target = self._target_volume
        applied = self._applied_volume
        frames = len(outdata)
        if abs(target - applied) < 1e-4:
            if applied != 1.0:
                outdata *= applied
            self._applied_volume = target
            return
        ramp = self._ramp[:frames]
        denom = float(frames - 1 if frames > 1 else 1)
        np.multiply(self._arange[:frames], (target - applied) / denom, out=ramp)
        ramp += applied
        if outdata.ndim == 1:
            np.multiply(outdata, ramp, out=outdata)
        else:
            for channel in range(outdata.shape[1]):
                np.multiply(outdata[:, channel], ramp, out=outdata[:, channel])
        self._applied_volume = target

    def _start_stream(self, device_index: int | None, sample_rate: int, blocksize: int) -> None:
        self._stream_id += 1
        stream_id = self._stream_id
        self._closing_stream = False
        last_error: Exception | None = None
        for channels in (2, 1):
            try:
                stream = sd.OutputStream(
                    samplerate=sample_rate,
                    blocksize=blocksize,
                    device=device_index,
                    channels=channels,
                    dtype="float32",
                    latency="low",
                    callback=self._on_audio,
                    finished_callback=lambda sid=stream_id: self._on_finished(sid),
                )
                stream.start()
            except Exception as exc:
                last_error = exc
                continue
            self._stream = stream
            self._stream_alive = True
            self.output_channels = channels
            return
        raise AudioEngineError(str(last_error or "dispositivo recusado"))

    def _on_audio(self, outdata, frames, time_info, status) -> None:
        del frames, time_info
        self.process_callback(outdata, status)

    def _on_finished(self, stream_id: int) -> None:
        if stream_id != self._stream_id or self._closing_stream:
            self._stream_alive = False
            return
        self._stream_alive = False
        self._stream_died = True

    def _stop_locked(self) -> threading.Thread | None:
        self._stop.set()
        self._generation += 1
        with self._ring.lock:
            self._active = False
            self._producer_running = False
            self._ring.discard_unlocked()
        self._preroll.set()
        thread = self._producer
        return thread

    def _install_buffers(self, sample_rate: int, blocksize: int, buffer_ms: int) -> None:
        self.actual_sample_rate = int(sample_rate)
        self.blocksize = int(blocksize)
        self.buffer_ms = int(buffer_ms)
        self._preroll_frames = self._preroll_for(sample_rate, buffer_ms)
        capacity = self._capacity_for(sample_rate, blocksize, buffer_ms)
        self._ring = SampleRing(capacity, 2)
        self._prepare_workspace(blocksize)

    def _prepare_workspace(self, blocksize: int) -> None:
        maximum = max(int(blocksize) * 4, 4096)
        self._ramp = np.zeros(maximum, dtype=np.float32)
        self._arange = np.arange(maximum, dtype=np.float32)
        self._stereo_tmp = np.zeros((maximum, 2), dtype=np.float32)
        self._mono_tmp = np.zeros(maximum, dtype=np.float32)

    @staticmethod
    def _preroll_for(sample_rate: int, buffer_ms: int) -> int:
        return max(1, int(sample_rate * buffer_ms / 1000))

    @staticmethod
    def _capacity_for(sample_rate: int, blocksize: int, buffer_ms: int) -> int:
        preroll = max(blocksize, int(sample_rate * buffer_ms / 1000))
        return preroll * 2 + blocksize
