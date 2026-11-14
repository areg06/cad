"""Dimensionless airfoil contours; no host, dimensional placement or smoothing."""

import hashlib
import math
import re
from dataclasses import dataclass

from .validation import ValidationError, integer, number, text

EPS = 1e-10
TRAILING_EDGES = ("sharp", "original_finite_gap")
FORMAT = "AWB-AIRFOIL 1"


def signed_area(points):
    return 0.5 * sum(
        a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])
    )


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a, b, p):
    return abs(_cross(a, b, p)) <= EPS * max(math.dist(a, b), EPS) and all(
        min(x, y) - EPS <= v <= max(x, y) + EPS for x, y, v in zip(a, b, p)
    )


def _intersect(a, b, c, d):
    if any(
        max(min(a[k], b[k]), min(c[k], d[k]))
        > min(max(a[k], b[k]), max(c[k], d[k])) + EPS
        for k in (0, 1)
    ):
        return False
    if any(
        (
            _on_segment(a, b, c),
            _on_segment(a, b, d),
            _on_segment(c, d, a),
            _on_segment(c, d, b),
        )
    ):
        return True
    return (
        _cross(a, b, c) * _cross(a, b, d) < 0 and _cross(c, d, a) * _cross(c, d, b) < 0
    )


def _ordinate(chain, x):
    for a, b in zip(chain, chain[1:]):
        if (
            min(a[0], b[0]) - EPS <= x <= max(a[0], b[0]) + EPS
            and abs(b[0] - a[0]) > EPS
        ):
            return a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1])
    raise ValidationError("Cannot evaluate thickness on this contour")


def _validate(points, trailing_edge):
    if trailing_edge not in TRAILING_EDGES:
        raise ValidationError("Unsupported trailing-edge convention")
    if not isinstance(points, tuple) or not 4 <= len(points) <= 1000:
        raise ValidationError("A profile requires 4..1000 unique contour points")
    for point in points:
        if not isinstance(point, tuple) or len(point) != 2:
            raise ValidationError("Each airfoil point requires x/c and z/c")
        number(point[0], "x/c", -0.05, 1.05)
        number(point[1], "z/c", -0.5, 0.5)
    if not any(math.dist(p, (0, 0)) <= EPS for p in points):
        raise ValidationError(
            "Expected leading-edge reference (0,0); no implicit rescaling"
        )
    if signed_area(points) <= EPS:
        raise ValidationError("Contour must have positive nonzero area and CCW winding")
    if points[0] != max(points, key=lambda p: (p[0], p[1])):
        raise ValidationError("Contour must begin at the upper trailing edge")
    if trailing_edge == "sharp":
        if math.dist(points[0], (1, 0)) > EPS:
            raise ValidationError("Sharp trailing edge must be at (1,0)")
    elif (
        math.dist(tuple((a + b) / 2 for a, b in zip(points[0], points[-1])), (1, 0))
        > EPS
    ):
        raise ValidationError("Finite trailing-edge endpoints must have midpoint (1,0)")
    edges = list(zip(points, points[1:] + points[:1]))
    if any(math.dist(a, b) <= EPS for a, b in edges):
        raise ValidationError("Contour edge is below the normalized tolerance")
    for i, (a, b) in enumerate(edges):
        for j in range(i + 2, len(edges)):
            if i == 0 and j == len(edges) - 1:
                continue
            if _intersect(a, b, *edges[j]):
                raise ValidationError("Self-intersection or nonadjacent point contact")
    leading = min(range(len(points)), key=lambda i: points[i][0])
    if leading == 0 or leading == len(points) - 1:
        raise ValidationError("Cannot separate upper and lower airfoil surfaces")
    upper = points[: leading + 1]
    lower = points[leading:]
    if trailing_edge == "sharp":
        lower += points[:1]
    if any(b[0] > a[0] + EPS for a, b in zip(upper, upper[1:])) or any(
        b[0] < a[0] - EPS for a, b in zip(lower, lower[1:])
    ):
        raise ValidationError("Surface chains must be chordwise monotone")
    left, right = (
        max(min(p[0] for p in upper), min(p[0] for p in lower)),
        min(max(p[0] for p in upper), max(p[0] for p in lower)),
    )
    stations = sorted({p[0] for p in upper + lower if left + EPS < p[0] < right - EPS})
    stations += [(a + b) / 2 for a, b in zip([left] + stations, stations + [right])]
    if any(_ordinate(upper, x) - _ordinate(lower, x) <= EPS for x in stations):
        raise ValidationError("Negative or vanishing interior thickness")


@dataclass(frozen=True)
class AirfoilSource:
    kind: str
    name: str
    sha256: str
    original_text: str
    original_points: tuple[tuple[float, float], ...]

    def __post_init__(self):
        if self.kind not in ("generated", "imported"):
            raise ValidationError("Unsupported airfoil provenance kind")
        text(self.name, "source name")
        if not isinstance(self.original_text, str):
            raise ValidationError("Original source text must be preserved")
        if (
            hashlib.sha256(self.original_text.encode("utf-8")).hexdigest()
            != self.sha256
        ):
            raise ValidationError("Airfoil source hash does not match original text")
        if not isinstance(self.original_points, tuple):
            raise ValidationError("Original coordinates must be an immutable tuple")


