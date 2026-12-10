"""Actual solid parts and rigid assembly for the captured Variant1 mechanism."""

import math
from dataclasses import dataclass

from aeroworkbench.domain.coursework_mechanism import (
    MechanismSpec,
    envelope,
    poses,
    rotate,
)

from .print_geometry import valid_solid

COLORS = {
    "fixed": (0.26, 0.31, 0.37),
    "crank": (0.85, 0.28, 0.06),
    "coupler": (0.17, 0.54, 0.24),
    "bell": (0.44, 0.28, 0.91),
    "rod": (0.09, 0.44, 0.76),
    "slider": (0.76, 0.15, 0.36),
    "hardware": (0.73, 0.75, 0.78),
    "spacer": (0.90, 0.79, 0.34),
    "bearing": (0.06, 0.68, 0.73),
}


@dataclass
class KitPart:
    name: str
    shape: object
    group: str
    printable: bool = True
    note: str = ""
    color: str = ""


def v(x=0, y=0, z=0):
    import FreeCAD as App

    return App.Vector(x, y, z)


def box(dx, dy, dz, x=0, y=0, z=0):
    import Part

    return Part.makeBox(dx, dy, dz, v(x, y, z))


def cyl(radius, height, x=0, y=0, z=0):
    import Part

    return Part.makeCylinder(radius, height, v(x, y, z))


def face(points):
    import Part

    verts = [v(*p) for p in points]
    return Part.Face(Part.makePolygon(verts + verts[:1]))


def bore(shape, points, diameter=8.3):
    for x, y in points:
        shape = shape.cut(cyl(diameter / 2, 50, x, y, -5))
    return valid_solid(shape.removeSplitter())


def capsule(a, b, width, height=4, z=10, eyes=True):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    quad = [
        (a[0] + nx, a[1] + ny, z),
        (b[0] + nx, b[1] + ny, z),
        (b[0] - nx, b[1] - ny, z),
        (a[0] - nx, a[1] - ny, z),
    ]
    result = face(quad).extrude(v(0, 0, height))
    for p in (a, b):
        result = result.fuse(cyl(7.4 if eyes else width / 2, height, *p, z))
    return result.removeSplitter()


def rail(y0, length, right=True):
    # 45-degree inward ramp captures the shoe without support under the lip.
    section = [(6, 5), (14, 5), (14, 9.4), (4.5, 9.4), (6, 7.9)]
    sign = 1 if right else -1
    points = [(x * sign, y0, z) for x, z in section]
    return face(points).extrude(v(0, length, 0))


def sleeve(length):
    return bore(cyl(3.9, length), [(0, 0)], 4.4)


def guide_latch(end_y, release_mm=0):
    """Sliding dovetail stop with two side-release cantilevers.

    release_mm describes a linear geometric release envelope, not an elastic
    simulation. Actual PETG flex, fit and fatigue require a physical coupon.
    """
    if not 0 <= release_mm <= 1.2:
        raise ValueError("Latch release envelope must be between 0 and 1.2mm")
    stop = box(28, 6, 6, -14, end_y - 3, 5)
    for sign in (-1, 1):
        x = sign * 10
        section = [(x - 2.5, 2), (x + 2.5, 2), (x + 1, 5.1), (x - 1, 5.1)]
        foot = face([(a, end_y - 2.4, z) for a, z in section]).extrude(v(0, 4.8, 0))
        stop = stop.fuse(foot)
        # Cantilevers lie in the XY print plane. Root overlaps the crossbar;
        # the hook's shallow lead-in faces the negative-Y insertion direction.
        outline = [
            (13, 1),
            (17.3, 1),
            (17.3, 17),
            (18.5, 19),
            (18.5, 21),
            (15.7, 21),
            (15.7, 5),
            (14.5, 3.5),
            (13, 3),
        ]
        points = []
        for a, y in outline:
            offset = release_mm * max(0, y - 3) / 18
            points.append((sign * (a - offset), end_y + y, 5))
        # Arms share the crossbar's top face so inverted printing puts the
        # entire cantilever length directly on the bed, without support.
        stop = stop.fuse(face(points).extrude(v(0, 0, 6)))
    return valid_solid(stop.removeSplitter())


