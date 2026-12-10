"""Display-kit flow routes and dimensional screening; no engine CFD or polar."""

import math
from bisect import bisect_right
from dataclasses import asdict, dataclass
from functools import cached_property

from .engine_printing import EnginePrintSpec, rotor_rows
from .validation import number

FLOW_NOTICE = (
    "Illustrative air paths; particle speed is not physical "
    "airspeed. Colours identify paths, not pressure or temperature."
)


@dataclass(frozen=True)
class FlowInputs:
    lp_rpm: float = -30.0
    hp_rpm: float = 0.0
    axial_m_s: float = 0.0
    swirl_m_s: float = 0.0

    def __post_init__(self):
        for key, lo, hi in (
            ("lp_rpm", -60, 60),
            ("hp_rpm", -60, 60),
            ("axial_m_s", -5, 5),
            ("swirl_m_s", -5, 5),
        ):
            object.__setattr__(self, key, number(getattr(self, key), key, lo, hi))

    def to_dict(self):
        return asdict(self)


def section_screening(section, inputs):
    """Velocity triangle and Re from stated local airspeed/RPM, not solved flow."""
    if not isinstance(inputs, FlowInputs):
        raise ValueError("Typed display-flow inputs required")
    chord = number(section["chord_mm"], "section chord", 0.1, 100) / 1000
    radius = number(section["radius_mm"], "section radius", 1, 200) / 1000
    stagger = number(section["stagger_deg"], "stagger", -90, 90)
    group = section["group"]
    if group not in ("lp", "hp", "fixed"):
        raise ValueError("Unknown aerodynamic row group")
    rpm = inputs.lp_rpm if group == "lp" else inputs.hp_rpm if group == "hp" else 0.0
    u = rpm * 2 * math.pi * radius / 60
    tangential = inputs.swirl_m_s - u
    relative = math.hypot(inputs.axial_m_s, tangential)
    # Specified dry-air reference at15C/101325Pa; not a measured atmosphere.
    rho = 101325 / (287.05 * 288.15)
    mu = 1.716e-5 * (288.15 / 273.15) ** 1.5 * (273.15 + 110.4) / (288.15 + 110.4)
    sound = math.sqrt(1.4 * 287.05 * 288.15)
    beta = (
        math.degrees(math.atan2(tangential, inputs.axial_m_s))
        if relative > 1e-12
        else None
    )
    incidence = ((beta - stagger + 180) % 360 - 180) if beta is not None else None
    warnings = []
    reynolds = rho * relative * chord / mu
    if relative == 0:
        warnings.append("No specified local relative flow; incidence is undefined.")
    elif reynolds < 1000:
        warnings.append(
            (
                "Very low Reynolds number; outside the existing XFOIL adapter "
                "input range. No lift/drag prediction."
            )
        )
    else:
        warnings.append(
            (
                "Reynolds number alone does not validate an isolated-airfoil "
                "method for a rotating blade row."
            )
        )
    if incidence is not None and abs(incidence) > 90:
        warnings.append(
            (
                "Relative flow approaches the trailing-edge side for this "
                "RPM/airspeed assumption."
            )
        )
    if section.get("trailing_edge_mm", 0) / (chord * 1000) > 0.02:
        warnings.append(
            "The thick printable trailing edge is an aerodynamic compromise."
        )
    return {
        "data_class": "geometry_and_kinematic_screening",
        "inputs": inputs.to_dict(),
        "air_assumption": "Dry air15C,101325Pa; specified reference, not measured",
        "density_kg_m3": rho,
        "dynamic_viscosity_pa_s": mu,
        "sound_speed_m_s": sound,
        "rpm": rpm,
        "surface_speed_m_s": u,
        "relative_tangential_m_s": tangential,
        "relative_speed_m_s": relative,
        "reynolds": reynolds,
        "mach": relative / sound,
        "relative_flow_angle_deg": beta,
        "flow_chord_misalignment_deg": incidence,
        "solidity": section["blade_count"] * chord / (2 * math.pi * radius),
        "warnings": warnings,
        "induced_flow": "not_solved",
        "mass_flow_kg_s": None,
        "cl": None,
        "cd": None,
        "efficiency": None,
        "limitation": (
            "Local axial/swirl speeds are assumptions, not inlet-flow "
            "predictions. No forces, stall or aerodynamic quality score is "
            "computed."
        ),
    }


