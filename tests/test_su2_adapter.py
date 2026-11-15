"""Portable SU2 capture/output tests, explicitly SYNTHETIC executable/output.

Real official mesh/configuration inputs are used; no native CFD runs here.
"""

import csv
import io
import json
import math
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.job_store import write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored
from aeroworkbench.adapters.su2 import (
    ARCHIVE_SHA256,
    SOURCE_COMMIT,
    Su2Binary,
    capture_case,
    file_hash,
    run_configuration,
    verify_case,
)
from aeroworkbench.adapters.su2_data import SURFACE_HEADERS, parse_config
from aeroworkbench.workers.contracts import validate_result
from aeroworkbench.workers.su2 import OutputGuard, process_results

REFERENCE = Path(__file__).resolve().parents[1] / "benchmarks/su2-reference"


def synthetic_csv(headers, rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(rows)
    return stream.getvalue()


def synthetic_history(count):
    return [
        {
            "Inner_Iter": i,
            "rms[Rho]": -4,
            "rms[RhoE]": -3,
            "CL": 0.273,
            "CD": 0.0097,
            "CMz": -0.04,
        }
        for i in range(count)
    ]


def history_csv(rows):
    keys = tuple(rows[0])
    return synthetic_csv(keys, [[r[k] for k in keys] for r in rows])


def synthetic_surface(mesh):
    # Uniform invented freestream state, solely a parser/worker fixture.
    return [
        dict(
            zip(
                SURFACE_HEADERS,
                (i, *mesh.points[i], 1, 0.8, 0, 3, 1, 1, 0.8, 0, 0.8, 0),
            )
        )
        for i in mesh.wall_node_ids
    ]


def surface_csv(rows):
    return synthetic_csv(
        SURFACE_HEADERS, [[r[k] for k in SURFACE_HEADERS] for r in rows]
    )


def synthetic_binary(directory):
    path = directory / "SYNTHETIC-NOT-SU2"
    path.write_bytes(b"SYNTHETIC identity-only fixture, not an executable solver\n")
    path.chmod(0o700)
    checksum = file_hash(path.read_bytes())
    receipt = directory / "synthetic-build.json"
    write_json(
        receipt,
        {
            "schema_version": 1,
            "engine": "SU2",
            "source_version": "8.6.0",
            "source_commit": SOURCE_COMMIT,
            "source_archive_sha256": ARCHIVE_SHA256,
            "architecture": "arm64",
            "binary_sha256": checksum,
            "help_probe_exit": 0,
            "features": {"mpi": False, "openmp": False, "autodiff": False},
            "test_only": "SYNTHETIC receipt injection; not a real build",
        },
    )
    return Su2Binary(str(path), checksum, str(receipt), file_hash(receipt.read_bytes()))


class Su2AdapterTests(unittest.TestCase):
    def test_capture_binds_exact_supplied_mesh_and_rejects_tampered_provenance(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary = synthetic_binary(root)
            spec, sources = capture_case(
                root / "inputs", binary, REFERENCE, "release_regression"
            )
            _, mode, mesh = verify_case(spec, root / "inputs")
            self.assertEqual(mode, "release_regression")
            self.assertEqual(len(mesh.points), 5233)
            self.assertEqual(spec.geometry.length_unit, "m")
            self.assertEqual(spec.mesh.sha256, mesh.sha256)
            self.assertEqual(
                {q.name: q.value for q in spec.operating_conditions}["Mach"], 0.8
            )
            changed = replace(
                spec,
                reference_quantities=tuple(
                    replace(q, value=2) if q.name == "area" else q
                    for q in spec.reference_quantities
                ),
            )
            with self.assertRaisesRegex(ValueError, "conventions"):
                verify_case(changed, root / "inputs")
            bad_geometry = replace(
                spec, geometry=replace(spec.geometry, length_unit="mm")
            )
            with self.assertRaisesRegex(ValueError, "wall geometry"):
                verify_case(bad_geometry, root / "inputs")
            sources["run.cfg"].write_text("SOLVER= NAVIER_STOKES\n")
            with self.assertRaisesRegex(ValueError, "input changed"):
                verify_case(spec, root / "inputs")
            Path(binary.path).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "binary changed"):
                binary.verify_file()

    def test_configuration_preserves_physics_and_refuses_modified_source(self):
        source = (REFERENCE / "regression-roe.cfg").read_bytes()
        short = parse_config(run_configuration(source, "release_regression"))
        long = parse_config(run_configuration(source, "convergence"))
        self.assertEqual(short["ITER"], "21")
        self.assertEqual(long["ITER"], "1000")
        for key in parse_config(source):
            if key not in ("ITER",):
                self.assertEqual(short[key], parse_config(source)[key])
        with self.assertRaisesRegex(ValueError, "exact release|Exact release"):
            run_configuration(source.replace(b"0.8", b"0.7", 1), "release_regression")
        with self.assertRaises(ValueError):
            run_configuration(source, "arbitrary")

    def test_injected_screen_divergence_and_nan_stop_actual_tiny_child(self):
        for row, reason in (
            ("|20|-4|-3|nan|0.01|", "nonfinite"),
            ("|20|-4|-3|10001|0.01|", "divergent"),
            ("|20|garbled|", "malformed"),
        ):
            with self.subTest(row=row), tempfile.TemporaryDirectory() as temp:
                text = "Begin Solver\n" + row
                code = f"import time; print({text!r},flush=True); time.sleep(5)"
                with self.assertRaisesRegex(SimulationStopped, reason):
                    run_monitored(
                        [sys.executable, "-c", code],
                        temp,
                        2,
                        1024,
                        pressure=lambda: 1,
                        measure=lambda pid: {"rss_bytes": 1, "footprint_bytes": 1},
                        output_check=OutputGuard(),
                    )
                monitor = json.loads(
                    (Path(temp) / "simulation-monitor.json").read_text()
                )
                self.assertIsNotNone(monitor["exit_code"])
                self.assertLess(monitor["elapsed_s"], 2)

    def test_exit_zero_synthetic_outputs_keep_regression_and_convergence_distinct(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary = synthetic_binary(root)
            spec, _ = capture_case(
                root / "inputs", binary, REFERENCE, "release_regression"
            )
            _, mode, mesh = verify_case(spec, root / "inputs")
            work = root / "work"
            work.mkdir()
            (work / "run.cfg").write_bytes((root / "inputs/run.cfg").read_bytes())
            rows = synthetic_history(21)
            rows[20].update(
                {
                    "rms[Rho]": -4.031446,
                    "rms[RhoE]": -3.524530,
                    "CL": 0.273056,
                    "CD": 0.009703,
                }
            )
            angle = math.radians(1.25)
            for row in rows:
                row["CFx"] = row["CD"] * math.cos(angle) - row["CL"] * math.sin(angle)
                row["CFy"] = row["CD"] * math.sin(angle) + row["CL"] * math.cos(angle)
            headers = tuple(rows[0])
            raw = synthetic_csv(headers, [[r[k] for k in headers] for r in rows])
            (work / "history.csv").write_text(raw)
            (work / "surface_flow.csv").write_text(surface_csv(synthetic_surface(mesh)))
            (work / "solver.log").write_text(
                "SYNTHETIC\nBegin Solver\n|20|-4.031446|-3.524530|0.273056|0.009703|\n"
            )
            for name in ("simulation-monitor.json", "solver-process.json"):
                write_json(work / name, {"SYNTHETIC": True})
            execution = {"exit_code": 0, "pid": None, "fixture": "SYNTHETIC"}
            analysis = process_results(spec, binary, mode, mesh, work, execution)
            result = json.loads((work / "worker-result.json").read_text())
            validate_result(spec, result)
            self.assertEqual(analysis["release_regression"]["status"], "pass")
            self.assertEqual(analysis["convergence"]["status"], "fail")
            self.assertFalse(analysis["release_regression"]["convergence_claim"])
            self.assertEqual(result["physical_validation"]["status"], "not_validated")
            (work / "solver.log").write_text(
                "SYNTHETIC\nBegin Solver\n|20|-4.031446|-3.524530|0.123456|0.009703|\n"
            )
            with self.assertRaisesRegex(ValueError, "disagrees"):
                process_results(spec, binary, mode, mesh, work, execution)
            (work / "history.csv").write_text(history_csv(synthetic_history(20)))
            with self.assertRaisesRegex(ValueError, "exactly21"):
                process_results(spec, binary, mode, mesh, work, execution)
            (work / "history.csv").write_text(history_csv(synthetic_history(21)))
            (work / "surface_flow.csv").write_text("malformed\n")
            with self.assertRaises(ValueError):
                process_results(spec, binary, mode, mesh, work, execution)


if __name__ == "__main__":
    unittest.main()
