"""Streaming, buffer limitado, Stop e troca de música."""

from __future__ import annotations

import threading
import time
import unittest

import numpy as np

from click_guide.core.audio_engine import AudioEngine
from click_guide.core.audio_scheduler import ScheduledEvent
from click_guide.core.ring_buffer import SampleRing


class MarkerTimeline:
    def __init__(self, events, frames: int, sample_rate: int = 44100):
        self.sample_rate = sample_rate
        self.music_origin = 0
        self.duration_samples = frames
        self.content_end_sample = frames
        self.safety_end_sample = frames + sample_rate
        self._events = events

    def iter_groups(self):
        yield from self._events


def tone(value: float, frames: int = 44100) -> np.ndarray:
    return np.full((frames, 2), value, dtype=np.float32)


def engine() -> AudioEngine:
    audio = AudioEngine()
    audio.allow_without_device = True
    audio.use_limiter = False
    audio.set_volume(1.0)
    audio._install_buffers(44100, 512, 80)
    return audio


def read_block(audio: AudioEngine) -> np.ndarray:
    out = np.zeros((audio.blocksize, 2), dtype=np.float32)
    audio.process_callback(out)
    return out


class RingTest(unittest.TestCase):
    def test_respeita_capacidade_e_a_volta_do_buffer(self):
        ring = SampleRing(8, 2)
        source = np.arange(20, dtype=np.float32).reshape(10, 2)
        with ring.lock:
            ring.blit_unlocked(source[:4])
            out = np.zeros((4, 2), dtype=np.float32)
            ring.read_into_unlocked(out)
        np.testing.assert_allclose(out, source[:4])
        with ring.lock:
            ring.blit_unlocked(source[4:])
            out = np.zeros((6, 2), dtype=np.float32)
            ring.read_into_unlocked(out)
        np.testing.assert_allclose(out, source[4:])
        self.assertEqual(ring.available_unlocked(), 0)


class EngineTest(unittest.TestCase):
    def test_nao_renderiza_a_musica_inteira(self):
        audio = engine()
        big = []
        original = np.zeros

        def spy(*args, **kwargs):
            array = original(*args, **kwargs)
            if getattr(array, "ndim", 0) == 2 and array.shape[0] > audio.actual_sample_rate * 2:
                big.append(array.shape)
            return array

        np.zeros = spy
        try:
            timeline = MarkerTimeline([], frames=10 * 60 * 44100)
            audio.play(timeline, {"audio_1": tone(0.2, 1000)})
            time.sleep(0.05)
            audio.stop()
        finally:
            np.zeros = original
            audio.close()
        self.assertEqual(big, [])
        self.assertLess(audio.stats().buffer_frames, 44100)

    def test_stop_descarta_o_audio_ja_preparado(self):
        audio = engine()
        timeline = MarkerTimeline([(ScheduledEvent(0, "click"),)], frames=SR_LONG)
        try:
            audio.play(timeline, {"click": tone(0.5)})
            self.assertGreater(audio.stats().buffered_frames, 0)
            audio.stop()
            block = read_block(audio)
            self.assertEqual(audio.stats().buffered_frames, 0)
            self.assertTrue(np.all(block == 0))
        finally:
            audio.close()

    def test_troca_de_musica_nao_reproduz_evento_antigo(self):
        audio = engine()
        first = MarkerTimeline([(ScheduledEvent(0, "a"),)], frames=44100)
        second = MarkerTimeline([(ScheduledEvent(0, "b"),)], frames=44100)
        try:
            audio.play(first, {"a": tone(0.4)})
            audio.stop()
            audio.play(second, {"b": tone(0.1)})
            block = read_block(audio)
            self.assertAlmostEqual(float(block.mean()), 0.1, places=3)
        finally:
            audio.close()

    def test_volume_durante_a_reproducao_sem_reabrir_stream(self):
        audio = engine()
        audio.set_volume(0.5)
        timeline = MarkerTimeline([(ScheduledEvent(0, "click"),)], frames=4096)
        try:
            audio.play(timeline, {"click": tone(0.4, 4096)})
            opens = audio._stream_id
            block = read_block(audio)
            self.assertAlmostEqual(float(block[0, 0]), 0.2, places=3)
            audio.set_volume(0.0)
            for _ in range(3):
                later = read_block(audio)
            self.assertAlmostEqual(float(later.mean()), 0.0, places=3)
            self.assertEqual(audio._stream_id, opens)
        finally:
            audio.close()

    def test_play_stop_nao_acumula_threads(self):
        audio = engine()
        timeline = MarkerTimeline([(ScheduledEvent(0, "click"),)], frames=SR_LONG)
        before = threading.active_count()
        try:
            for _ in range(12):
                audio.play(timeline, {"click": tone(0.2, 1000)})
                audio.stop()
        finally:
            audio.close()
        time.sleep(0.05)
        self.assertLessEqual(threading.active_count(), before + 1)


SR_LONG = 30 * 44100


class RealtimeBufferTest(unittest.TestCase):
    def test_cinco_segundos_sem_underrun(self):
        audio = engine()
        audio._install_buffers(44100, 512, 150)
        timeline = MarkerTimeline(
            [(ScheduledEvent(index * 22050, "click"),) for index in range(12)],
            frames=6 * 44100,
        )
        underruns = self._run(audio, timeline, seconds=5)
        self.assertEqual(underruns, 0)

    def _run(self, audio: AudioEngine, timeline, seconds: float) -> int:
        try:
            audio.play(timeline, {"click": tone(0.2, 2000)})
            out = np.zeros((audio.blocksize, 2), dtype=np.float32)
            period = audio.blocksize / audio.actual_sample_rate
            next_tick = time.perf_counter()
            deadline = next_tick + seconds
            while time.perf_counter() < deadline:
                next_tick += period
                audio.process_callback(out)
                if audio.consume_natural_end():
                    break
                delay = next_tick - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
            return audio.stats().underruns
        finally:
            audio.stop()
            audio.close()


if __name__ == "__main__":
    unittest.main()
