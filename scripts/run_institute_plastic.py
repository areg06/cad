#!/usr/bin/env python3
"""Run one isolated, unchanged-policy all-plastic native phase."""

import argparse
import json
from pathlib import Path

import check_assemblies as harness
from check_structural_beam import _heavy_lease

ROOT = Path(__file__).resolve().parents[1]
HOST = Path(
    "/Users/aregkhachatryan/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
)
if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "phase",
        choices=[
            "interfaces",
            "create",
            "reopen",
            "export",
            "collisions",
            "diagnose",
            "revise",
        ],
    )
    p.add_argument("run_name")
    p.add_argument("--source", type=Path)
    p.add_argument("--batch", type=int, default=0)
    a = p.parse_args()
    if not a.run_name or Path(a.run_name).name != a.run_name:
        raise ValueError("Single fresh run name required")
    work = ROOT / "projects/private-jet-trainer/all-plastic-v3/evidence" / a.run_name
    work.mkdir(parents=True, exist_ok=False)
    if a.source:
        a.source = a.source.resolve()
    (work / "request.json").write_text(
        json.dumps(
            {
                "phase": a.phase,
                "source": str(a.source) if a.source else None,
                "batch": a.batch,
            }
        )
        + "\n"
    )
    harness.MACRO = "tests/freecad/institute_plastic.FCMacro"
    harness.POLICY = {**harness.POLICY, "prelaunch_wait_s": 30}
    with _heavy_lease():
        result = harness.run_phase(HOST, a.phase, work, work / "result.json")
    print(json.dumps({k: result[k] for k in ("status", "elapsed_s")}))
    raise SystemExit(result["status"] != "PASS")
