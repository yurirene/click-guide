"""Comandos do player sobre o motor real, sem dispositivo de áudio."""

from __future__ import annotations

import time
import unittest

import numpy as np

from click_guide.core.audio_engine import AudioEngine
from click_guide.core.player import Player
from click_guide.core.playlist_manager import PlaylistManager
from click_guide.core.samples import SampleLibrary
from click_guide.models.music import CountIn, Music
from click_guide.models.settings import default_settings
from click_guide.models.time_signature import PADRAO_INICIAL


class PlayerCommandTest(unittest.TestCase):
    def setUp(self):
        self.engine = AudioEngine()
        self.engine.allow_without_device = True
        self.engine.use_limiter = False
        self.engine._install_buffers(44100, 256, 40)
        self.library = SampleLibrary()
        bank = {
            "click_1": np.full((800, 2), 0.2, dtype=np.float32),
            "click_2": np.full((800, 2), 0.1, dtype=np.float32),
            "intro": np.full((800, 2), 0.05, dtype=np.float32),
            "count_1": np.full((800, 2), 0.05, dtype=np.float32),
            "count_2": np.full((800, 2), 0.05, dtype=np.float32),
            "count_3": np.full((800, 2), 0.05, dtype=np.float32),
            "count_4": np.full((800, 2), 0.05, dtype=np.float32),
        }
        self.library.loaded = bank
        self.library.max_length = 800
        self.library.ready.set()
        self.playlist = PlaylistManager()
        self.settings = default_settings()
        self.player = Player(self.engine, self.library, self.playlist, lambda: self.settings)
        self.playlist.entries = []
        for name, signature in (("Um", "4/4"), ("Dois", "3/4"), ("Três", "6/8")):
            self.playlist.entries.append(_entry(name, signature))
        self.playlist.index = 0
        self.player.sync = None

    def tearDown(self):
        self.engine.close()

    def test_play_stop_e_navegacao_nao_disparam_sozinhas(self):
        self.player._remember_current()
        self.player.play()
        self.assertEqual(self.player.phase(), "count_in")
        self.player.next_song()
        self.assertEqual(self.player.state, "stopped")
        self.assertEqual(self.playlist.current().name, "Dois")
        self.player.previous_song()
        self.assertEqual(self.playlist.current().name, "Um")
        self.assertEqual(self.player.state, "stopped")
        self.player.play()
        self.player.stop()
        self.assertEqual(self.player.state, "stopped")
        self.assertEqual(self.engine.stats().buffered_frames, 0)

    def test_fim_nao_avanca_a_playlist(self):
        self.player._remember_current()
        self.player.play()
        out = np.zeros((self.engine.blocksize, 2), dtype=np.float32)
        deadline = time.perf_counter() + 20
        while time.perf_counter() < deadline and self.player.state != "stopped":
            self.engine.process_callback(out)
            self.player.poll()
            time.sleep(0)
        self.assertEqual(self.player.state, "stopped")
        self.assertEqual(self.playlist.current().name, "Um")

    def test_play_sem_intro_comeca_no_click(self):
        self.player._remember_current()
        self.player.play_without_intro()
        self.assertEqual(self.player.state, "playing")
        self.assertEqual(self.player.phase(), "playing")
        self.assertEqual(self.engine.music_origin, 0)
        self.player.stop()


def _entry(name: str, signature: str):
    from click_guide.core.playlist_manager import PlaylistEntry
    from pathlib import Path

    music = Music(name, 160, signature, 0.05, PADRAO_INICIAL[signature], CountIn(True, False))
    return PlaylistEntry(f"{name}.json", Path(name), music, None)


if __name__ == "__main__":
    unittest.main()
