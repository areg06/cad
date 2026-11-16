"""Portable tests: actual official inputs, explicitly SYNTHETIC CFD outputs.

No executable solver, native mesher, FreeCAD, GUI or physical check is run.
"""

import contextlib
import csv
import io
import json
import re
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped
from aeroworkbench.adapters.su2 import (
    ARCHIVE_SHA256,
    SOURCE_COMMIT,
    Su2Binary,
    file_hash,
)
from aeroworkbench.adapters.su2_bump import (
    MEMORY_STOP_BYTES,
    NATIVE_TIMEOUT_S,
    OBSERVATION_ERRATUM_SHA256,
    OVERRIDES,
    PROPOSAL_SHA256,
    RUNTIME_ERRATUM_SHA256,
    TIMEOUT_S,
    WORK_LIMIT_BYTES,
    adapter_for,
    capture_case,
    resource_policy,
    run_configuration,
    verify_case,
)
from aeroworkbench.adapters.su2_bump_data import (
    SOURCE_MESH_SHA256,
    channel_geometry,
    derive_mesh,
    fixed_apex,
    parse_quad_mesh,
    parse_surface,
    reference_scales,
    steady_policy,
)
from aeroworkbench.adapters.su2_data import SURFACE_HEADERS, parse_config
from aeroworkbench.domain.jobs import canonical, digest
from aeroworkbench.workers.contracts import validate_result
from aeroworkbench.workers.su2_bump import (
    check_work_bound,
    parse_screen,
    process_results,
)
from aeroworkbench.workers.su2_bump import main as worker_main

REFERENCE = Path(__file__).resolve().parents[1] / "benchmarks/su2-bump-reference"
FIXTURE = Path(__file__).resolve().parent / "fixtures/su2-bump"
SYNTHETIC_SQUARE = b"""NDIME=2
NELEM=1
9 0 1 3 2 0
NPOIN=4
0 0 0
1 0 1
0 1 2
1 1 3
NMARK=4
MARKER_TAG=inlet
MARKER_ELEMS=1
3 2 0
MARKER_TAG=lower_wall
MARKER_ELEMS=1
3 0 1
MARKER_TAG=outlet
MARKER_ELEMS=1
3 1 3
MARKER_TAG=upper_wall
MARKER_ELEMS=1
3 3 2
"""


def synthetic_binary(root):
    path = root / "SYNTHETIC-IDENTITY-ONLY"
    path.write_bytes(b"NOT executable CFD; injected test-only binary identity\n")
    path.chmod(0o700)
    checksum = file_hash(path.read_bytes())
    receipt = root / "synthetic-receipt.json"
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
            "test_only": "SYNTHETIC identity injection; not an actual build",
        },
    )
    return Su2Binary(str(path), checksum, str(receipt), file_hash(receipt.read_bytes()))


def synthetic_csv(rows, *, surface=False):
    stream = io.StringIO()
    fields = SURFACE_HEADERS if surface else tuple(rows[0])
    writer = csv.writer(stream)
    writer.writerow(fields)
    for row in rows:
        writer.writerow(
            row[k] if k in ("PointID", "Inner_Iter") else format(row[k], ".15e")
            for k in fields
        )
    return stream.getvalue().encode()


def synthetic_surface(mesh):
    # Invented positive primitives/Cp, never used as an actual solver result.
    return [
        dict(
            zip(
                SURFACE_HEADERS,
                (
                    pid,
                    *mesh.points[pid],
                    1.2,
                    36,
                    0,
                    260000,
                    101512.73,
                    288,
                    0.1,
                    0.012,
                    30,
                    0,
                ),
            )
        )
        for pid in mesh.wall_node_ids
    ]


def synthetic_history(count=2000, residual=-11):
    return [
        {
            "Inner_Iter": i,
            "rms[Rho]": residual,
            "rms[RhoE]": -9,
            "CL": 0.01,
            "CD": 0.002,
            "CMz": -0.001,
            "CFx": 0.002,
            "CFy": 0.01,
        }
        for i in range(count)
    ]


