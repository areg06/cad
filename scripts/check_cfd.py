"""Run one registered CFD case or the serial controlled channel study."""
# ruff: noqa: E402 -- standalone source bootstrap

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.cfd_quality_report import describe_cfd, load_cfd_study
from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.simulation_process import memory_pressure_flag
from aeroworkbench.adapters.su2 import Su2Binary
from aeroworkbench.adapters.su2 import capture_case as capture_euler2d
from aeroworkbench.adapters.su2_bump import adapter_for as bump_adapter
from aeroworkbench.adapters.su2_bump import capture_case as capture_bump
from aeroworkbench.adapters.su2_bump_data import parse_quad_mesh
from aeroworkbench.adapters.su2_wing import adapter_for as wing_adapter
from aeroworkbench.adapters.su2_wing import capture_case as capture_wing
from aeroworkbench.domain.cfd_quality import (
    DomainSizeCase,
    RefinementLevel,
    assess_domain_sensitivity,
    assess_refinement,
)
from aeroworkbench.domain.jobs import digest
from aeroworkbench.workers.manager import JobManager
from aeroworkbench.workers.su2_wing import SOURCE_FILES

BUMP_SOURCES = (
    "adapters/su2_bump.py",
    "adapters/su2_bump_data.py",
    "workers/su2_bump.py",
    "workers/su2.py",
    "domain/cfd_quality.py",
    "adapters/simulation_process.py",
    "adapters/su2_data.py",
    "adapters/su2.py",
)
EULER2D_SOURCES = (
    "adapters/su2.py",
    "adapters/su2_data.py",
    "adapters/simulation_process.py",
    "workers/su2.py",
)


def binary():
    prefix = ROOT / ".deps/su2-8.6.0-arm64/prefix"
    return Su2Binary(
        str(prefix / "bin/SU2_CFD"),
        "2686b8064c02a4de21f67fe23f9a4b11a71cfb3d02a6801943bb809a370291b8",
        str(prefix / "build.json"),
        "1c8595c249a14cd8c25fc36ccac39f5211863899ca03a581cb6ab3b3d81800fc",
    )


def source_hashes(family):
    return {
        name: hashlib.sha256(
            (ROOT / "src/aeroworkbench" / name).read_bytes()
        ).hexdigest()
        for name in (
            SOURCE_FILES
            if family == "wing"
            else EULER2D_SOURCES
            if family == "euler2d"
            else BUMP_SOURCES
        )
    }


def case_assessments(study):
    view = describe_cfd(study)
    numerical = view["states"]["numerical"]
    return {
        "status": "PASS" if numerical == "PASS" else "FAIL",
        "status_scope": "steady numerical checks only; independent states retained",
        "numerical_status": numerical,
        "quality_states": view["states"],
        "receipt_checks_status": study.receipt["numerical_checks"]["status"],
        "official_regression": view.get("official_regression"),
    }


