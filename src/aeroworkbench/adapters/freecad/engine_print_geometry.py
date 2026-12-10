"""Original display-kit solids, with real mating geometry; no operating rating."""

import math

from aeroworkbench.domain.engine_printing import (
    airfoil_chains,
    blade_sections,
    rear_frame_stations,
    root_polygon,
    rotor_spigot_limits,
    row_root_polygon,
    stator_stations,
)

from .host import ensure_main_thread
from .print_geometry import bounds, valid_solid


def _axis():
    import FreeCAD as App

    return App.Vector(1, 0, 0)


def prism_x(points, x0, length):
    import Part

    import FreeCAD as App

    vertices = [App.Vector(x0, r, z) for r, z in points]
    return valid_solid(
        Part.Face(Part.makePolygon(vertices + vertices[:1])).extrude(_axis() * length)
    )


def cylinder_x(radius, length, x0=0, angle=360):
    import Part

    import FreeCAD as App

    shape = Part.makeCylinder(radius, length, App.Vector(x0, 0, 0), _axis(), angle)
    if angle != 360:
        # OCCT's implicit Ax2 starts on +Z for an X-axis cylinder.
        # Our quarter-part convention is +Y to +Z, matching the blade angles.
        shape.rotate(App.Vector(), _axis(), -90)
    return shape


def keyed_cylinder(diameter, length, x0, flat):
    import Part

    import FreeCAD as App

    r = diameter / 2
    return valid_solid(
        cylinder_x(r, length, x0)
        .cut(
            Part.makeBox(length + 2, r + 2, 2 * r + 4, App.Vector(x0 - 1, flat, -r - 2))
        )
        .removeSplitter()
    )


def _curve_edge(points):
    import Part

    import FreeCAD as App

    curve = Part.BSplineCurve()
    curve.interpolate(Points=[App.Vector(*p) for p in points])
    return curve.toShape()


def _blade_wire(section, spec):
    import Part

    import FreeCAD as App

    upper, lower = airfoil_chains(section, spec.trailing_edge_mm)
    wire = Part.Wire(
        [
            _curve_edge(upper),
            Part.makeLine(App.Vector(*upper[-1]), App.Vector(*lower[0])),
            _curve_edge(lower),
        ]
    )
    if not wire.isClosed() or not wire.isValid():
        raise ValueError("Printable blade profile is not a valid closed wire")
    return wire


def blade(row, spec):
    ensure_main_thread()
    import Part

    import FreeCAD as App

    wires = [_blade_wire(s, spec) for s in blade_sections(row, spec)]
    airfoil = valid_solid(Part.makeLoft(wires, True, False))
    root = prism_x(row_root_polygon(row), -row.root_length_mm / 2, row.root_length_mm)
    h = row.hub_radius_mm
    half = math.pi * h / row.blade_count * 0.9
    platform = prism_x(
        ((h + 0.3, -1), (h + 1.8, -half), (h + 1.8, half), (h + 0.3, 1)),
        -row.root_length_mm / 2 - 1,
        row.root_length_mm + 2,
    )
    result = valid_solid(root.fuse(platform).fuse(airfoil).removeSplitter())
    if row.role == "fan":
        # A simple integral midspan abutment; no production shroud contour.
        s = blade_sections(row, spec)[3]
        r = s["radius_mm"]
        width = 2 * math.pi * r / row.blade_count * 0.82
        shroud = Part.makeBox(
            5,
            1.4,
            width,
            App.Vector(s["sweep_mm"] - 1.5, r - 0.7, s["lean_mm"] - width / 2),
        )
        result = valid_solid(result.fuse(shroud).removeSplitter())
    return result


