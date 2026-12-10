#!/usr/bin/env python3
"""Run one sequential gearbox phase under the existing native resource policy."""

import argparse
import json
from pathlib import Path

import check_assemblies as harness
from check_structural_beam import _heavy_lease

ROOT = Path(__file__).resolve().parents[1]
HOST = (
    Path.home()
    / "Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "phase",
        choices=(
            "create",
            "validate",
            "export",
            "contact",
            "diagnose",
            "sections",
            "step",
            "portable",
        ),
    )
    parser.add_argument("run_name")
    parser.add_argument("--stage", type=int, choices=(1, 2), default=1)
    parser.add_argument("--angle", type=float, default=0)
    parser.add_argument("--series", action="store_true")
    args = parser.parse_args()
    if not args.run_name or Path(args.run_name).name != args.run_name:
        raise ValueError("A fresh single evidence directory name is required")
    work = ROOT / "projects/two-stage-gearbox/evidence" / args.run_name
    work.mkdir(parents=True, exist_ok=False)
    (work / "request.json").write_text(
        json.dumps({"stage": args.stage, "angle": args.angle}) + "\n"
    )
    harness.MACRO = "tests/freecad/gearbox.FCMacro"
    harness.POLICY = {**harness.POLICY, "prelaunch_wait_s": 30}
    with _heavy_lease():
        if args.series:
            if args.phase != "contact":
                raise ValueError("Series is only for contact validation")
            results = []
            for stage in (1, 2):
                for index, angle in enumerate((0, 1.25, 3.5, 7.0, 90.0, 360.0)):
                    case = work / f"stage{stage}-pose{index}"
                    case.mkdir()
                    (case / "request.json").write_text(
                        json.dumps({"stage": stage, "angle": angle}) + "\n"
                    )
                    result = harness.run_phase(
                        HOST, args.phase, case, case / "result.json"
                    )
                    results.append(
                        {"stage": stage, "angle": angle, "status": result["status"]}
                    )
                    if result["status"] != "PASS":
                        (work / "series.json").write_text(
                            json.dumps(results, indent=2) + "\n"
                        )
                        return 1
            (work / "series.json").write_text(json.dumps(results, indent=2) + "\n")
            print(json.dumps(results))
            return 0
        result = harness.run_phase(HOST, args.phase, work, work / "result.json")
        print(json.dumps({k: result[k] for k in ("status", "elapsed_s")}))
        return result["status"] != "PASS"


if __name__ == "__main__":
    raise SystemExit(main())
