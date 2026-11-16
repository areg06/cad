"""SYNTHETIC runner contracts and DAT fixtures only; no native engine launch."""

import copy
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_calculix_beam_data import synthetic_dat

from aeroworkbench.adapters.calculix_beam import capture_case, verify_case
from aeroworkbench.adapters.calculix_runtime import CalculixBinary
from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.workers.calculix_beam import process_results

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "beam_runner", ROOT / "scripts/check_structural_beam.py"
)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


def observed():
    return {
        "pid": 999991,
        "exit_code": 0,
        "status": "executed_not_yet_numerically_validated",
        "pressure_flags_seen": [1],
        "memory_stop_threshold_bytes": 536870912,
        "memory_hard_cap": False,
        "elapsed_s": 0.1,
        "max_sampled_rss_bytes": 1024,
        "max_sampled_footprint_bytes": 2048,
        "process_child_lifetime_max_rss_bytes": 4096,
    }


def passing_case():
    return {
        "status": "PASS",
        "native_execution": observed(),
        "sources_unchanged": True,
        "pressure_after": 1,
        "cleanup": {"status": "PASS"},
    }


class StructuralRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def accepted_fixture(self):
        """SYNTHETIC accepted transport, fake process metadata and beam-theory DAT."""
        with patch.object(CalculixBinary, "verify_file"):
            spec, sources = capture_case(
                self.root / "capture",
                RUNNER.binary(),
                ROOT / "benchmarks/structural-beam",
                "coarse",
            )
            args = verify_case(spec, self.root / "capture")
        job = self.root / "saved"
        inputs, work, artifacts = (job / n for n in ("inputs", "work", "artifacts"))
        for directory in (inputs, work, artifacts):
            directory.mkdir(parents=True)
        for name, source in sources.items():
            shutil.copyfile(source, inputs / name)
        binary, beam, material, mesh, force, settings, input_report = args
        shutil.copyfile(inputs / "beam.inp", work / "beam.inp")
        (work / "beam.dat").write_bytes(synthetic_dat(mesh, beam, material))
        (work / "solver.log").write_text("SYNTHETIC: CalculiX Version 2.23\n")
        write_json(work / "simulation-monitor.json", observed())
        write_json(work / "solver-process.json", {"pid": 999991, "pgid": 999992})
        write_json(work / "input-verification.json", input_report)
        result = process_results(
            spec,
            binary,
            beam,
            material,
            mesh,
            force,
            settings,
            input_report,
            work,
            observed(),
        )
        for item in result["artifacts"]:
            shutil.copyfile(work / item["name"], artifacts / item["name"])
        receipt = {
            key: result[key]
            for key in (
                "schema_version",
                "job_id",
                "fingerprint",
                "data_class",
                "physical_validation",
                "values",
                "artifacts",
                "label",
            )
        }
        receipt.update(
            provenance=spec.to_dict(),
            execution={"status": "completed"},
            numerical_checks={
                **result["numerical_checks"],
                "authority": "adapter_report",
            },
            engineering_validity="not_established",
        )
        write_json(job / "result.json", receipt)
        write_json(job / "spec.json", spec.to_dict())
        write_json(
            job / "record.json",
            {
                "state": "completed",
                "spec": spec.to_dict(),
                "fingerprint": spec.fingerprint,
                "result_sha256": RUNNER._hash((job / "result.json").read_bytes()),
            },
        )
        return job

    def test_synthetic_saved_dat_reparsed_without_current_execution_source_guard(self):
        job = self.accepted_fixture()
        with patch.object(
            RUNNER,
            "implementation_hashes",
            side_effect=AssertionError("must not inspect current code"),
        ):
            value = RUNNER.load_accepted(job)
        self.assertEqual(value["assessment"]["status"], "PASS")
        self.assertEqual(value["assessment"]["physical_validation"], "not_validated")

    def test_synthetic_raw_artifact_tamper_refused(self):
        job = self.accepted_fixture()
        with (job / "artifacts/beam.dat").open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            RUNNER.load_accepted(job)

    def test_rehashed_cached_green_assessment_cannot_override_raw_dat(self):
        job = self.accepted_fixture()
        path = job / "artifacts" / RUNNER.MAIN
        data = read_json(path)
        data["assessment"]["tip_EB_relative_error"] = 0.123
        write_json(path, data)
        receipt = read_json(job / "result.json")
        for entry in receipt["artifacts"]:
            if entry["name"] == RUNNER.MAIN:
                entry.update(
                    bytes=path.stat().st_size, sha256=RUNNER._hash(path.read_bytes())
                )
        write_json(job / "result.json", receipt)
        record = read_json(job / "record.json")
        record["result_sha256"] = RUNNER._hash((job / "result.json").read_bytes())
        write_json(job / "record.json", record)
        with self.assertRaisesRegex(ValueError, "independently parsed DAT"):
            RUNNER.load_accepted(job)

    def test_prospective_plan_requires_explicit_hash_and_unchanged_gates(self):
        path = self.root / "plan.json"
        data = RUNNER.prospective_plan()
        write_json(path, data)
        RUNNER.verify_plan(path, RUNNER._hash(path.read_bytes()))
        with self.assertRaisesRegex(ValueError, "Explicit reviewed"):
            RUNNER.verify_plan(None, None)
        data["expansion_gate"]["native_elapsed_strictly_below_s"] = 100
        write_json(path, data)
        with self.assertRaisesRegex(ValueError, "prospective study policy changed"):
            RUNNER.verify_plan(path, RUNNER._hash(path.read_bytes()))

    def test_expansion_gate_is_strict_and_missing_metrics_never_admit(self):
        self.assertTrue(RUNNER.expansion_allowed(passing_case()))
        for field, value in (
            ("max_sampled_rss_bytes", RUNNER.MEMORY_BYTES * 0.75),
            ("elapsed_s", 90),
            ("pressure_flags_seen", [1, 2]),
        ):
            case = passing_case()
            case["native_execution"][field] = value
            with self.subTest(field=field):
                self.assertFalse(RUNNER.expansion_allowed(case))
        for field in ("status", "cleanup", "sources_unchanged"):
            case = passing_case()
            del case[field]
            self.assertFalse(RUNNER.expansion_allowed(case))

    def test_failed_or_unrun_positive_cannot_green_study(self):
        assessment = {
            "tip_area_average_displacement_z_m": -0.000125,
            "tip_EB_relative_error": 0.001,
            "stress": {
                "native_region_relative_RMS_error": 0.001,
                "fixed_physical_probes": [{"relative_error": 0.001}] * 2,
            },
        }
        cases = [
            {
                "level": level,
                "execution": passing_case(),
                "data": {
                    "controls": {
                        "same": True,
                        "adapter_version": "2",
                        "mesh_family_sha256": "f" * 64,
                    },
                    "acceptance_eligible": True,
                    "assessment": assessment,
                },
            }
            for level in RUNNER.LEVELS
        ]
        negatives = [
            {"mode": mode, "status": "PASS"}
            for mode in ("underconstrained", "missing_material")
        ]
        with patch.object(RUNNER, "MESH_FAMILY_SHA256", "f" * 64):
            self.assertEqual(RUNNER.assess_study(cases, negatives)["status"], "PASS")
        for mutation in (
            "failed",
            "unrun",
            "changed_controls",
            "missing_negative",
            "legacy_coarse_scalar_pass",
            "wrong_family_pin",
            "duplicate_level",
        ):
            changed, neg = copy.deepcopy(cases), copy.deepcopy(negatives)
            if mutation == "failed":
                changed[0]["execution"]["status"] = "FAIL"
            elif mutation == "unrun":
                changed.pop()
            elif mutation == "changed_controls":
                changed[1]["data"]["controls"] = {"different": True}
            elif mutation == "legacy_coarse_scalar_pass":
                changed[0]["data"]["acceptance_eligible"] = False
                changed[0]["data"]["controls"]["adapter_version"] = "1"
            elif mutation == "wrong_family_pin":
                changed[0]["data"]["controls"]["mesh_family_sha256"] = "0" * 64
            elif mutation == "duplicate_level":
                changed[0]["level"] = "medium"
            else:
                neg.pop()
            with (
                self.subTest(mutation=mutation),
                patch.object(RUNNER, "MESH_FAMILY_SHA256", "f" * 64),
            ):
                self.assertEqual(RUNNER.assess_study(changed, neg)["status"], "FAIL")

    def test_v2_family_requires_pinned_erratum_and_v1_uses_frozen_original_levels(self):
        proposal = read_json(ROOT / "benchmarks/structural-beam/proposal.json")
        inputs = self.root / "profile-inputs"
        inputs.mkdir()
        raw = b"SYNTHETIC family pin fixture; no numerical data\n"
        (inputs / "mesh-family-erratum.json").write_bytes(raw)
        checksum = RUNNER._hash(raw)
        settings = {"level": "coarse", "mesh_family_sha256": checksum}
        with patch.object(RUNNER, "MESH_FAMILY_SHA256", checksum):
            levels, profile = RUNNER.saved_profile(
                SimpleNamespace(adapter_version="2"), settings, proposal, inputs
            )
            self.assertEqual(levels["coarse"], (20, 2, 2))
            self.assertEqual(levels["medium"], (30, 3, 3))
            self.assertTrue(profile["acceptance_eligible"])
            with self.assertRaisesRegex(ValueError, "mesh-family erratum"):
                RUNNER.saved_profile(
                    SimpleNamespace(adapter_version="2"),
                    {**settings, "mesh_family_sha256": "0" * 64},
                    proposal,
                    inputs,
                )
        original, legacy = RUNNER.saved_profile(
            SimpleNamespace(adapter_version="1"), {"level": "coarse"}, proposal, inputs
        )
        self.assertEqual(original["coarse"], (10, 1, 1))
        self.assertEqual(original["medium"], (20, 2, 2))
        self.assertEqual(legacy["status"], "UNAVAILABLE")
        self.assertFalse(legacy["acceptance_eligible"])
        self.assertIn("UNSAFE", legacy["qualification"])

    def test_preflight_warning_cannot_call_capture_or_manager(self):
        with (
            patch.object(RUNNER, "verify_plan"),
            patch.object(RUNNER, "memory_pressure_flag", return_value=2),
            patch.object(RUNNER, "capture_case") as capture,
            patch.object(RUNNER, "JobManager") as manager,
        ):
            report, data = RUNNER.run_case(self.root / "blocked", "coarse")
        self.assertEqual(report["status"], "FAIL")
        self.assertIsNone(data)
        capture.assert_not_called()
        manager.assert_not_called()

    def test_failed_worker_cause_retained_without_loading_missing_accepted_result(self):
        job = self.root / "failed-native-parser"
        (job / "work").mkdir(parents=True)
        write_json(
            job / "work/worker-error.json",
            {
                "error_type": "ValueError",
                "error": "DAT data before a known requested header",
            },
        )
        for state in ("failed", "timed_out", "cancelled", "interrupted"):
            write_json(
                job / "record.json", {"state": state, "reason": "adapter_exit_1"}
            )
            with (
                self.subTest(state=state),
                patch.object(RUNNER, "load_accepted") as accepted,
            ):
                summary, data = RUNNER.normal_case_outcome(job)
            accepted.assert_not_called()
            self.assertIsNone(data)
            self.assertEqual(summary["status"], "FAIL")
            self.assertEqual(summary["state"], state)
            self.assertEqual(summary["terminal_reason"], "adapter_exit_1")
            self.assertEqual(summary["error_type"], "ValueError")
            self.assertEqual(
                summary["error"], "DAT data before a known requested header"
            )
            self.assertFalse((job / "result.json").exists())

    def test_fresh_cleanup_queries_only_and_never_signals_persisted_pids(self):
        job = self.root / "cleanup"
        job.mkdir()
        write_json(
            job / "record.json",
            {"owner": {"supervisor_pid": 999992, "adapter_pid": 999993}},
        )
        gone = subprocess.CompletedProcess([], 1, "", "")
        with (
            patch.object(RUNNER.subprocess, "run", return_value=gone) as query,
            patch("os.kill") as kill,
            patch("os.killpg") as killpg,
        ):
            result = RUNNER.fresh_cleanup(job)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(query.call_count, 3)
        kill.assert_not_called()
        killpg.assert_not_called()
        alive = subprocess.CompletedProcess([], 0, "999992\n", "")
        with patch.object(RUNNER.subprocess, "run", return_value=alive):
            self.assertEqual(RUNNER.fresh_cleanup(job)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
