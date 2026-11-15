"""Run actual Qt assistant acceptance with isolated preferences, not manual CUA."""

import argparse
import importlib.util
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument(
        "--workflows",
        action="store_true",
        help="Prompt18 live create/edit/export/Undo and conflict workflows",
    )
    parser.add_argument(
        "--synthetic-ui",
        action="store_true",
        help="Synthetic events on native Qt; no real model execution",
    )
    args = parser.parse_args()
    if args.synthetic_ui and args.workflows:
        parser.error("Choose either synthetic fixtures or live workflows")
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location(
        "awb_profile", ROOT / "scripts/freecad_ui_profile.py"
    )
    profile = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    cfg = work / "host.user.cfg"
    cfg.write_bytes(
        profile.profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        AWB_SOURCE_ROOT=str(ROOT),
        AWB_WORK_DIR=str(work),
    )
    macro = "assistant_panel.FCMacro"
    if args.synthetic_ui:
        macro = "assistant_ui_fixtures.FCMacro"
    elif args.workflows:
        macro = "assistant_workflows.FCMacro"
    with (work / "host.log").open("wb") as log:
        host = subprocess.Popen(
            [
                str(args.host.resolve()),
                "--user-cfg",
                str(cfg),
                "--system-cfg",
                str(work / "host.system.cfg"),
                str(ROOT / "tests/freecad" / macro),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        print("ASSISTANT_HOST", host.pid, flush=True)
        try:
            exit_code = host.wait(timeout=450)
        except subprocess.TimeoutExpired:
            host.terminate()
            host.wait(timeout=10)
            raise
    report = json.loads((work / "result.json").read_text())
    report["host_exit_code"] = exit_code
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("ASSISTANT_PANEL_ACCEPTANCE", report["status"], flush=True)
    if report["status"] != "PASS" or exit_code != 0:
        raise SystemExit(report.get("error", "Host did not pass"))


if __name__ == "__main__":
    main()
