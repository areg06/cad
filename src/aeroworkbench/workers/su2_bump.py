"""Isolated worker for the registered small, supplied-source Euler channel."""

import argparse
import json
import math
import platform
import shutil
import traceback
from pathlib import Path

from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored
from aeroworkbench.adapters.su2 import file_hash
from aeroworkbench.adapters.su2_bump import (
    ITERATIONS,
    MEMORY_STOP_BYTES,
    NATIVE_TIMEOUT_S,
    OBSERVATION_ERRATUM_SHA256,
    RUNTIME_ERRATUM_SHA256,
    WORK_LIMIT_BYTES,
    adapter_for,
    implementation_hashes,
    observation_policy,
    resource_policy,
    verify_case,
)
from aeroworkbench.adapters.su2_bump_data import (
    fixed_apex,
    parse_history,
    parse_surface,
    reference_scales,
    steady_policy,
)
from aeroworkbench.adapters.su2_data import _ascii, _finite, _integer
from aeroworkbench.domain.cfd_quality import assess_steady
from aeroworkbench.domain.jobs import JobSpec
from aeroworkbench.workers.su2 import OutputGuard as NativeOutputGuard

LABEL = "Supplied-source 2D Euler channel; numerical study, physically unvalidated"


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


def check_work_bound(work):
    """Sample a strict work-file bound; this is not an OS disk quota."""
    total, count = 0, 0
    for path in Path(work).rglob("*"):
        if path.is_symlink():
            raise SimulationStopped("channel_work_symlink")
        if path.is_file():
            count += 1
            total += path.stat().st_size
    if count > 32 or total > WORK_LIMIT_BYTES:
        raise SimulationStopped("channel_workfile_bound")
    return total


class OutputGuard:
    def __init__(self, work):
        self.work = Path(work)
        self.native = NativeOutputGuard()

    def __call__(self, line):
        check_work_bound(self.work)
        self.native(line)


def parse_screen(raw):
    """Actual captured five-field screen rows, six decimal places per source."""
    text = _ascii(raw, 2 * 1024 * 1024, "Channel screen")
    started, result = False, []
    for line in text.splitlines():
        if "Begin Solver" in line:
            started = True
        if not started or not line.strip().startswith("|"):
            continue
        fields = [s.strip() for s in line.strip().strip("|").split("|")]
        if not fields or not fields[0].isdigit():
            continue
        if len(fields) != 5:
            raise ValueError("Unexpected channel native screen format")
        iteration = _integer(fields[0], "screen iteration", ITERATIONS - 1)
        if iteration != len(result):
            raise ValueError("Screen iteration coverage is not contiguous from0")
        result.append(tuple(_finite(v, "screen number") for v in fields[1:]))
    if not started or not result:
        raise ValueError("Missing actual channel solver screen")
    if len(result) != ITERATIONS:
        raise ValueError("Fixed observation budget requires exactly2000 screen rows")
    return tuple(result)


