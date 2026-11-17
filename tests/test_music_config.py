"""JSON versionado, validação e migração do protótipo."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from click_guide.errors import MusicConfigError
from click_guide.models.music import parse_music_document
from click_guide.paths import app_root
from click_guide.storage.repositories import load_music, save_music


class MusicConfigTest(unittest.TestCase):
    def test_rejeita_campos_invalidos(self):
        with self.assertRaises(MusicConfigError):
            parse_music_document({"version": 2, "name": "", "bpm": 120, "time_signature": "4/4",
                                  "duration_minutes": 1, "click_pattern": ["audio_1"] * 4,
                                  "count_in": {"enabled": True, "intro_enabled": False}})
        with self.assertRaises(MusicConfigError):
            parse_music_document({"version": 2, "name": "A", "bpm": 10, "time_signature": "4/4",
                                  "duration_minutes": 1, "click_pattern": ["audio_1"] * 4,
                                  "count_in": {"enabled": True, "intro_enabled": False}})
        with self.assertRaises(MusicConfigError):
            parse_music_document({"version": 2, "name": "A", "bpm": 120, "time_signature": "5/4",
                                  "duration_minutes": 1, "click_pattern": ["audio_1"] * 5,
                                  "count_in": {"enabled": True, "intro_enabled": False}})
        with self.assertRaises(MusicConfigError):
            parse_music_document({"version": 9})

    def test_salva_e_carrega_sem_caminhos_de_audio(self):
        from click_guide.models.music import CountIn, Music

        music = Music("Abertura", 100, "3/4", 2.5, ("audio_1", "audio_2", "audio_2"), CountIn(True, False))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "abertura.json"
            save_music(path, music)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], 2)
            self.assertNotIn("click_files", payload)
            self.assertNotIn("voice_files", payload)
            loaded = load_music(path).music
            self.assertEqual(loaded, music)

    def test_migra_o_arquivo_antigo_do_projeto(self):
        parsed = load_music(app_root() / "audios" / "musica.json")
        music = parsed.music
        self.assertEqual(music.name, "Eterno Deus")
        self.assertEqual(music.time_signature, "4/4")
        self.assertEqual(music.bpm, 115)
        self.assertAlmostEqual(music.duration_minutes, 16 / 115)
        self.assertEqual(music.click_pattern, ("audio_1", "audio_2", "audio_2", "audio_2"))
        self.assertTrue(music.count_in.enabled)
        self.assertTrue(music.count_in.intro_enabled)
        self.assertIn("click_1", parsed.legacy_audio)
        self.assertTrue(parsed.legacy_audio["click_1"].endswith("tempo_1.wav"))
        saved = music.to_dict()
        self.assertNotIn("/home/", json.dumps(saved))

    def test_aceita_clicks_antigos_dentro_do_formato_novo(self):
        parsed = parse_music_document({
            "version": 2,
            "name": "Antiga",
            "bpm": 90,
            "time_signature": "6/8",
            "duration_minutes": 3,
            "click_pattern": ["1", "2", "2", "1", "2", "2"],
            "count_in": {"enabled": False, "intro_enabled": True},
        })
        self.assertEqual(parsed.music.click_pattern[0], "audio_1")
        self.assertEqual(parsed.music.click_pattern[3], "audio_1")
        self.assertFalse(parsed.music.count_in.enabled)
        self.assertTrue(parsed.music.count_in.intro_enabled)


if __name__ == "__main__":
    unittest.main()
