"""Serial supplied-mesh Euler SU2 worker; numerical and physical claims separate."""

import argparse
import json
import math
import platform
import re
import shutil
from pathlib import Path

from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored
from aeroworkbench.adapters.su2 import (
    MEMORY_STOP_BYTES,
    MODES,
    file_hash,
    resource_policy,
    verify_case,
)
from aeroworkbench.adapters.su2_data import (
    evaluate_convergence,
    evaluate_regression,
    parse_history,
    parse_screen_regression,
    parse_surface,
    reference_scales,
    surface_to_si,
)
from aeroworkbench.domain.jobs import JobSpec

LABEL = (
    "Supplied-mesh 2D Euler CFD; inviscid numerical benchmark, physically unvalidated"
)


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


class OutputGuard:
    """Reject nonfinite/divergent native screen rows while the solver is live."""

    def __init__(self):
        self.started = False

    def __call__(self, line):
        if "Begin Solver" in line:
            self.started = True
        if re.search(r"\b(?:Error|Divergence)\s*(?::|detected)", line, re.I):
            raise SimulationStopped("solver_reported_error_or_divergence")
        if not self.started or not line.strip().startswith("|"):
            return
        columns = [v.strip() for v in line.strip().strip("|").split("|")]
        if not columns or not columns[0].isdigit():
            return
        if len(columns) != 5:
            raise SimulationStopped("malformed_solver_screen_row")
        try:
            values = [float(v) for v in columns[1:]]
        except ValueError as exc:
            raise SimulationStopped("malformed_solver_screen_number") from exc
        if not all(math.isfinite(v) for v in values):
            raise SimulationStopped("nonfinite_solver_screen_number")
        if any(abs(v) > 10000 for v in values[-2:]):
            raise SimulationStopped("divergent_solver_force_guard")


