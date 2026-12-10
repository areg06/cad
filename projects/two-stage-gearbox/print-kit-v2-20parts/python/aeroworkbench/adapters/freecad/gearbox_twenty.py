"""Native geometry for the half-size enclosed twenty-piece prototype."""

import json
import math

from aeroworkbench.domain.gearbox import Gear
from aeroworkbench.domain.gearbox_twenty import (
    HALF,
    INNER_LEFT,
    INNER_RIGHT,
    OUT_LEFT,
    OUT_RIGHT,
    SEAM,
    carrier_key,
    front_key,
    offset_convex,
)

from .gearbox import _helical, _host, _positive

HUBS = ((24, 64.45), (30, 91.95), (28, 134.2), (34, 132.2))


def box(x, y, z, origin=(0, 0, 0)):
    App, Part = _host()
    return Part.makeBox(x, y, z, App.Vector(*origin))


def cyl(d, h, z=0, x=0, y=0):
    App, Part = _host()
    return Part.makeCylinder(d / 2, h, App.Vector(x, y, z))


def prism(points, vector):
    App, Part = _host()
    p = [App.Vector(*v) for v in points]
    v = App.Vector(*vector)
    if (p[1] - p[0]).cross(p[2] - p[0]).dot(v) < 0:
        p.reverse()
    return Part.Face(Part.makePolygon(p + p[:1])).extrude(v)


def xy_prism(points, z, h):
    return prism([(x, y, z) for x, y in points], (0, 0, h))


def d_hole(d, h, z, flat):
    return cyl(d, h, z).cut(box(d + 4, d + 4, h + 2, (flat, -d / 2 - 2, z - 1)))


def ring(bore, od, h, z=0):
    if (
        not all(math.isfinite(v) for v in (bore, od, h, z))
        or not 0 < bore < od
        or h <= 0
    ):
        raise ValueError("Invalid ring dimensions")
    return cyl(od, h, z).cut(cyl(bore, h + 2, z - 1))


def sector(inner, outer, a, b, z, h):
    App, Part = _host()

    def pt(r, t):
        return App.Vector(r * math.cos(t), r * math.sin(t), z)

    m = (a + b) / 2
    edges = [
        Part.Arc(pt(outer, a), pt(outer, m), pt(outer, b)).toShape(),
        Part.makeLine(pt(outer, b), pt(inner, b)),
        Part.Arc(pt(inner, b), pt(inner, m), pt(inner, a)).toShape(),
        Part.makeLine(pt(inner, a), pt(outer, a)),
    ]
    return Part.Face(Part.Wire(edges)).extrude(App.Vector(0, 0, h))


def gear(p):
    App, Part = _host()
    from fcgear import fcgear, involute

    g = Gear(**p["gear"])
    idx = p["index"]
    mt, at = g.transverse_module, g.transverse_pressure
    thin = p["normal_thinning"] / math.cos(math.radians(g.beta))
    shift = -thin / (2 * mt * math.tan(math.radians(at)))
    b = fcgear.FCWireBuilder()
    involute.CreateExternalGear(
        b,
        mt,
        g.teeth,
        at,
        split=True,
        addCoeff=g.module / mt - shift,
        dedCoeff=1.25 * g.module / mt + shift,
        filletCoeff=0.3 * g.module / mt,
        shiftCoeff=shift,
    )
    face = Part.Face(Part.Wire([e.toShape() for e in b.wire]))
    face.rotate(App.Vector(), App.Vector(0, 0, 1), -g.twist / 2)
    s = (
        _helical(face, g.width, g.twist)
        if g.beta
        else face.extrude(App.Vector(0, 0, g.width))
    )
    bottom = g.center_z - g.width / 2
    top = g.center_z + g.width / 2
    s.translate(App.Vector(0, 0, bottom))
    hub_od, hub_top = HUBS[idx]
    s = s.fuse(cyl(hub_od, hub_top - top, top))
    if idx in (1, 3):
        inner, outer = (24, 70) if idx == 1 else (23, 70)
        for n in range(4):
            s = s.cut(
                sector(
                    inner,
                    outer,
                    math.radians(10 + 90 * n),
                    math.radians(80 + 90 * n),
                    bottom - 0.1,
                    g.width + 0.2,
                )
            )
    # Straight keyed bores are cut AFTER the helix, never helically swept.
    if idx == 2:
        s = s.cut(d_hole(p["d_bore"], 129.5 - bottom, bottom, p["d_flat"]))
        s = s.cut(cyl(18.1, hub_top - 129.5 + 0.1, 129.5))
    else:
        s = s.cut(
            d_hole(p["d_bore"], hub_top - bottom + 0.2, bottom - 0.1, p["d_flat"])
        )
    return s.removeSplitter()


def shaft(p):
    App, Part = _host()
    stations = p["stations"]
    points = [App.Vector(0, 0, stations[0][0])]
    for a, b, d in stations:
        if not a < b or d <= 0:
            raise ValueError("Invalid shaft station")
        points.extend((App.Vector(d / 2, 0, a), App.Vector(d / 2, 0, b)))
    points.extend((App.Vector(0, 0, stations[-1][1]), points[0]))
    s = Part.Face(Part.makePolygon(points)).revolve(
        App.Vector(), App.Vector(0, 0, 1), 360
    )
    a, b, flat = p["flat"]
    return s.cut(box(60, 60, b - a, (flat, -30, a))).removeSplitter()


