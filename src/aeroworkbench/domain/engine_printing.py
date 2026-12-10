"""Original modular display-kit geometry and explicit FDM/drive assumptions."""

import math
from dataclasses import asdict, dataclass

from .cfm56 import ENGINE_LENGTH_MM, FAN_DIAMETER_MM
from .printing import PrinterProfile
from .validation import integer, number


@dataclass(frozen=True)
class EnginePrintSpec:
    fan_diameter_mm: float = 240.0
    width_clearance_mm: float = 0.4  # Total mating width, .2mm on each side.
    axial_clearance_mm: float = 0.2
    minimum_wall_mm: float = 1.6
    trailing_edge_mm: float = 0.8
    motor_max_rpm: float = 68.4  # Reference57RPM motor, manufacturer ±20%.
    belt_reduction: float = 2.0
    assumed_motor_shaft_mm: float = 4.0

    def __post_init__(self):
        for name, lower, upper in (
            ("fan_diameter_mm", 220, 300),
            ("width_clearance_mm", 0.2, 0.8),
            ("axial_clearance_mm", 0.1, 0.6),
            ("minimum_wall_mm", 1.2, 2.4),
            ("trailing_edge_mm", 0.8, 1.2),
            ("motor_max_rpm", 1, 120),
            ("belt_reduction", 2, 4),
            ("assumed_motor_shaft_mm", 3, 8),
        ):
            object.__setattr__(
                self, name, number(getattr(self, name), name, lower, upper)
            )
        if self.fan_root_web_mm < self.minimum_wall_mm:
            raise ValueError("Fan root slots leave insufficient nominal hub web")
        if self.specified_rotor_max_rpm > 60:
            raise ValueError("Display rotor specification must stay at or below60RPM")

    @property
    def scale(self):
        return self.fan_diameter_mm / FAN_DIAMETER_MM

    @property
    def length_mm(self):
        return ENGINE_LENGTH_MM * self.scale

    @property
    def radius_mm(self):
        return self.fan_diameter_mm / 2

    @property
    def fan_hub_radius_mm(self):
        return self.radius_mm * 0.30  # Slightly enlarged for printable root webs.

    @property
    def fan_root_web_mm(self):
        root_floor = self.fan_hub_radius_mm - 3.0 - self.axial_clearance_mm
        return 2 * root_floor * math.sin(math.pi / 36) - (3.6 + self.width_clearance_mm)

    @property
    def specified_rotor_max_rpm(self):
        return self.motor_max_rpm / self.belt_reduction

    @property
    def profile(self):
        return PrinterProfile(
            name="DEMONSTRATION modular FDM — actual printer unmeasured",
            material="PETG assumption; no measured printed strength",
            minimum_wall_mm=self.minimum_wall_mm,
        )

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class RotorRow:
    name: str
    role: str
    station: float
    hub_radius_mm: float
    tip_radius_mm: float
    blade_count: int
    chord_mm: float
    root_length_mm: float

    def __post_init__(self):
        integer(self.blade_count, "blade count", 8, 36)
        if self.tip_radius_mm - self.hub_radius_mm < 8:
            raise ValueError("Insufficient printable blade span")


def rotor_rows(spec):
    r = spec.radius_mm
    rows = [RotorRow("Fan", "fan", 0.145, spec.fan_hub_radius_mm, r, 36, 18, 14)]
    rows += [
        RotorRow(
            f"LPC{i + 1}",
            "lpc",
            0.195 + i * 0.034,
            0.30 * r,
            (0.56 - i * 0.025) * r,
            12,
            8,
            6.8,
        )
        for i in range(4)
    ]
    rows += [
        RotorRow(
            f"HPC{i + 1}",
            "hpc",
            0.345 + i * 0.0275,
            (0.28 - i * 0.005) * r,
            (0.445 - i * 0.010) * r,
            12,
            6,
            3.6,
        )
        for i in range(9)
    ]
    rows += [RotorRow("HPT1", "hpt", 0.745, 0.32 * r, 0.415 * r, 12, 6, 4.0)]
    rows += [
        RotorRow(
            f"LPT{i + 1}",
            "lpt",
            0.785 + 3 / spec.length_mm + i * 0.042,
            (0.34 + i * 0.035) * r,
            (0.46 + i * 0.038) * r,
            12,
            7,
            5,
        )
        for i in range(4)
    ]
    return tuple(rows)


