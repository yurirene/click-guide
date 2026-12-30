"""Configurações compartilhadas: amostras, dispositivo e MIDI."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from click_guide.constants import (
    COUNT_TOKENS,
    MAX_BUFFER_MS,
    MIDI_FUNCTIONS,
    MIN_BUFFER_MS,
    SAMPLE_SLOTS,
)
from click_guide.core.devices import list_output_devices
from click_guide.core.diagnostics import memory_rss_mb, thread_report
from click_guide.errors import ClickGuideError, MidiError
from click_guide.models.settings import midi_device_key
from click_guide.paths import data_path, to_storage_path
from click_guide.screens import theme
from click_guide.screens.widgets import Card, field_label, make_button, make_entry, make_option


class SettingsScreen(ctk.CTkFrame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, fg_color=theme.BG, corner_radius=0)
        self.app = app
        self.file_vars = {}
        self.map_vars = []
        self._learn_target = tk.StringVar(value="volume")
        self._optional_open = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        scroll = ctk.CTkScrollableFrame(self, fg_color=theme.BG, corner_radius=0)
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            scroll,
            text="Configurações",
            font=theme.font(30, "bold"),
            text_color=theme.TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", pady=(0, theme.PAD_SM))

        files = Card(scroll, title="Arquivos de áudio")
        files.grid(row=1, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        ctk.CTkLabel(
            files.body,
            text="Estes arquivos valem para todas as músicas. Prefira WAV na apresentação.",
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
            wraplength=860,
            justify="left",
        ).pack(anchor="w", pady=(0, theme.SPACE))

        required_slots = [slot for slot in SAMPLE_SLOTS if slot[2]]
        optional_slots = [slot for slot in SAMPLE_SLOTS if not slot[2]]
        for key, label, _required in required_slots:
            self.file_vars[key] = tk.StringVar(value=app.settings.audio_files.get(key, ""))
            self._file_row(files.body, key, label, self.file_vars[key])

        self._optional_toggle = make_button(
            files.body,
            "▸ Contagem 5 e 6 (opcionais)",
            command=self._toggle_optional,
            kind="neutral",
            height=32,
        )
        self._optional_toggle.pack(fill="x", pady=(theme.SPACE, 0))
        self._optional_frame = ctk.CTkFrame(files.body, fg_color="transparent")
        for key, label, _required in optional_slots:
            self.file_vars[key] = tk.StringVar(value=app.settings.audio_files.get(key, ""))
            self._file_row(self._optional_frame, key, label.replace(" (opcional)", ""), self.file_vars[key])

        mapping = Card(scroll, title="Contagem do 6/8")
        mapping.grid(row=2, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        ctk.CTkLabel(
            mapping.body,
            text=(
                "Há seis clicks por compasso e, por padrão, só os arquivos 1 a 4 são obrigatórios. "
                "O padrão 1, 2, 3, 4, 2, 3 reutiliza 2 e 3 nas posições 5 e 6. "
                "Os arquivos 5 e 6 são opcionais."
            ),
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            wraplength=860,
            justify="left",
            anchor="w",
        ).pack(anchor="w", pady=(0, theme.SPACE))
        row = ctk.CTkFrame(mapping.body, fg_color="transparent")
        row.pack(fill="x")
        current = list(app.settings.count_map_6_8)
        for index in range(6):
            row.grid_columnconfigure(index, weight=1, uniform="countmap")
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.grid(row=0, column=index, sticky="ew", padx=4)
            field_label(cell, f"Posição {index + 1}").pack(anchor="w")
            variable = tk.StringVar(value=current[index] if index < len(current) else "1")
            make_option(cell, variable, COUNT_TOKENS).pack(fill="x", pady=(4, 0))
            self.map_vars.append(variable)

        device = Card(scroll, title="Dispositivo de áudio")
        device.grid(row=3, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        self.device = tk.StringVar(value="Padrão do sistema")
        self.rate = tk.StringVar(value=str(app.settings.device.sample_rate))
        self.block = tk.StringVar(value=str(app.settings.device.blocksize))
        self.buffer_ms = tk.StringVar(value=str(app.settings.device.buffer_ms))
        field_label(device.body, "Dispositivo").pack(anchor="w")
        self.device_box = make_option(device.body, self.device, ["Padrão do sistema"])
        self.device_box.pack(fill="x", pady=(4, theme.PAD_SM))
        choices = ctk.CTkFrame(device.body, fg_color="transparent")
        choices.pack(fill="x")
        choices.grid_columnconfigure(0, weight=1)
        choices.grid_columnconfigure(1, weight=1)
        choices.grid_columnconfigure(2, weight=1)
        rate_cell = ctk.CTkFrame(choices, fg_color="transparent")
        rate_cell.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        field_label(rate_cell, "Taxa").pack(anchor="w")
        make_option(rate_cell, self.rate, ("44100", "48000", "96000")).pack(fill="x", pady=(4, 0))
        block_cell = ctk.CTkFrame(choices, fg_color="transparent")
        block_cell.grid(row=0, column=1, sticky="ew", padx=8)
        field_label(block_cell, "Bloco").pack(anchor="w")
        make_option(block_cell, self.block, ("256", "512", "1024", "2048")).pack(fill="x", pady=(4, 0))
        buffer_cell = ctk.CTkFrame(choices, fg_color="transparent")
        buffer_cell.grid(row=0, column=2, sticky="ew", padx=(8, 0))
        field_label(buffer_cell, "Buffer (ms)").pack(anchor="w")
        make_entry(buffer_cell, textvariable=self.buffer_ms).pack(fill="x", pady=(4, 0))
        buttons = ctk.CTkFrame(device.body, fg_color="transparent")
        buttons.pack(fill="x", pady=(theme.PAD_SM, 0))
        make_button(buttons, "Atualizar dispositivos", command=self.refresh_devices, kind="neutral").pack(side="left")
        make_button(buttons, "Testar saída", command=self.test_output, kind="neutral").pack(side="left", padx=8)
        make_button(buttons, "Reconectar", command=self.reconnect, kind="neutral").pack(side="left")
        make_button(buttons, "Aplicar áudio", command=self.apply_audio, kind="primary").pack(side="left", padx=8)

        midi = Card(scroll, title="MIDI")
        midi.grid(row=4, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        ctk.CTkLabel(
            midi.body,
            text="Cada aparelho tem o próprio mapeamento. Ao escolher a porta, ele conecta e o mapeamento salvo volta. "
            "Para criar ou trocar um comando, use Aprender e mova o fader ou o botão.",
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            wraplength=860,
            justify="left",
            anchor="w",
        ).pack(anchor="w", pady=(0, theme.SPACE))
        port_row = ctk.CTkFrame(midi.body, fg_color="transparent")
        port_row.pack(fill="x")
        self.port = tk.StringVar(value=app.settings.midi_port or "")
        self.port_box = make_option(
            port_row,
            self.port,
            [app.settings.midi_port or "—"],
            command=lambda _value: self.connect_midi(),
        )
        self.port_box.pack(side="left", fill="x", expand=True)
        make_button(port_row, "Portas", command=self.refresh_ports, kind="neutral").pack(side="left", padx=8)
        make_button(port_row, "Conectar", command=self.connect_midi, kind="neutral").pack(side="left")
        make_button(port_row, "Desconectar", command=self.disconnect_midi, kind="neutral").pack(side="left", padx=8)

        learn = ctk.CTkFrame(midi.body, fg_color="transparent")
        learn.pack(fill="x", pady=(theme.PAD_SM, 0))
        function_keys = [key for key, _label in MIDI_FUNCTIONS]
        make_option(learn, self._learn_target, function_keys).pack(side="left")
        make_button(learn, "Aprender MIDI", command=self.learn, kind="neutral").pack(side="left", padx=8)
        make_button(learn, "Limpar função", command=self.clear_mapping, kind="neutral").pack(side="left")
        make_button(learn, "Salvar MIDI", command=self.save_midi, kind="primary").pack(side="left", padx=8)

        self.midi_status = tk.StringVar(value=app.midi.status)
        ctk.CTkLabel(
            midi.body,
            textvariable=self.midi_status,
            font=theme.font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
            wraplength=860,
        ).pack(anchor="w", pady=(theme.SPACE, 0))

        self.mapping_device = tk.StringVar()
        ctk.CTkLabel(
            midi.body,
            textvariable=self.mapping_device,
            font=theme.font(13, "bold"),
            text_color=theme.TEXT,
            anchor="w",
        ).pack(anchor="w", pady=(theme.SPACE, 0))
        self.mapping_text = tk.StringVar()
        self.mapping_rows = ctk.CTkFrame(midi.body, fg_color="transparent")
        self.mapping_rows.pack(fill="x", pady=(theme.SPACE, 0))
        self._mapping_labels: list[tuple[ctk.CTkLabel, ctk.CTkLabel]] = []
        for _key, label in MIDI_FUNCTIONS:
            line = ctk.CTkFrame(self.mapping_rows, fg_color="transparent")
            line.pack(fill="x", pady=2)
            name_lbl = ctk.CTkLabel(line, text=f"{label}:", font=theme.font(13), text_color=theme.TEXT_SECONDARY, anchor="w")
            name_lbl.pack(side="left")
            value_lbl = ctk.CTkLabel(line, text="não mapeado", font=theme.font(13, "bold"), text_color=theme.ACCENT, anchor="w")
            value_lbl.pack(side="left", padx=(8, 0))
            self._mapping_labels.append((name_lbl, value_lbl))

        self.events = ctk.CTkTextbox(
            midi.body,
            height=120,
            fg_color=theme.FIELD,
            border_color=theme.FIELD_BORDER,
            border_width=1,
            text_color=theme.TEXT_SECONDARY,
            font=theme.font(12),
            corner_radius=theme.RADIUS_CONTROL,
        )
        self.events.pack(fill="x", pady=(theme.SPACE, 0))
        self.events.configure(state="disabled")

        diag = Card(scroll, title="Diagnóstico")
        diag.grid(row=5, column=0, sticky="ew", pady=(0, theme.PAD_SM))
        self.diagnostics = ctk.CTkTextbox(
            diag.body,
            height=180,
            fg_color=theme.FIELD,
            border_color=theme.FIELD_BORDER,
            border_width=1,
            text_color=theme.TEXT_SECONDARY,
            font=ctk.CTkFont(family="monospace", size=12),
            corner_radius=theme.RADIUS_CONTROL,
        )
        self.diagnostics.pack(fill="x")
        self.diagnostics.configure(state="disabled")

        self.refresh_devices()
        self.refresh_ports()
        self._show_mappings()

    def _toggle_optional(self) -> None:
        self._optional_open = not self._optional_open
        if self._optional_open:
            self._optional_frame.pack(fill="x", pady=(theme.SPACE, 0))
            self._optional_toggle.configure(text="▾ Contagem 5 e 6 (opcionais)")
        else:
            self._optional_frame.pack_forget()
            self._optional_toggle.configure(text="▸ Contagem 5 e 6 (opcionais)")

    def on_show(self) -> None:
        self.refresh_devices()
        self.refresh_ports()
        self.poll()

    def poll(self) -> None:
        self.midi_status.set(self.app.midi.status)
        self._show_mappings()
        self._set_text(self.events, "\n".join(self.app.midi.recent_lines()))
        self._set_text(self.diagnostics, self._diagnostics())

    def _file_row(self, parent, key: str, label: str, variable: tk.StringVar) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        row.grid_columnconfigure(1, weight=1)
        field_label(row, label).grid(row=0, column=0, sticky="w", padx=(0, 12))
        make_entry(row, textvariable=variable).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        make_button(row, "Selecionar", command=lambda name=key: self.choose_file(name), kind="neutral", width=110).grid(
            row=0, column=2, padx=(0, 8)
        )
        make_button(row, "▶", command=lambda name=key: self.test_file(name), kind="neutral", width=44).grid(row=0, column=3)

    def choose_file(self, key: str) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Selecionar áudio",
            filetypes=[("Áudio", "*.wav *.flac *.ogg *.aiff *.aif *.mp3"), ("Todos", "*.*")],
            initialdir=str(data_path("audios")),
        )
        if not path:
            return
        stored = to_storage_path(path)
        self.file_vars[key].set(stored)
        self.app.settings.audio_files[key] = stored
        self.app.save_settings()
        self.app.reload_samples()
        self.app.note(f"Arquivo de {key} atualizado.")

    def test_file(self, key: str) -> None:
        self._remember_audio_files()
        if self.app.player.state == "playing":
            if not messagebox.askyesno("Teste", "O teste interrompe a música atual. Continuar?", parent=self):
                return
        if not self.app.library.ready.wait(5):
            messagebox.showerror("Áudio", "As amostras ainda estão sendo preparadas.", parent=self)
            return
        bank, errors, _max_length = self.app.library.snapshot()
        audio = bank.get(key)
        if audio is None:
            messagebox.showerror("Áudio", errors.get(key, "Esse áudio não está carregado."), parent=self)
            return
        try:
            self.app.player.play_array(audio, f"Teste · {key}")
        except ClickGuideError as exc:
            messagebox.showerror("Áudio", str(exc), parent=self)

    def apply_audio(self) -> None:
        self._remember_audio_files()
        try:
            buffer_ms = int(self.buffer_ms.get())
        except ValueError:
            messagebox.showerror("Áudio", "O buffer precisa ser um número inteiro, em milissegundos.", parent=self)
            return
        if not MIN_BUFFER_MS <= buffer_ms <= MAX_BUFFER_MS:
            messagebox.showerror("Áudio", f"Use um buffer entre {MIN_BUFFER_MS} e {MAX_BUFFER_MS} ms.", parent=self)
            return
        device_name = self.device.get()
        self.app.settings.device.name = None if device_name in ("", "Padrão do sistema") else device_name
        self.app.settings.device.sample_rate = int(self.rate.get())
        self.app.settings.device.blocksize = int(self.block.get())
        self.app.settings.device.buffer_ms = buffer_ms
        self.app.settings.count_map_6_8 = tuple(item.get() for item in self.map_vars)
        self.app.save_settings()
        try:
            rate = self.app.apply_audio(show_dialog=True)
        except ClickGuideError as exc:
            messagebox.showerror("Áudio", str(exc), parent=self)
            return
        self.app.note(f"Áudio aplicado em {rate} Hz, bloco {self.app.engine.blocksize}, buffer {self.app.engine.buffer_ms} ms.")

    def reconnect(self) -> None:
        self.apply_audio()

    def test_output(self) -> None:
        import numpy as np

        if self.app.player.state == "playing":
            if not messagebox.askyesno("Teste", "O teste interrompe a música atual. Continuar?", parent=self):
                return
        rate = self.app.engine.actual_sample_rate
        frames = int(rate * 0.25)
        time = np.arange(frames, dtype=np.float32)
        tone = (0.2 * np.sin(2 * np.pi * 880 * time / rate)).astype(np.float32)
        fade = max(1, int(rate * 0.008))
        envelope = np.ones(frames, dtype=np.float32)
        envelope[:fade] = np.linspace(0, 1, fade, dtype=np.float32)
        envelope[-fade:] = np.linspace(1, 0, fade, dtype=np.float32)
        stereo = np.column_stack((tone * envelope, tone * envelope))
        try:
            self.app.player.play_array(stereo, "Teste de saída")
        except ClickGuideError as exc:
            messagebox.showerror("Áudio", str(exc), parent=self)

    def refresh_devices(self) -> None:
        devices = list_output_devices()
        names = [device.name for device in devices] or ["Padrão do sistema"]
        self.device_box.configure(values=names)
        wanted = self.app.settings.device.name or "Padrão do sistema"
        if wanted not in names:
            wanted = names[0]
        self.device.set(wanted)
        self.device_box.set(wanted)

    def refresh_ports(self) -> None:
        ports = self.app.midi.list_ports() or ["—"]
        self.port_box.configure(values=ports)
        if self.app.midi.port_name:
            self.port.set(self.app.midi.port_name)
            self.port_box.set(self.app.midi.port_name)
        elif self.port.get() not in ports:
            self.port.set(ports[0])
            self.port_box.set(ports[0])

    def connect_midi(self) -> None:
        name = self.port.get().strip()
        if not name or name == "—":
            messagebox.showinfo("MIDI", "Escolha uma porta de entrada.", parent=self)
            return
        try:
            restored = self.app.connect_midi(name)
        except MidiError as exc:
            messagebox.showerror("MIDI", str(exc), parent=self)
            return
        finally:
            self._show_mappings()
        if restored:
            self.app.note(f"MIDI conectado: {name}. Mapeamento restaurado ({restored} funções).")
        else:
            self.app.note(f"MIDI conectado: {name}. Ainda sem mapeamento: use Aprender MIDI.")

    def disconnect_midi(self) -> None:
        self.app.midi.disconnect()
        self.app.note("MIDI desconectado. O áudio continua independente.")

    def learn(self) -> None:
        if not self.app.midi.connected:
            messagebox.showinfo("MIDI", "Conecte o controlador antes de aprender.", parent=self)
            return
        function = self._learn_target.get()
        self.app.midi.start_learn(function)
        self.app.note(f"Mova o controle que deve acionar {function}.")

    def clear_mapping(self) -> None:
        function = self._learn_target.get()
        self.app.midi.clear_mapping(function)
        self.app.save_midi_mappings()
        self._show_mappings()

    def save_midi(self) -> None:
        port = self.app.settings.midi_port
        if not port:
            messagebox.showinfo("MIDI", "Conecte um controlador antes de salvar.", parent=self)
            return
        self.app.save_midi_mappings()
        self.app.note(f"Mapeamento MIDI salvo para {midi_device_key(port)}.")

    def _remember_audio_files(self) -> None:
        for key, variable in self.file_vars.items():
            self.app.settings.audio_files[key] = variable.get().strip()
        self.app.settings.count_map_6_8 = tuple(item.get() for item in self.map_vars)

    def _show_mappings(self) -> None:
        port = self.app.settings.midi_port
        self.mapping_device.set(f"Mapeamento de {midi_device_key(port)}" if port else "Nenhum aparelho escolhido")
        current = self.app.midi.mappings()
        lines = []
        for index, (key, label) in enumerate(MIDI_FUNCTIONS):
            spec = current.get(key)
            if not spec:
                value = "não mapeado"
                lines.append(f"{label}: não mapeado")
            else:
                kind = "nota" if spec["type"] == "note_on" else "CC"
                value = f"{kind} canal {spec['channel'] + 1}, número {spec['number']}"
                lines.append(f"{label}: {value}")
            if index < len(self._mapping_labels):
                self._mapping_labels[index][1].configure(text=value)
        self.mapping_text.set("\n".join(lines))

    def _diagnostics(self) -> str:
        stats = self.app.engine.stats()
        memory = memory_rss_mb()
        cpu = self.app.cpu.percent()
        ratio = (stats.max_mix_seconds / stats.block_seconds) if stats.block_seconds else 0
        return "\n".join([
            f"Dispositivo: {stats.device_name}",
            f"Stream: {'aberto' if stats.stream_open else 'fechado'} · morte inesperada: {'sim' if stats.stream_died else 'não'}",
            f"Taxa: {stats.sample_rate} Hz · bloco: {stats.blocksize} · canais: {stats.output_channels}",
            f"Buffer: {stats.buffer_ms} ms · capacidade: {stats.buffer_frames} amostras · cheio agora: {stats.buffered_frames}",
            f"Underruns: {stats.underruns} · alertas PortAudio: {stats.xruns} · erros no callback: {stats.callback_errors}",
            f"Vozes descartadas: {stats.dropped_voices} · maior mistura: {stats.max_mix_seconds * 1000:.2f} ms ({ratio:.2f} do bloco)",
            f"MIDI: {'conectado em ' + (self.app.midi.port_name or '') if self.app.midi.connected else 'desconectado'}",
            f"Memória RSS: {memory:.1f} MB" if memory is not None else "Memória RSS: indisponível",
            f"CPU aproximada: {cpu:.1f}%" if cpu is not None else "CPU aproximada: indisponível",
            f"Threads: {thread_report()}",
            f"Último erro: {stats.last_error or 'nenhum'}",
            "Python e o sistema não garantem áudio hard real-time. O buffer existe para absorver essas pausas.",
        ])

    @staticmethod
    def _set_text(widget, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")