def process_results(spec, binary, mesh, controls, work, execution):
    """Parse complete real outputs; injectable only for explicitly SYN tests."""
    work = Path(work)
    check_work_bound(work)
    adapter_for(binary).validate_spec(spec)
    if (
        type(execution.get("exit_code")) is not int
        or execution["exit_code"] != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
    ):
        raise ValueError("Completed monitored native execution required")
    history_raw = (work / "history.csv").read_bytes()
    surface_raw = (work / "surface_flow.csv").read_bytes()
    history = parse_history(history_raw)
    if len(history) != ITERATIONS:
        raise ValueError("Fixed observation budget requires exactly2000 history rows")
    surface = parse_surface(surface_raw, mesh)
    screen = parse_screen((work / "solver.log").read_bytes())
    if len(screen) != len(history):
        raise ValueError("Screen and history iteration counts differ")
    for row, printed in zip(history, screen):
        if any(
            abs(row[name] - value) > 0.500001e-6
            for name, value in zip(("rms[Rho]", "rms[RhoE]", "CL", "CD"), printed)
        ):
            raise ValueError("Screen and CSV history disagree")
        if not {"CFx", "CFy"} <= row.keys() or any(
            not math.isclose(row[name], row[force], abs_tol=1e-9, rel_tol=1e-10)
            for name, force in (("CL", "CFy"), ("CD", "CFx"))
        ):
            raise ValueError("Channel forces disagree with alpha0 x/y transform")
    steady = assess_steady(history, steady_policy(), execution_completed=True)
    apex = fixed_apex(surface, controls)
    final = history[-1]
    analysis = {
        "schema_version": 1,
        "data_class": "analysis",
        "method": "supplied_source_2D_Euler_channel",
        "label": LABEL,
        "fingerprint": spec.fingerprint,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "solver": {"name": "SU2", "version": binary.version},
        "controls": controls,
        "resource_policy": resource_policy(),
        "runtime_budget_erratum_sha256": RUNTIME_ERRATUM_SHA256,
        "observation_budget": {
            **observation_policy(),
            "erratum_sha256": OBSERVATION_ERRATUM_SHA256,
            "observed_history_rows": len(history),
            "observed_screen_rows": len(screen),
            "completion": "COMPLETE_FIXED_BUDGET",
            "native_stop_qualification": (
                "Early-stop monitoring is disabled inside the fixed budget. "
                "A native maximum-iteration exit is expected; numerical "
                "criteria are assessed separately, without a native "
                "all-convergence or physical-validation claim."
            ),
        },
        "native_solver_execution": execution,
        "worker_environment": {
            "python": platform.python_version(),
            "architecture": platform.machine(),
            "system": platform.system(),
            "implementation_sha256": implementation_hashes(),
        },
        "mesh_report": mesh.report(),
        "reference_scales": reference_scales(),
        "raw_csv": {"history": "history.csv", "surface": "surface_flow.csv"},
        "raw_csv_identity": {
            "history": {
                "sha256": file_hash(history_raw),
                "bytes": len(history_raw),
                "rows": len(history),
            },
            "surface": {
                "sha256": file_hash(surface_raw),
                "bytes": len(surface_raw),
                "rows": len(surface),
            },
        },
        "steady_assessment": steady,
        "numerical_assessment": steady,
        "fixed_apex": apex,
        "final_values": {
            **{
                name: final[name]
                for name in ("Inner_Iter", "rms[Rho]", "rms[RhoE]", "CL", "CD", "CMz")
            },
            "Cp_apex": apex["value"],
        },
        "quality_summary": {
            "setup": "PASS",
            "execution": "PASS",
            "numerical": steady["status"],
            "experimental": "UNAVAILABLE",
        },
        "physical_validation": "not_validated",
        "scope": {
            "flow": (
                "2D Euler/slip, boundary-driven approximately Mach 0.1 per "
                "source; initial/reference Mach 0.5 is not the boundary Mach."
            ),
            "surface_primitives": (
                "DIMENSIONAL SI values; signed Cp uses reference 101300 Pa/q17727.5 Pa."
            ),
            "coefficient_axes": (
                "x downstream/y up; CL=CFy, CD=CFx. CMz right-handed "
                "counterclockwise, not an aircraft nose convention."
            ),
            "near_wall": (
                "Geometric first offwall NODE distances; Euler y+ "
                "NOT_APPLICABLE, no viscous boundary-layer adequacy claim."
            ),
            "mesh_study": (
                "One case only. Root compares compatible registered levels/"
                "domain variants; this result alone proves no asymptotic range."
            ),
            "experiment": (
                "No matched pressure/force experiment or physical validation "
                "target supplied."
            ),
            "observation_window": (
                "Contract2 preregisters CONV_STARTITER2000/ITER2000; "
                "contract3 changes only external time budgets to240s native/"
                "260s overall. Original source start10 and all earlier "
                "protocols are preserved. Physical/update equations and "
                "postprocessed density/force criteria are unchanged."
            ),
        },
    }
    write_json(work / "su2-bump-results.json", analysis)
    if (work / "su2-bump-results.json").stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Compact channel analysis exceeds JSON reader bound")
    check_work_bound(work)
    names = (
        "run.cfg",
        "mesh_channel.su2",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
        "history.csv",
        "surface_flow.csv",
        "su2-bump-results.json",
    )
    passed = steady["status"] == "PASS"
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
                        "name": "registered_history_stability_and_pressure",
                        "status": "passed" if passed else "failed",
                    }
                ],
            },
            "physical_validation": {"status": "not_validated", "evidence": []},
            "values": [
                {
                    "name": name,
                    "value": analysis["final_values"][name],
                    "unit": "1",
                    "data_class": "analysis",
                }
                for name in ("CL", "CD", "CMz", "Cp_apex")
            ],
            "artifacts": [
                {
                    "name": name,
                    "bytes": (work / name).stat().st_size,
                    "sha256": file_hash((work / name).read_bytes()),
                }
                for name in names
            ],
            "label": LABEL,
        },
    )
    check_work_bound(work)
    return analysis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True, type=Path)
    job = parser.parse_args().job.resolve()
    work = job / "work"
    stage, sources = "validate_inputs", {}
    try:
        sources = implementation_hashes()
        spec = JobSpec.from_dict(read_json(job / "spec.json"))
        binary, mesh, controls = verify_case(spec, job / "inputs")
        binary.verify_file()
        for name in ("run.cfg", "mesh_channel.su2"):
            shutil.copyfile(job / "inputs" / name, work / name)
        check_work_bound(work)
        stage = "native_SU2"
        emit(0, "Starting registered supplied-source serial Euler channel case")
        execution = run_monitored(
            [binary.path, "run.cfg", "-t", "1"],
            work,
            NATIVE_TIMEOUT_S,
            MEMORY_STOP_BYTES,
            output_check=OutputGuard(work),
        )
        check_work_bound(work)
        stage = "verify_after_execution"
        # Recheck original inputs/code/binary and actual staged solver inputs.
        verify_case(spec, job / "inputs")
        binary.verify_file()
        for name in ("run.cfg", "mesh_channel.su2"):
            if (work / name).read_bytes() != (job / "inputs" / name).read_bytes():
                raise ValueError("Native execution changed a staged input")
        stage = "bounded_postprocessing"
        emit(0.85, "Assessing finite dimensional pressure and independent history")
        result = process_results(spec, binary, mesh, controls, work, execution)
        emit(
            1,
            "Numerical assessment "
            + result["steady_assessment"]["status"]
            + "; physical validation not established",
        )
    except BaseException as exc:
        if work.is_dir():
            write_json(
                work / "worker-error.json",
                {
                    "schema_version": 1,
                    "stage": stage,
                    "error_type": type(exc).__name__,
                    "error": str(exc)[:2000],
                    "traceback": traceback.format_exc()[-8000:],
                    "execution_sources_before": sources,
                    "execution_sources_after": implementation_hashes(),
                },
            )
        # The host merges stderr into its JSON stream. Preserve the traceback
        # in the bounded work artifact and emit only a valid protocol event.
        print(
            json.dumps(
                {"type": "log", "message": stage + " failed: " + str(exc)[:500]}
            ),
            flush=True,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
