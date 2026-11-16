"""Capture/harness guards with mocked runtime admission; no native process."""

import copy
import hashlib
import importlib.util
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.calculix_load_transfer import (
    CASES,
    RUNTIME_SHA256,
    capture_case,
    verify_case,
)
from aeroworkbench.adapters.calculix_runtime import CalculixBinary
from aeroworkbench.domain.jobs import InputFile, canonical

ROOT = Path(__file__).resolve().parents[1]


def runtime_metadata():
    path = ROOT / "docs/evidence/prompt32-calculix-runtime/runtime-receipt.json"
    raw = json.loads(path.read_text())
    return CalculixBinary(
        raw["binary_path"], raw["binary_sha256"], path, RUNTIME_SHA256
    )


def update_input(spec, sources, name, data):
    raw = (canonical(data) + "\n").encode()
    sources[name].write_bytes(raw)
    return replace(
        spec,
        geometry=replace(spec.geometry, sha256=hashlib.sha256(raw).hexdigest())
        if name == "geometry.json"
        else spec.geometry,
        inputs=tuple(
            InputFile(item.name, hashlib.sha256(raw).hexdigest(), len(raw), item.role)
            if item.name == name
            else item
            for item in spec.inputs
        ),
    )


class TransferCaptureTests(unittest.TestCase):
    def capture(self, directory, key="sectional_right"):
        # Only installation admission is mocked; source/mapping/deck validators
        # run on real serialized files. This is not native solver evidence.
        with patch.object(CalculixBinary, "verify_file") as check:
            spec, sources = capture_case(
                directory, runtime_metadata(), ROOT / "benchmarks/load-transfer", key
            )
        check.assert_called_once()
        return spec, sources

    def test_all_three_registered_case_inputs_replay_with_complete_units_and_maps(self):
        with tempfile.TemporaryDirectory() as temp:
            for key in CASES:
                spec, _ = self.capture(Path(temp) / key, key)
                verified = verify_case(spec, Path(temp) / key, strict_sources=False)
                self.assertEqual(verified[2].id, spec.case_id)
                self.assertEqual(verified[5]["mapping_checks"]["status"], "PASS")
                self.assertEqual(verified[-1]["status"], "PASS")
                self.assertEqual(spec.frame, "structural_xyz")
                self.assertEqual(spec.geometry.frame, "aircraft_frd")
                if key != "pressure_right":
                    self.assertTrue(verified[-1]["fixed_loaded_nodes"])

    def test_receiver_revised_geometry_refuses_even_with_updated_file_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "capture"
            spec, sources = self.capture(directory)
            data = json.loads(sources["receiver-grid.json"].read_text())
            data["geometry"]["revision_id"] = "11111111-1111-4111-8111-111111111111"
            changed = update_input(spec, sources, "receiver-grid.json", data)
            with self.assertRaises(ValueError):
                verify_case(changed, directory, strict_sources=False)

    def test_changed_source_kind_mapping_and_SI_units_do_not_become_valid_from_rehash(
        self,
    ):
        for name, mutate in (
            ("source-loads.json", lambda d: d.update(kind="actual_CFD")),
            ("geometry.json", lambda d: d.update(length_unit="mm")),
            (
                "mapping.json",
                lambda d: d["nodal_loads"][0]["force_N"].__setitem__(2, 123),
            ),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                directory = Path(temp) / "capture"
                spec, sources = self.capture(directory)
                data = json.loads(sources[name].read_text())
                mutate(data)
                changed = update_input(spec, sources, name, data)
                with self.assertRaises(ValueError):
                    verify_case(changed, directory, strict_sources=False)

    def test_loosened_resource_or_malformed_source_hash_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "capture"
            spec, _ = self.capture(directory)
            for field in ("policy", "implementation_sha256"):
                settings = json.loads(spec.settings_json)
                if field == "policy":
                    settings[field]["normal_pressure"] = 2
                else:
                    settings[field][next(iter(settings[field]))] = "not-a-hash"
                with self.assertRaises(ValueError):
                    verify_case(
                        replace(spec, settings_json=canonical(settings)),
                        directory,
                        strict_sources=False,
                    )


class NativeRunnerGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "wing_transfer_runner", ROOT / "scripts/check_load_transfer.py"
        )
        cls.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.runner)

    def test_warning_records_blocked_and_refuses_runtime_capture_or_process(self):
        r = self.runner
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(r, "verify_plan"),
            patch.object(r, "memory_pressure_flag", return_value=2),
            patch.object(r, "binary") as native,
            patch.object(r, "capture_case") as capture,
        ):
            report, observed = r.run_case(
                Path(temp) / "blocked", "pressure_right", None, None
            )
            self.assertEqual(report["status"], "BLOCKED")
            self.assertFalse(report["native_job_submitted"])
            self.assertIsNone(observed)
            native.assert_not_called()
            capture.assert_not_called()

    def test_expansion_requires_independently_replayed_pressure_pilot(self):
        with self.assertRaises(ValueError):
            self.runner._pilot(None, "SYNTHETIC")

    def test_native_plan_pins_implementation_references_and_resource_limits(self):
        r = self.runner
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            path.write_text(json.dumps(r.prospective_plan()))
            r.verify_plan(path, hashlib.sha256(path.read_bytes()).hexdigest())
            data = json.loads(path.read_text())
            data["resource_policy"]["normal_pressure"] = 2
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                r.verify_plan(path, hashlib.sha256(path.read_bytes()).hexdigest())

    def synthetic_bound_report(self, directory, key="pressure_right"):
        """SYNTHETIC orchestration data, not an accepted native execution."""
        r = self.runner
        with patch.object(CalculixBinary, "verify_file"):
            spec, _ = capture_case(
                directory / "capture",
                runtime_metadata(),
                ROOT / "benchmarks/load-transfer",
                key,
            )
        settings = json.loads(spec.settings_json)
        freeze = directory / "execution-source"
        for name in settings["implementation_sha256"]:
            path = freeze / (name + ".txt")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / "src/aeroworkbench" / name).read_bytes())
        for source, target in (
            ("check_load_transfer.py", "runner.py.txt"),
            ("check_structural_beam.py", "shared-beam-harness.py.txt"),
        ):
            (freeze / target).write_bytes((ROOT / "scripts" / source).read_bytes())
        native = {
            "elapsed_s": 0.1,
            "max_sampled_rss_bytes": 1000000,
            "max_sampled_footprint_bytes": 1000000,
            "process_child_lifetime_max_rss_bytes": 1000000,
            "pressure_flags_seen": [1],
        }
        observed = {
            "spec": spec,
            "data": {"case_key": key},
            "assessment": {"status": "PASS"},
            "native_execution": native,
        }
        report = {
            "status": "PASS",
            "case_key": key,
            "job_id": spec.id,
            "fingerprint": spec.fingerprint,
            "state": "completed",
            "native_job_submitted": True,
            "sources_unchanged": True,
            "native_execution": copy.deepcopy(native),
            "execution_sources_before": settings["implementation_sha256"],
            "execution_sources_after": settings["implementation_sha256"],
            "pressure_before": 1,
            "pressure_after": 1,
            "execution_plan_sha256": "a" * 64,
            "runner_before": r.runner_hashes(),
            "runner_after": r.runner_hashes(),
            "cleanup": {
                "status": "PASS",
                "signals_sent": False,
                "queries": [{"exit_code": 1, "stdout": "", "stderr": ""}],
            },
        }
        (directory / "run.json").write_text(json.dumps(report))
        return report, observed

    def test_pilot_resource_and_case_summary_bind_to_independent_accepted_replay(self):
        r = self.runner
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "pilot"
            report, observed = self.synthetic_bound_report(directory)
            with patch.object(r, "load_accepted", return_value=observed):
                r._pilot(directory, "a" * 64)
                for mutation in ("monitor", "fingerprint", "case"):
                    changed = copy.deepcopy(report)
                    supplied = copy.copy(observed)
                    if mutation == "monitor":
                        changed["native_execution"]["elapsed_s"] = 0.01
                    elif mutation == "fingerprint":
                        changed["fingerprint"] = "f" * 64
                    else:
                        supplied["data"] = {"case_key": "sectional_right"}
                    (directory / "run.json").write_text(json.dumps(changed))
                    with patch.object(r, "load_accepted", return_value=supplied):
                        with self.assertRaises(ValueError):
                            r._pilot(directory, "a" * 64)

    def test_study_refuses_mixed_plan_cohorts_even_when_each_numeric_status_passes(
        self,
    ):
        r = self.runner
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            observations = {}
            for key in CASES:
                directory = parent / key
                report, observed = self.synthetic_bound_report(directory, key)
                observations[directory] = observed
                if key == CASES[-1]:
                    report["execution_plan_sha256"] = "b" * 64
                    (directory / "run.json").write_text(json.dumps(report))
            with patch.object(
                r,
                "load_accepted",
                side_effect=lambda path: observations[Path(path).parent.parent],
            ):
                with self.assertRaisesRegex(ValueError, "cohort"):
                    r.assess_study(parent)

    def test_finalization_error_preserves_primary_failure_and_final_record(self):
        r = self.runner
        before = r.implementation_hashes()
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(r, "verify_plan"),
            patch.object(r, "memory_pressure_flag", return_value=2),
            patch.object(
                r,
                "implementation_hashes",
                side_effect=[before, OSError("SYNTHETIC source-query failure")],
            ),
        ):
            directory = Path(temp) / "failed-finalization"
            report, _ = r.run_case(directory, "pressure_right", None, None)
            self.assertEqual(report["status"], "FAIL")
            self.assertIn("Normal pressure1", report["error"])
            self.assertIn("execution_sources_after", report["finalization_errors"])
            self.assertEqual(json.loads((directory / "run.json").read_text()), report)


if __name__ == "__main__":
    unittest.main()
