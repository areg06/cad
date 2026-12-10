"""Populate the explicitly bound empty project with the existing kit and lights.

This is an in-host product development installer, not a general assistant CAD
command. It refuses other documents, existing geometry and changed source files.
"""

import hashlib
import json
import math
import time
from pathlib import Path
from types import SimpleNamespace

from aeroworkbench.domain.engine_electrical import desk_electrical_plan

from .execution import native_command
from .host import ensure_main_thread
from .print_geometry import bounds, valid_solid

ROOT = Path(__file__).resolve().parents[4]
TARGET_KEY = "a484548b-c0d7-4a9e-9f14-538cd35f808a"
SOURCE = ROOT / "projects/cfm56-5b/print-kit/engine-assembly-print-source.FCStd"
SOURCE_SHA = "a1769732097744a8317a4cacb34649c8e981e7315456fdef069b20a2f2b8a34a"
DELIVERY = ROOT / "projects/desk-engine"


def bound_empty_document():
    import FreeCAD as App

    from . import project_terminals

    ensure_main_thread()
    manager = project_terminals._manager
    doc = App.ActiveDocument
    if (
        manager is None
        or manager.context().key != TARGET_KEY
        or doc is None
        or doc.Name != "AeroWorkbenchProject"
    ):
        raise ValueError(
            "This installer belongs only to the bound AeroWorkbenchProject"
        )
    if doc.FileName or [o.Name for o in doc.Objects] != ["AeroProject"]:
        raise ValueError(
            "Project changed: expected the inspected unsaved empty document"
        )
    return doc, manager


def addon_shapes():
    """One specimen per printable design, in bed orientation, millimetres."""
    import Part

    import FreeCAD as App

    v = App.Vector
    box = Part.makeBox(116, 80, 32).cut(Part.makeBox(110, 74, 31, v(3, 3, 3)))
    for x in (3, 106):
        for y in (3, 70):
            boss = Part.makeBox(7, 7, 29, v(x, y, 3))
            pilot = Part.makeCylinder(1.25, 16, v(x + 3.5, y + 3.5, 18))
            box = box.fuse(boss.cut(pilot))
    # Side exit; fit a grommet and separate cable tie strain relief after measuring.
    box = box.cut(Part.makeBox(5, 8, 6, v(-1, 36, 8)))
    for x in (22, 90):
        for y in (17, 59):
            box = box.cut(Part.makeBox(8, 3, 5, v(x, y, -1)))
    lid = Part.makeBox(116, 80, 3)
    for x in (6.5, 109.5):
        for y in (6.5, 73.5):
            lid = lid.cut(Part.makeCylinder(1.7, 5, v(x, y, -1)))
    # Two stationary LEDs per tower; removable behind a stepped retaining bore.
    tower = Part.makeBox(30, 22, 4)
    tower = tower.fuse(Part.makeBox(14, 8, 170, v(8, 10, 3)))
    tower = tower.fuse(Part.makeBox(26, 12, 14, v(2, 6, 168)))
    for x in (9, 21):
        tower = tower.cut(Part.makeCylinder(2.7, 14, v(x, 5, 175), v(0, 1, 0)))
        tower = tower.cut(Part.makeCylinder(3.2, 4, v(x, 15, 175), v(0, 1, 0)))
    for x in (4, 26):
        tower = tower.cut(Part.makeCylinder(2.2, 6, v(x, 5, -1)))
    return {
        "electronics-box": valid_solid(box.removeSplitter()),
        "electronics-lid": valid_solid(lid.removeSplitter()),
        "twin-led-tower": valid_solid(tower.removeSplitter()),
    }