@dataclass(frozen=True)
class AirfoilProfile:
    name: str
    points: tuple[tuple[float, float], ...]
    trailing_edge: str
    source: AirfoilSource
    normalization: tuple[str, ...]

    def __post_init__(self):
        text(self.name, "airfoil name")
        if not isinstance(self.source, AirfoilSource):
            raise ValidationError("Airfoil source provenance is required")
        _validate(self.points, self.trailing_edge)

    @property
    def area(self):
        return signed_area(self.points)


def _profile(name, original_points, trailing_edge, kind, source_name, original_text):
    points = []
    for p in original_points:
        if not points or p != points[-1]:
            points.append(p)
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    operations = []
    removed = len(original_points) - len(points)
    if removed:
        operations.append(f"Removed {removed} exact consecutive/closure duplicates")
    if signed_area(tuple(points)) < 0:
        points.reverse()
        operations.append("Reversed clockwise winding")
    if points:
        start = max(range(len(points)), key=lambda i: (points[i][0], points[i][1]))
        if start:
            points = points[start:] + points[:start]
            operations.append("Rotated contour to upper trailing edge")
    source = AirfoilSource(
        kind,
        source_name,
        hashlib.sha256(original_text.encode("utf-8")).hexdigest(),
        original_text,
        original_points,
    )
    return AirfoilProfile(name, tuple(points), trailing_edge, source, tuple(operations))


def naca4_ordinates(code, x, trailing_edge="sharp"):
    if not isinstance(code, str) or re.fullmatch(r"[0-9]{4}", code) is None:
        raise ValidationError("NACA code must contain exactly four ASCII digits")
    m, p, thickness = int(code[0]) / 100, int(code[1]) / 10, int(code[2:]) / 100
    if not 0.01 <= thickness <= 0.40 or (m == 0 and p != 0) or (m != 0 and p == 0):
        raise ValidationError("Unsupported four-digit camber/thickness parameters")
    if trailing_edge not in TRAILING_EDGES:
        raise ValidationError("Unsupported trailing-edge convention")
    x = number(x, "chord station", 0, 1)
    a4 = -0.1036 if trailing_edge == "sharp" else -0.1015
    yt = (
        5
        * thickness
        * (
            0.2969 * math.sqrt(x)
            - 0.1260 * x
            - 0.3516 * x * x
            + 0.2843 * x**3
            + a4 * x**4
        )
    )
    if x == 0 or (x == 1 and trailing_edge == "sharp"):
        yt = 0.0
    if yt < 0:
        raise ValidationError("Negative analytical half-thickness")
    yc = slope = 0.0
    if m:
        if x < p:
            yc, slope = m / (p * p) * (2 * p * x - x * x), 2 * m / (p * p) * (p - x)
        else:
            yc, slope = (
                m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x * x),
                2 * m / (1 - p) ** 2 * (p - x),
            )
    angle = math.atan(slope)
    return (
        (x - yt * math.sin(angle), yc + yt * math.cos(angle)),
        (x + yt * math.sin(angle), yc - yt * math.cos(angle)),
    )


def naca4(code="0012", samples_per_side=41, trailing_edge="sharp"):
    integer(samples_per_side, "samples per side", 11, 201)
    stations = [
        0.5 * (1 - math.cos(math.pi * i / (samples_per_side - 1)))
        for i in range(samples_per_side)
    ]
    stations[0], stations[-1] = 0.0, 1.0
    surfaces = [naca4_ordinates(code, x, trailing_edge) for x in stations]
    original = tuple(p[0] for p in reversed(surfaces)) + tuple(
        p[1] for p in surfaces[1:]
    )
    spec = (
        f"naca4_v1; NACA {code}; cosine samples/side={samples_per_side}; "
        f"trailing_edge={trailing_edge}"
    )
    return _profile(
        f"NACA {code}",
        original,
        trailing_edge,
        "generated",
        "NACA four-digit equations",
        spec,
    )


def import_airfoil(source_text, source_name):
    text(source_name, "source name")
    if not isinstance(source_text, str) or len(source_text.encode("utf-8")) > 200000:
        raise ValidationError(
            "Coordinate source must be UTF-8 text of at most 200000 bytes"
        )
    lines = [
        (i, line.strip())
        for i, line in enumerate(source_text.splitlines(), 1)
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not lines or lines[0][1] != FORMAT:
        raise ValidationError(
            "Unsupported coordinate format; expected AWB-AIRFOIL 1 (not Selig/Lednicer)"
        )
    if (
        len(lines) < 8
        or not lines[1][1].startswith("NAME ")
        or lines[2][1] != "COORDINATES NORMALIZED"
        or not lines[3][1].startswith("TRAILING_EDGE ")
    ):
        raise ValidationError(
            "Expected NAME, COORDINATES NORMALIZED and TRAILING_EDGE headers"
        )
    name = text(lines[1][1][5:], "airfoil name")
    trailing_edge = lines[3][1].removeprefix("TRAILING_EDGE ")
    if trailing_edge not in TRAILING_EDGES:
        raise ValidationError("Unsupported trailing-edge convention")
    points = []
    for lineno, line in lines[4:]:
        fields = line.split()
        if len(fields) != 2:
            raise ValidationError(f"Line {lineno}: expected two coordinates x/c z/c")
        try:
            points.append(
                tuple(number(float(v), f"line {lineno} coordinate") for v in fields)
            )
        except (ValueError, OverflowError) as exc:
            raise ValidationError(
                f"Line {lineno}: coordinates must be finite numbers"
            ) from exc
    return _profile(
        name, tuple(points), trailing_edge, "imported", source_name, source_text
    )
