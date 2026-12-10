#!/usr/bin/env python3
"""Generate one bounded native print-kit phase; resume only verified artifacts."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import check_assemblies as harness
from check_structural_beam import _heavy_lease

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.gearbox_printing import SOURCE_SHA, layout  # noqa: E402

HOST = (
    Path.home()
    / "Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
)
KIT = ROOT / "projects/two-stage-gearbox/print-kit-v1"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "phase",
        choices=(
            "init",
            "blank",
            "parts",
            "assembly",
            "interference",
            "contact",
            "all",
            "checkall",
            "candidates",
            "portable",
            "alignment",
        ),
    )
    p.add_argument("run_name")
    p.add_argument("--ids", nargs="*", default=[])
    args = p.parse_args()
    assert Path(args.run_name).name == args.run_name
    work = KIT / "evidence" / args.run_name
    work.mkdir(parents=True, exist_ok=False)
    source = ROOT / "projects/two-stage-gearbox/model/Two-stage-gearbox.FCStd"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_SHA
    plan = layout()
    for folder in ("stl", "3mf", "brep", "checks", "model"):
        (KIT / folder).mkdir(parents=True, exist_ok=True)
    target = KIT / "layout.json"
    raw = json.dumps(plan, indent=2) + "\n"
    if args.phase == "init":
        target.write_text(raw)
        print(
            json.dumps(
                dict(
                    designs=len(plan["designs"]),
                    production=len(plan["instances"]),
                    pieces=sum(d["quantity"] for d in plan["designs"]),
                    first_batch=sum(d["first_batch"] for d in plan["designs"]),
                )
            )
        )
        return 0
    assert target.read_text() == raw, (
        "Regenerate layout explicitly after parameter changes"
    )
    if args.phase == "candidates":
        bounds = json.loads((KIT / "checks/instances.json").read_text())
        inputs = json.loads((KIT / "checks/assembly-inputs.json").read_text())
        assert (
            inputs["layout_sha256"] == hashlib.sha256(target.read_bytes()).hexdigest()
        )
        assert all(
            hashlib.sha256((KIT / "brep" / (name + ".brep")).read_bytes()).hexdigest()
            == value
            for name, value in inputs["brep_sha256"].items()
        )
        assert len(bounds) == len(plan["instances"])
        previous = (
            json.loads((KIT / "checks/interference-pairs.json").read_text())
            if (KIT / "checks/interference-pairs.json").exists()
            else []
        )
        pairs = []
        max_skipped_bound = 0.0
        for index, left in enumerate(bounds):
            for right in bounds[index + 1 :]:
                overlap = [
                    min(left["bounds"][1][axis], right["bounds"][1][axis])
                    - max(left["bounds"][0][axis], right["bounds"][0][axis])
                    for axis in range(3)
                ]
                # A very thin but broad overlap can exceed the volume tolerance.
                # Keep earlier cases and also test every AABB able to exceed it.
                overlap_volume = (
                    (overlap[0] * overlap[1] * overlap[2])
                    if all(d > 0 for d in overlap)
                    else 0.0
                )
                if all(d > 0 for d in overlap) and (
                    min(overlap) > 1e-4 or overlap[0] * overlap[1] * overlap[2] > 1e-3
                ):
                    pairs.append([left["id"], right["id"]])
                else:
                    max_skipped_bound = max(max_skipped_bound, overlap_volume)
        (KIT / "checks/interference-pairs.json").write_text(
            json.dumps(pairs, indent=2) + "\n"
        )
        proof = dict(
            status="PASS",
            kind="conservative AABB broad phase from native assembly bounds",
            candidates=len(pairs),
            added_indices=[i for i, pair in enumerate(pairs) if pair not in previous],
            skipped_pair_volume_upper_bound_mm3=1e-3,
            measured_max_skipped_bbox_volume_mm3=max_skipped_bound,
            total_possible_pairs=len(bounds) * (len(bounds) - 1) // 2,
            source_assembly=inputs,
        )
        assert max_skipped_bound <= 1e-3
        (work / "result.json").write_text(json.dumps(proof, indent=2) + "\n")
        (KIT / "checks/broad-phase-proof.json").write_text(
            json.dumps(proof, indent=2) + "\n"
        )
        print(json.dumps(dict(candidate_pairs=len(pairs))))
        return 0
    if args.phase == "checkall":
        pairs = json.loads((KIT / "checks/interference-pairs.json").read_text())
        start = int(args.ids[0]) if args.ids else 0
        assert start % 40 == 0 and 0 <= start < len(pairs)
        for index in range(start, len(pairs), 40):
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                "interference",
                args.run_name + f"-{index // 40:03d}",
                "--ids",
                *(str(n) for n in range(index, min(index + 40, len(pairs)))),
            ]
            print(json.dumps(dict(pair_start=index, pairs=len(pairs))), flush=True)
            if subprocess.run(cmd, cwd=ROOT, check=False).returncode:
                return 1
        return 0
    if args.phase == "all":
        jobs = []
        for idx in range(4):
            if not (KIT / "brep" / f"blank-G{idx + 1}.brep").is_file():
                jobs.append(("blank", [str(idx)]))
        pending = []
        for d in plan["designs"]:
            checked = KIT / "checks" / (d["id"] + ".json")
            if checked.is_file():
                row = json.loads(checked.read_text())
                assert all(
                    hashlib.sha256((KIT / f["path"]).read_bytes()).hexdigest()
                    == f["sha256"]
                    for f in row["files"].values()
                )
                continue
            if d["kind"] in ("gear_quarter", "small_gear"):
                jobs.append(("parts", [d["id"]]))
            else:
                pending.append(d["id"])
        jobs += [("parts", pending[i : i + 6]) for i in range(0, len(pending), 6)]
        for number, (phase, ids) in enumerate(jobs):
            cmd = [
                sys.executable,
                str(Path(__file__).resolve()),
                phase,
                args.run_name + f"-{number:03d}",
                "--ids",
                *ids,
            ]
            print(
                json.dumps(dict(job=number + 1, of=len(jobs), phase=phase, ids=ids)),
                flush=True,
            )
            if subprocess.run(cmd, cwd=ROOT, check=False).returncode:
                return 1
        return 0
    (work / "request.json").write_text(
        json.dumps(dict(ids=args.ids, kit=str(KIT))) + "\n"
    )
    harness.MACRO = "tests/freecad/gearbox_printing.FCMacro"
    harness.POLICY = {**harness.POLICY, "prelaunch_wait_s": 30}
    with _heavy_lease():
        result = harness.run_phase(HOST, args.phase, work, work / "result.json")
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
        raise RuntimeError("Original assembly changed")
    return result["status"] != "PASS"


if __name__ == "__main__":
    raise SystemExit(main())
