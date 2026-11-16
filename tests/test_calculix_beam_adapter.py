"""Captured mathematical inputs and SYNTHETIC outputs; no native structural solve."""

import contextlib
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from test_calculix_beam_data import synthetic_dat

from aeroworkbench.adapters.calculix_beam import (
    PROPOSAL_SHA256,
    RUNTIME_SHA256,
    adapter_for,
    capture_case,
    supported_sampling,
    verify_case,
)
from aeroworkbench.adapters.calculix_beam_mesh import generate_mesh
from aeroworkbench.adapters.calculix_runtime import CalculixBinary
from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.domain.jobs import canonical
from aeroworkbench.domain.structures import RectangularBeam
from aeroworkbench.workers.calculix_beam import main as worker_main
from aeroworkbench.workers.calculix_beam import process_results
from aeroworkbench.workers.contracts import validate_result

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "benchmarks/structural-beam"
RECEIPT = ROOT / "docs/evidence/prompt32-calculix-runtime/runtime-receipt.json"


class BeamAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        meta = read_json(RECEIPT)
        self.binary = CalculixBinary(
            meta["binary_path"], meta["binary_sha256"], str(RECEIPT), RUNTIME_SHA256
        )
        # The installed identity is already tested separately; never execute ccx here.
        self.identity = patch.object(CalculixBinary, "verify_file")
        self.identity.start()
        self.addCleanup(self.identity.stop)
        self.spec, self.sources = capture_case(
            self.root / "inputs", self.binary, REFERENCE, "coarse"
        )

    def fixture(self):
        binary, beam, material, mesh, force, settings, report = verify_case(
            self.spec, self.root / "inputs"
        )
        work = self.root / "work"
        work.mkdir(exist_ok=True)
        shutil.copyfile(self.sources["beam.inp"], work / "beam.inp")
        (work / "beam.dat").write_bytes(synthetic_dat(mesh, beam, material))
        (work / "solver.log").write_text("SYNTHETIC test only; no native solve\n")
        execution = {
            "exit_code": 0,
            "status": "executed_not_yet_numerically_validated",
            "test_only": "SYNTHETIC injected native process and DAT fields",
        }
        write_json(work / "simulation-monitor.json", execution)
        write_json(
            work / "solver-process.json", {"test_only": "SYNTHETIC; no process/PID"}
        )
        write_json(work / "input-verification.json", report)
        return (
            self.spec,
            binary,
            beam,
            material,
            mesh,
            force,
            settings,
            report,
            work,
            execution,
        )

    def test_capture_binds_geometry_revision_material_units_and_trusted_budgets(self):
        spec = self.spec
        self.assertEqual(spec.frame, "structural_xyz")
        self.assertEqual(spec.geometry.representation, "primitive_solid")
        self.assertEqual(spec.geometry.length_unit, "m")
        self.assertEqual(len(spec.inputs), 7)
        settings = json.loads(spec.settings_json)
        self.assertEqual(settings["proposal_sha256"], PROPOSAL_SHA256)
        self.assertEqual(settings["resource_policy"]["native_timeout_s"], 120)
        self.assertEqual(spec.timeout_s, 140)
        self.assertEqual(adapter_for(self.binary).workspace_bytes, 16 * 1024 * 1024)
        self.assertIn("material.json", self.sources)
        self.assertIn(
            "source", read_json(self.sources["material.json"])["properties"]["density"]
        )
        with self.assertRaisesRegex(ValueError, "version"):
            verify_case(replace(spec, adapter_version="0"), self.root / "inputs")

    def test_rehashed_missing_material_or_altered_geometry_is_not_silently_defaulted(
        self,
    ):
        path = self.sources["material.json"]
        original = path.read_bytes()
        for mutation in ("missing_E", "wrong_units"):
            raw = json.loads(original)
            if mutation == "missing_E":
                del raw["properties"]["youngs_modulus"]
            else:
                raw["properties"]["youngs_modulus"]["unit"] = "MPa"
            path.write_text(canonical(raw))
            with self.assertRaisesRegex(ValueError, "input changed"):
                verify_case(self.spec, self.root / "inputs")
            forged = replace(
                self.spec,
                inputs=tuple(
                    replace(
                        item,
                        bytes=path.stat().st_size,
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    )
                    if item.name == "material.json"
                    else item
                    for item in self.spec.inputs
                ),
            )
            with self.assertRaisesRegex(ValueError, "contract differs"):
                verify_case(forged, self.root / "inputs")
        path.write_bytes(original)
        data = self.sources["beam.inp"].read_bytes()
        self.sources["beam.inp"].write_bytes(data.replace(b"FIXED,1,3", b"FIXED,1,1"))
        # The check below also prevents a no-op test if writer spacing changes.
        self.assertNotEqual(self.sources["beam.inp"].read_bytes(), data)
        with self.assertRaises(ValueError):
            verify_case(self.spec, self.root / "inputs")

    def test_weakened_policy_or_changed_implementation_is_refused(self):
        for key, value in (
            ("native_timeout_s", 300),
            ("sampled_memory_stop_bytes", 1024**3),
        ):
            settings = json.loads(self.spec.settings_json)
            settings["resource_policy"][key] = value
            with self.assertRaisesRegex(ValueError, "contract differs"):
                verify_case(
                    replace(self.spec, settings_json=canonical(settings)),
                    self.root / "inputs",
                )
        settings = json.loads(self.spec.settings_json)
        settings["implementation_sha256"]["domain/structures.py"] = "0" * 64
        with self.assertRaises(ValueError):
            verify_case(
                replace(self.spec, settings_json=canonical(settings)),
                self.root / "inputs",
            )

    def test_synthetic_complete_outputs_remain_qualified_and_physical_unvalidated(self):
        args = self.fixture()
        result = process_results(*args)
        validate_result(self.spec, result)
        self.assertEqual(result["numerical_checks"]["status"], "passed")
        self.assertIn("SYNTHETIC", result["label"])
        self.assertEqual(
            result["physical_validation"], {"status": "not_validated", "evidence": []}
        )
        report = read_json(args[-2] / "calculix-beam-results.json")
        self.assertEqual(report["native_table_coverage"]["stresses"], 640)
        self.assertEqual(report["strength_allowable"], "NOT_DEFINED")

    def test_normal_admission_refuses_the_demonstrated_sampling_null_mesh(self):
        beam = RectangularBeam(1, 0.02, 0.02)
        with self.assertRaisesRegex(ValueError, "zero-energy"):
            supported_sampling(generate_mesh(beam, (10, 1, 1)))
        with self.assertRaisesRegex(ValueError, "registered"):
            supported_sampling(generate_mesh(beam, (10, 2, 2)))
        self.assertEqual(
            supported_sampling(generate_mesh(beam, (20, 2, 2)))["status"],
            "PASS_SUPPORTED_PROFILE",
        )

    def test_nonzero_false_or_fractional_exit_cannot_publish_success(self):
        args = list(self.fixture())
        for code in (1, False, 0.0):
            args[-1] = {**args[-1], "exit_code": code}
            with (
                self.subTest(code=code),
                self.assertRaisesRegex(ValueError, "Completed monitored"),
            ):
                process_results(*args)

    def test_dedicated_invalid_profile_never_publishes_even_if_native_returns_zero(
        self,
    ):
        for mode in ("underconstrained", "missing_material"):
            job = self.root / mode
            spec, _ = capture_case(
                job / "inputs", self.binary, REFERENCE, "coarse", mode=mode
            )
            self.assertNotEqual(spec.adapter_id, self.spec.adapter_id)
            write_json(job / "spec.json", spec.to_dict())
            stream = io.StringIO()
            with (
                patch("sys.argv", ["calculix_beam", "--job", str(job)]),
                patch.dict(os.environ, {}),
                patch(
                    "aeroworkbench.workers.calculix_beam.run_monitored",
                    return_value={
                        "exit_code": 0,
                        "status": "executed_not_yet_numerically_validated",
                        "test_only": "SYNTHETIC no child or native data",
                    },
                ) as native,
                contextlib.redirect_stdout(stream),
            ):
                with self.assertRaises(SystemExit) as ended:
                    worker_main()
            self.assertEqual(ended.exception.code, 1)
            self.assertFalse((job / "work/worker-result.json").exists())
            self.assertTrue((job / "work/worker-error.json").exists())
            self.assertEqual(native.call_args.args[2], 30)
            self.assertEqual(spec.timeout_s, 50)
            events = [json.loads(line) for line in stream.getvalue().splitlines()]
            self.assertEqual(events[-1]["type"], "log")


if __name__ == "__main__":
    unittest.main()
