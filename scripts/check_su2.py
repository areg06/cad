"""Run the preregistered supplied-mesh SU2 reference serially, retaining raw data."""
# ruff: noqa: E402 -- explicit standalone source bootstrap

import argparse
import json
import math
import platform
import shutil
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.job_store import write_json
from aeroworkbench.adapters.simulation_process import (
    memory_pressure_flag,
    run_monitored,
)
from aeroworkbench.adapters.su2 import (
    ERRATUM_SHA256,
    MEMORY_STOP_BYTES,
    PROPOSAL_SHA256,
    capture_case,
    file_hash,
    inspect_binary,
    verify_case,
)
from aeroworkbench.adapters.su2_data import (
    evaluate_convergence,
    evaluate_regression,
    parse_history,
    parse_screen_regression,
    parse_surface,
)
from aeroworkbench.workers.manager import JobManager


def pid_exited(pid):
    """Read only PIDs observed in this live owned job; never signal saved PIDs."""
    query = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)],
        capture_output=True,
        text=True,
        check=False,
    )
    state = query.stdout.strip()
    if query.returncode not in (0, 1) or (query.returncode == 0 and not state):
        raise ValueError("Observed process state query unavailable")
    return query.returncode == 1 or state.startswith("Z")


def check_cleanup_job(
    manager, spec, sources, action, observation, *, marker_name="solver-process.json"
):
    """Observe a fresh live child before testing cancel/deadline and cleanup.

    The synthetic marker is accepted only for an explicitly synthetic portable
    test. Native SU2 runs use the real worker marker and preserve raw partial
    files without publishing an accepted aerodynamic result.
    """
    expected_marker = (
        "synthetic-child.json"
        if spec.data_class == "synthetic"
        else "solver-process.json"
    )
    if action not in ("cancel", "timeout") or marker_name != expected_marker:
        raise ValueError(
            "Known lifecycle action and correctly classified marker required"
        )
    observation.update(
        job_id=spec.id,
        action=action,
        data_class=spec.data_class,
        status="not_confirmed",
        child_observed=False,
    )
    identifier, created = manager.submit(spec, sources)
    if identifier != spec.id or not created:
        raise ValueError(
            "Lifecycle acceptance requires a fresh independently owned job"
        )
    folder = manager.store.root / spec.id
    marker = folder / "work" / marker_name
    terminal = {"completed", "failed", "cancelled", "timed_out", "interrupted"}
    try:
        until = time.monotonic() + min(30, spec.timeout_s + 2)
        while time.monotonic() < until:
            if marker.is_file():
                try:
                    raw = marker.read_bytes()
                    if len(raw) > 4096:
                        raise ValueError("Child lifecycle marker exceeds its bound")
                    child = json.loads(raw)["pid"]
                    if type(child) is not int or child <= 0:
                        raise ValueError("Positive observed child PID required")
                    break
                except json.JSONDecodeError:
                    # The synthetic fixture writes directly; real worker is atomic.
                    pass
            if manager.store.get(spec.id)["state"] in terminal:
                raise ValueError(
                    "Native/fixture child not observed before terminal state"
                )
            time.sleep(0.005)
        else:
            raise TimeoutError("Owned child startup was not observed")
        observation.update(child_observed=True, child_pid=child)
        if pid_exited(child):
            raise ValueError("Observed child had already exited; live stop unverified")
        observation["child_observed_live"] = True
        if action == "cancel" and not manager.cancel(spec.id):
            raise ValueError(
                "Cancellation lost the race to completion; stop unverified"
            )
        record = manager.wait(spec.id, timeout=spec.timeout_s + 5)
        observation["terminal_state"] = record["state"]
        expected = "cancelled" if action == "cancel" else "timed_out"
        if record["state"] != expected:
            raise ValueError("Expected owned job terminal state " + expected)
        owners = record.get("owner") or {}
        pids = {
            "child": child,
            **{
                k: v
                for k, v in owners.items()
                if k in ("supervisor_pid", "adapter_pid")
            },
        }
        until = time.monotonic() + 2
        while True:
            stopped = {k: pid_exited(v) for k, v in pids.items()}
            if all(stopped.values()):
                break
            if time.monotonic() >= until:
                raise ValueError("Owned process cleanup was not confirmed")
            time.sleep(0.01)
        if (
            manager.store.result(spec.id) is not None
            or (folder / "result.json").exists()
        ):
            raise ValueError(
                "Interrupted lifecycle job unexpectedly published a result"
            )
        observation.update(
            status="passed", processes_exited=stopped, accepted_result_absent=True
        )
    except BaseException as exc:
        observation.update(status="not_confirmed", error=str(exc)[:1000])
        raise
    finally:
        state = manager.store.get(spec.id)["state"]
        if state not in terminal:
            manager.cancel(spec.id)
            state = manager.wait(spec.id, timeout=5)["state"]
        observation["final_state"] = state
    return observation


