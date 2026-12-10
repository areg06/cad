#!/usr/bin/env python3
"""Collect only completed actual native receipts into a pinned local acceptance."""

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "projects/private-jet-trainer/all-plastic-v3"
E = PROJECT / "evidence"
SOURCE = E / "native-10"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_text())


def collect():
    native = load(SOURCE / "result.json")
    assert native["status"] == "PASS"
    source = SOURCE / "All-Plastic-accepted-assembly.FCStd"
    digest = sha(source)
    assert digest == native["native_sha256"]
    samples = []
    runs = []

    def run(folder, phase):
        receipt = load(folder / "result.json")
        monitor = load(folder / f"{phase}-monitor.json")
        assert receipt["status"] == "PASS" and monitor["status"] == "PASS"
        assert (
            monitor["owned_process_and_group_absent"]
            and receipt["pid"] == monitor["pid"]
        )
        assert (
            monitor["policy"]["sampled_memory_stop_bytes"] == 1024**3
            and monitor["policy"]["native_timeout_s"] == 120
            and monitor["policy"]["pressure_required"] == 1
        )
        assert all(s["pressure"] == 1 for s in monitor["samples"])
        samples.extend(monitor["samples"])
        runs.append(
            {"phase": phase, "folder": folder.name, "elapsed_s": monitor["elapsed_s"]}
        )
        return receipt

    run(SOURCE, "revise")
    reopened = run(E / "v10-reopen-00", "reopen")
    assert reopened["source_sha256"] == digest and reopened["parts"] == 780
    names = []
    for batch in range(6):
        receipt = run(E / f"v10-export-{batch:02d}", "export")
        assert receipt["source_sha256"] == digest
        names.extend(p["name"] for p in receipt["parts"])
    assert len(names) == len(set(names)) == 138
    exact = 0
    inherited = 0
    bounds = None
    for batch in range(32):
        receipt = run(E / f"v10-collisions-{batch:02d}", "collisions")
        assert receipt["source_sha256"] == digest
        assert receipt["batch"] == batch and not receipt["collisions"]
        exact += receipt["exact_common_checks"]
        inherited += receipt["inherited_unchanged_blade_repeat_pairs"]
        bounds = receipt.get("assembled_bounds_mm", bounds)
    result = {
        "status": "PASS",
        "kind": (
            "actual native geometry/reopen/mesh/static-collision acceptance; "
            "physical fit separate"
        ),
        "source_sha256": digest,
        "parts": 780,
        "print_definitions": 138,
        "mesh_designs": 138,
        "static_collision_batches": 32,
        "exact_common_checks": exact,
        "inherited_unchanged_blade_repeat_pairs": inherited,
        "groups": reopened["groups"],
        "assembled_bounds_mm": bounds,
        "assembled_dimensions_mm": [b - a for a, b in zip(*bounds)],
        "maximum_sampled_rss_bytes": max(s["rss_bytes"] for s in samples),
        "maximum_sampled_footprint_bytes": max(s["footprint_bytes"] for s in samples),
        "resource_policy": (
            "one worker,actual normal1,120s and1GiB sampled-memory stops unchanged"
        ),
        "metal_hardware_required": 0,
        "physical_fit": "PENDING",
        "general_mesh_self_intersection": "UNRUN",
        "continuous_motion_collision_sweep": "UNRUN",
        "runs": runs,
    }
    out = PROJECT / "model"
    out.mkdir(exist_ok=True)
    for name in ("All-Plastic-accepted-assembly.FCStd", "All-Plastic-parts.FCStd"):
        target = out / name
        if target.exists():
            assert sha(target) == sha(SOURCE / name)
        else:
            shutil.copy2(SOURCE / name, target)
    (E / "digital-acceptance.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in collect().items() if k != "runs"}))
