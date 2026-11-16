"""Independent arithmetic/reference, refusal and immutable-study checks."""

import copy
import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters import preliminary_study
from aeroworkbench.adapters.preliminary_study import load_study, read_inputs, save_study
from aeroworkbench.domain.performance import StudyInputs, evaluate, freshness

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "benchmarks/performance"


def fixture(name="analytic-aircraft.json"):
    return json.loads((REFERENCE / name).read_text())


def calculate(data):
    return evaluate(StudyInputs.from_dict(data))


def power(result, index=1):
    return result["studies"]["level_balance"]["points"][index]["prediction"]


class PerformanceFormulaTests(unittest.TestCase):
    def test_independent_worked_force_and_power_example(self):
        data = fixture()
        result = calculate(data)
        expected = json.loads(
            (REFERENCE / "independent-worked-examples.json").read_text()
        )["separate_analytic_performance_case"]["expected"]
        self.assertEqual(result["studies"]["wing_loading"]["wing_loading_N_m2"], 50)
        row = power(result)
        for key in (
            "drag_N",
            "propulsive_power_required_W",
            "shaft_power_required_W",
            "propulsive_power_available_W",
        ):
            self.assertAlmostEqual(row[key], expected[key], places=12)
        # Independent force route D/W=CD/CL (not the q*S route under test).
        self.assertAlmostEqual(row["drag_N"], 100 * 0.022 / 0.2, places=12)
        self.assertAlmostEqual(row["excess_propulsive_power_W"], 20, places=12)
        self.assertEqual(row["pitch_trim"], "NOT_ASSESSED")
        self.assertEqual(row["stall_assessment"], "NOT_ASSESSED_NO_CLMAX")
        self.assertEqual(result["physical_validation"], "not_validated")

    def test_insufficient_power_is_not_trim_or_feasibility_success(self):
        d = fixture()
        for row in d["propulsion"]["points"]:
            row["shaft_power_W"] = 250
        row = power(calculate(d))
        self.assertAlmostEqual(row["excess_propulsive_power_W"], -20, places=12)
        self.assertFalse(row["force_power_feasible"])
        self.assertEqual(row["pitch_trim"], "NOT_ASSESSED")

    def test_declared_linear_power_and_efficiency_interpolation(self):
        d = fixture()
        d["propulsion"]["points"] = [
            {"speed_m_s": 10, "shaft_power_W": 200, "efficiency": 0.6},
            {"speed_m_s": 30, "shaft_power_W": 400, "efficiency": 1.0},
        ]
        row = power(calculate(d))
        self.assertEqual(row["shaft_power_available_W"], 300)
        self.assertEqual(row["propeller_efficiency"], 0.8)
        self.assertEqual(row["propulsive_power_available_W"], 240)

    def test_each_flow_coefficient_and_propulsion_bound_prevents_extrapolation(self):
        original = fixture()
        result = calculate(original)["studies"]["level_balance"]["points"]
        self.assertEqual(result[2]["status"], "CALCULATED")  # inclusive30m/s
        for row in result[3:]:
            self.assertEqual(row["status"], "OUT_OF_ENVELOPE")
            self.assertIsNone(row["prediction"])
            self.assertTrue(row["extrapolation"])
        for key, value in (
            ("Mach_max", 0.1),
            ("Re_min", 1.5e6),
            ("alpha_max_rad", 0.01),
            ("speed_min_m_s", 25),
        ):
            with self.subTest(bound=key):
                d = copy.deepcopy(original)
                d["aerodynamics"][key] = value
                self.assertIsNone(power(calculate(d)))
        d = copy.deepcopy(original)
        d["propulsion"]["points"][0]["speed_m_s"] = 21
        self.assertIsNone(power(calculate(d)))

    def test_missing_inputs_remain_explicit_and_do_not_poison_independent_subset(self):
        d = fixture()
        d["propulsion"] = None
        result = calculate(d)["studies"]
        self.assertEqual(result["wing_loading"]["status"], "CALCULATED")
        self.assertEqual(result["level_balance"]["missing"], ["propulsion"])
        self.assertIsNone(result["level_balance"]["prediction"])
        self.assertEqual(result["stall_speed"]["missing"], ["cl_max"])
        self.assertEqual(result["cg_sensitivity"]["missing"], ["stability"])

    def clmax(self):
        return {
            "scope": "complete_aircraft_fixed_configuration",
            "CL_max": 1.6,
            "justification": "Chosen mathematical maximum for a formula/refusal test",
            "Re_min": 1e5,
            "Re_max": 2e6,
            "Mach_max": 0.3,
            "source": fixture()["weight"]["source"],
        }

    def test_stall_needs_justified_aircraft_maximum_and_its_own_flow_range(self):
        d = fixture()
        self.assertEqual(
            calculate(d)["studies"]["stall_speed"]["status"], "MISSING_INPUTS"
        )
        d["cl_max"] = self.clmax()
        result = calculate(d)["studies"]["stall_speed"]
        self.assertAlmostEqual(
            result["prediction"]["speed_m_s"], math.sqrt(50), places=12
        )
        d["cl_max"]["Re_min"] = 1e6
        result = calculate(d)["studies"]["stall_speed"]
        self.assertEqual(result["status"], "OUT_OF_ENVELOPE")
        self.assertIsNone(result["prediction"])
        for bad in ("isolated_airfoil", "wing_only"):
            d["cl_max"]["scope"] = bad
            with self.assertRaises(ValueError):
                calculate(d)

    def test_available_CLmax_also_bounds_power_and_invalidates_it(self):
        d = fixture()
        initial = calculate(d)
        d["cl_max"] = self.clmax()
        d["cl_max"]["CL_max"] = 0.1
        self.assertIsNone(power(calculate(d)))
        statuses = freshness(initial, StudyInputs.from_dict(d))
        self.assertEqual(statuses["level_balance"], "stale")
        self.assertEqual(statuses["stall_speed"], "stale")
        self.assertEqual(statuses["wing_loading"], "current_declared_inputs")


