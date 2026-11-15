"""Frozen-real regression arithmetic and explicitly injected unit/sign failures."""

import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.aero_benchmarks import (
    compare_values,
    invariants,
    native_values,
)
from aeroworkbench.adapters.analysis_results import load_study

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "benchmarks/aerodynamics/suite.json"
PREREGISTERED_SHA = "144df1aa4ef12a539c1e2c355d84f68a37ff9ef4ac375942139ce959ccde09ec"


class AeroBenchmarkTests(unittest.TestCase):
    def test_preregistered_existing_goldens_and_independent_raw_checks(self):
        self.assertEqual(
            hashlib.sha256(SUITE.read_bytes()).hexdigest(), PREREGISTERED_SHA
        )
        suite = json.loads(SUITE.read_text())
        for case in suite["cases"]:
            study = load_study(ROOT / case["baseline_directory"])
            native, polar = native_values(study)
            self.assertEqual(
                compare_values(case["expected_values"], native, case["tolerances"])[
                    "status"
                ],
                "PASS",
            )
            self.assertEqual(invariants(case["id"], study, polar)["status"], "PASS")
        self.assertEqual(suite["categories"]["experimental"]["status"], "PENDING")
        self.assertEqual(suite["categories"]["code_to_code"]["status"], "PENDING")

    def test_print_quantum_failure_and_zero_reference_are_explicit(self):
        expected = {"cl_alpha_0_deg": 0.0, "cd_alpha_0_deg": 0.00613}
        tolerance = {
            "cl": {"absolute": 0.0001, "relative": 0},
            "cd": {"absolute": 0.00001, "relative": 0},
        }
        changed = dict(expected, cd_alpha_0_deg=0.00615)
        result = compare_values(expected, changed, tolerance)
        self.assertEqual(result["status"], "FAIL")
        zero = next(p for p in result["quantities"] if p["name"].startswith("cl_"))
        self.assertIsNone(zero["relative_difference"])
        self.assertEqual(zero["absolute_difference"], 0)
        self.assertEqual(
            compare_values(expected, expected, tolerance)["status"], "PASS"
        )

    def test_missing_extra_nonfinite_and_invalid_tolerances_do_not_pass(self):
        expected = {"cl_alpha_0_deg": 0.0}
        tolerance = {"cl": {"absolute": 0.0001, "relative": 0}}
        for actual in (
            {},
            {**expected, "cl_alpha_1_deg": 1},
            {"cl_alpha_0_deg": float("nan")},
            {"cl_alpha_0_deg": True},
        ):
            self.assertEqual(
                compare_values(expected, actual, tolerance)["status"], "FAIL"
            )
        with self.assertRaises(ValueError):
            compare_values(expected, expected, {"cl": {"absolute": -1, "relative": 0}})
        with self.assertRaises(ValueError):
            compare_values(expected, expected, {"cl": {"absolute": 0, "relative": 0}})

    def test_cambered_nominal_chord_is_not_its_coordinate_bounding_box(self):
        study = load_study(ROOT / "examples/airfoil-analysis/reference-4412")
        xy = [
            tuple(map(float, row.split()))
            for row in (study.directory / "inputs/airfoil.dat")
            .read_text()
            .splitlines()[1:]
        ]
        self.assertGreater(max(p[0] for p in xy) - min(p[0] for p in xy), 1.0004)
        _, polar = native_values(study)
        result = invariants("lifting-4412", study, polar)
        self.assertEqual(result["checks"][0]["observed"], 1.0)
        self.assertEqual(result["status"], "PASS")

    def test_injected_SI_area_and_lift_sign_errors_are_detected(self):
        study = load_study(ROOT / "examples/vspaero/reference")
        _, polar = native_values(study)
        scaled = copy.deepcopy(study)
        scaled.data["references"]["area_m2"] *= 1000
        self.assertEqual(invariants("finite-wing", scaled, polar)["status"], "FAIL")
        mirrored = copy.deepcopy(polar)
        next(p for p in mirrored if p["AoA"] == 4)["CLtot"] *= -1
        self.assertEqual(invariants("finite-wing", study, mirrored)["status"], "FAIL")

    def test_changed_criteria_refuse_before_creating_run_or_launching_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/check_aero_benchmarks.py"),
                    "--suite-sha256",
                    "f" * 64,
                    "--worker-python",
                    str(tmp / "missing-python"),
                    "--work-dir",
                    str(tmp / "not-created"),
                    "--examples",
                    str(tmp / "not-examples"),
                    "--evidence",
                    str(tmp / "not-evidence.json"),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=5,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no solver launched", result.stderr)
            self.assertFalse((tmp / "not-created").exists())

    def test_missing_compatible_worker_is_pending_not_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            evidence = tmp / "pending.json"
            run = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/check_aero_benchmarks.py"),
                    "--suite-sha256",
                    PREREGISTERED_SHA,
                    "--worker-python",
                    str(tmp / "missing-compatible-python"),
                    "--work-dir",
                    str(tmp / "pending-run"),
                    "--examples",
                    str(tmp / "pending-examples"),
                    "--evidence",
                    str(evidence),
                ],
                capture_output=True,
                text=True,
                timeout=5,
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            self.assertEqual(run.returncode, 2, run.stderr)
            report = json.loads(evidence.read_text())
            self.assertEqual(report["status"], "PENDING")
            self.assertTrue(all(c["status"] == "PENDING" for c in report["cases"]))
            self.assertEqual(report["physical_validation"], "not_validated")
            self.assertFalse((tmp / "pending-run/jobs").exists())


if __name__ == "__main__":
    unittest.main()
