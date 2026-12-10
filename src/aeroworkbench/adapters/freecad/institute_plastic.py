"""Native all-plastic interfaces; no force/retention qualification implied."""

import math
from types import FunctionType

from aeroworkbench.domain.engine_printing import (
    CaseModule,
    EnginePrintSpec,
    case_modules,
    flange_radius,
    rear_frame_stations,
    rotor_rows,
    stator_stations,
)
from aeroworkbench.domain.institute_axial import teaching_definition
from aeroworkbench.domain.institute_plastic import (
    LARGE,
    SMALL,
    pin_grip,
    spigot_limits,
)

from . import engine_print_geometry as g
from .host import ensure_main_thread
from .institute_axial import InstituteEngineProxy
from .print_geometry import valid_solid


class PlasticEngineProxy(InstituteEngineProxy):
    def execute(self, obj):
        ensure_main_thread()
        if not 1 <= len(obj.PhysicalParts) <= 1024:
            raise ValueError("All-plastic assembly supports 1-1024 physical parts")

    def onDocumentRestored(self, obj):
        super().onDocumentRestored(obj)
        if obj.ViewObject is not None:
            definitions = obj.Document.getObject("PrintedDefinitions")
            if definitions is not None:
                for prototype in definitions.Group:
                    prototype.ViewObject.Visibility = False
                definitions.ViewObject.Visibility = False


def initialise_view(doc):
    """Style masters once; links retain independent visibility and picking."""
    import json

    from .engine_schematic import COLORS, ensure_engine_view

    ensure_main_thread()
    root = doc.PrintableEngine
    root.ViewObject.Visibility = False
    ensure_engine_view(root, preserve_visibility=True)
    records = json.loads(doc.AeroPrintManifest.ManifestJSON)["parts"]
    assert len(records) == len(doc.PrintedDefinitions.Group)
    for prototype, record in zip(doc.PrintedDefinitions.Group, records):
        prototype.ViewObject.ShapeColor = (
            (0.86, 0.20, 0.52)
            if record["role"] == "fastener"
            else COLORS.get(record["role"], (0.78, 0.59, 0.29))
        )
        prototype.ViewObject.DisplayMode = "Flat Lines"
        prototype.ViewObject.Deviation = 0.5
        prototype.ViewObject.LineWidth = 1.0
        prototype.ViewObject.Visibility = False
    doc.PrintedDefinitions.ViewObject.Visibility = False
    for part in root.PhysicalParts:
        part.ViewObject.Visibility = not (
            part.PrintPart.endswith("-quarter")
            and int(part.Label.rsplit(" ", 1)[-1]) in (1, 2)
        )


def pose(origin, axis, transverse):
    import FreeCAD as App

    a, b = App.Vector(*axis), App.Vector(*transverse)
    c = a.cross(b)
    if abs(a.Length - 1) > 1e-8 or abs(b.Length - 1) > 1e-8 or abs(a.dot(b)) > 1e-8:
        raise ValueError("Connector axes must form an orthonormal frame")
    m = App.Matrix()
    for row, values in enumerate(zip(a, b, c), 1):
        for col, value in enumerate(values, 1):
            setattr(m, f"A{row}{col}", value)
    return App.Placement(App.Vector(*origin), App.Rotation(m))


def pin(grip, small=False):
    import Part

    import FreeCAD as App

    f = SMALL if small else LARGE
    grip = pin_grip(grip)
    head = Part.makeBox(
        f.head_thickness,
        f.head_width,
        f.head_height,
        App.Vector(-f.head_thickness, -f.head_width / 2, -f.head_height / 2),
    )
    body = g.cylinder_x(f.diameter / 2, grip + f.tail)
    flat = Part.makeBox(
        grip + f.tail + 4, 20, 10, App.Vector(-3, -10, -10 - f.head_height / 2)
    )
    body = body.cut(flat)
    slot = Part.makeBox(
        f.slot_length,
        f.diameter + 4,
        f.slot_width,
        App.Vector(grip + 0.2, -f.diameter / 2 - 2, -f.slot_width / 2),
    )
    return valid_solid(head.fuse(body).cut(slot).removeSplitter())


