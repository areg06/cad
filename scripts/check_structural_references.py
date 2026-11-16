#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Run or independently inspect registered modal/steady-thermal references."""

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
sys.path.insert(0, str(ROOT / "scripts"))

from check_structural_beam import (
    DISK_RESERVE,
    TERMINAL,
    _captured,
    _heavy_lease,
    _inventory,
    _native,
    binary,
    expansion_allowed,
    fresh_cleanup,
)

from aeroworkbench.adapters.calculix_reference_data import thermal_convergence
from aeroworkbench.adapters.calculix_references import (
    LEVELS,
    POLICY,
    PROPOSALS,
    adapter_for,
    assess,
    capture_case,
    implementation_hashes,
    verify_case,
)
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import memory_pressure_flag
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.contracts import validate_accepted
from aeroworkbench.workers.manager import JobManager

REFERENCE_DIRS = {"modal": "modal-beam", "thermal": "thermal-rod"}
MAIN = "calculix-reference-results.json"


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def runner_hashes():
    return {
        "runner": _hash(__file__),
        "shared_beam_harness": _hash(ROOT / "scripts/check_structural_beam.py"),
    }


def prospective_plan():
    return {
        "schema_version": 1,
        "kind": "prospective separately gated modal/thermal execution",
        "implementation_sha256": implementation_hashes(),
        "runner_sha256": runner_hashes(),
        "protocols": PROPOSALS,
        "levels": {
            f: {k: list(v) for k, v in levels.items()} for f, levels in LEVELS.items()
        },
        "resource_policy": POLICY,
        "disk_reserve_bytes": DISK_RESERVE,
        "expansion": "Previous PASS, native peak<75% of512MiB, native<90s, "
        "normal1, sources unchanged and fresh PID/group absence",
        "study_checks": {
            "modal_medium_fine_frequency_change_max": 0.005,
            "thermal_shared_node_temperature_K_max": 0.001,
        },
        "features_are_separate": True,
        "prepared_git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    }


def verify_plan(path, expected):
    if not path or not expected or file_digest(Path(path), 256 * 1024)[1] != expected:
        raise ValueError("Explicit pinned prospective plan required")
    planned = read_json(path)
    fresh = prospective_plan()
    for p in (planned, fresh):
        p.pop("prepared_git_head", None)
    if planned != fresh:
        raise ValueError(
            "Execution source, runner or criteria changed since registration"
        )


def load_accepted(job):
    """Verify stored inputs/artifacts, reparse raw data, and recompute both gates."""
    job = Path(job)
    spec, record = _captured(job)
    if file_digest(job / "result.json", 2_000_000)[1] != record["result_sha256"]:
        raise ValueError("Accepted reference receipt changed")
    receipt = validate_accepted(spec, record, read_json(job / "result.json"))
    names = _inventory(job, "artifacts", receipt["artifacts"])
    required = {
        MAIN,
        "case.inp",
        "case.dat",
        "input-verification.json",
        "solver.log",
        "solver-process.json",
        "simulation-monitor.json",
    }
    if not required <= names:
        raise ValueError("Complete reference artifacts required")
    verified = verify_case(spec, job / "inputs", strict_sources=False)
    engine, p, beam, material, mesh, settings, input_report = verified
    artifacts = job / "artifacts"
    raw = (artifacts / "case.dat").read_bytes()
    parsed, assessment = assess(
        settings["feature"], raw, p, beam, material, mesh, settings["level"]
    )
    data = read_json(artifacts / MAIN)
    execution = read_json(artifacts / "simulation-monitor.json")
    _native(
        execution,
        read_json(artifacts / "solver-process.json"),
        (artifacts / "solver.log").read_bytes(),
        completed=True,
    )
    convergence = None
    if settings["feature"] == "thermal":
        if not {"case.sta", "case.cvg"} <= names:
            raise ValueError("Native thermal convergence artifacts required")
        convergence = thermal_convergence(
            (artifacts / "case.sta").read_bytes(),
            (artifacts / "case.cvg").read_bytes(),
            (artifacts / "solver.log").read_bytes(),
        )
    elif "mode1-visualization.csv" not in names:
        raise ValueError("Explicitly qualified modal visualization required")
    expected = {
        "schema_version": 1,
        "feature": settings["feature"],
        "level": settings["level"],
        "fingerprint": spec.fingerprint,
        "data_class": "analysis",
        "assessment": assessment,
        "native_execution": execution,
        "native_convergence": convergence,
        "input_verification": input_report,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "material": material.to_dict(),
        "protocol_sha256": PROPOSALS[settings["feature"]],
        "raw_DAT": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
        "physical_validation": "not_validated",
        "direct_serial_environment": engine.serial_environment,
    }
    checks = [
        {"name": c["name"], "status": "passed" if c["status"] == "PASS" else "failed"}
        for c in assessment["checks"]
    ]
    if any(data.get(k) != v for k, v in expected.items()) or receipt[
        "numerical_checks"
    ] != {
        "authority": "adapter_report",
        "status": "passed" if assessment["status"] == "PASS" else "failed",
        "checks": checks,
    }:
        raise ValueError(
            "Cached reference report disagrees with independent raw replay"
        )
    if (artifacts / "case.inp").read_bytes() != (job / "inputs/case.inp").read_bytes():
        raise ValueError("Executed/accepted input differs from captured deck")
    controls = {
        "geometry": spec.to_dict()["geometry"],
        "material": material.to_dict(),
        "protocol": PROPOSALS[settings["feature"]],
        "solver": spec.solver_version,
        "source": settings["implementation_sha256"],
        "resource": settings["resource_policy"],
    }
    return {
        "data": data,
        "assessment": assessment,
        "native_execution": execution,
        "controls": controls,
        "mesh": mesh,
        "parsed": parsed,
    }


def run_case(directory, feature, level, plan_path, plan_sha256, *, identities=None):
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    before = implementation_hashes()
    runners = runner_hashes()
    source = directory / "execution-source"
    source.mkdir()
    for name, digest in before.items():
        p = ROOT / "src/aeroworkbench" / name
        if _hash(p) != digest:
            raise ValueError("Source changed during freeze")
        out = source / (name + ".txt")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, out)
    shutil.copyfile(__file__, source / "runner.py.txt")
    shutil.copyfile(
        ROOT / "scripts/check_structural_beam.py", source / "shared-beam-harness.py.txt"
    )
    report = {
        "status": "FAIL",
        "feature": feature,
        "level": level,
        "physical_validation": "not_validated",
        "execution_plan_sha256": plan_sha256,
        "execution_sources_before": before,
        "runner_before": runners,
    }
    job = None
    observed = None
    started = time.monotonic()
    try:
        verify_plan(plan_path, plan_sha256)
        with _heavy_lease():
            report.update(
                pressure_before=memory_pressure_flag(),
                disk_free_before=shutil.disk_usage(directory).free,
            )
            if (
                report["pressure_before"] != 1
                or report["disk_free_before"] < DISK_RESERVE
            ):
                raise ValueError("Normal pressure1 and512MiB reserve required")
            engine = binary()
            spec, inputs = capture_case(
                directory / "capture",
                engine,
                ROOT / "benchmarks" / REFERENCE_DIRS[feature],
                feature,
                level,
                **(identities or {}),
            )
            job = directory / "jobs" / spec.id
            report.update(job_id=spec.id, fingerprint=spec.fingerprint)
            write_json(directory / "run.json", report)
            with closing(
                JobManager(
                    directory / "jobs",
                    worker_python=sys.executable,
                    adapters=(adapter_for(engine, feature),),
                )
            ) as manager:
                manager.note_geometry(spec.geometry)
                manager.note_settings(spec.case_id, spec.settings_digest)
                identifier, fresh = manager.submit(spec, inputs)
                if not fresh or identifier != spec.id:
                    raise ValueError("Fresh owned reference job required")
                print(
                    json.dumps(
                        {
                            "event": "started",
                            "feature": feature,
                            "level": level,
                            "job_id": spec.id,
                        }
                    ),
                    flush=True,
                )
                deadline = time.monotonic() + spec.timeout_s + 10
                while manager.store.get(identifier)["state"] not in TERMINAL:
                    if manager.fatal_error:
                        raise RuntimeError(manager.fatal_error)
                    if (
                        time.monotonic() > deadline
                        or shutil.disk_usage(directory).free < DISK_RESERVE
                    ):
                        manager.cancel(identifier)
                        raise ValueError("Parent deadline/disk reserve stop")
                    time.sleep(0.1)
            record = read_json(job / "record.json")
            report.update(state=record["state"], terminal_reason=record.get("reason"))
            if record["state"] != "completed":
                if (job / "work/worker-error.json").is_file():
                    report["worker_error"] = read_json(job / "work/worker-error.json")
            else:
                observed = load_accepted(job)
                report.update(
                    status=observed["assessment"]["status"],
                    assessment=observed["assessment"],
                    native_execution=observed["native_execution"],
                )
    except Exception as exc:
        report.update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
    finally:
        report.update(
            elapsed_s=time.monotonic() - started,
            execution_sources_after=implementation_hashes(),
            runner_after=runner_hashes(),
            pressure_after=memory_pressure_flag(),
            disk_free_after=shutil.disk_usage(directory).free,
        )
        report["sources_unchanged"] = (
            before == report["execution_sources_after"]
            and runners == report["runner_after"]
        )
        if job is not None and (job / "record.json").is_file():
            report["cleanup"] = fresh_cleanup(job)
            if (job / "work/simulation-monitor.json").is_file():
                report["observed_native_monitor"] = read_json(
                    job / "work/simulation-monitor.json"
                )
        if (
            not report["sources_unchanged"]
            or report.get("cleanup", {}).get("status") != "PASS"
            or report["pressure_after"] != 1
            or report["disk_free_after"] < DISK_RESERVE
        ):
            report["status"] = "FAIL"
        write_json(directory / "run.json", report)
    print(
        json.dumps(
            {
                "event": "finished",
                "feature": feature,
                "level": level,
                "status": report["status"],
            }
        ),
        flush=True,
    )
    return report, observed


