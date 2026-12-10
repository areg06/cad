"""Candidate separate-part trainer geometry; native acceptance is mandatory.

No operational engine capability. Never invoked implicitly by opening a project.
"""

import hashlib
import math
import time
from pathlib import Path

from aeroworkbench.domain.private_jet_kit import (
    CASES,
    DOCUMENT_NAME,
    FRAMES,
    INITIAL_REVISION,
    PROJECT_ID,
    TERMINAL_ID,
    TrainerSpec,
    catalogue,
    rows,
)

from . import engine_print_geometry as g
from .host import ensure_main_thread
from .print_geometry import bounds, valid_solid


def _ring(outer, inner, length, x=0, angle=360):
    return valid_solid(
        g.cylinder_x(outer, length, x, angle)
        .cut(g.cylinder_x(inner, length + 2, x - 1))
        .removeSplitter()
    )


def _half(shape):
    import Part

    import FreeCAD as App

    return valid_solid(
        shape.common(
            Part.makeBox(500, 240, 120, App.Vector(-50, -120, 0.1))
        ).removeSplitter()
    )


def _radial_hole(shape, x, outer, *, captured_nut=True, pocket_depth=3):
    """M3 clearance plus external hex pocket; screw bears against shaft D flat."""
    import Part

    import FreeCAD as App

    hole = Part.makeCylinder(1.7, outer + 2, App.Vector(x, 0, 0), App.Vector(0, 1, 0))
    if captured_nut:
        points = [
            App.Vector(
                x + 3.25 * math.cos(i * math.tau / 6),
                outer - pocket_depth,
                3.25 * math.sin(i * math.tau / 6),
            )
            for i in range(6)
        ]
        nut = Part.Face(Part.makePolygon(points + points[:1])).extrude(
            App.Vector(0, pocket_depth + 1, 0)
        )
        hole = hole.fuse(nut)
    return valid_solid(shape.cut(hole).removeSplitter())


def _collar(diameter, flat, outer):
    return _radial_hole(
        valid_solid(
            g.cylinder_x(outer, 7).cut(
                g.keyed_cylinder(diameter + 0.4, 9, -1, flat + 0.2)
            )
        ),
        3.5,
        outer,
        pocket_depth=3.4,
    )


def _disc(row, spec):
    import Part

    import FreeCAD as App
    from aeroworkbench.domain.engine_printing import row_root_polygon

    length = row.root_length_mm + 2 * spec.axial_clearance_mm
    lp = row.role != "hpt"
    body = g.cylinder_x(row.hub_radius_mm, length, -length / 2)
    body = body.cut(
        g.keyed_cylinder(
            8.4 if lp else 18.4, length + 2, -length / 2 - 1, 3.8 if lp else 8.2
        )
    )
    slot = g.prism_x(
        row_root_polygon(
            row,
            clearance=spec.width_clearance_mm,
            floor_clearance=spec.axial_clearance_mm,
        ),
        -length / 2 - 1,
        length + 2,
    )
    cuts = []
    for i in range(row.blade_count):
        cut = slot.copy(True, False)
        cut.rotate(App.Vector(), App.Vector(1, 0, 0), i * 360 / row.blade_count)
        cuts.append(cut)
    for i in range(3):
        t = i * math.tau / 3
        hole = g.cylinder_x(1.7, length + 2, -length / 2 - 1)
        hole.translate(
            App.Vector(
                0,
                row.hub_radius_mm * 0.55 * math.cos(t),
                row.hub_radius_mm * 0.55 * math.sin(t),
            )
        )
        cuts.append(hole)
    return valid_solid(body.cut(Part.makeCompound(cuts)).removeSplitter())


