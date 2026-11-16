"""Bounded, host-independent first-order SU2 fluid-mesh verification.

Gmsh4.15.2 writes VTK types, zero-based explicit IDs, %.16g coordinates,
and physical surface names as markers. This reader supports tetrahedra10 and
linear six-node prisms13 and five-node pyramids14, with triangle5/quad9 boundaries.
It does not certify
CAD fidelity, global inter-cell intersections, viscous resolution or flow y+.
Coordinates have no units in SU2: the caller must bind their unit/frame identity.
Prism ordering is explicit: the legacy standard_wedge reference differs from
SU2v8.6 native CPrism. The su2_native profile applies a fixed reference-coordinate
permutation while preserving raw bytes, point positions and cell node sets.
"""

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from types import MappingProxyType

MAX_BYTES = 16 * 1024 * 1024
MAX_POINTS = 50_000
MAX_CELLS = 150_000
MAX_BOUNDARY_FACES = 60_000
MAX_MARKERS = 3
_FLOAT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_CELL_NODES = {10: 4, 13: 6, 14: 5}
_FACE_NODES = {5: 3, 9: 4}
_FACES = {
    10: ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)),
    13: ((0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)),
    14: ((0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)),
}
_GAUSS = (0.5 - math.sqrt(1 / 12), 0.5 + math.sqrt(1 / 12))


def _finite(value, label):
    if not math.isfinite(value):
        raise ValueError(f"Nonfinite {label} or arithmetic overflow")
    return value


def _sum(values, label):
    try:
        return _finite(math.fsum(values), label)
    except OverflowError as exc:
        raise ValueError(f"Nonfinite {label} or arithmetic overflow") from exc


def _integer(token, label, maximum=None):
    if not re.fullmatch(r"[0-9]{1,12}", token):
        raise ValueError(f"{label} requires a nonnegative integer")
    value = int(token)
    if maximum is not None and value > maximum:
        raise ValueError(f"{label} exceeds its bound")
    return value


def _coordinate(token):
    if not _FLOAT.fullmatch(token):
        raise ValueError("Mesh coordinate requires a finite numeric token")
    return _finite(float(token), "mesh coordinate")


def _sub(a, b):
    return tuple(_finite(x - y, "coordinate difference") for x, y in zip(a, b))


def _add(a, b):
    return tuple(_finite(x + y, "vector sum") for x, y in zip(a, b))


def _scale(a, s):
    return tuple(_finite(x * s, "vector scaling") for x in a)


def _dot(a, b):
    return _sum((x * y for x, y in zip(a, b)), "dot product")


def _cross(a, b):
    return tuple(
        _finite(v, "cross product")
        for v in (
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        )
    )


def _norm(a):
    return _finite(math.hypot(*a), "vector norm")


def _det(a, b, c):
    return _dot(a, _cross(b, c))


def _mean(points):
    return tuple(
        _sum((p[d] for p in points), "coordinate mean") / len(points) for d in range(3)
    )


def _triangle_quality(a, b, c):
    u, v, w = _sub(b, a), _sub(c, a), _sub(c, b)
    twice_area = _norm(_cross(u, v))
    denominator = _sum((_dot(e, e) for e in (u, v, w)), "triangle edge squares")
    if twice_area <= 0 or denominator <= 0:
        raise ValueError("Degenerate boundary triangle or quad subtriangle")
    return twice_area / 2, 2 * math.sqrt(3) * twice_area / denominator


def _prism_derivatives(p, r, s, t):
    a = _sub(p[1], p[0])
    b = _sub(p[2], p[0])
    c = _sub(_sub(p[4], p[3]), a)
    d = _sub(_sub(p[5], p[3]), b)
    e = _sub(p[3], p[0])
    return (
        _add(a, _scale(c, t)),
        _add(b, _scale(d, t)),
        _add(e, _add(_scale(c, r), _scale(d, s))),
    )


