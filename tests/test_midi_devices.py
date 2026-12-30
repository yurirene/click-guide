"""Cada aparelho MIDI guarda e recupera o próprio mapeamento."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from click_guide.app import ClickGuideApp
from click_guide.core import midi_controller
from click_guide.core.midi_controller import MidiController
from click_guide.errors import MidiError
from click_guide.models import settings as settings_module
from click_guide.models.settings import default_settings, midi_device_key, parse_settings

PLAY_MIXER = {"play": {"type": "control_change", "channel": 3, "number": 78}}
PLAY_PEDAL = {"play": {"type": "note_on", "channel": 0, "number": 60}}


class FakeBackend:
    def __init__(self) -> None:
        self.missing: set[str] = set()

    def open_input(self, name, callback):
        if name in self.missing:
            raise OSError("unknown port")
        return SimpleNamespace(close=lambda: None, closed=False)


class DeviceSettingsTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(settings_module.sys, "platform", "win32")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_indice_da_porta_nao_faz_parte_do_aparelho(self):
        self.assertEqual(midi_device_key("FootCtrlPlus-bt 0"), midi_device_key("FootCtrlPlus-bt 1"))
        self.assertNotEqual(midi_device_key("FootCtrlPlus-bt 0"), midi_device_key("SMC-Mixer-bt 0"))

    def test_grava_e_le_mapeamentos_separados(self):
        settings = default_settings()
        settings.set_mappings_for("SMC-Mixer-bt 0", PLAY_MIXER)
        settings.set_mappings_for("FootCtrlPlus-bt 0", PLAY_PEDAL)
        loaded = parse_settings(json.loads(json.dumps(settings.to_dict())))
        self.assertEqual(loaded.mappings_for("SMC-Mixer-bt 2"), PLAY_MIXER)
        self.assertEqual(loaded.mappings_for("FootCtrlPlus-bt 1"), PLAY_PEDAL)
        self.assertEqual(loaded.mappings_for("Outro 0"), {})

    def test_formato_antigo_vai_para_o_aparelho_salvo(self):
        data = default_settings().to_dict()
        data["midi"] = {"port": "SMC-Mixer-bt 0", "mappings": PLAY_MIXER}
        self.assertEqual(parse_settings(data).mappings_for("SMC-Mixer-bt 0"), PLAY_MIXER)

    def test_escolhe_o_ultimo_aparelho_ou_outro_ja_mapeado(self):
        settings = default_settings()
        settings.midi_port = "SMC-Mixer-bt 0"
        settings.set_mappings_for("SMC-Mixer-bt 0", PLAY_MIXER)
        settings.set_mappings_for("FootCtrlPlus-bt 0", PLAY_PEDAL)
        self.assertEqual(settings.pick_midi_port(["FootCtrlPlus-bt 0", "SMC-Mixer-bt 1"]), "SMC-Mixer-bt 1")
        self.assertEqual(settings.pick_midi_port(["Outro 0", "FootCtrlPlus-bt 1"]), "FootCtrlPlus-bt 1")
        self.assertIsNone(settings.pick_midi_port(["Outro 0"]))


class DeviceSwitchTest(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        for target, name, value in (
            (midi_controller, "_backend", lambda: self.backend),
            (settings_module.sys, "platform", "win32"),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # Só a parte MIDI do aplicativo, sem janela nem áudio.
        self.app = ClickGuideApp.__new__(ClickGuideApp)
        self.app.settings = default_settings()
        self.app.midi = MidiController(lambda *_args: None)
        self.app.save_settings = lambda: None

    def _learn_play(self, channel: int, control: int):
        self.app.midi.start_learn("play")
        self.app.midi._handle(SimpleNamespace(type="control_change", channel=channel, control=control, value=0))

    def test_trocar_de_aparelho_restaura_o_mapeamento_de_cada_um(self):
        self.assertEqual(self.app.connect_midi("SMC-Mixer-bt 0"), 0)
        self._learn_play(3, 78)
        self.assertEqual(self.app.connect_midi("FootCtrlPlus-bt 0"), 0)
        self.assertEqual(self.app.midi.mappings(), {})
        self._learn_play(0, 10)

        self.assertEqual(self.app.connect_midi("SMC-Mixer-bt 1"), 1)
        self.assertEqual(self.app.midi.mappings()["play"]["number"], 78)
        self.assertEqual(self.app.connect_midi("FootCtrlPlus-bt 0"), 1)
        self.assertEqual(self.app.midi.mappings()["play"]["number"], 10)

    def test_falha_ao_conectar_nao_mistura_mapeamentos(self):
        self.app.connect_midi("SMC-Mixer-bt 0")
        self._learn_play(3, 78)
        self.backend.missing.add("FootCtrlPlus-bt 0")
        with self.assertRaises(MidiError):
            self.app.connect_midi("FootCtrlPlus-bt 0")
        self.app.save_midi_mappings()
        self.assertEqual(self.app.settings.mappings_for("FootCtrlPlus-bt 0"), {})
        self.assertEqual(self.app.settings.mappings_for("SMC-Mixer-bt 0"), PLAY_MIXER)


if __name__ == "__main__":
    unittest.main()
