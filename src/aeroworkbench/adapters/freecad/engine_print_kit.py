"""Derived original engine kit: individual printable solids and assembly instances.

This adapter deliberately does not register an OEM or manufacturing-qualified
recipe. Native checks and physical acceptance are separate manifest fields.
"""

import json
from dataclasses import dataclass

from aeroworkbench.domain.engine_printing import (
    EnginePrintSpec,
    case_modules,
    rear_frame_stations,
    rotor_rows,
    stator_stations,
)

from . import engine_drive_geometry as drive
from . import engine_print_geometry as g
from .host import ensure_main_thread
from .print_geometry import valid_solid


@dataclass
class KitPart:
    name: str
    role: str
    shape: object
    placements: tuple
    print_pose: str = "axial-up"
    note: str = ""


class PrintableEngineProxy:
    """Persisted derived snapshot; no independent recipe/history identity."""

    def execute(self, obj):
        import Part

        ensure_main_thread()
        obj.Shape = Part.makeCompound([p.Shape for p in obj.PhysicalParts])

    def onDocumentRestored(self, obj):
        from .engine_schematic import ensure_engine_view

        if obj.ViewObject is not None:
            obj.ViewObject.Visibility = False
        ensure_engine_view(obj, preserve_visibility=True)

    def dumps(self):
        return None

    def loads(self, state):
        return None


def build_parts(spec=None, progress=lambda name: None):
    """Build one solid per unique part; placements encode quantities explicitly."""
    ensure_main_thread()
    import FreeCAD as App

    spec = spec or EnginePrintSpec()
    parts = []
    interfaces = []
    stators = stator_stations(spec)
    turbine_case = next(m for m in case_modules(spec) if m.name == "TurbineCase")
    frames = (
        ("HP-rear-bearing", 0.745 + 5.6 / spec.length_mm, 9.3),
        ("LP-tail-bearing", rear_frame_stations(spec)[1], 4.3),
    )
    case_mounts = stators + tuple((None, x, None, turbine_case) for _, x, _ in frames)
    axis = App.Vector(1, 0, 0)

    def placements(x=0, count=1, offset=0):
        return tuple(
            App.Placement(
                App.Vector(x, 0, 0), App.Rotation(axis, offset + i * 360 / count)
            )
            for i in range(count)
        )

    def add(name, role, shape, poses=None, print_pose="axial-up", note=""):
        progress(name)
        parts.append(
            KitPart(
                name, role, valid_solid(shape), poses or placements(), print_pose, note
            )
        )
        return shape

    for row in rotor_rows(spec):
        progress(row.name)
        b, h, r = (
            g.blade(row, spec),
            g.rotor_hub(row, spec),
            g.retaining_ring(row, spec),
        )
        check = g.validate_fan_interface(b, h, row, spec)
        check.update(row=row.name)
        interfaces.append(check)
        x = row.station * spec.length_mm
        add(
            row.name + "-blade",
            row.role,
            b,
            placements(x, row.blade_count),
            "radial-up",
        )
        add(row.name + "-disk", row.role, h, placements(x))
        thickness = 2.4 if row.role == "fan" else 1.6
        half = row.root_length_mm / 2 + spec.axial_clearance_mm
        add(
            row.name + "-retainer",
            row.role,
            r,
            placements(x - half - thickness) + placements(x + half),
            note=(
                "Three M3 through fasteners per disk; blades slide axially "
                "before both rings are fitted."
            ),
        )
    for row, station, tip, casing in stators:
        shape = g.stator_quarter(
            row, station, tip, casing, spec, bearing=row.name in ("LPC1", "HPC1")
        )
        add(
            row.name + "-stator-quarter",
            "case",
            shape,
            placements(station * spec.length_mm, 4),
            note="Four quarters; rim seats in case groove, key at quadrant centre.",
        )
    for module in case_modules(spec):
        add(
            module.name + "-quarter",
            module.role,
            g.case_quarter(module, spec, case_mounts),
            placements(0, 4),
        )
    for name, x, inner in frames:
        shape = g.bearing_frame_quarter(spec, x, inner, turbine_case.inner_radius(x))
        add(name + "-quarter", "case", shape, placements(x * spec.length_mm, 4))
    for name, mod, fraction in (
        ("Front-display-stand", "FanCase", 0.12),
        (
            "Rear-display-stand",
            "TurbineCase",
            (
                next(r.station for r in rotor_rows(spec) if r.name == "LPT2")
                - turbine_case.start
            )
            / (turbine_case.end - turbine_case.start),
        ),
    ):
        module = next(m for m in case_modules(spec) if m.name == mod)
        add(
            name,
            "case",
            drive.cradle(spec, module, fraction),
            print_pose="horizontal",
            note=".25mm nominal saddle clearance; M4 board-mount holes.",
        )
    drive_x = spec.length_mm + 13
    add(
        "Driven-pulley-2-to-1",
        "shaft",
        g.pulley(spec, 8, 16, 3.6),
        placements(drive_x),
        note=(
            "16mm nominal belt pitch radius. 2.5mm M3 tap pilot; "
            "physical thread test pending."
        ),
    )
    motor_pose = App.Placement(App.Vector(drive_x, -60, -80), App.Rotation())
    add(
        "Motor-pulley-4mm-D",
        "shaft",
        g.pulley(spec, 4, 8, 1.6),
        (motor_pose,),
        note="Reference motor shaft:4mm D. 8mm nominal belt pitch radius.",
    )
    for upper in (False, True):
        add(
            "Motor-clamp-" + ("cap" if upper else "base"),
            "case",
            drive.motor_clamp(spec, upper=upper),
            print_pose="horizontal",
            note=(
                "Assumed25mm cylindrical motor housing,25.5mm cradle; "
                "measure actual motor."
            ),
        )
    for name, shape in zip(("LP-shaft-front", "LP-shaft-rear"), g.lp_shafts(spec)):
        add(
            name,
            "shaft",
            shape,
            print_pose="horizontal",
            note=(
                "Display prototype. Printed shaft/coupling strength "
                "and runout unmeasured."
            ),
        )
    add("HP-hollow-shaft", "shaft", g.hp_shaft(spec), print_pose="horizontal")
    add(
        "HP-rear-locking-collar",
        "shaft",
        g.hp_locking_collar(spec),
        note="1.6mm M2 tap pilot; manual fit and thread test pending.",
    )
    add("LP-tail-drive-sleeve", "shaft", g.tail_drive_sleeve(spec))
    add(
        "Spinner-removable",
        "fan",
        g.spinner(spec),
        note=(
            "Rear D-boss and three spokes; fit before fan. "
            "Cover does not retain blades."
        ),
    )
    for name, shape in g.fit_coupons(spec):
        add(
            name,
            "coupon",
            shape,
            (),
            "radial-up" if name.endswith("male") else "axial-up",
            "Calibration sample, excluded from engine assembly.",
        )
        parts[-1].placements = ()
    return parts, interfaces


