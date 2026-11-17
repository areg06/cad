"""Explicit dimensional conversions, never inferred from bare external values."""

import math
from dataclasses import dataclass

from .validation import ValidationError, fields, number

_SCALES = {
    "mm": ("length", 0.001),
    "m": ("length", 1.0),
    "deg": ("angle", math.pi / 180),
    "rad": ("angle", 1.0),
}


def convert(value: float, source: str, target: str) -> float:
    """Convert supported units of the same dimension; reject implicit units."""
    value = number(value, "quantity")
    if not isinstance(source, str) or not isinstance(target, str):
        raise ValidationError("Both source and target units must be declared")
    if source not in _SCALES or target not in _SCALES:
        raise ValidationError("Supported units are mm, m, deg and rad")
    source_dimension, source_scale = _SCALES[source]
    target_dimension, target_scale = _SCALES[target]
    if source_dimension != target_dimension:
        raise ValidationError("Cannot convert between length and angle")
    return number(value * (source_scale / target_scale), "converted quantity")


@dataclass(frozen=True)
class UnitSystem:
    length: str = "mm"
    angle: str = "deg"

    def __post_init__(self):
        if self.length != "mm" or self.angle != "deg":
            raise ValidationError("Public CAD data requires length=mm and angle=deg")

    def to_dict(self):
        return {"length": self.length, "angle": self.angle}

    @classmethod
    def from_dict(cls, data):
        return cls(**fields(data, {"length", "angle"}, "units"))
