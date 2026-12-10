"""Host-independent six-link geometry transcribed from the user's animation.

Coordinates are model millimetres, D=(0,0), +Y up. Phi advances clockwise.
The drawing's MU converts drawing mm to metres; scale converts real to model.
"""

import math
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class MechanismSpec:
    variant: int = 1
    scale: float = 0.35
    drawing_mu_m_per_mm: float = 0.00175
    a_drawing: tuple = (200.0, -85.71428571428572)
    ab_drawing: float = 24.036013738063986
    bc_drawing: float = 145.64911488547588
    cd_drawing: float = 108.0
    ed_drawing: float = 120.0
    ef_drawing: float = 114.2857142857143
    alpha_deg: float = 50.0
    theta_zero_deg: float = -174.02285884301776
    branch: int = 0

    def __post_init__(self):
        values = (
            *self.a_drawing,
            self.scale,
            self.drawing_mu_m_per_mm,
            self.ab_drawing,
            self.bc_drawing,
            self.cd_drawing,
            self.ed_drawing,
            self.ef_drawing,
            self.alpha_deg,
            self.theta_zero_deg,
        )
        if any(not math.isfinite(x) for x in values):
            raise ValueError("Finite mechanism dimensions required")
        if self.variant != 1 or self.branch != 0:
            raise ValueError("This captured design is Variant1, circle branch0")
        if not 0.30 <= self.scale <= 0.35:
            raise ValueError("This print layout supports scale0.30..0.35")
        if (
            min(
                self.ab_drawing,
                self.bc_drawing,
                self.cd_drawing,
                self.ed_drawing,
                self.ef_drawing,
                self.drawing_mu_m_per_mm,
            )
            <= 0
        ):
            raise ValueError("Positive dimensions required")

    @property
    def factor(self):
        return self.drawing_mu_m_per_mm * 1000 * self.scale

    @property
    def a(self):
        return tuple(x * self.factor for x in self.a_drawing)

    def length(self, name):
        key = name.lower() + "_drawing"
        if not hasattr(self, key):
            key = name[::-1].lower() + "_drawing"
        return getattr(self, key) * self.factor

    def to_dict(self):
        return asdict(self)


def rotate(point, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return point[0] * c - point[1] * s, point[0] * s + point[1] * c


def intersections(a, ra, b, rb):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d <= 1e-12 or d > ra + rb + 1e-9 or d < abs(ra - rb) - 1e-9:
        raise ValueError("Linkage circles cannot intersect")
    along = (ra * ra - rb * rb + d * d) / (2 * d)
    h2 = ra * ra - along * along
    if h2 < -1e-8:
        raise ValueError("Negative circle-intersection radicand")
    h = math.sqrt(max(0.0, h2))
    x, y = a[0] + along * dx / d, a[1] + along * dy / d
    return (x - h * dy / d, y + h * dx / d), (x + h * dy / d, y - h * dx / d)


def position(phi_deg, spec=MechanismSpec()):
    if not math.isfinite(phi_deg):
        raise ValueError("Finite crank angle required")
    theta = spec.theta_zero_deg - phi_deg % 360
    d, a = (0.0, 0.0), spec.a
    v = rotate((spec.length("AB"), 0), theta)
    b = (a[0] + v[0], a[1] + v[1])
    c = intersections(b, spec.length("BC"), d, spec.length("CD"))[0]
    e = rotate(c, -spec.alpha_deg)
    e = tuple(x * spec.length("ED") / spec.length("CD") for x in e)
    rad = spec.length("EF") ** 2 - e[0] ** 2
    if rad < -1e-8:
        raise ValueError("The slider cannot reach this bell-crank position")
    f = (0.0, e[1] - math.sqrt(max(0.0, rad)))
    return dict(A=a, B=b, C=c, D=d, E=e, F=f)


def angle(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def poses(phi_deg, spec=MechanismSpec()):
    """Rigid poses of printable local coordinates; six bodies including ground."""
    p = position(phi_deg, spec)
    return {
        "fixed": (0.0, 0.0, 0.0),
        "crank": (*p["A"], angle(p["A"], p["B"])),
        "coupler": (*p["B"], angle(p["B"], p["C"])),
        "bell": (0.0, 0.0, angle(p["D"], p["C"])),
        "rod": (*p["E"], angle(p["E"], p["F"])),
        "slider": (*p["F"], 0.0),
    }


def envelope(spec=MechanismSpec()):
    points = [position(i / 2, spec) for i in range(720)]
    return {
        "slider_min_y": min(p["F"][1] for p in points),
        "slider_max_y": max(p["F"][1] for p in points),
        "slider_stroke_mm": max(p["F"][1] for p in points)
        - min(p["F"][1] for p in points),
        "sampling_deg": 0.5,
    }
