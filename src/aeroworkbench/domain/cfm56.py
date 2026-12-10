"""Host-independent A320ceo CFM56-5B schematic layout; no production geometry."""

import math
from dataclasses import dataclass

from aeroworkbench.domain.validation import number

# The two flange stations below are estimated. Scale their separation to
# the EASA datum length; this master span is NOT a published overall length.
FLANGE_SPAN_MM = 2599.7
FAN_CASE_DATUM = 0.075
TURBINE_CASE_DATUM = 0.965
ENGINE_LENGTH_MM = FLANGE_SPAN_MM / (TURBINE_CASE_DATUM - FAN_CASE_DATUM)
FAN_DIAMETER_MM = 68.3 * 25.4
FAN_BLADE_COUNT = 36
NOTICE = (
    "A320ceo CFM56-5B schematic study. Published fan count, datum span and stage "
    "counts; all internal "
    "profiles, stations, walls and clearances are schematic estimates. No operating "
    "analysis, production drawing, mass/material rating or manufacturing qualification."
)


@dataclass(frozen=True)
class CFM56Recipe:
    length_mm: float = ENGINE_LENGTH_MM
    fan_diameter_mm: float = FAN_DIAMETER_MM
    shell_sweep_deg: float = 270.0

    def __post_init__(self):
        for name, lower, upper in (
            ("length_mm", 2000, 3000),
            ("fan_diameter_mm", 1300, 1800),
            ("shell_sweep_deg", 180, 360),
        ):
            object.__setattr__(
                self, name, number(getattr(self, name), name, lower, upper)
            )


@dataclass(frozen=True)
class Section:
    name: str
    label: str
    # Axial fraction of engine length, radius fraction of nominal fan radius.
    points: tuple[tuple[float, float], ...]
    role: str
    cutaway: bool = False

    def coordinates(self, parameters):
        return tuple(
            (x * parameters.length_mm, r * parameters.fan_diameter_mm / 2)
            for x, r in self.points
        )


@dataclass(frozen=True)
class BladeRow:
    name: str
    station: float
    inner_fraction: float
    outer_fraction: float
    count: int
    chord_mm: float
    role: str
    actual_blade_count: bool = False


def annulus(name, label, x0, x1, ri0, ri1, ro0, ro1, role, cutaway=False):
    return Section(
        name, label, ((x0, ri0), (x1, ri1), (x1, ro1), (x0, ro0)), role, cutaway
    )


def sections():
    result = [
        annulus(
            "FanCase",
            "Fan casing - quarter cut",
            0.075,
            0.30,
            1.02,
            1.02,
            1.06,
            1.06,
            "case",
            True,
        ),
        annulus(
            "BypassDuct",
            "Bypass duct - estimated taper",
            0.30,
            0.52,
            1.02,
            0.77,
            1.05,
            0.80,
            "case",
            True,
        ),
        annulus(
            "CompressorCase",
            "HPC casing - quarter cut",
            0.32,
            0.575,
            0.475,
            0.38,
            0.495,
            0.40,
            "case",
            True,
        ),
        annulus(
            "CombustorOuter",
            "Annular combustor outer liner - schematic",
            0.575,
            0.72,
            0.425,
            0.45,
            0.45,
            0.475,
            "combustor",
            True,
        ),
        annulus(
            "CombustorInner",
            "Annular combustor inner liner - schematic",
            0.575,
            0.72,
            0.25,
            0.265,
            0.27,
            0.285,
            "combustor",
            True,
        ),
        annulus(
            "TurbineCase",
            "Turbine casing - quarter cut",
            0.72,
            0.965,
            0.43,
            0.61,
            0.455,
            0.635,
            "case",
            True,
        ),
        annulus(
            "LPShaft",
            "LP shaft - illustrative hollow section",
            0.13,
            0.965,
            0.028,
            0.028,
            0.045,
            0.045,
            "shaft",
        ),
        annulus(
            "HPShaft",
            "HP shaft - illustrative concentric sleeve",
            0.32,
            0.755,
            0.06,
            0.06,
            0.08,
            0.08,
            "shaft",
        ),
        annulus(
            "FanHub",
            "Fan rotor hub - schematic",
            0.125,
            0.17,
            0.047,
            0.047,
            0.285,
            0.285,
            "fan",
        ),
    ]
    for index in range(4):
        x = 0.195 + index * 0.032
        result.append(
            annulus(
                f"LPC{index + 1:02d}",
                f"LPC stage {index + 1} hub",
                x - 0.009,
                x + 0.009,
                0.047,
                0.047,
                0.30,
                0.30,
                "lpc",
            )
        )
    for index in range(9):
        x = 0.345 + index * 0.024
        outer = 0.445 - index * 0.010
        result.append(
            annulus(
                f"HPC{index + 1:02d}",
                f"HPC stage {index + 1} - schematic ring",
                x - 0.007,
                x + 0.007,
                0.082,
                0.082,
                outer,
                outer,
                "hpc",
            )
        )
    for index in range(5):
        x = 0.745 if index == 0 else 0.795 + (index - 1) * 0.047
        outer = 0.32 if index == 0 else 0.34 + (index - 1) * 0.035
        result.append(
            annulus(
                "HPT01" if index == 0 else f"LPT{index:02d}",
                "HPT stage 1 hub" if index == 0 else f"LPT stage {index} hub",
                x - 0.008,
                x + 0.008,
                0.082,
                0.082,
                outer,
                outer,
                "hpt" if index == 0 else "lpt",
            )
        )
    return tuple(result)


def blade_rows():
    # Only the fan's36 is a sourced blade count. Other counts are sparse display
    # repeats, explicitly not the actual compressor/turbine blade counts.
    result = [BladeRow("Fan", 0.145, 0.29, 0.982, FAN_BLADE_COUNT, 150, "fan", True)]
    result += [
        BladeRow(
            f"LPC{i + 1}", 0.195 + i * 0.032, 0.30, 0.56 - i * 0.025, 12, 65, "lpc"
        )
        for i in range(4)
    ]
    result += [BladeRow("HPT", 0.745, 0.32, 0.425, 14, 45, "hpt")]
    result += [
        BladeRow(
            f"LPT{i + 1}",
            0.795 + i * 0.047,
            0.34 + i * 0.035,
            0.46 + i * 0.038,
            14,
            65,
            "lpt",
        )
        for i in range(4)
    ]
    return tuple(result)


def blade_profile(chord, twist_deg, sweep, thickness):
    """Original six-sided display section, not a manufacturer's airfoil."""
    points = (
        (-0.50, 0),
        (-0.25, 0.7),
        (0.12, 1),
        (0.50, 0),
        (0.10, -0.45),
        (-0.25, -0.30),
    )
    angle = math.radians(twist_deg)
    raw = tuple(
        (
            chord * u * math.cos(angle) + thickness * v * math.sin(angle) + sweep,
            -chord * u * math.sin(angle) + thickness * v * math.cos(angle),
        )
        for u, v in points
    )
    return raw


def revolved_volume(points, angle_deg=360):
    # First moment of a closed polygon about X, independent of the CAD kernel.
    cyclic = (*points[1:], points[0])
    moment = sum(
        (r0 + r1) * (x0 * r1 - x1 * r0) for (x0, r0), (x1, r1) in zip(points, cyclic)
    )
    return abs(math.pi * moment / 3) * angle_deg / 360