def process_results(spec, binary, mode, mesh, work, execution):
    """Require complete finite real outputs; process exit is only one input."""
    history = parse_history((work / "history.csv").read_bytes())
    if mode == "release_regression" and len(history) != MODES[mode]:
        raise ValueError("Release comparison requires exactly21 history rows")
    if len(history) > MODES[mode]:
        raise ValueError("History exceeds captured iteration limit")
    surface = parse_surface((work / "surface_flow.csv").read_bytes(), mesh)
    screen = parse_screen_regression((work / "solver.log").read_bytes())
    if len(history) <= 20 or any(
        abs(a - history[20][key]) > 0.500001e-6
        for key, a in zip(("rms[Rho]", "rms[RhoE]", "CL", "CD"), screen)
    ):
        raise ValueError("Printed regression row disagrees with native CSV history")
    angle = math.radians(1.25)
    for row in history:
        if not {"CFx", "CFy"} <= row.keys():
            raise ValueError("Captured aerodynamic output requires native CFx/CFy")
        expected = {
            "CL": -row["CFx"] * math.sin(angle) + row["CFy"] * math.cos(angle),
            "CD": row["CFx"] * math.cos(angle) + row["CFy"] * math.sin(angle),
        }
        if any(
            not math.isclose(row[k], v, abs_tol=1e-9, rel_tol=1e-10)
            for k, v in expected.items()
        ):
            raise ValueError(
                "Native forces disagree with alpha/frame coefficient transform"
            )
    regression = evaluate_regression(
        screen,
        returncode=execution["exit_code"],
    )
    convergence = evaluate_convergence(history, returncode=execution["exit_code"])
    quality = regression if mode == "release_regression" else convergence
    final = history[-1]
    scales = reference_scales()
    analysis = {
        "schema_version": 1,
        "data_class": "analysis",
        "method": "supplied_mesh_2D_Euler",
        "label": LABEL,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "fingerprint": spec.fingerprint,
        "solver": {"name": "SU2", "version": binary.version},
        "worker_environment": {
            "python": platform.python_version(),
            "architecture": platform.machine(),
            "system": platform.system(),
            "release": platform.release(),
            "worker_source_sha256": file_hash(Path(__file__).read_bytes()),
        },
        "mode": mode,
        "native_solver_execution": execution,
        "resource_policy": resource_policy(),
        "mesh_report": mesh.report(),
        "reference_scales": scales,
        "native_history": history,
        "native_surface": surface,
        "surface_si": surface_to_si(surface),
        "release_regression": regression,
        "convergence": convergence,
        "numerical_assessment": quality,
        "coefficient_references": {
            "frame": "x_aft_y_up_z_out_of_plane",
            "alpha_deg": 1.25,
            "area_m2": 1,
            "chord_m": 1,
            "moment_origin_m": [0.25, 0, 0],
            "dimensional_span_basis": (
                "2D section; S_ref/c_ref implies1m reference span, not a 3D wing"
            ),
            "CL": "-CFx*sin(alpha)+CFy*cos(alpha)",
            "CD": "CFx*cos(alpha)+CFy*sin(alpha); inviscid, excludes skin friction",
            "CMz": "positive counterclockwise/nose-down; q_inf*S*c denominator",
            "pressure_coefficient": (
                "(p-p_inf)/q_inf; primitive CSV values nondimensional"
            ),
        },
        "final_values": {
            k: final[k]
            for k in ("Inner_Iter", "CL", "CD", "CMz", "rms[Rho]", "rms[RhoE]")
        },
        "derived_final_loads": {
            "basis": (
                "Calculated from parsed coefficients and declared S_ref1m^2/c_ref1m; "
                "2D1m reference-span interpretation, not measured aircraft loads"
            ),
            "lift_N": final["CL"] * scales["dynamic_pressure_Pa"],
            "inviscid_drag_N": final["CD"] * scales["dynamic_pressure_Pa"],
            "nose_down_moment_N_m": final["CMz"] * scales["dynamic_pressure_Pa"],
        },
        "assumptions": [
            "Release-matched supplied5233-point mesh, steady2D Euler STANDARD_AIR",
            "Mach0.8, alpha1.25deg; Roe/MUSCL/Venkat, no turbulence or viscosity",
            "Short21-iteration regression cannot establish convergence",
            "Long-run residual and coefficient stability assessed separately",
            "Not NASA TMR; no matching measured targets/uncertainty supplied",
            "One supplied grid; no grid-convergence or aircraft/flight validation",
        ],
        "physical_validation": "not_validated",
    }
    write_json(work / "su2-results.json", analysis)
    names = (
        "run.cfg",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
        "history.csv",
        "surface_flow.csv",
        "su2-results.json",
    )
    artifacts = []
    for name in names:
        raw = (work / name).read_bytes()
        artifacts.append({"name": name, "bytes": len(raw), "sha256": file_hash(raw)})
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
                "status": "passed" if quality["status"] == "pass" else "failed",
                "checks": [
                    {
                        "name": quality["kind"],
                        "status": "passed" if quality["status"] == "pass" else "failed",
                    }
                ],
            },
            "physical_validation": {"status": "not_validated", "evidence": []},
            "values": [
                {"name": k, "value": final[k], "unit": "1", "data_class": "analysis"}
                for k in ("CL", "CD", "CMz")
            ],
            "artifacts": artifacts,
            "label": LABEL,
        },
    )
    return analysis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    job = parser.parse_args().job.resolve()
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    binary, mode, mesh = verify_case(spec, job / "inputs")
    binary.verify_file()
    work = job / "work"
    for name in ("run.cfg", "mesh_NACA0012_inv.su2"):
        shutil.copyfile(job / "inputs" / name, work / name)
    emit(0, "Starting actual serial supplied-mesh Euler benchmark")
    execution = run_monitored(
        [binary.path, "run.cfg", "-t", "1"],
        work,
        spec.timeout_s,
        MEMORY_STOP_BYTES,
        output_check=OutputGuard(),
    )
    emit(0.85, "Checking native histories, complete surface and frozen criteria")
    analysis = process_results(spec, binary, mode, mesh, work, execution)
    emit(
        1,
        "Native output parsed; numerical "
        + analysis["numerical_assessment"]["status"]
        + "; physical validation not established",
    )


if __name__ == "__main__":
    main()
