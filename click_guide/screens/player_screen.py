"""Player e playlist usados no evento."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from click_guide.errors import ClickGuideError, PlaylistError
from click_guide.paths import data_path, to_storage_path
from click_guide.screens import theme
from click_guide.screens.widgets import Card, format_clock, make_button
from click_guide.storage.repositories import save_playlist


class PlayerScreen(ctk.CTkFrame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, fg_color=theme.BG, corner_radius=0)
        self.app = app
        self._suspend = False
        self._dragging = False
        self._slider_guard = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)

        self.title = tk.StringVar(value="Nenhuma música")
        self.meta = tk.StringVar(value="Adicione músicas à playlist")
        self.phase = tk.StringVar(value="Parado")
        self.chip_bpm = tk.StringVar(value="— BPM")
        self.chip_meter = tk.StringVar(value="—")
        self.chip_duration = tk.StringVar(value="— min")
        self.clock = tk.StringVar(value="0:00 / 0:00")
        self.elapsed_label = tk.StringVar(value="0:00")
        self.total_label = tk.StringVar(value="0:00")

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        ctk.CTkLabel(
            header,
            textvariable=self.phase,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            textvariable=self.title,
            font=theme.font(30, "bold"),
            text_color=theme.TEXT,
            anchor="w",
        ).pack(anchor="w", pady=(4, 8))
        chips = ctk.CTkFrame(header, fg_color="transparent")
        chips.pack(anchor="w")
        for variable in (self.chip_bpm, self.chip_meter, self.chip_duration):
            chip = ctk.CTkFrame(chips, fg_color=theme.NEUTRAL, corner_radius=theme.RADIUS_CONTROL)
            chip.pack(side="left", padx=(0, 8))
            ctk.CTkLabel(
                chip,
                textvariable=variable,
                font=theme.font(12),
                text_color=theme.TEXT,
            ).pack(padx=12, pady=6)

        progress_card = Card(self)
        progress_card.grid(row=1, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        progress_inner = ctk.CTkFrame(progress_card, fg_color="transparent")
        progress_inner.pack(fill="x", padx=theme.PAD_MD, pady=theme.PAD_MD)
        self.progress = ctk.CTkProgressBar(progress_inner, **theme.progress_kwargs())
        self.progress.set(0)
        self.progress.pack(fill="x")
        times = ctk.CTkFrame(progress_inner, fg_color="transparent")
        times.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(
            times,
            textvariable=self.elapsed_label,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
        ).pack(side="left")
        ctk.CTkLabel(
            times,
            textvariable=self.total_label,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
        ).pack(side="right")

        transport = ctk.CTkFrame(self, fg_color="transparent")
        transport.grid(row=2, column=0, sticky="ew", pady=(0, theme.SPACE))
        transport.grid_columnconfigure(0, weight=1)
        transport.grid_columnconfigure(1, weight=2)
        transport.grid_columnconfigure(2, weight=1)
        transport.grid_columnconfigure(3, weight=1)
        make_button(transport, "Anterior", command=self.previous, kind="neutral", height=theme.TRANSPORT_HEIGHT).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        make_button(transport, "PLAY", command=self.play, kind="play", height=theme.TRANSPORT_HEIGHT).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        make_button(transport, "STOP", command=self.stop, kind="stop", height=theme.TRANSPORT_HEIGHT).grid(
            row=0, column=2, sticky="ew", padx=8
        )
        make_button(transport, "Próxima", command=self.next_song, kind="neutral", height=theme.TRANSPORT_HEIGHT).grid(
            row=0, column=3, sticky="ew", padx=(8, 0)
        )

        make_button(
            self,
            "Play sem intro",
            command=self.play_without_intro,
            kind="play_alt",
            height=theme.BUTTON_HEIGHT,
        ).grid(row=3, column=0, sticky="ew", pady=(0, theme.PAD_SM))

        volume_row = ctk.CTkFrame(self, fg_color="transparent")
        volume_row.grid(row=4, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        volume_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(volume_row, text="Volume", font=theme.font(14), text_color=theme.TEXT).grid(
            row=0, column=0, padx=(0, 12)
        )
        self.volume = tk.DoubleVar(value=app.player.volume * 100)
        self.scale = ctk.CTkSlider(
            volume_row,
            from_=0,
            to=100,
            variable=self.volume,
            command=self._on_volume,
            **theme.slider_kwargs(),
        )
        self.scale.grid(row=0, column=1, sticky="ew")
        self.scale.bind("<ButtonPress-1>", lambda _event: setattr(self, "_dragging", True))
        self.scale.bind("<ButtonRelease-1>", self._volume_released)
        self.volume_label = tk.StringVar(value=f"{int(round(app.player.volume * 100))}%")
        ctk.CTkLabel(
            volume_row,
            textvariable=self.volume_label,
            font=theme.font(14),
            text_color=theme.TEXT,
            width=48,
        ).grid(row=0, column=2, padx=(12, 0))

        playlist_card = Card(self, title="Playlist")
        playlist_card.grid(row=5, column=0, sticky="nsew")
        playlist_card.grid_columnconfigure(0, weight=1)
        playlist_card.grid_rowconfigure(0, weight=1)
        body = playlist_card.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        list_wrap = ctk.CTkFrame(body, fg_color=theme.FIELD, corner_radius=theme.RADIUS_CONTROL, border_width=1, border_color=theme.FIELD_BORDER)
        list_wrap.grid(row=0, column=0, sticky="nsew", padx=(0, theme.PAD_SM))
        list_wrap.grid_columnconfigure(0, weight=1)
        list_wrap.grid_rowconfigure(0, weight=1)

        self.list = tk.Listbox(
            list_wrap,
            activestyle="none",
            bg=theme.FIELD,
            fg=theme.TEXT,
            selectbackground=theme.SELECTED,
            selectforeground=theme.TEXT,
            highlightthickness=1,
            highlightcolor=theme.ACCENT,
            highlightbackground=theme.FIELD_BORDER,
            relief="flat",
            bd=0,
            font=theme.tk_font(14),
            exportselection=False,
        )
        self.list.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        self.list.bind("<<ListboxSelect>>", self._on_select)
        scroll = ctk.CTkScrollbar(list_wrap, command=self.list.yview)
        scroll.grid(row=0, column=1, sticky="ns", pady=4, padx=(0, 4))
        self.list.configure(yscrollcommand=scroll.set)

        buttons = ctk.CTkFrame(body, fg_color="transparent", width=140)
        buttons.grid(row=0, column=1, sticky="ns")
        for index, (label, command, kind) in enumerate(
            (
                ("+ Adicionar", self.add_songs, "primary"),
                ("Remover", self.remove_song, "neutral"),
                ("↑ Subir", lambda: self.move(-1), "neutral"),
                ("↓ Descer", lambda: self.move(1), "neutral"),
                ("Salvar", self.save, "neutral"),
                ("Carregar", self.load, "neutral"),
            )
        ):
            make_button(buttons, label, command=command, kind=kind).pack(fill="x", pady=(0 if index == 0 else 6, 0))

        ctk.CTkLabel(
            self,
            text="PLAY inclui intro e contagem. PLAY SEM INTRO toca só o click. Espaço = play/stop. Setas trocam a música.",
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
            justify="left",
            wraplength=900,
        ).grid(row=6, column=0, sticky="ew", pady=(theme.SPACE, 0))

        self.refresh_list()

    def on_show(self) -> None:
        self.refresh_list()
        self.poll()

    def poll(self) -> None:
        player = self.app.player
        music = player.current_music
        phase = player.phase()
        labels = {"stopped": "Parado", "count_in": "Contagem", "playing": "Tocando"}
        prefix = "Pré-escuta · " if player.previewing and phase != "stopped" else ""
        self.phase.set(prefix + labels.get(phase, "Parado"))
        self.title.set(player.current_name or "Nenhuma música")
        if music is not None:
            self.meta.set(f"{music.bpm:g} BPM   ·   {music.time_signature}   ·   {music.duration_minutes:g} min")
            self.chip_bpm.set(f"{music.bpm:g} BPM")
            self.chip_meter.set(music.time_signature)
            self.chip_duration.set(f"{music.duration_minutes:g} min")
            total = music.duration_minutes * 60.0
            elapsed = player.progress() * total
        else:
            self.meta.set(self.app.playlist.name)
            self.chip_bpm.set("— BPM")
            self.chip_meter.set("—")
            self.chip_duration.set("— min")
            total = 0
            elapsed = 0
        if phase == "count_in":
            elapsed = 0
        progress = 0 if phase != "playing" else player.progress()
        self.progress.set(progress)
        elapsed_text = format_clock(elapsed)
        total_text = format_clock(total)
        self.elapsed_label.set(elapsed_text)
        self.total_label.set(total_text)
        self.clock.set(f"{elapsed_text} / {total_text}")
        if not self._dragging:
            target = player.volume * 100
            if abs(float(self.volume.get()) - target) >= 0.8:
                self._slider_guard = True
                self.volume.set(target)
                self._slider_guard = False
        self.volume_label.set(f"{int(round(player.volume * 100))}%")
        self._mark_selection()

    def refresh_list(self) -> None:
        self._suspend = True
        self.list.delete(0, "end")
        for index, entry in enumerate(self.app.playlist.entries):
            if entry.music is None:
                label = f"{index + 1} · Ausente — {entry.stored_path}"
            else:
                music = entry.music
                label = f"{index + 1} · {music.name} · {music.bpm:g} BPM · {music.time_signature}"
            self.list.insert("end", label)
            if entry.error:
                self.list.itemconfig("end", fg=theme.ERROR)
            else:
                # BPM/compasso visualmente secundários: Listbox não estiliza por trecho;
                # usamos cor principal e seleção com borda accent.
                self.list.itemconfig("end", fg=theme.TEXT)
        self._mark_selection()
        self._suspend = False

    def _mark_selection(self) -> None:
        index = self.app.playlist.index
        if index < 0 or index >= self.list.size():
            return
        if self.list.curselection() != (index,):
            self._suspend = True
            self.list.selection_clear(0, "end")
            self.list.selection_set(index)
            self.list.activate(index)
            self.list.see(index)
            self._suspend = False
        self.list.configure(selectbackground=theme.SELECTED, highlightcolor=theme.ACCENT)

    def _on_select(self, _event) -> None:
        if self._suspend:
            return
        selection = self.list.curselection()
        if not selection:
            return
        self.app.player.select(int(selection[0]))
        self.poll()

    def play(self) -> None:
        self._guard(self.app.player.play)

    def play_without_intro(self) -> None:
        self._guard(self.app.player.play_without_intro)

    def stop(self) -> None:
        self.app.player.stop()
        self.poll()

    def next_song(self) -> None:
        self.app.player.next_song()
        self.refresh_list()

    def previous(self) -> None:
        self.app.player.previous_song()
        self.refresh_list()

    def add_songs(self) -> None:
        paths = filedialog.askopenfilenames(
            parent=self,
            title="Adicionar músicas",
            filetypes=[("Click Guide", "*.json")],
            initialdir=str(data_path("musicas")),
        )
        if not paths:
            return
        notes = self.app.playlist.add_files(list(paths))
        self.refresh_list()
        self.app.player._remember_current()
        if notes:
            messagebox.showwarning("Playlist", "Algumas músicas não puderam ser lidas:\n" + "\n".join(notes), parent=self)
        self.app.note(f"{len(paths)} arquivo(s) adicionado(s) à playlist.")

    def remove_song(self) -> None:
        selection = list(self.list.curselection())
        if not selection:
            return
        self.app.player.stop()
        self.app.playlist.remove(selection)
        self.app.player._remember_current()
        self.refresh_list()

    def move(self, delta: int) -> None:
        selection = self.list.curselection()
        if not selection:
            return
        self.app.playlist.move(int(selection[0]), delta)
        self.refresh_list()

    def save(self) -> None:
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Salvar playlist",
            defaultextension=".json",
            filetypes=[("Playlist", "*.json")],
            initialdir=str(data_path("playlists")),
            initialfile="playlist.json",
        )
        if not target:
            return
        name = self.app.playlist.name or "Playlist"
        asked = name
        playlist = self.app.playlist.to_playlist()
        playlist.name = asked
        save_playlist(target, playlist)
        self.app.playlist.path = Path(target)
        self.app.settings.last_playlist = to_storage_path(target)
        self.app.save_settings()
        self.app.note(f"Playlist salva: {target}")

    def load(self) -> None:
        target = filedialog.askopenfilename(
            parent=self,
            title="Carregar playlist",
            filetypes=[("Playlist", "*.json")],
            initialdir=str(data_path("playlists")),
        )
        if not target:
            return
        self._load_path(target)

    def _load_path(self, target: str) -> None:
        try:
            notes = self.app.playlist.load_file(target)
        except PlaylistError as exc:
            messagebox.showerror("Playlist", str(exc), parent=self)
            return
        self.app.player.stop()
        self.app.player._remember_current()
        self.app.settings.last_playlist = to_storage_path(target)
        self.app.save_settings()
        self.refresh_list()
        if notes:
            messagebox.showwarning(
                "Playlist",
                "A playlist abriu, mas estas músicas precisam de atenção:\n" + "\n".join(notes),
                parent=self,
            )
        self.app.note(f"Playlist carregada: {self.app.playlist.name}")

    def _on_volume(self, value) -> None:
        if self._slider_guard:
            return
        try:
            number = float(value)
        except ValueError:
            return
        self.app.player.set_volume(number / 100.0, source="ui")
        self.volume_label.set(f"{int(round(number))}%")

    def _volume_released(self, _event) -> None:
        self._dragging = False
        self.app.settings.volume = self.app.player.volume
        self.app.save_settings()

    def _guard(self, action) -> None:
        try:
            action()
        except ClickGuideError as exc:
            messagebox.showerror("Reprodução", str(exc), parent=self)
        self.poll()