def _cell_geometry(kind, nodes, points):
    p = [points[i] for i in nodes]
    if kind == 10:
        jac = _det(_sub(p[1], p[0]), _sub(p[2], p[0]), _sub(p[3], p[0]))
        if jac <= 0:
            raise ValueError("Tetrahedron must have positive oriented volume")
        volume = jac / 6
        if volume <= 0:
            raise ValueError("Tetrahedron volume underflows numeric resolution")
        edge_squares = _sum(
            (
                _dot(_sub(p[j], p[i]), _sub(p[j], p[i]))
                for i in range(4)
                for j in range(i + 1, 4)
            ),
            "tetrahedron edge squares",
        )
        quality = 12 * (3 * volume) ** (2 / 3) / edge_squares
        return volume, jac, _finite(quality, "tetrahedron mean ratio")

    if kind == 14:
        # VTK5-node pyramid: X=(1-t)*B(r,s)+t*apex, B bilinear.
        # detJ=(1-t)^2*F(r,s), with F bilinear: its four base-corner
        # values bound F everywhere. The reference apex collapse is expected,
        # not an inverted element. The closed-cube Jacobian infimum is zero.
        # Volume = integral(F)/3 = sum(F at four corners)/12.
        factors, scaled = [], []
        for r, s, corner in (
            (0.0, 0.0, 0),
            (1.0, 0.0, 1),
            (1.0, 1.0, 2),
            (0.0, 1.0, 3),
        ):
            dr = _add(_scale(_sub(p[1], p[0]), 1 - s), _scale(_sub(p[2], p[3]), s))
            ds = _add(_scale(_sub(p[3], p[0]), 1 - r), _scale(_sub(p[2], p[1]), r))
            dt = _sub(p[4], p[corner])
            factor = _det(dr, ds, dt)
            if factor <= 0:
                raise ValueError("Pyramid has a nonpositive collapsed-Jacobian factor")
            scale = _finite(_norm(dr) * _norm(ds) * _norm(dt), "pyramid Jacobian scale")
            if scale <= 0:
                raise ValueError("Degenerate pyramid Jacobian directions")
            factors.append(factor)
            scaled.append(factor / scale)
        volume = _sum(factors, "pyramid volume") / 12
        if volume <= 0:
            raise ValueError("Pyramid volume underflows numeric resolution")
        return volume, 0.0, min(scaled)

    # For the linear wedge, detJ is affine over the reference triangle for any
    # t, and quadratic along t. The global minimum therefore lies on one of the
    # three triangle corners, at t=0, t=1, or its quadratic stationary point.
    # This is an analytic candidate search in floating arithmetic, not interval
    # certification or a claim about high-order/curved elements.
    minima, scaled, integral = [], [], []
    for r, s in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)):

        def jacobian(t):
            return _det(*_prism_derivatives(p, r, s, t))

        d0, dm, d1 = (jacobian(t) for t in (0.0, 0.5, 1.0))
        quadratic = _finite(2 * (d1 + d0 - 2 * dm), "prism polynomial")
        linear = _finite(d1 - d0 - quadratic, "prism polynomial")
        candidates = [0.0, 0.5, 1.0]
        if quadratic > 0:
            stationary = -linear / (2 * quadratic)
            if 0 < stationary < 1:
                candidates.append(stationary)
        for t in candidates:
            derivatives = _prism_derivatives(p, r, s, t)
            value = _det(*derivatives)
            if value <= 0:
                raise ValueError("Prism has a nonpositive linear-wedge Jacobian")
            lengths = [_norm(v) for v in derivatives]
            product = _finite(math.prod(lengths), "prism Jacobian scale")
            if product <= 0:
                raise ValueError("Degenerate prism Jacobian directions")
            minima.append(value)
            scaled.append(value / product)
        integral.append(_sum((d0, 4 * dm, d1), "prism integral"))
    volume = _sum(integral, "prism volume") / 36
    if volume <= 0:
        raise ValueError("Prism must have positive volume")
    return volume, min(minima), min(scaled)


@dataclass(frozen=True)
class FluidCell:
    kind: int
    nodes: tuple
    volume: float
    min_jacobian: float
    quality: float


@dataclass(frozen=True)
class BoundaryFace:
    kind: int
    nodes: tuple


@dataclass(frozen=True)
class WallSpacing:
    face_index: int
    cell_id: int
    offwall_node_ids: tuple
    normal_heights: tuple
    first_height: float | None


@dataclass(frozen=True)
class FluidMesh:
    points: tuple
    cells: tuple
    markers: MappingProxyType
    sha256: str
    wall_spacing: tuple
    _report_json: str

    def report(self):
        """Return independent JSON metadata; mutations do not alter this mesh."""
        return json.loads(self._report_json)


def _same_cycle(a, b):
    return any(tuple(a) == tuple(b[k:] + b[:k]) for k in range(len(b)))