def _case(start, end, spec):
    import Part

    import FreeCAD as App

    body = _ring(88.4, 84, end - start, start)
    for x in (start, end - 3):
        body = body.fuse(_ring(95, 84, 3, x))
    for _, station, _, _, _ in FRAMES:
        if station + 2.2 > start and station - 2.2 < end:
            body = body.cut(g.cylinder_x(85.2, 4.4, station - 2.2))
            for z in (84.7, -86.6):
                body = body.cut(
                    Part.makeBox(4.4, 4.4, 1.9, App.Vector(station - 2.2, -2.2, z))
                )
    # Combustor's two support lips locate in dedicated grooves.
    for station in (152.5, 192.5):
        if start < station < end:
            body = body.cut(g.cylinder_x(85.2, 3.4, station - 1.7))
    for x in (start + 14, end - 14):
        for sign in (-1, 1):
            y = sign * 96
            lug = Part.makeBox(10, 16, 6, App.Vector(x - 5, y - 8, -3))
            # Deep enough overlap to connect the lug to the cylindrical wall.
            bridge = Part.makeBox(
                10, 14, 6, App.Vector(x - 5, 84 if sign == 1 else -98, -3)
            )
            body = body.fuse(lug).fuse(bridge)
            hole = Part.makeCylinder(1.7, 10, App.Vector(x, y, -5), App.Vector(0, 0, 1))
            body = body.cut(hole)
    for x in (start - 1, end - 4):
        for i in range(4):
            t = math.pi / 4 + i * math.pi / 2
            hole = g.cylinder_x(1.7, 5, x)
            hole.translate(App.Vector(0, 90 * math.cos(t), 90 * math.sin(t)))
            body = body.cut(hole)
    # Seam lugs are fused after the initial shell grooves. Recut their inner
    # ends so a lug cannot fill a stationary half-ring's seating clearance.
    for _, station, _, _, _ in FRAMES:
        if station + 2.2 > start and station - 2.2 < end:
            body = body.cut(g.cylinder_x(85.2, 4.4, station - 2.2))
            for z in (84.7, -86.6):
                body = body.cut(
                    Part.makeBox(4.4, 4.4, 1.9, App.Vector(station - 2.2, -2.2, z))
                )
    for station in (152.5, 192.5):
        if start < station < end:
            body = body.cut(g.cylinder_x(85.2, 3.4, station - 1.7))
    return _half(body.removeSplitter())


def _frame(clearance, tip, bearing):
    import Part

    import FreeCAD as App

    inner = clearance + (4 if bearing else 2.4)
    shape = _ring(84.9, 81.8, 4)
    shape = shape.fuse(_ring(inner, clearance, 4))
    if tip:
        shape = shape.fuse(_ring(tip + 2.4, tip, 4))
    shape = shape.fuse(Part.makeBox(4, 4, 2.2, App.Vector(0, -2, 84)))
    # Wide support webs are separated from the narrow schematic airfoil vanes.
    for i in range(8):
        web = Part.makeBox(4, 84 - inner + 0.5, 2.0, App.Vector(0, inner - 0.3, -1))
        web.rotate(App.Vector(), App.Vector(1, 0, 0), 22.5 + i * 45)
        shape = shape.fuse(web)
    if tip:
        for i in range(16):
            web = Part.makeBox(
                4, tip - inner + 0.6, 1.6, App.Vector(0, inner - 0.3, -0.8)
            )
            web.rotate(App.Vector(), App.Vector(1, 0, 0), 11.25 + i * 22.5)
            shape = shape.fuse(web)
    return _half(shape.removeSplitter())


def _impeller():
    shape = g.cylinder_x(45, 3, 119).fuse(g.cylinder_x(14, 12, 119))
    for i in range(12):
        outline = []
        for side, indices in ((1, range(10)), (-1, range(9, -1, -1))):
            for k in indices:
                r = 13.5 + 31.5 * k / 9
                t = i * math.tau / 12 + 0.5 * (k / 9) ** 1.5 + side * 0.9 / r
                outline.append((r * math.cos(t), r * math.sin(t)))
        shape = shape.fuse(g.prism_x(outline, 121.8, 10))
    return valid_solid(shape.cut(g.keyed_cylinder(18.4, 22, 112, 8.2)).removeSplitter())


def _combustor():
    import Part

    import FreeCAD as App

    shape = _ring(55, 52.6, 43, 151).fuse(_ring(29.4, 27, 43, 151))
    for x in (151, 191):
        shape = shape.fuse(_ring(55, 27, 3, x))
        # Two semicircular support lips are independent of the outer casing.
        shape = shape.fuse(_ring(84.9, 81.8, 3, x))
        for t in (45, 135, 225, 315):
            spoke = Part.makeBox(3, 30, 2.4, App.Vector(x, 54, -1.2))
            spoke.rotate(App.Vector(), App.Vector(1, 0, 0), t)
            shape = shape.fuse(spoke)
    for x in (163, 177, 187):
        for i in range(12):
            t = (15 + i * 30) * math.pi / 180
            direction = App.Vector(0, math.cos(t), math.sin(t))
            shape = shape.cut(
                Part.makeCylinder(
                    2, 12, App.Vector(x, 48 * math.cos(t), 48 * math.sin(t)), direction
                )
            )
    return _half(shape.removeSplitter())