def install():
    import FreeCADGui as Gui
    import Part

    import FreeCAD as App

    from .engine_print_kit import initialise_print_view
    from .workspace import current_workspace
    from .workspace_document import _reference_budget

    ensure_main_thread()
    doc, manager = bound_empty_document()
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError(
            "The accepted engine source changed; inspect it before importing"
        )
    if (DELIVERY / "desk-engine.FCStd").exists():
        raise ValueError("Delivery already exists; refusing to overwrite it")
    start = time.monotonic()
    plan = desk_electrical_plan()
    report = {"status": "FAIL", "kind": "actual native GUI-thread installation"}
    report["resource_samples"] = []

    def checkpoint(stage):
        from aeroworkbench.adapters.process_metrics import own_process_memory
        from aeroworkbench.adapters.simulation_process import memory_pressure_flag

        sample = own_process_memory()
        pressure = memory_pressure_flag()
        report["resource_samples"].append(
            {"stage": stage, "pressure": pressure, **sample}
        )
        if pressure != 1 or sample["rss_bytes"] > 1024**3:
            raise ValueError(
                "Desk engine resource admission exceeded; stop native work"
            )
        if time.monotonic() - start > 120:
            raise ValueError("Desk engine phase exceeded120seconds")

    DELIVERY.mkdir(parents=True, exist_ok=True)
    with native_command(), _reference_budget():
        doc, manager = bound_empty_document()
        before = DELIVERY / "evidence/bound-project-before.FCStd"
        before.parent.mkdir(parents=True, exist_ok=True)
        if before.exists():
            raise ValueError(
                "A prior attempt exists; inspect its evidence before retrying"
            )
        doc.saveCopy(str(before))
        original = doc.AeroProject.ProjectJSON
        checkpoint("before import")
        doc.openTransaction("Add modular electric desk engine")
        try:
            doc.mergeProject(str(SOURCE))
            checkpoint("after import")
            root = doc.PrintableEngine
            initialise_print_view(doc)
            base = list(root.PhysicalParts)
            manifest = json.loads(doc.AeroPrintManifest.ManifestJSON)
            expected = {p["name"]: p for p in manifest["parts"]}
            for obj in base:
                valid_solid(obj.Shape)
                if not math.isclose(
                    obj.Shape.Volume,
                    expected[obj.PrintPart]["volume_mm3"],
                    rel_tol=1e-8,
                    abs_tol=1e-5,
                ):
                    raise ValueError(
                        "Imported engine part volume differs from accepted source"
                    )
            marker = doc.addObject("App::FeaturePython", "AeroDeskEngine")
            marker.addProperty("App::PropertyString", "ElectricalJSON", "Desk engine")
            marker.ElectricalJSON = json.dumps(plan, sort_keys=True)
            marker.addProperty("App::PropertyString", "SourceSHA256", "Desk engine")
            marker.SourceSHA256 = SOURCE_SHA
            printed = addon_shapes()
            extras, light_objects, cable_objects = [], [], []

            def part(name, label, shape, colour, *, printed_name="purchased-reference"):
                obj = doc.addObject("Part::Feature", name)
                obj.Label, obj.Shape = label, shape
                obj.addProperty("App::PropertyString", "PrintPart", "Desk engine")
                obj.PrintPart = printed_name
                obj.addProperty("App::PropertyString", "ModelRole", "Desk engine")
                obj.ModelRole = "electrical"
                obj.ViewObject.ShapeColor = colour
                obj.ViewObject.DisplayMode = "Flat Lines"
                obj.ViewObject.Deviation = 0.25
                extras.append(obj)
                return obj

            for name, position in (
                ("electronics-box", (410, 40, -145)),
                ("electronics-lid", (410, 40, -112.7)),
            ):
                obj = part(
                    name.replace("-", "_"),
                    name,
                    printed[name],
                    (0.2, 0.24, 0.3),
                    printed_name=name,
                )
                obj.Placement.Base = App.Vector(*position)
            towers = ((25, 142), (90, 142), (260, 85), (300, 85))
            for i, (x, y) in enumerate(towers):
                obj = part(
                    f"LightTower{i + 1}",
                    f"Printed light tower {i + 1}",
                    printed["twin-led-tower"],
                    (0.32, 0.36, 0.42),
                    printed_name="twin-led-tower",
                )
                obj.Placement.Base = App.Vector(x - 15, y - 12, -145)
                for j, offset in enumerate((-6, 6)):
                    index = 2 * i + j + 1
                    point = App.Vector(x + offset, y + 3, 30)
                    led = part(
                        f"DeskLED{index}",
                        f"LED{index} · "
                        + ("blue inlet" if i < 2 else "yellow core")
                        + " · purchased",
                        Part.makeCylinder(2.5, 9, point, App.Vector(0, -1, 0)),
                        (0.1, 0.55, 1.0) if i < 2 else (1.0, 0.55, 0.08),
                    )
                    light_objects.append(led)
                # Diagrammatic cable pair, kept outside the rotating parts.
                for offset, colour in (
                    (-0.8, (0.85, 0.08, 0.06)),
                    (0.8, (0.08, 0.09, 0.12)),
                ):
                    path = [
                        App.Vector(x + offset, y + 7, 30),
                        App.Vector(x + offset, y + 7, -135),
                        App.Vector(x + offset, 155, -135),
                        App.Vector(409, 155, -135),
                        App.Vector(409, 80 + offset, -135),
                    ]
                    wire = doc.addObject(
                        "Part::Feature", f"LightWire{i}_{len(cable_objects)}"
                    )
                    wire.Label = "LED cable route · schematic, not printable"
                    wire.Shape = Part.makePolygon(path)
                    wire.ViewObject.LineColor = colour
                    wire.ViewObject.LineWidth = 2.5
                    cable_objects.append(wire)
            motor = part(
                "PurchasedMotor",
                "12V gearmotor · purchased envelope",
                Part.makeCylinder(
                    12.5, 54, App.Vector(439.1, -60, -80), App.Vector(1, 0, 0)
                ),
                (0.55, 0.58, 0.62),
            )
            motor.addProperty("App::PropertyString", "EnvelopeNotice", "Desk engine")
            motor.EnvelopeNotice = (
                "25Dx54mm reference; shaft/terminals/actual fit not represented"
            )
            controller = part(
                "MotorController",
                "U1 · MD10-POT board envelope · purchased",
                Part.makeBox(81.28, 48.26, 2, App.Vector(425, 52, -137)),
                (0.12, 0.43, 0.28),
            )
            controller.addProperty(
                "App::PropertyString", "EnvelopeNotice", "Desk engine"
            )
            controller.EnvelopeNotice = (
                "Published board length/width; thickness and all terminal positions "
                "are illustrative. Measure before drilling the blank lid or mounting."
            )
            for offset, colour in ((-1, (0.9, 0.4, 0.08)), (1, (0.15, 0.4, 0.9))):
                wire = doc.addObject("Part::Feature", f"MotorCable{len(cable_objects)}")
                wire.Label = "Motor A/B route · schematic, not printable"
                wire.Shape = Part.makePolygon(
                    [
                        App.Vector(465, 48 + offset, -133),
                        App.Vector(510, 30 + offset, -133),
                        App.Vector(510, -60 + offset, -133),
                        App.Vector(500, -60 + offset, -80),
                        App.Vector(493.1, -60 + offset, -80),
                    ]
                )
                wire.ViewObject.LineColor = colour
                wire.ViewObject.LineWidth = 2.5
                cable_objects.append(wire)
            board = part(
                "MountingBoard",
                "560 × 340 × 10mm board · purchased/cut to size",
                Part.makeBox(560, 340, 10, App.Vector(-10, -160, -155)),
                (0.35, 0.28, 0.2),
            )
            board.PrintPart = "board-reference"
            root.PhysicalParts = base + extras
            root.OwnedFeatures = base + extras
            for key, values in (
                ("LightObjects", light_objects),
                ("CableObjects", cable_objects),
            ):
                marker.addProperty("App::PropertyLinkList", key, "Desk engine")
                setattr(marker, key, values)
            # Diagram edges stay outside solid and print exports.
            marker.addProperty(
                "App::PropertyLinkList", "OriginalEngineParts", "Desk engine"
            )
            marker.OriginalEngineParts = base
            root.Label = "Desk engine · modular electric display"
            doc.recompute()
            root.ViewObject.Visibility = False
            doc.electronics_lid.ViewObject.Visibility = False
            for obj in extras:
                valid_solid(obj.Shape)
            checkpoint("geometry checked")
            assert doc.AeroProject.ProjectJSON == original
            assert App.ActiveDocument is doc and manager.context().key == TARGET_KEY
            report.update(
                original_engine_parts=len(base),
                added_physical_objects=len(extras),
                document_name=doc.Name,
                terminal_id=TARGET_KEY,
                original_project_metadata_preserved=True,
                source_sha256=SOURCE_SHA,
            )
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            doc.recompute()
            raise
        report["addon_exports"] = export_addons(printed)
        # Preserve the same native document and terminal session through Save As.
        doc.Label = "Desk engine · electric display"
        doc.saveAs(str(DELIVERY / "desk-engine.FCStd"))
        assert App.ActiveDocument is doc and manager.context().key == TARGET_KEY
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
        workspace = current_workspace()
        if workspace is not None:
            # Current workspace instance predates this source edit. Bind the new,
            # documented document kind in place without reloading/restarting it.
            import aeroworkbench.adapters.freecad.workspace as workspace_module

            from . import workspace_document

            original_kind = workspace_document.document_kind
            if original_kind(doc) != "printkit":

                def desk_kind(current):
                    if current is not None and current.getObject("AeroDeskEngine"):
                        return "printkit"
                    return original_kind(current)

                workspace_document.document_kind = desk_kind
            workspace_module.document_kind = workspace_document.document_kind
            workspace.schedule()
        report.update(
            status="PASS",
            elapsed_s=time.monotonic() - start,
            native_reopen="UNRUN; preserve active document and PTY",
            physical="PENDING",
        )
        (DELIVERY / "evidence/native-install.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )
    if workspace is not None:
        workspace.refresh()
        from .electrical_panel import ensure_panel

        ensure_panel(workspace, doc)
    return report


def export_addons(shapes):
    from aeroworkbench.commands.exporting import ExportSettings
    from aeroworkbench.domain.export_validation import check_mesh, parse_mesh

    from .exporting import _mesh

    folder = DELIVERY / "print-addons"
    folder.mkdir(exist_ok=True)
    manifest_path = folder / "print-set.json"
    previous = (
        {p["name"]: p for p in json.loads(manifest_path.read_text())}
        if manifest_path.exists()
        else {}
    )
    request = SimpleNamespace(
        format="3mf",
        settings=ExportSettings(linear_deflection_mm=0.08, angular_deflection_deg=10),
    )
    records = []
    for name, shape in shapes.items():
        path = folder / (name + ".3mf")
        dims = bounds(shape)["dimensions_mm"]
        if any(v > maximum for v, maximum in zip(dims, (220, 220, 250))):
            raise ValueError("Addon exceeds assumed printer build volume")
        if path.exists():
            prior = previous.get(name)
            if (
                prior is None
                or hashlib.sha256(path.read_bytes()).hexdigest() != prior["sha256"]
                or any(abs(a - b) > 1e-6 for a, b in zip(dims, prior["dimensions_mm"]))
                or not math.isclose(shape.Volume, prior["volume_mm3"], rel_tol=1e-9)
                or not check_mesh(
                    parse_mesh(path.read_bytes(), "3mf"), expected_components=1
                ).passed
            ):
                raise ValueError("Existing addon differs; refusing to replace it")
            records.append(prior)
            continue
        if previous:
            raise ValueError("An existing addon export is missing; inspect it first")
        checked = _mesh(shape, path, request, label=name)
        records.append(
            {
                "name": name,
                "quantity": 4 if name == "twin-led-tower" else 1,
                "file": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "dimensions_mm": dims,
                "volume_mm3": shape.Volume,
                "mesh": checked,
                "physical_fit": "PENDING",
            }
        )
    if not previous:
        manifest_path.write_text(json.dumps(records, indent=2) + "\n")
    return records