def rotor_hub(row, spec):
    ensure_main_thread()
    import Part

    import FreeCAD as App

    length = row.root_length_mm + 2 * spec.axial_clearance_mm
    body = cylinder_x(row.hub_radius_mm, length, -length / 2)
    lp = row.role in ("fan", "lpc", "lpt")
    lo, hi = rotor_spigot_limits(row, spec)
    lo -= row.station * spec.length_mm
    hi -= row.station * spec.length_mm
    body = body.fuse(cylinder_x(6 if lp else 11, hi - lo, lo)).removeSplitter()
    bore = keyed_cylinder(8.4 if lp else 18.4, hi - lo + 2, lo - 1, 3.8 if lp else 8.2)
    body = body.cut(bore)
    slot = prism_x(
        row_root_polygon(
            row,
            clearance=spec.width_clearance_mm,
            floor_clearance=spec.axial_clearance_mm,
        ),
        -length / 2 - 1,
        length + 2,
    )
    cutters = []
    for i in range(row.blade_count):
        cut = slot.copy(True, False)
        cut.rotate(App.Vector(), _axis(), i * 360 / row.blade_count)
        cutters.append(cut)
    body = body.cut(Part.makeCompound(cutters))
    for i in range(3):
        theta = 2 * math.pi * i / 3
        r = row.hub_radius_mm * 0.55
        hole = cylinder_x(1.7, length + 2, -length / 2 - 1)
        hole.translate(App.Vector(0, r * math.cos(theta), r * math.sin(theta)))
        body = body.cut(hole)
    return valid_solid(body.removeSplitter())


def retaining_ring(row, spec):
    import FreeCAD as App

    thickness = 2.4 if row.role == "fan" else 1.6
    lp = row.role in ("fan", "lpc", "lpt")
    outer = cylinder_x(row.hub_radius_mm + 0.15, thickness)
    ring = outer.cut(cylinder_x(6.2 if lp else 11.2, thickness + 2, -1))
    for i in range(3):
        theta = 2 * math.pi * i / 3
        r = row.hub_radius_mm * 0.55
        hole = cylinder_x(1.7, thickness + 2, -1)
        hole.translate(App.Vector(0, r * math.cos(theta), r * math.sin(theta)))
        ring = ring.cut(hole)
    return valid_solid(ring.removeSplitter())


def fit_coupons(spec):
    import Part

    import FreeCAD as App

    male = prism_x(root_polygon(6), 0, 12)
    result = [("root-fit-male", male)]
    for clearance in (0.3, 0.4, 0.5):
        block = Part.makeBox(12, 9, 10, App.Vector(0, 0, -5))
        slot = prism_x(
            root_polygon(6, clearance=clearance, floor_clearance=0.2), -1, 14
        )
        # Open the slot above its throat for radial access/visual inspection.
        slot = slot.fuse(
            Part.makeBox(14, 4, 2 + clearance, App.Vector(-1, 6.6, -1 - clearance / 2))
        )
        result.append(
            (
                f"root-fit-socket-{clearance:.1f}",
                valid_solid(block.cut(slot).removeSplitter()),
            )
        )
    return result


def validate_fan_interface(blade_shape, hub_shape, row, spec):
    import FreeCAD as App

    clearance = blade_shape.common(hub_shape).Volume
    neighbor = blade_shape.copy(True, False)
    neighbor.rotate(App.Vector(), _axis(), 360 / row.blade_count)
    adjacent = blade_shape.common(neighbor).Volume
    # A two-pitch sector contains the complete blade. Non-neighbour repeats
    # therefore have disjoint angular envelopes; only adjacent repeats need
    # the exact common above.
    pitch = 360 / row.blade_count
    envelope = cylinder_x(row.tip_radius_mm + 20, 80, -40, 2 * pitch)
    envelope.rotate(App.Vector(), _axis(), -pitch)
    outside = blade_shape.cut(envelope).Volume
    ring = retaining_ring(row, spec)
    thickness = 2.4 if row.role == "fan" else 1.6
    ring.translate(App.Vector(row.root_length_mm / 2 + spec.axial_clearance_mm, 0, 0))
    back = blade_shape.common(ring).Volume
    ring.translate(
        App.Vector(-row.root_length_mm - 2 * spec.axial_clearance_mm - thickness, 0, 0)
    )
    front = blade_shape.common(ring).Volume
    if max(outside, back, front) > 1e-5:
        raise ValueError(
            f"Blade repeat/retainer interference: {outside}, {back}, {front}"
        )
    if clearance > 1e-5 or adjacent > 1e-5:
        raise ValueError(
            f"Assembled joint interference: hub={clearance}, adjacent={adjacent}mm3"
        )
    return {
        "hub_blade_intersection_mm3": clearance,
        "neighbor_blade_intersection_mm3": adjacent,
        "outside_two_pitch_envelope_mm3": outside,
        "retainer_blade_intersection_mm3": [front, back],
        "nominal_root_web_mm": spec.fan_root_web_mm,
        "blade_bounds": bounds(blade_shape),
        "hub_bounds": bounds(hub_shape),
        "physical_fit": "PENDING",
        "powered_test": "PENDING",
    }


