#!/usr/bin/env python3
"""Source-pinned native Coin/Qt motion and fresh reopen; CUA remains separate."""

import argparse
import hashlib
import importlib.util
import json
import os
import plistlib
import shutil
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from aeroworkbench.adapters.simulation_process import (  # noqa: E402
    child_memory,
    memory_pressure_flag,
)


def harness():
    spec = importlib.util.spec_from_file_location(
        "motion_harness", ROOT / "scripts/check_assemblies.py"
    )
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    h.MACRO = "tests/freecad/engine_motion.FCMacro"
    h.SOURCES = tuple(
        sorted(
            {
                *h.SOURCES,
                *(str(p.relative_to(ROOT)) for p in (ROOT / "src").rglob("*.py")),
                h.MACRO,
                "scripts/check_engine_motion.py",
            }
        )
    )
    return h


def plan(h, host):
    result = h.plan(host)
    result["kind"] = "actual GUI API linked/inspection motion; no physics; CUA separate"
    result["phases"] = ["gui", "reopen"]
    result["input_model"] = {
        "path": "projects/cfm56-5b/print-kit/engine-assembly.FCStd",
        "sha256": h.digest(ROOT / "projects/cfm56-5b/print-kit/engine-assembly.FCStd"),
    }
    return result


def run_gui(h, host, work):
    app = next(p for p in host.parents if p.suffix == ".app")
    data = work / "user-data"
    data.mkdir()
    (work / "home").mkdir()
    from aeroworkbench.adapters.freecad.dev_install import install_link

    install_link(ROOT / "freecad/AeroWorkbench", data / "Mod")
    cfg = work / "gui.user.cfg"
    cfg.write_bytes(
        h.profile_module().profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    userbase, _ = h.prepare_scoped_userbase(work / "gui-python-userbase")
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUSERBASE=str(userbase),
        FREECAD_USER_DATA=str(data),
        FREECAD_USER_HOME=str(work / "home"),
        AWB_SOURCE_ROOT=str(ROOT),
        AWB_WORK_DIR=str(work),
        AWB_PHASE="gui",
        AWB_MCP_PYTHON=str(ROOT / ".venv-mcp/bin/python"),
        AWB_TERMINAL_DIRECTORY=str(ROOT / ".deps/terminal-native"),
    )
    args = [
        "/usr/bin/open",
        "-W",
        "-n",
        "-a",
        str(app),
        "--args",
        "--user-cfg",
        str(cfg),
        "--system-cfg",
        str(work / "gui.system.cfg"),
        str(ROOT / h.MACRO),
    ]
    report = {
        "phase": "gui",
        "status": "FAIL",
        "command": args,
        "samples": [],
        "signals": [],
    }
    pid = None
    owned_command = None
    start = time.monotonic()
    with (work / "gui.log").open("xb") as log:
        process = subprocess.Popen(args, env=env, stdout=log, stderr=log)
        try:
            while process.poll() is None:
                elapsed = time.monotonic() - start
                pressure = memory_pressure_flag()
                if pid is None and (work / "host.pid").exists():
                    pid = int((work / "host.pid").read_text())
                    owned_command = subprocess.check_output(
                        ["/bin/ps", "-p", str(pid), "-o", "command="], text=True
                    ).strip()
                    assert (
                        str(app / "Contents/Resources/bin/freecad") in owned_command
                        and str(ROOT / h.MACRO) in owned_command
                    )
                    report.update(pid=pid, owned_command=owned_command)
                    print(
                        json.dumps({"event": "GUI_API_STARTED", "pid": pid}), flush=True
                    )
                memory = child_memory(pid) if pid else {}
                report["samples"].append(
                    {"elapsed_s": elapsed, "pressure": pressure, **memory}
                )
                if pressure != 1:
                    raise RuntimeError(
                        "Normal pressure1 required during native API proof"
                    )
                if memory.get("rss_bytes", 0) > h.POLICY["sampled_memory_stop_bytes"]:
                    raise RuntimeError("Native GUI RSS exceeds1GiB")
                if elapsed > h.POLICY["native_timeout_s"]:
                    raise RuntimeError("Native GUI API timeout")
                if (work / "gui.log").stat().st_size > h.POLICY["log_stop_bytes"]:
                    raise RuntimeError("Native GUI log bound exceeded")
                time.sleep(0.1)
            report["exit_code"] = process.returncode
            result = json.loads((work / "gui-result.json").read_text())
            if process.returncode != 0 or result["status"] != "PASS":
                raise RuntimeError("Native GUI checks failed; inspect gui-result.json")
            h.selected_hosts_closed(h.profile_module(), host)
            report["status"] = "PASS"
        except BaseException as exc:
            report["error"] = str(exc)
            if pid and owned_command:
                check = subprocess.run(
                    ["/bin/ps", "-p", str(pid), "-o", "command="],
                    text=True,
                    capture_output=True,
                )
                if check.returncode == 0 and check.stdout.strip() == owned_command:
                    os.kill(pid, signal.SIGTERM)
                    report["signals"].append("SIGTERM")
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                report["launcher_wait_timeout"] = True
        finally:
            report["elapsed_s"] = time.monotonic() - start
            (work / "gui-monitor.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def preserve_gui_cache(h, host, work, manifest_before):
    """Preserve only the already-identified unsealed pre-site ASCII cache."""
    h.selected_hosts_closed(h.profile_module(), host)
    app = next(p for p in host.parents if p.suffix == ".app")
    manifest = app / "Contents/_CodeSignature/CodeResources"
    assert h.digest(manifest) == manifest_before
    before = subprocess.run(
        [
            "/usr/bin/codesign",
            "--verify",
            "--deep",
            "--strict",
            "--verbose=4",
            str(app),
        ],
        capture_output=True,
        text=True,
    )
    result = {"before_exit_code": before.returncode, "manifest_unchanged": True}
    if before.returncode:
        rel = "Resources/lib/python3.13/encodings/__pycache__/ascii.cpython-313.pyc"
        cache = app / "Contents" / rel
        lines = (before.stdout + before.stderr).splitlines()
        assert [v for v in lines if v.startswith("file added: ")] == [
            "file added: " + str(cache)
        ]
        assert not any(v.startswith(("file modified:", "file missing:")) for v in lines)
        tree = plistlib.loads(manifest.read_bytes())
        assert all(rel not in tree.get(k, {}) for k in ("files", "files2"))
        payload = cache.read_bytes()
        mode = stat.S_IMODE(cache.stat().st_mode)
        assert (
            len(payload) == 2780
            and hashlib.sha256(payload).hexdigest()
            == "5c53dcc31625a85273641de6bea940e23803bb4206e419a6575a7b09c09fcc16"
        )
        dest = work / "preserved-ascii.cpython-313.pyc"
        assert not dest.exists()
        dest.write_bytes(payload)
        dest.chmod(mode)
        assert dest.read_bytes() == payload
        cache.unlink()
        result["preserved"] = {
            "path": rel,
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "mode": mode,
            "creator": "known GUI pre-site cache; not signed content",
        }
    result["after"] = h.vendor_signature(host)
    assert h.digest(manifest) == manifest_before and result["after"]["exit_code"] == 0
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "run"))
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--plan-sha256")
    args = parser.parse_args()
    h = harness()
    host = args.host.resolve()
    work = args.directory.resolve()
    work.mkdir(parents=True, exist_ok=False)
    if args.action == "plan":
        h.write_json(work / "execution-plan.json", plan(h, host))
        return
    report = {"status": "FAIL", "native_launched": False}
    before = h.hashes()
    try:
        if not args.plan or h.digest(args.plan) != args.plan_sha256:
            raise ValueError("Pinned motion plan required")
        expected = h.read_json(args.plan)
        fresh = plan(h, host)
        for record in (expected, fresh):
            record.pop("prepared_git_head", None)
        if expected != fresh:
            raise ValueError("Motion plan inputs changed")
        if (
            memory_pressure_flag() != 1
            or shutil.disk_usage(work).free < h.POLICY["disk_reserve_bytes"]
        ):
            raise ValueError("Normal pressure1 and512MiB reserve required")
        with h._heavy_lease():
            h.selected_hosts_closed(h.profile_module(), host)
            report["vendor_before"] = h.vendor_signature(host)
            assert report["vendor_before"]["exit_code"] == 0
            if h.PREFS.exists():
                report["preferences_before"] = {
                    "sha256": h.digest(h.PREFS),
                    "mode": stat.S_IMODE(h.PREFS.stat().st_mode),
                }
                shutil.copy2(h.PREFS, work / "private-global-preferences.before.cfg")
            app = next(p for p in host.parents if p.suffix == ".app")
            manifest_before = h.digest(app / "Contents/_CodeSignature/CodeResources")
            report["native_launched"] = True
            gui = run_gui(h, host, work)
            report["gui"] = gui
            report["gui_cache_preservation"] = preserve_gui_cache(
                h, host, work, manifest_before
            )
            if gui["status"] != "PASS":
                raise RuntimeError("Actual GUI API proof failed")
            report["reopen"] = h.run_phase(
                host, "reopen", work, work / "reopen-result.json"
            )
            if report["reopen"]["status"] != "PASS":
                raise RuntimeError("Fresh native reopen failed")
            report["status"] = "PASS"
    except BaseException as exc:
        report.update(error=str(exc), error_type=type(exc).__name__)
    finally:
        report["source_before"] = before
        report["source_after"] = h.hashes()
        report["source_unchanged"] = report["source_after"] == before
        report["vendor_after"] = h.vendor_signature(host)
        if h.PREFS.exists():
            report["preferences_after"] = {
                "sha256": h.digest(h.PREFS),
                "mode": stat.S_IMODE(h.PREFS.stat().st_mode),
            }
        if (
            not report["source_unchanged"]
            or report["vendor_after"]["exit_code"] != 0
            or report.get("preferences_before") != report.get("preferences_after")
        ):
            report["status"] = "FAIL"
        h.write_json(work / "run.json", report)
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
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