@dataclass(frozen=True)
class AirPath:
    category: str
    points: tuple

    def __post_init__(self):
        if (
            self.category not in ("inlet", "bypass", "core")
            or not 2 <= len(self.points) <= 100
        ):
            raise ValueError("Bounded classified flow path required")
        if any(
            len(p) != 3 or any(not math.isfinite(v) for v in p) for p in self.points
        ):
            raise ValueError("Finite3D path coordinates required")
        if any(b[0] <= a[0] for a, b in zip(self.points, self.points[1:])):
            raise ValueError("Illustrative engine paths must advance along+X")

    @cached_property
    def cumulative(self):
        values = [0.0]
        for a, b in zip(self.points, self.points[1:]):
            values.append(values[-1] + math.dist(a, b))
        return tuple(values)


def _interp(knots, s):
    for (x, a), (y, b) in zip(knots, knots[1:]):
        if x <= s <= y:
            t = (s - x) / (y - x)
            t = t * t * (3 - 2 * t)
            return a + (b - a) * t
    raise ValueError("Flow station outside path")


def flow_paths(spec=None):
    spec = spec or EnginePrintSpec()
    r = spec.radius_mm
    length = spec.length_mm
    rows = rotor_rows(spec)
    paths = []
    for category, count in (("core", 6), ("bypass", 8)):
        for lane in (0.4, 0.7):
            if category == "core":
                start = (
                    rows[1].hub_radius_mm
                    + (rows[1].tip_radius_mm - rows[1].hub_radius_mm) * lane
                )
                knots = [(-0.18, start * 1.08), (0.075, start), (0.145, start)]
                for row in rows[1:]:
                    knots.append(
                        (
                            row.station,
                            row.hub_radius_mm
                            + (row.tip_radius_mm - row.hub_radius_mm) * lane,
                        )
                    )
                # No combustion/thermal acceleration is implied in this display.
                knots.extend(((0.945, 48 + lane * 12), (1.08, 55 + lane * 12)))
                samples = 80
                end = 1.08
            else:
                start = (0.63 + 0.30 * lane) * r
                knots = [
                    (-0.18, start * 1.04),
                    (0.075, start),
                    (0.145, start),
                    (0.30, (0.59 + 0.35 * lane) * r),
                    (0.52, (0.46 + 0.25 * lane) * r),
                    (0.65, (0.48 + 0.25 * lane) * r),
                ]
                samples = 50
                end = 0.65
            for i in range(count):
                theta = (i + 0.35) * 2 * math.pi / count
                for name, a, b, n in (
                    ("inlet", -0.18, 0.145, 32),
                    (category, 0.145, end, samples),
                ):
                    points = []
                    for j in range(n):
                        s = a + (b - a) * j / (n - 1)
                        radius = _interp(knots, s)
                        points.append(
                            (
                                s * length,
                                radius * math.cos(theta),
                                radius * math.sin(theta),
                            )
                        )
                    paths.append(AirPath(name, tuple(points)))
    return tuple(paths)


def path_point(path, phase):
    """Constant arc-fraction playback; phase has no physical time units."""
    value = number(phase, "diagram phase") % 1
    target = value * path.cumulative[-1]
    i = min(len(path.points) - 2, max(0, bisect_right(path.cumulative, target) - 1))
    t = (target - path.cumulative[i]) / (path.cumulative[i + 1] - path.cumulative[i])
    return tuple(a + (b - a) * t for a, b in zip(path.points[i], path.points[i + 1]))
