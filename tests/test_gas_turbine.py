"""Constructed exact ideal-cycle reference and refusal checks; no real-engine data."""

import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

from aeroworkbench.domain.gas_turbine import (
    IdealBraytonInputs,
    evaluate_ideal_brayton,
)

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    return json.loads(
        (ROOT / "benchmarks/engine-analysis/ideal-brayton-reference.json").read_text()
    )


def calculate(data=None):
    return evaluate_ideal_brayton(IdealBraytonInputs.from_dict(data or fixture()))


class IdealBraytonTests(unittest.TestCase):
    def test_constructed_exact_reference_via_independent_temperature_route(self):
        result = calculate()
        self.assertAlmostEqual(result.states[1].temperature_K, 600, places=10)
        self.assertAlmostEqual(result.states[3].temperature_K, 600, places=10)
        expected = {
            "compressor_work_input_J_kg": 300000,
            "turbine_work_output_J_kg": 600000,
            "net_work_output_J_kg": 300000,
            "heat_added_J_kg": 600000,
            "heat_rejected_J_kg": 300000,
            "thermal_efficiency": 0.5,
        }
        for name, value in expected.items():
            self.assertTrue(math.isclose(getattr(result, name), value, rel_tol=1e-12))
        # Independent cycle heat route, not the expm1 work expression under test.
        self.assertAlmostEqual(1000 * ((1200 - 600) - (600 - 300)), 300000)
        self.assertEqual(result.states[0].pressure_Pa, result.states[3].pressure_Pa)
        self.assertEqual(result.states[1].pressure_Pa, result.states[2].pressure_Pa)

    def test_cp_scaling_and_low_pressure_do_not_change_ideal_efficiency(self):
        initial = calculate()
        data = fixture()
        data["cp_J_kg_K"] *= 2
        data["low_pressure_Pa"] *= 3
        current = calculate(data)
        self.assertEqual(current.thermal_efficiency, initial.thermal_efficiency)
        for name in initial.energy_names:
            self.assertEqual(getattr(current, name), 2 * getattr(initial, name))
        self.assertEqual(
            current.states[1].pressure_Pa, initial.states[1].pressure_Pa * 3
        )

    def test_positive_small_pressure_increment_and_heat_boundary(self):
        data = fixture()
        data["pressure_ratio"] = 1.000001
        result = calculate(data)
        self.assertGreater(result.net_work_output_J_kg, 0)
        self.assertGreater(result.thermal_efficiency, 0)
        data = fixture()
        data["hot_temperature_K"] = 599
        with self.assertRaisesRegex(ValueError, "Positive heat input"):
            calculate(data)

    def test_invalid_finite_nonfinite_boolean_and_degenerate_inputs(self):
        for key, value in (
            ("cold_temperature_K", 0),
            ("hot_temperature_K", -1),
            ("low_pressure_Pa", 0),
            ("pressure_ratio", 1),
            ("gamma", 1),
            ("cp_J_kg_K", 0),
            ("cp_J_kg_K", True),
            ("pressure_ratio", float("nan")),
            ("hot_temperature_K", float("inf")),
            ("low_pressure_Pa", 1e308),
        ):
            with self.subTest(key=key, value=value):
                data = fixture()
                data[key] = value
                with self.assertRaises(ValueError):
                    calculate(data)

    def test_explicit_supported_method_units_and_source_are_required(self):
        for key, value in (
            ("method", "real_turbojet"),
            ("assumptions", "lossy_component_maps"),
            ("units", {"temperature": "C"}),
            ("source", {"kind": "measured_engine"}),
            ("schema_version", True),
            ("case_id", "engine"),
            ("rpm", 1000),
        ):
            with self.subTest(key=key):
                data = fixture()
                data[key] = value
                with self.assertRaises(ValueError):
                    calculate(data)

    def test_selection_evidence_and_intended_use_cannot_be_bypassed(self):
        for name, value in (
            ("family", "piston_engine"),
            ("intended_use", None),
            ("selection_reference", None),
        ):
            data = fixture()
            data["selection"][name] = value
            with self.assertRaises(ValueError):
                calculate(data)

    def test_input_is_immutable_and_detached_and_binds_result(self):
        data = fixture()
        inputs = IdealBraytonInputs.from_dict(data)
        original = copy.deepcopy(inputs.to_dict())
        data["gamma"] = 2
        exported = inputs.to_dict()
        exported["source"]["kind"] = "changed"
        self.assertEqual(inputs.to_dict(), original)
        self.assertEqual(evaluate_ideal_brayton(inputs).input_sha256, inputs.sha256)
        with self.assertRaises(FrozenInstanceError):
            inputs._json = "{}"
        with self.assertRaises(TypeError):
            evaluate_ideal_brayton(original)

    def test_typed_output_refuses_nonfinite_or_inconsistent_work(self):
        result = calculate()
        for changes in (
            {"net_work_output_J_kg": 1},
            {"thermal_efficiency": 0},
            {"heat_added_J_kg": float("inf")},
            {"input_sha256": "wrong"},
            {"states": list(result.states)},
            {"states": (result.states[0],) * 4},
            {
                "states": (
                    result.states[0],
                    replace(result.states[1], temperature_K=200),
                    *result.states[2:],
                )
            },
        ):
            with self.assertRaises(ValueError):
                replace(result, **changes)

    def test_real_engine_capability_and_operating_limits_are_not_claimed(self):
        result = calculate().to_dict()
        self.assertEqual(result["physical_validation"], "not_validated")
        self.assertFalse(result["operating_limits_established"])
        self.assertEqual(result["kind"], "ideal_cycle_mathematical_prediction")
        for absent in ("thrust_N", "fuel_flow", "RPM_limit", "fatigue_life"):
            self.assertNotIn(absent, result)

    def test_public_cli_reproduces_case_and_rejects_duplicate_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            path.write_text(json.dumps(fixture()))
            command = [
                sys.executable,
                "-B",
                str(ROOT / "scripts/check_gas_turbine.py"),
                "--inputs",
                str(path),
            ]
            result = subprocess.run(command, capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertTrue(
                math.isclose(data["thermal_efficiency"], 0.5, abs_tol=1e-12)
            )
            path.write_text('{"method":1,"method":2}')
            refused = subprocess.run(command, capture_output=True, text=True, timeout=5)
            self.assertEqual(refused.returncode, 1)
            self.assertEqual(refused.stdout, "")
