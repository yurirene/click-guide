"""Diagnóstico portátil de memória e CPU."""

from __future__ import annotations

import time
import unittest

from click_guide.core.diagnostics import CpuSampler, memory_rss_mb, thread_report


class DiagnosticsTest(unittest.TestCase):
    def test_memoria_responde_ou_fica_ausente(self):
        value = memory_rss_mb()
        if value is not None:
            self.assertGreater(value, 0.0)

    def test_threads_listadas(self):
        report = thread_report()
        self.assertIn("MainThread", report)

    def test_cpu_sampler_nao_quebra(self):
        sampler = CpuSampler()
        # Primeira amostra só arma o relógio; a segunda pode devolver percentual.
        sampler.percent()
        time.sleep(0.05)
        value = sampler.percent()
        if value is not None:
            self.assertGreaterEqual(value, 0.0)


if __name__ == "__main__":
    unittest.main()
