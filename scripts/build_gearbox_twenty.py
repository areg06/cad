#!/usr/bin/env python3
"""Bounded native build of the user-selected half-size twenty-piece kit."""

import argparse
import hashlib
import itertools
import json
import math
import subprocess
import sys
from pathlib import Path

import check_assemblies as harness
from check_structural_beam import _heavy_lease

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.gearbox_twenty import layout  # noqa: E402

KIT = ROOT / "projects/two-stage-gearbox/print-kit-v2-20parts"
HOST = (
    Path.home()
    / "Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
)
SOURCE_SHA = "a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae"


def pair_batches(plan, work):
    """Conservative world boxes from native bed boxes; no mesh approximation."""
    bounds = {}
    for p in plan["parts"]:
        row = json.loads((KIT / "checks" / (p["id"] + ".json")).read_text())
        qx, qy, qz, qw = row["print_pose"]["quaternion"]
        q = (-qx, -qy, -qz)

        def cross(a, b):
            return (
                a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0],
            )

        points = []
        for corner in itertools.product(*[(0, d) for d in row["dimensions_mm"]]):
            v = [a - b for a, b in zip(corner, row["print_pose"]["origin"])]
            c = cross(q, v)
            cc = cross(q, c)
            local = [v[i] + 2 * qw * c[i] + 2 * cc[i] for i in range(3)]
            points.append(
                [
                    p["origin"][i] + sum(p["frame"][j][i] * local[j] for j in range(3))
                    for i in range(3)
                ]
            )
        bounds[p["id"]] = [
            [min(v[i] for v in points) - 1e-5 for i in range(3)],
            [max(v[i] for v in points) + 1e-5 for i in range(3)],
        ]
    skipped = []
    jobs = []
    simple = []
    for n, (a, b) in enumerate(itertools.combinations(plan["parts"], 2)):
        ba, bb = bounds[a["id"]], bounds[b["id"]]
        upper = math.prod(
            max(0, min(ba[1][i], bb[1][i]) - max(ba[0][i], bb[0][i])) for i in range(3)
        )
        if upper <= 0.001:
            skipped.append(
                dict(pair_number=n, parts=[a["id"], b["id"]], volume_bound_mm3=upper)
            )
        elif a["kind"] == "gear" or b["kind"] == "gear":
            jobs.append([str(n)])
        else:
            simple.append(str(n))
    jobs += [simple[i : i + 4] for i in range(0, len(simple), 4)]
    (work / "broad-phase.json").write_text(
        json.dumps(dict(bounds=bounds, skipped=skipped, jobs=jobs), indent=2) + "\n"
    )
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "phase",
        choices=(
            "init",
            "part",
            "all",
            "assembly",
            "validate",
            "contact",
            "portable",
            "step",
            "all-step",
            "all-validate",
            "assembly-step",
            "verify-step",
            "alignment",
        ),
    )
    parser.add_argument("run_name")
    parser.add_argument("--ids", nargs="*", default=[])
    args = parser.parse_args()
    assert Path(args.run_name).name == args.run_name
    work = KIT / "evidence" / args.run_name
    work.mkdir(parents=True, exist_ok=False)
    plan = layout()
    raw = json.dumps(plan, indent=2) + "\n"
    for d in ("stl", "brep", "checks", "model", "STEP-PARTS"):
        (KIT / d).mkdir(parents=True, exist_ok=True)
    assert (
        hashlib.sha256(
            (KIT.parent / "model/Two-stage-gearbox.FCStd").read_bytes()
        ).hexdigest()
        == SOURCE_SHA
    )
    if args.phase == "init":
        (KIT / "layout.json").write_text(raw)
        print(json.dumps(dict(parts=len(plan["parts"]), scale=plan["scale"])))
        return 0
    assert (KIT / "layout.json").read_text() == raw, (
        "Initialize revised parameters explicitly"
    )
    if args.phase == "all-validate":
        jobs = pair_batches(plan, work)
        for n, ids in enumerate(jobs):
            print(json.dumps(dict(job=n + 1, total=len(jobs), pairs=ids)), flush=True)
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                "validate",
                args.run_name + f"-{n:02d}",
                "--ids",
                *ids,
            ]
            if subprocess.run(cmd, cwd=ROOT, check=False).returncode:
                return 1
        return 0
    if args.phase in ("all", "all-step"):
        jobs = []
        simple = []
        for part in plan["parts"]:
            if args.phase == "all-step":
                f = KIT / "checks" / (part["id"] + "-step.json")
                if f.exists():
                    row = json.loads(f.read_text())
                    assert (
                        hashlib.sha256(
                            (KIT / "STEP-PARTS" / (part["id"] + ".step")).read_bytes()
                        ).hexdigest()
                        == row["sha256"]
                    )
                    continue
                jobs.append([part["id"]])
                continue
            f = KIT / "checks" / (part["id"] + ".json")
            if f.exists():
                row = json.loads(f.read_text())
                assert (
                    hashlib.sha256(
                        (KIT / "stl" / (part["id"] + ".stl")).read_bytes()
                    ).hexdigest()
                    == row["stl_sha256"]
                )
                continue
            if part["kind"] == "gear":
                jobs.append([part["id"]])
            else:
                simple.append(part["id"])
        jobs += [simple[i : i + 3] for i in range(0, len(simple), 3)]
        for n, ids in enumerate(jobs):
            print(json.dumps(dict(job=n + 1, total=len(jobs), ids=ids)), flush=True)
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                "step" if args.phase == "all-step" else "part",
                args.run_name + f"-{n:02d}",
                "--ids",
                *ids,
            ]
            if subprocess.run(cmd, cwd=ROOT, check=False).returncode:
                return 1
        return 0
    (work / "request.json").write_text(
        json.dumps(dict(kit=str(KIT), ids=args.ids)) + "\n"
    )
    harness.MACRO = "tests/freecad/gearbox_twenty.FCMacro"
    harness.POLICY = {**harness.POLICY, "prelaunch_wait_s": 30}
    with _heavy_lease():
        result = harness.run_phase(HOST, args.phase, work, work / "result.json")
    assert (
        hashlib.sha256(
            (KIT.parent / "model/Two-stage-gearbox.FCStd").read_bytes()
        ).hexdigest()
        == SOURCE_SHA
    )
    return result["status"] != "PASS"


if __name__ == "__main__":
    raise SystemExit(main())