def _face_geometry(nodes, points, origin):
    p = [points[i] for i in nodes]
    if len(nodes) == 3:
        area, quality = _triangle_quality(*p)
        normal_area = _scale(_cross(_sub(p[1], p[0]), _sub(p[2], p[0])), 0.5)
        flux = _det(*[_sub(v, origin) for v in p]) / 6
        return area, normal_area, _mean(p), flux, quality, 0.0
    # 2x2 quadrature integrates vector area and divergence-volume flux exactly
    # for a bilinear quad. Its scalar area is quadrature, not an exact formula
    # for a warped surface; that distinction remains explicit in report().
    samples, normal_areas, fluxes = [], [], []
    for u in _GAUSS:
        for v in _GAUSS:
            point = tuple(
                _sum(
                    (
                        (1 - u) * (1 - v) * p[0][d],
                        u * (1 - v) * p[1][d],
                        u * v * p[2][d],
                        (1 - u) * v * p[3][d],
                    ),
                    "quad point",
                )
                for d in range(3)
            )
            du = _add(_scale(_sub(p[1], p[0]), 1 - v), _scale(_sub(p[2], p[3]), v))
            dv = _add(_scale(_sub(p[3], p[0]), 1 - u), _scale(_sub(p[2], p[1]), u))
            cross = _cross(du, dv)
            samples.append(_norm(cross) / 4)
            normal_areas.append(_scale(cross, 0.25))
            fluxes.append(_dot(_sub(point, origin), cross) / 12)
    area = _sum(samples, "quad area")
    normal_area = tuple(
        _sum((n[d] for n in normal_areas), "quad vector area") for d in range(3)
    )
    quality = min(
        _triangle_quality(p[0], p[1], p[2])[1], _triangle_quality(p[0], p[2], p[3])[1]
    )
    normal = _cross(_sub(p[1], p[0]), _sub(p[2], p[0]))
    warp = abs(_dot(_sub(p[3], p[0]), normal)) / _norm(normal)
    if area <= 0 or _norm(normal_area) <= 0:
        raise ValueError("Degenerate quad area or normal")
    return area, normal_area, _mean(p), _sum(fluxes, "quad flux"), quality, warp