def build(spec=None, checkpoint=lambda name: None):
    """Return candidate native solids and real assembly placements, never fused."""
    ensure_main_thread()
    import Part

    import FreeCAD as App

    spec = spec or TrainerSpec()
    definitions = {p.name: p for p in catalogue(spec)}
    result = []
    axis = App.Vector(1, 0, 0)

    def poses(x=0, count=1):
        return [
            App.Placement(App.Vector(x, 0, 0), App.Rotation(axis, i * 360 / count))
            for i in range(count)
        ]

    def add(name, shape, placements=None, orientation="axial-up"):
        checkpoint(name)
        definition = definitions[name]
        placements = placements if placements is not None else poses()
        if definition.coupon:
            placements = []
        elif len(placements) != definition.quantity:
            raise ValueError(f"Quantity differs from catalogue: {name}")
        result.append(
            {
                "definition": definition,
                "shape": valid_solid(shape),
                "placements": placements,
                "orientation": orientation,
            }
        )

    for row in rows(spec):
        checkpoint(row.name)
        x = row.station * spec.length_mm
        add(
            row.name + "-blade",
            g.blade(row, spec),
            poses(x, row.blade_count),
            "radial-up",
        )
        add(row.name + "-disc", _disc(row, spec), poses(x))
        t = 2.4 if row.role == "fan" else 1.6
        half = row.root_length_mm / 2 + spec.axial_clearance_mm
        add(
            row.name + "-retainer",
            g.retaining_ring(row, spec),
            poses(x - half - t) + poses(x + half),
        )
    add("Centrifugal-impeller", _impeller())
    front = g.keyed_cylinder(8, 80, 16, 3.6).fuse(
        g.keyed_cylinder(4.8, 12.0, 95.9, 2.1)
    )
    rear = g.keyed_cylinder(8, 213.6, 96.4, 3.6).cut(
        g.keyed_cylinder(5.2, 12.0, 96.3, 2.3)
    )
    # The x102 cross bolt joins the shafts before the hollow HP spool is fitted.
    cross = Part.makeCylinder(1.7, 14, App.Vector(102, 0, -7), App.Vector(0, 0, 1))
    add("LP-shaft-front", front.cut(cross).removeSplitter(), orientation="horizontal")
    add("LP-shaft-rear", rear.cut(cross).removeSplitter(), orientation="horizontal")
    hp = g.keyed_cylinder(18, 130, 104, 8.0).cut(g.cylinder_x(4.4, 132, 103))
    add("HP-hollow-shaft", hp.removeSplitter(), orientation="horizontal")
    lp_positions = (43.8, 67.2, 86, 235.2, 254, 265.2, 284)
    hp_positions = (112, 132.2, 200.2, 219)
    add(
        "LP-locking-collar",
        _collar(8, 3.6, 10),
        [p for x in lp_positions for p in poses(x)],
    )
    add(
        "HP-locking-collar",
        _collar(18, 8, 15),
        [p for x in hp_positions for p in poses(x)],
    )
    spinner = g.cone_x(4, 24, 16, 0).fuse(g.cylinder_x(10, 10, 15.8))
    spinner = spinner.cut(g.keyed_cylinder(8.4, 11, 15.5, 3.8))
    add("Spinner", _radial_hole(valid_solid(spinner.removeSplitter()), 19.5, 10))
    for name, start, end in CASES:
        add(name, _case(start, end, spec), poses(0, 2), "seam-down")
    for name, station, bore, tip, bearing in FRAMES:
        add(name, _frame(bore, tip, bearing), poses(station - 2, 2))
    add("Folded-annular-combustor-half", _combustor(), poses(0, 2), "seam-down")
    slinger = _ring(18, 9.2, 7)
    slinger = slinger.cut(g.keyed_cylinder(18.4, 9, -1, 8.2))
    add("Fuel-slinger-demonstrator", _radial_hole(slinger, 3.5, 18), poses(144))
    stand = Part.makeBox(36, 208, 20, App.Vector(0, -104, -113))
    stand = stand.fuse(Part.makeBox(28, 170, 32, App.Vector(4, -85, -101)))
    stand = valid_solid(stand.cut(g.cylinder_x(88.8, 38, -1)).removeSplitter())
    add("Display-cradle", stand, poses(28) + poses(280), "feet-down")
    coupons = g.fit_coupons(spec)
    for (old_name, shape), new_name in zip(
        coupons,
        (
            "Dovetail-test-male",
            "Dovetail-test-socket-0.3",
            "Dovetail-test-socket-0.4",
            "Dovetail-test-socket-0.5",
        ),
    ):
        add(new_name, shape, orientation="axial-up")
    gauge = Part.makeBox(7, 70, 28, App.Vector(0, 0, -14))
    for shape, y in (
        (g.keyed_cylinder(8.4, 9, -1, 3.8), 10),
        (g.cylinder_x(4.4, 9, -1), 28),
        (g.keyed_cylinder(18.4, 9, -1, 8.2), 52),
    ):
        shape.translate(App.Vector(0, y, 0))
        gauge = gauge.cut(shape)
    add("Shaft-fit-gauge", gauge.removeSplitter())
    if {p["definition"].name for p in result} != set(definitions):
        raise ValueError("Geometry does not cover catalogue")
    return result