def keeper(small=False, allowance=0.0):
    import Part

    import FreeCAD as App

    f = SMALL if small else LARGE
    length = f.key_half_length
    contact = 1.8 if small else 2.7

    def width(y):
        return f.slot_width - 0.06 * (y + contact) - 0.04 + allowance

    points = [
        App.Vector(-f.key_thickness / 2, y, z)
        for y, z in (
            (-length, -width(-length) / 2),
            (length, -width(length) / 2),
            (length, width(length) / 2),
            (-length, width(-length) / 2),
        )
    ]
    body = Part.Face(Part.makePolygon(points + points[:1])).extrude(
        App.Vector(f.key_thickness, 0, 0)
    )
    tab = Part.makeBox(
        f.key_thickness,
        3.2,
        6 if small else 6.4,
        App.Vector(-f.key_thickness / 2, -length - 3, -3 if small else -3.2),
    )
    return valid_solid(body.fuse(tab).removeSplitter())


def rotor_disk(row, spec):
    import FreeCAD as App

    # Reuse installed, exercised hub construction with the new explicit spacing.
    fn = FunctionType(
        g.rotor_hub.__code__,
        {**g.rotor_hub.__globals__, "rotor_spigot_limits": spigot_limits},
    )
    shape = fn(row, spec)
    half = row.root_length_mm / 2 + spec.axial_clearance_mm
    for i in range(3):
        theta = math.tau * i / 3
        cut = g.cylinder_x(2.2, 2 * half + 2, -half - 1)
        cut.translate(
            App.Vector(
                0,
                0.55 * row.hub_radius_mm * math.cos(theta),
                0.55 * row.hub_radius_mm * math.sin(theta),
            )
        )
        shape = shape.cut(cut)
    return valid_solid(shape.removeSplitter())


def retainer(original, row):
    import FreeCAD as App

    shape = original.copy(True, False)
    for i in range(3):
        theta = math.tau * i / 3
        cut = g.cylinder_x(2.2, 6, -1)
        cut.translate(
            App.Vector(
                0,
                0.55 * row.hub_radius_mm * math.cos(theta),
                0.55 * row.hub_radius_mm * math.sin(theta),
            )
        )
        shape = shape.cut(cut)
    return valid_solid(shape.removeSplitter())


def modules():
    base = EnginePrintSpec()
    n = teaching_definition()["core_nozzle"]
    return (
        *case_modules(base),
        CaseModule(
            "CoreNozzle",
            n["start_mm"] / base.length_mm,
            n["exit_mm"] / base.length_mm,
            n["inlet_radius_mm"],
            n["exit_radius_mm"],
            3.0,
        ),
    )


def bolt_radius(module, at_end):
    if module.name == "CoreNozzle":
        return 0.61 * EnginePrintSpec().radius_mm + 3 + 2.5 + 3
    return flange_radius(EnginePrintSpec(), module, at_end) + 3


