"""Isolated one-way wing-reference worker. Never imports FreeCAD or Qt."""

import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
import traceback
from pathlib import Path

from aeroworkbench.adapters.calculix_load_transfer import (
    POLICY,
    adapter_for,
    implementation_hashes,
    verify_case,
)
from aeroworkbench.adapters.calculix_wing_data import assess_wing_output, parse_wing_dat
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored
from aeroworkbench.domain.jobs import JobSpec
from aeroworkbench.domain.load_transfer import to_solver

MAIN = "load-transfer-results.json"
LABEL = (
    "One-way static analytic-to-wing mathematical verification; physically unvalidated"
)


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


def check_work(work):
    total = count = 0
    for path in Path(work).rglob("*"):
        if path.is_symlink():
            raise SimulationStopped("wing_work_symlink")
        if path.is_file():
            total += path.stat().st_size
            count += 1
    if total > POLICY["workfile_limit_bytes"] or count > 32:
        raise SimulationStopped("wing_workfile_bound")
    return total


class OutputGuard:
    def __init__(self, work):
        self.work = Path(work)

    def __call__(self, line):
        check_work(self.work)
        if "*ERROR" in line.upper():
            raise SimulationStopped("native_CalculiX_error: " + line[:500])


def analysis_from_raw(spec, verified, raw, execution):
    binary, p, source, mesh, material, mapping, settings, input_report = verified
    adapter_for(binary).validate_spec(spec)
    if (
        type(execution.get("exit_code")) is not int
        or execution["exit_code"] != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
    ):
        raise ValueError("Completed monitored native wing execution required")
    output = parse_wing_dat(raw, mesh)
    assessment = assess_wing_output(mesh, mapping, input_report, output)
    label = (
        "SYNTHETIC injected field fixture; no native structural solve"
        if execution.get("test_only")
        else LABEL
    )
    analysis = {
        "schema_version": 1,
        "data_class": "analysis",
        "label": label,
        "fingerprint": spec.fingerprint,
        "case_key": settings["case_key"],
        "source_case_id": source.id,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh_stamp": spec.to_dict()["mesh"],
        "source_load_case": source.to_dict(),
        "receiver_interface": mesh.receiver.to_dict(),
        "source_policy_sha256": settings["protocol_sha256"],
        "material": material.to_dict(),
        "solver": {
            "name": "CalculiX",
            "version": binary.version,
            "binary_sha256": binary.sha256,
        },
        "frames": {
            "source_and_report": "aircraft_frd",
            "solver": "structural_xyz",
            "proper_rotation": "(x,y,z) -> (y,x,-z)",
        },
        "units": {
            "position": "m",
            "force": "N",
            "moment": "N*m",
            "pressure": "Pa",
            "sectional_force": "N/m",
        },
        "coupling": "one_way_static",
        "mapping": mapping,
        "input_verification": input_report,
        "assessment": assessment,
        "native_execution": execution,
        "native_table_coverage": {
            "displacements": len(output.displacements),
            "printed_root_RF": len(output.printed_external_RF),
        },
        "implementation_sha256": settings["implementation_sha256"],
        "raw_DAT": {
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        },
        "quality_states": {
            "setup": "PASS",
            "execution": "PASS",
            "mapping": mapping["mapping_checks"]["status"],
            "serialization": input_report["serialization_checks"]["status"],
            "native_equilibrium": assessment["status"],
            "experimental": "UNAVAILABLE",
        },
        "physical_validation": "not_validated",
        "strength_allowable": "NOT_DEFINED",
        "scope": p["unsupported"],
    }
    return output, analysis


def write_visual_data(work, mesh, mapping, input_report, output):
    work = Path(work)
    with (work / "mapped-loads.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "node",
                "x_FRD_m",
                "y_FRD_m",
                "z_FRD_m",
                "Fx_FRD_N",
                "Fy_FRD_N",
                "Fz_FRD_N",
            )
        )
        for row in mapping["nodal_loads"]:
            writer.writerow((row["node"], *row["position_m"], *row["force_N"]))
    cload = {
        row["node"]: row["force_N"]
        for row in input_report["decoded_nodal_loads_solver_N"]
    }
    with (work / "support-reactions.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "node",
                "x_FRD_m",
                "y_FRD_m",
                "z_FRD_m",
                "printed_RF_x_FRD_N",
                "printed_RF_y_FRD_N",
                "printed_RF_z_FRD_N",
                "applied_root_x_FRD_N",
                "applied_root_y_FRD_N",
                "applied_root_z_FRD_N",
                "support_x_FRD_N",
                "support_y_FRD_N",
                "support_z_FRD_N",
            )
        )
        for n in mesh.fixed:
            rf = to_solver(output.printed_external_RF[n])
            applied = to_solver(cload.get(n, (0, 0, 0)))
            writer.writerow(
                (
                    n,
                    *to_solver(input_report["decoded_nodes_solver_m"][n - 1]),
                    *rf,
                    *applied,
                    *(a - b for a, b in zip(rf, applied)),
                )
            )


