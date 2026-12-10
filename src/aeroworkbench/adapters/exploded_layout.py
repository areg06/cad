"""Host-free display offsets; never engineering placements or assembly joints."""

import math
from dataclasses import dataclass

from aeroworkbench.domain.validation import number, text, vector3


@dataclass(frozen=True)
class DisplayPart:
    name: str
    minimum: tuple
    maximum: tuple

    def __post_init__(self):
        text(self.name, "part name")
        object.__setattr__(self, "minimum", vector3(self.minimum, "minimum"))
        object.__setattr__(self, "maximum", vector3(self.maximum, "maximum"))
        if any(hi <= lo for lo, hi in zip(self.minimum, self.maximum)):
            raise ValueError("Display parts need positive bounding extents")


def _blocked_interval(part, fixed, direction, gap):
    lo, hi = -math.inf, math.inf
    for a, b, c, d, velocity in zip(
        part.minimum, part.maximum, fixed[0], fixed[1], direction
    ):
        if abs(velocity) < 1e-12:
            if b + gap <= c or d + gap <= a:
                return None
            continue
        start, end = (c - gap - b) / velocity, (d + gap - a) / velocity
        lo, hi = max(lo, min(start, end)), min(hi, max(start, end))
    return (lo, hi) if lo <= hi else None


def exploded_offsets(parts, gap_mm=None):
    """Separate all boxes with a modest gap, along deterministic outward rays."""
    if not 1 <= len(parts) <= 1024 or any(
        not isinstance(p, DisplayPart) for p in parts
    ):
        raise ValueError("Exploded view supports1–1024parts")
    if len({p.name for p in parts}) != len(parts):
        raise ValueError("Exploded view needs unique part names")
    minimum = tuple(min(p.minimum[i] for p in parts) for i in range(3))
    maximum = tuple(max(p.maximum[i] for p in parts) for i in range(3))
    center = tuple((a + b) / 2 for a, b in zip(minimum, maximum))
    span = max(b - a for a, b in zip(minimum, maximum))
    gap = number(
        gap_mm if gap_mm is not None else max(0.01, span * 0.015), "spacing", 0.01
    )
    ordered = sorted(
        parts,
        key=lambda p: (
            -math.prod(b - a for a, b in zip(p.minimum, p.maximum)),
            p.name,
        ),
    )
    placed, result = [], {}
    for index, part in enumerate(ordered):
        away = tuple(
            (a + b) / 2 - c for a, b, c in zip(part.minimum, part.maximum, center)
        )
        if math.hypot(away[1], away[2]) < span * 0.025:
            angle = index * math.pi * (3 - math.sqrt(5))
            away = (away[0] * 0.15, span * math.cos(angle), span * math.sin(angle))
        length = math.sqrt(sum(v * v for v in away))
        direction = tuple(v / length for v in away)
        distance = length * 0.2 + gap
        blocked = sorted(
            interval
            for fixed in placed
            if (interval := _blocked_interval(part, fixed, direction, gap)) is not None
        )
        for lo, hi in blocked:
            if distance < lo:
                break
            if distance <= hi:
                distance = hi + max(gap * 1e-6, 1e-6)
        offset = tuple(distance * v for v in direction)
        result[part.name] = offset
        placed.append(
            (
                tuple(a + v for a, v in zip(part.minimum, offset)),
                tuple(b + v for b, v in zip(part.maximum, offset)),
            )
        )
    return result
