"""Portable source-bound channel geometry and DIMENSIONAL SU2 CSV readers.

All mesh derivation is ordinary deterministic source-node selection, not a
mesher or solver. Its intended circular wall differs from every polygonal mesh
approximation. Raw source bytes remain separately hash-bound.
"""

import math
from dataclasses import dataclass

from aeroworkbench.domain.cfd_quality import SteadyPolicy
from aeroworkbench.domain.jobs import digest

from .su2_data import (
    SURFACE_HEADERS,
    _ascii,
    _csv,
    _finite,
    _integer,
    _printed_error,
    parse_history,
)

SOURCE_MESH_SHA256 = "1a7eac64244f1e4206eae3eb2af48a41d614ace59b357026c5f9dd0f56b1271f"
SOURCE_CONFIG_SHA256 = (
    "7e1143964aaf38da2dd0c2f2bdc0cc25d9bcf3e794d82987283389886df20399"
)
TUTORIAL_COMMIT = "310ae180a7789803df0bba1bf53bbe73ec2e6e1e"
STRIDES = (16, 8, 4, 2)
FRAME = "channel_xy_downstream_up"
MAX_MESH_BYTES = 4 * 1024 * 1024
MAX_POINTS = 50_000
MAX_CELLS = 40_000
MARKERS = ("inlet", "lower_wall", "outlet", "upper_wall")


def _hash(raw):
    import hashlib

    return hashlib.sha256(raw).hexdigest()


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def channel_geometry():
    """Intended physical wall geometry; independent of mesh/domain extent."""
    return {
        "schema_version": 1,
        "representation": "intended_circular_bump_channel",
        "frame": FRAME,
        "length_unit": "m",
        "channel_height_m": 1.0,
        "straight_lower_wall_y_m": 0.0,
        "bump_x_limits_m": [1.0, 2.0],
        "circle_center_m": [1.5, -1.2],
        "circle_radius_m": 1.3,
        "source_mesh_sha256": SOURCE_MESH_SHA256,
        "source_config_sha256": SOURCE_CONFIG_SHA256,
        "source_repository_commit": TUTORIAL_COMMIT,
        "qualification": (
            "Intended common circular arc, verified against source nodes; "
            "actual SU2 walls are separately reported piecewise linear meshes."
        ),
    }


@dataclass(frozen=True)
class QuadMesh:
    """Validated finite, positively oriented structured quadrilateral mesh."""

    sha256: str
    points: tuple
    quads: tuple
    markers: tuple
    nx: int
    ny: int

    @property
    def wall_node_ids(self):
        # The source MARKER_PLOTTING contains lower_wall only.
        return tuple(range(self.nx))

    def report(self):
        areas, corners, heights = [], [], []
        for index, cell in enumerate(self.quads):
            q = [self.points[k] for k in cell]
            areas.append(
                0.5 * math.fsum(_cross(q[k], q[(k + 1) % 4]) for k in range(4))
            )
            corners.extend(
                _cross(
                    _sub(q[(k + 1) % 4], q[k]),
                    _sub(q[(k + 2) % 4], q[(k + 1) % 4]),
                )
                for k in range(4)
            )
            row = index // (self.nx - 1)
            if row == 0:
                edge = _sub(q[1], q[0])
                heights.extend(
                    _cross(edge, _sub(q[k], q[0])) / math.hypot(*edge) for k in (2, 3)
                )
            if row == self.ny - 2:
                edge = _sub(q[3], q[2])
                heights.extend(
                    _cross(edge, _sub(q[k], q[2])) / math.hypot(*edge) for k in (0, 1)
                )
        return {
            "nodes": len(self.points),
            "quads": len(self.quads),
            "nx": self.nx,
            "ny": self.ny,
            "bounds_xy_m": [
                min(p[0] for p in self.points),
                min(p[1] for p in self.points),
                max(p[0] for p in self.points),
                max(p[1] for p in self.points),
            ],
            "fluid_polygon_area_m2": math.fsum(areas),
            "minimum_quad_area_m2": min(areas),
            "minimum_corner_jacobian_m2": min(corners),
            "jacobian_parameterization": "Bilinear reference square [0,1]^2",
            "positive_bilinear_corner_jacobians": min(corners) > 0,
            "boundary_edge_coverage": "complete_exact_tensor_boundary",
            "markers": {name: len(edges) for name, edges in self.markers},
            "wall_adjacent_first_offwall_node_normal_height_min_m": min(heights),
            "near_wall_qualification": (
                "Geometric opposite-node distances, not centroid distances or "
                "native SU2 nearest-node wall distance; Euler/slip y+ N/A."
            ),
            "physical_validation": "not_validated",
        }


