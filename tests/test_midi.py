"""Soft takeover, sem depender de um controlador físico."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from click_guide.core.midi_controller import MidiController, SoftTakeover, _capture, _matches, _rising


class SoftTakeoverTest(unittest.TestCase):
    def test_nao_salta_ate_cruzar_o_volume_atual(self):
        takeover = SoftTakeover()
        self.assertIsNone(takeover.filter(10, 0.80))
        self.assertIsNone(takeover.filter(40, 0.80))
        self.assertAlmostEqual(takeover.filter(110, 0.80), 110 / 127)
        self.assertTrue(takeover.engaged)
        self.assertAlmostEqual(takeover.filter(90, 0.80), 90 / 127)

    def test_volume_da_interface_rearma_o_fader(self):
        takeover = SoftTakeover()
        takeover.filter(127, 1.0)
        self.assertTrue(takeover.engaged)
        takeover.reset()
        self.assertIsNone(takeover.filter(127, 0.2))
        self.assertIsNone(takeover.filter(100, 0.2))
        self.assertIsNotNone(takeover.filter(20, 0.2))

    def test_learn_e_borda_de_botao(self):
        class Message:
            def __init__(self, **kwargs):
                self.__dict__.update(kwargs)

        note = Message(type="note_on", channel=0, note=36, velocity=100)
        self.assertEqual(_capture(note)["number"], 36)
        self.assertTrue(_matches(note, _capture(note)))
        state = {}
        press = Message(type="control_change", channel=1, control=20, value=127)
        release = Message(type="control_change", channel=1, control=20, value=0)
        self.assertTrue(_rising(state, press))
        self.assertFalse(_rising(state, press))
        self.assertFalse(_rising(state, release))
        self.assertTrue(_rising(state, press))


def cc(channel: int, control: int, value: int):
    return SimpleNamespace(type="control_change", channel=channel, control=control, value=value)


class ButtonCommandTest(unittest.TestCase):
    """Mensagens capturadas de um SMC-Mixer real via Bluetooth."""

    def setUp(self):
        self.commands: list[str] = []
        self.midi = MidiController(lambda name, _value: self.commands.append(name))

    def _map(self, **controls):
        self.midi.set_mappings({
            name: {"type": "control_change", "channel": channel, "number": number}
            for name, (channel, number) in controls.items()
        })

    def _send(self, *messages):
        for message in messages:
            self.midi._handle(message)

    def test_botao_que_envia_apenas_zero_aciona_a_cada_toque(self):
        self._map(play=(3, 78), stop=(3, 79), next=(0, 81))
        self._send(cc(3, 78, 0), cc(3, 79, 0), cc(3, 78, 0), cc(3, 78, 0), cc(0, 81, 0))
        self.assertEqual(self.commands, ["play", "stop", "play", "play", "next"])

    def test_botao_127_e_0_aciona_so_ao_apertar(self):
        self._map(play=(2, 87))
        self._send(cc(2, 87, 127), cc(2, 87, 0), cc(2, 87, 127), cc(2, 87, 0))
        self.assertEqual(self.commands, ["play", "play"])

    def test_soltar_depois_de_aprender_nao_aciona(self):
        self.midi.start_learn("play")
        self._send(cc(2, 87, 127), cc(2, 87, 0))
        self.assertEqual(self.commands, [])
        self._send(cc(2, 87, 127))
        self.assertEqual(self.commands, ["play"])

    def test_fader_chegando_a_zero_nao_e_toque(self):
        self._map(stop=(2, 38))
        self._send(*(cc(2, 38, value) for value in range(50, -1, -1)))
        self.assertEqual(self.commands, [])


if __name__ == "__main__":
    unittest.main()