class DocumentedStaticReferenceTests(unittest.TestCase):
    def test_mit_source_dimensional_derivatives_and_independent_CG_moment_route(self):
        d = fixture("mit-b747-local.json")
        s = d["stability"]
        # Published MIT dimensional source constants, not copied derived adapter values.
        rho, u, area, chord, zw, mw = 0.3045, 235.9, 511, 8.324, -90300, -156300
        q = rho * u * u / 2
        self.assertAlmostEqual(s["CZ_alpha_per_rad"], zw * u / (q * area), places=12)
        self.assertAlmostEqual(
            s["Cm_alpha_per_rad"], mw * u / (q * area * chord), places=12
        )
        cg = calculate(d)["studies"]["cg_sensitivity"]
        self.assertAlmostEqual(cg["neutral_point_h"], mw / (chord * zw), places=12)
        self.assertAlmostEqual(
            cg["neutral_point_m_aft_declared_origin"], mw / zw, places=12
        )
        for row in cg["points"][:3]:
            h = row["h"]
            expected = (mw - h * chord * zw) * u / (q * area * chord)
            self.assertAlmostEqual(
                row["prediction"]["Cm_alpha_per_rad"], expected, places=12
            )
        self.assertEqual(cg["reference_Mach"], 0.8)
        self.assertIn("unknown", cg["origin_description"])
        self.assertIn("no absolute MAC-LE", cg["scope"])

    def test_neutral_unstable_and_outside_CG_queries_remain_distinct(self):
        d = fixture("mit-b747-local.json")
        cg = calculate(d)["studies"]["cg_sensitivity"]
        predictions = cg["points"]
        self.assertEqual(
            predictions[0]["prediction"]["longitudinal_fixed_control_static"], "stable"
        )
        self.assertEqual(
            predictions[3]["prediction"]["longitudinal_fixed_control_static"], "neutral"
        )
        self.assertEqual(
            predictions[4]["prediction"]["longitudinal_fixed_control_static"],
            "unstable",
        )
        self.assertIsNone(predictions[5]["prediction"])
        d["stability"]["cg_max_h"] = 0.1
        cg = calculate(d)["studies"]["cg_sensitivity"]
        self.assertIsNone(cg["neutral_point_h"])
        self.assertEqual(cg["neutral_point_status"], "OUT_OF_ENVELOPE")

    def test_MIT_reference_never_acquires_missing_performance_inputs(self):
        result = calculate(fixture("mit-b747-local.json"))["studies"]
        self.assertEqual(result["cg_sensitivity"]["status"], "CALCULATED")
        for name in ("wing_loading", "level_balance", "stall_speed"):
            self.assertEqual(result[name]["status"], "MISSING_INPUTS")
            self.assertIsNone(result[name]["prediction"])


