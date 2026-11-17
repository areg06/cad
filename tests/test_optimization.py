"""Known-answer search, constraints/budgets and actual preliminary design replay."""

import shutil
import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.design_optimization import known_answer, run_design
from aeroworkbench.domain.optimization import DesignVariable, constrained_enumeration

ROOT = Path(__file__).resolve().parents[1]


def evaluation(x):
    return {
        "objective": (x - 0.3) ** 2,
        "objective_unit": "1",
        "margins": {
            "lower": {"value": x - 0.5, "unit": "1", "arithmetic_tolerance": 0}
        },
        "provenance": "Constructed known function",
    }


class OptimizationTests(unittest.TestCase):
    def test_independent_known_answer_with_active_constraint(self):
        result = known_answer()
        self.assertEqual(result["selected"]["value"], 0.5)
        self.assertAlmostEqual(result["selected"]["objective"], 0.04)
        self.assertFalse(result["continuous_or_global_optimum_established"])

    def test_duplicates_consume_only_unique_evaluations(self):
        result = constrained_enumeration(
            DesignVariable("x", "1", 0, 1, (0.5, 0.5, 0.75)), evaluation
        )
        self.assertEqual(result["evaluations"], 2)

    def test_invalid_or_out_of_bounds_variables_refuse(self):
        for values in ((True,), (2,), (float("nan"),), ()):
            with self.assertRaises(ValueError):
                DesignVariable("x", "1", 0, 1, values)

    def test_failed_evaluation_is_retained_and_not_selected(self):
        def fail(x):
            if x == 0.5:
                raise ValueError("SYNTHETIC evaluation failure")
            return evaluation(x)

        result = constrained_enumeration(
            DesignVariable("x", "1", 0, 1, (0.5, 0.75)), fail
        )
        self.assertEqual(result["points"][0]["status"], "FAILED")
        self.assertEqual(result["selected"]["value"], 0.75)

    def test_budget_exhaustion_is_not_grid_completion(self):
        result = constrained_enumeration(
            DesignVariable("x", "1", 0, 1, (0.5, 0.75)), evaluation, case_budget=1
        )
        self.assertEqual(result["status"], "BUDGET_EXHAUSTED")
        self.assertEqual(result["evaluations"], 1)

    def test_objective_units_and_explicit_margins_cannot_be_mixed(self):
        def wrong(x):
            data = evaluation(x)
            data["objective_unit"] = "W"
            return data

        result = constrained_enumeration(DesignVariable("x", "1", 0, 1, (0.5,)), wrong)
        self.assertIsNone(result["selected"])
        self.assertEqual(result["points"][0]["status"], "FAILED")

    def test_actual_design_grid_survives_independent_high_precision_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name in ("release.awb.json", "release.FCStd"):
                shutil.copy2(
                    ROOT / "examples/release-v0.1/project" / name, folder / name
                )
            before = (folder / "release.FCStd").read_bytes()
            result = run_design(
                folder / "design",
                folder / "release.awb.json",
                ROOT / "benchmarks/performance/analytic-aircraft.json",
                (900, 1000, 1100),
                case_budget=8,
            )
            self.assertEqual(result["selected"]["value"], 1000)
            self.assertAlmostEqual(result["selected"]["objective"], 39.53125)
            self.assertTrue(result["independent_evaluation"]["comparison_passed"])
            self.assertEqual(result["actual_analysis_attempts"], 7)
            self.assertEqual((folder / "release.FCStd").read_bytes(), before)
            self.assertFalse(result["source_geometry_replaced"])
