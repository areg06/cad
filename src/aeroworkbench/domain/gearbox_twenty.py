"""User-selected half-size, enclosed, twenty-piece print prototype.

The original Steel 45 design is untouched. Fits stay in printer millimetres;
nominal gear/shaft/bearing stations are scaled 1:2.
"""

import math
from dataclasses import asdict, replace

from .gearbox import GEARS

SCALE = 0.5
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
IDENTITY = (X, Y, Z)
GEARS_HALF = tuple(
    replace(
        g,
        module=g.module * SCALE,
        width=g.width * SCALE,
        bore=g.bore * SCALE,
        center_z=g.center_z * SCALE,
    )
    for g in GEARS
)
HALF = GEARS_HALF[1].outside / 2 + 2.75
INNER_LEFT = -100 - HALF
INNER_RIGHT = GEARS_HALF[3].outside / 2 + 2.75
OUT_LEFT, OUT_RIGHT = INNER_LEFT - 4, INNER_RIGHT + 4
SEAM = (OUT_LEFT + OUT_RIGHT) / 2
JOURNALS = (
    # bore, OD, width, bottom, flange on top, shaft, nominal centre
    (15, 36, 9.5, 0, True, 1, 4.75),
    (15, 36, 9.5, 64.75, False, 1, 69.5),
    (17.5, 40, 10.5, 0, True, 2, 5.25),
    (17.5, 40, 10.5, 134.5, False, 2, 139.75),
    (22.5, 50, 12.5, 78.25, True, 3, 84.5),
    (22.5, 50, 12.5, 132.5, False, 3, 138.75),
)
SHAFT_STATIONS = {
    1: (
        (-28, -4, 12.5),
        (-4, 9.8, 15),
        (9.8, 19.75, 21),
        (19.75, 64.75, 17.5),
        (64.75, 75, 15),
    ),
    2: (
        (-3, 0, 15),
        (0, 10.8, 17.5),
        (10.8, 21, 24),
        (21, 129.5, 20),
        (129.5, 145, 17.5),
    ),
    3: (
        (77.5, 91.05, 22.5),
        (91.05, 93.5, 29),
        (93.5, 132.2, 25),
        (132.2, 149, 22.5),
        (149, 173, 20),
    ),
}
FLATS = {1: (19.75, 64.75, 8), 2: (21, 129.5, 9), 3: (93.5, 132.2, 11.5)}


def offset_convex(points, clearance):
    """Outward normal offset of a counterclockwise convex polygon."""
    lines = []
    for a, b in zip(points, points[1:] + points[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if not length or not math.isfinite(length):
            raise ValueError("Polygon needs finite distinct vertices")
        n = (dy / length, -dx / length)
        lines.append((n, n[0] * a[0] + n[1] * a[1] + clearance))
    result = []
    for i, (b, cb) in enumerate(lines):
        a, ca = lines[i - 1]
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-12:
            raise ValueError("Offset needs nonparallel adjacent edges")
        result.append(((ca * b[1] - a[1] * cb) / det, (a[0] * cb - ca * b[0]) / det))
    return result


def carrier_key():
    return [(-4, 84.1), (4, 84.1), (7, 90.5), (-7, 90.5)]


def front_key(x):
    return [
        (x - 1.2, -HALF - 0.2),
        (x + 1.2, -HALF - 0.2),
        (x + 2.4, -HALF + 4.8),
        (x - 2.4, -HALF + 4.8),
    ]


def layout():
    parts = []

    def add(id, kind, origin=(0, 0, 0), frame=IDENTITY, rotor=0, **parameters):
        parts.append(
            dict(
                id=id,
                kind=kind,
                origin=origin,
                frame=frame,
                rotor=rotor,
                parameters=parameters,
            )
        )

    for n, name in (
        (1, "01_INPUT_SHAFT"),
        (2, "02_INTERMEDIATE_SHAFT"),
        (3, "03_OUTPUT_SHAFT"),
    ):
        add(
            name,
            "shaft",
            (-100 if n == 2 else 0, 0, 0),
            rotor=n,
            shaft=n,
            stations=SHAFT_STATIONS[n],
            flat=FLATS[n],
        )
    for i, name in enumerate(
        (
            "04_INPUT_PINION_37_RH",
            "05_INTERMEDIATE_WHEEL_156_LH",
            "06_INTERMEDIATE_PINION_33",
            "07_OUTPUT_WHEEL_127",
        )
    ):
        g = GEARS_HALF[i]
        add(
            name,
            "gear",
            (-100 if g.shaft == 2 else 0, 0, 0),
            rotor=g.shaft,
            index=i,
            gear=asdict(g),
            normal_thinning=0.10,
            d_bore=g.bore + 0.4,
            d_flat=(8.2, 9.2, 9.2, 11.7)[i],
        )
    for i, (bore, od, h, z, top, shaft, center) in enumerate(JOURNALS, 8):
        names = (
            "INPUT_LOWER",
            "INPUT_INNER",
            "INTERMEDIATE_LOWER",
            "INTERMEDIATE_UPPER",
            "OUTPUT_INNER",
            "OUTPUT_UPPER",
        )
        frame = (X, (0, -1, 0), (0, 0, -1)) if top else IDENTITY
        add(
            f"{i:02d}_BUSH_{names[i - 8]}",
            "bush",
            (-100 if shaft == 2 else 0, 0, z + h if top else z),
            frame=frame,
            bore=bore + 0.6,
            od=od,
            h=h,
            flange_od=od + 8,
            flange_h=1.6,
            nominal_center=center,
            shaft=shaft,
        )
    add("14_INTERNAL_CARRIER", "carrier")
    add("15_HOUSING_LEFT", "main", side="left")
    add("16_HOUSING_RIGHT", "main", side="right")
    add("17_FRONT_LEFT", "front", side="left")
    add("18_FRONT_RIGHT", "front", side="right")
    add("19_TOP_LEFT", "top", side="left")
    add("20_TOP_RIGHT", "top", side="right")
    assert len(parts) == 20 and len({p["id"] for p in parts}) == 20
    assert all(
        abs((GEARS_HALF[i].pitch + GEARS_HALF[i + 1].pitch) / 2 - 100) < 1e-9
        for i in (0, 2)
    )
    return dict(
        schema=1,
        version="v2-twenty-half",
        scale=SCALE,
        units="mm",
        parts=parts,
        printer_mm=[220, 220, 250],
        brim_each_side_mm=8,
        shafts_axis_x_mm={"1": 0, "2": -100, "3": 0},
        stage_centres_z_mm=[41, 106],
        nominal_shaft_end_gap_mm=2.5,
        reduction=156 * 127 / (37 * 33),
        assumptions=dict(
            material="PETG starting assumption",
            hand_turn_only=True,
            wall_mm=4,
            rear_wall_mm=8,
            cover_mm=3.5,
            plain_bushing_radial_clearance_mm=0.3,
            gear_bore_radial_clearance_mm=0.2,
            integral_joint_clearance_mm=0.3,
            joint_latch_deflection_approx_mm=0.45,
            loose_fasteners=0,
            shaft_collars_and_gear_hubs="Integral axial locating features",
            separate_stand_or_handwheel=False,
            display_orientation=(
                "Rest on the flat rear wall; drawing remains X-Z front"
            ),
            physical_snap_fit_and_wear="NOT VALIDATED",
        ),
    )
