"""Native BRep geometry for the separate full-size printed gearbox prototype."""

import math
from types import SimpleNamespace

from gearbox_print_source.domain.gearbox import GEARS, SHAFTS
from gearbox_print_source.domain.gearbox_printing import HALF

from .gearbox import _helical, _host, _positive

PODS = (
    (30, 72, 19, 108, 104, 160, 48, 48, 8),
    (35, 80, 21, 116, 112, 168, 50, 52, 8),
    (45, 100, 25, 136, 132, 188, 58, 62, 12),
)


def pin_family(small):
    # Same removable interface dimensions as the exercised institute kit.
    values = (
        (4, 2, 7.2, 3.6, 4.2, 1.6, 1.8, 1.2, 5)
        if small
        else (6, 2.4, 10, 5.6, 5.2, 2.4, 2.4, 2, 6)
    )
    return SimpleNamespace(
        **dict(
            zip(
                (
                    "diameter",
                    "head_thickness",
                    "head_width",
                    "head_height",
                    "tail",
                    "slot_length",
                    "slot_width",
                    "key_thickness",
                    "key_half_length",
                ),
                values,
            )
        )
    )


def box(x, y, z, origin=(0, 0, 0)):
    App, Part = _host()
    return Part.makeBox(x, y, z, App.Vector(*origin))


def cyl(d, h, z=0, x=0, y=0):
    App, Part = _host()
    return Part.makeCylinder(d / 2, h, App.Vector(x, y, z))


def cut_hole(shape, d, origin, axis=(0, 0, 1), length=1000):
    App, Part = _host()
    a = App.Vector(*axis)
    return shape.cut(
        Part.makeCylinder(d / 2, length, App.Vector(*origin) - a * (length / 2), a)
    )


def poly(points):
    App, Part = _host()
    values = [App.Vector(*p) for p in points]
    return Part.Face(Part.makePolygon(values + values[:1]))


def d_cylinder(d, h, z, flat):
    """flat is distance of the chord from the axis, on positive X."""
    return cyl(d, h, z).cut(box(d + 2, d + 2, h + 2, (flat, -d / 2 - 1, z - 1)))


def ring(bore, od, h, z=0):
    if (
        not all(math.isfinite(float(v)) for v in (bore, od, h, z))
        or not 0 < bore < od
        or h <= 0
    ):
        raise ValueError(
            "Ring requires finite 0 < bore < outside diameter and positive width"
        )
    return cyl(od, h, z).cut(cyl(bore, h + 2, z - 1))


def arc_sector(inner, outer, a, b):
    App, Part = _host()

    def p(r, angle):
        return App.Vector(r * math.cos(angle), r * math.sin(angle), 0)

    mid = (a + b) / 2
    edges = [
        Part.Arc(p(outer, a), p(outer, mid), p(outer, b)).toShape(),
        Part.makeLine(p(outer, b), p(inner, b)),
        Part.Arc(p(inner, b), p(inner, mid), p(inner, a)).toShape(),
        Part.makeLine(p(inner, a), p(outer, a)),
    ]
    return Part.Face(Part.Wire(edges))


def butterfly(clearance=0, h=4):
    App, _ = _host()
    c = clearance
    pts = [
        (-6 - c, 0, 0),
        (-10 - c, -7 - c, 0),
        (10 + c, -7 - c, 0),
        (6 + c, 0, 0),
        (10 + c, 7 + c, 0),
        (-10 - c, 7 + c, 0),
    ]
    return poly(pts).extrude(App.Vector(0, 0, h))


def sweep_at(face, g):
    App, _ = _host()
    shape = (
        _helical(face, g.width, g.twist)
        if g.beta
        else face.extrude(App.Vector(0, 0, g.width))
    )
    shape.translate(App.Vector(0, 0, g.center_z - g.width / 2))
    return shape


