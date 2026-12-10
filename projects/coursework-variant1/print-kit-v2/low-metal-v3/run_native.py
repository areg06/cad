"""Bounded native GUI-thread build, checks and export; never close the host."""

import hashlib
import importlib.util
import json
import math
import resource
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

import FreeCADGui as Gui

import FreeCAD as App
from aeroworkbench.adapters.freecad.host import ensure_main_thread

FOLDER = Path(__file__).resolve().parent
EVIDENCE = FOLDER / "evidence"
SOURCE_ROOT = FOLDER.parents[3]


def write(name, value):
    (EVIDENCE / name).write_text(json.dumps(value, indent=2) + "\n")


def status(step):
    write("status.json", {"step": step})


def load_builder():
    name = "aeroworkbench.adapters.freecad._low_metal_builder"
    spec = importlib.util.spec_from_file_location(
        name, FOLDER / "source/coursework_mechanism.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def geometry(report):
    from aeroworkbench.adapters.freecad.workspace import current_workspace
    from aeroworkbench.domain.coursework_mechanism import MechanismSpec, poses, position

    builder = load_builder()
    original = App.ActiveDocument
    assert original and original.getObject("CourseworkMechanism")
    assert original.CourseworkMechanism.DesignRevision == 2
    before = json.loads((EVIDENCE / "live-before.json").read_text())
    assert original.Name == before["name"] and original.FileName == before["file"]
    controls = current_workspace().mechanism_controls
    # Preserve any unsaved native geometry. Fail rather than silently replacing it.
    status("Compare actual open geometry against revision2 source")
    old_parts, _ = builder.build_parts(low_metal=False)
    old_parts = [p for p in old_parts if p.group != "coupon"]
    assert len(old_parts) == len(original.CourseworkMechanism.Group) == 42
    for obj, p in zip(original.CourseworkMechanism.Group, old_parts):
        expected = builder.transform(p.shape, poses(0)[p.group])
        assert obj.PartKey == p.name.split("--")[0], obj.Label
        assert abs(obj.Shape.Volume - expected.Volume) < 1e-5, (
            "unsaved volume change",
            obj.Label,
        )
        assert abs(obj.Shape.common(expected).Volume - expected.Volume) < 1e-5, (
            "unsaved geometry/placement change",
            obj.Label,
        )
    report["original_native_geometry_matches_revision2"] = "PASS"
    report["original_modified_preserved"] = bool(
        Gui.getDocument(original.Name).Modified
    )
    status("Build revision3 printed latch and thrust washers")
    parts, interfaces = builder.build_parts(low_metal=True)
    actual = [p for p in parts if p.group != "coupon"]
    assert sum(not p.printable for p in actual) == 12
    assert sum(p.printable for p in actual) == 26
    assert len(actual) == 38
    assert all("M3" not in p.name and "HW-M4-wide-washer" not in p.name for p in actual)
    report.update(metal_parts=12, printed_parts=26, assembly_parts=38)
    # The source kinematics and rigid V are untouched.
    source = json.loads((FOLDER.parent.parent / "source-reference.json").read_text())
    for sample in source["reference_positions_model_mm"]:
        p = position(sample["phi_deg"])
        assert max(math.dist(p[k], sample["points"][k]) for k in p) < 1e-8
    report["source_24_pose_match"] = "PASS"
    base = next(p.shape for p in parts if p.name.startswith("01-"))
    stop = next(p.shape for p in parts if p.name.startswith("07-"))
    end_y = interfaces["guide_entrance_y_mm"] + 3
    for x in (-16.5, 16.5):
        assert (
            stop.common(builder.box(0.5, 10, 0.05, x - 0.25, end_y + 6, 10.95)).Volume
            > 0.2
        )
    report["latch_both_cantilevers_share_print_bed_face"] = "PASS"
    status("Check printed stop release path and geometric retention")
    pressed = builder.guide_latch(end_y, 1.2)
    for i in range(53):
        candidate = pressed.copy()
        candidate.translate(builder.v(0, i * 0.5, 0))
        volume = base.common(candidate).Volume
        assert volume < 1e-5, ("pressed stop slide", i, volume)
    for i in range(21):
        candidate = pressed.copy()
        candidate.translate(builder.v(0, 26, i * 0.5))
        assert base.common(candidate).Volume < 1e-5, ("stop top drop", i)
    for axis, offset in (("lift", (0, 0, 0.8)), ("withdraw", (0, 1, 0))):
        candidate = stop.copy()
        candidate.translate(builder.v(*offset))
        assert base.common(candidate).Volume > 0.01, ("missing retention", axis)
    assert base.common(stop).Volume < 1e-5
    report["latch_path"] = {
        "pressed_slide_poses": 53,
        "launch_drop_poses": 21,
        "rigid_lift_and_withdrawal_obstructed": True,
        "release_shape": (
            "Linear1.2mm geometric envelope; elastic/fatigue analysis unrun"
        ),
        "physical_fit_retention_fatigue": "PENDING",
    }
    status("Check slider insertion with complete slider joint hardware")
    for i in range(101):
        y = interfaces["guide_entrance_y_mm"] + 22 - i * 0.5
        for p in parts:
            if p.group == "slider":
                assert (
                    base.common(builder.transform(p.shape, (0, y, 0))).Volume < 1e-5
                ), (p.name, y)
    report["slider_insertion"] = {"poses": 101, "step_mm": 0.5, "status": "PASS"}
    status("Check full sampled cycle")
    check = builder.cycle_check(
        parts, progress=lambda phi: status(f"Cycle {phi}/355 degrees")
    )
    report["cycle"] = check
    assert not check["collisions"], check["collisions"][:20]
    manifest = {
        "kind": "Variant1 revision3 reduced-metal hand-operated mechanism",
        "interfaces": interfaces,
        "source": source,
        "spec": MechanismSpec().to_dict(),
        "cycle": check,
        "slider_insertion": report["slider_insertion"],
        "latch_path": report["latch_path"],
        "physical_fit": "PENDING",
        "physical_safety": "Hand operation only; no motor/load rating",
    }
    session = SimpleNamespace(
        builder=builder,
        parts=parts,
        manifest=manifest,
        original_name=original.Name,
        original_file=original.FileName,
        original_modified=bool(Gui.getDocument(original.Name).Modified),
        original_controls=controls,
    )
    App._awb_low_metal_session = session
    report["source_sha256"] = hashlib.sha256(
        (FOLDER / "source/coursework_mechanism.py").read_bytes()
    ).hexdigest()


def export(report):
    import Part

    from aeroworkbench.adapters.freecad.exporting import _mesh
    from aeroworkbench.adapters.freecad.print_geometry import bounds, valid_solid
    from aeroworkbench.commands.exporting import ExportSettings
    from aeroworkbench.domain.coursework_mechanism import poses
    from aeroworkbench.domain.printing import PrinterProfile, build_fit

    session = App._awb_low_metal_session
    builder, parts = session.builder, session.parts
    assert (
        hashlib.sha256(
            (FOLDER / "source/coursework_mechanism.py").read_bytes()
        ).hexdigest()
        == json.loads((EVIDENCE / "geometry-result.json").read_text())["source_sha256"]
    )
    for doc in list(App.listDocuments().values()):
        if doc.FileName == str(FOLDER / "Variant1-assembly.FCStd"):
            doc.saveCopy(str(EVIDENCE / "candidate-before-rebuild.FCStd"))
            App.closeDocument(doc.Name)
    assembly = App.newDocument("Variant1LowMetal")
    session.assembly_name = assembly.Name
    assembly.Label = "Variant1 · revision3 ·12 metal parts"
    root = builder.create_document(assembly, parts, manifest=session.manifest)
    assert root.DesignRevision == 3 and len(root.Group) == 38
    physical_parts = [p for p in parts if p.group != "coupon"]
    for obj, p in zip(root.Group, physical_parts):
        expected = builder.transform(p.shape, poses(0)[p.group])
        assert abs(obj.Shape.common(expected).Volume - expected.Volume) < 1e-5, (
            obj.Label
        )
    assembly.saveAs(str(FOLDER / "Variant1-assembly.FCStd"))
    library = App.newDocument("Variant1LowMetalPrints")
    session.library_name = library.Name
    records = []
    for i, (name, instances) in enumerate(builder.unique_print_parts(parts).items()):
        status("Export " + name)
        p = instances[0]
        shape = builder.print_shape(p)
        assert build_fit(bounds(shape)["dimensions_mm"], PrinterProfile()), name
        obj = library.addObject("Part::Feature", f"Print{i:02d}")
        obj.Label = name
        obj.Shape = shape
        obj.addProperty("App::PropertyInteger", "Quantity", "Printing")
        obj.Quantity = len(instances)
        meshfile = FOLDER / (name + ".3mf")
        request = SimpleNamespace(
            format="3mf",
            settings=ExportSettings(
                linear_deflection_mm=0.08, angular_deflection_deg=10
            ),
        )
        mesh = _mesh(shape, meshfile, request, label=name)
        stepfile = FOLDER / (name + ".step")
        Part.export([obj], str(stepfile))
        records.append(
            {
                "name": name,
                "object": obj.Name,
                "quantity": len(instances),
                "coupon": p.group == "coupon",
                "note": p.note,
                "volume_mm3": shape.Volume,
                "dimensions_mm": bounds(shape)["dimensions_mm"],
                "file": meshfile.name,
                "sha256": hashlib.sha256(meshfile.read_bytes()).hexdigest(),
                "step_file": stepfile.name,
                "step_sha256": hashlib.sha256(stepfile.read_bytes()).hexdigest(),
                "mesh": mesh,
            }
        )
    library.recompute()
    library.saveAs(str(FOLDER / "Variant1-print-parts.FCStd"))
    placements = {o.Name: list(o.Placement.toMatrix().A) for o in root.Group}
    App.closeDocument(library.Name)
    App.closeDocument(assembly.Name)
    # Reopen in the SAME host; do not claim a fresh-process gate here.
    library = App.openDocument(str(FOLDER / "Variant1-print-parts.FCStd"))
    for p in records:
        obj = library.getObject(p["object"])
        assert obj.Quantity == p["quantity"]
        assert abs(valid_solid(obj.Shape).Volume - p["volume_mm3"]) < 1e-5
    App.closeDocument(library.Name)
    assembly = App.openDocument(str(FOLDER / "Variant1-assembly.FCStd"))
    session.assembly_name = assembly.Name
    for obj in assembly.CourseworkMechanism.Group:
        valid_solid(obj.Shape)
        assert (
            max(
                abs(a - b)
                for a, b in zip(obj.Placement.toMatrix().A, placements[obj.Name])
            )
            < 1e-10
        )
    manifest = {
        **session.manifest,
        "parts": records,
        "assembly_parts": 38,
        "printed_assembly_parts": 26,
        "metal_assembly_parts": 12,
        "native_geometry": "PASS",
        "same_host_reopen": "PASS",
        "fresh_process_reopen": "UNRUN: keep live FreeCAD/terminal open",
        "separate_mesh_checks": "PASS",
    }
    (FOLDER / "print-set.json").write_text(json.dumps(manifest, indent=2) + "\n")
    session.manifest = manifest
    session.placements = placements
    report.update(
        unique_print_designs=len(records),
        metal_parts=12,
        printed_parts=26,
        assembly_parts=38,
        meshes="PASS",
        same_host_reopen="PASS",
        fresh_process_reopen="UNRUN; host kept open",
        bed_mm=[220, 220, 250],
    )
    original = App.getDocument(session.original_name)
    assert original.FileName == session.original_file
    assert bool(Gui.getDocument(original.Name).Modified) == session.original_modified
    report["original_open_unsaved_document_preserved"] = True
    App.setActiveDocument(original.Name)


def show_candidate(report):
    from PySide import QtWidgets

    from aeroworkbench.adapters.freecad import coursework_motion as live_motion
    from aeroworkbench.adapters.freecad.workspace import current_workspace
    from aeroworkbench.domain.coursework_mechanism import position

    session = App._awb_low_metal_session
    name = "aeroworkbench.adapters.freecad._low_metal_motion"
    spec = importlib.util.spec_from_file_location(
        name, FOLDER / "source/coursework_motion.py"
    )
    motion = importlib.util.module_from_spec(spec)
    sys.modules[name] = motion
    spec.loader.exec_module(motion)
    motion.COLORS = session.builder.COLORS
    # Bounded in-place GUI integration: new controllers use the updated factory.
    # The original document is kept open. Never reload terminal/workspace modules.
    live_motion.create_controls = motion.create_controls
    controls = motion.show(FOLDER / "Variant1-assembly.FCStd")
    workspace = current_workspace()
    doc = controls.view.doc
    assert workspace.active and Gui.activeWorkbench().name() == "AeroWorkbench"
    assert workspace.inspector.isAncestorOf(controls)
    assert not isinstance(controls, QtWidgets.QDockWidget)
    assert len(workspace.items) == len(doc.CourseworkMechanism.Group) == 38
    before = {
        o.Name: list(o.Placement.toMatrix().A) for o in doc.CourseworkMechanism.Group
    }
    for angle in (0, 90, 180, 270, 0):
        controls.angle.setValue(angle)
        assert controls.view.phi == angle and controls.slider.value() == angle * 10
        p0, p = position(0), position(angle)
        for obj, _, node in controls.view.nodes:
            if obj.PartKey == "04-bell-crank-CDE":
                xf = node.translation.getValue()
                a = node.rotation.getValue()
                for key in ("C", "D", "E"):
                    import pivy.coin as coin

                    out = a.multVec(coin.SbVec3f(*p0[key], 0))
                    assert math.dist((out[0] + xf[0], out[1] + xf[1]), p[key]) < 2e-5
    controls.toggle_exploded()
    assert controls.view.exploded
    controls.toggle_exploded()
    assert not controls.view.exploded
    controls.reset_view()
    assert controls.view.phi == 0 and not controls.playing
    for obj in doc.CourseworkMechanism.Group:
        assert list(obj.Placement.toMatrix().A) == before[obj.Name]
    collars = [
        o
        for o in doc.CourseworkMechanism.Group
        if o.PartKey == "11-visible-bearing-collar"
    ]
    assert len(collars) == 6
    assert all(abs(o.Shape.BoundBox.ZLength - 2.4) < 1e-8 for o in collars)
    assert all(
        tuple(round(c, 2) for c in o.ViewObject.ShapeColor[:3]) == (0.06, 0.68, 0.73)
        for o in collars
    )
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(
        str(FOLDER / "assembly-preview.png"), 1400, 1000, "Current"
    )
    controls.toggle_exploded()
    Gui.activeDocument().activeView().saveImage(
        str(FOLDER / "exploded-preview.png"), 1400, 1000, "Current"
    )
    controls.reset_view()
    doc.save()
    report.update(
        modern_workspace="PASS",
        components=38,
        angle_slider="PASS",
        rigid_v_fixed_d="PASS",
        exploded_reassemble="PASS",
        saved_placements_unchanged="PASS",
        six_visible_3d_printed_collars="PASS",
        physical_bearing_type=(
            "Plain printed sleeves and thrust collars; no rolling elements"
        ),
    )


def installed(report):
    from aeroworkbench.adapters.freecad import coursework_mechanism as builder
    from aeroworkbench.adapters.freecad import coursework_motion as motion
    from aeroworkbench.adapters.freecad.workspace import current_workspace

    for name, module in (
        ("coursework_mechanism.py", builder),
        ("coursework_motion.py", motion),
    ):
        assert (
            hashlib.sha256(Path(module.__file__).read_bytes()).digest()
            == hashlib.sha256((FOLDER / "source" / name).read_bytes()).digest()
        )
    workspace = current_workspace()
    workspace._close_mechanism()
    importlib.reload(builder)
    importlib.reload(motion)
    controls = motion.show(FOLDER / "Variant1-assembly.FCStd")
    assert controls.__class__.__module__ == motion.__name__
    assert len(workspace.items) == 38
    assert controls.view.doc.CourseworkMechanism.DesignRevision == 3
    assert (
        len([o for o in controls.view.doc.CourseworkMechanism.Group if not o.Printable])
        == 12
    )
    assert (
        len(
            [
                o
                for o in controls.view.doc.CourseworkMechanism.Group
                if o.PartKey == "11-visible-bearing-collar"
            ]
        )
        == 6
    )
    controls.reset_view()
    original = App.getDocument(App._awb_low_metal_session.original_name)
    assert original.FileName == App._awb_low_metal_session.original_file
    assert (
        bool(Gui.getDocument(original.Name).Modified)
        == App._awb_low_metal_session.original_modified
    )
    report.update(
        installed_source_hashes="PASS",
        production_controls="PASS",
        original_unsaved_document_preserved="PASS",
        components=38,
        metal_parts=12,
    )


def main():
    ensure_main_thread()
    sys.dont_write_bytecode = True
    started = time.monotonic()
    phase = json.loads((FOLDER / "operation.json").read_text())["phase"]
    report = {
        "status": "FAIL",
        "phase": phase,
        "kind": "Actual native GUI-thread geometry; physical fit PENDING",
    }
    try:
        if phase == "geometry":
            geometry(report)
        elif phase == "prepare":
            geometry(report)
            write(
                "geometry-result.json",
                {**report, "phase": "geometry", "status": "PASS"},
            )
            export(report)
        elif phase == "export":
            export(report)
        elif phase == "show":
            show_candidate(report)
        elif phase == "installed":
            installed(report)
        else:
            raise ValueError(f"Unknown operation {phase}")
        report["status"] = "PASS"
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        report["elapsed_s"] = time.monotonic() - started
        report["host_cumulative_peak_rss_bytes"] = resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss
        write(phase + "-result.json", report)
        status(phase + ": " + report["status"])
        print("LOW_METAL", phase, report["status"])


main()