def latch_base(base, end_y):
    """Undercut tracks retain the stop vertically; hooks retain it along Y."""
    for sign in (-1, 1):
        x = sign * 10
        # Approximately0.35mm X clearance per flank and0.3mm floor clearance.
        section = [(x - 3, 1.7), (x + 3, 1.7), (x + 1.3, 5.2), (x - 1.3, 5.2)]
        channel = face([(a, end_y - 2.7, z) for a, z in section]).extrude(v(0, 32.7, 0))
        base = base.cut(channel)
        # Feet drop into these open launch pockets, then slide26mm toward F.
        base = base.cut(box(6, 7, 3.5, x - 3, end_y + 23, 1.7))
        catch_x = 17.8 if sign > 0 else -21
        base = base.fuse(box(3.2, 3, 6.6, catch_x, end_y + 21.3, 5))
    return valid_solid(base.removeSplitter())


def transform(shape, pose):
    result = shape.copy(True, False)
    result.rotate(v(), v(0, 0, 1), pose[2])
    result.translate(v(pose[0], pose[1], 0))
    return result


def build_parts(spec=MechanismSpec(), *, low_metal=False):
    """Keep revision2 reproducible; explicitly opt into revision3 low-metal parts."""
    env = envelope(spec)
    low, high = env["slider_min_y"] - 14, env["slider_max_y"] + 16
    end_y = high - 1
    parts = []

    def add(name, shape, group="fixed", printable=True, note="", color=""):
        parts.append(
            KitPart(
                name, valid_solid(shape.removeSplitter()), group, printable, note, color
            )
        )

    # Bed-fitting rigid ground, with recessed pivot screw heads underneath.
    xmin, xmax, ymin, ymax = -50, spec.a[0] + 29, low - 6, 13
    base = box(xmax - xmin, ymax - ymin, 5, xmin, ymin)
    for x, y in (spec.a, (0, 0)):
        base = base.fuse(cyl(8, 4.8, x, y, 5))
        base = base.cut(cyl(2.2, 20, x, y, -1))
        base = base.cut(cyl(4.2, 2.5, x, y, 0))
    for right in (False, True):
        base = base.fuse(rail(low, high - low - 4, right))
    # Nuts drop into open-top pockets; the removable cap retains them. With
    # the cap off, no tall entrance boss obstructs endwise slider insertion.
    for x in () if low_metal else (-10, 10):
        pocket = face(
            [
                (
                    x + 6 / math.sqrt(3) * math.cos(i * math.tau / 6),
                    end_y + 6 / math.sqrt(3) * math.sin(i * math.tau / 6),
                    1.5,
                )
                for i in range(6)
            ]
        ).extrude(v(0, 0, 3.6))
        base = base.cut(pocket)
        # Blind tip relief below the nut pocket; keep the bed face closed.
        base = base.cut(cyl(1.7, 5, x, end_y, 0.7))
    base = base.fuse(box(12, 2.4, 4.4, -6, low, 5))
    if low_metal:
        base = latch_base(base, end_y)
    add(
        "01-base-and-guide",
        base,
        note="Flat face down; integrated A/D supports and captive guide",
    )

    ab, bc = spec.length("AB"), spec.length("BC")
    cd, ed, ef = (spec.length(n) for n in ("CD", "ED", "EF"))
    # Faceted edge is a handwheel. No tall handle intersects the overpassing rod.
    disk = face(
        [
            (22 * math.cos(i * math.tau / 48), 22 * math.sin(i * math.tau / 48), 10)
            for i in range(48)
        ]
    ).extrude(v(0, 0, 4))
    add("02-crank-wheel-AB", bore(disk, [(0, 0), (ab, 0)]), "crank")
    add(
        "03-connecting-link-BC",
        bore(capsule((0, 0), (bc, 0), 9.5, z=20), [(0, 0), (bc, 0)]),
        "coupler",
    )
    c, e = (cd, 0), rotate((ed, 0), -spec.alpha_deg)
    # Source link3 is a rigid two-arm angle. Its dashed C-E construction line
    # does not represent a third physical arm or a triangular frame.
    bell = capsule((0, 0), c, 10).fuse(capsule((0, 0), e, 10))
    add(
        "04-bell-crank-CDE",
        bore(bell, [(0, 0), c, e]),
        "bell",
        note="Scheme link3: rigid V-shaped CD/DE arms; fixed-location pivot D",
    )
    add(
        "05-output-link-EF",
        bore(capsule((0, 0), (ef, 0), 9.5, z=20), [(0, 0), (ef, 0)]),
        "rod",
    )

    # Two shoes separated by the lower washer's access recess remain joined
    # by the upper flange. The diagonal shoulders match the 45-degree guide.
    shoe = [
        (-5.5, 5.6),
        (5.5, 5.6),
        (5.5, 7.4),
        (3.9, 9.0),
        (3.9, 10.1),
        (-3.9, 10.1),
        (-3.9, 9.0),
        (-5.5, 7.4),
    ]
    slider = face([(x, -10, z) for x, z in shoe]).extrude(v(0, 20, 0))
    slider = slider.fuse(box(18, 20, 4, -9, -10, 10))
    slider = slider.cut(cyl(6.2, 10.8, 0, 0, -1))
    add(
        "06-captive-slider-F",
        bore(slider, [(0, 0)]),
        "slider",
        note="Print flange down: rotate180deg about X; shoes face up",
    )
    stop = (
        guide_latch(end_y)
        if low_metal
        else bore(box(28, 6, 6, -14, end_y - 3, 5), [(-10, end_y), (10, end_y)], 3.4)
    )
    add(
        "07-removable-guide-stop",
        stop,
        note=(
            "Print inverted, crossbar top down; drop feet in launch pockets, "
            "slide26mm toward F; squeeze both hooks inward to release"
            if low_metal
            else "Flat face down; fit after sliding F into the open guide entrance"
        ),
    )

    def joint(tag, xy, group, fixed=False):
        x, y = xy
        h = 4.4 if fixed else 14.4
        bush = sleeve(h)
        bush.translate(v(x, y, 9.8))
        add(
            f"08-bushing-{'short' if fixed else 'long'}--{tag}",
            bush,
            group,
            color="bearing" if low_metal else "spacer",
            note="Printed plain-bearing sleeve, not a ball bearing"
            if low_metal
            else "",
        )
        if not fixed:
            shim = bore(cyl(6, 5.6, x, y, 14.2), [(x, y)])
            add(f"09-interlink-spacer--{tag}", shim, group, color="spacer")
        top = 14.2 if fixed else 24.2
        # F has no bottom washer: a wide washer would foul the captive lips.
        # Its7.6mm button head bears directly on the7.8mm bushing instead.
        washers = [top] if fixed or tag == "F" else [8.8, top]
        for i, z in enumerate(washers):
            washer = bore(cyl(6, 1, x, y, z), [(x, y)], 4.4)
            if low_metal and z == top:
                # A stepped cup exposes the plain bearing as a real3D part.
                # The nut still seats on the original1mm web; screw engagement
                # and all bearing running gaps stay unchanged. An inward45deg
                # wall permits upright support-free print orientation.
                import Part

                washer = bore(cyl(6.8, 1, x, y, z), [(x, y)], 4.4)
                rim = cyl(6.8, 1.4, x, y, z + 1).cut(
                    Part.makeCone(4.5, 5.9, 1.4, v(x, y, z + 1))
                )
                washer = valid_solid(washer.fuse(rim).removeSplitter())
                key = f"11-visible-bearing-collar--{tag}"
                note = (
                    "Printed plain-bearing thrust collar; raised45deg rim, "
                    "original1mm nut seat; not a ball bearing"
                )
            else:
                key = (
                    f"10-printed-thrust-washer--{tag}-{i}"
                    if low_metal
                    else f"HW-M4-wide-washer--{tag}-{i}"
                )
                note = "12OD/4.4ID x1mm; print flat and solid" if low_metal else ""
            add(
                key,
                washer,
                group,
                low_metal,
                color="bearing"
                if low_metal and z == top
                else "spacer"
                if low_metal
                else "hardware",
                note=note,
            )
        seat = 2.5 if fixed else (9.8 if tag == "F" else 8.8)
        length = 16 if fixed else 25
        screw = cyl(3.8, 2.2, x, y, seat - 2.2).fuse(cyl(2, length, x, y, seat))
        add(
            f"HW-M4x{length}-button-screw--{tag}",
            screw,
            group,
            False,
            note="Envelope only; threads and drive recess omitted",
            color="hardware",
        )
        nut_z = top + 1
        nut = face(
            [
                (
                    x + 7 / math.sqrt(3) * math.cos(i * math.tau / 6),
                    y + 7 / math.sqrt(3) * math.sin(i * math.tau / 6),
                    nut_z,
                )
                for i in range(6)
            ]
        ).extrude(v(0, 0, 3.2))
        add(
            f"HW-M4-nut--{tag}",
            bore(nut, [(x, y)], 4.4),
            group,
            False,
            note="Envelope only; regular M4 nut, not a printed thread",
            color="hardware",
        )

    joint("A", spec.a, "fixed", True)
    joint("D", (0, 0), "fixed", True)
    joint("B", (ab, 0), "crank")
    joint("C", c, "bell")
    joint("E", e, "bell")
    joint("F", (0, 0), "slider")
    for i, x in enumerate(() if low_metal else (-10, 10)):
        screw = cyl(2.85, 1.7, x, end_y, 11).fuse(cyl(1.5, 10, x, end_y, 1))
        add(
            f"HW-M3x10-guide-stop-screw--{i}",
            screw,
            printable=False,
            note="Envelope only; installs vertically from above",
            color="hardware",
        )
        nut = face(
            [
                (
                    x + 5.5 / math.sqrt(3) * math.cos(j * math.tau / 6),
                    end_y + 5.5 / math.sqrt(3) * math.sin(j * math.tau / 6),
                    2.6,
                )
                for j in range(6)
            ]
        ).extrude(v(0, 0, 2.4))
        add(
            f"HW-M3-guide-stop-nut--{i}",
            bore(nut, [(x, end_y)], 3.4),
            printable=False,
            color="hardware",
        )

    # Coupons duplicate the functional section, without committing a full base.
    coupon = box(30, 30, 5, -15, -15)
    coupon = coupon.fuse(rail(-15, 30, True)).fuse(rail(-15, 30, False))
    add(
        "TEST-guide-clearance-coupon",
        coupon,
        "coupon",
        note="Slide the actual06-slider through this before printing the base",
    )
    coupon = box(38, 16, 4)
    for x, dia in ((7, 8.1), (19, 8.3), (31, 8.5)):
        coupon = bore(coupon, [(x, 8)], dia)
    add(
        "TEST-pivot-clearance-coupon",
        coupon,
        "coupon",
        note="Left to right holes8.1/8.3/8.5mm; use actual7.8OD bushing",
    )
    if low_metal:
        # Exact track/catch sections and full stop permit a small retention test.
        coupon = latch_base(box(48, 40, 5, -24, end_y - 5), end_y)
        add(
            "TEST-latch-fit-coupon",
            coupon,
            "coupon",
            note=(
                "Use actual07-stop; test slide, both release hooks and "
                "lift retention before full base"
            ),
        )
    return parts, {
        **env,
        "scale_real_to_model": spec.scale,
        "axis_spacing_A_D_xy_mm": spec.a,
        "link_centres_mm": {n: spec.length(n) for n in ("AB", "BC", "CD", "ED", "EF")},
        "layers_mm": {"lower": [10, 14], "upper": [20, 24]},
        "pivot_hole_mm": 8.3,
        "bushing_od_mm": 7.8,
        "bushing_id_mm": 4.4,
        "bushing_lengths_mm": [4.4, 14.4],
        "interlink_spacer_mm": 5.6,
        "guide_shoe_width_clearance_mm": 1.0,
        "guide_neck_width_clearance_mm": 1.2,
        "guide_floor_clearance_mm": 0.6,
        "axial_gap_each_link_face_mm": 0.2,
        "base_dimensions_mm": [xmax - xmin, ymax - ymin, 11.6 if low_metal else 9.8],
        "guide_entrance_y_mm": high - 4,
        "slider_extreme_to_end_stop_mm": 2.0,
        "design_revision": 3 if low_metal else 2,
        "metal_assembly_pieces": 12 if low_metal else 25,
        "guide_stop_retention": "Printed sliding dovetails and two side-release hooks"
        if low_metal
        else "TwoM3 screws/nuts",
        "latch_track_side_clearance_mm": 0.35 if low_metal else None,
        "latch_release_envelope_mm": 1.2 if low_metal else None,
        "latch_elastic_analysis": "UNRUN" if low_metal else None,
        "bearing_type": (
            "Printed plain-bearing sleeves, raised stepped thrust "
            "collars; no rolling elements"
        )
        if low_metal
        else "Printed sleeves",
        "bearing_collar_mm": {
            "outer_diameter": 13.6,
            "bore": 4.4,
            "nut_seat_thickness": 1,
            "rim_height_above_seat": 1.4,
            "minimum_rim_wall": 0.9,
        }
        if low_metal
        else None,
        "cde_form": "One rigid V-shaped CD/DE lever, no C-E brace",
        "D_connection": "Ground-fixed pivot centre; rotation about Z allowed",
        "CD_DE_connection": "Rigid, constant50deg relative angle",
        "hardware_geometry": "Nominal envelopes; threads and tool recesses omitted",
    }