def process_results(spec, verified, work, execution):
    work = Path(work)
    check_work(work)
    output, analysis = analysis_from_raw(
        spec, verified, (work / "wing.dat").read_bytes(), execution
    )
    _, _, _, mesh, _, mapping, _, input_report = verified
    write_visual_data(work, mesh, mapping, input_report, output)
    write_json(work / MAIN, analysis)
    names = [
        MAIN,
        "wing.inp",
        "wing.dat",
        "input-verification.json",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
        "mapped-loads.csv",
        "support-reactions.csv",
        "worker-runtime.json",
    ]
    names.extend(
        name for name in ("wing.sta", "wing.cvg", "wing.frd") if (work / name).is_file()
    )
    artifacts = []
    for name in names:
        size, checksum = file_digest(work / name, 8 * 1024 * 1024)
        artifacts.append({"name": name, "bytes": size, "sha256": checksum})
    assessment = analysis["assessment"]
    values = []
    for prefix, totals in (
        ("source_FRD", mapping["source_totals"]),
        ("support_FRD", assessment["physical_support_reaction_FRD"]),
    ):
        values.extend(
            (prefix + "_force_" + axis, value, "N")
            for axis, value in zip("xyz", totals["force_N"])
        )
        values.extend(
            (prefix + "_moment_" + axis, value, "N*m")
            for axis, value in zip("xyz", totals["moment_N_m"])
        )
    values.extend(
        (
            (
                "mapping_force_normalized_L2",
                mapping["mapping_checks"]["force_N"]["normalized_L2"],
                "1",
            ),
            (
                "mapping_moment_normalized_L2",
                mapping["mapping_checks"]["moment_N_m"]["normalized_L2"],
                "1",
            ),
            (
                "native_force_normalized_L2",
                assessment["native_solver_equilibrium"]["force_N"]["normalized_L2"],
                "1",
            ),
            (
                "native_moment_normalized_L2",
                assessment["native_solver_equilibrium"]["moment_N_m"]["normalized_L2"],
                "1",
            ),
        )
    )
    return {
        "schema_version": 1,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "adapter_id": spec.adapter_id,
        "adapter_version": spec.adapter_version,
        "solver_name": spec.solver_name,
        "solver_version": spec.solver_version,
        "data_class": "analysis",
        "label": analysis["label"],
        "numerical_checks": {
            "status": "passed" if assessment["status"] == "PASS" else "failed",
            "checks": [
                {
                    "name": row["name"],
                    "status": "passed" if row["status"] == "PASS" else "failed",
                }
                for row in assessment["checks"]
            ],
        },
        "physical_validation": {"status": "not_validated", "evidence": []},
        "values": [
            {"name": name, "value": value, "unit": unit, "data_class": "analysis"}
            for name, value, unit in values
        ],
        "artifacts": artifacts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    job = parser.parse_args().job.absolute()
    work = job / "work"
    work.mkdir(exist_ok=True)
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    before = implementation_hashes()
    try:
        emit(
            0,
            "Verifying analytic case, geometry/revision, conservative map "
            "and actual native deck",
        )
        verified = verify_case(spec, job / "inputs")
        binary = verified[0]
        write_json(work / "input-verification.json", verified[-1])
        shutil.copyfile(job / "inputs/wing.inp", work / "wing.inp")
        os.environ.update(binary.serial_environment)
        emit(0.2, "Running bounded serial one-way wing structural reference")
        execution = run_monitored(
            [binary.path, "-i", "wing"],
            work,
            POLICY["native_timeout_s"],
            POLICY["sampled_memory_stop_bytes"],
            output_check=OutputGuard(work),
        )
        check_work(work)
        binary.verify_file()
        if implementation_hashes() != before:
            raise ValueError("Transfer execution source changed during native solve")
        emit(
            0.85, "Separating mapping error and corrected support-reaction equilibrium"
        )
        write_json(
            work / "worker-runtime.json",
            {
                "python": platform.python_version(),
                "architecture": platform.machine(),
                "serial_environment": binary.serial_environment,
                "implementation_sha256": before,
            },
        )
        result = process_results(spec, verified, work, execution)
        if implementation_hashes() != before:
            raise ValueError("Transfer source changed before publication")
        write_json(work / "worker-result.json", result)
        emit(
            1,
            "One-way transfer numerical checks "
            + result["numerical_checks"]["status"]
            + "; physical validation not established",
        )
    except BaseException as exc:
        write_json(
            work / "worker-error.json",
            {
                "error_type": type(exc).__name__,
                "error": str(exc)[:2000],
                "traceback": traceback.format_exc()[-8000:],
                "implementation_sha256_before": before,
                "implementation_sha256_after": implementation_hashes(),
            },
        )
        print(
            json.dumps(
                {
                    "type": "log",
                    "message": "One-way wing worker stopped: " + str(exc)[:1000],
                }
            ),
            flush=True,
        )
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
