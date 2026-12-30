"""MIDI Learn e soft takeover. O controlador não altera a interface."""

from __future__ import annotations

import logging
import threading
from collections import deque
from typing import Callable

from click_guide.errors import MidiError

logger = logging.getLogger(__name__)

try:
    import mido
except Exception:  # pragma: no cover
    mido = None


class SoftTakeover:
    """Ignora o fader até ele cruzar o volume atual do programa."""

    def __init__(self, tolerance: float = 0.02) -> None:
        self.tolerance = tolerance
        self.engaged = False
        self._last: float | None = None

    def reset(self) -> None:
        self.engaged = False
        self._last = None

    def filter(self, raw_value: int, current: float) -> float | None:
        target = 0.0 if raw_value <= 0 else 1.0 if raw_value >= 127 else raw_value / 127.0
        if self.engaged:
            if self._last is not None and abs(self._last - target) < 1e-6:
                return None
            self._last = target
            return target
        if self._last is not None and (self._last - current) * (target - current) <= 0:
            self.engaged = True
            self._last = target
            return target
        if abs(target - current) <= self.tolerance:
            self.engaged = True
            self._last = target
            return target
        self._last = target
        return None


class MidiController:
    def __init__(self, on_command: Callable[[str, float | None], None]) -> None:
        self._on_command = on_command
        self._lock = threading.Lock()
        self._port = None
        self._mappings: dict[str, dict] = {}
        self._learn: str | None = None
        self._learned = False
        self._takeover = SoftTakeover()
        self._volume = 0.85
        self._cc_last: dict[tuple[int, int], int] = {}
        self.connected = False
        self.port_name: str | None = None
        self.status = "MIDI desconectado"
        self.recent: deque[str] = deque(maxlen=40)
        self.available = mido is not None

    def list_ports(self) -> list[str]:
        backend = _backend()
        if backend is None:
            return []
        try:
            return list(backend.get_input_names())
        except Exception:
            logger.exception("Falha ao listar portas MIDI")
            return []

    def connect(self, name: str) -> None:
        backend = _backend()
        if backend is None:
            raise MidiError("Instale mido e python-rtmidi para usar o controlador MIDI.")
        self.disconnect()
        self._cc_last.clear()
        self._takeover.reset()
        with self._lock:
            self._learn = None
        try:
            self._port = backend.open_input(name, callback=self._on_message)
        except Exception as exc:
            self.connected = False
            self.port_name = None
            logger.error("Não foi possível conectar em %s: %s", name, exc)
            raise MidiError(f"Não foi possível conectar na porta MIDI '{name}'.") from exc
        self.connected = True
        self.port_name = name
        self.status = f"Conectado: {name}"
        logger.info("MIDI conectado: %s", name)

    def disconnect(self) -> None:
        port = self._port
        self._port = None
        was = self.connected
        self.connected = False
        self.port_name = None
        if port is not None:
            try:
                port.close()
            except Exception:
                logger.exception("Erro ao fechar a porta MIDI")
        if was:
            self.status = "MIDI desconectado"
            logger.info("MIDI desconectado. A reprodução de áudio não depende dessa conexão.")

    def poll_connection(self) -> None:
        port = self._port
        if port is None or not self.connected:
            return
        if getattr(port, "closed", False):
            self.connected = False
            self.port_name = None
            self.status = "A conexão MIDI caiu. O áudio continua."
            logger.warning("Conexão MIDI encerrada durante o uso. O áudio não foi interrompido.")

    def set_mappings(self, mappings: dict) -> None:
        with self._lock:
            self._mappings = {name: dict(spec) for name, spec in mappings.items()}

    def mappings(self) -> dict:
        with self._lock:
            return {name: dict(spec) for name, spec in self._mappings.items()}

    def take_learned(self) -> bool:
        """Informa uma única vez que um controle novo foi aprendido e precisa ser salvo."""
        with self._lock:
            learned, self._learned = self._learned, False
        return learned

    def start_learn(self, function: str) -> None:
        with self._lock:
            self._learn = function
        self.status = f"Mova o controle para '{function}'."

    def cancel_learn(self) -> None:
        with self._lock:
            self._learn = None
        self.status = "Aprendizado cancelado."

    def clear_mapping(self, function: str) -> None:
        with self._lock:
            self._mappings.pop(function, None)

    def note_volume(self, value: float) -> None:
        self._volume = float(value)

    def recent_lines(self) -> list[str]:
        return list(self.recent)

    def user_moved_volume(self, value: float) -> None:
        self._volume = float(value)
        self._takeover.reset()

    def _on_message(self, message) -> None:
        try:
            self._handle(message)
        except Exception:
            logger.exception("Falha ao tratar mensagem MIDI")

    def _handle(self, message) -> None:
        if message.type in ("clock", "active_sensing", "time_code"):
            return
        summary = _summarize(message)
        self.recent.append(summary)
        # Antes do Learn: a soltura do botão recém-aprendido não pode virar um toque.
        pressed = message.type == "control_change" and _rising(self._cc_last, message)
        with self._lock:
            learning = self._learn
            mappings = dict(self._mappings)
        if learning:
            captured = _capture(message)
            if captured is None:
                self.status = f"Evento ignorado no aprendizado: {summary}"
                return
            with self._lock:
                self._mappings[learning] = captured
                self._learn = None
                self._learned = True
            self.status = f"Aprendido: {learning} ← {summary}"
            logger.info("MIDI learn %s = %s", learning, summary)
            return
        for name, spec in mappings.items():
            if not _matches(message, spec):
                continue
            if name == "volume" and message.type == "control_change":
                value = self._takeover.filter(int(message.value), self._volume)
                if value is not None:
                    self._volume = value
                    self._on_command("volume", value)
                continue
            if message.type == "note_on":
                self._on_command(name, None)
                continue
            if pressed:
                self._on_command(name, None)

def _backend():
    if mido is None:
        return None
    try:
        mido.set_backend("mido.backends.rtmidi")
    except Exception:
        logger.warning("Backend rtmidi indisponível; o mido usará o backend padrão.")
    return mido


def _capture(message) -> dict | None:
    if message.type == "control_change":
        return {"type": "control_change", "channel": int(message.channel), "number": int(message.control)}
    if message.type == "note_on" and int(message.velocity) > 0:
        return {"type": "note_on", "channel": int(message.channel), "number": int(message.note)}
    return None


def _matches(message, spec: dict) -> bool:
    if int(getattr(message, "channel", -1)) != int(spec.get("channel", -2)):
        return False
    if spec.get("type") == "control_change":
        return message.type == "control_change" and int(message.control) == int(spec["number"])
    if spec.get("type") == "note_on":
        return message.type == "note_on" and int(message.note) == int(spec["number"]) and int(message.velocity) > 0
    return False


def _rising(state: dict[tuple[int, int], int], message) -> bool:
    """Indica se o CC é um toque de botão e guarda o último valor do controle.

    Há botões que enviam 127 ao apertar e 0 ao soltar, e outros (transporte do
    SMC-Mixer) que enviam apenas 0 a cada toque. O 0 só conta como toque quando
    não é a soltura de um valor anterior.
    """
    value = int(message.value)
    key = (int(message.channel), int(message.control))
    previous = state.get(key, 0)
    state[key] = value
    if value == 0:
        return previous == 0
    return value >= 64 and previous < 64


def _summarize(message) -> str:
    if message.type == "control_change":
        return f"CC ch{message.channel + 1} n{message.control}={message.value}"
    if message.type in ("note_on", "note_off"):
        return f"{message.type} ch{message.channel + 1} nota {message.note} vel {getattr(message, 'velocity', 0)}"
    return message.type