def synthetic_outputs(work, sources, mesh, *, count=2000, residual=-11):
    work.mkdir()
    for name in ("run.cfg", "mesh_channel.su2"):
        shutil.copyfile(sources[name], work / name)
    history = synthetic_history(count, residual)
    (work / "history.csv").write_bytes(synthetic_csv(history))
    (work / "surface_flow.csv").write_bytes(
        synthetic_csv(synthetic_surface(mesh), surface=True)
    )
    lines = ["SYNTHETIC INJECTED screen; no native engine", "Begin Solver"]
    lines += [
        "| "
        + " | ".join(
            [str(row["Inner_Iter"])]
            + [f"{row[k]:.6f}" for k in ("rms[Rho]", "rms[RhoE]", "CL", "CD")]
        )
        + " |"
        for row in history
    ]
    (work / "solver.log").write_text("\n".join(lines) + "\n")
    execution = {
        "exit_code": 0,
        "status": "executed_not_yet_numerically_validated",
        "test_only": "SYNTHETIC injected execution/output; no CFD actually run",
    }
    write_json(work / "simulation-monitor.json", execution)
    write_json(work / "solver-process.json", {"test_only": "NO PROCESS"})
    return execution


class BumpSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (REFERENCE / "mesh_channel_256x128.su2").read_bytes()
        cls.original = parse_quad_mesh(cls.source)

    def test_official_source_and_registered_nested_geometry(self):
        self.assertEqual(file_hash(self.source), SOURCE_MESH_SHA256)
        self.assertEqual((self.original.nx, self.original.ny), (256, 128))
        prior_nodes = None
        geometry_id = digest(channel_geometry())
        for stride, cells, nodes, apex in (
            (16, 128, 153, 8),
            (8, 512, 561, 16),
            (4, 2048, 2145, 32),
            (2, 8192, 8385, 64),
        ):
            raw, controls = derive_mesh(self.source, stride)
            mesh = parse_quad_mesh(raw)
            self.assertEqual((len(mesh.quads), len(mesh.points)), (cells, nodes))
            self.assertEqual(controls["apex_point_id"], apex)
            self.assertEqual(mesh.points[apex], self.original.points[128])
            self.assertEqual(controls["intended_geometry_sha256"], geometry_id)
            self.assertEqual(controls["source_terminal_index_gaps"], [stride - 1] * 2)
            selected = {
                j * 256 + i
                for j in controls["source_j_indices"]
                for i in controls["source_i_indices"]
            }
            self.assertEqual(
                set(mesh.points), {self.original.points[k] for k in selected}
            )
            if prior_nodes is not None:
                self.assertLess(prior_nodes, selected)
            prior_nodes = selected
            report = mesh.report()
            self.assertTrue(report["positive_bilinear_corner_jacobians"])
            self.assertGreater(
                report["wall_adjacent_first_offwall_node_normal_height_min_m"], 0
            )
            self.assertGreater(
                controls["maximum_source_wall_node_to_coarse_polyline_distance_m"], 0
            )
        self.assertEqual(file_hash(self.source), SOURCE_MESH_SHA256)

    def test_domain_extension_preserves_every_nearfield_cell_and_node(self):
        baseline, a = derive_mesh(self.source, 2)
        extended, b = derive_mesh(self.source, 2, domain_extension=True)
        base, ext = parse_quad_mesh(baseline), parse_quad_mesh(extended)
        self.assertEqual((len(ext.points), len(ext.quads)), (11765, 11520))
        self.assertEqual(a["intended_geometry_sha256"], b["intended_geometry_sha256"])
        self.assertEqual(a["representative_h_m"], b["representative_h_m"])
        for j in range(base.ny):
            for i in range(base.nx):
                self.assertEqual(
                    base.points[j * base.nx + i], ext.points[j * ext.nx + i + 26]
                )
        for cell in base.quads:
            mapped = tuple((k // base.nx) * ext.nx + k % base.nx + 26 for k in cell)
            index = (cell[0] // base.nx) * (ext.nx - 1) + cell[0] % base.nx + 26
            self.assertEqual(mapped, ext.quads[index])
        self.assertAlmostEqual(
            ext.report()["fluid_polygon_area_m2"]
            - base.report()["fluid_polygon_area_m2"],
            1.0,
            places=11,
        )
        with self.assertRaisesRegex(ValueError, "finest"):
            derive_mesh(self.source, 4, domain_extension=True)

    def test_source_substitution_and_nonregistered_mesh_choices_rejected(self):
        for stride in (1, 3, True, 32):
            with self.subTest(stride=stride), self.assertRaises(ValueError):
                derive_mesh(self.source, stride)
        with self.assertRaisesRegex(ValueError, "Exact official"):
            derive_mesh(self.source + b"% changed source\n", 16)

    def test_independent_quad_reader_rejects_folded_nonfinite_and_bad_coverage(self):
        self.assertEqual(
            parse_quad_mesh(SYNTHETIC_SQUARE).report()["fluid_polygon_area_m2"], 1
        )
        for raw in (
            SYNTHETIC_SQUARE.replace(b"1 1 3", b"-1 1 3", 1),
            SYNTHETIC_SQUARE.replace(b"1 1 3", b"nan 1 3", 1),
            SYNTHETIC_SQUARE.replace(b"3 3 2\n", b"3 2 3\n"),
            SYNTHETIC_SQUARE.replace(b"9 0 1 3 2 0", b"10 0 1 3 2 0"),
            SYNTHETIC_SQUARE + b"UNSUPPORTED=1\n",
        ):
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                parse_quad_mesh(raw)

    def test_configuration_retains_total_inlet_and_only_registered_deltas(self):
        original = (REFERENCE / "inv_channel.cfg").read_bytes()
        source, run = parse_config(original), parse_config(run_configuration(original))
        self.assertEqual(run, {**source, **OVERRIDES})
        self.assertEqual(source["CONV_STARTITER"], "10")
        self.assertEqual(run["CONV_STARTITER"], "2000")
        self.assertEqual(run["MARKER_INLET"], source["MARKER_INLET"])
        self.assertEqual(run["MACH_NUMBER"], "0.5")
        self.assertNotIn("REF_DIMENSIONALIZATION", run)
        self.assertEqual(reference_scales()["pressure_multiplier_to_Pa"], 1)
        self.assertEqual(reference_scales()["dynamic_pressure_Pa"], 17727.5)
        self.assertEqual(
            file_hash((REFERENCE / "proposal.json").read_bytes()), PROPOSAL_SHA256
        )

    def test_v2_only_solver_delta_from_frozen_v1_is_observation_start(self):
        original = parse_config((REFERENCE / "inv_channel.cfg").read_bytes())
        proposal = read_json(REFERENCE / "proposal.json")
        changes = proposal["registered_changes"]
        v1 = {
            **original,
            **{
                key: str(changes[key])
                for key in ("ITER", "CONV_STARTITER", "MESH_FILENAME")
            },
            **changes["output_only"],
        }
        v2 = parse_config(
            run_configuration((REFERENCE / "inv_channel.cfg").read_bytes())
        )

        def normalized(values):
            return {key: re.sub(r"\s+", "", value) for key, value in values.items()}

        a, b = normalized(v1), normalized(v2)
        self.assertEqual(
            {
                key: (a.get(key), b.get(key))
                for key in a.keys() | b.keys()
                if a.get(key) != b.get(key)
            },
            {"CONV_STARTITER": ("100", "2000")},
        )
        policy = steady_policy()
        self.assertEqual(policy.residual_limits, (("rms[Rho]", -10.0),))
        self.assertEqual(
            policy.coefficient_limits,
            tuple((key, 1e-6, 1e-4) for key in ("CL", "CD", "CMz")),
        )
        self.assertEqual((policy.window, policy.normalization_floor), (100, 0.1))
        self.assertEqual(
            file_hash((REFERENCE / "observation-budget-erratum.json").read_bytes()),
            OBSERVATION_ERRATUM_SHA256,
        )

    def test_v3_external_budget_change_preserves_actual_v2_run_cfg_bytes(self):
        original = (REFERENCE / "inv_channel.cfg").read_bytes()
        before = (FIXTURE / "contract2-run.cfg").read_bytes()
        metadata = read_json(FIXTURE / "provenance.json")
        self.assertEqual(metadata["source_adapter_contract"], "2")
        self.assertEqual(file_hash(before), metadata["source_file_sha256"])
        self.assertEqual(run_configuration(original), before)
        policy = resource_policy()
        self.assertEqual((TIMEOUT_S, NATIVE_TIMEOUT_S), (260, 240))
        self.assertEqual((policy["timeout_s"], policy["native_timeout_s"]), (260, 240))
        self.assertEqual(policy["memory_stop_bytes"], 512 * 1024 * 1024)
        self.assertEqual(policy["workfile_limit_bytes"], 8 * 1024 * 1024)
        self.assertEqual((policy["serial_cpus"], policy["pressure_required"]), (1, 1))
        self.assertEqual(
            file_hash((REFERENCE / "runtime-budget-erratum.json").read_bytes()),
            RUNTIME_ERRATUM_SHA256,
        )


class BumpCaptureOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.binary = synthetic_binary(self.root)
        self.spec, self.sources = capture_case(
            self.root / "inputs", self.binary, REFERENCE, 16
        )
        _, self.mesh, self.controls = verify_case(self.spec, self.root / "inputs")

    def test_capture_has_distinct_adapter_and_immutable_physics_policy(self):
        self.assertEqual(adapter_for(self.binary).id, "su2.supplied_bump2d")
        self.assertEqual(adapter_for(self.binary).version, "3")
        self.assertEqual(self.spec.adapter_version, "3")
        self.assertEqual(self.binary.adapter.id, "su2.supplied_euler2d")
        changed = json.loads(self.spec.settings_json)
        changed["steady_policy"]["coefficient_limits"][0][1] = 0.1
        with self.assertRaisesRegex(ValueError, "controls"):
            verify_case(
                replace(self.spec, settings_json=canonical(changed)),
                self.root / "inputs",
            )
        changed = json.loads(self.spec.settings_json)
        changed["implementation_sha256"]["worker"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "controls"):
            verify_case(
                replace(self.spec, settings_json=canonical(changed)),
                self.root / "inputs",
            )
        with self.assertRaisesRegex(ValueError, "controls"):
            verify_case(replace(self.spec, timeout_s=120), self.root / "inputs")
        source = self.sources["run.cfg"]
        source.write_bytes(
            source.read_bytes().replace(b"CFL_NUMBER= 50.0", b"CFL_NUMBER= 5.0")
        )
        with self.assertRaisesRegex(ValueError, "input changed"):
            verify_case(self.spec, self.root / "inputs")

    def test_failure_preserves_traceback_without_breaking_worker_protocol(self):
        work = self.root / "work"
        work.mkdir()
        write_json(self.root / "spec.json", self.spec.to_dict())
        output = io.StringIO()
        with (
            patch("sys.argv", ["su2_bump", "--job", str(self.root)]),
            patch(
                "aeroworkbench.workers.su2_bump.verify_case",
                side_effect=ValueError("SYNTHETIC prelaunch rejection"),
            ),
            patch("aeroworkbench.workers.su2_bump.run_monitored") as native,
            contextlib.redirect_stdout(output),
            self.assertRaises(SystemExit) as stopped,
        ):
            worker_main()
        self.assertEqual(stopped.exception.code, 1)
        native.assert_not_called()
        event = json.loads(output.getvalue())
        self.assertEqual(event["type"], "log")
        error = read_json(work / "worker-error.json")
        self.assertEqual(error["stage"], "validate_inputs")
        self.assertIn("SYNTHETIC prelaunch rejection", error["traceback"])
        self.assertFalse((work / "worker-result.json").exists())

    def test_v1_missing_or_rehashed_observation_erratum_cannot_be_accepted(self):
        name = "observation-budget-erratum.json"
        settings = json.loads(self.spec.settings_json)
        self.assertEqual(
            settings["observation_budget_erratum_sha256"], OBSERVATION_ERRATUM_SHA256
        )
        self.assertEqual(settings["observation_policy"]["required_history_rows"], 2000)
        for version in ("1", "2"):
            with (
                self.subTest(version=version),
                self.assertRaisesRegex(ValueError, "version"),
            ):
                verify_case(
                    replace(self.spec, adapter_version=version), self.root / "inputs"
                )
        without = replace(
            self.spec,
            inputs=tuple(item for item in self.spec.inputs if item.name != name),
        )
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify_case(without, self.root / "inputs")
        changed = dict(settings)
        changed["observation_budget_erratum_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "controls"):
            verify_case(
                replace(self.spec, settings_json=canonical(changed)),
                self.root / "inputs",
            )
        path = self.sources[name]
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "input changed"):
            verify_case(self.spec, self.root / "inputs")
        forged = replace(
            self.spec,
            inputs=tuple(
                replace(
                    item, bytes=path.stat().st_size, sha256=file_hash(path.read_bytes())
                )
                if item.name == name
                else item
                for item in self.spec.inputs
            ),
        )
        with self.assertRaisesRegex(ValueError, "identity differs"):
            verify_case(forged, self.root / "inputs")

    def test_missing_rehashed_or_weakened_runtime_budget_is_rejected(self):
        name = "runtime-budget-erratum.json"
        settings = json.loads(self.spec.settings_json)
        self.assertEqual(self.spec.timeout_s, 260)
        self.assertEqual(
            settings["runtime_budget_erratum_sha256"], RUNTIME_ERRATUM_SHA256
        )
        self.assertEqual(settings["resource_policy"]["native_timeout_s"], 240)
        without = replace(
            self.spec,
            inputs=tuple(item for item in self.spec.inputs if item.name != name),
        )
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify_case(without, self.root / "inputs")
        for key, value in (("native_timeout_s", 260), ("timeout_s", 280)):
            changed = json.loads(self.spec.settings_json)
            changed["resource_policy"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "controls"):
                verify_case(
                    replace(self.spec, settings_json=canonical(changed)),
                    self.root / "inputs",
                )
        path = self.sources[name]
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "input changed"):
            verify_case(self.spec, self.root / "inputs")
        forged = replace(
            self.spec,
            inputs=tuple(
                replace(
                    item, bytes=path.stat().st_size, sha256=file_hash(path.read_bytes())
                )
                if item.name == name
                else item
                for item in self.spec.inputs
            ),
        )
        with self.assertRaisesRegex(ValueError, "identity differs"):
            verify_case(forged, self.root / "inputs")

    def test_worker_native_deadline_is240_while_overall_deadline_is260(self):
        work = self.root / "work"
        execution = synthetic_outputs(work, self.sources, self.mesh)
        write_json(self.root / "spec.json", self.spec.to_dict())
        output = io.StringIO()
        with (
            patch("sys.argv", ["su2_bump", "--job", str(self.root)]),
            patch(
                "aeroworkbench.workers.su2_bump.run_monitored", return_value=execution
            ) as native,
            contextlib.redirect_stdout(output),
        ):
            worker_main()
        native.assert_called_once()
        self.assertEqual(native.call_args.args[2], 240)
        self.assertNotEqual(native.call_args.args[2], self.spec.timeout_s)
        self.assertEqual(native.call_args.args[3], MEMORY_STOP_BYTES)
        self.assertEqual(self.spec.timeout_s, 260)
        result = read_json(work / "su2-bump-results.json")
        self.assertEqual(
            result["runtime_budget_erratum_sha256"], RUNTIME_ERRATUM_SHA256
        )
        self.assertIn("SYNTHETIC", result["native_solver_execution"]["test_only"])
        self.assertEqual(
            len([json.loads(line) for line in output.getvalue().splitlines()]), 3
        )

    def test_surface_uses_SI_pressure_signed_Cp_and_exact_native_node_coverage(self):
        rows = synthetic_surface(self.mesh)
        parsed = parse_surface(synthetic_csv(rows, surface=True), self.mesh)
        self.assertAlmostEqual(fixed_apex(parsed, self.controls)["value"], 0.012)
        self.assertGreater(parsed[0]["Pressure"], 100000)
        for bad in (
            [*rows, rows[0]],
            rows[:-1],
            [{**r, "Pressure": r["Pressure"] / 101300} for r in rows],
            [{**r, "Pressure_Coefficient": -r["Pressure_Coefficient"]} for r in rows],
            [{**rows[0], "x": 0.5}, *rows[1:]],
        ):
            with self.subTest(first=bad[0]), self.assertRaises(ValueError):
                parse_surface(synthetic_csv(bad, surface=True), self.mesh)

    def test_injected_complete_outputs_produce_compact_contract_not_physical_pass(self):
        work = self.root / "work"
        execution = synthetic_outputs(work, self.sources, self.mesh)
        result = process_results(
            self.spec, self.binary, self.mesh, self.controls, work, execution
        )
        self.assertEqual(result["steady_assessment"]["status"], "PASS")
        budget = result["observation_budget"]
        self.assertEqual(budget["observed_history_rows"], 2000)
        self.assertEqual(budget["observed_screen_rows"], 2000)
        self.assertEqual(budget["completion"], "COMPLETE_FIXED_BUDGET")
        self.assertEqual(
            budget["postprocessing_force_window_iteration_ids"], [1899, 1999]
        )
        self.assertEqual(result["final_values"]["Inner_Iter"], 1999)
        self.assertEqual(result["physical_validation"], "not_validated")
        self.assertEqual(result["quality_summary"]["experimental"], "UNAVAILABLE")
        self.assertIn("SYNTHETIC", result["native_solver_execution"]["test_only"])
        self.assertEqual(
            result["raw_csv"], {"history": "history.csv", "surface": "surface_flow.csv"}
        )
        self.assertLess((work / "su2-bump-results.json").stat().st_size, 20000)
        validate_result(self.spec, read_json(work / "worker-result.json"))
        for invalid in (False, 0.0, None, 1):
            with self.subTest(exit_code=invalid), self.assertRaises(ValueError):
                process_results(
                    self.spec,
                    self.binary,
                    self.mesh,
                    self.controls,
                    work,
                    {**execution, "exit_code": invalid},
                )

    def test_exit_zero_full_budget_unconverged_fixture_never_green(self):
        work = self.root / "work"
        execution = synthetic_outputs(work, self.sources, self.mesh, residual=-4)
        result = process_results(
            self.spec, self.binary, self.mesh, self.controls, work, execution
        )
        self.assertEqual(result["steady_assessment"]["status"], "FAIL")
        self.assertEqual(
            result["observation_budget"]["completion"], "COMPLETE_FIXED_BUDGET"
        )
        receipt = read_json(work / "worker-result.json")
        self.assertEqual(receipt["numerical_checks"]["status"], "failed")
        validate_result(self.spec, receipt)

    def test_exit_zero_incomplete_or_extra_observation_history_is_refused(self):
        for count in (41, 101, 1999, 2001):
            with self.subTest(count=count):
                work = self.root / f"work{count}"
                execution = synthetic_outputs(
                    work, self.sources, self.mesh, count=count
                )
                with self.assertRaisesRegex(ValueError, "exactly2000 history"):
                    process_results(
                        self.spec,
                        self.binary,
                        self.mesh,
                        self.controls,
                        work,
                        execution,
                    )
                self.assertFalse((work / "worker-result.json").exists())
                self.assertFalse((work / "su2-bump-results.json").exists())

    def test_incomplete_screen_with_complete_history_is_refused(self):
        work = self.root / "work"
        execution = synthetic_outputs(work, self.sources, self.mesh)
        log = work / "solver.log"
        log.write_bytes(b"\n".join(log.read_bytes().splitlines()[:-1]) + b"\n")
        with self.assertRaisesRegex(ValueError, "exactly2000 screen"):
            process_results(
                self.spec, self.binary, self.mesh, self.controls, work, execution
            )
        self.assertFalse((work / "worker-result.json").exists())

    def test_screen_history_disagreement_and_nonfinite_outputs_rejected(self):
        work = self.root / "work"
        execution = synthetic_outputs(work, self.sources, self.mesh)
        log = work / "solver.log"
        original = log.read_bytes()
        log.write_bytes(original.replace(b"0.010000", b"0.020000", 1))
        with self.assertRaisesRegex(ValueError, "disagree"):
            process_results(
                self.spec, self.binary, self.mesh, self.controls, work, execution
            )
        with self.assertRaises(ValueError):
            parse_screen(b"Begin Solver\n| 0 | nan | -9 | .01 | .002 |\n")
        with self.assertRaises(ValueError):
            parse_screen(b"Begin Solver\n| 1 | -11 | -9 | .01 | .002 |\n")

    def test_work_byte_guard_rejects_oversized_outputs_without_engine(self):
        work = self.root / "work"
        work.mkdir()
        self.assertEqual(check_work_bound(work), 0)
        with (work / "SYNTHETIC-oversize").open("wb") as stream:
            stream.truncate(WORK_LIMIT_BYTES + 1)
        with self.assertRaisesRegex(SimulationStopped, "workfile_bound"):
            check_work_bound(work)


if __name__ == "__main__":
    unittest.main()
