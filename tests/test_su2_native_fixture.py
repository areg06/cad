"""ACTUAL native output: failed parser integration and nonconverged longer run."""

import hashlib
import json
import unittest
from pathlib import Path

from aeroworkbench.adapters.su2_data import (
    evaluate_convergence,
    evaluate_regression,
    parse_history,
    parse_mesh,
    parse_screen_regression,
    parse_surface,
)

FIXTURE = Path(__file__).parent / "fixtures/su2"


class Su2NativeFixtureTests(unittest.TestCase):
    def test_actual_1000iteration_exit_zero_keeps_all_four_convergence_failures(self):
        p = json.loads((FIXTURE / "native-1000-provenance.json").read_text())
        raw = (FIXTURE / p["file"]).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), p["sha256"])
        self.assertEqual(len(raw), p["bytes"])
        rows = parse_history(raw)
        self.assertEqual(len(rows), 1000)
        quality = evaluate_convergence(rows, returncode=0)
        self.assertEqual(quality, p["quality"])
        self.assertEqual(quality["status"], "fail")
        self.assertFalse(quality["native_residual_converged"])
        self.assertEqual(len(quality["failures"]), 4)
        self.assertTrue(
            all(v >= 1e-6 for v in quality["coefficient_normalized_means"].values())
        )
        self.assertEqual(p["numerical_checks"]["status"], "failed")

    def test_actual_padded_history_complete_surface_and_unchanged_reference(self):
        provenance = json.loads((FIXTURE / "native-21-provenance.json").read_text())
        self.assertFalse(provenance["accepted_result_published"])
        self.assertIn("FAILED", provenance["classification"])
        for name, receipt in provenance["files"].items():
            raw = (FIXTURE / name).read_bytes()
            self.assertEqual(len(raw), receipt["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), receipt["sha256"])
        raw = (FIXTURE / "native-21-history.csv").read_bytes()
        self.assertIn(b'    "rms[Rho]"    ', raw.splitlines()[0])
        rows = parse_history(raw)
        self.assertEqual(len(rows), 21)
        values = parse_screen_regression(
            (FIXTURE / "native-21-screen.log").read_bytes()
        )
        comparison = evaluate_regression(
            values, returncode=provenance["native_exit_code"]
        )
        self.assertEqual(comparison["status"], "pass")
        self.assertEqual(comparison["absolute_errors"], [0, 0, 0, 0])
        self.assertEqual(
            [round(rows[-1][k], 6) for k in comparison["fields"]], list(values)
        )
        self.assertEqual(evaluate_convergence(rows, returncode=0)["status"], "fail")
        mesh = parse_mesh((FIXTURE / "mesh_NACA0012_inv.su2").read_bytes())
        surface = parse_surface((FIXTURE / "native-21-surface.csv").read_bytes(), mesh)
        self.assertEqual({r["PointID"] for r in surface}, set(mesh.wall_node_ids))

    def test_padding_support_still_refuses_duplicate_header_and_nonfinite_rows(self):
        raw = (FIXTURE / "native-21-history.csv").read_bytes()
        duplicate = raw.replace(b'"rms[Rho]"', b'"rms[RhoE]"', 1)
        nonfinite = raw.replace(b"-3.585390992", b"nan", 1)
        self.assertNotEqual(raw, nonfinite)
        for malformed in (duplicate, nonfinite):
            with self.assertRaises(ValueError):
                parse_history(malformed)


if __name__ == "__main__":
    unittest.main()
