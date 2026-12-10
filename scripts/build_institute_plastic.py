#!/usr/bin/env python3
"""Native generation/verification/export of the all-printed axial trainer."""

# ruff: noqa: E402,E501
import hashlib
import json
import math
import sys
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from build_institute_axial import SOURCE, source_layout

from aeroworkbench.domain.engine_motion import motion_group
from aeroworkbench.domain.engine_printing import (
    EnginePrintSpec,
    rotor_rows,
    stator_stations,
)
from aeroworkbench.domain.institute_plastic import (
    LARGE,
    SMALL,
    SOURCE_SHA256,
    PlasticEngineSpec,
    definition,
)

PROJECT = ROOT / "projects/private-jet-trainer/all-plastic-v3"
ACCEPTED = (
    ROOT
    / "projects/private-jet-trainer/axial-institute-v2/model/Axial-Institute-accepted-assembly.FCStd"
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def create(work, documents, check):
    import Part

    import FreeCAD as App
    from aeroworkbench.adapters.freecad import engine_print_geometry as g
    from aeroworkbench.adapters.freecad import institute_plastic as p
    from aeroworkbench.adapters.freecad.print_geometry import valid_solid

    assert sha(ACCEPTED) == SOURCE_SHA256
    manifest, source_records, layout = source_layout()
    original = App.openDocument(str(SOURCE / "engine-parts.FCStd"))
    documents.append(original.Name)
    library = App.newDocument("AllPlasticDesignLibrary")
    documents.append(library.Name)
    doc = App.newDocument("AllPlasticAxialAssembly")
    documents.append(doc.Name)
    base, spec = EnginePrintSpec(), PlasticEngineSpec()
    rows = {r.name: r for r in rotor_rows(base)}
    poses = {}
    for entry in layout:
        poses.setdefault(entry["part"], []).append(entry)
    records = []
    parts = []
    prototypes = {}
    joints = []
    definitions = doc.addObject("App::DocumentObjectGroup", "PrintedDefinitions")
    native_definitions = []

    def add(
        name, role, shape, instances=(), print_pose="axial-up", note="", reused=None
    ):
        check(name)
        shape = valid_solid(shape)
        obj = library.addObject("Part::Feature", f"Design_{len(records) + 1:03d}")
        obj.Label = name
        obj.Shape = shape.copy(False, False)
        record = {
            "name": name,
            "role": role,
            "object": obj.Name,
            "quantity": len(instances),
            "volume_mm3": shape.Volume,
            "print_pose": print_pose,
            "note": note,
        }
        if reused:
            record["reuse_3mf"] = reused
        records.append(record)
        prototypes[name] = shape
        proto = doc.addObject("Part::Feature", f"PrintDefinition_{len(records):03d}")
        proto.Label = name + " [print definition]"
        proto.Shape = shape.copy(False, False)
        definitions.addObject(proto)
        native_definitions.append(proto)
        for pose, group, label in instances:
            leaf = doc.addObject("App::Link", f"Plastic_{len(parts) + 1:04d}")
            leaf.Label = label
            leaf.LinkedObject = proto
            leaf.LinkTransform = False
            leaf.Placement = pose
            for prop, value in [
                ("PrintPart", name),
                ("ModelRole", role),
                ("MotionGroup", group),
            ]:
                leaf.addProperty("App::PropertyString", prop, "Print kit")
                setattr(leaf, prop, value)
            parts.append(leaf)
        return record

    removed = {
        "LP-shaft-front",
        "LP-shaft-rear",
        "HP-hollow-shaft",
        "HP-rear-locking-collar",
        "LP-tail-drive-sleeve",
        "Driven-pulley-2-to-1",
    }
    modules = {m.name: m for m in p.modules()}
    stands = {}
    for record in source_records:
        name = record["name"]
        if name in removed:
            continue
        shape = original.getObject(record["object"]).Shape
        reused = record["file"]
        row = rows.get(name.partition("-")[0])
        if row and name == row.name + "-disk":
            shape = p.rotor_disk(row, spec)
            reused = None
        elif row and name == row.name + "-retainer":
            shape = p.retainer(shape, row)
            reused = None
        elif name == "LPC1-stator-quarter":
            r, station, tip, case = next(
                v for v in stator_stations(base) if v[0].name == "LPC1"
            )
            shape = p.lpc_front_stator(r, station, tip, case, spec)
            reused = None
        elif name.endswith("-quarter") and name.removesuffix("-quarter") in modules:
            shape = p.casing(modules[name.removesuffix("-quarter")], spec)
            reused = None
        elif name.endswith("-display-stand"):
            front = name.startswith("Front")
            module = modules["FanCase" if front else "TurbineCase"]
            fraction = (
                0.12
                if front
                else (rows["LPT2"].station - module.start) / (module.end - module.start)
            )
            shape, strap, stand_joints = p.closed_cradle(spec, module, fraction)
            strap_a, strap_b, top_joint = p.split_strap(strap, spec, module, fraction)
            stands[name] = (strap_a, strap_b, stand_joints, top_joint)
            reused = None
        elif name == "Spinner-removable":
            shape = (
                shape.copy(True, False)
                .cut(
                    Part.makeCylinder(
                        2.2,
                        20,
                        App.Vector(rows["Fan"].station * base.length_mm - 14, -10, 0),
                        App.Vector(0, 1, 0),
                    )
                )
                .removeSplitter()
            )
            shape = p.relieve_spinner(shape)
            reused = None
        instances = []
        for entry in poses.get(name, []):
            xyz = list(entry["xyz"])
            if row and name in (
                row.name + "-blade",
                row.name + "-disk",
                row.name + "-retainer",
            ):
                xyz[0] += (spec.length_mm - base.length_mm) * row.station
            elif name == "Spinner-removable":
                xyz[0] += (spec.length_mm - base.length_mm) * rows["Fan"].station
            else:
                xyz[0] *= 1.8
            instances.append(
                (
                    App.Placement(App.Vector(*xyz), App.Rotation(*entry["quaternion"])),
                    motion_group(name),
                    entry["label"],
                )
            )
        add(name, record["role"], shape, instances, record["print_pose"], reused=reused)
    nozzle = p.casing(modules["CoreNozzle"], spec)
    add(
        "CoreNozzle-quarter",
        "case",
        nozzle,
        [
            (
                App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), 90 * i)),
                "fixed",
                f"CoreNozzle-quarter {i + 1:02d}",
            )
            for i in range(4)
        ],
    )
    shaft_values, shaft_data = p.shafts(spec)
    for name, group, shape, interval in shaft_values:
        add(
            name,
            "shaft",
            shape,
            [(App.Placement(), group, name)],
            "horizontal",
            "Printed D coupling; the closed stack provides axial capture; physical fit pending",
        )
    for stand, (strap_a, strap_b, stand_joints, top_joint) in stands.items():
        for suffix, shape, mode in [
            ("A", strap_a, "strap-A"),
            ("B", strap_b, "strap-B"),
        ]:
            name = stand.replace("-stand", "-strap-") + suffix
            add(name, "case", shape, [(App.Placement(), "fixed", name)], mode)

    def joint(
        name, origin, axis, transverse, grip, small=False, group="fixed", targets=()
    ):
        family = SMALL if small else LARGE
        grip = round(grip, 3)
        joints.append(
            {
                "id": name,
                "origin": origin,
                "axis": axis,
                "transverse": transverse,
                "grip_mm": grip,
                "small": small,
                "motion_group": group,
                "targets": targets,
                "pin": f"Pin{family.diameter:g}-Grip-{grip:.3f}",
                "key": "Keeper4" if small else "Keeper6",
                "keeper_reversed": name.startswith(
                    ("ExhaustCone-seam-", "CoreNozzle-seam-")
                ),
            }
        )

    def axial(
        name,
        x,
        r,
        grip,
        small=False,
        group="fixed",
        reverse=False,
        angles=None,
        targets=(),
    ):
        for i, theta in enumerate(
            angles or [math.radians(45.1 + 90 * q) for q in range(4)]
        ):
            joint(
                f"{name}-{i + 1:02d}",
                (x, r * math.cos(theta), r * math.sin(theta)),
                (-1 if reverse else 1, 0, 0),
                (0, -math.sin(theta), math.cos(theta)),
                grip,
                small,
                group,
                targets,
            )

    for row in rows.values():
        x = row.station * spec.length_mm
        t = 2.4 if row.role == "fan" else 1.6
        half = row.root_length_mm / 2 + spec.axial_clearance_mm
        a, b = x - half - t, x + half + t
        axial(
            row.name + "-retention",
            b + 0.2,
            0.55 * row.hub_radius_mm,
            b - a + 0.4,
            True,
            "lp" if row.role in ("fan", "lpc", "lpt") else "hp",
            True,
            [math.tau * i / 3 for i in range(3)],
            (row.name + "-disk", row.name + "-retainer"),
        )
    for module in modules.values():
        for f in (0.25, 0.75):
            x = (module.start + (module.end - module.start) * f) * spec.length_mm
            r = module.inner_radius(x / spec.length_mm) + module.wall_mm + 6
            for q in range(4):
                theta = q * math.pi / 2
                axis = (0, -math.sin(theta), math.cos(theta))
                origin = (
                    x,
                    r * math.cos(theta) - 4.4 * axis[1],
                    r * math.sin(theta) - 4.4 * axis[2],
                )
                joint(
                    f"{module.name}-seam-{f}-{q + 1}",
                    origin,
                    axis,
                    (1, 0, 0),
                    8.8,
                    targets=(module.name + "-quarter",),
                )
    for left, right in [
        ("FanCase", "Bypass"),
        ("LPCCase", "HPCCase"),
        ("HPCCase", "CombustorOuter"),
        ("CombustorOuter", "TurbineCase"),
    ]:
        module = modules[left]
        r = p.bolt_radius(module, True)
        assert abs(r - p.bolt_radius(modules[right], False)) < 1e-6
        axial(
            left + "-" + right,
            module.end * spec.length_mm - 2.6,
            r,
            5.2,
            targets=(left + "-quarter", right + "-quarter"),
        )
    rear = modules["TurbineCase"].end * spec.length_mm
    aft = (modules["CoreNozzle"].start * spec.length_mm + 2.4) - (rear - 2.4) + 0.4
    axial(
        "Turbine-exhaust-nozzle",
        rear - 2.6,
        p.bolt_radius(modules["TurbineCase"], True),
        aft,
        targets=("TurbineCase-quarter", "ExhaustCone-quarter", "CoreNozzle-quarter"),
    )
    station = (
        next(x for r, x, _, _ in stator_stations(base) if r.name == "LPC1")
        * spec.length_mm
    )
    end = modules["LPCCase"].start * spec.length_mm + 2.4
    axial(
        "LPC-front-support",
        station - 1.0,
        p.bolt_radius(modules["LPCCase"], False),
        end - (station - 0.8) + 0.4,
        True,
        targets=("LPC1-stator-quarter", "LPCCase-quarter"),
    )
    outer, inner = modules["CombustorOuter"], modules["CombustorInner"]
    for j, x in enumerate(
        (outer.start * spec.length_mm + 14 * 1.8, outer.end * spec.length_mm - 14 * 1.8)
    ):
        ri = inner.inner_radius(x / spec.length_mm)
        ro = outer.inner_radius(x / spec.length_mm) + outer.wall_mm
        for q in range(4):
            theta = math.radians(45.1 + 90 * q)
            c, s = math.cos(theta), math.sin(theta)
            joint(
                f"Combustor-spoke-{j + 1}-{q + 1}",
                (x, (ro + 0.2) * c, (ro + 0.2) * s),
                (0, -c, -s),
                (1, 0, 0),
                ro - ri + 0.4,
                targets=("CombustorInner-quarter", "CombustorOuter-quarter"),
            )
    joint(
        "Spinner-pin",
        (rows["Fan"].station * spec.length_mm - 14, -8.2, 0),
        (0, 1, 0),
        (0, 0, 1),
        16.4,
        True,
        "lp",
        ("Spinner-removable", "LP-shaft-section-01"),
    )
    for z in (-12, 12):
        joint(
            f"HP-collar-{z}",
            (shaft_data["hp_collar_center"], -14.2, z),
            (0, 1, 0),
            (0, 0, 1),
            28.4,
            True,
            "hp",
            ("HP-capture-collar-upper", "HP-capture-collar-lower"),
        )
    for name, (strap_a, strap_b, locations, top_joint) in stands.items():
        for i, (origin, grip) in enumerate(locations):
            joint(
                f"{name}-clamp-{i + 1}",
                origin,
                (1, 0, 0),
                (
                    0,
                    -origin[2] / math.hypot(origin[1], origin[2]),
                    origin[1] / math.hypot(origin[1], origin[2]),
                ),
                grip,
                targets=(
                    name,
                    name.replace("-stand", "-strap-A"),
                    name.replace("-stand", "-strap-B"),
                ),
            )
        origin, grip = top_joint
        joint(
            f"{name}-top-lock",
            origin,
            (1, 0, 0),
            (0, -1, 0),
            grip,
            targets=(
                name.replace("-stand", "-strap-A"),
                name.replace("-stand", "-strap-B"),
            ),
        )
    assert len(joints) == 170, len(joints)
    pin_instances = {}
    key_instances = {}
    for j in joints:
        placement = p.pose(j["origin"], j["axis"], j["transverse"])
        pin_instances.setdefault(j["pin"], []).append(
            (placement, j["motion_group"], j["id"] + " pin")
        )
        f = SMALL if j["small"] else LARGE
        key_pose = placement.multiply(
            App.Placement(
                App.Vector(j["grip_mm"] + 0.2 + f.slot_length / 2, 0, 0),
                App.Rotation(
                    App.Vector(1, 0, 0), 180 if j.get("keeper_reversed") else 0
                ),
            )
        )
        key_instances.setdefault(j["key"], []).append(
            (key_pose, j["motion_group"], j["id"] + " keeper")
        )
    for name, instances in pin_instances.items():
        j = next(j for j in joints if j["pin"] == name)
        add(
            name,
            "fastener",
            p.pin(j["grip_mm"], j["small"]),
            instances,
            "horizontal",
            "4/6mm headed pin, flat underside; print length in bed plane",
        )
    for name, instances in key_instances.items():
        add(
            name,
            "fastener",
            p.keeper(name == "Keeper4"),
            instances,
            "flat",
            "Tapered keeper; retention must be proved on physical samples",
        )
    for diameter in (4, 6):
        for clearance in (0.3, 0.4, 0.5):
            add(
                f"Pin-fit-{diameter}-{clearance:.1f}",
                "coupon",
                p.fit_block(diameter, clearance),
                (),
                "axial-up",
                "Compare actual measured pin clearance on this printer",
            )
    for small in (True, False):
        for allowance in (-0.1, 0.1):
            add(
                f"Keeper{4 if small else 6}-fit-{allowance:+.1f}",
                "coupon",
                p.keeper(small, allowance),
                (),
                "flat",
                "Trial taper width; do not force fit",
            )
    for tag, key in [("LP", "lp_boundaries"), ("HP", "hp_boundaries")]:
        center = shaft_data[key][1]
        for index, interval in (
            (1, (center - 22, center + 12)),
            (2, (center, center + 25)),
        ):
            source = prototypes[f"{tag}-shaft-section-{index:02d}"]
            crop = Part.makeBox(
                interval[1] - interval[0], 50, 50, App.Vector(interval[0], -25, -25)
            )
            add(
                f"{tag}-coupling-fit-{index}",
                "coupon",
                valid_solid(source.common(crop).removeSplitter()),
                (),
                "horizontal",
                "Short actual coupling geometry; keyed clearance and retained assembly need samples",
            )
    for name, source_name, a, b in [
        (
            "HP-collar-fit-shaft",
            "HP-shaft-section-02",
            shaft_data["hp_collar_center"] - 10,
            shaft_data["hp_collar_center"] + 10,
        ),
        (
            "LP-spinner-pin-fit-shaft",
            "LP-shaft-section-01",
            rows["Fan"].station * spec.length_mm - 20,
            rows["Fan"].station * spec.length_mm - 8,
        ),
    ]:
        crop = Part.makeBox(b - a, 40, 40, App.Vector(a, -20, -20))
        add(
            name,
            "coupon",
            valid_solid(prototypes[source_name].common(crop).removeSplitter()),
            (),
            "horizontal",
            "Actual retention geometry for first fit approval",
        )
    spinner_end = rows["Fan"].station * base.length_mm - 10
    boss = prototypes["Spinner-removable"].common(
        g.cylinder_x(10, 8.1, spinner_end - 8.05)
    )
    add(
        "Spinner-boss-fit",
        "coupon",
        valid_solid(boss.removeSplitter()),
        (),
        "axial-up",
        "Actual D boss and cross pin interface without the full nose",
    )
    assert len(parts) == 780, len(parts)
    root = doc.addObject("PartDesign::FeaturePython", "PrintableEngine")
    root.Label = "All-plastic axial institute trainer"
    for prop in ("PhysicalParts", "OwnedFeatures"):
        root.addProperty("App::PropertyLinkList", prop, "Print kit")
        setattr(
            root,
            prop,
            parts
            if prop == "PhysicalParts"
            else [*parts, *native_definitions, definitions],
        )
    root.Proxy = p.PlasticEngineProxy()
    marker = doc.addObject("App::FeaturePython", "AeroInstituteKit")
    marker.addProperty("App::PropertyString", "DefinitionJSON", "Teaching")
    data = {
        **definition(),
        "assembly_pieces": len(parts),
        "unique_print_designs": len(records),
    }
    marker.DefinitionJSON = json.dumps(data, sort_keys=True)
    marker.addProperty("App::PropertyString", "JointsJSON", "Assembly")
    marker.JointsJSON = json.dumps(joints, sort_keys=True)
    receipt = doc.addObject("App::FeaturePython", "AeroPrintManifest")
    receipt.addProperty("App::PropertyString", "ManifestJSON", "Print kit")
    receipt.ManifestJSON = json.dumps(
        {
            "kind": "All-printed axial institute revision3",
            "spec": manifest["spec"],
            "parts": records,
            "assembly_pieces": len(parts),
            "hardware": [],
            "physical_fit": "PENDING",
            "native_geometry": "PASS",
            "source_revision_sha256": SOURCE_SHA256,
        },
        sort_keys=True,
    )
    check("save unique library")
    library.recompute()
    library.saveAs(str(work / "All-Plastic-parts.FCStd"))
    check("save assembled engine")
    doc.recompute()
    doc.saveAs(str(work / "All-Plastic-accepted-assembly.FCStd"))
    assert all(len(o.Shape.Solids) == 1 and o.Shape.Volume > 0 for o in parts)
    write(
        work / "print-set.json",
        {
            "parts": records,
            "definition": data,
            "joints": joints,
            "shaft_data": shaft_data,
            "geometry": "PASS",
            "physical_fit": "PENDING",
        },
    )
    return {
        "status": "PASS",
        "parts": len(parts),
        "designs": len(records),
        "printed_connectors": 2 * len(joints),
        "joints": len(joints),
        "groups": dict(Counter(o.MotionGroup for o in parts)),
        "native_file": str(work / "All-Plastic-accepted-assembly.FCStd"),
        "native_sha256": sha(work / "All-Plastic-accepted-assembly.FCStd"),
        "library_file": str(work / "All-Plastic-parts.FCStd"),
        "manifest_file": str(work / "print-set.json"),
        "metal_hardware_required": 0,
        "native_link_instances": len(parts),
        "internal_print_definitions": len(native_definitions),
        "source_sha256": SOURCE_SHA256,
    }