def create_assembly(doc, parts, spec, manifest):
    ensure_main_thread()
    import FreeCAD as App

    from .engine_schematic import COLORS, ensure_engine_view

    root = doc.addObject("PartDesign::FeaturePython", "PrintableEngine")
    root.Label = "Modular engine — original FDM display kit"
    root.addProperty("App::PropertyLinkList", "PhysicalParts", "Print kit")
    root.addProperty("App::PropertyLinkList", "OwnedFeatures", "Print kit")
    root.addProperty("App::PropertyString", "ModelRole", "Print kit")
    root.ModelRole = "engine"
    root.Proxy = PrintableEngineProxy()
    objects = []
    for index, p in enumerate(parts):
        for n, pose in enumerate(p.placements, 1):
            obj = doc.addObject("Part::Feature", f"Kit{index:03d}_{n:02d}")
            obj.Label = f"{p.name} {n:02d}"
            obj.Shape = p.shape.copy(True, False)
            box = p.shape.optimalBoundingBox(False, False)
            obj.addProperty("App::PropertyFloat", "RadialMaximum", "Print kit")
            obj.RadialMaximum = (
                max(abs(box.YMin), abs(box.YMax)) ** 2
                + max(abs(box.ZMin), abs(box.ZMax)) ** 2
            ) ** 0.5
            obj.Placement = pose.multiply(p.shape.Placement)
            for name, value in (
                ("ModelRole", p.role),
                ("PrintPart", p.name),
                ("AssemblyNote", p.note),
            ):
                obj.addProperty("App::PropertyString", name, "Print kit")
                setattr(obj, name, value)
            if App.GuiUp:
                obj.ViewObject.ShapeColor = COLORS.get(p.role, (0.7, 0.7, 0.7))
                obj.ViewObject.DisplayMode = "Flat Lines"
                obj.ViewObject.LineWidth = 1.0
                obj.ViewObject.Deviation = 0.25
            objects.append(obj)
    root.PhysicalParts = objects
    root.OwnedFeatures = objects
    receipt = doc.addObject("App::FeaturePython", "AeroPrintManifest")
    receipt.addProperty("App::PropertyString", "ManifestJSON", "Print kit")
    receipt.ManifestJSON = json.dumps(manifest, sort_keys=True)
    receipt.setEditorMode("ManifestJSON", 1)
    doc.recompute()
    if App.GuiUp:
        root.ViewObject.Visibility = False
    ensure_engine_view(root, preserve_visibility=True)
    if App.GuiUp:
        root.ViewObject.Visibility = False
        for o in objects:
            o.ViewObject.Visibility = True
            # Leave one quadrant open so blades and roots remain visible.
            if o.PrintPart.endswith("-quarter") and o.Label.endswith("01"):
                o.ViewObject.Visibility = False
    return root


