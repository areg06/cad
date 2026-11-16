"""Serial official 3D Euler benchmark; isolated hybrid check precedes native CFD."""

import argparse
import json
import math
import platform
import shutil
import sys
import traceback
from pathlib import Path

from aeroworkbench.adapters.fluid_mesh import parse_fluid_mesh
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import run_monitored
from aeroworkbench.adapters.su2 import file_hash
from aeroworkbench.adapters.su2_data import parse_screen_regression
from aeroworkbench.adapters.su2_wing import (
    MEMORY_STOP_BYTES,
    MESH_ORDERING_ERRATUM_SHA256,
    MODES,
    PRISM_ORDERING,
    WORK_BYTES,
    resource_policy,
    verify_case,
)
from aeroworkbench.adapters.su2_wing_data import (
    COUNTS,
    MARKERS,
    MESH_NAME,
    MESH_SHA256,
    REGRESSION_FIELDS,
    SECTION_SHA256,
    actual_scales,
    evaluate_regression,
    mesh_sections,
    parse_history,
    parse_surface,
    steady_policy,
)
from aeroworkbench.domain.cfd_quality import assess_steady
from aeroworkbench.domain.jobs import JobSpec, canonical
from aeroworkbench.workers.su2 import OutputGuard, emit

LABEL = "Official release 3D ONERA M6 Euler/slip CFD; physically unvalidated"
EXECUTION_OK = "executed_not_yet_numerically_validated"
SOURCE_FILES = (
    "adapters/su2_wing.py",
    "adapters/su2_wing_data.py",
    "workers/su2_wing.py",
    "adapters/fluid_mesh.py",
    "domain/cfd_quality.py",
    "adapters/su2.py",
    "adapters/su2_data.py",
    "adapters/simulation_process.py",
    "workers/su2.py",
)


def execution_sources():
    package = Path(__file__).resolve().parents[1]
    return {name: file_hash((package / name).read_bytes()) for name in SOURCE_FILES}


def workspace_bound(work):
    count, total = 0, 0
    for path in Path(work).rglob("*"):
        count += 1
        if count > 64 or path.is_symlink():
            raise ValueError("Unsupported 3D worker output inventory")
        if path.is_file():
            total += path.stat().st_size
    if total > WORK_BYTES - 16384:
        raise ValueError("3D worker workspace exceeds frozen16MiB budget")
    if shutil.disk_usage(work).free < MEMORY_STOP_BYTES:
        raise ValueError("Frozen512MiB free disk reserve unavailable")


class BoundedOutput(OutputGuard):
    def __init__(self, work):
        super().__init__()
        self.work = work

    def __call__(self, line):
        workspace_bound(self.work)
        super().__call__(line)


def _execution_pass(execution):
    return (
        isinstance(execution, dict)
        and execution.get("status") == EXECUTION_OK
        and type(execution.get("exit_code")) is int
        and execution["exit_code"] == 0
    )


def mesh_check(job):
    """Heavy graph exists only inside this owned, monitored subprocess."""
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    _, _, geometry = verify_case(spec, job / "inputs")
    section, source = mesh_sections((job / "inputs" / MESH_NAME).read_bytes())
    mesh = parse_fluid_mesh(
        section, MARKERS, wall_marker="WING", prism_ordering=PRISM_ORDERING
    )
    diagnostics = mesh.report()
    if (
        diagnostics["points"] != 38810
        or diagnostics["cells"] != 140244
        or diagnostics["cells_by_type"] != COUNTS
        or diagnostics["mesh_sha256"] != SECTION_SHA256
        or diagnostics["prism_node_ordering"]["input_profile"] != PRISM_ORDERING
    ):
        raise ValueError("Independent hybrid mesh counts/identity mismatch")
    wing = mesh.markers["WING"]
    ids = sorted({i for face in wing for i in face.nodes})
    if (
        ids != geometry["point_ids"]
        or [list(mesh.points[i]) for i in ids] != geometry["points"]
        or [list(face.nodes) for face in wing] != geometry["triangles"]
    ):
        raise ValueError("Independent mesh WING differs from captured surface")
    write_json(
        job / "work/mesh-diagnostics.json",
        {
            "schema_version": 1,
            "job_id": spec.id,
            "fingerprint": spec.fingerprint,
            "status": "PASS",
            "source": source,
            "mesh_ordering_erratum_sha256": MESH_ORDERING_ERRATUM_SHA256,
            "geometry_sha256": spec.geometry.sha256,
            "independent": diagnostics,
            "y_plus": {
                "status": "NOT_APPLICABLE",
                "reason": "Euler/slip; no viscous model",
            },
            "shape_quality_policy": "diagnostic; no invented hybrid quality threshold",
        },
    )