def bush(p):
    s = ring(p["bore"], p["od"], p["h"])
    return s.fuse(ring(p["bore"], p["flange_od"], p["flange_h"])).removeSplitter()


def bore_seat(s, od, h, z, x, flange_top):
    s = s.cut(cyl(od + 0.4, h + 0.2, z - 0.1, x))
    start = z + h - 1.6 if flange_top else z
    return s.cut(cyl(od + 8.4, 1.6, start, x))


def carrier():
    s = cyl(56, 9.5, 64.75).fuse(cyl(70, 12.5, 78.25))
    for body in (
        box(12, 19, 9.5, (-6, 24, 64.75)),
        box(12, 12, 26, (-6, 31, 64.75)),
        box(16, 84.279 - 40, 6, (-8, 40, 74)),
        xy_prism(carrier_key(), 74, 6),
    ):
        s = s.fuse(body)
    # Drill after fusing the arms so that they cannot fill a bearing opening.
    s = bore_seat(s, 36, 9.5, 64.75, 0, False)
    s = bore_seat(s, 50, 12.5, 78.25, 0, True)
    return s.removeSplitter()


def half_clip(s, side):
    if side == "left":
        return s.common(box(SEAM - 0.15 - OUT_LEFT, 400, 400, (OUT_LEFT, -200, -100)))
    return s.common(box(OUT_RIGHT - SEAM - 0.15, 400, 400, (SEAM + 0.15, -200, -100)))


def latch_receiver(s):
    for inner, direction, outer in (
        (INNER_LEFT, 1, OUT_LEFT),
        (INNER_RIGHT, -1, OUT_RIGHT),
    ):
        for y in (-55, 55):
            lo = min(inner - direction * 0.75, inner + direction * 1.8)
            s = s.cut(box(2.55, 10.6, 2.1, (lo, y - 5.3, 125.2)))
            # Outside access to flex the integral lid catch for removal.
            lo = min(outer, inner) - 0.1
            s = s.cut(box(abs(inner - outer) + 0.2, 6, 6, (lo, y - 3, 129)))
    return s


def main(p):
    App, Part = _host()
    side = p["side"]
    s = box(OUT_RIGHT - OUT_LEFT, 2 * HALF + 8, 141.5, (OUT_LEFT, -HALF, 0))
    s = s.cut(box(INNER_RIGHT - INNER_LEFT, 2 * HALF, 150, (INNER_LEFT, -HALF, 4)))
    for x, od, h, boss in ((0, 36, 9.5, 52), (-100, 40, 10.5, 56)):
        s = s.fuse(cyl(boss, h, 0, x))
        s = s.fuse(
            Part.makeCone(boss / 2 + h - 4, boss / 2, h - 4, App.Vector(x, 0, 4))
        )
        s = bore_seat(s, od, h, 0, x, True)
    for x in (INNER_LEFT + 2.5, INNER_RIGHT - 2.5):
        s = s.fuse(box(7.2, 7, 141.5, (x - 3.6, -HALF, 0)))
        s = s.cut(xy_prism(offset_convex(front_key(x), 0.25), 4.3, 138))
    s = s.cut(xy_prism(offset_convex(carrier_key(), 0.25), 73.7, 69))
    s = latch_receiver(s)
    s = half_clip(s, side)
    if side == "left":
        # Two flexible catches live in the floor; a third lives in the rear wall.
        for y in (-55, 55):
            s = s.cut(box(17, 3.3, 4.2, (SEAM - 16, y - 0.6, -0.1)))
            s = s.fuse(box(24, 1.4, 3, (SEAM - 18, y, 0.5)))
            s = s.fuse(
                xy_prism(
                    [
                        (SEAM + 2.6, y + 1.35),
                        (SEAM + 6, y + 1.35),
                        (SEAM + 2.6, y + 2.1),
                    ],
                    0.5,
                    3,
                )
            )
        s = s.cut(box(17, 8.2, 3.3, (SEAM - 16, HALF - 0.1, 109.4)))
        s = s.fuse(box(24, 3, 1.4, (SEAM - 18, HALF + 2.5, 110)))
        s = s.fuse(
            prism(
                [
                    (SEAM + 2.6, HALF + 2.5, 111.35),
                    (SEAM + 6, HALF + 2.5, 111.35),
                    (SEAM + 2.6, HALF + 2.5, 112.1),
                ],
                (0, 3, 0),
            )
        )
        s = s.fuse(box(6.3, 24, 1.8, (SEAM - 0.3, -12, 1)))
        s = s.fuse(box(6.3, 4, 40, (SEAM - 0.3, HALF + 2, 50)))
    else:
        for y in (-55, 55):
            s = s.cut(box(6.3, 2.05, 4, (SEAM + 0.1, y - 0.3, 0.2)))
            s = s.cut(box(4.1, 0.75, 4, (SEAM + 2.3, y + 1.65, 0.2)))
        s = s.cut(box(6.3, 3.6, 2.05, (SEAM + 0.1, HALF + 2.2, 109.7)))
        s = s.cut(box(4.1, 3.6, 0.75, (SEAM + 2.3, HALF + 2.2, 111.65)))
        s = s.cut(box(6.3, 24.6, 2.4, (SEAM + 0.1, -12.3, 0.7)))
        s = s.cut(box(6.3, 4.6, 40.6, (SEAM + 0.1, HALF + 1.7, 49.7)))
    return s.removeSplitter()


