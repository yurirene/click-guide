"""Estabilidade do caminho de streaming, sem renderizar a música inteira."""

from __future__ import annotations

import gc
import os
import time
import tracemalloc
import unittest

import numpy as np

from click_guide.core.audio_scheduler import build_timeline
from click_guide.core.block_source import iterate_blocks
from click_guide.models.music import CountIn, Music
from click_guide.models.time_signature import PADRAO_INICIAL, duracao_passo, sample_index


class StabilityTest(unittest.TestCase):
    def test_bpm_permanece_estavel_por_duas_horas_de_eventos(self):
        step = duracao_passo(137, "4/4")
        beats = 137 * 120
        total = sample_index(beats, step, 44100)
        ideal = beats * step * 44100
        self.assertLessEqual(abs(total - ideal), 0.5)

    def test_streaming_prolongado_nao_cresce_memoria(self):
        seconds = float(os.environ.get("CLICK_GUIDE_STRESS_SECONDS", "120"))
        music = Music(
            "Estresse",
            132,
            "6/8",
            max(seconds, 1.0) / 60.0,
            PADRAO_INICIAL["6/8"],
            CountIn(True, True),
        )
        timeline = build_timeline(music, 44100, ("1", "2", "3", "4", "2", "3"), max_sample_frames=22050)
        samples = {
            "click_1": np.full((4000, 2), 0.2, dtype=np.float32),
            "click_2": np.full((2500, 2), 0.15, dtype=np.float32),
            "intro": np.full((8000, 2), 0.1, dtype=np.float32),
            "count_1": np.full((6000, 2), 0.1, dtype=np.float32),
            "count_2": np.full((6000, 2), 0.1, dtype=np.float32),
            "count_3": np.full((6000, 2), 0.1, dtype=np.float32),
            "count_4": np.full((6000, 2), 0.1, dtype=np.float32),
        }
        gc.collect()
        tracemalloc.start()
        produced = 0
        blocks = 0
        window = time.perf_counter()
        max_block = 0.0
        counted = 0
        for _block, is_last in iterate_blocks(timeline, samples, 512, should_stop=lambda: False, limiter=True):
            produced += 512
            blocks += 1
            counted += 1
            if counted == 200:
                max_block = max(max_block, (time.perf_counter() - window) / 200)
                window = time.perf_counter()
                counted = 0
            if is_last:
                break
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        gc.collect()
        self.assertGreater(blocks, 100)
        self.assertGreaterEqual(produced, timeline.content_end_sample)
        self.assertLess(peak, 32_000_000)
        self.assertGreater(max_block, 0)
        self.assertLess(max_block, 512 / 44100)


if __name__ == "__main__":
    unittest.main()
