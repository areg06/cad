"""Actual saved mathematical candidates plus labelled synthetic lifecycle boundaries."""

import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.span_sweep import (
    _lock,
    cancel_sweep,
    create_sweep,
    inspect_sweep,
    run_sweep,
)
from aeroworkbench.domain.sweeps import ASSUMPTION, SpanSweep

ROOT = Path(__file__).resolve().parents[1]


class SpanSweepTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.source = self.path / "source"
        self.source.mkdir()
        for name in ("release.awb.json", "release.FCStd"):
            shutil.copy2(
                ROOT / "examples/release-v0.1/project" / name, self.source / name
            )
        self.manifest = self.source / "release.awb.json"

    def spec(self, spans=(900, 1100, 1300), cases=4, seconds=10):
        manifest = json.loads(self.manifest.read_text())
        data = json.loads(
            (ROOT / "benchmarks/performance/analytic-aircraft.json").read_text()
        )
        data["weight"]["weight_N"] = 25
        data["speeds_m_s"] = [20]
        data["stability"] = None
        return SpanSweep.from_dict(
            {
                "schema_version": 1,
                "source_manifest": manifest,
                "analysis_template": data,
                "spans_mm": list(spans),
                "case_budget": cases,
                "time_budget_s": seconds,
                "model_assumption": ASSUMPTION,
                "constraints": {
                    "required_lift_N": 25,
                    "max_shaft_power_W": 100,
                    "max_wing_loading_N_m2": 200,
                },
            }
        )

    def create(self, spec=None, name="study", prior=None):
        path = self.path / name
        create_sweep(path, spec or self.spec(), self.manifest, prior)
        return path

    def test_candidates_are_distinct_stable_and_preserve_source_geometry(self):
        spec = self.spec()
        before = spec.to_dict()
        first, inputs = spec.candidate(900)
        repeated, _ = spec.candidate(900)
        other, _ = spec.candidate(1100)
        self.assertEqual(first.to_dict(), repeated.to_dict())
        self.assertNotEqual(first.geometry.id, other.geometry.id)
        self.assertEqual(spec.to_dict(), before)
        self.assertAlmostEqual(inputs.to_dict()["geometry"]["area_m2"], 0.144)
        self.assertEqual(first.geometry.components[0].parameters.total_span_mm, 900)

    def test_actual_results_duplicates_failures_and_exact_resume_cache(self):
        path = self.create(self.spec((900, 900, 0), cases=3))
        summary = run_sweep(path)
        self.assertEqual(summary["status"], "complete")
        self.assertEqual(summary["configured_entries"], 3)
        self.assertEqual(summary["unique_candidates"], 2)
        self.assertEqual(summary["attempts_used"], 2)
        self.assertEqual(summary["failed_unique"], 1)
        self.assertEqual(len(summary["ranking"]), 1)
        accepted = next(p for p in summary["points"] if p["status"] == "completed")
        self.assertTrue(
            math.isclose(
                accepted["metrics"]["shaft_power_required_W"],
                (250 * 0.144 * 0.02 + 0.05 * 25**2 / (250 * 0.144)) * 20 / 0.8,
                abs_tol=1e-12,
            )
        )
        self.assertAlmostEqual(accepted["metrics"]["lift_N"], 25)
        again = run_sweep(path, resume=True)
        self.assertEqual(again["attempts_used"], 2)
        self.assertEqual(again["ranking"], summary["ranking"])
        self.assertFalse(summary["active_design_replaced"])
        failed = next(p for p in summary["points"] if p["status"] == "failed")
        self.assertTrue(
            (
                path / "cases" / failed["fingerprint"] / failed["attempt"] / "job.json"
            ).is_file()
        )

    def test_prestart_cancellation_and_public_resume(self):
        path = self.create(self.spec((900,), cases=1))
        cancel_sweep(path)
        stopped = run_sweep(path)
        self.assertEqual(stopped["status"], "cancelled")
        self.assertEqual(stopped["attempts_used"], 0)
        resumed = run_sweep(path, resume=True)
        self.assertEqual(resumed["status"], "complete")
        self.assertEqual(resumed["completed_unique"], 1)

    def test_synthetic_midcase_cancel_counts_against_cumulative_attempt_budget(self):
        path = self.create(self.spec((900,), cases=1))
        with patch(
            "aeroworkbench.adapters.span_sweep._child", return_value="cancelled"
        ):
            first = run_sweep(path)
        self.assertEqual(first["status"], "cancelled")
        self.assertEqual(first["attempts_used"], 1)
        resumed = run_sweep(path, resume=True)
        self.assertEqual(resumed["status"], "budget_exhausted")
        self.assertEqual(resumed["attempts_used"], 1)

    def test_case_budget_stops_later_points_and_cannot_reset_on_resume(self):
        path = self.create(self.spec((900, 1100), cases=1))
        first = run_sweep(path)
        self.assertEqual(first["completed_unique"], 1)
        self.assertEqual(first["status"], "budget_exhausted")
        resumed = run_sweep(path, resume=True)
        self.assertEqual(resumed["attempts_used"], 1)
        self.assertEqual(resumed["status"], "budget_exhausted")

    def test_synthetic_expired_active_time_prevents_child_launch(self):
        path = self.create(self.spec((900,), cases=1))
        with (
            patch(
                "aeroworkbench.adapters.span_sweep.time.monotonic",
                side_effect=[0, 100, 100],
            ),
            patch("aeroworkbench.adapters.span_sweep._child") as child,
        ):
            result = run_sweep(path)
        self.assertEqual(result["status"], "budget_exhausted")
        child.assert_not_called()

    def test_stale_original_source_blocks_execution_preserving_outputs(self):
        path = self.create(self.spec((900,), cases=1))
        run_sweep(path)
        self.manifest.write_text(self.manifest.read_text() + "\n")
        self.assertEqual(inspect_sweep(path)["freshness"], "stale_source_files")
        with self.assertRaisesRegex(ValueError, "source dependencies"):
            run_sweep(path, resume=True)

    def test_modified_result_or_geometry_is_not_a_cache_hit(self):
        path = self.create(self.spec((900,), cases=1))
        point = run_sweep(path)["points"][0]
        source = path / "cases" / point["fingerprint"] / "candidate-project.json"
        data = json.loads(source.read_text())
        data["geometry"]["components"][0]["parameters"]["total_span_mm"] = 901
        source.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "geometry changed"):
            inspect_sweep(path)

    def test_larger_studies_require_compatible_observed_cost(self):
        larger = self.spec((850, 900, 950, 1000, 1050), cases=5)
        with self.assertRaisesRegex(ValueError, "Measure"):
            self.create(larger, name="large-blocked")
        small = self.create(self.spec((900, 1100), cases=2), name="small")
        run_sweep(small)
        large = self.create(larger, name="large", prior=small)
        self.assertEqual(inspect_sweep(large)["unique_candidates"], 5)

    def test_tampered_saved_output_is_rejected_before_cache_reuse(self):
        path = self.create(self.spec((900,), cases=1))
        point = run_sweep(path)["points"][0]
        result = (
            path
            / "cases"
            / point["fingerprint"]
            / point["attempt"]
            / "study/results.json"
        )
        result.write_text(result.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "result bytes changed"):
            run_sweep(path, resume=True)

    def test_job_revision_metadata_is_bound_to_the_candidate(self):
        path = self.create(self.spec((900,), cases=1))
        point = run_sweep(path)["points"][0]
        job = path / "cases" / point["fingerprint"] / point["attempt"] / "job.json"
        data = json.loads(job.read_text())
        data["revision_id"] = "modified"
        job.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "job manifest"):
            inspect_sweep(path)

    def test_changed_operating_settings_do_not_reuse_an_existing_plan(self):
        path = self.create(self.spec((900,), cases=1))
        data = json.loads((path / "spec.json").read_text())
        data["analysis_template"]["speeds_m_s"] = [21]
        (path / "spec.json").write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "dependencies"):
            run_sweep(path)

    def test_ownership_lock_and_descendant_symlink_refuse(self):
        path = self.create(self.spec((900,), cases=1))
        with _lock(path):
            with self.assertRaisesRegex(ValueError, "Another runner"):
                run_sweep(path)
        (path / "cases" / "foreign").symlink_to(self.source, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Linked"):
            inspect_sweep(path)

    def test_missing_explicit_model_assumption_or_lift_constraint_refuses(self):
        for name, value in (
            ("model_assumption", "recomputed_CFD"),
            ("case_budget", True),
        ):
            data = self.spec().to_dict()
            data[name] = value
            with self.assertRaises(ValueError):
                SpanSweep.from_dict(data)
        data = self.spec().to_dict()
        data["constraints"]["required_lift_N"] = 1
        with self.assertRaises(ValueError):
            SpanSweep.from_dict(data)
