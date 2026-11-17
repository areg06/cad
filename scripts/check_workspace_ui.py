#!/usr/bin/env python3
"""Guarded native GUI regression/preview; UI observation belongs to Terra."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from check_assemblies import (  # noqa: E402
    _heavy_lease,
    prepare_scoped_userbase,
    profile_module,
    selected_hosts_closed,
    vendor_signature,
)

from aeroworkbench.adapters.freecad.dev_install import install_link  # noqa: E402
from aeroworkbench.adapters.simulation_process import (  # noqa: E402
    child_memory,
    memory_pressure_flag,
)

APP = Path.home() / "Applications/FreeCAD-weekly-2026.11.11.app"
MACRO = ROOT / "tests/freecad/workspace_ui.FCMacro"
PREFS = Path.home() / "Library/Preferences/FreeCAD/v27-1/user.cfg"
POLICY = {
    "pressure_required": 1,
    "sampled_rss_stop_bytes": 1024**3,
    "timeout_s": 600,
    "log_stop_bytes": 2 * 1024**2,
    "disk_reserve_bytes": 512 * 1024**2,
    "heavy_jobs": 1,
    "startup_idle_wait_s": 90,
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    paths = [
        p
        for p in (ROOT / "src/aeroworkbench").rglob("*")
        if p.is_file() and p.suffix in (".py", ".qss", ".svg")
    ]
    paths += [
        MACRO,
        Path(__file__),
        ROOT / "scripts/check_assemblies.py",
        ROOT / "scripts/check_structural_beam.py",
        ROOT / "scripts/freecad_ui_profile.py",
        ROOT / "freecad/AeroWorkbench/Init.py",
        ROOT / "freecad/AeroWorkbench/InitGui.py",
        ROOT / "freecad/launch_workspace.FCMacro",
        ROOT / "scripts/open_workspace.py",
        ROOT / "AeroWorkbench.command",
        ROOT / "projects/cfm56-7b/model/CFM56-7B-cutaway.FCStd",
    ]
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(set(paths))}


def plan():
    return {
        "kind": "prospective modern workspace actual native GUI regression",
        "host": str(APP),
        "host_sha256": sha(APP / "Contents/Resources/bin/freecad"),
        "manifest_sha256": sha(APP / "Contents/_CodeSignature/CodeResources"),
        "sources": sources(),
        "policy": POLICY,
        "phases": ["regression", "preview"],
        "manual_observation": "Terra CUA, separately recorded; no mock GUI pass",
        "model_preservation": "Owned copies only; "
        "original native/STEP/preview unchanged",
        "checks": [
            "native workspace activation and 158-component engine navigation",
            "selection, visibility, search, isolate and restore",
            "bounded reference edit, stale rejection, Undo/Redo and branch guard",
            "engine native Save As/reopen and fresh STEP export/reimport",
            "managed wing creation/parameter Apply/Undo and native+manifest saving",
            "palette, optional assistant/terminal layout "
            "and repeated activation cleanup",
            "actual screenshot plus independent Terra visual interaction",
        ],
    }


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def run(args):
    expected = json.loads(args.plan.read_text())
    if sha(args.plan) != args.sha256 or expected != plan():
        raise ValueError("Pinned prospective GUI source/host/criteria changed")
    host = APP / "Contents/Resources/bin/freecadcmd"
    profile = profile_module()
    selected_hosts_closed(profile, host)
    signature = vendor_signature(host)
    if signature["exit_code"]:
        raise ValueError("Restore the recorded single-cache vendor seal before launch")
    if memory_pressure_flag() != 1:
        raise ValueError("Normal memory pressure required before native UI work")
    if shutil.disk_usage(ROOT).free < POLICY["disk_reserve_bytes"]:
        raise ValueError("Insufficient free disk reserve")
    work = args.work.absolute()
    work.mkdir(parents=True, exist_ok=False)
    userdata = work / "user-data"
    (userdata / "v27-1/Mod").mkdir(parents=True)
    install_link(ROOT / "freecad/AeroWorkbench", userdata / "Mod")
    install_link(ROOT / "freecad/AeroWorkbench", userdata / "v27-1/Mod")
    (work / "home").mkdir()
    cfg = work / "gui.user.cfg"
    cfg.write_bytes(
        profile.profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    userbase, hooks = prepare_scoped_userbase(work / "gui-python-userbase")
    env = dict(os.environ)
    env.update(
        {
            "PATH": str(Path.home() / ".local/bin") + ":/usr/bin:/bin:/usr/sbin:/sbin",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUSERBASE": str(userbase),
            "FREECAD_USER_DATA": str(userdata),
            "FREECAD_USER_HOME": str(work / "home"),
            "AWB_SOURCE_ROOT": str(ROOT),
            "AWB_WORK_DIR": str(work),
            "AWB_WORKSPACE_MODE": args.mode,
            "AWB_RUNTIME_DIR": str(work / "runtime"),
            "AWB_TERMINAL_DIRECTORY": str(ROOT / ".deps/terminal-native"),
            "AWB_MCP_PYTHON": str(ROOT / ".venv-mcp/bin/python"),
        }
    )
    arguments = [
        "/usr/bin/open",
        "-W",
        "-n",
        "-a",
        str(APP),
        "--args",
        "--user-cfg",
        str(cfg),
        "--system-cfg",
        str(work / "gui.system.cfg"),
        str(MACRO),
    ]
    write(
        work / "prepared.json",
        {"source": expected, "hooks": hooks, "arguments": arguments},
    )
    monitor = {
        "status": "RUNNING",
        "samples": [],
        "vendor_before": signature,
        "profile_restored": False,
        "source_exact": False,
    }
    owned_pid = None
    started = time.monotonic()
    with _heavy_lease():
        profile.prepare(PREFS, work / "preferences", host)
        try:
            with (work / "launch.log").open("xb") as log:
                process = subprocess.Popen(arguments, env=env, stdout=log, stderr=log)
                print(
                    json.dumps(
                        {
                            "event": "GUI_LAUNCHED",
                            "open_pid": process.pid,
                            "work": str(work),
                        }
                    ),
                    flush=True,
                )
                while process.poll() is None:
                    elapsed = time.monotonic() - started
                    pidfile = work / "host.pid"
                    if pidfile.is_file():
                        owned_pid = int(pidfile.read_text())
                    pressure = memory_pressure_flag()
                    memory = None
                    if owned_pid:
                        try:
                            memory = child_memory(owned_pid)
                        except OSError:
                            pass
                    monitor["samples"].append(
                        {"elapsed_s": elapsed, "pressure": pressure, "memory": memory}
                    )
                    reason = None
                    if elapsed > POLICY["timeout_s"]:
                        reason = "GUI verification timeout"
                    elif pressure == 4 or (
                        pressure != 1
                        and (
                            elapsed > POLICY["startup_idle_wait_s"]
                            or (work / "model-work-started").exists()
                        )
                    ):
                        reason = "Non-normal memory pressure"
                    elif (
                        memory
                        and memory["rss_bytes"] > POLICY["sampled_rss_stop_bytes"]
                    ):
                        reason = "Sampled native memory exceeded plan"
                    elif (work / "launch.log").stat().st_size > POLICY[
                        "log_stop_bytes"
                    ]:
                        reason = "Native log exceeded plan"
                    if reason:
                        monitor["stop_reason"] = reason
                        (work / "request-close").write_text(reason)
                    write(work / "monitor.json", monitor)
                    if reason and elapsed > POLICY["timeout_s"] + 15:
                        raise RuntimeError(
                            "Owned host did not accept normal close request"
                        )
                    time.sleep(0.5)
                monitor["open_returncode"] = process.returncode
            selected_hosts_closed(profile, host)
            monitor["source_exact"] = sources() == expected["sources"]
            monitor["status"] = (
                "CLOSED" if not monitor.get("stop_reason") else "STOPPED"
            )
        finally:
            selected_hosts_closed(profile, host)
            monitor["profile_restored"] = profile.restore(
                PREFS, work / "preferences", host
            )["restored_original_hash_verified"]
            monitor["vendor_after"] = vendor_signature(host)
            write(work / "monitor.json", monitor)
    print(json.dumps({k: v for k, v in monitor.items() if k != "samples"}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--output", required=True, type=Path)
    r = sub.add_parser("run")
    r.add_argument("--plan", required=True, type=Path)
    r.add_argument("--sha256", required=True)
    r.add_argument("--work", required=True, type=Path)
    r.add_argument("--mode", choices=("regression", "preview"), default="regression")
    args = parser.parse_args()
    if args.action == "plan":
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.output.exists():
            raise ValueError("Fresh plan filename required")
        write(args.output, plan())
        print(json.dumps({"plan": str(args.output), "sha256": sha(args.output)}))
    else:
        run(args)


if __name__ == "__main__":
    main()