def gear_blank(index):
    """Real involute, compensating height coefficients while thinning flanks.

    The negative shift here is only the fcgear thickness control. Addendum and
    dedendum compensate it, retaining every nominal pitch/OD/root diameter.
    """
    App, Part = _host()
    from fcgear import fcgear, involute

    g = GEARS[index]
    mt, at = g.transverse_module, g.transverse_pressure
    thin = 0.10 / math.cos(math.radians(g.beta))
    shift = -thin / (2 * mt * math.tan(math.radians(at)))
    w = fcgear.FCWireBuilder()
    involute.CreateExternalGear(
        w,
        mt,
        g.teeth,
        at,
        split=True,
        addCoeff=g.module / mt - shift,
        dedCoeff=1.25 * g.module / mt + shift,
        filletCoeff=0.30 * g.module / mt,
        shiftCoeff=shift,
    )
    face = Part.Face(Part.Wire([e.toShape() for e in w.wire]))
    face.rotate(App.Vector(), App.Vector(0, 0, 1), -g.twist / 2)
    shape = sweep_at(face, g)
    if index in (1, 3):
        # Four broad spokes; windows follow the helical quarter seams.
        inner, outer = (68, 145) if index == 1 else (100, 142)
        counts = (39, 39, 39, 39) if index == 1 else (32, 32, 32, 31)
        n = 0
        for count in counts:
            a = math.radians((n + 0.5) * 360 / g.teeth - g.twist / 2) + math.asin(
                11 / inner
            )
            b = math.radians(
                (n + count + 0.5) * 360 / g.teeth - g.twist / 2
            ) - math.asin(11 / inner)
            shape = shape.cut(sweep_at(arc_sector(inner, outer, a, b), g))
            n += count
        square = 80.4 if index == 1 else 120.4
        shape = shape.cut(
            box(
                square,
                square,
                g.width + 2,
                (-square / 2, -square / 2, g.center_z - g.width / 2 - 1),
            )
        )
        n = 0
        for count in counts:
            for top in (False, True):
                angle = (n + 0.5) * 360 / g.teeth + (
                    g.twist / 2 if top else -g.twist / 2
                )
                z = g.center_z + (g.width / 2 - 4.3 if top else -g.width / 2 - 0.01)
                key = butterfly(0.2, 4.31)
                key.translate(App.Vector(110, 0, 0))
                key.rotate(App.Vector(), App.Vector(0, 0, 1), angle)
                key.translate(App.Vector(0, 0, z))
                shape = shape.cut(key)
            n += count
    return _positive(shape.removeSplitter())


def gear_quarter(d, blank):
    App, _ = _host()
    g = GEARS[d["gear"]]
    a = math.radians((d["start"] + 0.5) * 360 / g.teeth - g.twist / 2)
    b = a + math.radians(d["teeth"] * 360 / g.teeth)
    n1 = (-math.sin(a), math.cos(a))
    n2 = (math.sin(b), -math.cos(b))
    det = n1[0] * n2[1] - n1[1] * n2[0]
    gap = 0.075
    q = (gap * (n2[1] - n1[1]) / det, gap * (n1[0] - n2[0]) / det)
    face = poly(
        [
            (q[0], q[1], 0),
            (q[0] + 1000 * math.cos(a), q[1] + 1000 * math.sin(a), 0),
            (q[0] + 1000 * math.cos(b), q[1] + 1000 * math.sin(b), 0),
        ]
    )
    return blank.common(sweep_at(face, g)).removeSplitter()


def small_gear(d, blank):
    idx = d["gear"]
    if idx == 0:
        s = blank.fuse(cyl(55, 14.5, 25))
        s = s.cut(cyl(35.6, 5.01, 24.99)).cut(d_cylinder(35.4, 100, 30, 16.2))
        return cut_hole(s, 6.4, (0, 0, 31), (0, 1, 0))
    s = blank.fuse(cyl(60, 15.5, 239.5))
    s = s.cut(d_cylinder(40.4, 72, 184, 18.2))
    return cut_hole(s, 6.4, (0, 0, 248), (0, 1, 0))


