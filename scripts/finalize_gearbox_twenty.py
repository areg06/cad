#!/usr/bin/env python3
"""Package the twenty physical parts; keep review records outside part folders."""

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "projects/two-stage-gearbox/print-kit-v2-20parts"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source():
    for name in (
        "aeroworkbench",
        "aeroworkbench/domain",
        "aeroworkbench/adapters",
        "aeroworkbench/adapters/freecad",
    ):
        d = KIT / "python" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "__init__.py").write_text(
            '"""Standalone half-size gearbox CAD sources."""\n'
        )
    for name in (
        "domain/gearbox.py",
        "domain/gearbox_twenty.py",
        "adapters/freecad/gearbox.py",
        "adapters/freecad/gearbox_twenty.py",
    ):
        shutil.copy2(
            ROOT / "src/aeroworkbench" / name, KIT / "python/aeroworkbench" / name
        )
    (
        KIT / "Open-Half-Size-Gearbox.FCMacro"
    ).write_text('''"""Open the editable half-size assembly in FreeCAD."""
import sys
from pathlib import Path
import FreeCAD as App
import FreeCADGui as Gui
kit = Path(__file__).resolve().parent
sys.path.insert(0, str(kit / "python"))
from aeroworkbench.adapters.freecad import gearbox_twenty
model = kit / "model/Half-size-20-part-gearbox.FCStd"
doc = App.openDocument(str(model))
for obj in doc.Objects:
    if hasattr(obj, "ViewObject"):
        obj.ViewObject.Visibility = False
colors = {"shaft": (.34,.52,.72), "gear": (.83,.65,.28),
          "bush": (.42,.67,.46), "carrier": (.65,.46,.68)}
import json
for obj in doc.GearboxAssembly.PhysicalParts:
    obj.ViewObject.Visibility = True
    kind = json.loads(obj.Source.ParametersJSON)["kind"]
    obj.ViewObject.ShapeColor = colors.get(kind,(.68,.73,.77))
    obj.ViewObject.LineColor = (.16,.20,.24)
    obj.ViewObject.DisplayMode = "Flat Lines"
doc.GearboxAssembly.ViewObject.Visibility = True
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
''')


def package():
    plan = json.loads((KIT / "layout.json").read_text())
    names = [p["id"] for p in plan["parts"]]
    assert len(names) == 20
    broad = json.loads((KIT / "evidence/fit01/broad-phase.json").read_text())
    covered = {r["pair_number"]: r for r in broad["skipped"]}
    assert all(r["volume_bound_mm3"] <= 0.001 for r in covered.values())
    native_rows = []
    for i in range(len(broad["jobs"])):
        report = json.loads((KIT / f"evidence/fit01-{i:02d}/result.json").read_text())
        assert report["status"] == "PASS"
        assert report["layout_sha256"] == sha(KIT / "layout.json")
        for name, digest in report["brep_sha256"].items():
            assert sha(KIT / "brep" / (name + ".brep")) == digest
        for row in report["rows"]:
            assert row["pair_number"] not in covered
            assert row.get("common_mm3", row.get("volume_bound_mm3", 0)) <= 0.001
            covered[row["pair_number"]] = row
            native_rows.append(row)
    assert set(covered) == set(range(190))
    acceptance = dict(
        status="PASS",
        physical_pieces=20,
        static_pairs=190,
        native_candidates=len(native_rows),
        max_common_mm3=max(r.get("common_mm3", 0) for r in native_rows),
        max_broad_phase_bound_mm3=max(r["volume_bound_mm3"] for r in broad["skipped"]),
        layout_sha256=sha(KIT / "layout.json"),
        model_sha256=sha(KIT / "model/Half-size-20-part-gearbox.FCStd"),
        physical_fit_strength_and_wear="NOT TESTED",
    )
    for name in (
        "assembly02",
        "alignment01",
        "portable01",
        "contact01",
        "exportcheck02",
    ):
        report = json.loads((KIT / "evidence" / name / "result.json").read_text())
        assert report["status"] == "PASS"
        acceptance[name] = dict(
            report_sha256=sha(KIT / "evidence" / name / "result.json")
        )
    assert (
        json.loads((KIT / "evidence/assembly02/result.json").read_text())[
            "model_sha256"
        ]
        == acceptance["model_sha256"]
    )
    assert json.loads((KIT / "evidence/exportcheck02/result.json").read_text())[
        "sha256"
    ] == sha(KIT / "model/Half-size-20-part-gearbox.step")
    (KIT / "VALIDATION.json").write_text(json.dumps(acceptance, indent=2) + "\n")
    records = []
    for name in names:
        check = json.loads((KIT / "checks" / (name + ".json")).read_text())
        step = json.loads((KIT / "checks" / (name + "-step.json")).read_text())
        assert sha(KIT / "stl" / (name + ".stl")) == check["stl_sha256"]
        assert sha(KIT / "brep" / (name + ".brep")) == check["brep_sha256"]
        assert sha(KIT / "STEP-PARTS" / (name + ".step")) == step["sha256"]
        records.append(dict(id=name, stl=check["stl_sha256"], step=step["sha256"]))
    for fmt, directory in (("stl", "PRINT-20-PARTS"), ("step", "STEP-PARTS")):
        folder = KIT / directory
        folder.mkdir(exist_ok=True)
        if fmt == "stl":
            for name in names:
                shutil.copy2(KIT / "stl" / (name + ".stl"), folder / (name + ".stl"))
        assert sorted(p.name for p in folder.iterdir()) == sorted(
            name + "." + fmt for name in names
        )
        archive = KIT / (directory + ".zip")
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(folder.iterdir()):
                z.write(path, path.name)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None and len(z.namelist()) == 20
            assert all(
                hashlib.sha256(z.read(n)).hexdigest() == sha(folder / n)
                for n in z.namelist()
            )
    (KIT / "evidence/part-delivery.json").write_text(
        json.dumps(
            dict(
                parts=20,
                scale=0.5,
                records=records,
                original_engineering_model_unchanged=sha(
                    KIT.parent / "model/Two-stage-gearbox.FCStd"
                )
                == "a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae",
            ),
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(dict(step_parts=20, stl_parts=20, directory=str(KIT))))


if __name__ == "__main__":
    source()
    if "--source-only" not in sys.argv:
        package()