def bed_shape(part):
    import FreeCAD as App

    shape = part["shape"].copy(True, False)
    orientation = part["orientation"]
    if orientation == "axial-up":
        shape.rotate(App.Vector(), App.Vector(0, 1, 0), -90)
    elif orientation == "radial-up":
        shape.rotate(App.Vector(), App.Vector(1, 0, 0), 90)
    box = shape.optimalBoundingBox(False, False)
    shape.translate(App.Vector(-box.XMin, -box.YMin, -box.ZMin))
    measured = bounds(shape)
    if any(d > limit for d, limit in zip(measured["dimensions_mm"], (220, 220, 250))):
        raise ValueError(
            f"Part exceeds assumed build volume: {part['definition'].name}"
        )
    return valid_solid(shape)


def binding(doc):
    """Reject another active document or any revision beyond the observed blank."""
    from aeroworkbench.domain.model import Project

    from . import project_terminals

    ensure_main_thread()
    manager = project_terminals._manager
    if doc is None or doc.Name != DOCUMENT_NAME or manager is None:
        raise ValueError("This chat's exact native project is not active")
    if manager.context().key != TERMINAL_ID:
        raise ValueError("Different project terminal; no redirection allowed")
    if len(doc.Objects) != 1 or doc.getObject("AeroProject") is None:
        raise ValueError("Target is no longer the observed empty project; reinspect")
    project = Project.from_json(doc.AeroProject.ProjectJSON)
    if (
        project.id != PROJECT_ID
        or project.geometry.id != INITIAL_REVISION
        or project.geometry.components
    ):
        raise ValueError("Project identity/revision changed; reinspect")
    return project


def install_validated(doc, source, expected_sha256, manifest, backup):
    """Only install an independently accepted artifact into the exact blank target."""
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    from .execution import native_command

    binding(doc)
    source = Path(source)
    if memory_pressure_flag() != 1:
        raise ValueError("Native work requires normal memory pressure1")
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("Accepted native source changed")
    if manifest.get("status") != "PASS" or not manifest.get("native_reopen_verified"):
        raise ValueError("Independent native acceptance must pass before installation")
    if Path(backup).exists():
        raise ValueError("Preservation copy already exists; choose a new path")
    with native_command():
        binding(doc)
        doc.saveCopy(str(backup))
        original = doc.AeroProject.ProjectJSON
        doc.openTransaction("Install separate-part private jet trainer")
        try:
            doc.mergeProject(str(source))
            doc.recompute()
            if doc.AeroProject.ProjectJSON != original:
                raise ValueError("Original project metadata changed")
            from .engine_print_kit import initialise_print_view

            initialise_print_view(doc)
            # Open the top halves for the first lesson, without fusing parts.
            for obj in doc.PrintableEngine.PhysicalParts:
                if "case-half" in obj.PrintPart and obj.Name.endswith("_01"):
                    obj.ViewObject.Visibility = False
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
    return {
        "status": "PASS",
        "terminal_id": TERMINAL_ID,
        "document_name": doc.Name,
        "backup": str(backup),
        "installed_at_unix": time.time(),
    }
