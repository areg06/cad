"""Source-geometry control audit only; no native flow or mesh engine is run."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.su2_bump_data import derive_mesh

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "cfd_runner", ROOT / "scripts/check_cfd.py"
)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class CFDRunnerTests(unittest.TestCase):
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