def print_shape(part):
    result = part.shape.copy(True, False)
    if part.name.startswith("06-") or (
        part.name.startswith("07-") and "inverted" in part.note
    ):
        result.rotate(v(), v(1, 0, 0), 180)
    bb = result.optimalBoundingBox(False, False)
    result.translate(v(-bb.XMin, -bb.YMin, -bb.ZMin))
    return valid_solid(result)


def unique_print_parts(parts):
    groups = {}
    for p in parts:
        if p.printable:
            key = p.name.split("--")[0]
            groups.setdefault(key, []).append(p)
    return groups


def create_document(doc, parts, spec=MechanismSpec(), manifest=None):
    from .execution import native_command

    with native_command():
        doc.openTransaction("Create Variant1 rigid-V mechanism")
        try:
            root = _create_document(doc, parts, spec, manifest)
            doc.commitTransaction()
        except BaseException:
            doc.abortTransaction()
            raise
    return root


def _create_document(doc, parts, spec, manifest):
    import json

    import FreeCAD as App

    root = doc.addObject("App::DocumentObjectGroup", "CourseworkMechanism")
    root.Label = "Տարբերակ1 · Վեցօղակ մեխանիզմ / Six-link mechanism"
    root.addProperty("App::PropertyInteger", "DesignRevision", "Mechanism")
    root.DesignRevision = (
        (manifest or {}).get("interfaces", {}).get("design_revision", 2)
    )
    root.addProperty("App::PropertyString", "DPivot", "Mechanism")
    root.DPivot = "Fixed centre D; free rotation about Z; CD/DE rigidly joined"
    root.addProperty("App::PropertyString", "SpecJSON", "Mechanism")
    root.SpecJSON = json.dumps(spec.to_dict())
    root.addProperty("App::PropertyString", "ManifestJSON", "Mechanism")
    root.ManifestJSON = json.dumps(manifest or {})
    matrices = poses(0, spec)
    for i, part in enumerate(parts):
        if part.group == "coupon":
            continue
        obj = doc.addObject("Part::Feature", f"Piece{i:02d}")
        obj.Label = part.name
        obj.Shape = part.shape
        obj.addProperty("App::PropertyString", "MotionGroup", "Mechanism")
        obj.MotionGroup = part.group
        obj.addProperty("App::PropertyString", "PartKey", "Mechanism")
        obj.PartKey = part.name.split("--")[0]
        scheme_links = {
            "01-base-and-guide": 0,
            "02-crank-wheel-AB": 1,
            "03-connecting-link-BC": 2,
            "04-bell-crank-CDE": 3,
            "05-output-link-EF": 4,
            "06-captive-slider-F": 5,
        }
        if obj.PartKey in scheme_links:
            link = scheme_links[obj.PartKey]
            obj.addProperty("App::PropertyInteger", "SchemeLink", "Mechanism")
            obj.SchemeLink = link
            obj.Label += f" · օղակ {link} / link {link}"
        obj.addProperty("App::PropertyBool", "Printable", "Mechanism")
        obj.Printable = part.printable
        x, y, deg = matrices[part.group]
        # Shape primitives may carry a Location; compose rather than overwrite.
        pose = App.Placement(v(x, y, 0), App.Rotation(v(0, 0, 1), deg))
        obj.Placement = pose.multiply(part.shape.Placement)
        root.addObject(obj)
        if App.GuiUp:
            obj.ViewObject.ShapeColor = COLORS[part.color or part.group]
            obj.ViewObject.LineColor = (0.12, 0.14, 0.17)
            obj.ViewObject.DisplayMode = "Flat Lines"
    doc.recompute()
    return root


