#!/usr/bin/env python3
"""One bounded native reconstruction using the existing resource monitor."""

import argparse
import json
from pathlib import Path

import check_assemblies as harness

ROOT = Path(__file__).resolve().parents[1]
HOST = Path(
    "/Users/aregkhachatryan/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_name")
    parser.add_argument("--reopen", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if not args.run_name or Path(args.run_name).name != args.run_name:
        raise ValueError("New single evidence directory name required")
    work = (
        ROOT
        / "projects/private-jet-trainer/axial-institute-v2/evidence"
        / args.run_name
    )
    work.mkdir(parents=True, exist_ok=False)
    if args.reopen and args.preview:
        raise ValueError("Choose one native phase")
    if args.reopen or args.preview:
        if args.source is None or not args.source.is_file():
            raise ValueError("Accepted source file required for fresh reopening")
        import hashlib

        baseline = {
            "path": str(args.source.resolve()),
            "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
        }
        (work / "baseline-model.json").write_text(json.dumps(baseline) + "\n")
    harness.MACRO = "tests/freecad/institute_axial.FCMacro"
    phase = "reopen" if args.reopen else "preview" if args.preview else "create"
    result = harness.run_phase(HOST, phase, work, work / "result.json")
    print(json.dumps({k: result[k] for k in ("status", "elapsed_s")}))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