class PreliminaryBoundaryTests(unittest.TestCase):
    def test_units_frames_finiteness_provenance_and_scope_are_strict(self):
        original = fixture()
        changes = [
            lambda d: d.update(units="imperial"),
            lambda d: d["conventions"].update(alpha_unit="deg"),
            lambda d: d["conventions"].update(moment_axes="body_FRD"),
            lambda d: d["weight"].update(weight_N=True),
            lambda d: d["weight"].update(weight_N=-10),
            lambda d: d["weight"].update(weight_N=float("nan")),
            lambda d: d["geometry"].update(area_m2=0),
            lambda d: d["weight"]["source"].update(reference=""),
            lambda d: d["aerodynamics"].update(scope="wing_only"),
            lambda d: d.update(speeds_m_s=[20] * 17),
            lambda d: d.update(cg_h=[0, 0]),
            lambda d: d.update(unexpected=True),
        ]
        for mutate in changes:
            with self.subTest(change=changes.index(mutate)):
                d = copy.deepcopy(original)
                mutate(d)
                with self.assertRaises((TypeError, ValueError)):
                    StudyInputs.from_dict(d)

    def test_capture_is_immutable_and_dependency_freshness_is_selective(self):
        d = fixture()
        captured = StudyInputs.from_dict(d)
        result = evaluate(captured)
        original_hash = captured.sha256
        d["weight"]["weight_N"] = 101
        self.assertEqual(captured.sha256, original_hash)
        statuses = freshness(result, StudyInputs.from_dict(d))
        self.assertEqual(
            statuses,
            {
                "wing_loading": "stale",
                "level_balance": "stale",
                "cg_sensitivity": "current_declared_inputs",
                "stall_speed": "stale",
            },
        )
        d["geometry_revision_id"] = "00000000-0000-0000-0000-000000000001"
        self.assertTrue(
            all(
                s == "stale"
                for s in freshness(result, StudyInputs.from_dict(d)).values()
            )
        )
        self.assertTrue(
            all(s == "unknown_stale" for s in freshness(result, None).values())
        )
        restored = StudyInputs.from_dict(fixture())
        self.assertTrue(
            all(
                s == "current_declared_inputs"
                for s in freshness(result, restored).values()
            )
        )

    def test_saved_replay_and_declared_current_input_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "study"
            inputs = StudyInputs.from_dict(fixture())
            save_study(p, inputs)
            self.assertEqual(read_inputs(p / "inputs.json"), inputs)
            self.assertTrue(
                all(
                    s == "current_declared_inputs"
                    for s in load_study(p, inputs)["freshness"].values()
                )
            )
            self.assertTrue(
                all(s == "unknown_stale" for s in load_study(p)["freshness"].values())
            )
            with self.assertRaises(FileExistsError):
                save_study(p, inputs)

    def test_rehashed_wrong_result_does_not_pass_algebra_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "study"
            save_study(p, StudyInputs.from_dict(fixture()))
            r = json.loads((p / "results.json").read_text())
            r["studies"]["wing_loading"]["wing_loading_N_m2"] = 51
            (p / "results.json").write_text(json.dumps(r))
            record = json.loads((p / "record.json").read_text())
            record["result_file_sha256"] = hashlib.sha256(
                (p / "results.json").read_bytes()
            ).hexdigest()
            (p / "record.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "algebra replay"):
                load_study(p)

    def test_changed_frozen_source_or_incomplete_record_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "study"
            save_study(p, StudyInputs.from_dict(fixture()))
            (p / "source/domain/performance.py.txt").write_text("changed")
            with self.assertRaisesRegex(ValueError, "implementation"):
                load_study(p)
            (p / "record.json").unlink()
            with self.assertRaises(ValueError):
                load_study(p)

    def test_source_change_during_evaluation_never_publishes_a_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "sources"
            for name in preliminary_study.SOURCES:
                dest = sources / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes((preliminary_study.SOURCE_ROOT / name).read_bytes())

            def changed(inputs):
                result = evaluate(inputs)
                (sources / "domain/performance.py").write_text(
                    "changed during calculation"
                )
                return result

            with (
                patch.object(preliminary_study, "SOURCE_ROOT", sources),
                patch.object(preliminary_study, "evaluate", side_effect=changed),
            ):
                with self.assertRaisesRegex(ValueError, "changed during"):
                    save_study(root / "study", StudyInputs.from_dict(fixture()))
            self.assertFalse((root / "study/record.json").exists())

    def test_geometry_digest_change_invalidates_even_with_same_revision_and_scalars(
        self,
    ):
        d = fixture()
        result = calculate(d)
        d["geometry"]["source_geometry_sha256"] = "f" * 64
        self.assertTrue(
            all(
                s == "stale"
                for s in freshness(result, StudyInputs.from_dict(d)).values()
            )
        )


if __name__ == "__main__":
    unittest.main()
