"""Recorded-real result parsing, fault injections and view-only contract checks."""

import copy
import json
import shutil
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path

from aeroworkbench.adapters.analysis_results import (
    comparison,
    describe,
    discover,
    downsample,
    load_study,
    settings_status,
    source_status,
)
from aeroworkbench.domain.jobs import canonical

ROOT = Path(__file__).resolve().parents[1]
WING = ROOT / "examples/vspaero/project"
AIRFOIL = ROOT / "examples/airfoil-analysis/underiterated-4412"


class AnalysisResultsTests(unittest.TestCase):
    def test_recorded_real_success_and_failed_points_are_distinct(self):
        wing, airfoil = load_study(WING), load_study(AIRFOIL)
        self.assertEqual((wing.error, airfoil.error), ("", ""))
        self.assertEqual(wing.result["numerical_checks"]["status"], "not_run")
        self.assertEqual(airfoil.state, "completed")
        self.assertEqual(airfoil.result["numerical_checks"]["status"], "failed")
        rows = comparison([airfoil])[0]["rows"]
        self.assertEqual(len(rows), 7)
        self.assertEqual([r["status"] for r in rows[:3]], ["nonconverged"] * 3)
        self.assertTrue(all(v is None for r in rows[:3] for v in r["values"].values()))
        self.assertEqual(rows[3]["values"]["cl"], 0.8066)
        self.assertIn("Aircraft parasite drag: unavailable", describe(wing, "snapshot"))

    def test_corruption_incomplete_and_failed_execution_have_no_numeric_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / "case"
            shutil.copytree(WING, case)
            (case / "artifacts/model.polar").write_text("injected corruption")
            study = load_study(case)
            self.assertIn("hash mismatch", study.error)
            self.assertIsNone(study.data)
            shutil.copy2(WING / "artifacts/model.polar", case / "artifacts/model.polar")
            (case / "result.json").unlink()
            self.assertTrue(load_study(case).error)
            record = json.loads((case / "record.json").read_text())
            for state in (
                "failed",
                "cancelled",
                "timed_out",
                "interrupted",
                "queued",
                "running",
            ):
                record["state"] = state
                (case / "record.json").write_text(canonical(record))
                study = load_study(case)
                self.assertEqual(study.state, state)
                self.assertIn("Execution:", describe(study, "UNVERIFIED"))
                self.assertIsNone(study.data)
                self.assertEqual(comparison([study])[0]["rows"], [])

    def test_links_and_oversized_metadata_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / "case"
            case.symlink_to(WING, target_is_directory=True)
            self.assertTrue(load_study(case).error)
            case.unlink()
            shutil.copytree(WING, case)
            path = case / "artifacts/vspaero-results.json"
            path.unlink()
            path.symlink_to(WING / "artifacts/vspaero-results.json")
            self.assertIn("linked", load_study(case).error)
            (case / "record.json").write_text(" " * 131073)
            self.assertIn("oversized", load_study(case).error)

    def test_current_stale_unknown_conflicting_and_restored_source(self):
        study = load_study(WING)
        stamp = asdict(study.spec.geometry)
        self.assertIn("UNVERIFIED", source_status(study))
        self.assertIn("CURRENT GEOMETRY", source_status(study, [stamp]))
        changed = dict(stamp, sha256="f" * 64)
        self.assertIn("STALE", source_status(study, [changed]))
        self.assertIn("UNVERIFIED", source_status(study, [stamp, changed]))
        self.assertIn(
            "UNVERIFIED", source_status(study, [stamp], [stamp["project_id"]])
        )
        self.assertIn("CURRENT GEOMETRY", source_status(study, [stamp]))
        self.assertIn("SNAPSHOT", settings_status(study))
        with tempfile.TemporaryDirectory() as tmp:
            study.directory = Path(tmp) / "case"
            context = Path(tmp) / "contexts.json"
            context.write_text(canonical({"settings": {study.spec.case_id: "f" * 64}}))
            self.assertIn("STALE", settings_status(study))
            context.write_text(
                canonical(
                    {"settings": {study.spec.case_id: study.spec.settings_digest}}
                )
            )
            self.assertIn("CURRENT SETTINGS", settings_status(study))

    def test_explicit_reference_conversion_keeps_raw_and_requires_same_origin(self):
        first = load_study(WING)
        second = copy.deepcopy(first)
        second.data["references"]["area_m2"] *= 2
        second.data["references"]["mac_m"] *= 3
        raw = second.data["points"][-1]["CLtot"]
        native = comparison([first, second])
        self.assertEqual(native[1]["rows"][-1]["values"]["CLtot"], raw)
        converted = comparison([first, second], True)
        self.assertEqual(converted[1]["rows"][-1]["raw"]["CLtot"], raw)
        self.assertEqual(converted[1]["rows"][-1]["values"]["CLtot"], raw * 2)
        self.assertAlmostEqual(
            converted[1]["conversion"]["pitch_coefficient_factor"], 6
        )
        self.assertEqual(second.data["points"][-1]["CLtot"], raw)
        second.data["references"]["moment_reference_m"][0] += 0.1
        with self.assertRaisesRegex(ValueError, "translation required"):
            comparison([first, second], True)
        with self.assertRaisesRegex(ValueError, "cannot be overlaid"):
            comparison([first, load_study(AIRFOIL)])
        with self.assertRaisesRegex(ValueError, "two valid wing"):
            comparison([load_study(AIRFOIL)], True)

    def test_unknown_external_conventions_do_not_get_a_curve(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / "case"
            shutil.copytree(WING, case)
            record = json.loads((case / "record.json").read_text())
            spec = replace(load_study(WING).spec, adapter_id="external.unknown")
            record.update(spec=spec.to_dict(), fingerprint=spec.fingerprint)
            (case / "record.json").write_text(canonical(record))
            study = load_study(case)
            self.assertIn("explicit importer", study.error)
            self.assertIsNone(study.data)

    def test_discovery_never_recurses_and_has_a_hard_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "nested" / "case"
            nested.mkdir(parents=True)
            (nested / "record.json").write_text("{}")
            self.assertEqual(discover(root), ())
            direct = root / "direct"
            direct.mkdir()
            (direct / "record.json").write_text("{}")
            self.assertEqual(discover(root), (direct,))
            for i in range(128):
                (root / f"entry-{i}").touch()
            with self.assertRaisesRegex(ValueError, "narrower root"):
                discover(root)

    def test_view_only_downsampling_preserves_extrema_bounds_and_gaps(self):
        x = list(range(10000))
        y = [float(i % 17) for i in x]
        y[245] = 1000.0
        y[701] = -1000.0
        y[1000:1003] = [None] * 3
        original = list(y)
        px, py = downsample(x, y)
        self.assertLessEqual(len(px), 240)
        self.assertEqual((px[0], px[-1]), (0, 9999))
        self.assertIn(1000.0, py)
        self.assertIn(-1000.0, py)
        self.assertIn(None, py)
        self.assertEqual(y, original)


if __name__ == "__main__":
    unittest.main()
