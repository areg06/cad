"""Lecturer-review gearbox inputs and kinematics; no CAD-host dependencies."""

from dataclasses import asdict, dataclass
from math import acos, atan, cos, degrees, isclose, radians, tan


@dataclass(frozen=True)
class Gear:
    name: str
    shaft: int
    teeth: int
    module: float
    width: float
    bore: float
    center_z: float
    beta: float = 0.0
    hand: int = 0
    phase: float = 0.0
    pressure_angle: float = 20.0

    @property
    def transverse_module(self):
        return self.module / cos(radians(self.beta))

    @property
    def transverse_pressure(self):
        return degrees(
            atan(tan(radians(self.pressure_angle)) / cos(radians(self.beta)))
        )

    @property
    def pitch(self):
        return self.teeth * self.transverse_module

    @property
    def outside(self):
        return self.pitch + 2 * self.module

    @property
    def root(self):
        return self.pitch - 2.5 * self.module

    @property
    def twist(self):
        return (
            degrees(2 * self.width * tan(radians(self.beta)) / self.pitch) * self.hand
        )


BETA = degrees(acos(0.965))
# Native fcgear has a tooth centred on +X. Odd 37 has a space on -X,
# facing the 156 wheel's +X tooth. Both centre-plane phases are zero.
GEARS = (
    Gear("G1_Input_37_RH", 1, 37, 2, 85, 35, 82, BETA, 1, 0),
    Gear("G2_Intermediate_156_LH", 2, 156, 2, 80, 40, 82, BETA, -1, 0),
    Gear("G3_Intermediate_33_Spur", 2, 33, 2.5, 55, 40, 212),
    Gear("G4_Output_127_Spur", 3, 127, 2.5, 50, 50, 212),
)
SHAFTS = {
    1: ((-56, -8, 25), (-8, 30, 30), (30, 129.5, 35), (129.5, 150, 30)),
    2: ((-6, 0, 30), (0, 30, 35), (30, 259, 40), (259, 290, 35)),
    3: ((155, 184, 45), (184, 246, 50), (246, 298, 45), (298, 346, 40)),
}
AXIS_X = {1: 0.0, 2: -200.0, 3: 0.0}
# shaft, designation, bore, OD, width, centre, contact angle, opposed direction
BEARINGS = (
    (1, "36306", 30, 72, 19, 9.5, 12, -1),
    (1, "36306", 30, 72, 19, 139, 12, 1),
    (2, "36307", 35, 80, 21, 10.5, 12, -1),
    (2, "36307", 35, 80, 21, 279.5, 12, 1),
    (3, "309", 45, 100, 25, 169, 0, 0),
    (3, "309", 45, 100, 25, 277.5, 0, 0),
)


def angles(input_degrees):
    return (
        input_degrees,
        -input_degrees * 37 / 156,
        input_degrees * 37 * 33 / (156 * 127),
    )


def validate_layout():
    """Analytic input checks, explicitly distinct from native solid checks."""
    for gear in GEARS:
        assert gear.teeth > 0 and 0 < gear.bore < gear.root
        assert gear.width > 0 and 0 <= gear.beta < 45 and gear.hand in (-1, 0, 1)
        bottom, top = gear.center_z - gear.width / 2, gear.center_z + gear.width / 2
        assert any(
            a <= bottom and top <= b and d == gear.bore
            for a, b, d in SHAFTS[gear.shaft]
        )
    for shaft, _, bore, _, width, center, _, _ in BEARINGS:
        assert any(
            a <= center - width / 2 and center + width / 2 <= b and d == bore
            for a, b, d in SHAFTS[shaft]
        )
    distances = [(GEARS[i].pitch + GEARS[i + 1].pitch) / 2 for i in (0, 2)]
    assert all(isclose(d, 200, abs_tol=1e-10) for d in distances)
    assert SHAFTS[3][0][0] - SHAFTS[1][-1][1] == 5
    assert GEARS[0].hand == -GEARS[1].hand
    # At each z, angular tooth phase sums (weighted by tooth counts) are
    # constant: opposing helices cancel exactly, as do both velocity terms.
    helix_slope = sum(g.teeth * radians(g.twist) / g.width for g in GEARS[:2])
    assert abs(helix_slope) < 1e-12
    return {
        "kind": "analytic input/kinematic checks; not BRep or manual UI evidence",
        "status": "PASS",
        "units": "mm, degrees",
        "center_distances_mm": distances,
        "shaft_end_gap_mm": 5,
        "helix_angle_deg": BETA,
        "stage1_speed_ratio": -37 / 156,
        "stage2_speed_ratio": -33 / 127,
        "overall_reduction": 156 * 127 / (37 * 33),
        "same_input_output_direction": True,
        "gear_dimensions": [
            {
                **asdict(g),
                "pitch": g.pitch,
                "outside": g.outside,
                "root": g.root,
                "twist_deg": g.twist,
            }
            for g in GEARS
        ],
        "bearing_seat_spans_match": True,
        "theoretical_backlash_mm": 0,
        "helix_phase_slope_residual": helix_slope,
    }
