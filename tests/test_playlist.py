"""Playlist independente dos arquivos de música."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from click_guide.core.playlist_manager import PlaylistManager
from click_guide.models.music import CountIn, Music
from click_guide.storage.repositories import load_playlist, save_music, save_playlist


def write_song(directory: Path, name: str) -> Path:
    path = directory / f"{name}.json"
    save_music(path, Music(name, 120, "4/4", 1, ("audio_1", "audio_2", "audio_2", "audio_2"), CountIn(True, False)))
    return path


class PlaylistTest(unittest.TestCase):
    def test_adiciona_reordena_remove_e_nao_altera_a_musica(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            first = write_song(folder, "um")
            second = write_song(folder, "dois")
            before = first.read_bytes()
            manager = PlaylistManager()
            notes = manager.add_files([str(first), str(second)])
            self.assertEqual(notes, [])
            self.assertEqual(first.read_bytes(), before)
            self.assertEqual(manager.current().name, "um")
            manager.move(0, 1)
            self.assertEqual([entry.music.name for entry in manager.entries], ["dois", "um"])
            self.assertEqual(manager.index, 1)
            self.assertEqual(manager.current().name, "um")
            manager.select(0)
            self.assertEqual(manager.current().name, "dois")
            manager.remove([0])
            self.assertEqual([entry.music.name for entry in manager.entries], ["um"])

    def test_salva_caminhos_relativos_e_avisa_ausente(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            song = write_song(folder, "tema")
            manager = PlaylistManager()
            manager.add_files([str(song)])
            manager.add_files([str(folder / "nao_existe.json")])
            self.assertIsNone(manager.entries[1].music)
            self.assertIn("não encontrado", manager.entries[1].error)
            destination = folder / "playlist.json"
            manager.name = "Culto"
            save_playlist(destination, manager.to_playlist())
            payload = json.loads(destination.read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], 1)
            self.assertEqual(payload["name"], "Culto")
            loaded = PlaylistManager()
            notes = loaded.load_file(destination)
            self.assertEqual(loaded.current().name, "tema")
            self.assertEqual(len(notes), 1)
            self.assertEqual(load_playlist(destination).name, "Culto")


if __name__ == "__main__":
    unittest.main()
