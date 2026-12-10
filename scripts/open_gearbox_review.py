#!/usr/bin/env python3
"""Open a dedicated registered FreeCAD GUI with the safe isolated UI profile."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from check_assemblies import prepare_scoped_userbase
from freecad_ui_profile import profile_bytes

from aeroworkbench.adapters.simulation_process import memory_pressure_flag

ROOT = Path(__file__).resolve().parents[1]
APP = Path.home() / "Applications/FreeCAD-weekly-2026.11.11.app"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open-only", action="store_true")
    parser.add_argument("--run-name", default="gui01")
    args = parser.parse_args()
    if not args.run_name or Path(args.run_name).name != args.run_name:
        raise ValueError("Fresh single evidence directory name required")
    if memory_pressure_flag() != 1:
        raise ValueError("Normal memory pressure required for native GUI review")
    commands = subprocess.check_output(
        ["/bin/ps", "-axo", "command="], text=True
    ).splitlines()
    paths = [
        str(APP / "Contents/Resources/bin/freecad"),
        str(APP / "Contents/MacOS/FreeCAD"),
    ]
    if any(c == p or c.startswith(p + " ") for c in commands for p in paths):
        raise ValueError("A FreeCAD host is already running; preserve its documents")
    work = ROOT / "projects/two-stage-gearbox/evidence" / args.run_name
    work.mkdir(parents=True, exist_ok=False)
    cfg = work / "user.cfg"
    cfg.write_bytes(
        profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        ).replace(b"AeroWorkbench", b"PartWorkbench")
    )
    userbase, _ = prepare_scoped_userbase(work / "python-userbase")
    cmd = [
        "/usr/bin/open",
        "-n",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        f"PYTHONUSERBASE={userbase}",
        "--env",
        f"AWB_SOURCE_ROOT={ROOT}",
        "--env",
        f"GEARBOX_GUI_WORK={work}",
        "-a",
        str(APP),
        "--args",
        "--user-cfg",
        str(cfg),
        "--system-cfg",
        str(work / "system.cfg"),
        str(
            ROOT
            / "projects/two-stage-gearbox"
            / ("Open-Only.FCMacro" if args.open_only else "Review-Views.FCMacro")
        ),
    ]
    (work / "launch.json").write_text(json.dumps({"command": cmd}, indent=2) + "\n")
    subprocess.run(cmd, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=True)


if __name__ == "__main__":
    main()
