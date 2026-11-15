"""Run actual native print preparation and independent real slicer import checks."""

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.slicer import check_print_set  # noqa: E402


def check_artifacts(data):
    directory = Path(data["output_dir"])
    manifest = json.loads((directory / "print-set.json").read_text())
    measurements = json.loads((directory / "measurements.json").read_text())
    assert manifest["parent_revision_id"] == data["parent_revision_id"]
    assert measurements["physical_status"] == "PENDING"
    assert all(row["actual_mm"] is None for row in measurements["measurements"])
    page = (directory / "measurement-sheet.html").read_text()
    assert page.count('class="blank"') == 2 * len(measurements["measurements"])
    assert "Root → tip" in page and data["preparation_id"] in page
    for part in data["parts"]:
        with zipfile.ZipFile(directory / part["filename"]) as package:
            model = next(n for n in package.namelist() if n.endswith(".model"))
            xml = ET.fromstring(package.read(model))
            objects = [e for e in xml.iter() if e.tag.endswith("}object")]
            assert len(objects) == 1 and objects[0].get("name") == part["label"]
    return {
        "preparation_id": data["preparation_id"],
        "three_mf_object_labels_match_files": True,
        "physical_actuals_all_null": True,
        "measurement_rows": len(measurements["measurements"]),
        "html_blank_actual_and_notes_cells": True,
        "html_root_to_tip_order": True,
        "html_visual_review": "UNVERIFIED; structural file checks only",
    }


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
                str(ROOT / "tests/freecad/printing.FCMacro"),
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
        print("PRINT_HOST", host.pid, flush=True)
        try:
            code = host.wait(timeout=180)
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
    if code:
        report["status"] = "FAIL"
    if report["status"] == "PASS":
        try:
            sets = report["sets"] + [report["native_qt_dialog"]["data"]]
            report["published_artifact_checks"] = [check_artifacts(s) for s in sets]
            report["actual_slicer_import"] = check_print_set(
                report["sets"][0]["output_dir"]
            )
        except Exception as exc:
            report.update(status="FAIL", slicer_error=str(exc))
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("PRINT_ACCEPTANCE", report["status"], flush=True)
    if report["status"] != "PASS":
        raise SystemExit(report.get("error", report.get("slicer_error", "Host failed")))


if __name__ == "__main__":
    main()
