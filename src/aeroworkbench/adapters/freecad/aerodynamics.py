"""Read actual native vertices for independent aerodynamic station comparison."""

import math

from aeroworkbench.domain.aerodynamics import expected_stations, wing_references

from .host import ensure_main_thread


def measure_wing(shape, component):
    ensure_main_thread()
    reference = wing_references(component)
    if (
        shape.isNull()
        or not shape.isValid()
        or len(shape.Solids) != 1
        or shape.Volume <= 0
    ):
        raise ValueError("One valid measured native wing solid required")
    vertices = [
        (-v.Point.x / 1000, -v.Point.y / 1000, v.Point.z / 1000) for v in shape.Vertexes
    ]
    if not vertices or len(vertices) > 10000:
        raise ValueError("Native wing vertex bound exceeded")
    stations = []
    for target in expected_stations(component):
        measured = {}
        for name, point in target["points"].items():
            actual = min(vertices, key=lambda value: math.dist(value, point))
            if math.dist(actual, point) > 1e-9:
                raise ValueError("Native wing no longer matches its canonical station")
            measured[name] = list(actual)
        stations.append({"name": target["name"], "points": measured})
    span = max(v[1] for v in vertices) - min(v[1] for v in vertices)
    by_name = {row["name"]: row["points"] for row in stations}
    root_chord = math.dist(by_name["right_root"]["le"], by_name["right_root"]["te"])
    tip_chord = math.dist(by_name["right_tip"]["le"], by_name["right_tip"]["te"])
    area = span * (root_chord + tip_chord) / 2
    if (
        abs(span - reference["span_m"]) > 1e-9
        or abs(area - reference["area_m2"]) > 1e-9
    ):
        raise ValueError("Native measured wing span/nominal area differs from source")
    return {
        "kind": "actual native BREP vertex measurements; quarter-chord is derived",
        "component_id": component.id,
        "component": component.to_dict(),
        "stations": stations,
        "span_m": span,
        "nominal_area_m2": area,
        "area_basis": "measured station chord lengths and projected quarter-chord span",
        "volume_mm3": shape.Volume,
        "valid_single_solid": True,
    }