def controlled_study(directory, feature, plan, digest):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "FAIL",
        "feature": feature,
        "cases": [],
        "physical_validation": "not_validated",
    }
    observations = []
    identities = {
        key: new_id() for key in ("project_id", "revision_id", "component_id")
    }
    for level in LEVELS[feature]:
        case, observed = run_case(
            directory / level, feature, level, plan, digest, identities=identities
        )
        report["cases"].append(
            {"level": level, "status": case["status"], "job_id": case.get("job_id")}
        )
        if case["status"] != "PASS" or observed is None:
            break
        observations.append(observed)
        if level != "fine" and not expansion_allowed(case):
            report["expansion"] = "STOP; prospective resource/source/cleanup gate"
            break
    if len(observations) == 3:
        common = all(o["controls"] == observations[0]["controls"] for o in observations)
        if feature == "modal":
            fm, ff = [o["assessment"]["first_frequency_Hz"] for o in observations[1:]]
            change = abs(ff - fm) / abs(ff)
            passed = change <= 0.005
            report["refinement"] = {
                "medium_fine_frequency_relative_change": change,
                "limit": 0.005,
            }
        else:

            def points(o):
                return {
                    tuple(round(v, 12) for v in p): o["parsed"].temperatures[n]
                    for n, p in enumerate(o["mesh"].nodes, 1)
                }

            differences = []
            for first, second in zip(observations, observations[1:]):
                a, b = points(first), points(second)
                if not set(a) <= set(b):
                    raise ValueError("Nested thermal grids must share coarse nodes")
                differences.append(max(abs(t - b[p]) for p, t in a.items()))
            passed = max(differences) <= 0.001
            report["refinement"] = {
                "shared_node_max_temperature_changes_K": differences,
                "limit_K": 0.001,
                "qualification": "Linear patch test; no asymptotic order/GCI",
            }
        report.update(
            status="PASS" if common and passed else "FAIL",
            common_controls_verified=common,
        )
    write_json(directory / "study.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "case", "study", "inspect"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--feature", choices=tuple(LEVELS))
    parser.add_argument(
        "--level", choices=("coarse", "medium", "fine"), default="coarse"
    )
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--plan-sha256")
    args = parser.parse_args()
    if args.action == "plan":
        args.directory.mkdir(parents=True, exist_ok=False)
        write_json(args.directory / "execution-plan.json", prospective_plan())
        return
    if args.action == "inspect":
        o = load_accepted(args.directory)
        print(json.dumps(o["assessment"], indent=2))
        return
    if not args.feature:
        parser.error("--feature required for native case/study")
    if args.action == "case":
        report, _ = run_case(
            args.directory, args.feature, args.level, args.plan, args.plan_sha256
        )
    else:
        report = controlled_study(
            args.directory, args.feature, args.plan, args.plan_sha256
        )
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