def casing(module, spec):
    import Part

    import FreeCAD as App

    x0, x1 = module.start * spec.length_mm, module.end * spec.length_mm
    length, angle = x1 - x0, 89.8
    body = g.cone_x(
        module.inner0 + module.wall_mm,
        module.inner1 + module.wall_mm,
        length,
        x0,
        angle,
    ).cut(g.cone_x(module.inner0, module.inner1, length + 0.002, x0 - 0.001))
    for end in (False, True):
        if end and module.name in ("ExhaustCone", "CoreNozzle"):
            continue
        ri = module.inner1 if end else module.inner0
        r = bolt_radius(module, end)
        start = x1 - 2.4 if end else x0
        outer = ri + module.wall_mm if module.name == "ExhaustCone" else r + 6.5
        flange = g.cylinder_x(outer, 2.4, start, angle).cut(
            g.cylinder_x(ri, 4.4, start - 1)
        )
        if module.name == "ExhaustCone":
            spoke = Part.makeBox(
                2.4, r + 6.5 - ri, 12.4, App.Vector(start, ri - 1, -6.2)
            )
            spoke.rotate(App.Vector(), App.Vector(1, 0, 0), 45)
            flange = flange.fuse(spoke)
        if module.name != "CombustorInner":
            hole = g.cylinder_x(
                2.2 if module.name == "LPCCase" and not end else 3.2, 4.4, start - 1
            )
            hole.translate(App.Vector(0, r / math.sqrt(2), r / math.sqrt(2)))
            flange = flange.cut(hole)
        body = body.fuse(flange)
    if module.name in ("CombustorOuter", "CombustorInner"):
        cases = {m.name: m for m in modules()}
        for x in (x0 + 14 * 1.8, x1 - 14 * 1.8):
            ri = cases["CombustorOuter"].inner_radius(x / spec.length_mm)
            inner = (
                cases["CombustorInner"].inner_radius(x / spec.length_mm)
                + cases["CombustorInner"].wall_mm
            )
            if module.name == "CombustorInner":
                spoke = Part.makeBox(
                    14, ri - 0.6 - inner + 1, 12.4, App.Vector(x - 7, inner - 1, -6.2)
                )
                spoke.rotate(App.Vector(), App.Vector(1, 0, 0), 45)
                body = body.fuse(spoke)
            hole = Part.makeCylinder(
                3.2, ri - inner + 12, App.Vector(x, inner - 5, 0), App.Vector(0, 1, 0)
            )
            hole.rotate(App.Vector(), App.Vector(1, 0, 0), 45)
            body = body.cut(hole)
    body.rotate(App.Vector(), App.Vector(1, 0, 0), 0.1)
    for fraction in (0.25, 0.75):
        x = x0 + length * fraction
        r = (
            module.inner_radius(module.start + (module.end - module.start) * fraction)
            + module.wall_mm
        )
        lug = Part.makeBox(14, 12.5, 4, App.Vector(x - 7, r - 1, 0.2))
        hole = Part.makeCylinder(
            3.2, 6, App.Vector(x, r + 6, -0.8), App.Vector(0, 0, 1)
        )
        lug = lug.cut(hole)
        body = body.fuse(lug)
        other = lug.copy(True, False)
        other.rotate(App.Vector(), App.Vector(0, 1, 1), 180)
        other.translate(App.Vector(2 * x, 0, 0))
        body = body.fuse(other)
    base = EnginePrintSpec()
    turbine = next(m for m in modules() if m.name == "TurbineCase")
    mounts = (
        *stator_stations(base),
        *((None, s, None, turbine) for s in rear_frame_stations(base)),
    )
    for row, station, tip, case in mounts:
        if case.name != module.name:
            continue
        x = station * spec.length_mm
        ri = module.inner_radius(station)
        collar = g.cylinder_x(ri + module.wall_mm + 1, 6, x - 3, angle).cut(
            g.cylinder_x(ri, 8, x - 4)
        )
        collar.rotate(App.Vector(), App.Vector(1, 0, 0), 0.1)
        body = body.fuse(collar)
        groove = g.cylinder_x(ri + 0.8, 2, x - 1).cut(g.cylinder_x(ri - 1, 4, x - 2))
        key = Part.makeBox(2, 1.6, 3.4, App.Vector(x - 1, ri + 0.3, -1.7))
        key.rotate(App.Vector(), App.Vector(1, 0, 0), 45)
        body = body.cut(groove.fuse(key))
    return valid_solid(body.removeSplitter())


