"""Source-geometry control audit only; no native flow or mesh engine is run."""

import importlib.util
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.su2_bump_data import derive_mesh

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "cfd_runner", ROOT / "scripts/check_cfd.py"
)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class CFDRunnerTests(unittest.TestCase):
    def test_explicit_runtime_requires_all_pins_and_verifies_before_launch(self):
        args = Namespace(
            binary=None, binary_sha256=None, receipt=None, receipt_sha256=None
        )
        self.assertEqual(RUNNER.selected_binary(args), RUNNER.binary())
        args.binary = Path("SYNTHETIC-runtime/bin/SU2_CFD")
        with self.assertRaisesRegex(ValueError, "both paths and both"):
            RUNNER.selected_binary(args)
        args.binary_sha256 = "1" * 64
        args.receipt = Path("SYNTHETIC-runtime/build.json")
        args.receipt_sha256 = "2" * 64
        with patch.object(RUNNER.Su2Binary, "verify_file") as verify:
            engine = RUNNER.selected_binary(args)
        verify.assert_called_once()
        self.assertEqual(engine.sha256, "1" * 64)
        self.assertEqual(engine.receipt_sha256, "2" * 64)
        self.assertTrue(Path(engine.path).is_absolute())
        with patch.object(
            RUNNER.Su2Binary, "verify_file", side_effect=ValueError("changed binary")
        ):
            with self.assertRaisesRegex(ValueError, "changed binary"):
                RUNNER.selected_binary(args)

    def test_exact_domain_control_audit_detects_one_moved_nearfield_node(self):
        source = (
            ROOT / "benchmarks/su2-bump-reference/mesh_channel_256x128.su2"
        ).read_bytes()
        raw, _ = derive_mesh(source, 2)
        extended, _ = derive_mesh(source, 2, domain_extension=True)
        base_case = {
            "name": "SYNTHETIC-baseline-layout",
            "execution": {"job_id": "fixture"},
        }
        ext_case = {
            "name": "SYNTHETIC-extended-layout",
            "execution": {"job_id": "fixture"},
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for case, data in ((base_case, raw), (ext_case, extended)):
                path = root / case["name"] / "jobs/fixture/inputs"
                path.mkdir(parents=True)
                (path / "mesh_channel.su2").write_bytes(data)
            audit = RUNNER.verify_domain_nearfield(root, base_case, ext_case)
            self.assertTrue(audit["passed"])
            self.assertEqual(audit["points_compared"], 8385)
            self.assertEqual(audit["cells_compared"], 8192)
            # Keep a valid positive mesh and change one interior coordinate.
            # Matching case labels/counts alone must not certify domain controls.
            lines = extended.decode().splitlines()
            start = (
                next(i for i, line in enumerate(lines) if line.startswith("NPOIN=")) + 1
            )
            index = start + 181 * 10 + 56
            tokens = lines[index].split()
            tokens[0] = format(float(tokens[0]) + 1e-7, ".16g")
            lines[index] = " ".join(tokens)
            path = root / ext_case["name"] / "jobs/fixture/inputs/mesh_channel.su2"
            path.write_text("\n".join(lines) + "\n")
            self.assertFalse(
                RUNNER.verify_domain_nearfield(root, base_case, ext_case)["passed"]
            )


if __name__ == "__main__":
    unittest.main()
