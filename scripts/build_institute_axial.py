#!/usr/bin/env python3
"""Reconstruct a separate-part axial teaching revision from pinned native parts."""

# ruff: noqa: E402
import fcntl
import hashlib
import json
import math
import os
import sys
import time
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.institute_axial import EXCLUDED_PARTS, teaching_definition

SOURCE = ROOT / "projects/cfm56-5b/print-kit"
PROJECT = ROOT / "projects/private-jet-trainer/axial-institute-v2"
PINNED = {
    "engine-parts.FCStd": (
        "a0879066791598ebc8dc76d76a466fc80f1f8893446b28963def90a80fedeb5e"
    ),
    "engine-assembly-print-source.FCStd": (
        "a1769732097744a8317a4cacb34649c8e981e7315456fdef069b20a2f2b8a34a"
    ),
    "print-set.json": (
        "a52e5ad41ebbffd684e8a80bc9d3d7993149463d09f3d472893b9c7dc9972b3a"
    ),
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def source_layout():
    for name, expected in PINNED.items():
        if hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Pinned source changed: " + name)
    manifest = json.loads((SOURCE / "print-set.json").read_text())
    if any(
        manifest.get(k) != "PASS"
        for k in ("native_geometry", "fresh_reopen", "separate_mesh_checks")
    ):
        raise ValueError("Source native/mesh acceptance is incomplete")
    with ZipFile(SOURCE / "engine-assembly-print-source.FCStd") as archive:
        tree = ET.fromstring(archive.read("Document.xml"))
    objects = []
    for obj in tree.findall("./ObjectData/Object"):
        props = {p.get("name"): p for p in obj.find("Properties")}
        if "PrintPart" not in props:
            continue
        name = props["PrintPart"].find("String").get("value")
        if name in EXCLUDED_PARTS:
            continue
        pose = props["Placement"].find("PropertyPlacement")
        objects.append(
            {
                "name": obj.get("name"),
                "part": name,
                "label": props["Label"].find("String").get("value"),
                "role": props["ModelRole"].find("String").get("value"),
                "xyz": [float(pose.get(k)) for k in ("Px", "Py", "Pz")],
                "quaternion": [float(pose.get(k)) for k in ("Q0", "Q1", "Q2", "Q3")],
            }
        )
    assert len(objects) == 430
    assert all(
        abs(sum(x * x for x in obj["quaternion"]) - 1) < 1e-10 for obj in objects
    )
    parts = [p for p in manifest["parts"] if p["name"] not in EXCLUDED_PARTS]
    assert len(parts) == 98
    assert sum(p["quantity"] for p in parts if p["role"] != "coupon") == len(objects)
    return manifest, parts, objects


def native(folder):
    from aeroworkbench.adapters.process_metrics import own_process_memory
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "FAIL",
        "pid": os.getpid(),
        "kind": "native reconstruction from validated shapes/placements",
        "physical_fit": "PENDING",
    }
    started = time.monotonic()
    documents = []
    samples = []
    try:
        if memory_pressure_flag() != 1:
            report["status"] = "BLOCKED"
            raise ValueError("Native reconstruction requires normal memory pressure")
        lock = ROOT / "tmp/prompt32/native-heavy.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        if lock.is_symlink():
            raise ValueError("Linked heavy-worker lease refused")
        with lock.open("a+b") as lease:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if "FreeCAD" not in sys.modules:
                raise ValueError(
                    "Use the initialized monitored FreeCAD console launcher"
                )
            import FreeCAD as App

            assert not App.GuiUp
            from aeroworkbench.adapters.freecad.host import diagnostics
            from aeroworkbench.adapters.freecad.institute_axial import (
                InstituteEngineProxy,
                core_nozzle_quarter,
            )
            from aeroworkbench.adapters.freecad.print_geometry import valid_solid

            report["host"] = diagnostics()

            def check(name):
                memory = own_process_memory()
                flag = memory_pressure_flag()
                samples.append(
                    {
                        "stage": name,
                        "elapsed_s": time.monotonic() - started,
                        "pressure": flag,
                        "memory": memory,
                    }
                )
                if (
                    flag != 1
                    or memory["rss_bytes"] > 1024**3
                    or time.monotonic() - started > 120
                ):
                    raise ValueError(
                        "Native resource checkpoint stopped reconstruction"
                    )
                print(name, flush=True)

            manifest, records, layout = source_layout()
            original = App.openDocument(str(SOURCE / "engine-parts.FCStd"))
            doc = App.newDocument("InstituteAxialAssembly")
            documents.extend([original.Name, doc.Name])
            prototypes = {}
            for record in records:
                check(record["name"])
                obj = original.getObject(record["object"])
                shape = valid_solid(obj.Shape)
                if not math.isclose(
                    shape.Volume, record["volume_mm3"], rel_tol=1e-8, abs_tol=1e-5
                ):
                    raise ValueError("Source prototype volume mismatch")
                prototypes[record["name"]] = shape
            objects = []
            for i, item in enumerate(layout):
                if i % 25 == 0:
                    check("Assemble " + str(i))
                obj = doc.addObject("Part::Feature", item["name"])
                obj.Label = (
                    "LP-handwheel 01"
                    if item["part"] == "Driven-pulley-2-to-1"
                    else item["label"]
                )
                obj.Shape = prototypes[item["part"]].copy(False, False)
                obj.Placement = App.Placement(
                    App.Vector(*item["xyz"]), App.Rotation(*item["quaternion"])
                )
                for name, value in (
                    ("PrintPart", item["part"]),
                    ("ModelRole", item["role"]),
                ):
                    obj.addProperty("App::PropertyString", name, "Print kit")
                    setattr(obj, name, value)
                objects.append(obj)
            check("Convergent core nozzle")
            from aeroworkbench.domain.engine_printing import EnginePrintSpec

            spec = EnginePrintSpec(**manifest["spec"])
            nozzle = core_nozzle_quarter(spec)
            nozzle_objects = []
            for i in range(4):
                obj = doc.addObject("Part::Feature", f"InstituteNozzle_{i + 1:02d}")
                obj.Label = f"CoreNozzle-quarter {i + 1:02d}"
                obj.Shape = nozzle.copy(False, False)
                obj.Placement = App.Placement(
                    App.Vector(), App.Rotation(App.Vector(1, 0, 0), 90 * i)
                ).multiply(nozzle.Placement)
                for name, value in (
                    ("PrintPart", "CoreNozzle-quarter"),
                    ("ModelRole", "case"),
                ):
                    obj.addProperty("App::PropertyString", name, "Print kit")
                    setattr(obj, name, value)
                nozzle_objects.append(obj)
            checks = 0
            for i, obj in enumerate(nozzle_objects):
                check("Nozzle interface " + str(i))
                for other in [*objects, *nozzle_objects[:i]]:
                    if obj.Shape.BoundBox.intersect(other.Shape.BoundBox):
                        checks += 1
                        volume = obj.Shape.common(other.Shape).Volume
                        if volume > 1e-5:
                            raise ValueError(
                                f"Nozzle intersection {obj.Label}/{other.Label}: "
                                f"{volume}"
                            )
            objects.extend(nozzle_objects)
            # Use the established canonical mesh writer/independent reader.
            import importlib.util

            export_spec = importlib.util.spec_from_file_location(
                "source_mesh_writer", ROOT / "scripts/build_private_jet_kit.py"
            )
            exporter = importlib.util.module_from_spec(export_spec)
            export_spec.loader.exec_module(exporter)
            printable = nozzle.copy(True, False)
            printable.rotate(App.Vector(), App.Vector(0, 1, 0), -90)
            box = printable.optimalBoundingBox(False, False)
            printable.translate(App.Vector(-box.XMin, -box.YMin, -box.ZMin))
            box = printable.optimalBoundingBox(False, False)
            assert all(
                x <= y
                for x, y in zip(
                    (box.XLength, box.YLength, box.ZLength), (220, 220, 250)
                )
            )
            exports = {}
            for fmt in ("3mf", "stl"):
                exports[fmt] = exporter.print_mesh(
                    printable,
                    folder / ("CoreNozzle-quarter." + fmt),
                    fmt,
                    "CoreNozzle-quarter",
                )
            records.append(
                {
                    "name": "CoreNozzle-quarter",
                    "role": "case",
                    "quantity": 4,
                    "print_pose": "axial-up",
                    "volume_mm3": nozzle.Volume,
                    "print_dimensions_mm": [box.XLength, box.YLength, box.ZLength],
                    "file": "CoreNozzle-quarter.3mf",
                    "sha256": hashlib.sha256(
                        (folder / "CoreNozzle-quarter.3mf").read_bytes()
                    ).hexdigest(),
                    "mesh": exports["3mf"],
                    "new_part": True,
                }
            )
            root = doc.addObject("PartDesign::FeaturePython", "PrintableEngine")
            root.Label = "Aviation institute - axial teaching engine"
            for prop in ("PhysicalParts", "OwnedFeatures"):
                root.addProperty("App::PropertyLinkList", prop, "Print kit")
                setattr(root, prop, objects)
            root.Proxy = InstituteEngineProxy()
            marker = doc.addObject("App::FeaturePython", "AeroInstituteKit")
            marker.addProperty("App::PropertyString", "DefinitionJSON", "Teaching")
            definition = {
                **teaching_definition(),
                "source_hashes": PINNED,
                "assembly_pieces": len(objects),
            }
            marker.DefinitionJSON = json.dumps(definition, sort_keys=True)
            receipt = doc.addObject("App::FeaturePython", "AeroPrintManifest")
            receipt.addProperty("App::PropertyString", "ManifestJSON", "Print kit")
            receipt.ManifestJSON = json.dumps(
                {
                    **manifest,
                    "kind": "axial institute teaching revision2",
                    "parts": records,
                    "operation": "Hand-turned; independent spools; no motor or belt",
                    "source_hashes": PINNED,
                },
                sort_keys=True,
            )
            check("Recompute")
            doc.recompute()
            check("Save separate-part assembly")
            target = folder / "Axial-Institute-accepted-assembly.FCStd"
            doc.saveAs(str(target))
            assert len(root.PhysicalParts) == 434
            report.update(
                status="PASS",
                physical_objects=434,
                unique_designs=len(records),
                source_geometry_reused=430,
                new_geometry_generated=4,
                nozzle_interface_common_checks=checks,
                nozzle_mesh_checks=exports,
                source_rigid_placements_preserved=True,
                removed_parts=sorted(EXCLUDED_PARTS),
                native_file=str(target),
                native_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                source_hashes=PINNED,
                definition=definition,
            )
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        for name in documents:
            if name in App.listDocuments():
                App.closeDocument(name)
        report.update(samples=samples, elapsed_s=time.monotonic() - started)
        write_json(folder / "result.json", report)
    return report


if __name__ == "__main__":
    manifest, parts, layout = source_layout()
    value = {
        **teaching_definition(),
        "assembly_pieces": len(layout) + 4,
        "unique_print_designs": len(parts) + 1,
        "source_hashes": PINNED,
    }
    write_json(PROJECT / "design-plan.json", value)
    print(
        json.dumps(
            {
                "status": "PASS",
                "kind": "portable definition/source checks only",
                "assembly": len(layout) + 4,
                "designs": len(parts) + 1,
            }
        )
    )
