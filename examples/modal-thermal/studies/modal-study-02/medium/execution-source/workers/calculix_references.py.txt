"""Isolated native modal/steady-thermal workers; no CAD or GUI imports."""

import argparse
import csv
import json
import math
import os
import shutil
import traceback
from pathlib import Path

from aeroworkbench.adapters.calculix_reference_data import thermal_convergence
from aeroworkbench.adapters.calculix_references import (
    POLICY,
    assess,
    implementation_hashes,
    verify_case,
)
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored
from aeroworkbench.domain.jobs import JobSpec


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


class OutputGuard:
    def __init__(self, work):
        self.work = Path(work)

    def __call__(self, line=""):
        paths = list(self.work.rglob("*"))
        if (
            any(p.is_symlink() for p in paths)
            or len(paths) > 32
            or sum(p.stat().st_size for p in paths if p.is_file())
            > POLICY["workfile_limit_bytes"]
        ):
            raise SimulationStopped("modal_thermal_workfile_bound")
        if "*ERROR" in line.upper():
            raise SimulationStopped("native_CalculiX_error: " + line[:500])


def process_results(spec, verified, work, execution):
    binary, p, beam, material, mesh, settings, input_report = verified
    if (
        type(execution.get("exit_code")) is not int
        or execution["exit_code"] != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
    ):
        raise ValueError("Completed monitored native execution required")
    feature = settings["feature"]
    work = Path(work)
    raw = (work / "case.dat").read_bytes()
    parsed, assessment = assess(
        feature, raw, p, beam, material, mesh, settings["level"]
    )
    convergence = None
    if feature == "thermal":
        convergence = thermal_convergence(
            (work / "case.sta").read_bytes(),
            (work / "case.cvg").read_bytes(),
            (work / "solver.log").read_bytes(),
        )
    names = [
        "calculix-reference-results.json",
        "case.inp",
        "case.dat",
        "input-verification.json",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
    ]
    names += [n for n in ("case.sta", "case.cvg") if (work / n).is_file()]
    if feature == "modal":
        scale = max(
            math.sqrt(sum(v * v for v in xyz)) for xyz in parsed.vectors[0].values()
        )
        if scale <= 0:
            raise ValueError("Zero modal vector cannot be displayed")
        with (work / "mode1-visualization.csv").open("w", newline="") as stream:
            stream.write(
                "# VISUALIZATION ONLY; normalized mode shape; "
                "physical vibration amplitude NOT_DEFINED\n"
            )
            writer = csv.writer(stream)
            writer.writerow(
                [
                    "node",
                    "original_x_m",
                    "original_y_m",
                    "original_z_m",
                    "normalized_u1",
                    "normalized_u2",
                    "normalized_u3",
                ]
            )
            for n, point in enumerate(mesh.nodes, 1):
                writer.writerow([n, *point, *(v / scale for v in parsed.vectors[0][n])])
        names.append("mode1-visualization.csv")
        values = [
            ("first_frequency", assessment["first_frequency_Hz"], "Hz"),
            (
                "first_frequency_reference",
                assessment["analytical"]["frequency_Hz"],
                "Hz",
            ),
            (
                "first_frequency_relative_error",
                assessment["first_frequency_relative_error"],
                "1",
            ),
        ]
    else:
        values = [
            (
                "interior_temperature_gradient",
                assessment["interior_gradient_K_m"],
                "K/m",
            ),
            ("mean_heat_flux_x", assessment["mean_native_flux_x_W_m2"], "W/m^2"),
            ("cold_external_heat", assessment["cold_external_heat_W"], "W"),
            ("hot_external_heat", assessment["hot_external_heat_W"], "W"),
        ]
    label = feature + " mathematical verification; physically unvalidated"
    if execution.get("test_only"):
        label = "SYNTHETIC unit fixture; no native " + feature + " solve"
    analysis = {
        "schema_version": 1,
        "feature": feature,
        "level": settings["level"],
        "fingerprint": spec.fingerprint,
        "label": label,
        "data_class": "analysis",
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "solver": {
            "name": "CalculiX",
            "version": binary.release_version,
            "qualified_identity": binary.version,
        },
        "protocol_sha256": settings["proposal_sha256"],
        "assessment": assessment,
        "native_execution": execution,
        "native_convergence": convergence,
        "input_verification": input_report,
        "material": material.to_dict(),
        "raw_DAT": {
            "bytes": len(raw),
            "sha256": file_digest(work / "case.dat", 8 * 1024 * 1024)[1],
        },
        "direct_serial_environment": binary.serial_environment,
        "physical_validation": "not_validated",
        "scope": "Separate modal/steady-conduction benchmarks; no thermal stress, "
        "hot-engine life, fatigue, creep, flutter, strength allowable "
        "or vibration amplitude.",
    }
    write_json(work / "calculix-reference-results.json", analysis)
    OutputGuard(work)()
    artifacts = []
    for name in names:
        size, digest = file_digest(work / name, 8 * 1024 * 1024)
        artifacts.append({"name": name, "bytes": size, "sha256": digest})
    return {
        "schema_version": 1,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "adapter_id": spec.adapter_id,
        "adapter_version": spec.adapter_version,
        "solver_name": spec.solver_name,
        "solver_version": spec.solver_version,
        "data_class": "analysis",
        "label": label,
        "numerical_checks": {
            "status": "passed" if assessment["status"] == "PASS" else "failed",
            "checks": [
                {
                    "name": c["name"],
                    "status": "passed" if c["status"] == "PASS" else "failed",
                }
                for c in assessment["checks"]
            ],
        },
        "physical_validation": {"status": "not_validated", "evidence": []},
        "values": [
            {"name": n, "value": v, "unit": u, "data_class": "analysis"}
            for n, v, u in values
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
        emit(0, "Verifying separately registered modal/thermal inputs")
        verified = verify_case(spec, job / "inputs")
        binary, _, _, _, _, settings, input_report = verified
        write_json(work / "input-verification.json", input_report)
        shutil.copyfile(job / "inputs/case.inp", work / "case.inp")
        os.environ.update(binary.serial_environment)
        emit(0.1, "Starting native " + settings["feature"] + " outside the CAD UI")
        execution = run_monitored(
            [binary.path, "-i", "case"],
            work,
            POLICY["native_timeout_s"],
            POLICY["sampled_memory_stop_bytes"],
            output_check=OutputGuard(work),
        )
        binary.verify_file()
        if before != implementation_hashes():
            raise ValueError("Execution source changed during solve")
        emit(0.85, "Parsing real fields and checking independent reference")
        result = process_results(spec, verified, work, execution)
        if before != implementation_hashes():
            raise ValueError("Execution source changed before publication")
        write_json(work / "worker-result.json", result)
        emit(
            1,
            "Numerical checks "
            + result["numerical_checks"]["status"]
            + "; physical validation unavailable",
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
                    "message": "Reference worker stopped: " + str(exc)[:1000],
                }
            ),
            flush=True,
        )
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
