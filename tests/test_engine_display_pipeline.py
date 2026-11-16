"""SYNTHETIC native-harness failure/protocol checks; no host or process starts."""

import hashlib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class DisplayHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "display_runner_fixture", ROOT / "scripts/check_engine_display.py"
        )
        cls.wrapper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.wrapper)

    def test_engine_plan_binds_recipe_protocol_wrapper_and_unchanged_pressure(self):
        r = self.wrapper.harness()
        with tempfile.TemporaryDirectory() as temp:
            host = Path(temp) / "not-a-host"
            host.write_bytes(b"SYNTHETIC not executable")
            data = r.plan(host)
            self.assertEqual(r.MACRO, "tests/freecad/engine_display.FCMacro")
            self.assertEqual(
                data["policy"]["sampled_memory_stop_bytes"], 512 * 1024 * 1024
            )
            self.assertEqual(data["policy"]["pressure_required"], 1)
            for name in self.wrapper.EXTRA_SOURCES:
                self.assertIn(name, data["source_sha256"])
            path = Path(temp) / "plan.json"
            path.write_text(json.dumps(data))
            r.verify_plan(path, hashlib.sha256(path.read_bytes()).hexdigest(), host)
            data["source_sha256"]["src/aeroworkbench/domain/engine_display.py"] = (
                "0" * 64
            )
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                r.verify_plan(path, hashlib.sha256(path.read_bytes()).hexdigest(), host)

    def test_cleanup_query_failure_is_unknown_not_absence_SYNTHETIC(self):
        r = self.wrapper.harness()
        with patch.object(
            r.subprocess,
            "run",
            side_effect=[
                OSError("injected ps error"),
                subprocess.CompletedProcess([], 1, "", ""),
            ],
        ):
            rows = r.absence_queries(123456789)
        self.assertEqual(len(rows), 2)
        self.assertIsNone(rows[0]["exit_code"])
        self.assertEqual(rows[0]["error_type"], "OSError")
        self.assertEqual(rows[1]["exit_code"], 1)

    def test_primary_error_PID_and_vendor_check_survive_final_query_errors_SYNTHETIC(
        self,
    ):
        r = self.wrapper.harness()

        def failed_phase(host, phase, work, output, on_started=None):
            monitor = {
                "pid": 123456789,
                "status": "FAIL",
                "kind": "SYNTHETIC no process",
            }
            on_started(monitor)
            raise RuntimeError("primary injected native harness failure")

        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "refused"
            args = SimpleNamespace(
                directory=directory,
                host=Path(temp) / "not-a-host",
                plan=None,
                plan_sha256=None,
            )
            with (
                patch.object(r, "verify_plan"),
                patch.object(
                    r, "hashes", side_effect=[{}, OSError("injected source query")]
                ),
                patch.object(
                    r,
                    "memory_pressure_flag",
                    side_effect=[1, OSError("injected final pressure query")],
                ),
                patch.object(r, "_heavy_lease", side_effect=lambda: nullcontext()),
                patch.object(r, "profile_module", return_value=SimpleNamespace()),
                patch.object(r, "selected_hosts_closed"),
                patch.object(
                    r, "vendor_signature", return_value={"exit_code": 0}
                ) as signature,
                patch.object(r, "PREFS", Path(temp) / "missing.cfg"),
                patch.object(r, "run_phase", side_effect=failed_phase),
            ):
                with self.assertRaises(SystemExit):
                    r.run(args)
            data = json.loads((directory / "run.json").read_text())
            self.assertTrue(data["native_launched"])
            self.assertEqual(data["runs"][0]["pid"], 123456789)
            self.assertEqual(data["error"], "primary injected native harness failure")
            self.assertEqual(len(data["final_query_errors"]), 2)
            self.assertEqual(data["vendor_signature_after"]["exit_code"], 0)
            self.assertEqual(signature.call_count, 2)
            self.assertEqual(data["status"], "FAIL")

    def test_started_PID_and_monitor_write_error_are_retained_SYNTHETIC(
        self,
    ):
        r = self.wrapper.harness()
        process = SimpleNamespace(
            pid=123456789, returncode=0, poll=lambda: 0, wait=lambda timeout: 0
        )
        seen = []
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            out = work / "result.json"
            out.write_text(json.dumps({"status": "PASS", "pid": process.pid}))
            with (
                patch.object(
                    r,
                    "profile_module",
                    return_value=SimpleNamespace(profile_bytes=lambda x: x),
                ),
                patch.object(r, "memory_pressure_flag", return_value=1),
                patch.object(r.subprocess, "Popen", return_value=process),
                patch.object(r.os, "getpgid", return_value=process.pid),
                patch.object(
                    r,
                    "absence_queries",
                    return_value=[{"exit_code": 1, "stdout": "", "stderr": ""}],
                ),
                patch.object(
                    r,
                    "write_json",
                    side_effect=OSError("injected monitor write failure"),
                ),
            ):
                monitor = r.run_phase(
                    work / "not-a-host",
                    "bootstrap",
                    work,
                    out,
                    on_started=lambda m: seen.append(dict(m)),
                )
            self.assertEqual(seen[0]["pid"], process.pid)
            self.assertNotIn("pgid", seen[0])
            self.assertEqual(monitor["status"], "FAIL")
            self.assertIn("monitor write failure", monitor["monitor_write_error"])
            self.assertEqual(monitor["signals"], [])


if __name__ == "__main__":
    unittest.main()
