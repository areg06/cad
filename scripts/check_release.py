"""Independently verify the UI-created first-release workflow and native stress."""

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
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
from aeroworkbench.domain.model import WingParameters  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--manual-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    manual = args.manual_dir.resolve()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    source = json.loads((manual / "ui-result.json").read_text())
    assert source["status"] == "CAPTURED" and not source.get("capture_error")
    assert (
        source["startup_document_count"] == 0
        and source["native_about_to_quit_observed"]
    )
    assert not source["documents_now"] and len(source["completed_turns"]) == 1
    assert source["completed_turns"][0]["outcome"] == "completed"
    assert source["terminal"]["status"] == "Session ended"
    assert all(
        subprocess.run(["ps", "-p", str(item["pid"])], capture_output=True).returncode
        != 0
        for item in source["owned_descendants_seen"]
    )
    assert (
        subprocess.run(["ps", "-p", str(source["pid"])], capture_output=True).returncode
        != 0
    )
    commands = source["commands"]
    assert all(item["result"]["status"] == "ok" for item in commands)
    assert [item["request"] for item in commands[:4]] == [
        "ApplyEdits",
        "ApplyEdits",
        "SaveProject",
        "OpenProject",
    ]
    exports = [
        item["result"]["data"] for item in commands if item["request"] == "ExportPart"
    ]
    assert {item["format"] for item in exports} == {"step", "stl", "3mf"}
    native = manual / "generated-project/release.FCStd"
    manifest_path = native.with_suffix(".awb.json")
    manifest = json.loads(manifest_path.read_text())
    native_hash = hashlib.sha256(native.read_bytes()).hexdigest()
    assert manifest["native_sha256"] == native_hash
    project = manifest["project"]
    revision = project["geometry"]["id"]
    component = project["geometry"]["components"][0]
    assert (
        project["geometry"]["number"] == 3
        and component["parameters"]["total_span_mm"] == 1100
    )
    assert component["parameters"] == asdict(WingParameters(total_span_mm=1100))
    measurements = []
    for export in exports:
        path = Path(export["path"])
        raw = path.read_bytes()
        assert path.parent == native.parent / "exports"
        assert (
            hashlib.sha256(raw).hexdigest() == export["sha256"]
            and len(raw) == export["bytes"]
        )
        receipt = json.loads(Path(export["metadata_path"]).read_text())
        assert (
            receipt["geometry_revision_id"]
            == revision
            == export["geometry_revision_id"]
        )
        if export["format"] == "step":
            assert step_length_unit(raw) == "mm"
        else:
            checked = check_mesh(parse_mesh(raw, export["format"]))
            assert checked.passed
            assert abs(checked.dimensions_mm[1] - 1100) < 0.2
            measurements.append({"format": export["format"], **asdict(checked)})
    prepared = source["print_set"]["data"]
    assert prepared["parent_revision_id"] == revision
    assert (
        prepared["digital_status"] == "PASS_DEMONSTRATION"
        and prepared["physical_fit_status"] == "PENDING"
    )
    directory = Path(prepared["output_dir"])
    fit = json.loads((directory / "measurements.json").read_text())
    assert fit["physical_status"] == "PENDING" and all(
        row["actual_mm"] is None for row in fit["measurements"]
    )
    slicer = json.loads((directory / "slicer-check.json").read_text())
    assert slicer["status"] == "PASS" and len(slicer["parts"]) == 4
    render = source["render"]["data"]
    scene = source["render_scene"]["data"]
    assert (
        render["status"] == "PASS"
        and render["geometry_revision_id"] == revision == scene["geometry_revision_id"]
    )
    assert (
        scene["source_unchanged"]
        and render["device"] == "CPU"
        and render["threads"] == 1
    )
    assert (
        hashlib.sha256(Path(render["image_path"]).read_bytes()).hexdigest()
        == render["png_sha256"]
    )
    copy = work / "project"
    copy.mkdir()
    shutil.copy2(native, copy / native.name)
    shutil.copy2(manifest_path, copy / manifest_path.name)
    spec = importlib.util.spec_from_file_location(
        "profile", ROOT / "scripts/freecad_ui_profile.py"
    )
    profile = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    cfg = work / "host.user.cfg"
    cfg.write_bytes(
        profile.profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    step = next(item["path"] for item in exports if item["format"] == "step")
    with (work / "host.log").open("wb") as log:
        host = subprocess.Popen(
            [
                str(args.host),
                "--user-cfg",
                str(cfg),
                "--system-cfg",
                str(work / "host.system.cfg"),
                str(ROOT / "tests/freecad/release_stress.FCMacro"),
            ],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=dict(
                os.environ,
                PYTHONDONTWRITEBYTECODE="1",
                AWB_SOURCE_ROOT=str(ROOT),
                AWB_WORK_DIR=str(work),
                AWB_STEP_FILE=step,
            ),
        )
        print("RELEASE_STRESS_HOST", host.pid, flush=True)
        try:
            code = host.wait(timeout=150)
        except subprocess.TimeoutExpired:
            host.terminate()
            code = host.wait(timeout=10)
    stress = (
        json.loads((work / "result.json").read_text())
        if (work / "result.json").exists()
        else {"status": "FAIL", "error": "No native stress result"}
    )
    assert hashlib.sha256(native.read_bytes()).hexdigest() == native_hash
    report = {
        "status": "PASS" if stress["status"] == "PASS" and code == 0 else "FAIL",
        "kind": "actual UI workflow, independent files and repeated native edits",
        "manual_source": str(manual),
        "source_native_sha256": native_hash,
        "project_id": project["id"],
        "geometry_revision_id": revision,
        "final_span_mm": 1100,
        "saved_native_manifest_hash_match": True,
        "exports": exports,
        "independent_mesh_checks": measurements,
        "physical_measurements": "PENDING; all actuals null",
        "slicer": slicer,
        "render": render,
        "original_ui_project_file_unchanged": True,
        "owned_children_exited": source["owned_descendants_seen"],
        "stress_host_exit_code": code,
        "stress": stress,
        "audit_observer_note": (
            "Initial timer attachment missing; phase1/terminal UI observed by Terra, "
            "native calls retained; recorder attached before print/render. "
            "Startup snapshot was captured at launch."
        ),
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("RELEASE_INDEPENDENT_ACCEPTANCE", report["status"], flush=True)
    if report["status"] != "PASS":
        raise SystemExit(stress.get("error", "Native host failed"))


if __name__ == "__main__":
    main()
