#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Plan/run/inspect one-way wing references; review pressure pilot before expansion."""

import argparse
import hashlib
import json
import shutil
import signal
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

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

from aeroworkbench.adapters.calculix_load_transfer import (
    CASES,
    POLICY,
    PROPOSAL_SHA256,
    adapter_for,
    capture_case,
    implementation_hashes,
    verify_case,
)
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import memory_pressure_flag
from aeroworkbench.domain.jobs import sha256
from aeroworkbench.domain.validation import stable_id
from aeroworkbench.workers.contracts import validate_accepted
from aeroworkbench.workers.load_transfer import MAIN, analysis_from_raw
from aeroworkbench.workers.manager import JobManager


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def runner_hashes():
    return {
        "runner": _hash(__file__),
        "shared_beam_harness": _hash(ROOT / "scripts/check_structural_beam.py"),
    }


def prospective_plan():
    source_dir = ROOT / "benchmarks/load-transfer"
    return {
        "schema_version": 1,
        "kind": "prospective one-way analytic-to-wing native verification",
        "implementation_sha256": implementation_hashes(),
        "runner_sha256": runner_hashes(),
        "protocol_sha256": PROPOSAL_SHA256,
        "reference_sha256": {
            p.name: _hash(p) for p in sorted(source_dir.glob("*.json"))
        },
        "cases": list(CASES),
        "resource_policy": POLICY,
        "disk_reserve_bytes": DISK_RESERVE,
        "expansion": "Separate pressure_right pilot required: PASS, peak<75%512MiB, "
        "native<90s, normal1, source unchanged and recorded fresh PID/group absence",
        "mapping_error_and_solver_error_separate": True,
        "coupling": "one_way_static",
        "prepared_git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    }


def verify_plan(path, expected):
    if not path or not expected or file_digest(path, 256 * 1024)[1] != expected:
        raise ValueError("Pinned prospective one-way execution plan required")
    planned = read_json(path)
    fresh = prospective_plan()
    for p in (planned, fresh):
        p.pop("prepared_git_head", None)
    if planned != fresh:
        raise ValueError(
            "Execution sources, protocol or controls changed since registration"
        )


def load_accepted(job):
    """Read-only raw replay; do not trust a cached scalar or adapter PASS alone."""
    job = Path(job)
    spec, record = _captured(job)
    if file_digest(job / "result.json", 2_000_000)[1] != record["result_sha256"]:
        raise ValueError("Accepted transfer receipt changed")
    receipt = validate_accepted(spec, record, read_json(job / "result.json"))
    names = _inventory(job, "artifacts", receipt["artifacts"])
    required = {
        MAIN,
        "wing.inp",
        "wing.dat",
        "input-verification.json",
        "solver.log",
        "solver-process.json",
        "simulation-monitor.json",
        "mapped-loads.csv",
        "support-reactions.csv",
        "worker-runtime.json",
    }
    if not required <= names:
        raise ValueError("Complete transfer/native artifacts required")
    verified = verify_case(spec, job / "inputs", strict_sources=False)
    artifacts = job / "artifacts"
    execution = read_json(artifacts / "simulation-monitor.json")
    _native(
        execution,
        read_json(artifacts / "solver-process.json"),
        (artifacts / "solver.log").read_bytes(),
        completed=True,
    )
    parsed, expected = analysis_from_raw(
        spec, verified, (artifacts / "wing.dat").read_bytes(), execution
    )
    data = read_json(artifacts / MAIN)
    if (
        data != expected
        or read_json(artifacts / "input-verification.json") != verified[-1]
    ):
        raise ValueError("Stored transfer report disagrees with independent raw replay")
    checks = [
        {
            "name": row["name"],
            "status": "passed" if row["status"] == "PASS" else "failed",
        }
        for row in data["assessment"]["checks"]
    ]
    if receipt["numerical_checks"] != {
        "authority": "adapter_report",
        "status": "passed" if data["assessment"]["status"] == "PASS" else "failed",
        "checks": checks,
    }:
        raise ValueError("Accepted numerical authority/report differs")
    if (artifacts / "wing.inp").read_bytes() != (job / "inputs/wing.inp").read_bytes():
        raise ValueError("Executed/accepted wing input differs from capture")
    runtime = read_json(artifacts / "worker-runtime.json")
    if (
        runtime["implementation_sha256"] != verified[-2]["implementation_sha256"]
        or runtime["serial_environment"] != verified[0].serial_environment
    ):
        raise ValueError("Worker source/serial runtime differs")
    expected_values = {}
    for prefix, totals in (
        ("source_FRD", data["mapping"]["source_totals"]),
        ("support_FRD", data["assessment"]["physical_support_reaction_FRD"]),
    ):
        for kind, unit, key in (
            ("force", "N", "force_N"),
            ("moment", "N*m", "moment_N_m"),
        ):
            for axis, value in zip("xyz", totals[key]):
                expected_values[prefix + "_" + kind + "_" + axis] = (value, unit)
    for prefix, checks in (
        ("mapping", data["mapping"]["mapping_checks"]),
        ("native", data["assessment"]["native_solver_equilibrium"]),
    ):
        for kind, key in (("force", "force_N"), ("moment", "moment_N_m")):
            expected_values[prefix + "_" + kind + "_normalized_L2"] = (
                checks[key]["normalized_L2"],
                "1",
            )
    if {
        row["name"]: (row["value"], row["unit"]) for row in receipt["values"]
    } != expected_values:
        raise ValueError(
            "Accepted visible result values disagree with native assessment"
        )
    return {
        "data": data,
        "assessment": data["assessment"],
        "native_execution": execution,
        "spec": spec,
        "mesh": verified[3],
        "source": verified[2],
        "parsed": parsed,
    }


def bind_run_report(directory, report, observed, *, current=False):
    """Bind cached orchestration fields to accepted raw replay and frozen bytes."""
    directory = Path(directory)
    spec = observed["spec"]
    settings = json.loads(spec.settings_json)
    key = settings["case_key"]
    sha256(report["execution_plan_sha256"], "execution plan hash")
    expected = {
        "status": "PASS",
        "case_key": key,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "state": "completed",
        "native_job_submitted": True,
        "sources_unchanged": True,
        "native_execution": observed["native_execution"],
        "execution_sources_before": settings["implementation_sha256"],
        "execution_sources_after": settings["implementation_sha256"],
        "pressure_before": 1,
        "pressure_after": 1,
    }
    if (
        any(report.get(name) != value for name, value in expected.items())
        or observed["data"]["case_key"] != key
        or observed["assessment"]["status"] != "PASS"
    ):
        raise ValueError(
            "Run summary differs from accepted case/monitor/source identity"
        )
    cleanup = report.get("cleanup", {})
    queries = cleanup.get("queries", [])
    if (
        cleanup.get("status") != "PASS"
        or cleanup.get("signals_sent") is not False
        or not queries
        or any(
            q["exit_code"] != 1 or q["stdout"].strip() or q["stderr"].strip()
            for q in queries
        )
    ):
        raise ValueError("Recorded fresh owned cleanup did not pass")
    runners = report.get("runner_before")
    if (
        not isinstance(runners, dict)
        or set(runners) != {"runner", "shared_beam_harness"}
        or runners != report.get("runner_after")
    ):
        raise ValueError("Exact unchanged runner source inventory required")
    for value in runners.values():
        sha256(value, "runner hash")
    for name, checksum in settings["implementation_sha256"].items():
        if (
            file_digest(
                directory / "execution-source" / (name + ".txt"), 8 * 1024 * 1024
            )[1]
            != checksum
        ):
            raise ValueError("Frozen execution source differs from accepted job")
    for name, filename in (
        ("runner", "runner.py.txt"),
        ("shared_beam_harness", "shared-beam-harness.py.txt"),
    ):
        if (
            file_digest(directory / "execution-source" / filename, 2 * 1024 * 1024)[1]
            != runners[name]
        ):
            raise ValueError("Frozen runner differs from run report")
    if current and (
        settings["implementation_sha256"] != implementation_hashes()
        or runners != runner_hashes()
    ):
        raise ValueError("Pilot belongs to another execution-source cohort")
    return {
        "plan": report["execution_plan_sha256"],
        "sources": settings["implementation_sha256"],
        "runners": runners,
        "protocol": settings["protocol_sha256"],
        "runtime": spec.solver_version,
        "policy": settings["policy"],
    }


def _pilot(path, plan_sha):
    if path is None:
        raise ValueError("Review completed pressure_right pilot before another case")
    path = Path(path)
    report = read_json(path / "run.json")
    if (
        report.get("case_key") != "pressure_right"
        or report.get("execution_plan_sha256") != plan_sha
        or not expansion_allowed(report)
    ):
        raise ValueError("Pilot numerical/resource/source/cleanup gate did not pass")
    stable_id(report["job_id"], "pilot job")
    observed = load_accepted(path / "jobs" / report["job_id"])
    bind_run_report(path, report, observed, current=True)
    if observed["data"]["case_key"] != "pressure_right":
        raise ValueError("Expansion requires the pressure pilot")


def run_case(directory, key, plan, plan_sha, *, pilot=None):
    if key not in CASES:
        raise ValueError("Registered transfer case required")
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    before = implementation_hashes()
    runners = runner_hashes()
    freeze = directory / "execution-source"
    freeze.mkdir()
    for name, checksum in before.items():
        source = ROOT / "src/aeroworkbench" / name
        if _hash(source) != checksum:
            raise ValueError("Source changed before freeze")
        target = freeze / (name + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    shutil.copyfile(__file__, freeze / "runner.py.txt")
    shutil.copyfile(
        ROOT / "scripts/check_structural_beam.py", freeze / "shared-beam-harness.py.txt"
    )
    report = {
        "status": "FAIL",
        "case_key": key,
        "native_job_submitted": False,
        "execution_plan_sha256": plan_sha,
        "execution_sources_before": before,
        "runner_before": runners,
        "physical_validation": "not_validated",
        "coupling": "one_way_static",
    }
    job = None
    observed = None
    started = time.monotonic()
    try:
        verify_plan(plan, plan_sha)
        with _heavy_lease():
            report.update(
                pressure_before=memory_pressure_flag(),
                disk_free_before=shutil.disk_usage(directory).free,
            )
            if (
                report["pressure_before"] != 1
                or report["disk_free_before"] < DISK_RESERVE
            ):
                report["status"] = "BLOCKED"
                raise ValueError("Normal pressure1 and512MiB reserve required")
            if key != "pressure_right":
                _pilot(pilot, plan_sha)
            engine = binary()
            spec, inputs = capture_case(
                directory / "capture", engine, ROOT / "benchmarks/load-transfer", key
            )
            job = directory / "jobs" / spec.id
            report.update(job_id=spec.id, fingerprint=spec.fingerprint)
            write_json(directory / "run.json", report)
            with closing(
                JobManager(
                    directory / "jobs",
                    worker_python=sys.executable,
                    adapters=(adapter_for(engine),),
                )
            ) as manager:
                manager.note_geometry(spec.geometry)
                manager.note_settings(spec.case_id, spec.settings_digest)
                identifier, fresh = manager.submit(spec, inputs)
                if not fresh or identifier != spec.id:
                    raise ValueError("Fresh owned transfer job required")
                report["native_job_submitted"] = True
                print(
                    json.dumps(
                        {"event": "started", "case_key": key, "job_id": spec.id}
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
        report.update(error_type=type(exc).__name__, error=str(exc))
    finally:
        report["elapsed_s"] = time.monotonic() - started
        for name, check in (
            ("execution_sources_after", implementation_hashes),
            ("runner_after", runner_hashes),
            ("pressure_after", memory_pressure_flag),
            ("disk_free_after", lambda: shutil.disk_usage(directory).free),
        ):
            try:
                report[name] = check()
            except Exception as exc:
                report.setdefault("finalization_errors", {})[name] = str(exc)[:1000]
        report["sources_unchanged"] = before == report.get(
            "execution_sources_after"
        ) and runners == report.get("runner_after")
        if job is not None and (job / "record.json").is_file():
            try:
                report["cleanup"] = fresh_cleanup(job)
            except Exception as exc:
                report["cleanup"] = {
                    "status": "FAIL",
                    "error": str(exc)[:1000],
                    "signals_sent": False,
                }
                report.setdefault("finalization_errors", {})["cleanup"] = str(exc)[
                    :1000
                ]
            try:
                if (job / "work/simulation-monitor.json").is_file():
                    report["observed_native_monitor"] = read_json(
                        job / "work/simulation-monitor.json"
                    )
                    if (
                        report["observed_native_monitor"]
                        .get("reason", "")
                        .startswith("memory_pressure_")
                    ):
                        report["status"] = "BLOCKED"
            except Exception as exc:
                report.setdefault("finalization_errors", {})["native_monitor"] = str(
                    exc
                )[:1000]
        if (
            not report["sources_unchanged"]
            or report.get("finalization_errors")
            or (
                report["native_job_submitted"]
                and report.get("cleanup", {}).get("status") != "PASS"
            )
        ):
            report["status"] = "FAIL"
        elif report["status"] == "PASS" and (
            report.get("pressure_after") != 1
            or report.get("disk_free_after", 0) < DISK_RESERVE
        ):
            report["status"] = "BLOCKED"
        write_json(directory / "run.json", report)
    print(
        json.dumps({"event": "finished", "case_key": key, "status": report["status"]}),
        flush=True,
    )
    return report, observed


def assess_study(directory):
    directory = Path(directory)
    rows = []
    cohort = None
    for key in CASES:
        run = read_json(directory / key / "run.json")
        if run["case_key"] != key or run["status"] != "PASS":
            raise ValueError("Allthree preregistered native cases must pass")
        stable_id(run["job_id"], "wing job")
        observed = load_accepted(directory / key / "jobs" / run["job_id"])
        controls = bind_run_report(directory / key, run, observed)
        if cohort is None:
            cohort = controls
        elif cohort != controls:
            raise ValueError("Study mixes distinct execution plans/source cohorts")
        if (
            observed["data"]["case_key"] != key
            or observed["assessment"]["status"] != "PASS"
        ):
            raise ValueError("Native raw replay differs")
        rows.append(
            {
                "case_key": key,
                "job_id": run["job_id"],
                "assessment": observed["assessment"],
                "native_execution": observed["native_execution"],
            }
        )
    report = {
        "status": "PASS",
        "cases": rows,
        "coupling": "one_way_static",
        "physical_validation": "not_validated",
        "mapping_and_solver_errors_separate": True,
        "refinement_or_displacement_accuracy": "NOT_ASSESSED",
        "common_source_plan_runner_cohort": cohort,
    }
    if (directory / "study.json").exists():
        raise ValueError("Retain existing study record")
    write_json(directory / "study.json", report)
    return report


def main():
    def interrupted(signum, frame):
        raise KeyboardInterrupt("Owned transfer driver termination requested")

    signal.signal(signal.SIGTERM, interrupted)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "case", "inspect", "study"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--case", choices=CASES, default="pressure_right")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--pilot", type=Path)
    args = parser.parse_args()
    if args.action == "plan":
        args.directory.mkdir(parents=True, exist_ok=False)
        write_json(args.directory / "execution-plan.json", prospective_plan())
        return
    if args.action == "inspect":
        observed = load_accepted(args.directory)
        print(json.dumps(observed["assessment"], indent=2))
        return
    if args.action == "study":
        report = assess_study(args.directory)
    else:
        report, _ = run_case(
            args.directory, args.case, args.plan, args.plan_sha256, pilot=args.pilot
        )
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
