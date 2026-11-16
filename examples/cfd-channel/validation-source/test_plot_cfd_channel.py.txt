"""Portable synthetic study/archival checks; no Matplotlib, GUI or CFD engine."""

import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "channel_plot_script", ROOT / "scripts/plot_cfd_channel.py"
)
channel = importlib.util.module_from_spec(spec)
before_import = set(sys.modules)
spec.loader.exec_module(channel)
IMPORTS_ADDED = set(sys.modules) - before_import
PLAN_RAW = (ROOT / "benchmarks/su2-bump-reference/assessment-plan.json").read_bytes()
PLAN = json.loads(PLAN_RAW)


def synthetic_cases():
    """Invented Cp=1+2h² values, not computed channel results."""
    cases = []
    for name, h in zip(channel.NAMES, (0.08, 0.04, 0.02, 0.01, 0.01)):
        cases.append(
            {
                "name": name,
                "data": {
                    "controls": {"representative_h_m": h},
                    "fixed_apex": {"value": 1 + 2 * h * h},
                    "steady_assessment": {"status": "PASS"},
                },
            }
        )
    cases[-1]["data"]["fixed_apex"]["value"] += 1e-7
    return cases


def assess(cases, **changes):
    options = {
        "controls_verified": True,
        "controls_id": "a" * 64,
        "domain_verified": True,
    } | changes
    return channel.assess_cases(cases, PLAN, **options)


