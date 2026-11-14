"""Explicit polygonal section construction from validated normalized contours."""

import math

from aeroworkbench.domain.airfoil import AirfoilProfile
from aeroworkbench.domain.validation import ValidationError, number

from .host import ensure_main_thread


def section_wire(profile, chord_mm):
    ensure_main_thread()
    if not isinstance(profile, AirfoilProfile):
        raise ValidationError("A validated normalized airfoil profile is required")
    chord = number(chord_mm, "chord_mm", 1, 100000)
    points = profile.points + profile.points[:1]
    if any(math.dist(a, b) * chord < 1e-6 for a, b in zip(points, points[1:])):
        raise ValidationError("A section edge is below the 1e-6 mm modeling minimum")
    import Part

    import FreeCAD as App

    # Airfoil +u is aft, +v is up. Section plane is CAD XZ, span is CAD Y.
    wire = Part.makePolygon([App.Vector(-chord * u, 0, chord * v) for u, v in points])
    if not wire.isValid() or not wire.isClosed() or len(wire.Wires) != 1:
        raise ValidationError("Host did not produce one valid closed section wire")
    return wire