def run_case(directory, family, *, mode=None, stride=None, extended=False, engine=None):
    directory.mkdir(parents=True, exist_ok=False)
    before = source_hashes(family)
    provenance = directory / "execution-source"
    provenance.mkdir()
    for name in before:
        shutil.copyfile(
            ROOT / "src/aeroworkbench" / name,
            provenance / (name.replace("/", "--") + ".txt"),
        )
    shutil.copyfile(__file__, provenance / "runner.py.txt")
    report = {
        "status": "not_completed",
        "family": family,
        "mode": mode,
        "stride": stride,
        "domain_extended": extended,
        "execution_sources_before": before,
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "pressure_before": memory_pressure_flag(),
        "disk_free_before": shutil.disk_usage(directory).free,
        "physical_validation": "not_validated",
    }
    started = time.monotonic()
    data = None
    try:
        if report["pressure_before"] != 1 or report["disk_free_before"] < 536870912:
            raise ValueError(
                "Normal pressure and512MiB free disk required before launch"
            )
        engine = engine or binary()
        if family == "wing":
            spec, sources = capture_wing(
                directory / "capture", engine, ROOT / "benchmarks/cfd-wing", mode
            )
            adapter = wing_adapter(engine)
        elif family == "euler2d":
            spec, sources = capture_euler2d(
                directory / "capture", engine, ROOT / "benchmarks/su2-reference", mode
            )
            adapter = engine.adapter
        else:
            spec, sources = capture_bump(
                directory / "capture",
                engine,
                ROOT / "benchmarks/su2-bump-reference",
                stride,
                domain_extension=extended,
            )
            adapter = bump_adapter(engine)
        report.update(job_id=spec.id, fingerprint=spec.fingerprint)
        write_json(directory / "run.json", report)
        with closing(
            JobManager(
                directory / "jobs", adapters=(adapter,), worker_python=sys.executable
            )
        ) as manager:
            manager.note_geometry(spec.geometry)
            manager.note_settings(spec.case_id, spec.settings_digest)
            identifier, fresh = manager.submit(spec, sources)
            if not fresh or identifier != spec.id:
                raise ValueError("Fresh independently owned CFD job required")
            print(
                json.dumps(
                    {"event": "started", "job_id": spec.id, "directory": str(directory)}
                ),
                flush=True,
            )
            previous = None
            deadline = time.monotonic() + spec.timeout_s + 15
            while True:
                record = manager.store.get(identifier)
                progress = record.get("progress")
                if progress != previous:
                    print(
                        json.dumps(
                            {
                                "event": "progress",
                                "job_id": identifier,
                                "progress": progress,
                            }
                        ),
                        flush=True,
                    )
                    previous = progress
                if record["state"] in {
                    "completed",
                    "failed",
                    "cancelled",
                    "timed_out",
                    "interrupted",
                }:
                    break
                if time.monotonic() > deadline:
                    manager.cancel(identifier)
                    raise TimeoutError("Host job deadline cleanup requested")
                time.sleep(0.1)
            report.update(state=record["state"], terminal_reason=record.get("reason"))
            if record["state"] == "completed":
                study = load_cfd_study(directory / "jobs" / identifier)
                if study.error or study.data is None:
                    raise ValueError(study.error or "Accepted CFD data missing")
                data = study.data
                report.update(case_assessments(study))
            else:
                report["status"] = "FAIL"
    except BaseException as exc:
        report.update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        report.update(
            elapsed_s=time.monotonic() - started,
            execution_sources_after=source_hashes(family),
            pressure_after=memory_pressure_flag(),
        )
        if before != report["execution_sources_after"]:
            report.update(status="FAIL", execution_source_changed=True)
        write_json(directory / "run.json", report)
    print(
        json.dumps(
            {
                "event": "finished",
                "status": report["status"],
                "state": report["state"],
                "directory": str(directory),
            }
        ),
        flush=True,
    )
    return report, data


def controlled_study(directory, *, engine=None):
    directory.mkdir(parents=True, exist_ok=False)
    plan_raw = (
        ROOT / "benchmarks/su2-bump-reference/assessment-plan.json"
    ).read_bytes()
    plan = json.loads(plan_raw)
    # Pin the prospective policy rather than accepting runtime tolerance edits.
    if hashlib.sha256(plan_raw).hexdigest() != ASSESSMENT_PLAN_SHA256:
        raise ValueError("Registered channel assessment plan changed")
    (directory / "assessment-plan.json").write_bytes(plan_raw)
    cases = []
    report = {
        "status": "not_completed",
        "assessment_plan_sha256": ASSESSMENT_PLAN_SHA256,
        "cases": cases,
        "physical_validation": "not_validated",
    }
    try:
        for stride, extended in (
            (16, False),
            (8, False),
            (4, False),
            (2, False),
            (2, True),
        ):
            name = f"stride-{stride}" + ("-extended" if extended else "")
            observed, data = run_case(
                directory / name,
                "bump",
                stride=stride,
                extended=extended,
                engine=engine,
            )
            cases.append({"name": name, "execution": observed, "data": data})
            if data is None:
                raise ValueError("Execution failure; later channel cases remain unrun")
        common = [
            {
                key: case["data"][key]
                for key in ("source_geometry", "reference_scales", "resource_policy")
            }
            for case in cases
        ]
        # Source project/revision UUIDs are per capture; geometry content is shared.
        for value, case in zip(common, cases):
            value["source_geometry"] = {
                key: val
                for key, val in value["source_geometry"].items()
                if key not in ("project_id", "revision_id")
            }
            value["implementation_sha256"] = case["data"]["worker_environment"][
                "implementation_sha256"
            ]
            spec = read_json(
                directory
                / case["name"]
                / "jobs"
                / case["execution"]["job_id"]
                / "spec.json"
            )
            value["physical_contract"] = {
                key: spec[key]
                for key in (
                    "operating_conditions",
                    "reference_quantities",
                    "material_sources",
                    "frame",
                    "unit_convention",
                    "solver_name",
                    "solver_version",
                )
            }
            value["source_config_sha256"] = next(
                item["sha256"]
                for item in spec["inputs"]
                if item["name"] == "source.cfg"
            )
        verified = all(value == common[0] for value in common)
        controls_id = digest(common[0])
        levels = tuple(
            RefinementLevel(
                case["name"],
                case["data"]["controls"]["representative_h_m"],
                case["data"]["fixed_apex"]["value"],
                case["data"]["steady_assessment"]["status"],
                controls_id,
            )
            for case in cases[:4]
        )
        ordered = sorted(levels, key=lambda level: level.h)
        resolved = all(
            abs(b.value - a.value) > plan["minimum_Cp_difference"]
            for a, b in zip(ordered, ordered[1:])
        )
        if not resolved and all(level.numerical_status == "PASS" for level in levels):
            # Do not even attempt extrapolation below the registered screen.
            refinement = {
                "status": "UNAVAILABLE",
                "classification": "Cp_differences_unresolved",
                "extrapolated_value": None,
                "absolute_GCI_fine": None,
                "relative_GCI_fine": None,
            }
        else:
            refinement = assess_refinement(
                levels,
                formal_order=plan["formal_order"],
                order_tolerance=plan["order_tolerance"],
                systematic_verified=verified,
            )
        domain_cases = tuple(
            DomainSizeCase(
                case["name"],
                4.0 if i else 3.0,
                (("Cp_apex", case["data"]["fixed_apex"]["value"]),),
                case["data"]["steady_assessment"]["status"],
                controls_id,
            )
            for i, case in enumerate(cases[3:])
        )
        domain_audit = verify_domain_nearfield(directory, cases[3], cases[4])
        domain = assess_domain_sensitivity(
            domain_cases,
            limits=(("Cp_apex", plan["domain_normalized_change_limit"]),),
            normalization_floor=plan["domain_normalization_floor"],
            controls_verified=verified and domain_audit["passed"],
        )
        report.update(
            status="RECORDED",
            controls_verified=verified,
            refinement=refinement,
            domain_sensitivity=domain,
            domain_nearfield_audit=domain_audit,
        )
    except BaseException as exc:
        report.update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        write_json(directory / "study.json", report)
    return report