def cone_x(r0, r1, length, x0=0, angle=360):
    import Part

    import FreeCAD as App

    if abs(r0 - r1) < 1e-9:
        return cylinder_x(r0, length, x0, angle)
    shape = Part.makeCone(r0, r1, length, App.Vector(x0, 0, 0), _axis(), angle)
    if angle != 360:
        shape.rotate(App.Vector(), _axis(), -90)
    return shape


def stator_quarter(row, station, tip, casing, spec, *, bearing=False):
    import Part

    import FreeCAD as App

    outer = casing.inner_radius(station) + 0.6
    shaft = 4.3 if row.role in ("lpc", "lpt") else 9.3
    hub = row.hub_radius_mm + 0.7
    body = cylinder_x(hub, 1.6, -0.8, 90).cut(cylinder_x(shaft, 3.6, -1.8))
    rim = cylinder_x(outer, 1.6, -0.8, 90).cut(cylinder_x(outer - 1.6, 3.6, -1.8))
    for i in range(3):
        sections = []
        for t in (0, 0.5, 1):
            section = {
                "radius_mm": hub - 0.25 + (outer - 1.1 - hub) * t,
                "chord_mm": 3.0,
                "thickness_mm": 1.2,
                "stagger_deg": -30 + 10 * t,
                "sweep_mm": 0,
                "lean_mm": 0,
            }
            sections.append(_blade_wire(section, spec))
        vane = valid_solid(Part.makeLoft(sections, True, False))
        vane.rotate(App.Vector(), _axis(), 15 + 30 * i)
        body = body.fuse(vane)
    body = body.fuse(rim)
    key = Part.makeBox(1.6, 1.1, 3, App.Vector(-0.8, outer - 0.3, -1.5))
    key.rotate(App.Vector(), _axis(), 45)
    body = body.fuse(key)
    if bearing:
        collar = cylinder_x(shaft + 2.8, 3, -3, 90).cut(cylinder_x(shaft, 5, -4))
        body = body.fuse(collar)
    if row.name == "LPC1":
        from aeroworkbench.domain.engine_printing import case_modules, flange_radius

        core = next(m for m in case_modules(spec) if m.name == "LPCCase")
        radius = flange_radius(spec, core, False)
        length = (core.start - station) * spec.length_mm - 0.2 + 0.8
        boss = cylinder_x(4, length, -0.8)
        bore = cylinder_x(1.7, length + 2, -1.8)
        boss = boss.cut(bore)
        theta = math.radians(45.1)
        boss.translate(
            App.Vector(0, radius * math.cos(theta), radius * math.sin(theta))
        )
        body = body.fuse(boss)
    return valid_solid(body.removeSplitter())


