"""Explicit isolated-2D conditions, bounded sweeps and transition assumptions."""

import math
from dataclasses import asdict, dataclass

from .validation import fields, integer, number, text


@dataclass(frozen=True)
class Atmosphere:
    density_kg_m3: float
    dynamic_viscosity_pa_s: float
    speed_of_sound_m_s: float
    source: str

    def __post_init__(self):
        number(self.density_kg_m3, "density kg/m^3", 0.001, 20)
        number(self.dynamic_viscosity_pa_s, "viscosity Pa*s", 1e-8, 0.01)
        number(self.speed_of_sound_m_s, "sound speed m/s", 100, 1000)
        text(self.source, "atmosphere source/assumption")


@dataclass(frozen=True)
class AirfoilConditions:
    chord_m: float
    reynolds: float | None = None
    mach: float | None = None
    speed_m_s: float | None = None
    atmosphere: Atmosphere | None = None

    def __post_init__(self):
        number(self.chord_m, "physical chord m", 0.001, 100)
        if self.atmosphere is not None and not isinstance(self.atmosphere, Atmosphere):
            raise ValueError("Typed explicit atmosphere required")
        if self.speed_m_s is not None:
            number(self.speed_m_s, "speed m/s", 0.01, 500)
            if self.atmosphere is None:
                raise ValueError("Speed requires density, viscosity and sound speed")
            air = self.atmosphere
            re = (
                air.density_kg_m3
                * self.speed_m_s
                * self.chord_m
                / air.dynamic_viscosity_pa_s
            )
            mach = self.speed_m_s / air.speed_of_sound_m_s
            for name, actual in (("reynolds", re), ("mach", mach)):
                declared = getattr(self, name)
                if declared is not None and not math.isclose(
                    number(declared, name), actual, rel_tol=1e-6, abs_tol=1e-10
                ):
                    raise ValueError("Overdetermined inconsistent " + name)
                object.__setattr__(self, name, actual)
        elif self.atmosphere is not None:
            raise ValueError(
                "Atmosphere requires explicit speed; omit it for Re/Mach mode"
            )
        if self.reynolds is None or self.mach is None:
            raise ValueError("Provide Re and Mach, or speed plus explicit atmosphere")
        number(self.reynolds, "chord Reynolds number", 1000, 100_000_000)
        number(self.mach, "subsonic Mach (initial adapter bound)", 0, 0.5)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, raw):
        data = dict(fields(raw, cls.__dataclass_fields__, "airfoil conditions"))
        if data["atmosphere"] is not None:
            data["atmosphere"] = Atmosphere(
                **fields(
                    data["atmosphere"], Atmosphere.__dataclass_fields__, "atmosphere"
                )
            )
        return cls(**data)


@dataclass(frozen=True)
class AirfoilSweep:
    angles_deg: tuple = (0.0, 1.0, 2.0, 3.0)
    ncrit: float = 9
    trip_top_xc: float = 1
    trip_bottom_xc: float = 1
    panels: int = 160
    iteration_limit: int = 100

    def __post_init__(self):
        if (
            not isinstance(self.angles_deg, tuple)
            or not 1 <= len(self.angles_deg) <= 25
        ):
            raise ValueError("Use a small explicit 1..25 point angle sequence")
        for angle in self.angles_deg:
            number(angle, "alpha degrees", -30, 30)
            if not math.isclose(angle, round(angle, 3), abs_tol=1e-9):
                raise ValueError("Angles require at most three decimal places")
        steps = [b - a for a, b in zip(self.angles_deg, self.angles_deg[1:])]
        if steps and (
            any(not 0 < abs(step) <= 2 for step in steps)
            or any(step * steps[0] <= 0 for step in steps)
        ):
            raise ValueError("Use monotonic gradual angle steps of at most2degrees")
        number(self.ncrit, "e^n Ncrit", 1, 14)
        number(self.trip_top_xc, "upper trip x/c", 0, 1)
        number(self.trip_bottom_xc, "lower trip x/c", 0, 1)
        integer(self.panels, "panel nodes", 100, 240)
        integer(self.iteration_limit, "viscous iteration limit", 1, 200)

    def to_dict(self):
        data = asdict(self)
        data["angles_deg"] = list(self.angles_deg)
        return data

    @classmethod
    def from_dict(cls, raw):
        data = dict(fields(raw, cls.__dataclass_fields__, "airfoil sweep"))
        if not isinstance(data["angles_deg"], list):
            raise ValueError("Angle array required")
        data["angles_deg"] = tuple(data["angles_deg"])
        return cls(**data)