def lpc_front_stator(row, station, tip, case, spec):
    import FreeCAD as App

    shape = g.stator_quarter(row, station, tip, case, spec, bearing=True)
    core = next(m for m in modules() if m.name == "LPCCase")
    old_r = flange_radius(EnginePrintSpec(), core, False)
    r = bolt_radius(core, False)
    length = (core.start - station) * spec.length_mm - 0.2 + 0.8
    theta = math.radians(45.1)
    fill = g.cylinder_x(1.71, length, -0.8)
    fill.translate(App.Vector(0, old_r * math.cos(theta), old_r * math.sin(theta)))
    boss = g.cylinder_x(4.8, length, -0.8)
    boss.translate(App.Vector(0, r * math.cos(theta), r * math.sin(theta)))
    hole = g.cylinder_x(2.2, length + 2, -1.8)
    hole.translate(App.Vector(0, r * math.cos(theta), r * math.sin(theta)))
    return valid_solid(shape.fuse(fill).fuse(boss).cut(hole).removeSplitter())


def shafts(spec):
    import Part

    import FreeCAD as App

    base = EnginePrintSpec()
    fan = rotor_rows(base)[0].station * spec.length_mm
    hp_frame, tail_frame = (s * spec.length_mm for s in rear_frame_stations(base))
    lp_start, lp_end = fan - 18, (base.length_mm + 25) * 1.8
    hp_start, hp_end = 0.315 * spec.length_mm, (0.745 * base.length_mm + 12.15) * 1.8
    collar_start, collar_width = hp_frame + 1.7, 8.0
    groove_x = collar_start + collar_width / 2
    values = []
    for tag, start, end, n, diameter, flat, male, male_flat in (
        ("LP", lp_start, lp_end, 4, 8, 3.6, 4, 1.6),
        ("HP", hp_start, hp_end, 2, 18, 8, 14, 6),
    ):
        boundaries = [start + (end - start) * i / n for i in range(n + 1)]
        for i in range(n):
            a, b = boundaries[i], boundaries[i + 1]
            first, last = i == 0, i == n - 1
            shape = g.keyed_cylinder(diameter, b - a - (0 if last else 0.2), a, flat)
            if not last:
                shape = shape.fuse(g.keyed_cylinder(male, 12.1, b - 0.3, male_flat))
            if not first:
                shape = shape.cut(
                    g.keyed_cylinder(male + 0.4, 12.4, a - 0.1, male_flat + 0.2)
                )
            if tag == "LP" and first:
                hole = Part.makeCylinder(
                    2.2, 12, App.Vector(fan - 14, -6, 0), App.Vector(0, 1, 0)
                )
                shape = shape.cut(hole)
            if tag == "LP" and last:
                sleeve = g.cylinder_x(
                    6, lp_end - 8 - (tail_frame + 1.7), tail_frame + 1.7
                )
                handwheel = g.cylinder_x(16.8, 8, lp_end - 8)
                shape = shape.fuse(sleeve).fuse(handwheel)
            if tag == "HP":
                # Preserve the free central LP bore through both coupling halves.
                shape = shape.cut(g.cylinder_x(4.4, b - a + 28, a - 1))
                if first:
                    first_stator = (
                        next(
                            x
                            for r, x, _, _ in stator_stations(base)
                            if r.name == "HPC1"
                        )
                        * spec.length_mm
                    )
                    shape = shape.fuse(
                        g.cylinder_x(11, first_stator - 3.2 - hp_start, hp_start).cut(
                            g.cylinder_x(4.4, first_stator - hp_start + 2, hp_start - 1)
                        )
                    )
                if last:
                    groove = g.cylinder_x(10, 2.0, groove_x - 1).cut(
                        g.cylinder_x(7.6, 4, groove_x - 2)
                    )
                    shape = shape.cut(groove)
            values.append(
                (
                    f"{tag}-shaft-section-{i + 1:02d}",
                    tag.lower(),
                    valid_solid(shape.removeSplitter()),
                    (a, b),
                )
            )
    collar = g.cylinder_x(15, collar_width, collar_start).cut(
        g.keyed_cylinder(18.4, collar_width + 2, collar_start - 1, 8.2)
    )
    rib = g.cylinder_x(15, 1.6, groove_x - 0.8).cut(
        g.cylinder_x(7.8, 3.6, groove_x - 1.8)
    )
    collar = collar.fuse(rib)
    for sign in (-1, 1):
        for z in (-12, 12):
            collar = collar.fuse(
                Part.makeBox(
                    collar_width,
                    6,
                    8,
                    App.Vector(collar_start, 8 if sign == 1 else -14, z - 4),
                )
            )
    for z in (-12, 12):
        hole = Part.makeCylinder(
            2.2, 40, App.Vector(groove_x, -20, z), App.Vector(0, 1, 0)
        )
        collar = collar.cut(hole)
    for sign, name in ((1, "upper"), (-1, "lower")):
        half = Part.makeBox(
            collar_width + 2,
            20,
            40,
            App.Vector(collar_start - 1, 0.2 if sign == 1 else -20.2, -20),
        )
        values.append(
            (
                f"HP-capture-collar-{name}",
                "hp",
                valid_solid(collar.common(half).removeSplitter()),
                None,
            )
        )
    return values, {
        "lp_boundaries": [lp_start + (lp_end - lp_start) * i / 4 for i in range(5)],
        "hp_boundaries": [hp_start + (hp_end - hp_start) * i / 2 for i in range(3)],
        "hp_collar_center": groove_x,
        "lp_end": lp_end,
    }


