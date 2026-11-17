#!/usr/bin/env python3
"""Open the modern workspace with a persistent, dedicated local profile."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from check_assemblies import prepare_scoped_userbase  # noqa: E402
from freecad_ui_profile import profile_bytes  # noqa: E402

from aeroworkbench.adapters.freecad.dev_install import install_link  # noqa: E402
from aeroworkbench.adapters.simulation_process import memory_pressure_flag  # noqa: E402

APP = Path.home() / "Applications/FreeCAD-weekly-2026.11.11.app"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "model",
        nargs="?",
        type=Path,
        default=ROOT / "projects/cfm56-7b/model/CFM56-7B-cutaway.FCStd",
    )
    args = parser.parse_args()
    if not APP.is_dir():
        raise ValueError("The verified FreeCAD weekly2026.11.11 host is required")
    commands = subprocess.check_output(
        ["/bin/ps", "-axo", "command="], text=True
    ).splitlines()
    executables = [
        str(APP / "Contents/Resources/bin/freecad"),
        str(APP / "Contents/MacOS/FreeCAD"),
    ]
    if any(c == p or c.startswith(p + " ") for c in commands for p in executables):
        subprocess.run(["/usr/bin/open", "-a", str(APP)], check=True)
        print("FreeCAD is already open; switch to AeroWorkbench in its workbench menu.")
        return
    if memory_pressure_flag() != 1:
        raise ValueError("Close unused applications before opening the CAD workspace")
    profile = ROOT / ".aeroworkbench/workspace"
    profile.mkdir(parents=True, exist_ok=True)
    data = profile / "user-data"
    data.mkdir(exist_ok=True)
    install_link(ROOT / "freecad/AeroWorkbench", data / "Mod")
    (profile / "home").mkdir(exist_ok=True)
    cfg = profile / "user.cfg"
    if not cfg.exists():
        cfg.write_bytes(
            profile_bytes(b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>')
        )
    userbase = profile / "python-userbase"
    if not userbase.exists():
        prepare_scoped_userbase(userbase)
    env = dict(os.environ)
    env.update(
        {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUSERBASE": str(userbase),
            "FREECAD_USER_DATA": str(data),
            "FREECAD_USER_HOME": str(profile / "home"),
            "AWB_SOURCE_ROOT": str(ROOT),
            "AWB_WORKSPACE_PROFILE": str(profile),
            "AWB_OPEN_MODEL": str(args.model.expanduser().resolve()),
            "AWB_TERMINAL_DIRECTORY": str(ROOT / ".deps/terminal-native"),
            "AWB_MCP_PYTHON": str(ROOT / ".venv-mcp/bin/python"),
            "PATH": str(Path.home() / ".local/bin") + ":/usr/bin:/bin:/usr/sbin:/sbin",
        }
    )
    subprocess.run(
        [
            "/usr/bin/open",
            "-n",
            "-a",
            str(APP),
            "--args",
            "--user-cfg",
            str(cfg),
            "--system-cfg",
            str(profile / "system.cfg"),
            str(ROOT / "freecad/launch_workspace.FCMacro"),
        ],
        env=env,
        check=True,
    )
    print("AeroWorkbench opened. Projects are saved only through your Save action.")


if __name__ == "__main__":
    main()
