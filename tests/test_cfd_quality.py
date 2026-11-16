"""SYNTHETIC convergence/refinement signals, not CFD or experimental results."""

import math
import unittest
from dataclasses import replace

from aeroworkbench.domain.cfd_quality import (
    DomainSizeCase,
    RefinementLevel,
    SteadyPolicy,
    assess_domain_sensitivity,
    assess_refinement,
    assess_steady,
    quality_summary,
)


def policy():
    return SteadyPolicy(
        window=10,
        residual_limits=(("rms[Rho]", -8.0), ("rms[RhoE]", -8.0)),
        coefficient_limits=(("CL", 1e-6, 1e-5), ("CM", 1e-6, 1e-5)),
        normalization_floor=1.0,
        divergence_log10=20.0,
    )


def history():
    return [
        {
            "Inner_Iter": i,
            "rms[Rho]": -9.0,
            "rms[RhoE]": -9.5,
            "CL": 0.3 + i * 1e-9,
            "CM": 1e-12 * (-1) ** i,
        }
        for i in range(30)
    ]


def levels(count=4, *, oscillatory=False):
    return tuple(
        RefinementLevel(
            label="SYNTHETIC-level-" + str(i),
            h=2**i,
            value=2.0 + (2**i) ** 2 * 0.001 * ((-1) ** i if oscillatory else 1),
            numerical_status="PASS",
            controls_sha256="a" * 64,
        )
        for i in range(count)
    )


class CFDQualityTests(unittest.TestCase):
    def test_domain_extent_effect_requires_converged_cases_and_verified_controls(self):
        cases = (
            DomainSizeCase("SYNTHETIC-small", 10, (("CL", 0.3),), "PASS", "a" * 64),
            DomainSizeCase("SYNTHETIC-large", 20, (("CL", 0.32),), "PASS", "a" * 64),
        )
        options = dict(
            limits=(("CL", 0.001),), normalization_floor=1.0, controls_verified=True
        )
        report = assess_domain_sensitivity(cases, **options)
        self.assertEqual(report["status"], "FAIL")
        self.assertAlmostEqual(report["comparisons"][0]["normalized_change"], 0.02)
        good = (cases[0], replace(cases[1], values=(("CL", 0.3001),)))
        self.assertEqual(assess_domain_sensitivity(good, **options)["status"], "PASS")
        for changed in (
            (good[0], replace(good[1], controls_sha256="b" * 64)),
            (good[0], replace(good[1], numerical_status="UNAVAILABLE")),
        ):
            self.assertNotEqual(
                assess_domain_sensitivity(changed, **options)["status"], "PASS"
            )
        self.assertEqual(
            assess_domain_sensitivity(good, **dict(options, controls_verified=False))[
                "status"
            ],
            "UNAVAILABLE",
        )

    def test_known_steady_signal_and_near_zero_coefficient_do_not_divide_by_zero(self):
        report = assess_steady(history(), policy(), execution_completed=True)
        self.assertEqual(report["status"], "PASS")
        self.assertLess(report["coefficients"]["CM"]["mean_normalized_step"], 1e-10)
        self.assertEqual(report["physical_validation"], "not_validated")

    def test_exit_zero_and_small_residual_do_not_hide_force_oscillation(self):
        rows = history()
        for row in rows:
            row["CL"] = 0.3 + 0.001 * (-1) ** row["Inner_Iter"]
        report = assess_steady(rows, policy(), execution_completed=True)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["residuals"]["rms[Rho]"]["status"], "PASS")
        self.assertEqual(report["coefficients"]["CL"]["status"], "FAIL")

    def test_slow_drift_passes_small_steps_but_fails_registered_window_range(self):
        rows = history()
        for row in rows:
            row["CL"] = 0.3 + row["Inner_Iter"] * 9e-7
        p = replace(policy(), coefficient_limits=(("CL", 1e-6, 5e-6),))
        report = assess_steady(rows, p, execution_completed=True)
        cl = report["coefficients"]["CL"]
        self.assertLess(cl["mean_normalized_step"], 1e-6)
        self.assertGreater(cl["normalized_window_range"], 5e-6)
        self.assertEqual(report["status"], "FAIL")

    def test_divergence_earlier_in_run_cannot_be_hidden_by_final_value(self):
        rows = history()
        rows[2]["rms[Rho]"] = 21.0
        self.assertEqual(
            assess_steady(rows, policy(), execution_completed=True)["status"], "FAIL"
        )

    def test_missing_samples_failed_execution_and_nonfinite_are_distinct(self):
        self.assertEqual(
            assess_steady(history()[:10], policy(), execution_completed=True)["status"],
            "UNAVAILABLE",
        )
        self.assertEqual(
            assess_steady(history(), policy(), execution_completed=False)["status"],
            "FAIL",
        )
        for change in (
            {"CL": math.nan},
            {"Inner_Iter": True},
            {"Inner_Iter": 7},
            {"Outer_Iter": 1},
            {"CL": None},
        ):
            rows = history()
            rows[2].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                assess_steady(rows, policy(), execution_completed=True)

    def test_policy_is_explicit_immutable_and_rejects_incoherent_fields(self):
        for change in (
            {"window": True},
            {"coefficient_limits": []},
            {"residual_limits": ((),)},
            {"normalization_floor": 0},
            {"residual_limits": (("CL", -8),)},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(policy(), **change)

    def test_three_points_do_not_independently_establish_asymptotic_range(self):
        report = assess_refinement(
            levels(3), formal_order=2, order_tolerance=0.1, systematic_verified=True
        )
        self.assertEqual(report["classification"], "three_point_candidate_only")
        self.assertEqual(report["status"], "UNAVAILABLE")
        self.assertIsNone(report["extrapolated_value"])
        self.assertAlmostEqual(report["observed_orders"][0], 2)

    def test_four_known_quadratic_levels_recover_limit_with_positive_GCI(self):
        report = assess_refinement(
            levels(), formal_order=2, order_tolerance=0.1, systematic_verified=True
        )
        self.assertEqual(report["status"], "PASS")
        self.assertAlmostEqual(report["extrapolated_value"], 2.0)
        self.assertAlmostEqual(report["absolute_GCI_fine"], 0.00125)

    def test_oscillation_unconverged_or_uncontrolled_grids_have_no_extrapolation(self):
        cases = [
            (levels(oscillatory=True), True, "FAIL"),
            (
                (replace(levels()[0], numerical_status="FAIL"), *levels()[1:]),
                True,
                "FAIL",
            ),
            (
                (replace(levels()[0], controls_sha256="b" * 64), *levels()[1:]),
                True,
                "UNAVAILABLE",
            ),
            (levels(), False, "UNAVAILABLE"),
        ]
        for study, verified, expected in cases:
            report = assess_refinement(
                study, formal_order=2, order_tolerance=0.1, systematic_verified=verified
            )
            self.assertEqual(report["status"], expected)
            self.assertIsNone(report["extrapolated_value"])

    def test_completed_execution_never_overrides_failed_or_missing_quality(self):
        for numerical in ("FAIL", "UNAVAILABLE"):
            report = quality_summary(
                setup="PASS", execution="PASS", numerical=numerical, experimental="PASS"
            )
            self.assertFalse(report["success_summary_allowed"])
            self.assertEqual(report["overall"], numerical)
        report = quality_summary(
            setup="PASS",
            execution="PASS",
            numerical="PASS",
            experimental="NOT_APPLICABLE",
        )
        self.assertEqual(report["overall"], "UNAVAILABLE")
        self.assertFalse(report["success_summary_allowed"])


if __name__ == "__main__":
    unittest.main()