def case_quarter(module, spec, stators):
    import Part

    import FreeCAD as App
    from aeroworkbench.domain.engine_printing import flange_radius

    x0, x1 = module.start * spec.length_mm, module.end * spec.length_mm
    length = x1 - x0
    angle = 89.8
    outer = cone_x(
        module.inner0 + module.wall_mm,
        module.inner1 + module.wall_mm,
        length,
        x0,
        angle,
    )
    inner = cone_x(module.inner0, module.inner1, length + 0.002, x0 - 0.001)
    body = outer.cut(inner)
    for at_end in (False, True):
        if module.name == "ExhaustCone" and at_end:
            continue
        inner_r = module.inner1 if at_end else module.inner0
        bolt_r = flange_radius(spec, module, at_end)
        start = x1 - 2.4 if at_end else x0
        flange_r = (
            inner_r + module.wall_mm if module.name == "ExhaustCone" else bolt_r + 3.5
        )
        flange = cylinder_x(flange_r, 2.4, start, angle).cut(
            cylinder_x(inner_r, 4.4, start - 1)
        )
        if module.name == "ExhaustCone":
            spoke = Part.makeBox(
                2.4, bolt_r + 4.5 - inner_r, 8, App.Vector(start, inner_r - 1, -4)
            )
            spoke.rotate(App.Vector(), _axis(), 45)
            flange = flange.fuse(spoke)
        hole = cylinder_x(1.7, 4.4, start - 1)
        hole.translate(App.Vector(0, bolt_r / math.sqrt(2), bolt_r / math.sqrt(2)))
        body = body.fuse(flange.cut(hole))
    if module.name in ("CombustorOuter", "CombustorInner"):
        from aeroworkbench.domain.engine_printing import case_modules

        outer_case = next(m for m in case_modules(spec) if m.name == "CombustorOuter")
        inner_case = next(m for m in case_modules(spec) if m.name == "CombustorInner")
        for x in (x0 + 14, x1 - 14):
            ri = outer_case.inner_radius(x / spec.length_mm)
            inner_ro = inner_case.inner_radius(x / spec.length_mm) + inner_case.wall_mm
            if module.name == "CombustorInner":
                spoke = Part.makeBox(
                    10, ri - 0.6 - inner_ro + 1, 10, App.Vector(x - 5, inner_ro - 1, -5)
                )
                spoke.rotate(App.Vector(), _axis(), 45)
                body = body.fuse(spoke)
            hole = Part.makeCylinder(
                1.7,
                ri - inner_ro + 10,
                App.Vector(x, inner_ro - 4, 0),
                App.Vector(0, 1, 0),
            )
            hole.rotate(App.Vector(), _axis(), 45)
            body = body.cut(hole)
    body.rotate(App.Vector(), _axis(), 0.1)
    for fraction in (0.25, 0.75):
        x = x0 + length * fraction
        ro = (
            module.inner_radius(module.start + (module.end - module.start) * fraction)
            + module.wall_mm
        )
        lug = Part.makeBox(8, 7, 4, App.Vector(x - 4, ro - 1, 0.2))
        hole = Part.makeCylinder(
            1.7, 6, App.Vector(x, ro + 2.5, -0.8), App.Vector(0, 0, 1)
        )
        lug = lug.cut(hole)
        body = body.fuse(lug)
        other = lug.copy(True, False)
        # Mirror the seam lug to the other edge through a proper rotation.
        other.rotate(App.Vector(), App.Vector(0, 1, 1), 180)
        # The rotation also reverses X; restore the intended axial station.
        other.translate(App.Vector(2 * x, 0, 0))
        body = body.fuse(other)
    for row, station, tip, casing in stators:
        if casing.name != module.name:
            continue
        x = station * spec.length_mm
        ri = module.inner_radius(station)
        collar = cylinder_x(ri + module.wall_mm + 1, 6, x - 3, angle).cut(
            cylinder_x(ri, 8, x - 4)
        )
        collar.rotate(App.Vector(), _axis(), 0.1)
        body = body.fuse(collar)
        groove = cylinder_x(ri + 0.8, 2.0, x - 1).cut(cylinder_x(ri - 1, 4, x - 2))
        key = Part.makeBox(2, 1.6, 3.4, App.Vector(x - 1, ri + 0.3, -1.7))
        key.rotate(App.Vector(), _axis(), 45)
        body = body.cut(groove.fuse(key))
    return valid_solid(body.removeSplitter())


def lp_shafts(spec):
    start = 0.145 * spec.length_mm - 18
    end = spec.length_mm + 25
    middle = (start + end) / 2
    first = keyed_cylinder(8, middle - start, start, 3.6)
    peg = keyed_cylinder(4, 8, middle - 0.1, 1.6)
    first = valid_solid(first.fuse(peg).removeSplitter())
    import Part

    import FreeCAD as App

    spinner_pin = Part.makeCylinder(
        1.7, 10, App.Vector(0.145 * spec.length_mm - 14, -5, 0), App.Vector(0, 1, 0)
    )
    first = valid_solid(first.cut(spinner_pin).removeSplitter())
    second = keyed_cylinder(8, end - middle - 0.2, middle + 0.2, 3.6)
    socket = keyed_cylinder(4.4, 8.4, middle, 1.8)
    second = valid_solid(second.cut(socket).removeSplitter())
    return first, second