def _verify(points, cells, markers, checksum, wall_marker, prism_ordering):
    faces, used = {}, set()
    neighbors = [[] for _ in cells]
    for cell_id, cell in enumerate(cells):
        used.update(cell.nodes)
        for local_face in _FACES[cell.kind]:
            ordered = tuple(cell.nodes[i] for i in local_face)
            key = tuple(sorted(ordered))
            if key not in faces:
                faces[key] = [(cell_id, ordered)]
            else:
                faces[key].append((cell_id, ordered))
                if len(faces[key]) > 2:
                    raise ValueError("Nonmanifold fluid face incidence exceeds two")
    if len(used) != len(points):
        raise ValueError("Mesh contains orphan points")
    exterior = {}
    for key, adjacent in faces.items():
        if len(adjacent) == 1:
            exterior[key] = adjacent[0]
        else:
            (a, face_a), (b, face_b) = adjacent
            if not _same_cycle(face_a, tuple(reversed(face_b))):
                raise ValueError("Interior fluid faces do not have opposite winding")
            neighbors[a].append(b)
            neighbors[b].append(a)
    seen, stack = {0}, [0]
    while stack:
        for neighbor in neighbors[stack.pop()]:
            if neighbor not in seen:
                seen.add(neighbor)
                stack.append(neighbor)
    if len(seen) != len(cells):
        raise ValueError("Fluid cells must form one connected volume")

    bounds = [[min(p[d] for p in points), max(p[d] for p in points)] for d in range(3)]
    origin = tuple(a + (b - a) / 2 for a, b in bounds)
    box_volume = _finite(math.prod(b - a for a, b in bounds), "bounding volume")
    wall_nodes = {i for face in markers.get(wall_marker, ()) for i in face.nodes}
    exported, marker_reports, boundary_fluxes, spacings = set(), {}, [], []
    tri_qualities, quad_qualities, quad_warps = [], [], []
    nonpositive_heights = 0
    for name, marker in markers.items():
        areas, vector_areas = [], []
        aligned = reversed_count = 0
        for face_index, face in enumerate(marker):
            key = tuple(sorted(face.nodes))
            if key in exported:
                raise ValueError("Duplicate or overlapping boundary marker face")
            exported.add(key)
            if key not in exterior:
                raise ValueError("Marker face is not a true fluid exterior face")
            cell_id, outward = exterior[key]
            if _same_cycle(face.nodes, outward):
                aligned += 1
            elif _same_cycle(face.nodes, tuple(reversed(outward))):
                reversed_count += 1
            else:
                raise ValueError("Boundary quad ordering does not match its cell face")
            area, area_vector, center, flux, quality, warp = _face_geometry(
                outward, points, origin
            )
            areas.append(area)
            vector_areas.append(area_vector)
            boundary_fluxes.append(flux)
            if face.kind == 5:
                tri_qualities.append(quality)
            else:
                quad_qualities.append(quality)
                quad_warps.append(warp)
            if name == wall_marker:
                inward = _scale(area_vector, -1 / _norm(area_vector))
                offwall = tuple(i for i in cells[cell_id].nodes if i not in wall_nodes)
                heights = tuple(_dot(_sub(points[i], center), inward) for i in offwall)
                nonpositive_heights += sum(h <= 0 for h in heights)
                positive = [h for h in heights if h > 0]
                spacings.append(
                    WallSpacing(
                        face_index,
                        cell_id,
                        offwall,
                        heights,
                        min(positive) if positive else None,
                    )
                )
        marker_reports[name] = {
            "faces": len(marker),
            "triangles": sum(f.kind == 5 for f in marker),
            "quads": sum(f.kind == 9 for f in marker),
            "area": _sum(areas, "marker area"),
            "outward_vector_area": [
                _sum((n[d] for n in vector_areas), "marker normal") for d in range(3)
            ],
            "winding_aligned": aligned,
            "winding_reversed": reversed_count,
        }
    if exported != set(exterior):
        raise ValueError("Fluid exterior faces are missing boundary marker labels")
    total_volume = _sum((c.volume for c in cells), "total cell volume")
    boundary_volume = _sum(boundary_fluxes, "closed boundary volume")
    tolerance = max(1e-12 * total_volume, 1e-14 * box_volume)
    closure_error = abs(total_volume - boundary_volume)
    if closure_error > tolerance:
        raise ValueError("Cell and oriented boundary volumes do not close")
    heights = sorted(s.first_height for s in spacings if s.first_height is not None)
    tet_quality = [c.quality for c in cells if c.kind == 10]
    prism_quality = [c.quality for c in cells if c.kind == 13]
    pyramid_quality = [c.quality for c in cells if c.kind == 14]
    report = {
        "schema_version": 1,
        "mesh_sha256": checksum,
        "dimension": 3,
        "coordinate_unit": "not_encoded_in_SU2; caller must bind units/frame",
        "points": len(points),
        "cells": len(cells),
        "cells_by_type": {str(k): v for k, v in Counter(c.kind for c in cells).items()},
        "prism_node_ordering": {
            "input_profile": prism_ordering,
            "internal_reference": "standard_wedge",
            "fixed_input_to_reference_permutation": (
                [1, 0, 2, 4, 3, 5]
                if prism_ordering == "su2_native"
                else [0, 1, 2, 3, 4, 5]
            ),
            "basis": (
                "explicit convention, never adaptive repair; "
                "coordinates/node sets unchanged"
            ),
        },
        "boundary_faces": len(exterior),
        "interior_faces": len(faces) - len(exterior),
        "connected_fluid_components": 1,
        "bounds_xyz": bounds,
        "total_volume": total_volume,
        "min_cell_volume": min(c.volume for c in cells),
        "max_cell_volume": max(c.volume for c in cells),
        "min_cell_jacobian": min(c.min_jacobian for c in cells),
        "jacobian_interpretation": (
            "Pyramid reference-apex collapse has Jacobian infimum0; positive "
            "bilinear collapsed factor is checked analytically at four base corners"
            if pyramid_quality
            else "positive reference-element Jacobian minima"
        ),
        "markers": marker_reports,
        "quality": {
            "min_tet_mean_ratio": min(tet_quality) if tet_quality else None,
            "min_prism_scaled_jacobian": min(prism_quality) if prism_quality else None,
            "min_pyramid_base_scaled_jacobian": min(pyramid_quality)
            if pyramid_quality
            else None,
            "pyramid_positivity": (
                "analytic four-corner positivity of bilinear F in detJ=(1-t)^2*F; "
                "expected reference-apex collapse, floating arithmetic"
            ),
            "pyramid_quality": (
                "sampled base-corner normalized Jacobian factors; "
                "not global scaled-Jacobian minimum"
            ),
            "min_boundary_triangle_quality": min(tri_qualities)
            if tri_qualities
            else None,
            "min_quad_subtriangle_quality": min(quad_qualities)
            if quad_qualities
            else None,
            "max_quad_warp_distance": max(quad_warps, default=0.0),
            "tet_definition": "12*(3*V)^(2/3)/sum(six edge lengths squared)",
            "prism_definition": (
                "min sampled detJ/(|dr|*|ds|*|dt|) at analytic-min candidates"
            ),
            "prism_positivity": (
                "analytic extrema of three quadratic Jacobians for linear wedge; "
                "floating arithmetic"
            ),
            "quad_area": (
                "2x2 bilinear-face quadrature; scalar area approximate for warped quads"
            ),
        },
        "closure": {
            "cell_volume": total_volume,
            "boundary_volume": boundary_volume,
            "absolute_error": closure_error,
            "tolerance": tolerance,
        },
        "wall_spacing": {
            "wall_marker": wall_marker,
            "faces": len(spacings),
            "covered_faces": len(heights),
            "missing_faces": len(spacings) - len(heights),
            "nonpositive_candidates": nonpositive_heights,
            "min_first_height": min(heights) if heights else None,
            "max_first_height": max(heights) if heights else None,
            "median_first_height": (
                (heights[(len(heights) - 1) // 2] + heights[len(heights) // 2]) / 2
                if heights
                else None
            ),
            "method": (
                "first positive normal projection of adjacent offwall VERTICES, "
                "excluding all wall nodes; no centroid factor"
            ),
            "limits": (
                "mesh-face mean normal/plane diagnostic; not SU2 nearest-neighbor "
                "selection, CAD wall distance or actual flow y+"
            ),
        },
        "limitations": [
            "No global cell/surface intersection certification or CAD fidelity test",
            "No curved/high-order cells, unknown types or nonconforming "
            "quad-to-triangle interfaces",
            "Positive Jacobians and geometric spacing do not establish "
            "viscous BL or CFD adequacy",
            "Exported boundary winding is reported; closure derives outward "
            "winding from positive cells",
        ],
    }
    return report, tuple(spacings)


def parse_fluid_mesh(
    raw,
    expected_markers=("wall", "farfield"),
    *,
    wall_marker="wall",
    prism_ordering="standard_wedge",
):
    """Read bounded Gmsh-style SU2; reject incomplete or nonconforming topology.

    Marker names must exactly match the explicit expected set. Raw boundary
    winding can be reversed and is reported; cell orientation and interior
    winding must be positive/consistent. No units or solver model are inferred.
    The prism profile is never chosen from observed Jacobian signs.
    """
    if (
        not isinstance(expected_markers, (tuple, list))
        or not 1 <= len(expected_markers) <= MAX_MARKERS
        or any(
            not isinstance(n, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", n)
            for n in expected_markers
        )
        or len(set(expected_markers)) != len(expected_markers)
    ):
        raise ValueError("One to three unique explicit marker names required")
    if wall_marker not in expected_markers:
        raise ValueError("Explicit wall marker must be in expected regions")
    if prism_ordering not in ("standard_wedge", "su2_native"):
        raise ValueError("Explicit supported prism ordering profile required")
    if not isinstance(raw, (bytes, str)) or len(raw) > MAX_BYTES:
        raise ValueError("Fluid mesh exceeds16MiB bound or has unsupported type")
    try:
        text = raw.decode("ascii") if isinstance(raw, bytes) else raw
        encoded = text.encode("ascii")
    except UnicodeError as exc:
        raise ValueError("Fluid mesh must be ASCII") from exc
    if any((ord(c) < 32 and c not in "\r\n\t") or ord(c) == 127 for c in text):
        raise ValueError("Fluid mesh contains control characters")
    if any(len(line) > 4096 for line in text.splitlines()):
        raise ValueError("Fluid mesh line exceeds bound")
    lines = iter(
        line
        for original in text.splitlines()
        if (line := original.split("%", 1)[0].strip())
    )

    def take():
        try:
            return next(lines)
        except StopIteration as exc:
            raise ValueError("Truncated SU2 fluid mesh") from exc

    def header(key):
        match = re.fullmatch(rf"{key}\s*=\s*(\S+)", take())
        if match is None:
            raise ValueError(f"Expected fluid mesh section {key}")
        return match[1]

    if header("NDIME") != "3":
        raise ValueError("Fluid mesh requires NDIME3")
    count = _integer(header("NELEM"), "Cell count", MAX_CELLS)
    if not count:
        raise ValueError("Fluid mesh must contain volume cells")
    raw_cells, unique_cells = [], set()
    for i in range(count):
        tokens = take().split()
        kind = _integer(tokens[0], "Cell type")
        if kind not in _CELL_NODES or len(tokens) != _CELL_NODES[kind] + 2:
            raise ValueError(
                "Only first-order tetra10/prism13/pyramid14 cells with IDs supported"
            )
        nodes = tuple(_integer(t, "Cell node ID", MAX_POINTS - 1) for t in tokens[1:-1])
        if _integer(tokens[-1], "Cell ID") != i or len(set(nodes)) != len(nodes):
            raise ValueError("Duplicate cell node or nonsequential cell ID")
        key = (kind, tuple(sorted(nodes)))
        if key in unique_cells:
            raise ValueError("Duplicate fluid cell")
        unique_cells.add(key)
        raw_cells.append((kind, nodes))
    count = _integer(header("NPOIN"), "Point count", MAX_POINTS)
    if count < 4:
        raise ValueError("Fluid mesh requires at least four points")
    points, coordinates = [], set()
    for i in range(count):
        tokens = take().split()
        if len(tokens) != 4 or _integer(tokens[-1], "Point ID") != i:
            raise ValueError(
                "Three coordinates and sequential original Point ID required"
            )
        point = tuple(_coordinate(t) for t in tokens[:3])
        if point in coordinates:
            raise ValueError("Duplicate point coordinates")
        points.append(point)
        coordinates.add(point)
    cells = []
    for kind, nodes in raw_cells:
        if max(nodes) >= len(points):
            raise ValueError("Cell node ID outside point range")
        if kind == 13 and prism_ordering == "su2_native":
            # SU2v8.6 CPrism's face/order convention is opposite the standard
            # wedge reference map. This fixed involution changes neither node
            # sets nor coordinates; a folded cell still fails the same test.
            nodes = tuple(nodes[i] for i in (1, 0, 2, 4, 3, 5))
        volume, minimum, quality = _cell_geometry(kind, nodes, points)
        cells.append(FluidCell(kind, nodes, volume, minimum, quality))
    if _integer(header("NMARK"), "Marker count", MAX_MARKERS) != len(expected_markers):
        raise ValueError("Marker count differs from expected regions")
    markers, total_faces = {}, 0
    for _ in expected_markers:
        name = header("MARKER_TAG")
        if name not in expected_markers or name in markers:
            raise ValueError("Unexpected or duplicate marker name")
        count = _integer(
            header("MARKER_ELEMS"), "Boundary face count", MAX_BOUNDARY_FACES
        )
        total_faces += count
        if not count or total_faces > MAX_BOUNDARY_FACES:
            raise ValueError("Boundary markers must be nonempty and total at most60000")
        faces = []
        for _ in range(count):
            tokens = take().split()
            kind = _integer(tokens[0], "Boundary face type")
            if kind not in _FACE_NODES or len(tokens) != _FACE_NODES[kind] + 1:
                raise ValueError(
                    "Only first-order triangle5/quad9 boundary faces supported"
                )
            nodes = tuple(
                _integer(t, "Boundary node ID", len(points) - 1) for t in tokens[1:]
            )
            if len(set(nodes)) != len(nodes):
                raise ValueError("Boundary face has duplicate nodes")
            faces.append(BoundaryFace(kind, nodes))
        markers[name] = tuple(faces)
    if next(lines, None) is not None:
        raise ValueError("Unexpected data after fluid mesh markers")
    checksum = hashlib.sha256(encoded).hexdigest()
    report, spacing = _verify(
        points, cells, markers, checksum, wall_marker, prism_ordering
    )
    return FluidMesh(
        tuple(points),
        tuple(cells),
        MappingProxyType(markers),
        checksum,
        spacing,
        json.dumps(report, sort_keys=True, allow_nan=False),
    )