def root_polygon(hub_radius, *, clearance=0.0, floor_clearance=0.0):
    """(radial,tangential) dovetail profile; dimensions are original kit choices."""
    foot, neck = (3.6 + clearance) / 2, (2.0 + clearance) / 2
    bottom = hub_radius - 3.0
    negative = (
        ((bottom - floor_clearance, -foot), (bottom, -foot))
        if floor_clearance
        else ((bottom, -foot),)
    )
    positive = (
        ((bottom, foot), (bottom - floor_clearance, foot))
        if floor_clearance
        else ((bottom, foot),)
    )
    return (
        negative
        + (
            (hub_radius, -neck),
            (hub_radius + 0.6, -neck),
            (hub_radius + 0.6, neck),
            (hub_radius, neck),
        )
        + positive
    )


def row_root_polygon(row, *, clearance=0.0, floor_clearance=0.0):
    if row.role not in ("hpt", "lpt"):
        return root_polygon(
            row.hub_radius_mm, clearance=clearance, floor_clearance=floor_clearance
        )
    # Original two-lobe fir-tree inspired display root, not OEM tool geometry.
    levels = (
        (-4.2, 1.2),
        (-3.5, 1.9),
        (-2.7, 1.1),
        (-1.9, 2.2),
        (-1.1, 1.1),
        (0, 1.0),
        (0.6, 1.0),
    )
    left = tuple((row.hub_radius_mm + y, -w - clearance / 2) for y, w in levels)
    right = tuple(
        (row.hub_radius_mm + y, w + clearance / 2) for y, w in reversed(levels)
    )
    if floor_clearance:
        left = ((left[0][0] - floor_clearance, left[0][1]),) + left
        right = right + ((right[-1][0] - floor_clearance, right[-1][1]),)
    return left + right


@dataclass(frozen=True)
class CaseModule:
    name: str
    start: float
    end: float
    inner0: float
    inner1: float
    wall_mm: float
    role: str = "case"

    def inner_radius(self, station):
        return self.inner0 + (self.inner1 - self.inner0) * (station - self.start) / (
            self.end - self.start
        )


def case_modules(spec):
    r = spec.radius_mm
    return (
        CaseModule("FanCase", 0.075, 0.30, 1.02 * r, 1.02 * r, 4.8),
        CaseModule("Bypass", 0.30, 0.52, 1.02 * r, 0.77 * r, 3.6),
        CaseModule("LPCCase", 0.19, 0.32, 0.60 * r, 0.48 * r, 3.0),
        CaseModule("HPCCase", 0.32, 0.575, 0.475 * r, 0.38 * r, 3.0),
        CaseModule(
            "CombustorOuter", 0.575, 0.72, 0.425 * r, 0.45 * r, 3.0, "combustor"
        ),
        CaseModule(
            "CombustorInner", 0.575, 0.72, 0.25 * r, 0.265 * r, 2.4, "combustor"
        ),
        CaseModule("TurbineCase", 0.72, 0.945, 0.43 * r, 0.61 * r, 3.0),
        CaseModule("ExhaustCone", 0.945, 1.0, 0.225 * r - 2, 6.4, 2.0, "lpt"),
    )


def flange_radius(spec, module, at_end):
    station = module.end if at_end else module.start
    own = (module.inner1 if at_end else module.inner0) + module.wall_mm
    adjacent = [
        c
        for c in case_modules(spec)
        if c.name != module.name and c.name != "CombustorInner"
    ]
    radii = [own]
    if module.name != "CombustorInner":
        for c in adjacent:
            if abs(c.start - station) < 1e-8:
                radii.append(c.inner0 + c.wall_mm)
            if abs(c.end - station) < 1e-8:
                radii.append(c.inner1 + c.wall_mm)
    return max(radii) + 2.5


