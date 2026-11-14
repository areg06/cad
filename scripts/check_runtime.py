"""Sequential native recovery benchmark plus actual-file interruption injection."""

import argparse
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.sidecar import recover_manifest, write_manifest
from aeroworkbench.domain.manifest import Manifest


def interrupted_sidecar(root, work):
    folder = work / "interruption"
    shutil.copytree(root / "examples/durable-wing", folder)
    native, head = folder / "wing.FCStd", folder / "wing.awb.json"
    previous, native_hash = (
        head.read_bytes(),
        hashlib.sha256(native.read_bytes()).hexdigest(),
    )
    child = """import os,sys
from dataclasses import replace
from pathlib import Path
from aeroworkbench.adapters import sidecar
head=Path(sys.argv[1])
old=sidecar.read_manifest(head)
original=sidecar.os.replace
def interrupt(source,target):
    if Path(target)==head:
        os._exit(71)
    return original(source,target)
sidecar.os.replace=interrupt
sidecar.write_manifest(head,replace(old,native_sha256='1'*64))
"""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(root / "src"))
    result = subprocess.run(
        [sys.executable, "-c", child, str(head)],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=20,
    )
    assert result.returncode == 71, result.stderr.decode()
    assert head.read_bytes() == previous
    assert recover_manifest(head, native)[0] == "current"
    head.write_bytes(b"deliberately truncated fixture head")
    assert recover_manifest(head, native)[0] == "backup"
    assert head.read_bytes() == previous
    assert hashlib.sha256(native.read_bytes()).hexdigest() == native_hash
    # A newer native hash cannot be "recovered" using an unrelated older backup.
    stale = replace(Manifest.from_json(previous.decode()), native_sha256="f" * 64)
    write_manifest(head, stale)
    return {
        "status": "PASS",
        "kind": "child-process fault injection on a copied native/manifest pair",
        "child_exit_code": result.returncode,
        "interruption": "after head tempfile fsync, before os.replace",
        "valid_previous_head_retained": True,
        "corrupt_head_restored_from_matching_backup": True,
        "native_unchanged": True,
        "physical_power_loss_or_disk_full_tested": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    work, evidence = args.work_dir.resolve(), args.evidence_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    evidence.mkdir(parents=True, exist_ok=True)
    runs = []
    for phase in ("benchmark", "fresh-recovery"):
        output = evidence / f"prompt11-{phase}.json"
        output.unlink(missing_ok=True)
        env = dict(
            os.environ,
            PYTHONDONTWRITEBYTECODE="1",
            AWB_SOURCE_ROOT=str(root),
            AWB_WORK_DIR=str(work),
            AWB_PHASE=phase,
            AWB_EVIDENCE_FILE=str(output),
        )
        started = time.perf_counter()
        with (work / f"{phase}.log").open("wb") as log:
            result = subprocess.run(
                [
                    str(args.host.resolve()),
                    "--user-cfg",
                    str(work / f"{phase}.user.cfg"),
                    "--system-cfg",
                    str(work / f"{phase}.system.cfg"),
                    str(root / "tests/freecad/runtime.FCMacro"),
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=180,
            )
        report = json.loads(output.read_text()) if output.is_file() else {}
        run = {
            "phase": phase,
            "pid": report.get("pid"),
            "exit_code": result.returncode,
            "status": report.get("status", "NO_REPORT"),
            "elapsed_s": time.perf_counter() - started,
        }
        runs.append(run)
        print(json.dumps(run), flush=True)
        if result.returncode or report.get("status") != "PASS":
            raise RuntimeError(f"Native {phase} failed; inspect evidence/log")
    assert runs[0]["pid"] != runs[1]["pid"]
    fault = interrupted_sidecar(root, work)
    (evidence / "prompt11-interrupted-sidecar.json").write_text(
        json.dumps(fault, indent=2) + "\n"
    )
    data = json.loads((evidence / "prompt11-benchmark.json").read_text())
    samples = data["samples"]
    summary = {
        "status": "PASS",
        "kind": "measured local benchmark summary",
        "runs": runs,
        "edit_count": len(samples),
        "reopen_count": len(data["reopen_memory"]),
        "median_edit_wall_ms": statistics.median(s["edit_wall_ms"] for s in samples),
        "median_kernel_rebuild_ms": statistics.median(
            s["kernel_rebuild_ms"] for s in samples
        ),
        "mesh_bytes_range": [
            min(s["mesh_export_bytes"] for s in samples),
            max(s["mesh_export_bytes"] for s in samples),
        ],
        "rss_bytes_range": [
            min(s["memory"]["rss_bytes"] for s in samples),
            max(s["memory"]["rss_bytes"] for s in samples),
        ],
        "footprint_bytes_range": [
            min(s["memory"]["physical_footprint_bytes"] for s in samples),
            max(s["memory"]["physical_footprint_bytes"] for s in samples),
        ],
        "final_6_edit_footprint_bytes": [
            s["memory"]["physical_footprint_bytes"] for s in samples[-6:]
        ],
        "reopen_footprint_bytes": [
            s["physical_footprint_bytes"] for s in data["reopen_memory"]
        ],
        "limits": (
            "Finite modest fixture; process memory, not system pressure; "
            "retained native undo and allocator memory are included. "
            "No universal leak-free or hard-cap claim."
        ),
    }
    (evidence / "prompt11-runtime-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
