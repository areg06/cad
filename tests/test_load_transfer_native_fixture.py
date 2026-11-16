"""Read-only regression of actual retained native35 data; no new solver runs."""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "pressure_right": ((0, 0, -7.4), (-3.7, 0.74, 0)),
    "sectional_right": ((-2, 0, -5), (-3, 0.29, 7 / 6)),
    "sectional_mirror_full": ((-4, 0, -10), (0, 0.58, 0)),
}


class ActualNativeLoadTransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "wing_actual_fixture_runner", ROOT / "scripts/check_load_transfer.py"
        )
        cls.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.runner)

    def observed(self, key):
        directory = ROOT / "examples/load-transfer/native-01" / key
        report = json.loads((directory / "run.json").read_text())
        observed = self.runner.load_accepted(directory / "jobs" / report["job_id"])
        self.runner.bind_run_report(directory, report, observed)
        return observed

    def test_actual_three_case_U_RF_replay_conserves_independent_hand_totals(self):
        for key, (force, moment) in CASES.items():
            with self.subTest(case=key):
                observed = self.observed(key)
                data = observed["data"]
                a = observed["assessment"]
                self.assertEqual(a["status"], "PASS")
                for name, expected in (("force_N", force), ("moment_N_m", moment)):
                    for actual, value in zip(
                        data["mapping"]["source_totals"][name], expected
                    ):
                        self.assertAlmostEqual(actual, value, places=12)
                    self.assertLessEqual(
                        a["native_solver_equilibrium"][name]["normalized_L2"], 1e-4
                    )
                self.assertEqual(data["coupling"], "one_way_static")
                self.assertEqual(data["physical_validation"], "not_validated")
                self.assertEqual(
                    data["source_load_case"]["kind"], "analytic_prescribed"
                )

    def test_actual_fixed_node_loads_explain_raw_RF_and_corrected_support_difference(
        self,
    ):
        for key, factor in (("sectional_right", 1), ("sectional_mirror_full", 2)):
            with self.subTest(case=key):
                a = self.observed(key)["assessment"]
                expected = (-factor * 4 / 75, 0, -factor * 0.11)
                for actual, value in zip(
                    a["applied_CLOAD_on_FIXED_FRD"]["force_N"], expected
                ):
                    self.assertAlmostEqual(actual, value, places=12)
                raw = a["raw_printed_RF_FRD"]["force_N"]
                applied = a["applied_CLOAD_on_FIXED_FRD"]["force_N"]
                support = a["physical_support_reaction_FRD"]["force_N"]
                self.assertNotEqual(raw, support)
                for r, f, s in zip(raw, applied, support):
                    self.assertAlmostEqual(r - f, s, places=12)


if __name__ == "__main__":
    unittest.main()