def run(request, work, documents):
    from aeroworkbench.adapters.process_metrics import own_process_memory
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    start = time.monotonic()

    def check(stage):
        mem = own_process_memory()
        if (
            memory_pressure_flag() != 1
            or max(mem["rss_bytes"], mem["physical_footprint_bytes"]) > 1024**3
            or time.monotonic() - start > 120
        ):
            raise ValueError("Unchanged native resource limit at " + stage)
        print(stage, flush=True)

    if request["phase"] == "create":
        return create(work, documents, check)
    import FreeCAD as App
    from aeroworkbench.adapters.freecad.print_geometry import valid_solid

    source = Path(request["source"])
    saved = json.loads((source.parent / "result.json").read_text())
    assert sha(source) == saved["native_sha256"]
    manifest = json.loads((source.parent / "print-set.json").read_text())
    if request["phase"] == "revise":
        from aeroworkbench.adapters.freecad import institute_plastic as p

        doc = App.openDocument(str(source))
        documents.append(doc.Name)
        library = App.openDocument(str(source.parent / "All-Plastic-parts.FCStd"))
        documents.append(library.Name)
        proof = []
        before_shapes = {o.Name: o.Shape for o in doc.PrintedDefinitions.Group}
        before_poses = {
            o.Name: tuple(o.Placement.toMatrix().A)
            for o in doc.PrintableEngine.PhysicalParts
        }
        changed = set()
        for name, allowance in [
            ("Keeper6", 0),
            ("Keeper6-fit--0.1", -0.1),
            ("Keeper6-fit-+0.1", 0.1),
        ]:
            record = next(r for r in manifest["parts"] if r["name"] == name)
            prototype = next(
                o
                for o in doc.PrintedDefinitions.Group
                if o.Label == name + " [print definition]"
            )
            new = p.keeper(False, allowance)
            outside = new.cut(prototype.Shape).Volume
            assert outside < 1e-5
            proof.append(
                {
                    "name": name,
                    "new_outside_original_mm3": outside,
                    "removed_volume_mm3": prototype.Shape.Volume - new.Volume,
                }
            )
            changed.add(prototype.Name)
            prototype.Shape = new
            library.getObject(record["object"]).Shape = new.copy(False, False)
            record["volume_mm3"] = new.Volume
        from aeroworkbench.domain.engine_printing import case_modules
        from aeroworkbench.domain.institute_plastic import PlasticEngineSpec

        base_spec = EnginePrintSpec()
        physical_spec = PlasticEngineSpec()
        cases = {m.name: m for m in case_modules(base_spec)}
        for record in manifest["parts"]:
            name = record["name"]
            if name not in (
                "Spinner-removable",
                "Spinner-boss-fit",
            ) and not name.startswith(("Front-display-", "Rear-display-")):
                continue
            prototype = next(
                o
                for o in doc.PrintedDefinitions.Group
                if o.Label == name + " [print definition]"
            )
            if name.startswith("Spinner"):
                new = p.relieve_spinner(prototype.Shape)
            else:
                front = name.startswith("Front")
                module = cases["FanCase" if front else "TurbineCase"]
                fraction = (
                    0.12
                    if front
                    else (
                        next(
                            r.station for r in rotor_rows(base_spec) if r.name == "LPT2"
                        )
                        - module.start
                    )
                    / (module.end - module.start)
                )
                new = p.relieve_cradle(prototype.Shape, physical_spec, module, fraction)
            outside = new.cut(prototype.Shape).Volume
            assert outside < 1e-5
            proof.append(
                {
                    "name": name,
                    "new_outside_original_mm3": outside,
                    "removed_volume_mm3": prototype.Shape.Volume - new.Volume,
                }
            )
            changed.add(prototype.Name)
            prototype.Shape = new
            library.getObject(record["object"]).Shape = new.copy(False, False)
            record["volume_mm3"] = new.Volume
        assert all(
            o.Name in changed or o.Shape.isSame(before_shapes[o.Name])
            for o in doc.PrintedDefinitions.Group
        )
        assert all(
            tuple(o.Placement.toMatrix().A) == before_poses[o.Name]
            for o in doc.PrintableEngine.PhysicalParts
        )
        reoriented = []
        if request.get("batch") == 1:
            for joint in manifest["joints"]:
                if joint["id"].startswith(("ExhaustCone-seam-", "CoreNozzle-seam-")):
                    joint["keeper_reversed"] = True
                    link = next(
                        o
                        for o in doc.PrintableEngine.PhysicalParts
                        if o.Label == joint["id"] + " keeper"
                    )
                    f = SMALL if joint["small"] else LARGE
                    origin = p.pose(joint["origin"], joint["axis"], joint["transverse"])
                    link.Placement = origin.multiply(
                        App.Placement(
                            App.Vector(
                                joint["grip_mm"] + 0.2 + f.slot_length / 2, 0, 0
                            ),
                            App.Rotation(App.Vector(1, 0, 0), 180),
                        )
                    )
                    reoriented.append(link.Name)
            doc.AeroInstituteKit.JointsJSON = json.dumps(
                manifest["joints"], sort_keys=True
            )
        assert all(
            o.Name in reoriented
            or tuple(o.Placement.toMatrix().A) == before_poses[o.Name]
            for o in doc.PrintableEngine.PhysicalParts
        )
        captured = json.loads(doc.AeroPrintManifest.ManifestJSON)
        captured["parts"] = manifest["parts"]
        doc.AeroPrintManifest.ManifestJSON = json.dumps(captured, sort_keys=True)
        doc.recompute()
        library.recompute()
        library.saveAs(str(work / "All-Plastic-parts.FCStd"))
        doc.saveAs(str(work / "All-Plastic-accepted-assembly.FCStd"))
        write(work / "print-set.json", manifest)
        return {
            "status": "PASS",
            "parts": 780,
            "designs": 138,
            "joints": 170,
            "printed_connectors": 340,
            "groups": dict(
                Counter(o.MotionGroup for o in doc.PrintableEngine.PhysicalParts)
            ),
            "native_file": str(work / "All-Plastic-accepted-assembly.FCStd"),
            "native_sha256": sha(work / "All-Plastic-accepted-assembly.FCStd"),
            "library_file": str(work / "All-Plastic-parts.FCStd"),
            "manifest_file": str(work / "print-set.json"),
            "change": "Clearance reliefs; optional tail-side exhaust/nozzle keeper insertion",
            "unchanged_master_shapes": len(before_shapes) - len(changed),
            "unchanged_link_placements": len(before_poses) - len(reoriented),
            "reoriented_keeper_instances": len(reoriented),
            "strict_subset_proofs": proof,
            "previous_candidate_sha256": sha(source),
            "metal_hardware_required": 0,
            "native_link_instances": 780,
            "internal_print_definitions": 138,
        }
    if request["phase"] == "reopen":
        doc = App.openDocument(str(source))
        documents.append(doc.Name)
        records = {r["name"]: r for r in manifest["parts"]}
        parts = tuple(doc.PrintableEngine.PhysicalParts)
        assert len(parts) == 780 and doc.PrintableEngine.Shape.isNull()
        for i, part in enumerate(parts):
            if i % 40 == 0:
                check("fresh reopen " + str(i))
            shape = valid_solid(part.Shape)
            assert (
                part.TypeId == "App::Link"
                and part.LinkedObject.Document is doc
                and not part.LinkTransform
            )
            expected = part.LinkedObject.Shape.copy(False, False)
            expected.Placement = part.Placement
            aa, bb = shape.BoundBox, expected.BoundBox
            assert all(
                abs(getattr(aa, k) - getattr(bb, k)) < 1e-6
                for k in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
            )
            assert math.isclose(
                shape.Volume,
                records[part.PrintPart]["volume_mm3"],
                rel_tol=1e-8,
                abs_tol=1e-5,
            )
            assert part.MotionGroup in ("lp", "hp", "fixed")
        assert sum(p.PrintPart.endswith("-blade") for p in parts) == 252
        return {
            "status": "PASS",
            "parts": 780,
            "all_valid_closed_positive_single_solids": True,
            "part_volumes_match_library_manifest": True,
            "blade_pieces": 252,
            "link_world_bounds_match_placement": True,
            "self_contained_definitions": len(doc.PrintedDefinitions.Group),
            "source_sha256": sha(source),
            "groups": dict(Counter(o.MotionGroup for o in parts)),
        }
    if request["phase"] == "diagnose":
        doc = App.openDocument(str(source))
        documents.append(doc.Name)
        a = next(
            p
            for p in doc.PrintableEngine.PhysicalParts
            if p.Label == "LPCCase-quarter 01"
        )
        b = next(
            p
            for p in doc.PrintableEngine.PhysicalParts
            if p.Label == "LPCCase-seam-0.25-1 keeper"
        )
        common = a.Shape.common(b.Shape)

        def bounds(shape):
            box = shape.BoundBox
            return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]

        return {
            "status": "PASS",
            "kind": "diagnostic only; not acceptance",
            "volume": common.Volume,
            "common_bounds": bounds(common),
            "case_bounds": bounds(a.Shape),
            "keeper_bounds": bounds(b.Shape),
            "keeper_placement": list(b.Placement.toMatrix().A),
            "joints": [
                j for j in manifest["joints"] if j["id"] == "LPCCase-seam-0.25-1"
            ],
        }
    if request["phase"] == "collisions":
        doc = App.openDocument(str(source))
        documents.append(doc.Name)
        parts = tuple(doc.PrintableEngine.PhysicalParts)
        boxes = [o.Shape.BoundBox for o in parts]
        collisions = []
        count = 0
        inherited = 0
        for i, a in enumerate(parts):
            if i % 32 != request["batch"]:
                continue
            check("collision part " + str(i))
            for j in range(i + 1, len(parts)):
                b = parts[j]
                if not boxes[i].intersect(boxes[j]):
                    continue
                if a.PrintPart == b.PrintPart and a.PrintPart.endswith("-blade"):
                    inherited += 1
                    continue
                count += 1
                volume = a.Shape.common(b.Shape).Volume
                if volume > 1e-5:
                    collisions.append(
                        {
                            "a": a.Label,
                            "b": b.Label,
                            "a_part": a.PrintPart,
                            "b_part": b.PrintPart,
                            "volume_mm3": volume,
                        }
                    )
        return {
            "status": "FAIL" if collisions else "PASS",
            "batch": request["batch"],
            "batches": 32,
            "exact_common_checks": count,
            "inherited_unchanged_blade_repeat_pairs": inherited,
            "collisions": collisions,
            "assembled_bounds_mm": [
                [min(getattr(b, k) for b in boxes) for k in ("XMin", "YMin", "ZMin")],
                [max(getattr(b, k) for b in boxes) for k in ("XMax", "YMax", "ZMax")],
            ],
            "source_sha256": sha(source),
            "scope": "nominal static assembly; not continuous rotation, strength or physical fit",
        }
    if request["phase"] == "export":
        import shutil

        from build_private_jet_kit import print_mesh

        from aeroworkbench.domain.export_validation import check_mesh, parse_mesh

        library = App.openDocument(str(source.parent / "All-Plastic-parts.FCStd"))
        documents.append(library.Name)
        exported = []
        for i, record in enumerate(manifest["parts"]):
            if i // 24 != request["batch"]:
                continue
            check("export " + record["name"])
            target = work / (record["name"].replace(".", "p") + ".3mf")
            if record.get("reuse_3mf"):
                original = SOURCE / record["reuse_3mf"]
                shutil.copy2(original, target)
                mesh = check_mesh(
                    parse_mesh(target.read_bytes(), "3mf"), expected_components=1
                )
                assert mesh.passed
                bounds = mesh.bounds_mm
                assert all(
                    b - a <= lim
                    for a, b, lim in zip(bounds[0], bounds[1], (220, 220, 250))
                )
                checked = asdict(mesh)
                checked["passed"] = True
                pose_note = "Unchanged source validated print orientation"
            else:
                shape = library.getObject(record["object"]).Shape.copy(True, False)
                shape.Placement = App.Placement()
                mode = record["print_pose"]
                if mode in ("strap-A", "strap-B"):
                    shape.rotate(
                        App.Vector(),
                        App.Vector(1, 0, 0),
                        22.5 if mode == "strap-A" else -112.5,
                    )
                if mode in ("axial-up", "flat", "strap-A", "strap-B"):
                    shape.rotate(App.Vector(), App.Vector(0, 1, 0), -90)
                box = shape.optimalBoundingBox(False, False)
                shape.translate(App.Vector(-box.XMin, -box.YMin, -box.ZMin))
                box = shape.optimalBoundingBox(False, False)
                assert all(
                    x <= lim
                    for x, lim in zip(
                        (box.XLength, box.YLength, box.ZLength), (220, 220, 250)
                    )
                ), (record["name"], box)
                checked = print_mesh(shape, target, "3mf", record["name"])
                pose_note = "Bed oriented " + mode
            exported.append(
                {
                    "name": record["name"],
                    "file": str(target),
                    "sha256": sha(target),
                    "mesh": checked,
                    "orientation": pose_note,
                }
            )
        assert exported
        return {
            "status": "PASS",
            "batch": request["batch"],
            "source_sha256": sha(source),
            "parts": exported,
            "general_self_intersection": "UNRUN",
        }
    raise NotImplementedError(request["phase"])
