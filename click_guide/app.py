"""Janela única do Click Guide."""

from __future__ import annotations

import logging
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from click_guide import __version__
from click_guide.core.audio_engine import AudioEngine
from click_guide.core.audio_scheduler import build_timeline
from click_guide.core.block_source import iterate_blocks
from click_guide.core.devices import resolve_device
from click_guide.core.diagnostics import CpuSampler
from click_guide.core.midi_controller import MidiController
from click_guide.core.player import Player
from click_guide.core.playlist_manager import PlaylistManager
from click_guide.core.samples import SampleLibrary
from click_guide.errors import AudioEngineError, MidiError, PlayerError, PlaylistError
from click_guide.logsetup import setup_logging, shutdown_logging
from click_guide.models.music import default_music
from click_guide.models.settings import SettingsError
from click_guide.paths import data_path, ensure_runtime_dirs, resolve_stored_path
from click_guide.screens import theme
from click_guide.screens.shell import Shell
from click_guide.screens.stage import StageBar
from click_guide.screens.theme import apply_theme
from click_guide.storage.repositories import load_settings, save_settings

logger = logging.getLogger(__name__)


class ClickGuideApp:
    def __init__(self, root: tk.Tk, open_audio: bool = True) -> None:
        self.root = root
        self.status = tk.StringVar(value="Pronto.")
        self.settings = _load_settings_safely()
        self.engine = AudioEngine()
        self.engine.set_volume(self.settings.volume)
        self.library = SampleLibrary()
        self.playlist = PlaylistManager()
        self.player = Player(self.engine, self.library, self.playlist, lambda: self.settings)
        self.player.volume = self.settings.volume
        self.player.on_volume = self._on_volume
        self.midi = MidiController(self._midi_command)
        self.midi.set_mappings(self.settings.mappings_for(self.settings.midi_port))
        self.midi.note_volume(self.settings.volume)
        self.cpu = CpuSampler()
        self._notes: queue.Queue = queue.Queue()
        self._load_lock = threading.Lock()
        self._loading = False
        self._reload_requested = False
        self._closed = False
        self._seen_underruns = 0
        self._underrun_log = 0.0
        self._reported_stream_death = False
        self._poll_tick = 0

        root.title("Click Guide")
        root.geometry(theme.DEFAULT_GEOMETRY)
        root.minsize(theme.MIN_WIDTH, theme.MIN_HEIGHT)
        apply_theme(root)
        self.shell = Shell(root, self)
        self.shell.pack(fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", self.shutdown)
        self.stage: StageBar | None = None
        self.stage_active = False
        self._was_zoomed = False
        self.bind_shortcuts(root)
        logger.info("Interface pronta. Click Guide %s", __version__)
        if open_audio:
            root.after(80, self._startup_audio)
        else:
            self.reload_samples()
        root.after(100, self._poll)

    def bind_shortcuts(self, window) -> None:
        window.bind("<space>", self._space)
        window.bind("<Left>", self._left)
        window.bind("<Right>", self._right)
        window.bind("<F11>", lambda _event: self.toggle_stage())

    def toggle_stage(self) -> None:
        if self.stage_active:
            self.leave_stage()
        else:
            self.enter_stage()

    def enter_stage(self) -> None:
        """Troca a janela pela barra compacta. A reprodução não é interrompida."""
        if self.stage_active:
            return
        if self.stage is None:
            self.stage = StageBar(self)
        self.stage_active = True
        self._was_zoomed = self.root.state() == "zoomed"
        self.stage.open()
        self.root.withdraw()

    def leave_stage(self) -> None:
        if not self.stage_active:
            return
        self.stage_active = False
        self.stage.withdraw()
        self.root.deiconify()
        if self._was_zoomed:
            self.root.state("zoomed")
        self.root.lift()
        self.root.focus_force()
        self.shell.poll()

    def note(self, text: str, dialog: bool = False) -> None:
        self._notes.put((text, dialog))

    def save_settings(self) -> None:
        try:
            save_settings(self.settings)
        except OSError as exc:
            logger.error("Não foi possível salvar as configurações: %s", exc)
            self.note("Não foi possível gravar as configurações.")

    def connect_midi(self, port: str) -> int:
        """Conecta o aparelho e restaura o mapeamento dele. Devolve quantas funções há salvas."""
        self.midi.disconnect()
        self._store_learned_midi()
        mappings = self.settings.mappings_for(port)
        self.settings.midi_port = port
        self.midi.set_mappings(mappings)
        self.midi.connect(port)
        self.save_settings()
        return len(mappings)

    def save_midi_mappings(self) -> None:
        self.settings.set_mappings_for(self.settings.midi_port, self.midi.mappings())
        self.save_settings()

    def _store_learned_midi(self) -> None:
        if self.midi.take_learned():
            self.save_midi_mappings()

    def reload_samples(self) -> None:
        with self._load_lock:
            self._reload_requested = True
            if self._loading:
                return
            self._loading = True
            self.library.ready.clear()
        threading.Thread(target=self._load_worker, name="click-guide-samples", daemon=True).start()

    def apply_audio(self, show_dialog: bool = True) -> int:
        self.player.stop()
        device = self.settings.device
        index, name, found = resolve_device(device.name)
        if device.name and not found:
            message = (
                f"O dispositivo '{device.name}' não está disponível. "
                "A saída padrão do sistema será usada."
            )
            logger.warning(message)
            self.note(message, dialog=show_dialog)
            index = None
        try:
            rate = self.engine.open_output(
                index,
                name,
                device.sample_rate,
                device.blocksize,
                device.buffer_ms,
            )
        except AudioEngineError:
            raise
        self._reported_stream_death = False
        self.engine.set_volume(self.player.volume)
        self.reload_samples()
        return rate

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        logger.info("Encerrando o Click Guide.")
        try:
            self.player.stop()
            self.midi.disconnect()
            self._store_learned_midi()
            self.engine.close()
            self.settings.volume = self.player.volume
            self.save_settings()
        finally:
            shutdown_logging()
            self.root.destroy()

    def _startup_audio(self) -> None:
        try:
            rate = self.apply_audio(show_dialog=True)
            self.note(f"Saída de áudio pronta em {rate} Hz.")
        except AudioEngineError as exc:
            logger.error("Áudio indisponível na inicialização: %s", exc)
            self.note(str(exc), dialog=True)
        self._restore_session()

    def _restore_session(self) -> None:
        if self.settings.midi_port or self.settings.midi_devices:
            port = self.settings.pick_midi_port(self.midi.list_ports())
            try:
                if port is None:
                    raise MidiError("nenhum aparelho conhecido está conectado.")
                self.connect_midi(port)
            except Exception as exc:
                logger.warning("MIDI não reconectou: %s", exc)
                self.note("O controlador MIDI não foi encontrado. O áudio segue sem ele.")
        stored = self.settings.last_playlist
        if not stored:
            return
        path = resolve_stored_path(stored)
        if not path.is_file():
            return
        try:
            notes = self.playlist.load_file(path)
        except PlaylistError as exc:
            logger.error("Playlist inicial inválida: %s", exc)
            self.note(str(exc))
            return
        self.player._remember_current()
        self.shell.screens["player"].refresh_list()
        if notes:
            self.note("A playlist abriu com músicas ausentes. Veja o aviso na lista.")

    def _load_worker(self) -> None:
        while True:
            with self._load_lock:
                self._reload_requested = False
            try:
                self.library.load_paths(dict(self.settings.audio_files), self.engine.actual_sample_rate)
            except Exception:
                logger.exception("Falha ao preparar amostras")
            with self._load_lock:
                if self._reload_requested:
                    continue
                self._loading = False
                self.library.ready.set()
                return

    def _on_volume(self, value: float, source: str) -> None:
        self.settings.volume = value
        if source == "ui":
            self.midi.user_moved_volume(value)
        else:
            self.midi.note_volume(value)

    def _midi_command(self, name: str, value: float | None) -> None:
        try:
            if name == "play":
                self.player.play()
            elif name == "play_no_intro":
                self.player.play_without_intro()
            elif name == "stop":
                self.player.stop()
            elif name == "next":
                self.player.next_song()
            elif name == "previous":
                self.player.previous_song()
            elif name == "volume" and value is not None:
                self.player.set_volume(value, source="midi")
        except PlayerError as exc:
            logger.warning("Comando MIDI recusado: %s", exc)
            self.note(str(exc).splitlines()[0])

    def _poll(self) -> None:
        if self._closed:
            return
        try:
            self._drain_notes()
            self.player.poll()
            self.midi.poll_connection()
            self._store_learned_midi()
            self._watch_audio()
            self._poll_tick += 1
            if self._poll_tick % 2 == 0:
                (self.stage if self.stage_active else self.shell).poll()
        except Exception:
            logger.exception("Falha ao atualizar a interface")
        self.root.after(100, self._poll)

    def _drain_notes(self) -> None:
        while True:
            try:
                text, dialog = self._notes.get_nowait()
            except queue.Empty:
                return
            self.status.set(text)
            if dialog:
                messagebox.showwarning("Click Guide", text, parent=self.stage if self.stage_active else self.root)

    def _watch_audio(self) -> None:
        stats = self.engine.stats()
        now = time.monotonic()
        if stats.underruns != self._seen_underruns and now - self._underrun_log > 1:
            logger.warning("Buffer de áudio insuficiente. underruns=%s", stats.underruns)
            self._underrun_log = now
            self._seen_underruns = stats.underruns
            self.status.set("O buffer de áudio esvaziou. Se repetir, aumente o buffer nas configurações.")
        if stats.stream_died and not self._reported_stream_death:
            self._reported_stream_death = True
            logger.error("O stream de áudio foi interrompido.")
            self.note(
                "A saída de áudio foi interrompida. Abra Configurações e use Reconectar.",
                dialog=True,
            )

    def _space(self, event) -> str | None:
        if _is_text_input(event.widget):
            return None
        if self.player.state == "playing":
            self.player.stop()
        else:
            try:
                self.player.play()
            except PlayerError as exc:
                self.note(str(exc), dialog=True)
        return "break"

    def _left(self, event) -> str | None:
        if _is_text_input(event.widget) or _widget_class(event.widget) == "Listbox":
            return None
        self.player.previous_song()
        return "break"

    def _right(self, event) -> str | None:
        if _is_text_input(event.widget) or _widget_class(event.widget) == "Listbox":
            return None
        self.player.next_song()
        return "break"


def _widget_class(widget) -> str:
    try:
        return widget.winfo_class()
    except tk.TclError:
        return ""


_TEXT_INPUT_CLASSES = {
    "Entry",
    "TEntry",
    "Text",
    "Spinbox",
    "TSpinbox",
    "TCombobox",
    "Button",
    "TButton",
    "CTkEntry",
    "CTkTextbox",
    "CTkComboBox",
    "CTkOptionMenu",
    "CTkButton",
    "CTkCheckBox",
}


def _is_text_input(widget) -> bool:
    name = _widget_class(widget)
    if name in _TEXT_INPUT_CLASSES:
        return True
    # customtkinter às vezes reporta o Canvas interno
    try:
        parent = widget.master
    except Exception:
        return False
    if parent is None:
        return False
    return _widget_class(parent) in _TEXT_INPUT_CLASSES


def _load_settings_safely():
    try:
        return load_settings()
    except (SettingsError, OSError) as exc:
        logger.error("Configurações ignoradas nesta sessão: %s", exc)
        from click_guide.models.settings import default_settings

        return default_settings()


def run_self_check() -> int:
    ensure_runtime_dirs()
    setup_logging(data_path("logs"))
    try:
        settings = _load_settings_safely()
        library = SampleLibrary()
        library.load_paths(settings.audio_files, settings.device.sample_rate)
        bank, errors, max_length = library.snapshot()
        music = default_music()
        timeline = build_timeline(music, settings.device.sample_rate, settings.count_map_6_8, max_length)
        blocks = 0
        for _block, _last in iterate_blocks(timeline, bank, 1024, should_stop=lambda: False, limiter=True):
            blocks += 1
            if blocks >= 50:
                break
        print(f"Click Guide {__version__}: amostras={len(bank)} erros={len(errors)} blocos={blocks}")
        if errors:
            for key, message in errors.items():
                print(f"  {key}: {message}")
        return 0 if blocks else 1
    finally:
        shutdown_logging()


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    ensure_runtime_dirs()
    setup_logging(data_path("logs"))
    logger.info("Click Guide %s iniciando em %s", __version__, data_path())
    if "--check" in args:
        return run_self_check()
    try:
        root = ctk.CTk()
    except tk.TclError as exc:
        logger.exception("Não foi possível abrir a interface")
        print(f"Não foi possível abrir a interface gráfica: {exc}")
        shutdown_logging()
        return 1
    ClickGuideApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
