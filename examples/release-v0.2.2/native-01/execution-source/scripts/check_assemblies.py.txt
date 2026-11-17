#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone bootstrap before project imports
"""Plan/run sequential native console assembly checks with preserved evidence."""

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from check_structural_beam import _heavy_lease

from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.simulation_process import child_memory, memory_pressure_flag

POLICY = {
    "pressure_required": 1,
    "disk_reserve_bytes": 512 * 1024 * 1024,
    "native_timeout_s": 120,
    "sampled_memory_stop_bytes": 1024 * 1024 * 1024,
    "log_stop_bytes": 2 * 1024 * 1024,
    "heavy_jobs": 1,
}
BOOTSTRAP = {
    "scope": "Fresh launch-only PYTHONUSERBASE; no bundle or global site edits",
    "layouts": ["lib/python3.13/site-packages", "lib/python/site-packages"],
    "pth_line": "import sys; sys.dont_write_bytecode = True; "
    "sys._awb_bytecode_hook = 'assembly_launch_v1'\n",
    "verification": "Require actual hook marker and effective flag in bootstrap probe; "
    "strict vendor seal before/after, no guarantee inferred for pre-site imports",
}
SOURCES = (
    "src/aeroworkbench/domain/assembly.py",
    "src/aeroworkbench/domain/frames.py",
    "src/aeroworkbench/domain/units.py",
    "src/aeroworkbench/domain/validation.py",
    "src/aeroworkbench/commands/assembly.py",
    "src/aeroworkbench/commands/inspection.py",
    "src/aeroworkbench/adapters/assembly_demo.py",
    "src/aeroworkbench/adapters/assembly_store.py",
    "src/aeroworkbench/adapters/sidecar.py",
    "src/aeroworkbench/adapters/resources/aircraft_demo.json",
    "src/aeroworkbench/adapters/freecad/assembly.py",
    "src/aeroworkbench/adapters/freecad/assembly_panel.py",
    "src/aeroworkbench/adapters/freecad/service.py",
    "src/aeroworkbench/adapters/freecad/host.py",
    "src/aeroworkbench/adapters/freecad/workbench.py",
    "src/aeroworkbench/workers/resources.py",
    "src/aeroworkbench/adapters/process_metrics.py",
    "src/aeroworkbench/adapters/simulation_process.py",
    "tests/freecad/assembly.FCMacro",
    "scripts/check_assemblies.py",
    "scripts/check_structural_beam.py",
    "scripts/freecad_ui_profile.py",
    "benchmarks/assembly/selection.json",
    "benchmarks/assembly/native-api-erratum.json",
    "benchmarks/assembly/native-view-restore-erratum.json",
    "benchmarks/assembly/view-restore/assembly-view-restore-proof.json",
    "benchmarks/assembly/view-restore/source-excerpts.json",
    "benchmarks/assembly/view-restore/actual-xml-readonly.json",
)
PREFS = Path.home() / "Library/Preferences/FreeCAD/v27-1/user.cfg"
MACRO = "tests/freecad/assembly.FCMacro"
CASE_KIND = "prospective live native console assembly verification"


class ResourceAdmissionBlocked(ValueError):
    pass


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def hashes():
    return {name: digest(ROOT / name) for name in SOURCES}


