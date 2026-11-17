"""Tempo absoluto, compassos e contagem."""

from __future__ import annotations

import unittest

import numpy as np

from click_guide.core.audio_scheduler import build_timeline
from click_guide.core.block_source import iterate_blocks
from click_guide.models.music import CountIn, Music
from click_guide.models.time_signature import (
    duracao_compasso,
    duracao_passo,
    duracao_pulso_principal,
    sample_index,
)


SR = 44100


def song(signature: str, bpm: float = 120, minutes: float = 1, count: bool = True, intro: bool = False) -> Music:
    from click_guide.models.time_signature import PADRAO_INICIAL

    return Music(
        name="Teste",
        bpm=bpm,
        time_signature=signature,
        duration_minutes=minutes,
        click_pattern=PADRAO_INICIAL[signature],
        count_in=CountIn(enabled=count, intro_enabled=intro),
    )


def groups(music: Music, count_map=("1", "2", "3", "4", "2", "3")):
    return list(build_timeline(music, SR, count_map, max_sample_frames=100).iter_groups())


class TimebaseTest(unittest.TestCase):
    def test_definicoes_de_bpm(self):
        self.assertAlmostEqual(duracao_pulso_principal(120), 0.5)
        self.assertAlmostEqual(duracao_passo(120, "4/4"), 0.5)
        self.assertAlmostEqual(duracao_passo(120, "3/4"), 0.5)
        self.assertAlmostEqual(duracao_pulso_principal(60), 1.0)
        self.assertAlmostEqual(duracao_passo(60, "6/8"), 1.0)
        self.assertAlmostEqual(duracao_passo(120, "6/8"), 0.5)
        self.assertAlmostEqual(duracao_compasso(60, "6/8"), 6.0)

    def test_sem_deriva_em_cem_mil_passos(self):
        step = duracao_passo(96, "6/8")
        worst = 0.0
        for index in range(0, 100_001, 50):
            expected = index * step * SR
            worst = max(worst, abs(sample_index(index, step, SR) - expected))
        self.assertLessEqual(worst, 0.5)

    def test_duracao_exata_nao_inclui_o_tempo_do_limite(self):
        events = [group[0].start_sample for group in groups(song("4/4", 120, 1, count=False))]
        end = int(round(60 * SR))
        self.assertEqual(len(events), 120)
        self.assertLess(events[-1], end)
        self.assertEqual(sample_index(120, 0.5, SR), end)

    def test_compasso_parcial_nao_e_completado(self):
        # 2,5 semínimas a 120 BPM = 1,25 s. Entram os inícios em 0, 0,5 e 1,0.
        minutes = 1.25 / 60.0
        events = [group[0].start_sample for group in groups(song("4/4", 120, minutes, count=False))]
        self.assertEqual(len(events), 3)
        self.assertEqual(events, [0, SR // 2, SR])

    def test_tres_por_quatro_e_seis_por_oito(self):
        self.assertEqual(len(groups(song("3/4", 90, 0.5, count=False))), 45)
        # 6/8 no mesmo andamento do 4/4: 60 BPM → um click por segundo → 60 em 1 min.
        timeline = build_timeline(song("6/8", 60, 1), SR, max_sample_frames=10)
        music_events = [
            group for group in timeline.iter_groups() if group[0].start_sample >= timeline.music_origin
        ]
        self.assertEqual(len(music_events), 60)
        self.assertEqual(music_events[0][0].sample_key, "click_1")
        self.assertEqual(music_events[3][0].sample_key, "click_1")

    def test_contagem_fica_fora_da_duracao(self):
        timeline = build_timeline(song("4/4", 120, 1, intro=True), SR, max_sample_frames=8)
        self.assertEqual(timeline.music_origin, int(round(2.5 * SR)))
        self.assertEqual(timeline.duration_samples, int(round(60 * SR)))
        ordered = list(timeline.iter_groups())
        self.assertEqual(ordered[0][0].sample_key, "intro")
        self.assertEqual(ordered[1][0].sample_key, "click_1")
        self.assertEqual(ordered[1][1].sample_key, "count_1")
        self.assertEqual(ordered[1][0].start_sample, ordered[1][1].start_sample)
        self.assertEqual(ordered[4][1].sample_key, "count_4")
        self.assertGreaterEqual(ordered[5][0].start_sample, timeline.music_origin)
        self.assertEqual(ordered[5][0].sample_key, "click_1")

    def test_seis_por_oito_reutiliza_arquivos_sem_exigir_5_e_6(self):
        timeline = build_timeline(song("6/8", 60, 0.1, intro=True), SR, ("1", "2", "3", "4", "2", "3"), 8)
        count_voices = [event.sample_key for group in timeline.iter_groups() for event in group if event.sample_key.startswith("count_")]
        self.assertEqual(count_voices, ["count_1", "count_2", "count_3", "count_4", "count_2", "count_3"])
        # Intro (1 semínima) + 6 clicks de contagem = 7 s a 60 BPM.
        self.assertEqual(timeline.music_origin, 7 * SR)

    def test_sem_contagem_comeca_no_zero(self):
        timeline = build_timeline(song("3/4", 100, 0.2, count=False, intro=False), SR, max_sample_frames=4)
        self.assertEqual(timeline.music_origin, 0)
        first = next(timeline.iter_groups())
        self.assertEqual(first[0].start_sample, 0)
        self.assertEqual(first[0].sample_key, "click_1")

    def test_contagem_toca_junto_com_o_click(self):
        """O número e o click usam o mesmo instante e as chaves do banco de amostras."""
        timeline = build_timeline(song("4/4", 120, 0.05, intro=False), SR, max_sample_frames=1000)
        first = next(timeline.iter_groups())
        self.assertEqual([event.sample_key for event in first], ["click_1", "count_1"])
        self.assertEqual(first[0].start_sample, first[1].start_sample)

        bank = {
            "click_1": np.full((2000, 2), 0.5, dtype=np.float32),
            "click_2": np.full((2000, 2), 0.25, dtype=np.float32),
            "count_1": np.full((2000, 2), 0.5, dtype=np.float32),
            "count_2": np.full((2000, 2), 0.5, dtype=np.float32),
            "count_3": np.full((2000, 2), 0.5, dtype=np.float32),
            "count_4": np.full((2000, 2), 0.5, dtype=np.float32),
        }
        block, _ = next(iterate_blocks(timeline, bank, 512, lambda: False, limiter=False))
        # Sem o mapeamento audio_* → click_*, só a contagem entraria (~0.5).
        self.assertGreater(float(np.max(np.abs(block))), 0.9)


if __name__ == "__main__":
    unittest.main()