def stator_stations(spec):
    rows = rotor_rows(spec)
    result = []
    for i, row in enumerate(rows[1:], 1):
        previous = rows[i - 1]
        if row.name == "LPC1":
            station = row.station - 7.3 / spec.length_mm
        elif row.name == "HPC1":
            station = row.station - 5.5 / spec.length_mm
        elif row.name == "LPT1":
            station = row.station - 6.0 / spec.length_mm
        elif row.name == "HPT1":
            station = row.station - 6.4 / spec.length_mm
        else:
            station = (previous.station + row.station) / 2
        tip = (
            row.tip_radius_mm
            if row.name in ("LPC1", "HPC1", "HPT1", "LPT1")
            else (previous.tip_radius_mm + row.tip_radius_mm) / 2
        )
        case_name = (
            "FanCase"
            if row.name == "LPC1"
            else "LPCCase"
            if row.role == "lpc"
            else "HPCCase"
            if row.role == "hpc"
            else "TurbineCase"
        )
        casing = next(c for c in case_modules(spec) if c.name == case_name)
        result.append((row, station, tip, casing))
    return tuple(result)


def blade_sections(row, spec):
    """Smooth loft stations with a printable shank and finite trailing edge."""
    start, end = row.hub_radius_mm + 1.4, row.tip_radius_mm
    fan = row.role == "fan"
    fractions = (0, 0.08, 0.22, 0.5, 0.78, 1)
    chords = (
        min(row.chord_mm * 0.48, 8.5),
        row.chord_mm * 0.85,
        row.chord_mm,
        row.chord_mm * 0.88,
        row.chord_mm * 0.76,
        row.chord_mm * 0.67,
    )
    result = []
    for t, chord in zip(fractions, chords):
        result.append(
            {
                "radius_mm": start + (end - start) * t,
                "chord_mm": chord,
                "thickness_mm": max(1.2, chord * 0.15),
                "stagger_deg": 10 + 33 * min(1, t / 0.22)
                if t <= 0.22
                else 43 + 15 * (t - 0.22) / 0.78,
                "sweep_mm": (4 if fan else 0.5) * t * t,
                "lean_mm": (2 if fan else 0.3) * t * t,
            }
        )
    return tuple(result)


def airfoil_chains(section, trailing_edge_mm, samples=25):
    """NACA-inspired original section; no CFM production blade coordinates."""
    integer(samples, "section samples", 12, 64)
    chord, thickness = section["chord_mm"], section["thickness_mm"]
    angle = math.radians(section["stagger_deg"])
    upper, lower = [], []
    for i in range(samples):
        u = 0.5 * (1 - math.cos(math.pi * i / (samples - 1)))
        m, p = 0.04, 0.4
        camber = (
            m / p**2 * (2 * p * u - u * u)
            if u < p
            else m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * u - u * u)
        )
        slope = 2 * m / p**2 * (p - u) if u < p else 2 * m / (1 - p) ** 2 * (p - u)
        half = (
            5
            * thickness
            * (
                0.2969 * math.sqrt(u)
                - 0.126 * u
                - 0.3516 * u * u
                + 0.2843 * u**3
                - 0.1036 * u**4
            )
            + trailing_edge_mm * 0.5 * u
        )
        theta = math.atan(slope)
        for sign, chain in ((1, upper), (-1, lower)):
            x = chord * (u - 0.35) - sign * half * math.sin(theta)
            z = chord * camber + sign * half * math.cos(theta)
            chain.append(
                (
                    x * math.cos(angle) - z * math.sin(angle) + section["sweep_mm"],
                    section["radius_mm"],
                    x * math.sin(angle) + z * math.cos(angle) + section["lean_mm"],
                )
            )
    return tuple(upper), tuple(reversed(lower))


def rear_frame_stations(spec):
    return (0.745 + 5.6 / spec.length_mm, 0.926 + 3 / spec.length_mm)


def rotor_spigot_limits(row, spec):
    """Axial sleeve ends in absolute mm; .2mm nominal thrust end clearance."""
    rows = rotor_rows(spec)
    stators = {r.name: x * spec.length_mm for r, x, _, _ in stator_stations(spec)}
    length = spec.length_mm
    hp_frame, tail_frame = rear_frame_stations(spec)
    if row.role == "fan":
        lo = 0.145 * length - 10 + 0.2
        hi = stators["LPC1"] - 3 - 0.2
    else:
        lo = stators[row.name] + 0.8 + 0.2
        if row.name == "LPC4":
            hi = 0.315 * length - 0.2
        elif row.name == "HPT1":
            hi = hp_frame * length - 1.5 - 0.2
        elif row.name == "LPT4":
            hi = tail_frame * length - 1.5 - 0.2
        else:
            following = rows[rows.index(row) + 1]
            hi = stators[following.name] - 0.8 - 0.2
    return lo, hi