def closed_cradle(spec, module, fraction):
    import Part

    import FreeCAD as App

    from .engine_drive_geometry import cradle

    x = (module.start + (module.end - module.start) * fraction) * spec.length_mm
    r = module.inner_radius(x / spec.length_mm) + module.wall_mm
    body = cradle(spec, module, fraction)
    # Close the old board-mount holes; no board or purchased screws are needed.
    for sign in (-1, 1):
        for dx in (-8, 8):
            body = body.fuse(
                Part.makeCylinder(
                    2.21,
                    4,
                    App.Vector(x + dx, sign * r * 0.55, -145),
                    App.Vector(0, 0, 1),
                )
            )
    strap = g.cone_x(
        module.inner_radius((x - 4) / spec.length_mm) + module.wall_mm + 4,
        module.inner_radius((x + 4) / spec.length_mm) + module.wall_mm + 4,
        8,
        x - 4,
        270,
    ).cut(
        g.cone_x(
            module.inner_radius((x - 5) / spec.length_mm) + module.wall_mm + 0.25,
            module.inner_radius((x + 5) / spec.length_mm) + module.wall_mm + 0.25,
            10,
            x - 5,
        )
    )
    strap.rotate(App.Vector(), App.Vector(1, 0, 0), 315)
    joints = []
    for sign in (-1, 1):
        y, z = sign * (r + 6) / math.sqrt(2), -(r + 6) / math.sqrt(2)
        lower = g.cylinder_x(6, 6, x - 6)
        upper = g.cylinder_x(6, 6, x + 0.4)
        lower.translate(App.Vector(0, y, z))
        upper.translate(App.Vector(0, y, z))
        lower_clear = g.cylinder_x(6.2, 6.4, x - 6.2)
        upper_clear = g.cylinder_x(6.2, 6.4, x + 0.2)
        lower_clear.translate(App.Vector(0, y, z))
        upper_clear.translate(App.Vector(0, y, z))
        hole = g.cylinder_x(3.2, 15, x - 7)
        hole.translate(App.Vector(0, y, z))
        body = body.fuse(lower).cut(upper_clear).cut(hole)
        strap = strap.fuse(upper).cut(lower_clear).cut(hole)
        joints.append(((x - 6.2, y, z), 12.8))
    return (
        relieve_cradle(body.removeSplitter(), spec, module, fraction),
        relieve_cradle(strap.removeSplitter(), spec, module, fraction),
        joints,
    )


