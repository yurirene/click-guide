"""Navegação lateral e área de conteúdo das três telas."""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from click_guide import __version__
from click_guide.screens import theme
from click_guide.screens.music_editor import MusicEditor
from click_guide.screens.player_screen import PlayerScreen
from click_guide.screens.settings import SettingsScreen
from click_guide.screens.widgets import make_button


class Shell(ctk.CTkFrame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, fg_color=theme.BG, corner_radius=0)
        self.app = app
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(
            self,
            width=theme.SIDEBAR_WIDTH,
            fg_color=theme.SIDEBAR,
            corner_radius=0,
            border_width=0,
        )
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        self.sidebar.grid_propagate(False)

        logo = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        logo.pack(fill="x", padx=theme.PAD_SM, pady=(theme.PAD_LG, theme.PAD_LG))
        ctk.CTkLabel(
            logo,
            text="CLICK ",
            font=theme.font(16, "bold"),
            text_color=theme.TEXT,
        ).pack(side="left")
        ctk.CTkLabel(
            logo,
            text="GUIDE",
            font=theme.font(16, "bold"),
            text_color=theme.ACCENT,
        ).pack(side="left")

        nav = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nav.pack(fill="x", padx=theme.SPACE, pady=(0, theme.PAD_SM))
        self.buttons: dict[str, ctk.CTkButton] = {}
        for key, label in (
            ("player", "Player"),
            ("editor", "Editor"),
            ("settings", "Configurações"),
        ):
            button = make_button(
                nav,
                label,
                command=lambda name=key: self.show(name),
                kind="nav",
            )
            button.pack(fill="x", pady=2)
            self.buttons[key] = button

        footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=theme.PAD_SM, pady=theme.PAD_MD)
        self.midi_footer = tk.StringVar(value=f"v{__version__} · MIDI desconectado")
        ctk.CTkLabel(
            footer,
            textvariable=self.midi_footer,
            font=theme.font(11),
            text_color=theme.TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=theme.SIDEBAR_WIDTH - 32,
        ).pack(anchor="w")

        make_button(self.sidebar, "Modo Palco (F11)", command=app.enter_stage, kind="play_alt").pack(
            side="bottom", fill="x", padx=theme.PAD_SM
        )

        border = ctk.CTkFrame(self, width=1, fg_color=theme.SIDEBAR_BORDER, corner_radius=0)
        border.grid(row=0, column=1, sticky="ns")

        content = ctk.CTkFrame(self, fg_color=theme.BG, corner_radius=0)
        content.grid(row=0, column=2, sticky="nsew")
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)

        self.host = ctk.CTkFrame(content, fg_color=theme.BG, corner_radius=0)
        self.host.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=theme.CONTENT_PAD_X,
            pady=(theme.CONTENT_PAD_Y, theme.SPACE),
        )
        self.host.grid_columnconfigure(0, weight=1)
        self.host.grid_rowconfigure(0, weight=1)

        status_bar = ctk.CTkFrame(content, fg_color=theme.BG, corner_radius=0, height=28)
        status_bar.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=theme.CONTENT_PAD_X,
            pady=(0, theme.PAD_SM),
        )
        ctk.CTkLabel(
            status_bar,
            textvariable=app.status,
            font=theme.font(12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
            justify="left",
        ).pack(fill="x")

        self.screens = {
            "editor": MusicEditor(self.host, app),
            "settings": SettingsScreen(self.host, app),
            "player": PlayerScreen(self.host, app),
        }
        self.current = "player"
        self.show("player")

    def show(self, name: str) -> None:
        for screen in self.screens.values():
            screen.pack_forget()
            screen.grid_forget()
        screen = self.screens[name]
        screen.grid(row=0, column=0, sticky="nsew")
        self.current = name
        self._sync_nav()
        self._sync_midi_footer()
        if hasattr(screen, "on_show"):
            screen.on_show()

    def poll(self) -> None:
        self._sync_midi_footer()
        screen = self.screens.get(self.current)
        if hasattr(screen, "poll"):
            screen.poll()

    def _sync_nav(self) -> None:
        for key, button in self.buttons.items():
            kind = "nav_active" if key == self.current else "nav"
            opts = theme.button_kwargs(kind)
            button.configure(
                fg_color=opts["fg_color"],
                hover_color=opts["hover_color"],
                text_color=opts["text_color"],
                font=opts["font"],
            )

    def _sync_midi_footer(self) -> None:
        midi = self.app.midi
        if midi.connected:
            state = "conectado"
        else:
            state = "desconectado"
        self.midi_footer.set(f"v{__version__} · MIDI {state}")