def verify_domain_nearfield(directory, baseline, extended):
    meshes = []
    for case in (baseline, extended):
        path = (
            directory
            / case["name"]
            / "jobs"
            / case["execution"]["job_id"]
            / "inputs/mesh_channel.su2"
        )
        meshes.append(parse_quad_mesh(path.read_bytes()))
    base, other = meshes
    nx, ny = 129, 65
    extended_nx, shift = 181, 26

    def mapped(node):
        return (node // nx) * extended_nx + node % nx + shift

    same_points = len(base.points) == nx * ny and len(other.points) == extended_nx * ny
    same_points = same_points and all(
        point == other.points[mapped(i)] for i, point in enumerate(base.points)
    )
    same_cells = len(base.quads) == 8192 and len(other.quads) == 11520
    same_cells = same_cells and all(
        tuple(mapped(n) for n in base.quads[j * (nx - 1) + i])
        == other.quads[j * (extended_nx - 1) + i + shift]
        for j in range(ny - 1)
        for i in range(nx - 1)
    )
    return {
        "passed": same_points and same_cells,
        "nearfield_points_equal": same_points,
        "nearfield_cells_equal": same_cells,
        "points_compared": len(base.points),
        "cells_compared": len(base.quads),
        "node_ID_translation": "(old//129)*181+(old%129)+26",
    }


ASSESSMENT_PLAN_SHA256 = (
    "80190c9a43da1bf028580e9e69016dec5330e6f646ca89cf6997ee06ee1525c0"
)


def selected_binary(args):
    values = (args.binary, args.binary_sha256, args.receipt, args.receipt_sha256)
    if all(value is None for value in values):
        return binary()
    if any(value is None for value in values):
        raise ValueError("Explicit runtime requires both paths and both SHA256 pins")
    engine = Su2Binary(
        str(args.binary.expanduser().absolute()),
        args.binary_sha256,
        str(args.receipt.expanduser().absolute()),
        args.receipt_sha256,
    )
    engine.verify_file()
    return engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("euler2d", "wing", "bump", "bump-study"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument(
        "--mode",
        choices=("release_regression", "convergence"),
        default="release_regression",
    )
    parser.add_argument("--stride", type=int, choices=(16, 8, 4, 2), default=16)
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--binary-sha256")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--receipt-sha256")
    args = parser.parse_args()
    engine = selected_binary(args)
    if args.action == "bump-study":
        report = controlled_study(args.directory.resolve(), engine=engine)
    else:
        report, _ = run_case(
            args.directory.resolve(),
            args.action,
            mode=args.mode,
            stride=args.stride,
            extended=args.extended,
            engine=engine,
        )
    if report["status"] not in ("PASS", "RECORDED"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