def hp_shaft(spec):
    start = 0.315 * spec.length_mm
    end = 0.745 * spec.length_mm + 12.15
    first = (
        next(x for row, x, _, _ in stator_stations(spec) if row.name == "HPC1")
        * spec.length_mm
    )
    shoulder = cylinder_x(11, first - 3 - 0.2 - start, start)
    outer = keyed_cylinder(18, end - start, start, 8.0).fuse(shoulder)
    return valid_solid(
        outer.cut(cylinder_x(4.4, end - start + 2, start - 1)).removeSplitter()
    )


def hp_locking_collar(spec):
    import Part

    import FreeCAD as App

    x = rear_frame_stations(spec)[0] * spec.length_mm + 1.7
    body = cylinder_x(11, 4.8, x).cut(keyed_cylinder(18.4, 6.8, x - 1, 8.2))
    pilot = Part.makeCylinder(0.8, 13, App.Vector(x + 2.4, 0, 0), App.Vector(0, 1, 0))
    return valid_solid(body.cut(pilot).removeSplitter())


def tail_drive_sleeve(spec):
    start = rear_frame_stations(spec)[1] * spec.length_mm + 1.7
    end = spec.length_mm + 12.8
    return valid_solid(
        cylinder_x(6, end - start, start)
        .cut(keyed_cylinder(8.4, end - start + 2, start - 1, 3.8))
        .removeSplitter()
    )


def bearing_frame_quarter(spec, station, inner_radius, outer_radius):
    import Part

    import FreeCAD as App

    body = cylinder_x(inner_radius + 2.8, 3, -1.5, 90).cut(
        cylinder_x(inner_radius, 5, -2.5)
    )
    rim = cylinder_x(outer_radius + 0.6, 1.6, -0.8, 90).cut(
        cylinder_x(outer_radius - 1.6, 3.6, -1.8)
    )
    spoke = Part.makeBox(
        1.6,
        outer_radius - inner_radius - 1.4,
        3,
        App.Vector(-0.8, inner_radius + 1, -1.5),
    )
    spoke.rotate(App.Vector(), _axis(), 45)
    body = valid_solid(body.fuse(spoke).fuse(rim).removeSplitter())
    key = Part.makeBox(1.6, 1.1, 3, App.Vector(-0.8, outer_radius + 0.3, -1.5))
    key.rotate(App.Vector(), _axis(), 45)
    body = valid_solid(body.fuse(key).removeSplitter())
    return body


def spinner(spec):
    import Part

    import FreeCAD as App

    length = 0.145 * spec.length_mm - 10
    outer = cone_x(0.8, spec.fan_hub_radius_mm, length)
    inner = cone_x(0.4, spec.fan_hub_radius_mm - 2, length - 3, 3)
    shape = outer.cut(inner)
    # Rear-access D boss and three spokes. Spinner carries no blade loads.
    boss = cylinder_x(8, 8, length - 8)
    for angle in (30, 150, 270):
        spoke = Part.makeBox(
            3, spec.fan_hub_radius_mm - 7, 3, App.Vector(length - 3, 7, -1.5)
        )
        spoke.rotate(App.Vector(), _axis(), angle)
        shape = shape.fuse(spoke)
    shape = shape.fuse(boss)
    shape = shape.cut(keyed_cylinder(8.4, 10, length - 9, 3.8))
    cross = Part.makeCylinder(
        1.7, 18, App.Vector(length - 4, -9, 0), App.Vector(0, 1, 0)
    )
    shape = shape.cut(cross)
    return valid_solid(shape.removeSplitter())


def pulley(spec, shaft_diameter, pitch_radius, flat):
    import Part

    import FreeCAD as App

    body = cylinder_x(pitch_radius + 0.8, 8)
    groove = Part.makeTorus(pitch_radius, 1.2, App.Vector(4, 0, 0), _axis())
    body = body.cut(groove)
    body = body.cut(keyed_cylinder(shaft_diameter + 0.4, 10, -1, flat + 0.2))
    screw = Part.makeCylinder(
        1.25, pitch_radius + 3, App.Vector(4, 0, 0), App.Vector(0, 1, 0)
    )
    return valid_solid(body.cut(screw).removeSplitter())
