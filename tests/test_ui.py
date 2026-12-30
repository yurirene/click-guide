"""A interface abre e as três telas são construídas sem dispositivo de áudio."""

from __future__ import annotations

import os
import unittest

import customtkinter as ctk

from click_guide.app import ClickGuideApp
from click_guide.models.music import CountIn, Music


class InterfaceTest(unittest.TestCase):
    def test_tres_telas_e_formulario(self):
        if os.environ.get("CLICK_GUIDE_SKIP_UI") == "1":
            self.skipTest("Interface desativada neste ambiente.")
        try:
            import tkinter as tk
        except Exception as exc:  # pragma: no cover - ambiente sem Tk
            self.skipTest(f"Tkinter indisponível: {exc}")
        try:
            root = ctk.CTk()
        except tk.TclError as exc:
            self.skipTest(f"Display gráfico indisponível: {exc}")
        root.withdraw()
        app = ClickGuideApp(root, open_audio=False)
        try:
            app.library.ready.wait(5)
            for name in ("editor", "settings", "player"):
                app.shell.show(name)
                root.update_idletasks()
            editor = app.shell.screens["editor"]
            editor.show_music(Music(
                "Palco", 90, "6/8", 4,
                ("audio_1", "audio_2", "audio_2", "audio_1", "audio_2", "audio_2"),
                CountIn(True, False),
            ))
            music = editor.music_from_form()
            self.assertEqual(music.time_signature, "6/8")
            self.assertEqual(len(music.click_pattern), 6)
            self.assertIn("semínimas por minuto", editor.bpm_caption.get())
            app.shell.show("player")
            root.update()

            app.toggle_stage()
            root.update()
            self.assertEqual(root.state(), "withdrawn")
            self.assertEqual(app.stage.state(), "normal")
            self.assertLess(app.stage.winfo_height(), 120)
            app.player.current_name = "Noite de Paz"
            app.stage.poll()
            self.assertEqual(app.stage.song.get(), "Noite de Paz")
            app.toggle_stage()
            root.update()
            self.assertEqual(root.state(), "normal")
            self.assertEqual(app.stage.state(), "withdrawn")
        finally:
            app.shutdown()


if __name__ == "__main__":
    unittest.main()
