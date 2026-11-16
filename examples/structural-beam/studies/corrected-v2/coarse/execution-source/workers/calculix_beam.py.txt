"""Isolated CalculiX beam/negative-fixture worker; no CAD or Qt imports."""

import argparse
import json
import os
import platform
import shutil
import traceback
from pathlib import Path

from aeroworkbench.adapters.calculix_beam import (
    MEMORY_BYTES,
    WORK_BYTES,
    adapter_for,
    implementation_hashes,
    resource_policy,
    verify_case,
)
from aeroworkbench.adapters.calculix_beam_data import assess_output, parse_dat
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import SimulationStopped, run_monitored
from aeroworkbench.domain.jobs import JobSpec

LABEL = "Homogeneous solid cantilever mathematical verification; physically unvalidated"


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


def check_work(work):
    total = count = 0
    for path in Path(work).rglob("*"):
        if path.is_symlink():
            raise SimulationStopped("structural_work_symlink")
        if path.is_file():
            count += 1
            total += path.stat().st_size
    if total > WORK_BYTES or count > 32:
        raise SimulationStopped("structural_workfile_bound")
    return total


class OutputGuard:
    def __init__(self, work):
        self.work = Path(work)

    def __call__(self, line):
        check_work(self.work)
        if "*ERROR" in line.upper():
            raise SimulationStopped("native_CalculiX_error: " + line[:500])