class ChannelPlotPreparationTests(unittest.TestCase):
    def test_archived_runner_is_verified_without_requiring_current_CLI_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "execution-source"
            folder.mkdir()
            source, runner = b"SYNTHETIC historical source", b"SYNTHETIC old runner"
            (folder / "adapters--example.py.txt").write_bytes(source)
            (folder / "runner.py.txt").write_bytes(runner)
            source_sha = channel.file_digest(folder / "adapters--example.py.txt", 1024)[
                1
            ]
            runner_sha = channel.file_digest(folder / "runner.py.txt", 1024)[1]
            run = {
                "execution_sources_before": {"adapters/example.py": source_sha},
                "execution_sources_after": {"adapters/example.py": source_sha},
                "runner_sha256": runner_sha,
            }
            self.assertEqual(
                channel.verify_saved_sources(root, run)["runner_sha256"], runner_sha
            )
            (folder / "runner.py.txt").write_bytes(runner + b"CHANGED")
            with self.assertRaisesRegex(ValueError, "Historical runner"):
                channel.verify_saved_sources(root, run)

    def test_imports_are_portable_and_history_uses_named_inner_iteration(self):
        self.assertFalse(
            any(k.startswith(("matplotlib", "FreeCAD")) for k in IMPORTS_ADDED)
        )
        case = {
            "history": [
                {"Time_Iter": 0, "Outer_Iter": 0, "Inner_Iter": i, "rms[Rho]": -i - 1}
                for i in range(4)
            ]
        }
        self.assertEqual(channel.history_series(case), ([0, 1, 2, 3], [-1, -2, -3, -4]))

    def test_failed_coarse_level_refuses_extrapolation_but_domain_is_independent(self):
        cases = synthetic_cases()
        cases[0]["data"]["steady_assessment"]["status"] = "FAIL"
        result = assess(cases)
        self.assertEqual(result["refinement"]["status"], "FAIL")
        self.assertEqual(result["refinement"]["classification"], "unconverged_level")
        self.assertIsNone(result["refinement"]["extrapolated_value"])
        self.assertEqual(result["domain_sensitivity"]["status"], "PASS")

    def test_conditional_synthetic_order_and_domain_guard_do_not_grant_physical_pass(
        self,
    ):
        result = assess(synthetic_cases())
        self.assertEqual(result["refinement"]["status"], "PASS")
        self.assertAlmostEqual(result["refinement"]["extrapolated_value"], 1)
        self.assertEqual(result["refinement"]["physical_validation"], "not_validated")
        no_geometry_audit = assess(synthetic_cases(), domain_verified=False)
        self.assertEqual(
            no_geometry_audit["domain_sensitivity"]["status"], "UNAVAILABLE"
        )

    def test_missing_cases_unresolved_difference_and_domain_failure_are_explicit(self):
        cases = synthetic_cases()
        cases[-1]["data"] = None
        self.assertEqual(
            assess(cases)["domain_sensitivity"]["classification"], "incomplete_cohort"
        )
        self.assertEqual(assess(cases)["refinement"]["status"], "UNAVAILABLE")
        cases = synthetic_cases()
        for case in cases:
            case["data"]["fixed_apex"]["value"] = 1
        self.assertEqual(
            assess(cases)["refinement"]["classification"], "Cp_differences_unresolved"
        )
        cases = synthetic_cases()
        cases[-1]["data"]["fixed_apex"]["value"] += 0.001
        self.assertEqual(assess(cases)["domain_sensitivity"]["status"], "FAIL")

    def test_unfinished_or_unregistered_study_is_refused_without_plotting(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "study.json").write_text('{"status":"not_completed"}')
            with self.assertRaisesRegex(ValueError, "unfinished"):
                channel.load_cohort(root)
            (root / "assessment-plan.json").write_bytes(PLAN_RAW)
            (root / "study.json").write_text(
                json.dumps(
                    {
                        "status": "FAIL",
                        "assessment_plan_sha256": channel.ASSESSMENT_SHA256,
                        "cases": [{"name": "../escape"}],
                    }
                )
            )
            with self.assertRaisesRegex(ValueError, "ordered case"):
                channel.load_cohort(root)

    def test_cached_case_tampering_is_rejected_before_using_its_values(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run = {"job_id": "11111111-1111-4111-8111-111111111111"}
            (root / "stride-16").mkdir()
            (root / "stride-16/run.json").write_text(json.dumps(run))
            (root / "assessment-plan.json").write_bytes(PLAN_RAW)
            (root / "study.json").write_text(
                json.dumps(
                    {
                        "status": "FAIL",
                        "assessment_plan_sha256": channel.ASSESSMENT_SHA256,
                        "cases": [
                            {
                                "name": "stride-16",
                                "execution": run,
                                "data": {"Cp": "TAMPERED"},
                            }
                        ],
                    }
                )
            )
            accepted = SimpleNamespace(
                error="",
                record={"state": "completed"},
                spec=SimpleNamespace(adapter_id="su2.supplied_bump2d"),
                data={"Cp": "SYNTHETIC unchanged accepted value"},
            )
            with (
                patch.object(channel, "verify_saved_sources", return_value={}),
                patch.object(channel, "load_cfd_study", return_value=accepted),
            ):
                with self.assertRaisesRegex(ValueError, "Cached channel data"):
                    channel.load_cohort(root)


class ChannelArchiveTests(unittest.TestCase):
    def test_archive_preserves_manifests_and_source_and_excludes_released_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "SYNTHETIC-source"
            source.mkdir()
            (source / "manifest.json").write_text('{"SYNTHETIC":true}\n')
            (source / "owner.lock").write_bytes(b"")
            (source / "history.csv").write_text("SYNTHETIC not a solver output\n")
            before = channel.source_manifest(source)
            report = channel.archive_cohort(source, root / "archive")
            self.assertEqual(before, channel.source_manifest(source))
            self.assertEqual(report["excluded_released_owner_locks"], ["owner.lock"])
            self.assertEqual(
                (source / "manifest.json").read_bytes(),
                (root / "archive/manifest.json").read_bytes(),
            )
            self.assertFalse((root / "archive/owner.lock").exists())
            with self.assertRaises(ValueError):
                channel.archive_cohort(source, source / "nested")
            with self.assertRaises(FileExistsError):
                channel.archive_cohort(source, root / "archive")

    def test_archive_refuses_linked_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "target").write_text("SYNTHETIC")
            (root / "link").symlink_to(root / "target")
            with self.assertRaisesRegex(ValueError, "symlink"):
                channel.source_manifest(root)

    def test_archive_only_route_never_imports_or_calls_Matplotlib(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output = root / "SYNTHETIC-study", root / "archive"
            source.mkdir()
            (source / "study.json").write_text('{"status":"FAIL","SYNTHETIC":true}')
            unavailable = {
                "status": "UNAVAILABLE",
                "classification": "incomplete_cohort",
            }
            model = {
                "directory": source,
                "saved": {"status": "FAIL"},
                "cases": [
                    {"name": n, "execution": "UNRUN", "data": None}
                    for n in channel.NAMES
                ],
                "controls_verified": False,
                "domain_audit": {"passed": False},
                "refinement": copy.deepcopy(unavailable),
                "domain_sensitivity": copy.deepcopy(unavailable),
            }
            with (
                patch(
                    "sys.argv",
                    [
                        "plot_cfd_channel",
                        "--study",
                        str(source),
                        "--output-dir",
                        str(output),
                        "--archive-only",
                    ],
                ),
                patch.object(channel, "load_cohort", return_value=model),
                patch.object(channel, "render") as render,
            ):
                channel.main()
            render.assert_not_called()
            provenance = json.loads((output / "plot-provenance.json").read_text())
            self.assertEqual(provenance["matplotlib"], "NOT_IMPORTED_ARCHIVE_ONLY")
            self.assertTrue((output / "raw/current/study.json").is_file())


if __name__ == "__main__":
    unittest.main()
