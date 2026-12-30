"""Editor de músicas. Os áudios ficam nas configurações gerais."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from click_guide.core.exporter import export_mp3, export_wav
from click_guide.errors import ClickGuideError, MusicConfigError
from click_guide.legacy import adopt_legacy_audio
from click_guide.models.music import (
    CountIn,
    Music,
    bars_equivalent,
    count_labels,
    default_music,
    parse_music_document,
    pattern_for,
    required_sample_keys,
)
from click_guide.models.time_signature import compassos_disponiveis, descricao_bpm, duracao_passo
from click_guide.paths import data_path
from click_guide.screens import theme
from click_guide.screens.widgets import Card, field_label, make_button, make_entry, make_option, parse_number
from click_guide.storage.repositories import load_music, music_file_name, save_music, save_settings

CLICK_CHOICES = ("Áudio 1", "Áudio 2")
TO_ID = {"Áudio 1": "audio_1", "Áudio 2": "audio_2"}
TO_LABEL = {"audio_1": "Áudio 1", "audio_2": "Áudio 2"}


class MusicEditor(ctk.CTkFrame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, fg_color=theme.BG, corner_radius=0)
        self.app = app
        self.path: Path | None = None
        self.saved_name = ""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        scroll = ctk.CTkScrollableFrame(self, fg_color=theme.BG, corner_radius=0)
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            scroll,
            text="Editor",
            font=theme.font(30, "bold"),
            text_color=theme.TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", pady=(0, theme.PAD_SM))

        self.name = tk.StringVar(value="Nova música")
        self.bpm = tk.StringVar(value="120")
        self.signature = tk.StringVar(value="4/4")
        self.duration = tk.StringVar(value="5")
        self.count_enabled = tk.BooleanVar(value=True)
        self.intro_enabled = tk.BooleanVar(value=True)
        self.bpm_caption = tk.StringVar()
        self.summary = tk.StringVar()
        self.count_summary = tk.StringVar()
        self.pattern_vars: list[tk.StringVar] = []

        music_card = Card(scroll, title="Música")
        music_card.grid(row=1, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        form = music_card.body
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        field_label(form, "Nome").grid(row=0, column=0, columnspan=2, sticky="w")
        make_entry(form, textvariable=self.name).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, theme.PAD_SM))

        field_label(form, "BPM").grid(row=2, column=0, sticky="w", padx=(0, 8))
        field_label(form, "Compasso").grid(row=2, column=1, sticky="w", padx=(8, 0))
        make_entry(form, textvariable=self.bpm).grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=(4, 0))
        make_option(
            form,
            self.signature,
            compassos_disponiveis(),
            command=lambda _value: self._on_signature(),
        ).grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=(4, 0))
        ctk.CTkLabel(
            form,
            textvariable=self.bpm_caption,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
        ).grid(row=4, column=0, sticky="w", padx=(0, 8), pady=(4, theme.PAD_SM))

        field_label(form, "Duração (minutos)").grid(row=5, column=0, sticky="w", padx=(0, 8))
        make_entry(form, textvariable=self.duration).grid(row=6, column=0, sticky="ew", padx=(0, 8), pady=(4, 0))
        ctk.CTkLabel(
            form,
            textvariable=self.summary,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
            justify="left",
            wraplength=860,
        ).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(theme.PAD_SM, 0))

        pattern_card = Card(scroll, title="Click em cada posição do compasso")
        pattern_card.grid(row=2, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        self.pattern_row = ctk.CTkFrame(pattern_card.body, fg_color="transparent")
        self.pattern_row.pack(fill="x")
        ctk.CTkLabel(
            pattern_card.body,
            text="Áudio 1 e Áudio 2 são os arquivos escolhidos em Configurações.",
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
        ).pack(anchor="w", pady=(theme.SPACE, 0))

        count_card = Card(scroll, title="Contagem inicial")
        count_card.grid(row=3, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        ctk.CTkCheckBox(
            count_card.body,
            text="Usar contagem numérica",
            variable=self.count_enabled,
            command=self._refresh_info,
            fg_color=theme.ACCENT,
            hover_color="#45E0CB",
            text_color=theme.TEXT,
            font=theme.font(14),
            border_color=theme.FIELD_BORDER,
        ).pack(anchor="w")
        ctk.CTkCheckBox(
            count_card.body,
            text="Incluir Intro antes da contagem",
            variable=self.intro_enabled,
            command=self._refresh_info,
            fg_color=theme.ACCENT,
            hover_color="#45E0CB",
            text_color=theme.TEXT,
            font=theme.font(14),
            border_color=theme.FIELD_BORDER,
        ).pack(anchor="w", pady=(8, 8))
        ctk.CTkLabel(
            count_card.body,
            textvariable=self.count_summary,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
            justify="left",
            wraplength=860,
        ).pack(anchor="w")

        actions = ctk.CTkFrame(self, fg_color=theme.BG, corner_radius=0)
        actions.grid(row=1, column=0, sticky="ew", pady=(theme.PAD_SM, 0))
        left = ctk.CTkFrame(actions, fg_color="transparent")
        left.pack(side="left")
        make_button(left, "Nova", command=self.new_song, kind="neutral").pack(side="left")
        make_button(left, "Carregar", command=self.load, kind="neutral").pack(side="left", padx=8)
        make_button(left, "Salvar", command=self.save, kind="primary").pack(side="left")

        right = ctk.CTkFrame(actions, fg_color="transparent")
        right.pack(side="right")
        make_button(right, "Ouvir", command=self.preview, kind="neutral").pack(side="left")
        make_button(right, "Parar", command=self.stop, kind="neutral").pack(side="left", padx=8)
        make_button(right, "Exportar WAV", command=lambda: self.export("wav"), kind="neutral").pack(side="left")
        make_button(right, "Exportar MP3", command=lambda: self.export("mp3"), kind="neutral").pack(side="left", padx=(8, 0))

        for variable in (self.bpm, self.duration):
            variable.trace_add("write", lambda *_args: self._refresh_info())
        self._on_signature()

    def _on_signature(self) -> None:
        signature = self.signature.get()
        if signature not in compassos_disponiveis():
            return
        current = [TO_ID.get(item.get(), "audio_2") for item in self.pattern_vars]
        pattern = pattern_for(signature, current)
        for child in self.pattern_row.winfo_children():
            child.destroy()
        self.pattern_vars = []
        for index, click in enumerate(pattern):
            self.pattern_row.grid_columnconfigure(index, weight=1, uniform="pattern")
            cell = ctk.CTkFrame(self.pattern_row, fg_color="transparent")
            cell.grid(row=0, column=index, sticky="ew", padx=4)
            field_label(cell, f"Pos. {index + 1}").pack(anchor="w")
            variable = tk.StringVar(value=TO_LABEL[click])
            make_option(cell, variable, CLICK_CHOICES).pack(fill="x", pady=(4, 0))
            self.pattern_vars.append(variable)
        self._refresh_info()

    def _refresh_info(self) -> None:
        signature = self.signature.get() if self.signature.get() in compassos_disponiveis() else "4/4"
        self.bpm_caption.set(descricao_bpm(signature))
        try:
            music = self.music_from_form()
        except MusicConfigError:
            self.summary.set("Preencha BPM e duração válidos. A duração não inclui a contagem.")
            self.count_summary.set("")
            return
        step = duracao_passo(music.bpm, music.time_signature)
        self.summary.set(
            f"Duração musical de {music.duration_minutes:g} min, sem a contagem. "
            f"Cada posição dura {step:.3f} s. Equivale a cerca de {bars_equivalent(music):.2f} compassos. "
            "O último click entra só se começar antes do fim; o compasso não é completado."
        )
        self.count_summary.set("\n".join(count_labels(music, self.app.settings.count_map_6_8)))

    def music_from_form(self) -> Music:
        try:
            bpm = parse_number(self.bpm.get())
            duration = parse_number(self.duration.get())
        except ValueError as exc:
            raise MusicConfigError("BPM e duração precisam ser números.") from exc
        signature = self.signature.get()
        pattern = tuple(TO_ID.get(item.get(), "") for item in self.pattern_vars)
        music = Music(
            name=self.name.get().strip(),
            bpm=bpm,
            time_signature=signature,
            duration_minutes=duration,
            click_pattern=pattern,
            count_in=CountIn(enabled=self.count_enabled.get(), intro_enabled=self.intro_enabled.get()),
        )
        return parse_music_document(music.to_dict()).music

    def show_music(self, music: Music) -> None:
        self.name.set(music.name)
        self.bpm.set(f"{music.bpm:g}")
        self.signature.set(music.time_signature)
        self.duration.set(f"{music.duration_minutes:g}")
        self.count_enabled.set(music.count_in.enabled)
        self.intro_enabled.set(music.count_in.intro_enabled)
        self.pattern_vars = []
        self._on_signature()
        for variable, click in zip(self.pattern_vars, music.click_pattern):
            variable.set(TO_LABEL.get(click, "Áudio 2"))
        self._refresh_info()

    def new_song(self) -> None:
        self.path = None
        self.show_music(default_music())
        self.app.note("Nova música. Os áudios continuam sendo os das configurações gerais.")

    def save(self) -> None:
        try:
            music = self.music_from_form()
        except MusicConfigError as exc:
            messagebox.showerror("Música", str(exc), parent=self)
            return
        target = self._save_target(music)
        if target is None:
            return
        try:
            save_music(target, music)
        except OSError as exc:
            messagebox.showerror("Música", f"Não foi possível salvar {target.name}.\n{exc}", parent=self)
            return
        self.path = target
        self.saved_name = music.name
        self.app.note(f"Música salva: {target}")

    def _save_target(self, music: Music) -> Path | None:
        """Arquivo de destino a partir do nome da música; None se o usuário cancelar."""
        if self.path is not None:
            if music.name == self.saved_name:
                return self.path
            create_new = messagebox.askyesnocancel(
                "Salvar música",
                f"O nome mudou de “{self.saved_name}” para “{music.name}”.\n\n"
                "Sim: cria uma música nova e mantém a anterior.\n"
                f"Não: atualiza o arquivo atual ({self.path.name}).",
                parent=self,
            )
            if create_new is None:
                return None
            if not create_new:
                return self.path
        target = data_path("musicas") / music_file_name(music.name)
        if target.exists() and not messagebox.askyesno(
            "Salvar música",
            f"Já existe uma música salva em {target.name}. Deseja substituir?",
            parent=self,
        ):
            return None
        return target

    def load(self) -> None:
        target = filedialog.askopenfilename(
            parent=self,
            title="Carregar música",
            filetypes=[("Click Guide", "*.json"), ("JSON", "*.json")],
            initialdir=str(data_path("musicas")),
        )
        if not target:
            return
        try:
            parsed = load_music(target)
        except MusicConfigError as exc:
            messagebox.showerror("Música", str(exc), parent=self)
            return
        notice = adopt_legacy_audio(self.app.settings, parsed.legacy_audio)
        if notice:
            save_settings(self.app.settings)
            self.app.reload_samples()
        # Arquivo do protótipo: salvar cria uma música nova e preserva o original.
        self.path = None if parsed.legacy_audio else Path(target)
        self.saved_name = parsed.music.name
        self.show_music(parsed.music)
        self.app.note(notice or f"Música carregada: {target}")

    def preview(self) -> None:
        try:
            self.app.player.preview(self.music_from_form())
        except ClickGuideError as exc:
            messagebox.showerror("Reprodução", str(exc), parent=self)
            return
        self.app.shell.show("player")

    def stop(self) -> None:
        self.app.player.stop()

    def export(self, kind: str) -> None:
        if self.app.player.state == "playing":
            messagebox.showinfo("Exportação", "Pare a reprodução antes de exportar.", parent=self)
            return
        try:
            music = self.music_from_form()
        except MusicConfigError as exc:
            messagebox.showerror("Música", str(exc), parent=self)
            return
        if not self.app.library.ready.wait(5):
            messagebox.showerror("Áudio", "As amostras ainda estão sendo preparadas.", parent=self)
            return
        bank, errors, max_length = self.app.library.snapshot()
        missing = [key for key in required_sample_keys(music, self.app.settings.count_map_6_8) if key not in bank]
        if missing:
            detail = "\n".join(f"{key}: {errors.get(key, 'não configurado')}" for key in missing)
            messagebox.showerror("Áudio", "Não é possível exportar.\n" + detail, parent=self)
            return
        extension = ".wav" if kind == "wav" else ".mp3"
        target = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=extension,
            filetypes=[(extension[1:].upper(), f"*{extension}")],
            initialfile=f"{music.name}{extension}",
        )
        if not target:
            return
        self.app.note("Exportando em segundo plano…")

        def work() -> None:
            try:
                kwargs = dict(
                    music=music,
                    samples=bank,
                    destination=target,
                    sample_rate=self.app.engine.actual_sample_rate,
                    count_map_6_8=self.app.settings.count_map_6_8,
                    max_sample_frames=max_length,
                )
                if kind == "wav":
                    export_wav(**kwargs)
                else:
                    export_mp3(**kwargs)
            except Exception as exc:
                self.app.root.after(0, lambda: messagebox.showerror("Exportação", str(exc)))
                self.app.root.after(0, lambda: self.app.note("A exportação falhou."))
                return
            self.app.root.after(0, lambda: self.app.note(f"Exportação concluída: {target}"))

        threading.Thread(target=work, name="click-guide-export", daemon=True).start()
