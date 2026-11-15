"""Real format acceptance, followed by host-free parsing of the published files."""

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.export_validation import (  # noqa: E402
    check_mesh,
    parse_mesh,
    step_length_unit,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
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
    with (work / "host.log").open("wb") as log:
        host = subprocess.Popen(
            [
                str(args.host.resolve()),
                "--user-cfg",
                str(cfg),
                "--system-cfg",
                str(work / "host.system.cfg"),
                str(ROOT / "tests/freecad/exporting.FCMacro"),
            ],
            env=dict(
                os.environ,
                PYTHONDONTWRITEBYTECODE="1",
                AWB_SOURCE_ROOT=str(ROOT),
                AWB_WORK_DIR=str(work),
            ),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        print("EXPORT_HOST", host.pid, flush=True)
        try:
            code = host.wait(timeout=150)
        except subprocess.TimeoutExpired:
            host.terminate()
            code = host.wait(timeout=10)
    path = work / "result.json"
    report = (
        json.loads(path.read_text())
        if path.exists()
        else {"status": "FAIL", "error": "No host result"}
    )
    report["host_exit_code"] = code
    if code != 0:
        report["status"] = "FAIL"
    if report["status"] == "PASS" and code == 0:
        try:
            current = {
                entry["data"]["path"]: entry["data"] for entry in report["exports"]
            }
            current[report["confirmed_overwrite"]["path"]] = report[
                "confirmed_overwrite"
            ]
            checks = []
            for name, data in current.items():
                raw = Path(name).read_bytes()
                assert len(raw) == data["bytes"]
                assert hashlib.sha256(raw).hexdigest() == data["sha256"]
                metadata = json.loads(Path(data["metadata_path"]).read_text())
                assert metadata["sha256"] == data["sha256"]
                assert metadata["geometry_revision_id"] == data["geometry_revision_id"]
                check = {"path": name, "hash_and_metadata_match": True}
                if data["format"] == "step":
                    check["declared_step_unit"] = step_length_unit(raw)
                    assert check["declared_step_unit"] == data["file_units"]
                else:
                    mesh = check_mesh(parse_mesh(raw, data["format"]))
                    assert mesh.passed
                    check["independent_parse"] = asdict(mesh)
                checks.append(check)
            report["external_host_free_checks"] = checks
        except Exception as exc:
            report["status"] = "FAIL"
            report["external_error"] = str(exc)
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("VERIFIED_EXPORT_ACCEPTANCE", report["status"], flush=True)
    if report["status"] != "PASS" or code != 0:
        raise SystemExit(
            report.get("error", report.get("external_error", "Host failed"))
        )


if __name__ == "__main__":
    main()
