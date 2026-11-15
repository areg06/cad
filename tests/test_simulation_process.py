"""SYNTHETIC child lifecycle, injected monitor values; no CFD solver or OS stress."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored


def tiny_measure(pid):
    return {"rss_bytes": 1024 * 1024, "footprint_bytes": 1024 * 1024}


class SimulationProcessTests(unittest.TestCase):
    def execute(self, directory, code, **kwargs):
        options = {"pressure": lambda: 1, "measure": tiny_measure}
        options.update(kwargs)
        return run_monitored(
            [sys.executable, "-c", code],
            directory,
            options.pop("timeout", 2),
            8 * 1024 * 1024,
            **options,
        )

    def test_exit_zero_is_explicitly_not_a_numerical_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            result = self.execute(temp, "print('SYNTHETIC monitor lifecycle fixture')")
            self.assertEqual(result["status"], "executed_not_yet_numerically_validated")
            self.assertEqual(result["exit_code"], 0)
            self.assertFalse(result["memory_hard_cap"])
            self.assertIn("SYNTHETIC", (Path(temp) / "solver.log").read_text())

    def test_pressure_warning_preflight_never_starts_a_child(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(SimulationStopped, "memory_pressure_warning"):
                self.execute(
                    temp, "raise RuntimeError('must not run')", pressure=lambda: 2
                )
            result = json.loads((Path(temp) / "simulation-monitor.json").read_text())
            self.assertIsNone(result["pid"])
            self.assertEqual(result["pressure_flags_seen"], [2])

    def test_injected_live_pressure_and_memory_threshold_stop_real_tiny_children(self):
        for mode in ("pressure", "memory"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                flags = iter([1, 4])
                options = (
                    {"pressure": lambda: next(flags)}
                    if mode == "pressure"
                    else {
                        "measure": lambda pid: {
                            "rss_bytes": 9 * 1024 * 1024,
                            "footprint_bytes": 9 * 1024 * 1024,
                        }
                    }
                )
                with self.assertRaises(SimulationStopped):
                    self.execute(temp, "import time; time.sleep(5)", **options)
                result = json.loads(
                    (Path(temp) / "simulation-monitor.json").read_text()
                )
                self.assertIsNotNone(result["pid"])
                self.assertIsNotNone(result["exit_code"])
                self.assertEqual(result["status"], "stopped")

    def test_deadline_and_rejected_output_cleanup_without_accepted_results(self):
        for mode in ("timeout", "malformed"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:

                def reject(line):
                    if "SYNTHETIC_BAD" in line:
                        raise SimulationStopped("synthetic_malformed_output")

                options = (
                    {"timeout": 0.08} if mode == "timeout" else {"output_check": reject}
                )
                with self.assertRaises(SimulationStopped):
                    self.execute(
                        temp,
                        "import time; print('SYNTHETIC_BAD',flush=True); time.sleep(5)",
                        **options,
                    )
                result = json.loads(
                    (Path(temp) / "simulation-monitor.json").read_text()
                )
                self.assertEqual(result["status"], "stopped")
                self.assertLess(result["elapsed_s"], 2)
                self.assertIsNotNone(result["exit_code"])

    def test_unavailable_monitor_refuses_instead_of_assuming_normal(self):
        with tempfile.TemporaryDirectory() as temp:

            def unavailable():
                raise OSError("SYNTHETIC missing pressure monitor")

            with self.assertRaises(OSError):
                self.execute(
                    temp, "raise RuntimeError('must not run')", pressure=unavailable
                )
            result = json.loads((Path(temp) / "simulation-monitor.json").read_text())
            self.assertIsNone(result["pid"])


if __name__ == "__main__":
    unittest.main()
