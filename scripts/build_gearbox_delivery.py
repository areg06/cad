#!/usr/bin/env python3
"""Package accepted local review artifacts; keep blocked outputs explicit."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "projects/two-stage-gearbox"
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.export_validation import step_length_unit  # noqa: E402


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    model = PROJECT / "model/Two-stage-gearbox.FCStd"
    digest = sha(model)
    static = json.loads((PROJECT / "evidence/native20/result.json").read_text())
    assert static["status"] == "PASS" and static["model_sha256"] == digest
    contacts = []
    for path in sorted(
        (PROJECT / "evidence/native21").glob("stage*-pose*/result.json")
    ):
        row = json.loads(path.read_text())
        assert row["status"] == "PASS" and row["model_sha256"] == digest
        contacts.append({**row["contact"], "motion_degrees": row["motion_degrees"]})
    assert len(contacts) == 12
    step = PROJECT / "model/Two-stage-gearbox.step"
    step_check = json.loads((PROJECT / "evidence/native35/result.json").read_text())
    portable = json.loads((PROJECT / "evidence/native34/result.json").read_text())
    assert step_check["status"] == portable["status"] == "PASS"
    assert step_check["model_sha256"] == portable["model_sha256"] == digest
    assert (
        step_check["step_sha256"] == sha(step)
        and step_length_unit(step.read_bytes()) == "mm"
    )
    for folder, phase in (("native35", "step"), ("native34", "portable")):
        monitor = json.loads(
            (PROJECT / "evidence" / folder / (phase + "-monitor.json")).read_text()
        )
        assert monitor["status"] == "PASS" and monitor["owned_process_and_group_absent"]
    checks = {
        "overall_status": (
            "PASS digital CAD deliverables; preliminary lecturer review design"
        ),
        "model_sha256": digest,
        "physical_components": 17,
        "actual_native_runtime": static["host"],
        "static_geometry": static["checks"],
        "actual_native_gear_contact": contacts,
        "analytic_tests": 3,
        "scoped_ruff": "PASS",
        "standalone_source_edit_recompute": portable,
        "step": {
            **step_check["step_roundtrip"],
            "sha256": sha(step),
            "file_unit": "mm",
        },
        "native_GUI": {
            "cached_part_overview_and_animation": (
                "PASS actual Terra/native preview: evidence/gui-modern01"
            ),
            "full_parametric_graph_GUI_edit": "NOT RUN",
        },
        "review_images": "Native CAD tessellation, orthographic depth-buffer rendering",
        "physical_qualification": "PENDING",
    }
    (PROJECT / "CHECKS.json").write_text(json.dumps(checks, indent=2) + "\n")
    files = [
        model,
        step,
        PROJECT / "Open-Gearbox.FCMacro",
        PROJECT / "README.md",
        PROJECT / "ASSUMPTIONS.txt",
        PROJECT / "DELIVERY_STATUS.txt",
        PROJECT / "CHECKS.json",
        PROJECT / "parameters.json",
        PROJECT / "reference/eskiz_review.png",
    ]
    files += sorted((PROJECT / "python").rglob("*.py"))
    files += [
        PROJECT / "views" / name
        for name in (
            "01-front-orthographic.png",
            "02-isometric-cutaway.png",
            "03-exploded-assembly.png",
        )
    ]
    sums = PROJECT / "SHA256SUMS.txt"
    sums.write_text("".join(f"{sha(p)}  {p.relative_to(PROJECT)}\n" for p in files))
    files.append(sums)
    archive = PROJECT / "Two-stage-gearbox-ENGINEERING-REVIEW.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as output:
        for path in files:
            output.write(path, "Two-stage-gearbox/" + str(path.relative_to(PROJECT)))
    with ZipFile(archive) as output:
        assert output.testzip() is None and len(output.namelist()) == len(files)
        for path in files:
            assert (
                output.read("Two-stage-gearbox/" + str(path.relative_to(PROJECT)))
                == path.read_bytes()
            )
    receipt = {
        "archive_integrity": "PASS",
        "delivery_acceptance": (
            "PASS digital files; preliminary design, physical qualification pending"
        ),
        "archive": archive.name,
        "files": len(files),
        "sha256": sha(archive),
    }
    (PROJECT / "evidence/delivery.json").write_text(
        json.dumps(receipt, indent=2) + "\n"
    )
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