def plan(host):
    return {
        "schema_version": 1,
        "kind": CASE_KIND,
        "host": str(host.resolve()),
        "host_sha256": digest(host),
        "source_sha256": hashes(),
        "policy": POLICY,
        "phases": ["bootstrap", "create", "reopen"],
        "bootstrap": BOOTSTRAP,
        "manual_GUI": "Separate, not claimed by console/API",
        "prepared_git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    }


def verify_plan(path, expected, host):
    if not path or not expected or digest(path) != expected:
        raise ValueError("Pinned prospective native assembly plan required")
    actual = read_json(path)
    fresh = plan(host)
    for p in (actual, fresh):
        p.pop("prepared_git_head", None)
    if actual != fresh:
        raise ValueError("Native assembly source, host or selected criteria changed")


def profile_module():
    spec = importlib.util.spec_from_file_location(
        "assembly_ui_profile", ROOT / "scripts/freecad_ui_profile.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def selected_hosts_closed(profile, host):
    candidates = (host, host.with_name("freecad"), host.parents[2] / "MacOS/FreeCAD")
    for path in candidates:
        if path.exists():
            profile._closed(path)


def vendor_signature(host):
    args = ["/usr/bin/codesign", "--verify", "--deep", "--strict", str(host.parents[3])]
    result = subprocess.run(args, capture_output=True, text=True, timeout=30)
    return {
        "command": args,
        "exit_code": result.returncode,
        "output": (result.stdout + result.stderr)[:16000],
    }


def prepare_scoped_userbase(userbase):
    """Owned launch-only site hook; never modify default user or vendor paths."""
    userbase = Path(userbase)
    userbase.mkdir(parents=True, exist_ok=False)
    hook_files = []
    for layout in BOOTSTRAP["layouts"]:
        site_directory = userbase / layout
        site_directory.mkdir(parents=True, exist_ok=False)
        hook = site_directory / "00_awb_bytecode.pth"
        hook.write_text(BOOTSTRAP["pth_line"])
        hook_files.append({"path": str(hook), "sha256": digest(hook)})
    return userbase, hook_files


def absence_queries(pid):
    queries = []
    for args in (
        ["/bin/ps", "-p", str(pid), "-o", "pid=,ppid=,pgid="],
        ["/usr/bin/pgrep", "-g", str(pid)],
    ):
        try:
            q = subprocess.run(args, capture_output=True, text=True, timeout=5)
            queries.append(
                {
                    "command": args,
                    "exit_code": q.returncode,
                    "stdout": q.stdout,
                    "stderr": q.stderr,
                }
            )
        except BaseException as exc:
            queries.append(
                {
                    "command": args,
                    "exit_code": None,
                    "stdout": "",
                    "stderr": str(exc),
                    "error_type": type(exc).__name__,
                }
            )
    return queries


def wait_for_normal_pressure(monitor, started):
    """Idle only; elapsed time never authorizes launch at a non-normal flag."""
    limit = POLICY.get("prelaunch_wait_s", 0)
    while True:
        pressure = memory_pressure_flag()
        elapsed = time.monotonic() - started
        monitor.setdefault("pressure_admission_samples", []).append(
            {"elapsed_s": elapsed, "pressure": pressure}
        )
        if pressure == 1:
            return
        if pressure != 2 or elapsed >= limit:
            raise ResourceAdmissionBlocked(
                "Warning/unknown pressure; native phase not launched"
            )
        time.sleep(0.5)


def run_phase(host, phase, work, output, on_started=None):
    cfg = work / (phase + ".user.cfg")
    cfg.write_bytes(
        profile_module().profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    log_path = work / (phase + ".log")
    userbase, hook_files = prepare_scoped_userbase(work / (phase + "-python-userbase"))
    env = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(Path.home()),
        "LC_ALL": "C",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUSERBASE": str(userbase),
        "AWB_SOURCE_ROOT": str(ROOT),
        "AWB_WORK_DIR": str(work),
        "AWB_PHASE": phase,
        "AWB_EVIDENCE_FILE": str(output),
        "AWB_BASELINE_MODEL": str(work / "baseline-model.json"),
    }
    if os.environ.get("TMPDIR"):
        env["TMPDIR"] = os.environ["TMPDIR"]
    args = [
        str(host),
        "--user-cfg",
        str(cfg),
        "--system-cfg",
        str(work / (phase + ".system.cfg")),
        str(ROOT / MACRO),
    ]
    monitor = {
        "phase": phase,
        "status": "FAIL",
        "command": args,
        "policy": POLICY,
        "samples": [],
        "signals": [],
        "scoped_bootstrap": {"userbase": str(userbase), "hook_files": hook_files},
    }
    process = None
    started = time.monotonic()
    with log_path.open("wb") as log:
        try:
            wait_for_normal_pressure(monitor, started)
            process = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=env,
                start_new_session=True,
            )
            monitor["pid"] = process.pid
            if on_started is not None:
                on_started(monitor)
            monitor["pgid"] = os.getpgid(process.pid)
            if monitor["pgid"] != process.pid:
                raise ValueError("Fresh native session/group ownership required")
            print(
                json.dumps(
                    {"event": "native_started", "phase": phase, "pid": process.pid}
                ),
                flush=True,
            )
            while process.poll() is None:
                pressure = memory_pressure_flag()
                try:
                    memory = child_memory(process.pid)
                except OSError:
                    if process.poll() is not None:
                        break
                    raise
                sample = {
                    "elapsed_s": time.monotonic() - started,
                    "pressure": pressure,
                    **memory,
                }
                monitor["samples"].append(sample)
                if pressure != 1:
                    raise ResourceAdmissionBlocked(
                        "Native stopped on memory-pressure warning"
                    )
                if max(memory.values()) > POLICY["sampled_memory_stop_bytes"]:
                    raise ValueError("Native sampled memory stop")
                if sample["elapsed_s"] > POLICY["native_timeout_s"]:
                    raise ValueError("Native timeout")
                if (
                    log_path.stat().st_size > POLICY["log_stop_bytes"]
                    or shutil.disk_usage(work).free < POLICY["disk_reserve_bytes"]
                ):
                    raise ValueError("Native log/disk reserve stop")
                time.sleep(0.1)
            monitor["exit_code"] = process.wait(timeout=5)
            data = read_json(output) if output.is_file() else {}
            if (
                monitor["exit_code"] != 0
                or data.get("status") != "PASS"
                or data.get("pid") != process.pid
            ):
                raise ValueError("Native assembly phase did not complete its checks")
            monitor["status"] = "PASS"
        except BaseException as exc:
            monitor.update(
                status="BLOCKED"
                if isinstance(exc, ResourceAdmissionBlocked)
                else "FAIL",
                error_type=type(exc).__name__,
                error=str(exc),
            )
        finally:
            if process is not None and process.poll() is None:
                # Signal only the still-owned live session leader/group. A
                # persisted or already reaped PID is never used for signaling.
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                monitor["signals"].append("SIGTERM")
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    monitor["signals"].append("SIGKILL")
                    process.wait(timeout=5)
            if process is not None:
                monitor["exit_code"] = process.returncode
                queries = absence_queries(process.pid)
                monitor["fresh_absence_queries"] = queries
                monitor["owned_process_and_group_absent"] = all(
                    q["exit_code"] == 1
                    and not q["stdout"].strip()
                    and not q["stderr"].strip()
                    for q in queries
                )
                if not monitor["owned_process_and_group_absent"]:
                    monitor["status"] = "FAIL"
            monitor["elapsed_s"] = time.monotonic() - started
            try:
                write_json(work / (phase + "-monitor.json"), monitor)
            except BaseException as exc:
                monitor["status"] = "FAIL"
                monitor["monitor_write_error"] = str(exc)
    print(
        json.dumps(
            {"event": "native_finished", "phase": phase, "status": monitor["status"]}
        ),
        flush=True,
    )
    return monitor


def run(args):
    work = args.directory.resolve()
    work.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "FAIL",
        "kind": "actual native console/API; GUI observation separate",
        "runs": [],
        "native_launched": False,
    }
    host = args.host.resolve()
    profile = profile_module()
    before = hashes()
    backup = None
    try:
        verify_plan(args.plan, args.plan_sha256, host)
        report.update(
            pressure_before=memory_pressure_flag(),
            disk_free_before=shutil.disk_usage(work).free,
        )
        if report["pressure_before"] != 1 and POLICY.get("prelaunch_wait_s", 0):
            report["preflight_pressure_initial"] = report["pressure_before"]
            report["status"] = "BLOCKED"
            wait_for_normal_pressure(report, time.monotonic())
            report["pressure_before"] = report["pressure_admission_samples"][-1][
                "pressure"
            ]
            report["status"] = "FAIL"  # Still incomplete; later gates determine result.
        if (
            report["pressure_before"] != 1
            or report["disk_free_before"] < POLICY["disk_reserve_bytes"]
        ):
            report["status"] = "BLOCKED"
            raise ValueError(
                "Normal pressure1 and512MiB disk reserve required before native launch"
            )
        with _heavy_lease():
            selected_hosts_closed(profile, host)
            report["vendor_signature_before"] = vendor_signature(host)
            if report["vendor_signature_before"]["exit_code"] != 0:
                raise ValueError("Strict vendor seal must pass before native launch")
            if PREFS.is_file():
                backup = work / "private-global-preferences.before.cfg"
                shutil.copy2(PREFS, backup)
                report["preferences_before"] = {
                    "sha256": digest(PREFS),
                    "mode": stat.S_IMODE(PREFS.stat().st_mode),
                }
            freeze = work / "execution-source"
            freeze.mkdir()
            for name, h in before.items():
                target = freeze / (name + ".txt")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
                if digest(target) != h:
                    raise ValueError("Source changed while freezing")

            def started(monitor):
                report["native_launched"] = True
                report["runs"].append(monitor)

            for phase in ("bootstrap", "create", "reopen"):
                monitor = run_phase(
                    host,
                    phase,
                    work,
                    work / (phase + "-result.json"),
                    on_started=started,
                )
                if not any(monitor is r for r in report["runs"]):
                    report["runs"].append(monitor)
                if monitor["status"] != "PASS":
                    report["status"] = monitor["status"]
                    raise ValueError(
                        "Native phase failed; preserve report and fix in scope"
                    )
                if phase == "create":
                    write_json(
                        work / "baseline-model.json",
                        read_json(work / "create-result.json")["baseline_model"],
                    )
            if len({run["pid"] for run in report["runs"]}) != 3:
                raise ValueError("Fresh-process reopen required")
            report["status"] = "PASS"
    except BaseException as exc:
        report.update(error_type=type(exc).__name__, error=str(exc))
    finally:
        report["source_before"] = before
        for key, query in (
            ("source_after", hashes),
            ("pressure_after", memory_pressure_flag),
        ):
            try:
                report[key] = query()
            except BaseException as exc:
                report[key] = None
                report.setdefault("final_query_errors", []).append(
                    {"query": key, "error_type": type(exc).__name__, "error": str(exc)}
                )
                report["status"] = "FAIL"
        report["source_unchanged"] = before == report["source_after"]
        if not report["source_unchanged"]:
            report["status"] = "FAIL"
        try:
            if backup is not None:
                selected_hosts_closed(profile, host)
                if digest(PREFS) != digest(backup) or stat.S_IMODE(
                    PREFS.stat().st_mode
                ) != stat.S_IMODE(backup.stat().st_mode):
                    shutil.copy2(PREFS, work / "private-global-preferences.after.cfg")
                    profile._atomic(
                        PREFS, backup.read_bytes(), stat.S_IMODE(backup.stat().st_mode)
                    )
                    report["preference_restoration_performed"] = True
                report["preferences_after"] = {
                    "sha256": digest(PREFS),
                    "mode": stat.S_IMODE(PREFS.stat().st_mode),
                }
                if report["preferences_after"] != report["preferences_before"]:
                    report["status"] = "FAIL"
        except BaseException as exc:
            report["preservation_error"] = str(exc)
            report["status"] = "FAIL"
        try:
            if report["native_launched"]:
                report["vendor_signature_after"] = vendor_signature(host)
                if report["vendor_signature_after"]["exit_code"] != 0:
                    report["status"] = "FAIL"
        except BaseException as exc:
            report["vendor_signature_after_error"] = str(exc)
            report["status"] = "FAIL"
        report["private_config_backups"] = (
            "Ignored work storage only; never archive user preference contents"
        )
        write_json(work / "run.json", report)
    print(
        json.dumps(
            {
                "status": report["status"],
                "native_launched": report["native_launched"],
                "directory": str(work),
            }
        ),
        flush=True,
    )
    if report["status"] != "PASS":
        raise SystemExit(1)


def main():
    def interrupted(signum, frame):
        raise KeyboardInterrupt("Native assembly driver termination requested")

    signal.signal(signal.SIGTERM, interrupted)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("plan", "run"))
    p.add_argument("--host", type=Path, required=True)
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--plan", type=Path)
    p.add_argument("--plan-sha256")
    args = p.parse_args()
    if args.action == "plan":
        args.directory.mkdir(parents=True, exist_ok=False)
        write_json(args.directory / "execution-plan.json", plan(args.host))
    else:
        run(args)


if __name__ == "__main__":
    main()