def cycle_check(parts, spec=MechanismSpec(), step_deg=5, progress=lambda _: None):
    """Exact BRep overlap at sampled poses; explicitly not a continuous proof."""
    import Part

    grouped = {}
    for p in parts:
        if p.group != "coupon":
            grouped.setdefault(p.group, []).append(p)
    local = {g: Part.makeCompound([p.shape for p in ps]) for g, ps in grouped.items()}
    tolerance = 1e-5
    checks, collisions = 0, []
    # A rigid group's internal clearances cannot change with crank angle.
    for g, ps in grouped.items():
        for i, a in enumerate(ps):
            for b in ps[i + 1 :]:
                if a.shape.BoundBox.intersect(b.shape.BoundBox):
                    checks += 1
                    volume = a.shape.common(b.shape).Volume
                    if volume > tolerance:
                        collisions.append([0, a.name, b.name, volume])
    groups = tuple(local)
    for phi in range(0, 360, step_deg):
        progress(phi)
        world = {g: transform(local[g], p) for g, p in poses(phi, spec).items()}
        for i, a in enumerate(groups):
            for b in groups[i + 1 :]:
                if world[a].BoundBox.intersect(world[b].BoundBox):
                    checks += 1
                    volume = world[a].common(world[b]).Volume
                    if volume > tolerance:
                        collisions.append([phi, a, b, volume])
    return {
        "sampling_deg": step_deg,
        "poses": len(range(0, 360, step_deg)),
        "exact_common_checks": checks,
        "volume_tolerance_mm3": tolerance,
        "collisions": collisions,
        "continuous_swept_proof": False,
    }
