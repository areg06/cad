"""SYNTHETIC lifecycle fixture only. Produces no engineering/solver prediction."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from aeroworkbench.domain.jobs import JobSpec


def emit(kind, **data):
    print(
        json.dumps({"type": kind, "synthetic": True, **data}, allow_nan=False),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    job = parser.parse_args().job
    spec = JobSpec.from_dict(json.loads((job / "spec.json").read_text()))
    if any(
        name in sys.modules
        for name in ("FreeCAD", "FreeCADGui", "PySide", "PySide6", "Part")
    ):
        raise SystemExit("SYNTHETIC worker unexpectedly loaded CAD/GUI modules")
    settings = json.loads(spec.settings_json)
    if settings.get("expected_python_prefix") is not None and (
        Path(sys.prefix).resolve() != Path(settings["expected_python_prefix"]).resolve()
    ):
        raise SystemExit("SYNTHETIC interpreter-prefix lifecycle check failed")
    mode = settings.get("mode", "complete")
    duration = float(settings.get("duration_s", 0.05))
    if (
        mode
        not in (
            "complete",
            "crash",
            "partial",
            "zero_no_result",
            "invalid_result",
            "numerical_fail",
            "false_analysis",
            "physical_claim",
            "log_flood",
            "spawn_child",
            "forge_finished",
        )
        or not 0 <= duration <= 60
    ):
        raise SystemExit("Invalid SYNTHETIC lifecycle settings")
    outputs = job / "work"
    outputs.mkdir(exist_ok=True)
    emit("progress", fraction=0, message="SYNTHETIC lifecycle fixture started")
    if mode == "spawn_child":
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        (outputs / "synthetic-child.json").write_text(
            json.dumps({"synthetic": True, "pid": child.pid})
        )
    if mode == "log_flood":
        emit("log", message="SYNTHETIC " + ("x" * 100000))
    if mode == "forge_finished":
        emit("finished", protocol=1, adapter_exit_code=0)
    start = time.monotonic()
    while time.monotonic() - start < duration:
        time.sleep(min(0.025, max(0.001, duration / 4)))
        emit(
            "progress",
            fraction=min(0.95, (time.monotonic() - start) / max(duration, 0.001)),
            message="SYNTHETIC waiting; not a solver iteration",
        )
    if mode in ("partial", "crash"):
        (outputs / "synthetic-partial.txt").write_text(
            "SYNTHETIC incomplete output; never a solver result\n"
        )
        if mode == "crash":
            os._exit(17)
        raise SystemExit(17)
    if mode == "zero_no_result":
        return
    if mode == "invalid_result":
        (outputs / "worker-result.json").write_text("{partial")
        return
    artifact = outputs / "synthetic-output.txt"
    artifact.write_text("SYNTHETIC lifecycle test output. No physics were computed.\n")
    raw = artifact.read_bytes()
    result = {
        "schema_version": 1,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "data_class": "analysis" if mode == "false_analysis" else "synthetic",
        "adapter_id": spec.adapter_id,
        "adapter_version": spec.adapter_version,
        "solver_name": spec.solver_name,
        "solver_version": spec.solver_version,
        "numerical_checks": {
            "status": "failed" if mode == "numerical_fail" else "passed",
            "checks": [
                {
                    "name": "SYNTHETIC fixture self-check",
                    "status": "failed" if mode == "numerical_fail" else "passed",
                }
            ],
        },
        "physical_validation": {
            "status": "validated"
            if mode == "physical_claim"
            else "not_applicable_synthetic",
            "evidence": [],
        },
        "values": [
            {
                "name": "synthetic_counter",
                "value": 1,
                "unit": "1",
                "data_class": "synthetic",
            }
        ],
        "artifacts": [
            {
                "name": artifact.name,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        ],
        "label": "SYNTHETIC — lifecycle only; not engineering analysis",
    }
    temporary = outputs / "worker-result.tmp"
    temporary.write_text(json.dumps(result, allow_nan=False) + "\n")
    os.replace(temporary, outputs / "worker-result.json")
    emit("progress", fraction=1, message="SYNTHETIC lifecycle fixture complete")


if __name__ == "__main__":
    main()
