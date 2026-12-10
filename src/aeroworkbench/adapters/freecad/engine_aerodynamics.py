"""Measured BRep sections of the modular kit; no inferred aerodynamic forces."""

import json
import math

from aeroworkbench.domain.engine_motion import motion_group
from aeroworkbench.domain.engine_printing import (
    EnginePrintSpec,
    blade_sections,
    rotor_rows,
    stator_stations,
)

from .host import ensure_main_thread

SURFACES = {
    "FanCase",
    "Bypass",
    "LPCCase",
    "HPCCase",
    "CombustorOuter",
    "CombustorInner",
    "TurbineCase",
    "ExhaustCone",
}


def _cut(shape, corners):
    import Part

    import FreeCAD as App

    points = [App.Vector(*p) for p in corners]
    face = Part.Face(Part.makePolygon(points + points[:1]))
    cut = shape.section(face)
    if not cut.Edges or len(cut.Edges) > 80:
        raise ValueError("Expected a bounded nonempty native section")
    return [tuple(tuple(p) for p in edge.discretize(Number=81)) for edge in cut.Edges]


def _thickness(curves, chord):
    segments = [(a, b) for curve in curves for a, b in zip(curve, curve[1:])]
    best = 0.0
    for i in range(1, 200):
        x = chord * i / 200
        values = []
        for a, b in segments:
            if min(a[0], b[0]) <= x <= max(a[0], b[0]) and abs(b[0] - a[0]) > 1e-10:
                values.append(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
        if len(values) >= 2:
            best = max(best, max(values) - min(values))
    return best


def inspect_surface(doc, obj, span_index=4):
    ensure_main_thread()
    import FreeCAD as App

    if obj not in doc.PrintableEngine.PhysicalParts:
        raise ValueError("Select one physical engine part")
    manifest = json.loads(doc.AeroPrintManifest.ManifestJSON)
    spec = EnginePrintSpec(**manifest["spec"])
    name = obj.PrintPart
    record = next(p for p in manifest["parts"] if p["name"] == name)
    if not math.isclose(
        obj.Shape.Volume, record["volume_mm3"], rel_tol=1e-8, abs_tol=1e-5
    ):
        raise ValueError(
            (
                "Native part changed from the captured print design; regenerate "
                "its aerodynamic section"
            )
        )
    shape = obj.Shape.copy(False, False)
    shape.Placement = App.Placement()
    row = next(
        (
            r
            for r in rotor_rows(spec)
            if name in (r.name + "-blade", r.name + "-stator-quarter")
        ),
        None,
    )
    if row:
        rotor = name.endswith("-blade")
        if rotor:
            if span_index not in (2, 4):
                raise ValueError("Choose22% or78% span, away from root/shroud")
            station = blade_sections(row, spec)[span_index]
            group = motion_group(name)
            pitch = 360 / row.blade_count
            part_purpose = (
                "Rotating airfoil: exchanges work with air; actual loads require "
                "row-flow analysis."
            )
        else:
            _, x, _, casing = next(
                v for v in stator_stations(spec) if v[0].name == row.name
            )
            hub = row.hub_radius_mm + 0.7
            outer = casing.inner_radius(x) + 0.6
            station = {
                "radius_mm": hub - 0.25 + (outer - 1.1 - hub) * 0.5,
                "chord_mm": 3.0,
                "stagger_deg": -25.0,
                "sweep_mm": 0.0,
                "lean_mm": 0.0,
            }
            shape.rotate(App.Vector(), App.Vector(1, 0, 0), -15)
            group = "fixed"
            pitch = 30
            part_purpose = (
                "Stationary vane: turns flow between rotors; incoming swirl is "
                "an input, not solved."
            )
        r, c, angle = (
            station["radius_mm"],
            station["chord_mm"],
            math.radians(station["stagger_deg"]),
        )
        raw = _cut(
            shape,
            [
                (-2 * c, r, -3 * c),
                (3 * c, r, -3 * c),
                (3 * c, r, 3 * c),
                (-2 * c, r, 3 * c),
            ],
        )
        curves = []
        for curve in raw:
            points = []
            for x, y, z in curve:
                dx, dz = x - station["sweep_mm"], z - station["lean_mm"]
                points.append(
                    (
                        dx * math.cos(angle) + dz * math.sin(angle) + 0.35 * c,
                        -dx * math.sin(angle) + dz * math.cos(angle),
                    )
                )
            curves.append(tuple(points))
        te = []
        for edge in curves:
            a, b = edge[0], edge[-1]
            distance = math.dist(a, b)
            if distance > 1e-8 and (a[0] + b[0]) / 2 > 0.8 * c:
                cross = max(
                    abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]))
                    / distance
                    for p in edge
                )
                if cross < 1e-5:
                    te.append(distance)
        thickness = _thickness(curves, c)
        if not te or not 0 < thickness < c:
            raise ValueError("Native airfoil section is incomplete")
        return {
            "kind": "airfoil",
            "name": name,
            "role": row.role,
            "group": group,
            "purpose": part_purpose,
            "radius_mm": r,
            "chord_mm": c,
            "stagger_deg": station["stagger_deg"],
            "blade_count": row.blade_count if rotor else 12,
            "trailing_edge_mm": sum(te),
            "thickness_mm": thickness,
            "thickness_ratio": thickness / c,
            "trailing_edge_ratio": sum(te) / c,
            "span_fraction": (0.22 if span_index == 2 else 0.78) if rotor else 0.5,
            "curves_mm": curves,
            "native_volume_mm3": shape.Volume,
            "measurement": (
                "Actual native BRep planar cut; sampled81points/edge; thickness "
                "sampled at199chord stations."
            ),
            "pitch_deg": pitch,
        }
    base = name.removesuffix("-quarter")
    if base in SURFACES or name == "Spinner-removable":
        if base in SURFACES:
            shape.rotate(App.Vector(), App.Vector(1, 0, 0), -45)
        box = shape.optimalBoundingBox(False, False)
        radius = max(abs(box.YMin), abs(box.YMax), abs(box.ZMin), abs(box.ZMax)) + 10
        raw = _cut(
            shape,
            [
                (box.XMin - 1, 0, 0),
                (box.XMax + 1, 0, 0),
                (box.XMax + 1, radius, 0),
                (box.XMin - 1, radius, 0),
            ],
        )
        curves = [tuple((x, y) for x, y, z in curve) for curve in raw]
        purposes = {
            "FanCase": (
                "Intake wall and fan tip clearance. This print design has a "
                "cylindrical entry/flange, not an optimized bellmouth."
            ),
            "Bypass": (
                "Outer bypass duct: guides air around the core. Losses and "
                "separation are not calculated."
            ),
            "Spinner-removable": (
                "Spinner guides inlet flow around the hub. The removable cap "
                "also has print/assembly features."
            ),
            "ExhaustCone": (
                "Tail cone guides core discharge around the shaft; no nozzle "
                "pressure or thrust solution."
            ),
        }
        return {
            "kind": "surface",
            "name": name,
            "purpose": purposes.get(
                base,
                (
                    "Core flowpath/liner surface. Printed flanges and supports are "
                    "included; aerodynamic losses are uncalculated."
                ),
            ),
            "curves_mm": curves,
            "native_volume_mm3": shape.Volume,
            "measurement": "Actual native meridional BRep section (mm).",
            "axial_length_mm": box.XLength,
        }
    return {
        "kind": "mechanical",
        "name": name,
        "purpose": (
            "Mechanical attachment/support. No isolated airfoil assessment applies."
        ),
        "curves_mm": [],
    }