def fit_block(diameter, clearance):
    import Part

    import FreeCAD as App

    length = 7.2 if diameter == 4 else 8.4
    block = Part.makeBox(length, 16, 16, App.Vector(0, -8, -8))
    return valid_solid(
        block.cut(
            g.cylinder_x((diameter + clearance) / 2, length + 2, -1)
        ).removeSplitter()
    )


def split_strap(strap, spec, module, fraction):
    """Two 135deg halves fit the bed; a third printed pin closes their top lap."""
    import Part

    import FreeCAD as App

    x = (module.start + (module.end - module.start) * fraction) * spec.length_mm
    r = module.inner_radius(x / spec.length_mm) + module.wall_mm
    positive = Part.makeBox(40, 300, 400, App.Vector(x - 20, 0, -200))
    negative = Part.makeBox(40, 300, 400, App.Vector(x - 20, -300, -200))
    a = strap.common(positive)
    b = strap.common(negative)
    lower = g.cylinder_x(6, 6, x - 6)
    lower.translate(App.Vector(0, 0, r + 6))
    upper = g.cylinder_x(6, 6, x + 0.4)
    upper.translate(App.Vector(0, 0, r + 6))
    lc = g.cylinder_x(6.2, 6.4, x - 6.2)
    lc.translate(App.Vector(0, 0, r + 6))
    uc = g.cylinder_x(6.2, 6.4, x + 0.2)
    uc.translate(App.Vector(0, 0, r + 6))
    hole = g.cylinder_x(3.2, 15, x - 7)
    hole.translate(App.Vector(0, 0, r + 6))
    a = a.fuse(lower).cut(uc).cut(hole)
    b = b.fuse(upper).cut(lc).cut(hole)
    return (
        relieve_cradle(a.removeSplitter(), spec, module, fraction),
        relieve_cradle(b.removeSplitter(), spec, module, fraction),
        ((x - 6.2, 0, r + 6), 12.8),
    )


def relieve_spinner(shape):
    """Head clearance in the non-load-bearing spinner's inner spoke corner."""
    import Part

    import FreeCAD as App

    fan = rotor_rows(EnginePrintSpec())[0].station * EnginePrintSpec().length_mm
    relief = Part.makeBox(4, 2.5, 7.8, App.Vector(fan - 16, -10.5, -3.9))
    return valid_solid(shape.cut(relief).removeSplitter())


def relieve_cradle(shape, spec, module, fraction):
    """Maintain 0.5mm radial clearance through the ears on tapered casings."""
    x = (module.start + (module.end - module.start) * fraction) * spec.length_mm
    a = module.inner_radius((x - 8) / spec.length_mm) + module.wall_mm + 0.5
    b = module.inner_radius((x + 8) / spec.length_mm) + module.wall_mm + 0.5
    return valid_solid(shape.cut(g.cone_x(a, b, 16, x - 8)).removeSplitter())


def set_case_visibility(doc, complete):
    """Cutaway hides stationary locks/straps with removed housing quarters."""
    ensure_main_thread()
    for part in doc.PrintableEngine.PhysicalParts:
        if part.PrintPart.endswith("-quarter"):
            part.ViewObject.Visibility = bool(
                complete or int(part.Label.rsplit(" ", 1)[-1]) not in (1, 2)
            )
        elif "-strap-" in part.PrintPart or (
            part.PrintPart.startswith(("Pin4-", "Pin6-", "Keeper"))
            and part.MotionGroup == "fixed"
        ):
            part.ViewObject.Visibility = bool(complete)


