"""Initial single-wing aerodynamic scope and explicit reference conventions."""

import math
from dataclasses import asdict, dataclass

from .frames import Transform
from .model import WingComponent
from .validation import fields, integer, number
from .wing import station_point, wing_stations


def wing_references(component):
    if not isinstance(component, WingComponent) or component.transform != Transform():
        raise ValueError(
            "Initial aero adapter requires one wing at the canonical origin"
        )
    p = component.parameters
    taper = p.tip_chord_mm / p.root_chord_mm
    return {
        "span_m": p.total_span_mm / 1000,
        "area_m2": p.total_span_mm * (p.root_chord_mm + p.tip_chord_mm) / 2e6,
        "mac_m": (2 / 3 * p.root_chord_mm * (1 + taper + taper**2) / (1 + taper))
        / 1000,
        "moment_reference_m": [p.root_chord_mm / 4000, 0, 0],
        "area_definition": "nominal projected span times mean root/tip chord "
        "before twist",
        "frame": "openvsp_aft_right_up",
    }


def expected_stations(component):
    wing_references(component)
    result = []
    for side in ("right", "left"):
        for station in wing_stations(component.parameters, side):
            points = {}
            for name, u in (("le", 0), ("te", 1)):
                x, y, z = station_point(component, station, u, 0)
                # CAD FLU mm -> OpenVSP aft/right/up m, determinant+1.
                points[name] = [-x / 1000, -y / 1000, z / 1000]
            result.append({"name": station.name, "points": points})
    return result


@dataclass(frozen=True)
class VspaeroSettings:
    angles_deg: tuple = (0, 2, 4)
    tess_w: int = 33
    span_nodes_per_section: int = 6
    wake_nodes: int = 8
    wake_iterations: int = 5

    def __post_init__(self):
        if not isinstance(self.angles_deg, tuple) or not 1 <= len(self.angles_deg) <= 5:
            raise ValueError("Use1..5 evenly spaced small-angle study points")
        for angle in self.angles_deg:
            number(angle, "VSPAERO alpha degrees", -10, 10)
            if not math.isclose(angle, round(angle, 3), abs_tol=1e-9):
                raise ValueError("Initial angle input supports three decimal places")
        steps = [b - a for a, b in zip(self.angles_deg, self.angles_deg[1:])]
        if steps and (
            steps[0] == 0
            or any(not math.isclose(s, steps[0], abs_tol=1e-9) for s in steps)
        ):
            raise ValueError(
                "Analysis Manager requires an evenly spaced angle sequence"
            )
        integer(self.tess_w, "chordwise circumference tessellation", 17, 49)
        if self.tess_w % 2 != 1:
            raise ValueError("Use odd circumference tessellation")
        integer(self.span_nodes_per_section, "section span nodes", 3, 12)
        integer(self.wake_nodes, "wake nodes", 8, 32)
        integer(self.wake_iterations, "wake iterations", 3, 15)

    def to_dict(self):
        data = asdict(self)
        data["angles_deg"] = list(self.angles_deg)
        return data

    @classmethod
    def from_dict(cls, data):
        data = dict(fields(data, cls.__dataclass_fields__, "VSPAERO settings"))
        if not isinstance(data["angles_deg"], list):
            raise ValueError("Explicit angle array required")
        data["angles_deg"] = tuple(data["angles_deg"])
        return cls(**data)