def process_results(
    spec, binary, beam, material, mesh, force, settings, input_report, work, execution
):
    """Parse verified complete native tables; synthetic tests label injected data."""
    adapter_for(binary).validate_spec(spec)
    if (
        type(execution.get("exit_code")) is not int
        or execution["exit_code"] != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
    ):
        raise ValueError("Completed monitored structural execution required")
    if settings["mode"] != "normal":
        raise ValueError(
            "An intentionally invalid diagnostic can never publish a beam result"
        )
    work = Path(work)
    check_work(work)
    dat = (work / "beam.dat").read_bytes()
    parsed = parse_dat(dat, mesh)
    assessment = assess_output(
        beam, material, mesh, parsed, force, fine=settings["level"] == "fine"
    )
    label = LABEL
    if execution.get("test_only"):
        label = "SYNTHETIC injected unit fixture; no native structural solve"
    analysis = {
        "schema_version": 1,
        "data_class": "analysis",
        "label": label,
        "fingerprint": spec.fingerprint,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "component_id": read_json(Path(work).parent / "inputs/geometry.json")[
            "component_id"
        ],
        "solver": {"name": "CalculiX", "version": binary.version},
        "level": settings["level"],
        "source_policy_sha256": settings["proposal_sha256"],
        "mesh_family_sha256": settings["mesh_family_sha256"],
        "native_execution": execution,
        "input_verification": input_report,
        "material": material.to_dict(),
        "frame": spec.frame,
        "units": {
            "length": "m",
            "displacement": "m",
            "force": "N",
            "moment": "N*m",
            "stress": "Pa",
        },
        "assessment": assessment,
        "native_table_coverage": {
            "displacements": len(parsed.displacements),
            "reactions": len(parsed.reactions),
            "stresses": len(parsed.stresses),
            "original_coordinates": len(parsed.coordinates),
        },
        "raw_DAT": {
            "name": "beam.dat",
            "bytes": len(dat),
            "sha256": file_digest(work / "beam.dat", 8 * 1024 * 1024)[1],
        },
        "worker_environment": {
            "python": platform.python_version(),
            "architecture": platform.machine(),
            "direct_serial_environment": binary.serial_environment,
            "implementation_sha256": implementation_hashes(),
        },
        "quality_states": {
            "setup": "PASS",
            "execution": "PASS",
            "numerical": assessment["status"],
            "experimental": "UNAVAILABLE",
        },
        "physical_validation": "not_validated",
        "strength_allowable": "NOT_DEFINED",
        "scope": [
            "linear static homogeneous rectangular affine solid only",
            "no gravity, plasticity, contact, damage or physical strength validation",
            "global integration-point peak is a local mesh diagnostic; "
            "no converged physical stress claim",
            "medium/fine change is assessed only in the separate three-level study",
        ],
    }
    write_json(work / "calculix-beam-results.json", analysis)
    names = [
        "calculix-beam-results.json",
        "beam.inp",
        "beam.dat",
        "input-verification.json",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
    ]
    names.extend(
        name for name in ("beam.sta", "beam.cvg", "beam.frd") if (work / name).is_file()
    )
    artifacts = []
    for name in names:
        size, checksum = file_digest(work / name, 8 * 1024 * 1024)
        artifacts.append({"name": name, "bytes": size, "sha256": checksum})
    state = "passed" if assessment["status"] == "PASS" else "failed"
    values = (
        (
            "tip_area_average_displacement_z",
            assessment["tip_area_average_displacement_z_m"],
            "m",
        ),
        (
            "tip_Euler_Bernoulli_reference_z",
            assessment["analytical"]["tip_displacement_z_m"],
            "m",
        ),
        (
            "tip_Euler_Bernoulli_relative_error",
            assessment["tip_EB_relative_error"],
            "1",
        ),
        ("support_force_z", assessment["equilibrium"]["support"]["force_N"][2], "N"),
        (
            "support_moment_y",
            assessment["equilibrium"]["support"]["moment_N_m"][1],
            "N*m",
        ),
        (
            "force_equilibrium_normalized_L2",
            assessment["equilibrium"]["force_normalized_L2"],
            "1",
        ),
        (
            "moment_equilibrium_normalized_L2",
            assessment["equilibrium"]["moment_normalized_L2"],
            "1",
        ),
        (
            "native_region_stress_relative_RMS_error",
            assessment["stress"]["native_region_relative_RMS_error"],
            "1",
        ),
        (
            "local_native_IP_von_Mises_peak",
            assessment["stress"]["peak_native_integration_point_von_Mises_Pa"],
            "Pa",
        ),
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
        "label": label,
        "numerical_checks": {
            "status": state,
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
    args = parser.parse_args()
    job = args.job.absolute()
    work = job / "work"
    work.mkdir(exist_ok=True)
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    before = implementation_hashes()
    try:
        emit(0.0, "Verifying captured structural geometry, material, mesh and supports")
        binary, beam, material, mesh, force, settings, input_report = verify_case(
            spec, job / "inputs"
        )
        diagnostic = settings["mode"] != "normal"
        write_json(
            work / "input-verification.json",
            {
                "base_valid_deck": input_report,
                "actual_deck_setup": "INTENTIONALLY_INVALID_DIAGNOSTIC"
                if diagnostic
                else "PASS",
                "mode": settings["mode"],
            },
        )
        shutil.copyfile(job / "inputs/beam.inp", work / "beam.inp")
        os.environ.update(
            binary.serial_environment
        )  # Isolated worker only; directly inherited by ccx.
        emit(0.15, "Starting bounded native CalculiX outside the CAD UI")
        execution = run_monitored(
            [binary.path, "-i", "beam"],
            work,
            resource_policy(settings["mode"])["native_timeout_s"],
            MEMORY_BYTES,
            output_check=OutputGuard(work),
        )
        check_work(work)
        binary.verify_file()
        if implementation_hashes() != before:
            raise ValueError("Structural execution source changed during native run")
        if diagnostic:
            write_json(
                work / "diagnostic-execution.json",
                {
                    "mode": settings["mode"],
                    "native_execution": execution,
                    "setup": "FAIL_INTENTIONALLY_INVALID",
                    "accepted_publication_allowed": False,
                    "physical_validation": "not_validated",
                },
            )
            raise ValueError(
                "Negative structural fixture intentionally refused publication"
            )
        emit(
            0.85, "Parsing native U/RF/S/COORD and independent beam/equilibrium checks"
        )
        result = process_results(
            spec,
            binary,
            beam,
            material,
            mesh,
            force,
            settings,
            input_report,
            work,
            execution,
        )
        if implementation_hashes() != before:
            raise ValueError("Structural execution source changed before publication")
        write_json(work / "worker-result.json", result)
        emit(
            1.0,
            "Structural numerical checks "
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
                    "message": "Structural worker stopped: " + str(exc)[:1000],
                }
            ),
            flush=True,
        )
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