def plot_case(directory):
    """Only actual retained histories/surface data; no interpolation of outputs."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    data = json.loads((directory / "artifacts/su2-results.json").read_text())
    assessment = data["numerical_assessment"]
    claim = (
        "OFFICIAL 21-ITERATION REGRESSION "
        + assessment["status"].upper()
        + " — no convergence claim"
        if data["mode"] == "release_regression"
        else (
            "CONVERGENCE "
            + assessment["status"].upper()
            + (" — NOT CONVERGED" if assessment["status"] != "pass" else "")
        )
    )
    rows = data["native_history"]
    iterations = [r["Inner_Iter"] for r in rows]
    figure, axes = plt.subplots(3, 1, figsize=(8, 9), constrained_layout=True)
    for key in ("rms[Rho]", "rms[RhoE]"):
        axes[0].plot(iterations, [r[key] for r in rows], label=key)
    axes[0].axhline(-10, color="gray", linestyle="--", label="density criterion")
    axes[0].set_ylabel("log10 RMS residual")
    for key in ("CL", "CD", "CMz"):
        axes[1].plot(iterations, [r[key] for r in rows], label=key)
    axes[1].set_ylabel("Native coefficient (1)")
    axes[1].set_xlabel("Native inner iteration")
    # Preserve original mesh cycle; separate surfaces by the supplied node y.
    surface = data["surface_si"]
    for label, selected in (
        ("y >= 0", [r for r in surface if r["y_m"] >= 0]),
        ("y < 0", [r for r in surface if r["y_m"] < 0]),
    ):
        ordered = sorted(selected, key=lambda r: r["x_m"])
        axes[2].plot(
            [r["x_m"] for r in ordered],
            [r["cp"] for r in ordered],
            ".-",
            markersize=2,
            label=label,
        )
    axes[2].invert_yaxis()
    axes[2].set_xlabel("Supplied wall x / 1 m chord")
    axes[2].set_ylabel("Native Cp (1)")
    for axis in axes:
        axis.legend(fontsize=8)
        axis.grid(alpha=0.2)
    figure.suptitle(
        "SU2 8.6.0 supplied-mesh Euler: "
        + data["mode"]
        + "\n"
        + claim
        + "\nNumerical benchmark; physical validation not established\n"
        + "CMz positive nose-down; inviscid CD excludes skin friction",
        fontsize=11,
    )
    figure.savefig(directory / "native-histories.png", dpi=140)
    plt.close(figure)


def run_case(manager, binary, reference, work, mode, timeout, report):
    spec, sources = capture_case(
        work / (mode + "-inputs"), binary, reference, mode, timeout_s=timeout
    )
    manager.submit(spec, sources)
    attempt = {"mode": mode, "job_id": spec.id, "state": "submitted"}
    report["attempted_jobs"].append(attempt)
    record = manager.wait(spec.id, timeout=timeout + 10)
    folder = manager.store.root / spec.id
    attempt["state"] = record["state"]
    monitor_path = folder / "work/simulation-monitor.json"
    marker = folder / "work/solver-process.json"
    attempt["native_child_started"] = marker.is_file()
    if monitor_path.is_file():
        attempt["monitor"] = json.loads(monitor_path.read_text())
    if attempt["native_child_started"]:
        report["native_solver_runs"] += 1
    if record["state"] != "completed":
        raise ValueError(
            f"Actual {mode} job {spec.id}: {record['state']}; raw retained"
        )
    receipt = manager.store.result(spec.id)
    data = json.loads((folder / "artifacts/su2-results.json").read_text())
    # Re-read raw bytes independently of the worker's accepted numeric envelope.
    _, _, mesh = verify_case(spec, folder / "inputs")
    history = parse_history((folder / "artifacts/history.csv").read_bytes())
    surface = parse_surface((folder / "artifacts/surface_flow.csv").read_bytes(), mesh)
    regression = evaluate_regression(
        parse_screen_regression((folder / "artifacts/solver.log").read_bytes()),
        returncode=data["native_solver_execution"]["exit_code"],
    )
    convergence = evaluate_convergence(
        history, returncode=data["native_solver_execution"]["exit_code"]
    )
    assert list(history) == data["native_history"]
    assert list(surface) == data["native_surface"]
    assert regression == data["release_regression"]
    assert convergence == data["convergence"]
    assert receipt["physical_validation"]["status"] == "not_validated"
    assert receipt["engineering_validity"] == "not_established"
    check = regression if mode == "release_regression" else convergence
    return folder, {
        "mode": mode,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "quality": check,
        "execution": data["native_solver_execution"],
        "raw_outputs_independently_reparsed": True,
        "final_values": data["final_values"],
        "geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--build-receipt", type=Path)
    parser.add_argument("--worker-python", type=Path, default=Path(sys.executable))
    parser.add_argument("--plot-python", type=Path)
    parser.add_argument(
        "--reference", type=Path, default=ROOT / "benchmarks/su2-reference"
    )
    parser.add_argument("--proposal-sha256")
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--examples", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--plot-case", type=Path)
    args = parser.parse_args()
    if args.plot_case:
        plot_case(args.plot_case)
        return
    if not all((args.work_dir, args.examples, args.evidence)):
        parser.error("--work-dir, --examples and --evidence required")
    if (
        args.proposal_sha256 != PROPOSAL_SHA256
        or file_hash((args.reference / "proposal.json").read_bytes()) != PROPOSAL_SHA256
    ):
        raise SystemExit("Frozen proposal SHA required; no runtime or solver launched")
    report = {
        "status": "PENDING",
        "kind": "playbook29 reference-adapter execution/traceability/comparison gate",
        "acceptance_scope": (
            "One real benchmark with traceable configuration, parsed output and "
            "honest comparison; separate longer-run convergence retains its own outcome"
        ),
        "proposal_sha256": PROPOSAL_SHA256,
        "surface_format_erratum_sha256": ERRATUM_SHA256,
        "controller_environment": {
            "python": platform.python_version(),
            "architecture": platform.machine(),
            "system": platform.system(),
            "release": platform.release(),
        },
        "cases": [],
        "native_solver_runs": 0,
        "attempted_jobs": [],
        "native_cleanup": [],
        "physical_validation": "not_validated",
        "engineering_validity": "not_established",
        "execution_source_sha256": {
            name: file_hash((ROOT / name).read_bytes())
            for name in (
                "scripts/check_su2.py",
                "src/aeroworkbench/adapters/su2.py",
                "src/aeroworkbench/adapters/su2_data.py",
                "src/aeroworkbench/adapters/simulation_process.py",
                "src/aeroworkbench/workers/su2.py",
                "src/aeroworkbench/workers/manager.py",
            )
        },
    }
    try:
        report["pressure_flag"] = memory_pressure_flag()
        if report["pressure_flag"] != 1:
            report["status"] = "BLOCKED"
            report["blocker"] = (
                "System memory pressure must be normal1 before execution"
            )
            return 2
        if not args.binary or not args.binary.is_file() or not args.build_receipt:
            report["blocker"] = "Native arm64 SU2 build/binary receipt unavailable"
            return 2
        work = args.work_dir.absolute()
        work.mkdir(parents=True, exist_ok=False)
        if args.examples.exists():
            raise ValueError("Use new examples destination; preserve prior results")
        binary = inspect_binary(args.binary, args.build_receipt, work / "help-probe")
        report["build_receipt"] = json.loads(args.build_receipt.read_text())
        spec, sources = capture_case(
            work / "preprocess-inputs", binary, args.reference, "release_regression"
        )
        probe = work / "preprocess"
        probe.mkdir()
        for name in ("run.cfg", "mesh_NACA0012_inv.su2"):
            shutil.copyfile(sources[name], probe / name)
        report["preprocessing"] = run_monitored(
            [binary.path, "run.cfg", "-d", "-t", "1"], probe, 30, MEMORY_STOP_BYTES
        )
        print(
            "SU2_PREPROCESS PASS (actual driver initialization, not convergence)",
            flush=True,
        )
        folders = []
        report["status"] = "FAIL"
        with closing(
            JobManager(
                work / "jobs",
                adapters=(binary.adapter,),
                worker_python=args.worker_python,
            )
        ) as manager:
            folder, short = run_case(
                manager, binary, args.reference, work, "release_regression", 120, report
            )
            folders.append(("release-regression", folder))
            report["cases"].append(short)
            if short["quality"]["status"] != "pass":
                raise ValueError(
                    "Frozen official21-iteration numerical comparison failed"
                )
            execution = short["execution"]
            peak = max(
                execution["max_sampled_rss_bytes"],
                execution["max_sampled_footprint_bytes"],
                execution["process_child_lifetime_max_rss_bytes"],
            )
            if peak >= MEMORY_STOP_BYTES * 0.75:
                raise ValueError(
                    "Measured short-run memory leaves insufficient headroom"
                )
            # Predeclared scaling from21 to1000 steps with4x allowance,900s cap.
            deadline = min(
                900, max(120, math.ceil(execution["elapsed_s"] * 1000 / 21 * 4))
            )
            report["long_run_deadline_s"] = deadline
            folder, long = run_case(
                manager, binary, args.reference, work, "convergence", deadline, report
            )
            folders.append(("convergence", folder))
            report["cases"].append(long)
            # The frozen proposal calls this a SEPARATE convergence assessment.
            # Preserve its failure, then finish stop checks and honest plots.
            # It cannot overwrite the long job's failed numerical receipt.
            report["separate_convergence_status"] = long["quality"]["status"]
            print(
                "SU2_SEPARATE_CONVERGENCE " + long["quality"]["status"].upper(),
                flush=True,
            )
            # The identical full case, interrupted deliberately. Deadline policy
            # is frozen before the first CFD output; never extend its iteration cap.
            started_at = manager.store.get(long["job_id"])["started_at"]
            startup = max(
                0, (folder / "work/solver-process.json").stat().st_mtime - started_at
            )
            timeout_deadline = max(
                0.2, startup * 1.5 + min(0.5, long["execution"]["elapsed_s"] * 0.2)
            )
            report["native_cleanup_deadline_s"] = timeout_deadline
            for action, limit in (("cancel", 30), ("timeout", timeout_deadline)):
                spec, sources = capture_case(
                    work / ("lifecycle-" + action + "-inputs"),
                    binary,
                    args.reference,
                    "convergence",
                    timeout_s=limit,
                )
                observation = {}
                report["native_cleanup"].append(observation)
                try:
                    check_cleanup_job(manager, spec, sources, action, observation)
                finally:
                    if observation.get("child_observed"):
                        report["native_solver_runs"] += 1
        args.examples.mkdir(parents=True, exist_ok=False)
        for name, source in folders:
            target = args.examples / name
            shutil.copytree(source, target)
            if args.plot_python:
                subprocess.run(
                    [
                        str(args.plot_python),
                        str(Path(__file__).resolve()),
                        "--plot-case",
                        str(target),
                    ],
                    check=True,
                    timeout=60,
                )
        report["status"] = "PASS"
    except Exception as exc:
        report["status"] = "FAIL"
        report["error"] = str(exc)[:2000]
        raise
    finally:
        report["recorded_unix_s"] = time.time()
        write_json(args.evidence, report)
        print("SU2_REFERENCE " + report["status"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