def parse_quad_mesh(raw):
    """Bounded independent validation of this structured SU2 ASCII profile.

    Accept only explicit sequential node/cell IDs, first-order quads, and the
    four complete named channel edge sets. Raw edge order may be shuffled.
    Positive corner Jacobians prove each bilinear quad positive throughout.
    """
    text = _ascii(raw, MAX_MESH_BYTES, "Channel mesh")
    lines = iter(
        active
        for line in text.splitlines()
        if (active := line.split("%", 1)[0].strip())
    )

    def take():
        try:
            return next(lines)
        except StopIteration as exc:
            raise ValueError("Truncated channel mesh") from exc

    def key(name, maximum):
        line = take().split("=", 1)
        if len(line) != 2 or line[0].strip() != name:
            raise ValueError("Unexpected channel mesh section")
        return _integer(line[1].strip(), name, maximum)

    if key("NDIME", 3) != 2:
        raise ValueError("Two-dimensional channel mesh required")
    count = key("NELEM", MAX_CELLS)
    cells = []
    for index in range(count):
        values = [_integer(v, "quad integer", MAX_POINTS) for v in take().split()]
        if len(values) != 6 or values[0] != 9 or values[-1] != index:
            raise ValueError("Explicit sequential first-order quad IDs required")
        cells.append(tuple(values[1:5]))
    count = key("NPOIN", MAX_POINTS)
    points = []
    for index in range(count):
        values = take().split()
        if len(values) != 3 or _integer(values[2], "point ID") != index:
            raise ValueError("Explicit sequential channel point IDs required")
        point = tuple(_finite(v, "coordinate") for v in values[:2])
        if any(abs(v) > 10 for v in point):
            raise ValueError("Channel coordinate bound exceeded")
        points.append(point)
    if not cells or cells[0][:2] != (0, 1):
        raise ValueError("Canonical tensor connectivity required")
    nx = cells[0][3]
    if not 2 <= nx <= 512 or len(points) % nx:
        raise ValueError("Invalid tensor dimensions")
    ny = len(points) // nx
    if not 2 <= ny <= 256 or len(cells) != (nx - 1) * (ny - 1):
        raise ValueError("Invalid tensor cell count")
    for index, cell in enumerate(cells):
        j, i = divmod(index, nx - 1)
        if cell != (j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i):
            raise ValueError("Quad connectivity differs from tensor order")
        q = [points[k] for k in cell]
        if any(
            _cross(_sub(q[(k + 1) % 4], q[k]), _sub(q[(k + 2) % 4], q[(k + 1) % 4]))
            <= 0
            for k in range(4)
        ):
            raise ValueError("Nonpositive or folded quadrilateral")
    if key("NMARK", 4) != 4:
        raise ValueError("Exactly four channel markers required")
    expected = {
        "lower_wall": {(i, i + 1) for i in range(nx - 1)},
        "upper_wall": {
            ((ny - 1) * nx + i + 1, (ny - 1) * nx + i) for i in range(nx - 1)
        },
        "inlet": {((j + 1) * nx, j * nx) for j in range(ny - 1)},
        "outlet": {(j * nx + nx - 1, (j + 1) * nx + nx - 1) for j in range(ny - 1)},
    }
    markers = {}
    for _ in range(4):
        line = take().split("=", 1)
        if len(line) != 2 or line[0].strip() != "MARKER_TAG":
            raise ValueError("Expected channel marker tag")
        name = line[1].strip()
        if name not in expected or name in markers:
            raise ValueError("Unknown or duplicate channel marker")
        edges = []
        for _ in range(key("MARKER_ELEMS", 2000)):
            values = [_integer(v, "edge integer", MAX_POINTS) for v in take().split()]
            if len(values) != 3 or values[0] != 3:
                raise ValueError("First-order channel edges required")
            edges.append(tuple(values[1:]))
        if len(edges) != len(expected[name]) or set(edges) != expected[name]:
            raise ValueError("Missing, duplicate or incorrectly oriented marker edge")
        markers[name] = tuple(edges)
    if next(lines, None) is not None:
        raise ValueError("Unsupported channel mesh trailer")
    return QuadMesh(
        _hash(text.encode("ascii")),
        tuple(points),
        tuple(cells),
        tuple((name, markers[name]) for name in MARKERS),
        nx,
        ny,
    )


def _distance(point, a, b):
    dx, dy = _sub(b, a)
    t = max(
        0,
        min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx * dx + dy * dy)),
    )
    return math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy)


