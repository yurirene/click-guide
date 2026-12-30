"""Modo Palco: barra compacta, sempre visível, só com os comandos de execução."""

from __future__ import annotations

import sys
import time
import tkinter as tk

import customtkinter as ctk

from click_guide.errors import ClickGuideError
from click_guide.screens import theme
from click_guide.screens.widgets import format_clock, make_button

BUTTON_HEIGHT = 48
NOTICE_SECONDS = 5
PHASES = {
    "stopped": ("PARADO", theme.TEXT_SECONDARY),
    "count_in": ("CONTAGEM", "#F5B83D"),
    "playing": ("TOCANDO", theme.ACCENT),
}


class StageBar(ctk.CTkToplevel):
    def __init__(self, app) -> None:
        super().__init__(app.root, fg_color=theme.SIDEBAR)
        self.withdraw()
        self.app = app
        self._drag = (0, 0)
        self._notice_until = 0.0
        self.title("Click Guide · Palco")
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", app.leave_stage)

        self.song = tk.StringVar()
        self.detail = tk.StringVar()
        self.clock = tk.StringVar()

        ctk.CTkFrame(self, height=2, fg_color=theme.ACCENT, corner_radius=0).pack(fill="x")
        bar = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        bar.pack(fill="both", expand=True, padx=theme.SPACE, pady=theme.SPACE)
        bar.grid_columnconfigure(5, weight=1)

        for column, (label, command, kind, width) in enumerate((
            ("Anterior", app.player.previous_song, "neutral", 84),
            ("PLAY", app.player.play, "play", 120),
            ("Sem intro", app.player.play_without_intro, "play_alt", 92),
            ("STOP", app.player.stop, "stop", 104),
            ("Próxima", app.player.next_song, "neutral", 84),
        )):
            make_button(
                bar,
                label,
                command=lambda action=command: self._run(action),
                kind=kind,
                height=BUTTON_HEIGHT,
                width=width,
            ).grid(row=0, column=column, padx=(0, 6))

        # Sem propagação: um nome longo é cortado em vez de empurrar os botões.
        info = ctk.CTkFrame(bar, fg_color="transparent", width=120, height=BUTTON_HEIGHT)
        info.grid(row=0, column=5, sticky="ew", padx=theme.SPACE)
        info.pack_propagate(False)
        song = ctk.CTkLabel(info, textvariable=self.song, font=theme.font(18, "bold"), text_color=theme.TEXT, anchor="w", height=22)
        song.pack(fill="x")
        detail = ctk.CTkLabel(info, textvariable=self.detail, font=theme.font(12), text_color=theme.TEXT_SECONDARY, anchor="w", height=16)
        detail.pack(fill="x")
        self.progress = ctk.CTkProgressBar(info, **{**theme.progress_kwargs(), "height": 5})
        self.progress.set(0)
        self.progress.pack(fill="x", side="bottom")

        times = ctk.CTkFrame(bar, fg_color="transparent")
        times.grid(row=0, column=6, padx=theme.SPACE)
        self.phase = ctk.CTkLabel(times, text="", font=theme.font(11, "bold"), height=16, width=104)
        self.phase.pack()
        ctk.CTkLabel(times, textvariable=self.clock, font=theme.font(16, "bold"), text_color=theme.TEXT, height=22).pack()

        make_button(bar, "Sair", command=app.leave_stage, kind="neutral", height=BUTTON_HEIGHT, width=56).grid(row=0, column=7)

        for widget in (info, song, detail):
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)
        app.bind_shortcuts(self)
        self.bind("<Escape>", lambda _event: app.leave_stage())
        app.status.trace_add("write", self._on_status)

    def open(self) -> None:
        self._notice_until = 0.0
        self.poll()
        self.update_idletasks()
        left, _top, right, bottom = _work_area(self)
        height = self.winfo_reqheight()
        # wm_geometry usa pixels reais; geometry() do customtkinter aplicaria a escala de novo.
        self.wm_geometry(f"{right - left}x{height}+{left}+{bottom - height}")
        self.deiconify()
        self.lift()
        # Janela sem moldura não recebe o teclado sozinha.
        self.after(50, self.focus_force)

    def poll(self) -> None:
        player = self.app.player
        playlist = self.app.playlist
        music = player.current_music
        phase = player.phase()
        text, color = PHASES[phase]
        self.phase.configure(text=text, text_color=color)
        self.song.set(player.current_name or "Nenhuma música")
        total = music.duration_minutes * 60.0 if music is not None else 0
        progress = player.progress() if phase == "playing" else 0
        self.progress.set(progress)
        self.clock.set(f"{format_clock(progress * total)} / {format_clock(total)}")
        if time.monotonic() < self._notice_until:
            self.detail.set(self.app.status.get())
            return
        parts = []
        if music is not None:
            parts.append(f"{music.bpm:g} BPM · {music.time_signature}")
        entries = playlist.entries
        if 0 <= playlist.index < len(entries):
            parts.insert(0, f"{playlist.index + 1}/{len(entries)}")
            if playlist.index + 1 < len(entries):
                upcoming = entries[playlist.index + 1]
                parts.append(f"A seguir: {upcoming.music.name if upcoming.music else 'música ausente'}")
        self.detail.set("   ·   ".join(parts))

    def _run(self, action) -> None:
        try:
            action()
        except ClickGuideError as exc:
            self.app.note(str(exc), dialog=True)
        self.poll()

    def _on_status(self, *_args) -> None:
        """Avisos do programa ocupam a linha de detalhes por alguns segundos."""
        self._notice_until = time.monotonic() + NOTICE_SECONDS

    def _drag_start(self, event) -> None:
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _drag_move(self, event) -> None:
        self.wm_geometry(f"+{event.x_root - self._drag[0]}+{event.y_root - self._drag[1]}")


def _work_area(window: tk.Misc) -> tuple[int, int, int, int]:
    """Área livre da tela principal, descontando a barra de tarefas no Windows."""
    if sys.platform == "win32":
        from ctypes import byref, windll, wintypes

        rect = wintypes.RECT()
        if windll.user32.SystemParametersInfoW(0x0030, 0, byref(rect), 0):  # SPI_GETWORKAREA
            return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()
