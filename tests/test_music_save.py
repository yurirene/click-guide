"""O nome da música define o arquivo, sem pedir o nome outra vez."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from click_guide.models.music import CountIn, Music
from click_guide.screens import music_editor
from click_guide.screens.music_editor import MusicEditor
from click_guide.storage.repositories import load_music, music_file_name, save_music


def make_music(name: str, bpm: float = 120) -> Music:
    return Music(name, bpm, "4/4", 5, ("audio_1", "audio_2", "audio_2", "audio_2"), CountIn(True, True))


class MusicFileNameTest(unittest.TestCase):
    def test_nome_vira_arquivo_simples(self):
        self.assertEqual(music_file_name("Noite de Paz"), "noite_de_paz.json")
        self.assertEqual(music_file_name("HNC 230 - Oh Vinde adoremos"), "hnc_230_oh_vinde_adoremos.json")
        self.assertEqual(music_file_name("Seu nome é"), "seu_nome_e.json")
        self.assertEqual(music_file_name("  Coração / Ação: 1? "), "coracao_acao_1.json")

    def test_nomes_que_o_windows_nao_aceita(self):
        self.assertEqual(music_file_name("???"), "musica.json")
        self.assertEqual(music_file_name("CON"), "musica_con.json")
        self.assertLessEqual(len(music_file_name("a" * 400)), 100)


class MusicEditorSaveTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.messagebox = self._patch("messagebox")
        self.filedialog = self._patch("filedialog")
        self._patch("data_path").side_effect = lambda *_parts: self.folder
        self.notes: list[str] = []

    def _patch(self, name: str):
        patcher = patch.object(music_editor, name)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def _editor(self, music: Music, path: Path | None = None, saved_name: str = ""):
        editor = SimpleNamespace(
            path=path,
            saved_name=saved_name,
            app=SimpleNamespace(note=self.notes.append),
            music_from_form=lambda: music,
        )
        editor._save_target = lambda item: MusicEditor._save_target(editor, item)
        return editor

    def test_musica_nova_usa_o_nome_sem_abrir_dialogo(self):
        editor = self._editor(make_music("Noite de Paz"))
        MusicEditor.save(editor)
        target = self.folder / "noite_de_paz.json"
        self.assertEqual(load_music(target).music.name, "Noite de Paz")
        self.assertEqual(editor.path, target)
        self.filedialog.asksaveasfilename.assert_not_called()
        self.messagebox.askyesno.assert_not_called()

    def test_nao_substitui_outra_musica_sem_confirmar(self):
        target = self.folder / "noite_de_paz.json"
        save_music(target, make_music("Noite de Paz", 90))
        self.messagebox.askyesno.return_value = False
        editor = self._editor(make_music("Noite de Paz", 120))
        MusicEditor.save(editor)
        self.assertEqual(load_music(target).music.bpm, 90)
        self.assertIsNone(editor.path)

        self.messagebox.askyesno.return_value = True
        MusicEditor.save(editor)
        self.assertEqual(load_music(target).music.bpm, 120)

    def test_musica_carregada_continua_no_mesmo_arquivo(self):
        target = self.folder / "230 - antigo.json"
        save_music(target, make_music("Oh Vinde", 100))
        editor = self._editor(make_music("Oh Vinde", 104), target, "Oh Vinde")
        MusicEditor.save(editor)
        self.assertEqual(load_music(target).music.bpm, 104)
        self.assertEqual(list(self.folder.glob("*.json")), [target])
        self.messagebox.askyesnocancel.assert_not_called()

    def test_nome_alterado_pergunta_se_cria_outro_arquivo(self):
        original = self.folder / "antiga.json"
        save_music(original, make_music("Antiga", 100))

        self.messagebox.askyesnocancel.return_value = None
        editor = self._editor(make_music("Outra", 120), original, "Antiga")
        MusicEditor.save(editor)
        self.assertEqual(load_music(original).music.name, "Antiga")

        self.messagebox.askyesnocancel.return_value = True
        MusicEditor.save(editor)
        self.assertEqual(load_music(original).music.name, "Antiga")
        self.assertEqual(load_music(self.folder / "outra.json").music.name, "Outra")

        self.messagebox.askyesnocancel.return_value = False
        editor = self._editor(make_music("Renomeada", 120), original, "Antiga")
        MusicEditor.save(editor)
        self.assertEqual(load_music(original).music.name, "Renomeada")


if __name__ == "__main__":
    unittest.main()
