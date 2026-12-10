#!/usr/bin/env python3
"""Run the kit in the established monitored, private-profile FreeCAD console."""

import argparse
import json
from pathlib import Path

import check_assemblies as harness

ROOT = Path(__file__).resolve().parents[1]
HOST = Path(
    "/Users/aregkhachatryan/Applications/FreeCAD-weekly-2026.11.11.app/"
    "Contents/Resources/bin/freecadcmd"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_name", help="New evidence directory name")
    parser.add_argument("--reopen", action="store_true")
    args = parser.parse_args()
    if not args.run_name or Path(args.run_name).name != args.run_name:
        raise ValueError("Use a new single directory name, without path traversal")
    work = ROOT / "projects/private-jet-trainer/evidence" / args.run_name
    work.mkdir(parents=True, exist_ok=False)
    harness.MACRO = "tests/freecad/private_jet_kit.FCMacro"
    result = harness.run_phase(
        HOST, "reopen" if args.reopen else "create", work, work / "result.json"
    )
    print(json.dumps({k: result[k] for k in ("status", "elapsed_s")}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