def _serialize(points, nx, ny):
    lines = ["NDIME= 2", f"NELEM= {(nx - 1) * (ny - 1)}"]
    for j in range(ny - 1):
        for i in range(nx - 1):
            k = j * nx + i
            lines.append(f"9 {k} {k + 1} {k + nx + 1} {k + nx} {j * (nx - 1) + i}")
    lines += [f"NPOIN= {len(points)}"]
    lines += [f"{x:.17g} {y:.17g} {k}" for k, (x, y) in enumerate(points)]
    markers = {
        "inlet": [((j + 1) * nx, j * nx) for j in range(ny - 1)],
        "lower_wall": [(i, i + 1) for i in range(nx - 1)],
        "outlet": [(j * nx + nx - 1, (j + 1) * nx + nx - 1) for j in range(ny - 1)],
        "upper_wall": [
            ((ny - 1) * nx + i + 1, (ny - 1) * nx + i) for i in range(nx - 1)
        ],
    }
    lines.append("NMARK= 4")
    for name in MARKERS:
        edges = markers[name]
        lines += [f"MARKER_TAG= {name}", f"MARKER_ELEMS= {len(edges)}"]
        lines += [f"3 {a} {b}" for a, b in edges]
    return ("\n".join(lines) + "\n").encode("ascii")


def derive_mesh(source_raw, stride, *, domain_extension=False):
    """Select nested original nodes; optionally append controlled straight strips.

    Coordinate float values round-trip exactly through .17g. Original bytes are
    archived independently; no source point is fitted, moved, or snapped.
    """
    if (
        type(stride) is not int
        or stride not in STRIDES
        or type(domain_extension) is not bool
    ):
        raise ValueError("Registered source stride and explicit domain flag required")
    if domain_extension and stride != 2:
        raise ValueError("Domain comparison is registered only at finest study grid")
    if _hash(source_raw) != SOURCE_MESH_SHA256:
        raise ValueError("Exact official channel source mesh required")
    source = parse_quad_mesh(source_raw)
    if (source.nx, source.ny) != (256, 128):
        raise ValueError("Unexpected source tensor dimensions")
    ix = tuple(range(0, 255, stride)) + (255,)
    iy = tuple(range(0, 127, stride)) + (127,)
    extension = 26 if domain_extension else 0
    xs = tuple(-0.5 + k * (0.5 / 26) for k in range(26)) if extension else ()
    xe = tuple(3.0 + k * (0.5 / 26) for k in range(1, 27)) if extension else ()
    points = []
    for j in iy:
        inlet, outlet = source.points[j * 256], source.points[j * 256 + 255]
        if inlet[0] != 0 or outlet[0] != 3 or inlet[1] != outlet[1]:
            raise ValueError("Source straight-strip endpoints changed")
        points += [(x, inlet[1]) for x in xs]
        points += [source.points[j * 256 + i] for i in ix]
        points += [(x, outlet[1]) for x in xe]
    nx, ny = len(ix) + 2 * extension, len(iy)
    raw = _serialize(points, nx, ny)
    mesh = parse_quad_mesh(raw)
    source_wall = source.points[:256]
    wall = tuple(source.points[i] for i in ix)
    error = max(
        min(_distance(p, a, b) for a, b in zip(wall, wall[1:])) for p in source_wall
    )
    arc_error = max(
        abs((x - 1.5) ** 2 + (y + 1.2) ** 2 - 1.3**2)
        for x, y in source_wall
        if y > 1e-12
    )
    if arc_error > 1e-12:
        raise ValueError("Source bump nodes differ from common intended circle")
    controls = {
        "case_id": f"bump_s{stride}" + ("_extended" if extension else ""),
        "source_stride": stride,
        "domain_extension": domain_extension,
        "extension_length_each_end_m": 0.5 if extension else 0.0,
        "extension_strips_each_end": extension,
        "domain_bounds_xy_m": [-0.5, 0.0, 3.5, 1.0]
        if extension
        else [0.0, 0.0, 3.0, 1.0],
        "source_i_indices": list(ix),
        "source_j_indices": list(iy),
        "source_mesh_sha256": SOURCE_MESH_SHA256,
        "derived_mesh_sha256": mesh.sha256,
        "intended_geometry_sha256": digest(channel_geometry()),
        "nx": nx,
        "ny": ny,
        "nodes": len(mesh.points),
        "cells": len(mesh.quads),
        "nominal_area_for_h_proxy_m2": 3.0,
        "nearfield_cells": (len(ix) - 1) * (len(iy) - 1),
        "representative_h_m": math.sqrt(3.0 / ((len(ix) - 1) * (len(iy) - 1))),
        "h_qualification": (
            "Fixed nominal area cell-count proxy; not pointwise uniform "
            "refinement. Domain variant is not a refinement-study level."
        ),
        "source_terminal_index_gaps": [ix[-1] - ix[-2], iy[-1] - iy[-2]],
        "maximum_source_wall_node_to_coarse_polyline_distance_m": error,
        "source_circle_equation_max_error_m2": arc_error,
        "source_apex_point_id": 128,
        "apex_point_id": extension + ix.index(128),
        "apex_xy_m": list(source.points[128]),
        "source_node_values_exactly_retained": True,
        "coarsened_nearfield_nodes_and_cells_unchanged_by_extension": True,
        "discretization_qualification": (
            "Same intended source circular geometry; changed piecewise-linear "
            "wall discretization measured separately. Full source grid is "
            "geometry reference, not a study solve."
        ),
    }
    return raw, controls


