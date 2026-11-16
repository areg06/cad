"""Read-only retained native failed2D fixture; no CFD/FreeCAD process is run."""

import shutil
import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.cfd_quality_report import describe_cfd, load_cfd_study
from aeroworkbench.adapters.freecad.cfd_panel import _steady_text

CASE = Path(__file__).resolve().parents[1] / "examples/su2-reference/convergence"


class CFDReportTests(unittest.TestCase):
    def test_actual_completed_but_nonconverged_fixture_cannot_get_green_summary(self):
        study = load_cfd_study(CASE)
        self.assertEqual(study.error, "")
        view = describe_cfd(study)
        self.assertEqual(view["states"]["execution"], "PASS")
        self.assertEqual(view["states"]["numerical"], "FAIL")
        self.assertEqual(view["states"]["overall"], "FAIL")
        self.assertFalse(view["states"]["success_summary_allowed"])
        self.assertIn("2D", view["method"])
        details = _steady_text(view["steady_assessment"])
        self.assertTrue(view["steady_assessment"]["failures"])
        for reason in view["steady_assessment"]["failures"]:
            self.assertIn(reason, details)

    def test_corrupt_history_prevents_numeric_view_despite_complete_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private-job-copy"
            shutil.copytree(CASE, root)
            path = root / "artifacts/history.csv"
            raw = bytearray(path.read_bytes())
            raw[-3] = ord("9") if raw[-3] != ord("9") else ord("8")
            path.write_bytes(raw)
            study = load_cfd_study(root)
            self.assertIn("hash mismatch", study.error)
            self.assertIsNone(study.data)
            self.assertEqual(describe_cfd(study)["states"]["overall"], "FAIL")

    def test_same_bytes_through_link_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private-job-copy"
            shutil.copytree(CASE, root)
            path = root / "artifacts/surface_flow.csv"
            path.unlink()
            path.symlink_to((CASE / "artifacts/surface_flow.csv").resolve())
            study = load_cfd_study(root)
            self.assertIn("unlinked", study.error)
            self.assertFalse(describe_cfd(study)["states"]["success_summary_allowed"])


if __name__ == "__main__":
    unittest.main()
