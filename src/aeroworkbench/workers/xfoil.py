"""Real isolated2D XFOIL worker. Raw solver bytes never masquerade as progress."""

import argparse
import hashlib
import json
import os
import resource
import selectors
import subprocess
import time
from pathlib import Path

from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.xfoil import (
    case_settings,
    command_script,
    parse_polar,
    parse_pressure,
    verify_case_inputs,
)
from aeroworkbench.domain.jobs import JobSpec, digest


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


def run_solver(binary, script, work, timeout):
    """Remain in the lease supervisor's group, including the native solver child."""
    binary.verify_file()
    path = work / "xfoil.in"
    path.write_text(script)
    started = time.monotonic()
    with path.open("rb") as source, (work / "xfoil.log").open("wb") as log:
        process = subprocess.Popen(
            [binary.path],
            stdin=source,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=work,
            env=dict(
                os.environ,
                DISPLAY="",
                GFORTRAN_UNBUFFERED_ALL="y",
                OMP_NUM_THREADS="1",
                OPENBLAS_NUM_THREADS="1",
            ),
        )
        write_json(
            work / "solver-process.json", {"pid": process.pid, "same_owned_group": True}
        )
        size = 0
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.get_map():
                    if time.monotonic() - started > timeout:
                        raise TimeoutError("XFOIL solver deadline exceeded")
                    for key, _ in selector.select(0.05):
                        chunk = os.read(key.fd, 8192)
                        if not chunk:
                            selector.unregister(key.fd)
                            continue
                        size += len(chunk)
                        if size > 2 * 1024 * 1024:
                            raise ValueError("XFOIL raw log exceeds2MiB")
                        log.write(chunk)
            code = process.wait(timeout=1)
            if code:
                raise ValueError(f"XFOIL exited{code}; raw output retained")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=0.5)
            process.stdout.close()
    return {
        "pid": process.pid,
        "exit_code": code,
        "elapsed_s": time.monotonic() - started,
        "native_solver_peak_rss_bytes": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
        "peak_rss_basis": "macOS child maximum; worker launches one solver",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    job = parser.parse_args().job.resolve()
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    binary, conditions, sweep = case_settings(spec)
    profile = verify_case_inputs(spec, job / "inputs")
    if digest(profile) != json.loads(spec.settings_json)["profile_sha256"]:
        raise ValueError("Captured normalized profile differs from settings")
    work = job / "work"
    emit(0, "Isolated 2D XFOIL: starting real native solver")
    execution = run_solver(
        binary, command_script(conditions, sweep), work, spec.timeout_s
    )
    emit(0.8, "Isolated 2D XFOIL: checking converged polar rows")
    points = parse_polar((work / "polar.txt").read_text(), conditions, sweep)
    for index, point in enumerate(points):
        cp = work / f"raw-cp-{index:02d}.dat"
        point["pressure"] = (
            parse_pressure(cp.read_text(), sweep.panels)
            if point["status"] == "converged"
            else None
        )
        point["failure_reason"] = (
            None if point["status"] == "converged" else "no_converged_polar_row"
        )
    analysis = {
        "schema_version": 1,
        "data_class": "analysis",
        "method": "isolated_2D_airfoil",
        "label": "Isolated 2D airfoil results — not full-wing or aircraft performance",
        "source_geometry": spec.to_dict()["geometry"],
        "fingerprint": spec.fingerprint,
        "solver": {"name": "XFOIL", "version": binary.version},
        "profile": {
            "name": profile["name"],
            "trailing_edge": profile["trailing_edge"],
            "input_points": len(profile["points"]),
            "profile_sha256": digest(profile),
        },
        "native_solver_execution": execution,
        "conditions": conditions.to_dict(),
        "sweep": sweep.to_dict(),
        "points": points,
        "coefficient_references": {
            "input_chord": 1,
            "physical_chord_m": conditions.chord_m,
            "moment_reference_x": 0.25,
            "moment_reference_y": 0,
            "pressure_x": "normalized input x (aft), not repaneled arclength",
            "force_units": "dimensionless coefficients; no dimensional forces inferred",
        },
        "assumptions": [
            "Single element, steady isolated2D, fixed chord Re/Mach",
            "Integral boundary layer/e^n transition; "
            "potential flow with Karman-Tsien correction",
            "Source coordinates spline-repaneled by XFOIL; canonical CAD unchanged",
            "Near separation/stall or shocks accuracy is not established",
            "Nonconverged coefficients and pressures are null; no interpolation",
        ],
        "physical_validation": "not_validated",
    }
    write_json(work / "airfoil-results.json", analysis)
    artifacts = []
    names = [
        "xfoil.in",
        "xfoil.log",
        "polar.txt",
        "paneled.dat",
        "airfoil-results.json",
    ] + [f"raw-cp-{index:02d}.dat" for index in range(len(points))]
    for name in names:
        path = work / name
        if not path.exists():
            continue
        raw = path.read_bytes()
        artifacts.append(
            {"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        )
    passed = all(point["status"] == "converged" for point in points)
    checks = [
        {
            "name": f"Convergence at alpha={p['alpha_deg']:g}deg",
            "status": "passed" if p["status"] == "converged" else "failed",
        }
        for p in points
    ]
    values = [
        {
            "name": f"{name}_alpha_{p['alpha_deg']:g}_deg",
            "value": p[name],
            "unit": "1",
            "data_class": "analysis",
        }
        for p in points
        if p["status"] == "converged"
        for name in ("cl", "cd", "cm_c4")
    ]
    write_json(
        work / "worker-result.json",
        {
            "schema_version": 1,
            "job_id": spec.id,
            "fingerprint": spec.fingerprint,
            "data_class": "analysis",
            "adapter_id": spec.adapter_id,
            "adapter_version": spec.adapter_version,
            "solver_name": "XFOIL",
            "solver_version": binary.version,
            "numerical_checks": {
                "status": "passed" if passed else "failed",
                "checks": checks,
            },
            "physical_validation": {"status": "not_validated", "evidence": []},
            "values": values,
            "artifacts": artifacts,
            "label": analysis["label"],
        },
    )
    emit(
        1,
        "Isolated 2D XFOIL: actual outputs parsed; physical validation not established",
    )


if __name__ == "__main__":
    main()