def reference_scales():
    """DIMENSIONAL source: pressure/temperature/velocity already carry SI units."""
    return {
        "nondimensionalization": "DIMENSIONAL (verified v8.6 default)",
        "pressure_multiplier_to_Pa": 1.0,
        "velocity_multiplier_to_m_s": 1.0,
        "density_multiplier_to_kg_m3": 1.0,
        "temperature_multiplier_to_K": 1.0,
        "freestream_reference_pressure_Pa": 101300.0,
        "freestream_reference_temperature_K": 288.0,
        "initial_reference_Mach": 0.5,
        "boundary_driven_steady_Mach_description": (
            "Approximately 0.1 per original source inlet comment; actual "
            "result must be measured."
        ),
        "dynamic_pressure_Pa": 17727.5,
        "gamma": 1.4,
        "gas_constant_J_kg_K": 287.058,
        "area_m2": 1.0,
        "length_m": 1.0,
        "moment_origin_m": [0.25, 0.0, 0.0],
    }


def steady_policy():
    return SteadyPolicy(
        100,
        (("rms[Rho]", -10.0),),
        tuple((name, 1e-6, 1e-4) for name in ("CL", "CD", "CMz")),
        0.1,
        100.0,
    )


def parse_surface(raw, mesh):
    """Complete lower-wall native PointID CSV with SI primitives and signed Cp."""
    if not isinstance(mesh, QuadMesh):
        raise ValueError("Validated channel mesh required")
    rows = _csv(
        raw, set(SURFACE_HEADERS), SURFACE_HEADERS, MAX_POINTS, "Channel surface"
    )
    result, seen = [], set()
    for row in rows:
        pid = _integer(row["PointID"], "Surface PointID", len(mesh.points) - 1)
        if pid in seen:
            raise ValueError("Duplicate channel surface PointID")
        seen.add(pid)
        item = {
            "PointID": pid,
            **{k: _finite(v, k) for k, v in row.items() if k != "PointID"},
        }
        if (
            any(item[k] <= 0 for k in ("Density", "Pressure", "Temperature", "Energy"))
            or item["Mach"] < 0
        ):
            raise ValueError("Invalid channel surface thermodynamics")
        for key, expected in zip(("x", "y"), mesh.points[pid]):
            if abs(item[key] - expected) > _printed_error(item[key]) + 4 * math.ulp(
                expected
            ):
                raise ValueError("Channel surface coordinate differs from mesh")
        pressure, cp = item["Pressure"], item["Pressure_Coefficient"]
        expected = (pressure - 101300.0) / 17727.5
        error = (
            (_printed_error(pressure) + 8 * math.ulp(pressure)) / 17727.5
            + _printed_error(cp)
            + 8 * math.ulp(expected)
        )
        if abs(cp - expected) > error:
            raise ValueError("Channel Cp disagrees with DIMENSIONAL pressure")
        result.append(item)
    if seen != set(mesh.wall_node_ids):
        raise ValueError("Channel surface does not cover complete lower wall")
    return tuple(result)


def fixed_apex(surface, controls):
    rows = [row for row in surface if row["PointID"] == controls["apex_point_id"]]
    if len(rows) != 1:
        raise ValueError("Exactly one registered apex point required")
    row = rows[0]
    if [row["x"], row["y"]] != controls["apex_xy_m"]:
        if any(
            abs(a - b) > _printed_error(a) + 4 * math.ulp(b)
            for a, b in zip((row["x"], row["y"]), controls["apex_xy_m"])
        ):
            raise ValueError("Registered apex coordinates differ")
    return {
        "name": "Cp_apex",
        "value": row["Pressure_Coefficient"],
        "unit": "1",
        "native_point_id": row["PointID"],
        "source_point_id": 128,
        "xy_m": controls["apex_xy_m"],
        "pressure_Pa": row["Pressure"],
        "qualification": (
            "Final native lower-wall nodal value after independent history "
            "assessment; not experimental validation."
        ),
    }


__all__ = [
    "QuadMesh",
    "channel_geometry",
    "derive_mesh",
    "fixed_apex",
    "parse_history",
    "parse_quad_mesh",
    "parse_surface",
    "reference_scales",
    "steady_policy",
]