def front(p):
    side = p["side"]
    y = -HALF - 3.5
    s = half_clip(box(OUT_RIGHT - OUT_LEFT, 3.5, 141.2, (OUT_LEFT, y, 0)), side)
    x = INNER_LEFT + 2.5 if side == "left" else INNER_RIGHT - 2.5
    s = s.fuse(xy_prism(front_key(x), 4.6, 136.3))
    if side == "left":
        s = s.fuse(box(4.3, 1.5, 141.2, (SEAM - 0.3, y, 0)))
    else:
        s = s.cut(box(4.2, 1.9, 141.4, (SEAM + 0.1, y - 0.1, -0.1)))
    return s.removeSplitter()


def top(p):
    App, Part = _host()
    side = p["side"]
    front_y = -HALF - 3.5
    s = box(OUT_RIGHT - OUT_LEFT, 2 * HALF + 11.5, 3.5, (OUT_LEFT, front_y, 141.5))
    for x, od, h, z, boss in ((-100, 40, 10.5, 134.5, 56), (0, 50, 12.5, 132.5, 66)):
        s = s.fuse(cyl(boss, h, z, x))
        s = s.fuse(
            Part.makeCone(
                boss / 2, boss / 2 + 141.5 - z, 141.5 - z, App.Vector(x, 0, z)
            )
        )
        s = bore_seat(s, od, h, z, x, False)
    s = s.fuse(xy_prism(carrier_key(), 80.3, 61.7))
    for inner, direction in ((INNER_LEFT, 1), (INNER_RIGHT, -1)):
        for y in (-55, 55):
            lo = min(inner + direction * 0.3, inner + direction * 1.5)
            s = s.fuse(box(1.2, 10, 16.3, (lo, y - 5, 125.5)))
            points = [
                (inner + direction * 0.35, y - 5, 125.4),
                (inner - direction * 0.45, y - 5, 127),
                (inner + direction * 0.35, y - 5, 127),
            ]
            s = s.fuse(prism(points, (0, 10, 0)))
    s = half_clip(s, side)
    if side == "left":
        s = s.fuse(box(4.3, 2 * HALF + 11.5, 1.5, (SEAM - 0.3, front_y, 143.5)))
    else:
        s = s.cut(box(4.2, 2 * HALF + 11.7, 1.9, (SEAM + 0.1, front_y - 0.1, 143.2)))
    return s.removeSplitter()


def make_part(part):
    _host()
    p = part["parameters"]
    kind = part["kind"]
    functions = {
        "gear": gear,
        "shaft": shaft,
        "bush": bush,
        "main": main,
        "front": front,
        "top": top,
    }
    s = carrier() if kind == "carrier" else functions[kind](p)
    return _positive(s.removeSplitter())


def placement(origin, frame):
    App, _ = _host()
    matrix = App.Matrix()
    for row, values in enumerate(zip(*frame), 1):
        for col, value in enumerate(values, 1):
            setattr(matrix, f"A{row}{col}", value)
    return App.Placement(App.Vector(*origin), App.Rotation(matrix))


def print_pose(shape, part):
    App, _ = _host()
    s = shape.copy(True, False)
    angle = {"main": -90, "front": 90, "top": 180}.get(part["kind"], 0)
    rotation = App.Rotation(App.Vector(1, 0, 0), angle)
    s.Placement = App.Placement(App.Vector(), rotation).multiply(s.Placement)
    bb = s.optimalBoundingBox(False, False)
    shift = App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin)
    s.translate(shift)
    return s, App.Placement(shift, rotation)


class Definition:
    def execute(self, obj):
        data = obj.ParametersJSON
        if obj.BuiltParametersJSON == data and not obj.Shape.isNull():
            return
        shape = make_part(json.loads(data))
        obj.Shape = shape
        obj.Placement = shape.Placement
        obj.BuiltParametersJSON = data

    def dumps(self):
        return None

    def loads(self, state):
        pass


class Mount:
    def execute(self, obj):
        App, _ = _host()
        part = json.loads(obj.Source.ParametersJSON)
        pose = placement(part["origin"], part["frame"])
        if part["rotor"]:
            pose = App.Placement(
                App.Vector(*part["origin"]),
                App.Rotation(App.Vector(0, 0, 1), obj.AngleDegrees),
            )
        obj.Shape = obj.Source.Shape
        obj.Placement = pose.multiply(obj.Source.Shape.Placement)

    def dumps(self):
        return None

    def loads(self, state):
        pass
