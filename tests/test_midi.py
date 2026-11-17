"""Soft takeover, sem depender de um controlador físico."""

from __future__ import annotations

import unittest

from click_guide.core.midi_controller import SoftTakeover, _capture, _matches, _rising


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


if __name__ == "__main__":
    unittest.main()
