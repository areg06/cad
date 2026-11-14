"""Explicit wing stations and aircraft/CAD placement, independent of the host."""

import math
from dataclasses import dataclass

from .frames import Frame, convert_frame
from .model import WingComponent, WingParameters
from .validation import ValidationError, number


@dataclass(frozen=True)
class WingStation:
    name: str
    aircraft_span_mm: float
    chord_mm: float
    leading_edge_aft_mm: float
    height_up_mm: float
    twist_deg: float


def wing_stations(parameters, side):
    if not isinstance(parameters, WingParameters) or side not in ("left", "right"):
        raise ValidationError("Validated wing parameters and left/right side required")
    sign = 1 if side == "right" else -1
    stations = []
    for name, fraction in (("root", 0.0), ("mid", 0.5), ("tip", 1.0)):
        distance = fraction * parameters.total_span_mm / 2
        stations.append(
            WingStation(
                f"{side}_{name}",
                sign * distance,
                parameters.root_chord_mm
                + fraction * (parameters.tip_chord_mm - parameters.root_chord_mm),
                distance * math.tan(math.radians(parameters.sweep_deg)),
                distance * math.tan(math.radians(parameters.dihedral_deg)),
                fraction * parameters.twist_deg,
            )
        )
    return tuple(stations)


def station_point(component, station, u, v):
    if not isinstance(component, WingComponent) or not isinstance(station, WingStation):
        raise ValidationError("Validated component and wing station required")
    u, v = number(u, "u"), number(v, "v")
    quarter = -0.25 * station.chord_mm
    x, z = -station.chord_mm * u - quarter, -station.chord_mm * v
    angle = math.radians(station.twist_deg)
    c, s = math.cos(angle), math.sin(angle)
    point = (
        quarter + c * x + s * z - station.leading_edge_aft_mm,
        station.aircraft_span_mm,
        -s * x + c * z - station.height_up_mm,
    )
    return convert_frame(component.transform.apply(point), Frame.AIRCRAFT, Frame.CAD)
