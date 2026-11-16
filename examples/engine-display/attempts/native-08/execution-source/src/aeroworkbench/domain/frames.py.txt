"""Right-handed aircraft and CAD frames with active component transforms."""

import math
from dataclasses import dataclass
from enum import Enum

from .units import convert
from .validation import ValidationError, fields, number, vector3


class Frame(str, Enum):
    AIRCRAFT = "aircraft_frd"
    CAD = "cad_flu"


def convert_frame(vector, source: Frame, target: Frame):
    """Rotate a position, displacement, force or moment about the common origin."""
    try:
        source, target = Frame(source), Frame(target)
    except (ValueError, TypeError) as exc:
        raise ValidationError(
            "A supported source and target frame are required"
        ) from exc
    x, y, z = vector3(vector)
    return (x, y, z) if source == target else (x, -y, -z)


@dataclass(frozen=True)
class Transform:
    """Component-local to project-aircraft coordinates: Rz(yaw) Ry(pitch) Rx(roll)."""

    translation_mm: tuple = (0.0, 0.0, 0.0)
    roll_deg: float = 0.0
    pitch_deg: float = 0.0
    yaw_deg: float = 0.0

    def __post_init__(self):
        object.__setattr__(self, "translation_mm", vector3(self.translation_mm))
        for name in ("roll_deg", "pitch_deg", "yaw_deg"):
            object.__setattr__(self, name, number(getattr(self, name), name, -360, 360))

    def rotation_matrix(self):
        r, p, y = (
            convert(v, "deg", "rad")
            for v in (self.roll_deg, self.pitch_deg, self.yaw_deg)
        )
        cr, sr, cp, sp, cy, sy = (
            math.cos(r),
            math.sin(r),
            math.cos(p),
            math.sin(p),
            math.cos(y),
            math.sin(y),
        )
        return (
            (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
            (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
            (-sp, cp * sr, cp * cr),
        )

    def apply(self, point):
        point = vector3(point)
        matrix = self.rotation_matrix()
        return vector3(
            tuple(
                sum(a * b for a, b in zip(row, point)) + t
                for row, t in zip(matrix, self.translation_mm)
            )
        )

    def unapply(self, point):
        shifted = tuple(p - t for p, t in zip(vector3(point), self.translation_mm))
        matrix = self.rotation_matrix()
        return vector3(
            tuple(sum(matrix[j][i] * shifted[j] for j in range(3)) for i in range(3))
        )

    def to_dict(self):
        return {
            "translation_mm": list(self.translation_mm),
            "roll_deg": self.roll_deg,
            "pitch_deg": self.pitch_deg,
            "yaw_deg": self.yaw_deg,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            **fields(
                data,
                {"translation_mm", "roll_deg", "pitch_deg", "yaw_deg"},
                "transform",
            )
        )
