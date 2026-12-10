"""Full-size, demountable gearbox demonstrator layout (millimetres).

This derivative uses printed plain bearings. It is not the Steel 45 design.
Frames and the complete joint register are independent of the CAD host.
"""

import math
from collections import Counter

from .gearbox import GEARS

SOURCE_SHA = "a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
IDENTITY = (X, Y, Z)
HALF = GEARS[1].outside / 2 + 5.5
LEFT, RIGHT = -200 - HALF, GEARS[3].outside / 2 + 5.5
OUT_LEFT, OUT_RIGHT = LEFT - 8, RIGHT + 8
REAR_CARRIER_BOLT_X = 26.0


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def scale(a, s):
    return tuple(x * s for x in a)


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def point(origin, frame, local):
    for vector, value in zip(frame, local):
        origin = add(origin, scale(vector, value))
    return origin


def rz(angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return ((c, s, 0), (-s, c, 0), Z)


def layout():
    designs, instances, joints = {}, [], []

    def design(name, kind, **params):
        value = {"id": name, "kind": kind, **params}
        if name in designs:
            assert designs[name] == value, name
        designs[name] = value
        return name

    def instance(name, part, origin=(0, 0, 0), frame=IDENTITY, rotor=0):
        assert part in designs
        instances.append(
            dict(id=name, part=part, origin=origin, frame=frame, rotor=rotor)
        )

    def joint(label, grip, origin, axis, transverse, small=False, rotor=0):
        grip = round(grip, 4)
        assert 3 <= grip <= 120
        family = "S4" if small else "L6"
        part = design(f"PIN-{family}-{grip:g}", "pin", grip=grip, small=small)
        keeper = design(f"KEEPER-{family}", "keeper", small=small)
        frame = (axis, transverse, cross(axis, transverse))
        instance(label + "-pin", part, origin, frame, rotor)
        k = 1.2 if small else 2
        instance(
            label + "-keeper",
            keeper,
            add(origin, scale(axis, grip + 0.2 + k / 2)),
            frame,
            rotor,
        )
        joints.append(
            dict(
                id=label,
                pin=part,
                keeper=keeper,
                grip=grip,
                origin=origin,
                axis=axis,
                transverse=transverse,
                rotor=rotor,
            )
        )

    # Rotor parts use world Z stations; only their shaft-axis X is translated.
    for name, number, section in (
        ("S1", 1, "whole"),
        ("S2-L", 2, "lower"),
        ("S2-U", 2, "upper"),
        ("S3", 3, "whole"),
    ):
        instance(
            name,
            design(name, "shaft", shaft=number, section=section),
            (0 if number != 2 else -200, 0, 0),
            rotor=number,
        )
    for idx in (0, 2):
        tag = f"G{idx + 1}"
        g = GEARS[idx]
        instance(
            tag,
            design(tag, "small_gear", gear=idx),
            (0 if g.shaft != 2 else -200, 0, 0),
            rotor=g.shaft,
        )
    for idx, count in ((1, (39, 39, 39, 39)), (3, (32, 32, 32, 31))):
        g, tag = GEARS[idx], f"G{idx + 1}"
        x = -200 if idx == 1 else 0
        cumulative = 0
        for quarter, teeth in enumerate(count):
            name = f"{tag}-Q{quarter + 1}"
            instance(
                name,
                design(name, "gear_quarter", gear=idx, start=cumulative, teeth=teeth),
                (x, 0, 0),
                rotor=g.shaft,
            )
            cumulative += teeth
        for kind in ("hub", "cap"):
            name = tag + "-" + kind
            instance(
                name, design(name, "wheel_" + kind, gear=idx), (x, 0, 0), rotor=g.shaft
            )
        cumulative = 0
        for seam, teeth in enumerate(count):
            for top in (False, True):
                angle = (cumulative + 0.5) * 360 / g.teeth + (
                    g.twist / 2 if top else -g.twist / 2
                )
                a = math.radians(angle)
                center = (
                    x + 110 * math.cos(a),
                    110 * math.sin(a),
                    g.center_z + (g.width / 2 - 4.15 if top else -g.width / 2 + 0.15),
                )
                instance(
                    f"{tag}-key-{seam + 1}-{'T' if top else 'B'}",
                    design("KEY-BUTTERFLY", "butterfly"),
                    center,
                    rz(angle),
                    g.shaft,
                )
            cumulative += teeth
        bolt, grip, top_z = (29, 87.6, 124.6) if idx == 1 else (53, 57.6, 239.6)
        for sx in (-1, 1):
            for sy in (-1, 1):
                tangent = (-sy / math.sqrt(2), sx / math.sqrt(2), 0)
                joint(
                    f"{tag}-axial-{sx}-{sy}",
                    grip,
                    (x + sx * bolt, sy * bolt, top_z),
                    scale(Z, -1),
                    tangent,
                    rotor=g.shaft,
                )
    for label, x, z, grip, rotor in (
        ("G1-lock", 0, 31, 55, 1),
        ("G2-lock", -200, 132, 70, 2),
        ("G3-lock", -200, 248, 60, 2),
        ("G4-lock", 0, 250, 80, 3),
        ("S2-coupler", -200, 164, 40, 2),
        ("handwheel-lock", 0, -44, 42, 1),
    ):
        joint(label, grip, (x, -grip / 2, z), Y, X, rotor=rotor)
    instance("handwheel", design("HANDWHEEL", "handwheel"), rotor=1)
    for label, bore, od, h, z, x, rotor in (
        ("S1-low", 30.6, 34.5, 10.5, 19, 0, 1),
        ("S2-low", 35.6, 39.5, 8.8, 21, -200, 2),
        ("S2-high", 35.6, 39.5, 9.7, 259.3, -200, 2),
        ("S3-low", 45.6, 50, 2.2, 181.5, 0, 3),
        ("S3-high", 45.6, 50, 18.8, 246.2, 0, 3),
    ):
        instance(
            label + "-spacer",
            design(
                label + "-SPACER",
                "ring",
                bore=bore,
                od=od,
                h=h,
                cross_z=12
                if label == "S1-low"
                else 3.8
                if label == "S3-high"
                else None,
            ),
            (x, 0, z),
            rotor=rotor,
        )

    # Replace the six catalog bearings with removable flanged plain bushings.
    types = (
        (30, 72, 19, 108, 104, 160, 48, 48, 8),
        (35, 80, 21, 116, 112, 168, 50, 52, 8),
        (45, 100, 25, 136, 132, 188, 58, 62, 12),
    )
    seats = (
        ("S1-low", 0, 0, 0, False),
        ("S1-inner", 0, 129.5, 0, True),
        ("S2-low", -200, 0, 1, False),
        ("S2-high", -200, 269, 1, False),
        ("S3-inner", 0, 156.5, 2, True),
        ("S3-high", 0, 265, 2, False),
    )
    for label, x, z, ti, internal in seats:
        bore, od, w, body, groove, flange, bolt, cap_bolt, gz = types[ti]
        bushing = design(f"BUSH-{bore}", "bushing", bore=bore + 0.6, od=od, h=w)
        bframe = IDENTITY if internal else (X, scale(Y, -1), scale(Z, -1))
        instance(label + "-bush", bushing, (x, 0, z if internal else z + w), bframe)
        cap = design(
            f"CAP-{bore}", "bearing_cap", bore=bore + 10, od=body, bolt=cap_bolt
        )
        cap_z = z - 3.2 if internal else z + w + 0.2
        instance(label + "-cap", cap, (x, 0, cap_z), rz(180))
        for n in range(3):
            a = math.radians(-90 + n * 120)
            xx, yy = x + cap_bolt * math.cos(a), cap_bolt * math.sin(a)
            recessed = label == "S3-inner"
            joint(
                label + f"-retainer-{n + 1}",
                w + 3.2 - (2 if recessed else 0),
                (xx, yy, z + w - 2 if recessed else cap_z if internal else cap_z + 3),
                Z if internal and not recessed else scale(Z, -1),
                (math.cos(a), math.sin(a), 0),
                small=True,
            )
        if not internal:
            p = design(f"POD-{bore}", "pod", ti=ti)
            instance(label + "-pod", p, (x, 0, z), rz(180))
            half = design(f"POD-{bore}-HALF", "pod_half", ti=ti)
            instance(label + "-flange-A", half, (x, 0, z + gz))
            instance(label + "-flange-B", half, (x, 0, z + gz), rz(180))
    instance("inner-cradle", design("CARRIER-CRADLE", "cradle"))
    instance(
        "rear-carrier-arm",
        design("CARRIER-ARM", "carrier_arm", rear_bolt_x=REAR_CARRIER_BOLT_X),
    )
    joint("carrier-tenon", 14, (0, 89, 160.5), scale(Z, -1), X)

    # All panel holes and connector placements come from the same register.
    panels = {}
    for name, u, v, nu, nv, t, o, frame, outer in (
        ("FLOOR", RIGHT - LEFT, 2 * HALF, 3, 2, 8, (LEFT, -HALF, 0), IDENTITY, 0),
        ("TOP", RIGHT - LEFT, 2 * HALF, 3, 2, 7, (LEFT, -HALF, 283), IDENTITY, 7),
        (
            "REAR",
            OUT_RIGHT - OUT_LEFT,
            290,
            3,
            2,
            8,
            (OUT_LEFT, HALF + 8, 0),
            (X, Z, scale(Y, -1)),
            0,
        ),
        (
            "FRONT",
            OUT_RIGHT - OUT_LEFT,
            290,
            3,
            2,
            7,
            (OUT_LEFT, -HALF, 0),
            (X, Z, scale(Y, -1)),
            7,
        ),
        ("LEFT", 2 * HALF, 290, 2, 2, 8, (OUT_LEFT, -HALF, 0), (Y, Z, X), 0),
        ("RIGHT", 2 * HALF, 290, 2, 2, 8, (RIGHT, -HALF, 0), (Y, Z, X), 8),
    ):
        panels[name] = dict(
            u=u,
            v=v,
            nu=nu,
            nv=nv,
            t=t,
            origin=o,
            frame=frame,
            outer=outer,
            holes=[],
            recesses=[],
            large=[],
        )

    def phole(name, u, v, large=None, recess=True, transverse=None):
        p = panels[name]
        if large is not None:
            p["large"].append((u, v, large))
            return
        p["holes"].append((u, v))
        if recess:
            p["recesses"].append((u, v, transverse or (1, 0)))

    def panel_pin(label, name, u, v, extra=6, tangent=None):
        p = panels[name]
        n = scale(p["frame"][2], 1 if p["outer"] == 0 else -1)
        t = tangent or p["frame"][0]
        uv_t = tuple(sum(t[k] * p["frame"][i][k] for k in range(3)) for i in (0, 1))
        phole(name, u, v, transverse=uv_t)
        at = point(p["origin"], p["frame"], (u, v, p["outer"]))
        joint(label, p["t"] + extra - 2.4, add(at, scale(n, 2.4)), n, t)

    for name in ("FLOOR", "TOP"):
        for x, ti in ((0, 0), (-200, 1)) if name == "FLOOR" else ((0, 2), (-200, 1)):
            bore, od, w, body, groove, flange, bolt, cap_bolt, gz = types[ti]
            phole(name, x - LEFT, HALF, large=body + 0.4)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    panel_pin(
                        f"{name}-pod-{x}-{sx}-{sy}",
                        name,
                        x + sx * bolt - LEFT,
                        HALF + sy * bolt,
                    )
    for x in (-REAR_CARRIER_BOLT_X, REAR_CARRIER_BOLT_X):
        panel_pin(
            f"rear-carrier-{x}", "REAR", x - OUT_LEFT, 153.5, extra=6.0, tangent=Z
        )

    strap = design("STRAP-40", "strap")
    for name, p in panels.items():
        locations = []
        if name in ("FLOOR", "TOP"):
            locations += [(x - LEFT, HALF, False) for x in (-310, -105, 125)]
            locations += [
                (p["u"] * i / 3, HALF + y, True) for i in (1, 2) for y in (-115, 115)
            ]
        elif name in ("FRONT", "REAR"):
            locations += [
                (p["u"] * i / 3, z, True) for i in (1, 2) for z in (24, 174, 266)
            ]
            locations += [(p["u"] * (i + 0.5) / 3, 145, False) for i in range(3)]
        else:
            locations += [(HALF, z, True) for z in (24, 174, 266)]
            locations += [(HALF + y, 145, False) for y in (-100, 100)]
        for index, (u, v, along_u) in enumerate(locations):
            a = p["frame"][0 if along_u else 1]
            n = scale(p["frame"][2], 1 if p["outer"] == 0 else -1)
            b = cross(n, a)
            inside = point(p["origin"], p["frame"], (u, v, p["t"] - p["outer"]))
            instance(
                f"{name}-strap-{index + 1}",
                strap,
                add(add(inside, scale(a, -20)), scale(b, -8)),
                (a, b, n),
            )
            for sign in (-1, 1):
                uv = (u + sign * 12 if along_u else u, v if along_u else v + sign * 12)
                panel_pin(f"{name}-strap-{index + 1}-{sign}", name, *uv, tangent=b)

    # L brackets at every box edge. A bracket's two hole axes enter its legs.
    bracket = design("BRACKET-L30", "bracket")

    def corner(label, origin, a, b, c, first, uv1, second, uv2):
        assert cross(a, b) == c
        instance(label, bracket, origin, (a, b, c))
        panel_pin(label + "-A", first, *uv1, tangent=b)
        panel_pin(label + "-B", second, *uv2, tangent=b)

    for sx in (-1, 1):
        for sy in (-1, 1):
            xx = LEFT if sx < 0 else RIGHT
            yy = -HALF if sy < 0 else HALF
            a = scale(X, -sx)
            c = scale(Y, -sy)
            b = cross(c, a)
            for z in (24, 174, 266):
                o = (xx, yy, z - 8 * b[2])
                rear = "FRONT" if sy < 0 else "REAR"
                side = "LEFT" if sx < 0 else "RIGHT"
                # horizontal leg is normal c; upright leg is normal a.
                corner(
                    f"corner-{sx}-{sy}-{z}",
                    o,
                    a,
                    b,
                    c,
                    rear,
                    (xx + 18 * a[0] - OUT_LEFT, z),
                    side,
                    (yy + 18 * c[1] + HALF, z),
                )
    for top in (False, True):
        name = "TOP" if top else "FLOOR"
        zz = 283 if top else 8
        c = scale(Z, -1 if top else 1)
        for sx in (-1, 1):
            a = scale(X, -sx)
            b = cross(c, a)
            xx = LEFT if sx < 0 else RIGHT
            for yy in (-100, 100):
                o = add((xx, yy, zz), scale(b, -8))
                side = "LEFT" if sx < 0 else "RIGHT"
                corner(
                    f"{name}-side-{sx}-{yy}",
                    o,
                    a,
                    b,
                    c,
                    name,
                    (xx + 18 * a[0] - LEFT, yy + HALF),
                    side,
                    (yy + HALF, zz + 18 * c[2]),
                )
        for sy in (-1, 1):
            a = scale(Y, -sy)
            b = cross(c, a)
            yy = -HALF if sy < 0 else HALF
            for xx in (-310, -105, 125):
                o = add((xx, yy, zz), scale(b, -8))
                end = "FRONT" if sy < 0 else "REAR"
                corner(
                    f"{name}-end-{sy}-{xx}",
                    o,
                    a,
                    b,
                    c,
                    name,
                    (xx - LEFT, yy + 18 * a[1] + HALF),
                    end,
                    (xx - OUT_LEFT, zz + 18 * c[2]),
                )

    foot = design("FOOT-76", "foot")
    for ix, xx in enumerate((LEFT + 35, RIGHT - 35)):
        for iy, yy in enumerate((-HALF + 35, HALF - 35)):
            instance(f"foot-{ix}-{iy}", foot, (xx, yy, 0))
            for sign in (-1, 1):
                phole("FLOOR", xx + sign * 23 - LEFT, yy + HALF, recess=False)
                joint(f"foot-{ix}-{iy}-{sign}", 13.6, (xx + sign * 23, yy, -5.6), Z, X)

    # Bake each tile's shared holes into its own editable parameter record.
    for name, p in panels.items():
        du, dv = p["u"] / p["nu"], p["v"] / p["nv"]
        for i in range(p["nu"]):
            for j in range(p["nv"]):
                u0, v0 = (
                    i * du + (0 if i == 0 else 0.125),
                    j * dv + (0 if j == 0 else 0.125),
                )
                u1, v1 = (
                    (i + 1) * du - (0 if i == p["nu"] - 1 else 0.125),
                    (j + 1) * dv - (0 if j == p["nv"] - 1 else 0.125),
                )
                tag = f"{name}-{i + 1}{j + 1}"

                def nearby(rows, radius):
                    return [
                        row
                        for row in rows
                        if u0 - radius(row) <= row[0] <= u1 + radius(row)
                        and v0 - radius(row) <= row[1] <= v1 + radius(row)
                    ]

                part = design(
                    tag,
                    "panel",
                    panel_group=name,
                    u0=u0,
                    v0=v0,
                    du=u1 - u0,
                    dv=v1 - v0,
                    t=p["t"],
                    outer=p["outer"],
                    holes=nearby(p["holes"], lambda r: 3.2),
                    recesses=nearby(p["recesses"], lambda r: 6),
                    large=nearby(p["large"], lambda r: r[2] / 2),
                )
                instance(tag, part, p["origin"], p["frame"])

    # Small first-article coupons; these are separate from production quantities.
    for small in (False, True):
        design(
            "TEST-PIN-" + ("S4" if small else "L6"),
            "pin_test",
            small=small,
            coupon=True,
        )
    for d, flat in ((35, 1.5), (40, 2), (50, 2)):
        design(f"TEST-D{d}-MALE", "d_test_male", d=d, flat=flat, coupon=True)
        design(f"TEST-D{d}-FEMALE", "d_test_female", d=d, flat=flat, coupon=True)
    design("TEST-BUTTERFLY", "butterfly_test", coupon=True)
    for d in (30, 35, 45):
        design(f"TEST-JOURNAL-{d}", "journal_test", d=d, coupon=True)
    for male in (True, False):
        design(
            "TEST-COUPLER-" + ("M" if male else "F"),
            "coupler_test",
            male=male,
            coupon=True,
        )
    for idx in range(4):
        design(f"TEST-TEETH-G{idx + 1}", "tooth_test", gear=idx, coupon=True)

    quantities = Counter(o["part"] for o in instances)
    first = {
        "BUSH-30": 1,
        "BUSH-35": 1,
        "BUSH-45": 1,
        "POD-30": 1,
        "POD-30-HALF": 2,
        "CAP-30": 1,
        "PIN-S4-22.2": 3,
        "KEEPER-S4": 3,
        "PIN-L6-11.6": 1,
        "PIN-L6-40": 1,
        "KEEPER-L6": 2,
        "KEY-BUTTERFLY": 1,
    }
    for name, d in designs.items():
        d["quantity"] = 1 if d.get("coupon") else quantities[name]
        d["first_batch"] = 1 if d.get("coupon") else first.get(name, 0)
        assert 0 <= d["first_batch"] <= d["quantity"]
    assert len({x["id"] for x in instances}) == len(instances)
    return dict(
        schema=1,
        units="mm",
        source_sha256=SOURCE_SHA,
        assumptions=dict(
            printer_bed_mm=[220, 220, 250],
            brim_each_side_mm=8,
            gear_normal_tooth_thinning_per_gear_mm=0.10,
            gear_pair_normal_backlash_mm=0.20,
            d_bore_radial_clearance_mm=0.20,
            bushing_radial_clearance_mm=0.30,
            panel_seam_mm=0.25,
            gear_seam_mm=0.15,
            hand_turn_only=True,
        ),
        designs=list(designs.values()),
        instances=instances,
        joints=joints,
    )