def _mesh_report(spec, work, execution):
    data = read_json(work / "mesh-diagnostics.json")
    if (
        not _execution_pass(execution)
        or data.get("job_id") != spec.id
        or data.get("fingerprint") != spec.fingerprint
        or data.get("status") != "PASS"
        or data.get("geometry_sha256") != spec.geometry.sha256
        or data.get("source", {}).get("raw_sha256") != MESH_SHA256
        or data.get("independent", {}).get("mesh_sha256") != SECTION_SHA256
        or data.get("mesh_ordering_erratum_sha256") != MESH_ORDERING_ERRATUM_SHA256
        or data.get("independent", {})
        .get("prism_node_ordering", {})
        .get("input_profile")
        != PRISM_ORDERING
    ):
        raise ValueError("Successful independent mesh verification identity required")
    return data


def process_results(
    spec, binary, mode, geometry, work, execution, mesh_execution, source_hashes
):
    """Complete outputs and frozen numerical policies are independent of exit0."""
    if not _execution_pass(execution):
        raise ValueError("Successful monitored native execution required")
    if file_hash(canonical(geometry).encode()) != spec.geometry.sha256:
        raise ValueError("Captured surface geometry hash required for postprocessing")
    if execution_sources() != source_hashes:
        raise ValueError(
            "Execution source changed; preserve raw data without acceptance"
        )
    mesh = _mesh_report(spec, work, mesh_execution)
    history = parse_history((work / "history.csv").read_bytes())
    if (
        len(history) > MODES[mode][0]
        or mode == "release_regression"
        and len(history) != 11
    ):
        raise ValueError("Native history count differs from frozen iteration mode")
    surface = parse_surface((work / "surface_flow.csv").read_bytes(), geometry)
    screen = (work / "solver.log").read_bytes()
    printed = parse_screen_regression(screen, iteration=10)
    if len(history) < 11 or any(
        abs(v - history[10][key]) > 0.500001e-6
        for key, v in zip(REGRESSION_FIELDS, printed)
    ):
        raise ValueError("Printed index10 differs from complete CSV history")
    angle = math.radians(3.06)
    for row in history:
        transformed = {
            "CL": -row["CFx"] * math.sin(angle) + row["CFz"] * math.cos(angle),
            "CD": row["CFx"] * math.cos(angle) + row["CFz"] * math.sin(angle),
        }
        if any(
            not math.isclose(row[k], v, abs_tol=1e-9, rel_tol=1e-10)
            for k, v in transformed.items()
        ):
            raise ValueError("3D forces disagree with alpha/frame transformation")
    scales = actual_scales(history, screen)
    regression = evaluate_regression(printed, returncode=execution["exit_code"])
    steady = assess_steady(history, steady_policy(), execution_completed=True)
    assessment = regression if mode == "release_regression" else steady
    final = history[-1]
    load_scale = scales["dynamic_pressure_Pa"] * scales["reference_area_m2"]
    data = {
        "schema_version": 1,
        "data_class": "analysis",
        "label": LABEL,
        "method": "supplied_official_release_hybrid_3D_Euler",
        "fingerprint": spec.fingerprint,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "mode": mode,
        "solver": {"name": "SU2", "version": binary.version},
        "worker_environment": {
            "python": platform.python_version(),
            "architecture": platform.machine(),
            "system": platform.system(),
        },
        "execution_sources_before": source_hashes,
        "execution_sources_after": execution_sources(),
        "mesh_diagnostics": mesh,
        "mesh_verifier_execution": mesh_execution,
        "native_execution": execution,
        "resource_policy": resource_policy(mode),
        "raw_csv": {"history": "history.csv", "surface": "surface_flow.csv"},
        "history": {
            "rows": len(history),
            "columns": list(history[0]),
            "last_iteration": final["Inner_Iter"],
            "all_fields_finite": True,
        },
        "surface": {
            "rows": len(surface),
            "columns": list(surface[0]),
            "complete_WING_PointID_coverage": True,
            "raw_source_coordinates_match": True,
            "Cp_pressure_scale_consistent": True,
            "native_primitives": "nondimensional; explicit scales provided",
            "y_plus": "NOT_APPLICABLE: Euler/slip",
        },
        "scales": scales,
        "official_regression": regression,
        "steady_assessment": steady,
        "numerical_assessment": assessment,
        "final_values": {
            k: final[k]
            for k in (
                "Inner_Iter",
                "CL",
                "CD",
                "CMy",
                "rms[Rho]",
                "rms[RhoE]",
                "RefForce",
            )
        },
        "derived_final_loads": {
            "lift_N": final["CL"] * load_scale,
            "inviscid_drag_N": final["CD"] * load_scale,
            "nose_up_pitch_N_m": final["CMy"] * load_scale,
            "basis": "half-wing; native autoAref and REF_LENGTH1m; no doubling",
        },
        "limitations": [
            "Exact release grid, not larger tutorial reproduction",
            "Euler excludes viscosity, turbulence and skin-friction drag",
            "Official11-iteration regression is not steady convergence",
            "No independent 3D refinement/domain-size study",
            "NASA finite-Re comparison requires separate qualified assessment",
            "Positive cell mappings/geometric spacing do not prove flow accuracy",
        ],
        "physical_validation": "not_validated",
    }
    write_json(work / "su2-wing-results.json", data)
    names = (
        "run.cfg",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
        "history.csv",
        "surface_flow.csv",
        "su2-wing-results.json",
        "mesh-diagnostics.json",
        "mesh-check.log",
        "mesh-check-monitor.json",
        "mesh-check-process.json",
    )
    artifacts = []
    for name in names:
        size, checksum = file_digest(work / name, 8 * 1024 * 1024)
        artifacts.append({"name": name, "bytes": size, "sha256": checksum})
    workspace_bound(work)
    passed = assessment["status"] == "PASS"
    write_json(
        work / "worker-result.json",
        {
            "schema_version": 1,
            "job_id": spec.id,
            "fingerprint": spec.fingerprint,
            "data_class": "analysis",
            "adapter_id": spec.adapter_id,
            "adapter_version": spec.adapter_version,
            "solver_name": "SU2",
            "solver_version": binary.version,
            "numerical_checks": {
                "status": "passed" if passed else "failed",
                "checks": [
                    {
                        "name": "official_serial_regression"
                        if mode == "release_regression"
                        else "steady_policy",
                        "status": "passed" if passed else "failed",
                    }
                ],
            },
            "physical_validation": {"status": "not_validated", "evidence": []},
            "values": [
                {"name": k, "value": final[k], "unit": "1", "data_class": "analysis"}
                for k in ("CL", "CD", "CMy")
            ],
            "artifacts": artifacts,
            "label": LABEL,
        },
    )
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--mesh-check", action="store_true")
    args = parser.parse_args()
    job = args.job.resolve()
    if args.mesh_check:
        mesh_check(job)
        return
    stage, sources = "validate_inputs", execution_sources()
    work = job / "work"
    try:
        spec = JobSpec.from_dict(read_json(job / "spec.json"))
        binary, mode, geometry = verify_case(spec, job / "inputs")
        binary.verify_file()
        workspace_bound(work)
        stage = "independent_hybrid_mesh_verifier"
        emit(0, "Checking unchanged supplied hybrid mesh in separate bounded process")
        check_work = work / "mesh-check"
        check_work.mkdir(exist_ok=False)
        try:
            mesh_execution = run_monitored(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "aeroworkbench.workers.su2_wing",
                    "--job",
                    str(job),
                    "--mesh-check",
                ],
                check_work,
                120,
                MEMORY_STOP_BYTES,
            )
        finally:
            for src, target in (
                ("solver.log", "mesh-check.log"),
                ("simulation-monitor.json", "mesh-check-monitor.json"),
                ("solver-process.json", "mesh-check-process.json"),
            ):
                if (check_work / src).exists():
                    (check_work / src).rename(work / target)
            check_work.rmdir()
        # ru_maxrss is a process-wide maximum across both serial children.
        mesh_execution["peak_basis"] = (
            "process-wide child maximum: verifier is first child"
        )
        write_json(work / "mesh-check-monitor.json", mesh_execution)
        _mesh_report(spec, work, mesh_execution)
        if execution_sources() != sources:
            raise ValueError(
                "Execution implementation changed during independent verification"
            )
        stage = "native_SU2"
        for name in ("run.cfg", MESH_NAME):
            shutil.copyfile(job / "inputs" / name, work / name)
        workspace_bound(work)
        binary.verify_file()
        emit(0.15, "Hybrid verifier exited; starting actual serial release3D Euler")
        execution = run_monitored(
            [binary.path, "run.cfg", "-t", "1"],
            work,
            MODES[mode][1],
            MEMORY_STOP_BYTES,
            output_check=BoundedOutput(work),
        )
        execution["peak_basis"] = (
            "process-wide child maximum across earlier verifier and native; "
            "sampled native RSS/footprint is stage-specific"
        )
        write_json(work / "simulation-monitor.json", execution)
        stage = "bounded_postprocessing"
        emit(
            0.85,
            "Checking native3D fields, references and separate scientific states",
        )
        result = process_results(
            spec, binary, mode, geometry, work, execution, mesh_execution, sources
        )
        emit(
            1,
            "Native outputs parsed; numerical "
            + result["numerical_assessment"]["status"]
            + "; physical validation not established",
        )
    except BaseException as exc:
        write_json(
            work / "worker-error.json",
            {
                "schema_version": 1,
                "stage": stage,
                "error_type": type(exc).__name__,
                "error": str(exc)[:2000],
                "traceback": traceback.format_exc()[-8000:],
                "execution_sources_before": sources,
                "execution_sources_after": execution_sources(),
            },
        )
        # The host merges stderr into its JSON protocol stream. Keep the full
        # traceback in the bounded artifact and emit a valid failure log event.
        print(
            json.dumps(
                {"type": "log", "message": stage + " failed: " + str(exc)[:500]}
            ),
            flush=True,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
