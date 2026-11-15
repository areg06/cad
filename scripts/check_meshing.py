"""Generate a registered bounded wing mesh, or inspect an external SU2 mesh."""
# ruff: noqa: E402 -- explicit standalone source bootstrap

import argparse
import hashlib
import json
import shutil
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.fluid_import import inspect_import
from aeroworkbench.adapters.gmsh import GmshRuntime, capture_case
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import memory_pressure_flag
from aeroworkbench.domain.meshing import SlipMeshSettings, SurfaceSnapshot
from aeroworkbench.workers.gmsh import execution_sources
from aeroworkbench.workers.manager import JobManager

BENCHMARK = ROOT / "benchmarks/meshing"


def registered_runtime(sdk):
    """Use the installed, pinned receipt; verify_file checks the actual SDK."""
    receipt = read_json(BENCHMARK / "runtime.json")
    return GmshRuntime(
        str(sdk.resolve()),
        hashlib.sha256((BENCHMARK / "runtime.json").read_bytes()).hexdigest(),
        receipt["binary_sha256"],
        receipt["api_module_sha256"],
        receipt["native_library_sha256"],
    )


def generate(args):
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "not_completed",
        "kind": "actual native Gmsh; geometry-only Euler/slip policy",
        "divisions": args.divisions,
        "optimization_profile": args.optimization_profile,
        "execution_sources_before": execution_sources(),
        "pressure_before": memory_pressure_flag(),
        "disk_free_before": shutil.disk_usage(directory).free,
        "physical_validation": "not_validated",
        "CFD_flow_run": False,
    }
    started = time.monotonic()
    try:
        if report["pressure_before"] != 1:
            raise ValueError("Normal system memory pressure required; no mesh launched")
        if report["disk_free_before"] < 512 * 1024 * 1024:
            raise ValueError("At least512MiB free disk required; no mesh launched")
        runtime = registered_runtime(args.sdk)
        spec, sources = capture_case(
            directory / "capture",
            runtime,
            args.source.resolve(),
            SlipMeshSettings(args.divisions),
            optimization_profile=args.optimization_profile,
        )
        report.update(job_id=spec.id, fingerprint=spec.fingerprint)
        write_json(directory / "run.json", report)
        with closing(
            JobManager(
                directory / "jobs",
                adapters=(runtime.adapter,),
                worker_python=sys.executable,
            )
        ) as manager:
            manager.note_geometry(spec.geometry)
            manager.note_settings(spec.case_id, spec.settings_digest)
            identifier, created = manager.submit(spec, sources)
            if identifier != spec.id or not created:
                raise ValueError("Fresh independently owned mesh job required")
            record = manager.wait(identifier, timeout=spec.timeout_s + 10)
            report["state"] = record["state"]
            result = manager.store.result(identifier)
            if record["state"] == "completed" and result is not None:
                checks = result["numerical_checks"]
                report["numerical_checks"] = checks
                report["status"] = "PASS" if checks["status"] == "passed" else "FAIL"
            else:
                report.update(status="FAIL", terminal_record=record)
    except BaseException as exc:
        report.update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        report.update(
            elapsed_s=time.monotonic() - started,
            pressure_after=memory_pressure_flag(),
            execution_sources_after=execution_sources(),
        )
        if report["execution_sources_after"] != report["execution_sources_before"]:
            report.update(status="FAIL", source_change_observed=True)
        write_json(directory / "run.json", report)
    return report


def inspect(args):
    """Read only the mesh/declarations; write a separate diagnostic report."""
    file_digest(args.mesh, 16 * 1024 * 1024)
    source = SurfaceSnapshot.from_dict(read_json(args.source / "source.json"))
    report = inspect_import(
        args.mesh.read_bytes(),
        read_json(args.metadata),
        source,
        SlipMeshSettings(args.divisions).plan(source),
    )
    inputs = (args.mesh, args.metadata, args.source / "source.json")
    if args.evidence.resolve() in {path.resolve() for path in inputs}:
        raise ValueError("Evidence must be separate from inspected source inputs")
    write_json(args.evidence, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("generate", help="one serialized registered native mesh")
    run.add_argument("--directory", type=Path, required=True)
    run.add_argument(
        "--sdk",
        type=Path,
        default=Path(read_json(BENCHMARK / "runtime.json")["sdk_root"]),
    )
    run.add_argument(
        "--optimization-profile",
        choices=("baseline", "netgen_once_occ"),
        default="baseline",
    )
    check = sub.add_parser("inspect", help="bounded external SU2 import inspection")
    check.add_argument("--mesh", type=Path, required=True)
    check.add_argument("--metadata", type=Path, required=True)
    check.add_argument("--evidence", type=Path, required=True)
    for command in (run, check):
        command.add_argument("--source", type=Path, default=BENCHMARK / "source")
        command.add_argument("--divisions", type=int, choices=(8, 16), required=True)
    args = parser.parse_args()
    report = generate(args) if args.action == "generate" else inspect(args)
    print(json.dumps({"action": args.action, "status": report["status"]}))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
