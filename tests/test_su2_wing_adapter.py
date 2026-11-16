"""Portable capture/result tests with SYNTHETIC solver identity and invented data."""

import contextlib
import io
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from test_su2_adapter import synthetic_binary
from test_su2_wing_data import (
    REFERENCE,
    csv_bytes,
    synthetic_history,
    synthetic_surface,
)

from aeroworkbench.adapters.job_store import write_json
from aeroworkbench.adapters.su2_data import parse_config
from aeroworkbench.adapters.su2_wing import (
    CAPTURE_OVERRIDES,
    MESH_ORDERING_ERRATUM_SHA256,
    WORK_BYTES,
    adapter_for,
    capture_case,
    run_configuration,
    verify_case,
)
from aeroworkbench.adapters.su2_wing_data import (
    MESH_NAME,
    MESH_SHA256,
    SECTION_SHA256,
    steady_policy,
)
from aeroworkbench.domain.cfd_quality import assess_steady
from aeroworkbench.workers.contracts import validate_result
from aeroworkbench.workers.su2_wing import (
    EXECUTION_OK,
    execution_sources,
    process_results,
)
from aeroworkbench.workers.su2_wing import main as worker_main


class WingAdapterTests(unittest.TestCase):
    def test_failed_stage_preserves_traceback_without_breaking_host_json(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary = synthetic_binary(root)
            spec, _ = capture_case(
                root / "inputs", binary, REFERENCE, "release_regression"
            )
            (root / "work").mkdir()
            write_json(root / "spec.json", spec.to_dict())
            output = io.StringIO()
            with (
                patch("sys.argv", ["su2_wing", "--job", str(root)]),
                patch(
                    "aeroworkbench.workers.su2_wing.verify_case",
                    side_effect=ValueError("SYNTHETIC stage rejection"),
                ),
                contextlib.redirect_stdout(output),
                self.assertRaises(SystemExit) as stopped,
            ):
                worker_main()
            self.assertEqual(stopped.exception.code, 1)
            event = json.loads(output.getvalue())
            self.assertEqual(event["type"], "log")
            error = json.loads((root / "work/worker-error.json").read_text())
            self.assertIn("SYNTHETIC stage rejection", error["traceback"])
            self.assertEqual(error["stage"], "validate_inputs")

    def test_exact_capture_geometry_and_resource_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary = synthetic_binary(root)
            spec, sources = capture_case(
                root / "capture", binary, REFERENCE, "release_regression"
            )
            _, mode, geometry = verify_case(spec, root / "capture")
            self.assertEqual(mode, "release_regression")
            self.assertEqual(spec.geometry.representation, "surface_coordinates")
            self.assertEqual(spec.adapter_version, "2")
            self.assertEqual(
                json.loads(spec.settings_json)["mesh_ordering_erratum_sha256"],
                MESH_ORDERING_ERRATUM_SHA256,
            )
            self.assertEqual(
                {i.name: i.role for i in spec.inputs}["mesh-ordering-erratum.json"],
                "reference",
            )
            self.assertEqual(spec.timeout_s, 260)
            self.assertEqual(adapter_for(binary).workspace_bytes, WORK_BYTES)
            self.assertEqual(spec.mesh.sha256, MESH_SHA256)
            self.assertEqual(len(geometry["points"]), 2871)
            long, _ = capture_case(root / "long", binary, REFERENCE, "convergence")
            self.assertEqual(spec.geometry, long.geometry)
            self.assertEqual(spec.case_id, long.case_id)
            self.assertEqual(long.timeout_s, 740)
            with self.assertRaisesRegex(ValueError, "conventions"):
                verify_case(replace(spec, timeout_s=120), root / "capture")
            settings = json.loads(spec.settings_json)
            settings["prism_ordering"] = "standard_wedge"
            with self.assertRaisesRegex(ValueError, "conventions"):
                verify_case(
                    replace(spec, settings_json=json.dumps(settings)), root / "capture"
                )
            sources["execution-plan.json"].write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "input changed"):
                verify_case(spec, root / "capture")

    def test_configuration_changes_only_registered_capture_and_iteration_keys(self):
        source = (REFERENCE / "source.cfg").read_bytes()
        original = parse_config(source)
        short = parse_config(run_configuration(source, "release_regression"))
        self.assertEqual(short, {**original, **CAPTURE_OVERRIDES, "ITER": "11"})
        self.assertEqual(short["MESH_FILENAME"], MESH_NAME)
        self.assertEqual(short["CONV_RESIDUAL_MINVAL"], "-12")
        self.assertEqual(
            parse_config(run_configuration(source, "convergence"))["ITER"], "2000"
        )
        with self.assertRaises(ValueError):
            run_configuration(source.replace(b"0.8395", b"0.8"), "release_regression")

    def test_complete_synthetic_result_keeps_regression_and_steady_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary = synthetic_binary(root)
            spec, _ = capture_case(
                root / "capture", binary, REFERENCE, "release_regression"
            )
            _, mode, geometry = verify_case(spec, root / "capture")
            work = root / "work"
            work.mkdir()
            (work / "history.csv").write_bytes(csv_bytes(synthetic_history()))
            (work / "surface_flow.csv").write_bytes(
                csv_bytes(synthetic_surface(geometry))
            )
            (work / "solver.log").write_bytes(
                b"Reference area = 0.75 m^2.\nBegin Solver\n"
                b"|10|-4.825509|-4.205271|0.277086|0.006619|\n"
            )
            for name in (
                "run.cfg",
                "mesh-check.log",
                "simulation-monitor.json",
                "solver-process.json",
                "mesh-check-monitor.json",
                "mesh-check-process.json",
            ):
                (work / name).write_bytes(b"SYNTHETIC test-only artifact\n")
            write_json(
                work / "mesh-diagnostics.json",
                {
                    "job_id": spec.id,
                    "fingerprint": spec.fingerprint,
                    "status": "PASS",
                    "geometry_sha256": spec.geometry.sha256,
                    "source": {"raw_sha256": MESH_SHA256},
                    "mesh_ordering_erratum_sha256": MESH_ORDERING_ERRATUM_SHA256,
                    "independent": {
                        "mesh_sha256": SECTION_SHA256,
                        "prism_node_ordering": {"input_profile": "su2_native"},
                    },
                    "test_only": "SYNTHETIC; no full mesh graph validation executed",
                },
            )
            execution = {"status": EXECUTION_OK, "exit_code": 0}
            result = process_results(
                spec,
                binary,
                mode,
                geometry,
                work,
                execution,
                execution,
                execution_sources(),
            )
            self.assertEqual(result["official_regression"]["status"], "PASS")
            self.assertEqual(result["steady_assessment"]["status"], "FAIL")
            self.assertEqual(
                result["steady_assessment"]["coefficients"]["CMy"]["status"],
                "UNAVAILABLE",
            )
            self.assertEqual(result["scales"]["reference_area_m2"], 0.75)
            self.assertLess((work / "su2-wing-results.json").stat().st_size, 100000)
            receipt = validate_result(
                spec, json.loads((work / "worker-result.json").read_text())
            )
            self.assertEqual(receipt["numerical_checks"]["status"], "passed")
            for failed in (
                {"status": "stopped", "exit_code": 0},
                {"status": EXECUTION_OK, "exit_code": 1},
                {},
            ):
                with self.assertRaisesRegex(ValueError, "Successful monitored"):
                    process_results(
                        spec,
                        binary,
                        mode,
                        geometry,
                        work,
                        failed,
                        execution,
                        execution_sources(),
                    )
            with self.assertRaisesRegex(ValueError, "source changed"):
                process_results(
                    spec, binary, mode, geometry, work, execution, execution, {}
                )

    def test_synthetic_long_stability_cannot_pass_with_unmet_density(self):
        rows = synthetic_history(101)
        result = assess_steady(rows, steady_policy(), execution_completed=True)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["coefficients"]["CMy"]["status"], "PASS")
        self.assertEqual(result["residuals"]["rms[Rho]"]["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