def install_revision(doc, source, accepted, backup, target, prepare_live=None):
    """Guarded same-project v2->v3 swap with an immutable v2 preservation copy."""
    import hashlib
    import json
    from pathlib import Path

    import FreeCADGui as Gui

    import FreeCAD as App
    from aeroworkbench.domain.model import Project
    from aeroworkbench.domain.private_jet_kit import (
        DOCUMENT_NAME,
        INITIAL_REVISION,
        PROJECT_ID,
        TERMINAL_ID,
    )

    from . import project_terminals
    from .execution import native_command
    from .workspace import current_workspace
    from .workspace_document import _reference_budget

    ensure_main_thread()
    manager = project_terminals._manager
    if (
        App.ActiveDocument is not doc
        or doc.Name != DOCUMENT_NAME
        or manager is None
        or manager.context().key != TERMINAL_ID
    ):
        raise ValueError(
            "Reinspect the original project and its terminal before installing"
        )
    marker = doc.getObject("AeroInstituteKit")
    if (
        marker is None
        or json.loads(marker.DefinitionJSON)["revision"] != "axial-institute-v2"
        or len(doc.PrintableEngine.PhysicalParts) != 434
    ):
        raise ValueError("The preserved v2 engine is required for this installation")
    metadata = doc.AeroProject.ProjectJSON
    project = Project.from_json(metadata)
    if project.id != PROJECT_ID or project.geometry.id != INITIAL_REVISION:
        raise ValueError("Original project metadata changed")
    if (
        accepted.get("status") != "PASS"
        or accepted.get("parts") != 780
        or accepted.get("static_collision_batches") != 32
        or accepted.get("mesh_designs") != 138
    ):
        raise ValueError("Complete native/mesh/collision evidence is required")
    if (
        hashlib.sha256(Path(source).read_bytes()).hexdigest()
        != accepted["source_sha256"]
    ):
        raise ValueError("Accepted source changed")
    if Path(backup).exists() or Path(target).exists():
        raise ValueError("Fresh backup/target paths required")
    workspace = current_workspace()
    panel = manager.sessions[TERMINAL_ID][1]
    terminal = panel.terminal
    pids = (terminal.value("pid"), terminal.value("foreground"))
    with native_command(), _reference_budget():
        if prepare_live is not None:
            prepare_live(workspace)
        workspace.motion_controls.close()
        workspace.airflow_controls.close()
        workspace.exploded_view.clear()
        Gui.Selection.clearSelection()
        Path(backup).parent.mkdir(parents=True, exist_ok=True)
        doc.saveCopy(str(backup))
        root = doc.PrintableEngine
        owned = tuple(root.OwnedFeatures)
        doc.openTransaction("All-plastic axial teaching engine revision3")
        try:
            root.PhysicalParts = []
            root.OwnedFeatures = []
            for obj in owned:
                doc.removeObject(obj.Name)
            for name in ("PrintableEngine", "AeroInstituteKit", "AeroPrintManifest"):
                doc.removeObject(name)
            doc.mergeProject(str(source))
            doc.recompute()
            parts = tuple(doc.PrintableEngine.PhysicalParts)
            assert len(parts) == 780 and len(doc.PrintedDefinitions.Group) == 138
            assert doc.PrintableEngine.Shape.isNull()
            assert all(
                o.TypeId == "App::Link" and o.LinkedObject.Document is doc
                for o in parts
            )
            assert doc.AeroProject.ProjectJSON == metadata
            initialise_view(doc)
            set_case_visibility(doc, False)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        doc.Label = "Aviation Institute - All-Plastic Engine v3"
        doc.saveAs(str(target))
        assert manager.context().key == TERMINAL_ID and panel.terminal is terminal
        assert (terminal.value("pid"), terminal.value("foreground")) == pids
        manager.context_file(manager.context())
    return {
        "status": "PASS",
        "kind": "actual same-project all-plastic installation",
        "parts": 780,
        "self_contained_print_definitions": 138,
        "source_sha256": accepted["source_sha256"],
        "project_metadata_preserved": doc.AeroProject.ProjectJSON == metadata,
        "same_terminal_id": TERMINAL_ID,
        "original_shell_pid": pids[0],
        "original_foreground_pid": pids[1],
        "backup": str(backup),
        "target": str(target),
        "duplicate_aggregate_shape": False,
    }