def wheel(d, cap=False):
    idx = d["gear"]
    if idx == 1:
        square, od, extension, base, top, finish, bore, flat, bolt = (
            80,
            130,
            70,
            37,
            122,
            138,
            40.4,
            18.2,
            29,
        )
    else:
        square, od, extension, base, top, finish, bore, flat, bolt = (
            120,
            188,
            80,
            182,
            237,
            256,
            50.4,
            23.2,
            53,
        )
    if cap:
        s = ring(extension + 0.4, od, 5, top)
    else:
        s = (
            cyl(od, 5, base)
            .fuse(
                box(
                    square, square, top - base - 5, (-square / 2, -square / 2, base + 5)
                )
            )
            .fuse(cyl(extension, finish - top, top))
        )
        if idx == 1:
            s = s.cut(d_cylinder(bore, finish - base + 2, base - 1, flat))
        else:
            s = (
                s.cut(d_cylinder(bore, 62, 184, flat))
                .cut(cyl(50.6, 3, 181))
                .cut(cyl(50.6, 11, 246))
            )
        s = cut_hole(s, 6.4, (0, 0, 132 if idx == 1 else 250), (0, 1, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            s = cut_hole(s, 6.4, (sx * bolt, sy * bolt, top))
            if cap:
                # Recessed cross heads, tangent to the circle of holes.
                pocket = box(10.4, 6, 2.6, (-5.2, -3, top + 2.4))
                App, _ = _host()
                pocket.rotate(
                    App.Vector(), App.Vector(0, 0, 1), math.degrees(math.atan2(sx, -sy))
                )
                pocket.translate(App.Vector(sx * bolt, sy * bolt, 0))
                s = s.cut(pocket)
    return s.removeSplitter()


def shaft(d):
    App, _ = _host()
    number = d["shaft"]
    pieces = [cyl(dia, b - a, a) for a, b, dia in SHAFTS[number]]
    s = pieces[0]
    for p in pieces[1:]:
        s = s.fuse(p)
    if number == 1:
        bands = ((30, 129.5, 16), (-56, -38, 11))
        holes = (31, -44)
    elif number == 2:
        bands = ((30, 138.5, 18), (184.5, 255, 18))
        holes = (132, 164, 248)
    else:
        bands = ((184, 246, 23),)
        holes = (250,)
    for a, b, flat in bands:
        s = s.cut(box(100, 100, b - a, (flat, -50, a)))
    for z in holes:
        s = cut_hole(s, 6.4, (0, 0, z), (0, 1, 0))
    if d["section"] == "lower":
        s = s.common(box(100, 100, 161, (-50, -50, -6)))
        spigot = d_cylinder(24, 18.01, 154.99, 10)
        s = s.fuse(spigot)
        s = cut_hole(s, 6.4, (0, 0, 164), (0, 1, 0))
    elif d["section"] == "upper":
        s = s.common(box(100, 100, 134.8, (-50, -50, 155.2)))
        s = s.cut(d_cylinder(24.4, 18.2, 155.19, 10.2))
    return s.removeSplitter()


def bearing_cap(d):
    s = ring(d["bore"], d["od"], 3)
    for i in range(3):
        a = math.radians(90 + i * 120)
        s = cut_hole(s, 4.4, (d["bolt"] * math.cos(a), d["bolt"] * math.sin(a), 0))
    return s


def seat_body(ti, internal=False, z=0):
    bore, od, w, body, groove, flange, bolt, cap_bolt, gz = PODS[ti]
    s = ring(od + 0.4, body, w, z)
    counter = od + 14 + 0.4
    s = s.cut(cyl(counter, 2.21, z - 0.01 if internal else z + w - 2.2))
    if not internal:
        s = s.cut(ring(groove, body + 2, 6.4, z + gz - 0.2))
    for i in range(3):
        a = math.radians((-90 if internal else 90) + i * 120)
        s = cut_hole(s, 4.4, (cap_bolt * math.cos(a), cap_bolt * math.sin(a), 0))
    return s


def pod_half(ti):
    App, _ = _host()
    bore, od, w, body, groove, flange, bolt, cap_bolt, gz = PODS[ti]
    s = ring(groove + 0.4, flange, 6)
    s = s.common(box(flange + 2, flange, 8, (-flange / 2 - 1, 0.1, -1)))
    for x in (-bolt, bolt):
        s = cut_hole(s, 6.4, (x, bolt, 0))
    return s


def cradle():
    App, _ = _host()
    s = seat_body(0, True, 129.5).fuse(seat_body(2, True, 156.5))
    for a in (
        box(24, 36, 19, (-12, 44, 129.5)),
        box(24, 20, 52, (-12, 60, 129.5)),
        box(24, 20, 10, (-12, 78, 148.5)),
    ):
        s = s.fuse(a)
    for n in range(3):
        a = -90 + n * 120
        pocket = box(7.6, 4, 2.2, (-3.8, -2, 179.3))
        pocket.rotate(App.Vector(), App.Vector(0, 0, 1), a)
        pocket.translate(
            App.Vector(
                62 * math.cos(math.radians(a)), 62 * math.sin(math.radians(a)), 0
            )
        )
        s = s.cut(pocket)
    # The lower output cap is a full removable ring; relieve the rear bridge.
    s = s.cut(box(24.4, 8.4, 3.4, (-12.2, 59.8, 153.1)))
    return cut_hole(s, 6.4, (0, 89, 153.5)).removeSplitter()


def carrier_arm(d):
    s = box(44, 83.3, 14, (-22, 80, 146.5)).fuse(box(70, 6, 14, (-35, HALF - 6, 146.5)))
    s = s.cut(box(24.4, 18.4, 10.4, (-12.2, 79.9, 148.3)))
    s = cut_hole(s, 6.4, (0, 89, 153.5))
    for x in (-d["rear_bolt_x"], d["rear_bolt_x"]):
        s = cut_hole(s, 6.4, (x, 166, 153.5), (0, 1, 0))
    return s.removeSplitter()


def pin(d):
    App, Part = _host()
    f = pin_family(d["small"])
    grip = d["grip"]
    if not 3 <= grip <= 120:
        raise ValueError("Out of bounded print pin range")
    head = box(
        f.head_thickness,
        f.head_width,
        f.head_height,
        (-f.head_thickness, -f.head_width / 2, -f.head_height / 2),
    )
    body = Part.makeCylinder(
        f.diameter / 2, grip + f.tail, App.Vector(), App.Vector(1, 0, 0)
    )
    body = body.cut(box(grip + f.tail + 4, 20, 10, (-3, -10, -10 - f.head_height / 2)))
    slot = box(
        f.slot_length,
        f.diameter + 4,
        f.slot_width,
        (grip + 0.2, -f.diameter / 2 - 2, -f.slot_width / 2),
    )
    return head.fuse(body).cut(slot).removeSplitter()


def keeper(small):
    f = pin_family(small)
    length = f.key_half_length
    contact = 1.8 if small else 2.7

    def width(y):
        return f.slot_width - 0.06 * (y + contact) - 0.04

    points = [
        (-f.key_thickness / 2, y, z)
        for y, z in (
            (-length, -width(-length) / 2),
            (length, -width(length) / 2),
            (length, width(length) / 2),
            (-length, width(-length) / 2),
        )
    ]
    App, _ = _host()
    body = poly(points).extrude(App.Vector(f.key_thickness, 0, 0))
    tab = box(
        f.key_thickness,
        3.2,
        6 if small else 6.4,
        (-f.key_thickness / 2, -length - 3, -3 if small else -3.2),
    )
    return body.fuse(tab).removeSplitter()


def panel(d):
    s = box(d["du"], d["dv"], d["t"], (d["u0"], d["v0"], 0))
    for u, v in d["holes"]:
        s = cut_hole(s, 6.4, (u, v, 0))
    for u, v, dia in d["large"]:
        s = cut_hole(s, dia, (u, v, 0))
    App, _ = _host()
    for u, v, t in d["recesses"]:
        z = 0 if d["outer"] == 0 else d["t"] - 2.6
        pocket = box(10.4, 6, 2.6, (-5.2, -3, z))
        pocket.rotate(
            App.Vector(), App.Vector(0, 0, 1), math.degrees(math.atan2(t[1], t[0]))
        )
        pocket.translate(App.Vector(u, v, 0))
        s = s.cut(pocket)
    return s.removeSplitter()


def coupon(d, blank=None):
    App, _ = _host()
    k = d["kind"]
    if k == "pin_test":
        dia = 4 if d["small"] else 6
        s = box(60, 24, 8)
        for i, gap in enumerate((0.25, 0.4, 0.55)):
            s = cut_hole(s, dia + gap, (10 + 20 * i, 12, 0))
            for j in range(i + 1):
                s = s.cut(box(1, 2, 2, (8 + 20 * i + 2 * j, 0, 6)))
        return s
    if k == "d_test_male":
        return d_cylinder(d["d"], 12, 0, d["d"] / 2 - d["flat"])
    if k == "d_test_female":
        dia = d["d"]
        s = box(3 * (dia + 10) + 10, dia + 15, 8)
        for i, gap in enumerate((0.15, 0.2, 0.25)):
            hole = d_cylinder(dia + 2 * gap, 10, -1, dia / 2 - d["flat"] + gap)
            hole.translate(App.Vector(5 + (dia + 10) * (i + 0.5), (dia + 15) / 2, 0))
            s = s.cut(hole)
            for j in range(i + 1):
                s = s.cut(box(1, 2, 2, (10 + (dia + 10) * i + 2 * j, 0, 6)))
        return s
    if k == "butterfly_test":
        s = box(100, 30, 7)
        for i, gap in enumerate((0.15, 0.2, 0.25)):
            pocket = butterfly(gap, 4.3)
            pocket.translate(App.Vector(17 + i * 33, 15, 2.7))
            s = s.cut(pocket)
        return s
    if k == "journal_test":
        return cyl(d["d"], 15)
    if k == "coupler_test":
        s = (
            d_cylinder(24, 18, 0, 10)
            if d["male"]
            else cyl(40, 22).cut(d_cylinder(24.4, 18.3, -0.01, 10.2))
        )
        return cut_hole(s, 6.4, (0, 0, 9), (0, 1, 0))
    idx = d["gear"]
    bounds = ((-40.5, -28, 76), (150, 164.5, 76), (28, 44, 206), (-162, -144, 206))
    a, b, z = bounds[idx]
    return blank.common(box(b - a, 36, 12, (a, -18, z))).removeSplitter()


def make_part(d, blank=None):
    App, Part = _host()
    k = d["kind"]
    if d.get("coupon"):
        s = coupon(d, blank)
    elif k == "shaft":
        s = shaft(d)
    elif k == "small_gear":
        s = small_gear(d, blank)
    elif k == "gear_quarter":
        s = gear_quarter(d, blank)
    elif k in ("wheel_hub", "wheel_cap"):
        s = wheel(d, k == "wheel_cap")
    elif k == "butterfly":
        s = butterfly()
    elif k == "ring":
        s = ring(d["bore"], d["od"], d["h"])
        if d.get("cross_z") is not None:
            s = cut_hole(s, 6.4, (0, 0, d["cross_z"]), (0, 1, 0))
    elif k == "bushing":
        s = ring(d["bore"], d["od"], d["h"]).fuse(ring(d["bore"], d["od"] + 14, 2))
    elif k == "bearing_cap":
        s = bearing_cap(d)
    elif k == "pod":
        s = seat_body(d["ti"])
    elif k == "pod_half":
        s = pod_half(d["ti"])
    elif k == "cradle":
        s = cradle()
    elif k == "carrier_arm":
        s = carrier_arm(d)
    elif k == "pin":
        s = pin(d)
    elif k == "keeper":
        s = keeper(d["small"])
    elif k == "handwheel":
        s = cyl(70, 6, -56).fuse(cyl(42, 12, -50)).cut(d_cylinder(25.4, 20, -57, 11.2))
        s = cut_hole(s, 6.4, (0, 0, -44), (0, 1, 0))
    elif k == "strap":
        s = box(40, 16, 6)
        for x in (8, 32):
            s = cut_hole(s, 6.4, (x, 8, 0))
    elif k == "bracket":
        s = box(30, 16, 6).fuse(box(6, 16, 30))
        s = cut_hole(s, 6.4, (18, 8, 0))
        s = cut_hole(s, 6.4, (0, 8, 18), (1, 0, 0))
    elif k == "panel":
        s = panel(d)
    elif k == "foot":
        s = cyl(48, 6, -76).fuse(Part.makeCone(24, 12, 12, App.Vector(0, 0, -70)))
        s = s.fuse(cyl(24, 30, -58)).fuse(
            Part.makeCone(12, 32, 20, App.Vector(0, 0, -28))
        )
        s = s.fuse(cyl(64, 8, -8))
        for x in (-23, 23):
            s = cut_hole(s, 6.4, (x, 0, 0))
            # Through-cone access lets the headed pin actually enter from below.
            s = s.cut(box(10.4, 6, 22.6, (x - 5.2, -3, -28)))
    else:
        raise ValueError("Unknown printable kind: " + k)
    return _positive(s.removeSplitter())


def print_pose(shape, d):
    """Return a separate bed-oriented copy and its canonical->bed placement."""
    App, _ = _host()
    s = shape.copy(True, False)
    rotation = App.Rotation()
    if d["id"] == "G1":
        rotation = App.Rotation(App.Vector(1, 0, 0), 180)
    elif d["kind"] == "keeper":
        rotation = App.Rotation(App.Vector(0, 1, 0), 90)
    s.Placement = App.Placement(App.Vector(), rotation).multiply(s.Placement)
    b = s.optimalBoundingBox(False, False)
    shift = App.Vector(-b.XMin, -b.YMin, -b.ZMin)
    s.translate(shift)
    return s, App.Placement(shift, rotation)


def placement(origin, frame):
    App, _ = _host()
    m = App.Matrix()
    for row, values in enumerate(zip(*frame), 1):
        for col, value in enumerate(values, 1):
            setattr(m, f"A{row}{col}", value)
    return App.Placement(App.Vector(*origin), App.Rotation(m))


def regenerate_object(obj, parameters=None):
    """One transactional regeneration path for the supplied native print part."""
    import json

    _host()
    if not all(
        hasattr(obj, name)
        for name in ("ParametersJSON", "AssemblyPoseJSON", "PrintPart")
    ):
        raise ValueError("Select a native print-kit part with parameters and pose")
    d = json.loads(obj.ParametersJSON) if parameters is None else dict(parameters)
    if d.get("id") != obj.PrintPart:
        raise ValueError("The parameter ID must match the selected print part")
    blank = (
        gear_blank(d["gear"])
        if d["kind"] in ("small_gear", "gear_quarter", "tooth_test")
        else None
    )
    shape = make_part(d, blank)
    pose = json.loads(obj.AssemblyPoseJSON)
    doc = obj.Document
    doc.openTransaction("Regenerate printed part")
    try:
        obj.Shape = shape
        obj.Placement = placement(pose["origin"], pose["frame"]).multiply(
            shape.Placement
        )
        obj.ParametersJSON = json.dumps(d)
        doc.recompute()
        doc.commitTransaction()
    except BaseException:
        doc.abortTransaction()
        raise
    return obj