def initialise_print_view(doc):
    """Apply a first GUI view to a snapshot written by the console host."""
    ensure_main_thread()
    from .engine_schematic import COLORS, ensure_engine_view

    root = doc.PrintableEngine
    root.ViewObject.Visibility = False
    ensure_engine_view(root, preserve_visibility=True)
    for obj in root.PhysicalParts:
        obj.ViewObject.ShapeColor = COLORS.get(obj.ModelRole, (0.7, 0.7, 0.7))
        obj.ViewObject.DisplayMode = "Flat Lines"
        obj.ViewObject.Deviation = 0.25
        obj.ViewObject.LineWidth = 1.0
        obj.ViewObject.Visibility = not (
            obj.PrintPart.endswith("-quarter") and obj.Label.endswith("01")
        )


def check_assembly_intersections(objects, spec, progress=lambda name: None):
    """AABB and analytic radial clearance, then exact common for remaining pairs.

    Repeated blade/rotor interfaces are checked on their prototype before this
    pass. Identical relative rotations share an exact-common result.
    """
    import math

    boxes = [o.Shape.optimalBoundingBox(False, False) for o in objects]
    modules = {m.name + "-quarter": m for m in case_modules(spec)}
    rows = {r.name: r for r in rotor_rows(spec)}
    stators = stator_stations(spec)
    candidates = 0
    analytic = 0
    repeated = 0
    checked = 0
    collisions = []
    cache = {}

    def case_inner(module, lo, hi):
        a, b = module.start * spec.length_mm, module.end * spec.length_mm
        lower = (
            min(
                module.inner_radius(max(a, min(b, x)) / spec.length_mm)
                for x in (lo, hi)
            )
            - 0.005
        )
        for x, r in ((a, module.inner0), (b - 2.4, module.inner1)):
            if x <= hi and x + 2.4 >= lo:
                lower = min(lower, r)
        for _, station, _, casing in stators:
            x = station * spec.length_mm
            if casing.name == module.name and x - 3 <= hi and x + 3 >= lo:
                lower = min(lower, module.inner_radius(station))
        return lower

    for i, a in enumerate(objects):
        aa = boxes[i]
        for j, b in enumerate(objects[:i]):
            bb = boxes[j]
            if any(
                min(getattr(aa, k + "Max"), getattr(bb, k + "Max"))
                - max(getattr(aa, k + "Min"), getattr(bb, k + "Min"))
                <= 1e-6
                for k in ("X", "Y", "Z")
            ):
                continue
            candidates += 1
            an, bn = a.PrintPart, b.PrintPart
            ra, rb = an.split("-")[0], bn.split("-")[0]
            if (
                ra in rows
                and ra == rb
                and an.rsplit("-", 1)[-1] in ("blade", "disk", "retainer")
                and bn.rsplit("-", 1)[-1] in ("blade", "disk", "retainer")
            ):
                repeated += 1
                continue
            blade, case = (a, b) if an.endswith("-blade") else (b, a)
            if blade.PrintPart.endswith("-blade") and case.PrintPart in modules:
                box = boxes[i] if blade is a else boxes[j]
                if blade.RadialMaximum + 0.001 < case_inner(
                    modules[case.PrintPart], box.XMin, box.XMax
                ):
                    analytic += 1
                    continue
            # Rotation about the common X axis leaves common volume invariant.
            angle = round(
                math.degrees(
                    a.Placement.Rotation.Angle * a.Placement.Rotation.Axis.x
                    - b.Placement.Rotation.Angle * b.Placement.Rotation.Axis.x
                )
                % 360,
                6,
            )
            key = (
                an,
                bn,
                round(a.Placement.Base.x, 6),
                round(b.Placement.Base.x, 6),
                angle,
            )
            if key in cache:
                volume = cache[key]
            else:
                volume = a.Shape.common(b.Shape).Volume
                cache[key] = volume
                checked += 1
            if volume > 1e-5:
                collisions.append(
                    {"first": a.Label, "second": b.Label, "volume_mm3": volume}
                )
        if i % 25 == 0:
            progress(str(i))
    return {
        "candidate_pairs": candidates,
        "exact_common_checks": checked,
        "analytic_radial_clearance_pairs": analytic,
        "validated_rotor_repeat_pairs": repeated,
        "collisions": collisions,
        "tolerance_mm3": 1e-5,
    }
