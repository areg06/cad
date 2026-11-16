"""Bounded affine C3D20R mesh pipeline; no CAD or native solver imports.

Connectivity follows CalculiX2.23 shape20h.f; Gauss IDs follow gauss.f,
whose lexicographic order differs from the corner connectivity order.
"""

import math
from dataclasses import dataclass

from aeroworkbench.domain.jobs import canonical
from aeroworkbench.domain.structures import STRUCTURAL_FRAME, RectangularBeam
from aeroworkbench.domain.validation import fields, integer, number

NATURAL_NODES = (
    (-1, -1, -1),
    (1, -1, -1),
    (1, 1, -1),
    (-1, 1, -1),
    (-1, -1, 1),
    (1, -1, 1),
    (1, 1, 1),
    (-1, 1, 1),
    (0, -1, -1),
    (1, 0, -1),
    (0, 1, -1),
    (-1, 0, -1),
    (0, -1, 1),
    (1, 0, 1),
    (0, 1, 1),
    (-1, 0, 1),
    (-1, -1, 0),
    (1, -1, 0),
    (1, 1, 0),
    (-1, 1, 0),
)
GAUSS_SIGNS = (
    (-1, -1, -1),
    (1, -1, -1),
    (-1, 1, -1),
    (1, 1, -1),
    (-1, -1, 1),
    (1, -1, 1),
    (-1, 1, 1),
    (1, 1, 1),
)
TIP_CORNERS = (1, 2, 6, 5)  # Local1-based nodes2,3,7,6.
TIP_MIDSIDES = (9, 18, 13, 17)  # Local1-based nodes10,19,14,18.
MAX_NODES = 4000
MAX_ELEMENTS = 640


def _divisions(values):
    if not isinstance(values, (tuple, list)) or len(values) != 3:
        raise ValueError("Three explicit mesh divisions required")
    for n, upper in zip(values, (40, 4, 4)):
        integer(n, "mesh divisions", 1, upper)
    return tuple(values)


def _tip_weights(elements, nodes, length):
    faces = [
        cell
        for cell in elements
        if all(nodes[cell[i] - 1][0] == length for i in TIP_CORNERS)
    ]
    if not faces:
        raise ValueError("Missing tip quadratic faces")
    weights = {}
    for cell in faces:
        for indices, value in ((TIP_CORNERS, -1 / 12), (TIP_MIDSIDES, 1 / 3)):
            for i in indices:
                weights[cell[i]] = weights.get(cell[i], 0.0) + value / len(faces)
    return tuple(sorted(weights.items()))


@dataclass(frozen=True)
class BeamMesh:
    divisions: tuple
    nodes: tuple
    elements: tuple
    fixed: tuple
    tip: tuple
    tip_weights: tuple

    def to_dict(self):
        return {
            "schema_version": 1,
            "element_type": "C3D20R",
            "length_unit": "m",
            "frame": STRUCTURAL_FRAME,
            "divisions": list(self.divisions),
            "nodes": [[i, *p] for i, p in enumerate(self.nodes, 1)],
            "elements": [[i, *cell] for i, cell in enumerate(self.elements, 1)],
            "groups": {"FIXED": list(self.fixed), "TIP": list(self.tip)},
            "tip_average_weights": [list(row) for row in self.tip_weights],
        }

    def bytes(self):
        return (canonical(self.to_dict()) + "\n").encode()

    def gauss_point(self, element_id, point_id):
        integer(element_id, "element ID", 1, len(self.elements))
        integer(point_id, "integration point ID", 1, 8)
        cell = self.elements[element_id - 1]
        low, high = self.nodes[cell[0] - 1], self.nodes[cell[6] - 1]
        g = 0.577350269189626  # Exact declared source decimal, gauss.f2.23.
        return tuple(
            (a + b) / 2 + sign * g * (b - a) / 2
            for a, b, sign in zip(low, high, GAUSS_SIGNS[point_id - 1])
        )


def generate_mesh(beam, divisions):
    if not isinstance(beam, RectangularBeam):
        raise ValueError("Typed rectangular beam required")
    nx, ny, nz = _divisions(divisions)
    nodes, lookup = [], {}
    for k in range(2 * nz + 1):
        for j in range(2 * ny + 1):
            for i in range(2 * nx + 1):
                if i % 2 + j % 2 + k % 2 > 1:
                    continue  # Serendipity corners/edges only; no face/body centers.
                nodes.append(
                    (
                        beam.length_m * i / (2 * nx),
                        beam.width_m * (j / (2 * ny) - 0.5),
                        beam.height_m * (k / (2 * nz) - 0.5),
                    )
                )
                lookup[i, j, k] = len(nodes)
    cells = tuple(
        tuple(
            lookup[2 * i + a + 1, 2 * j + b + 1, 2 * k + c + 1]
            for a, b, c in NATURAL_NODES
        )
        for k in range(nz)
        for j in range(ny)
        for i in range(nx)
    )
    fixed = tuple(i for i, p in enumerate(nodes, 1) if p[0] == 0)
    tip = tuple(i for i, p in enumerate(nodes, 1) if p[0] == beam.length_m)
    mesh = BeamMesh(
        (nx, ny, nz),
        tuple(nodes),
        cells,
        fixed,
        tip,
        _tip_weights(cells, nodes, beam.length_m),
    )
    verify_mesh(mesh, beam)
    return mesh


def verify_mesh(mesh, beam):
    """Verify actual coordinates/connectivity/groups, not count labels alone."""
    if not isinstance(mesh, BeamMesh) or not isinstance(beam, RectangularBeam):
        raise ValueError("Typed beam and mesh required")
    nx, ny, nz = _divisions(mesh.divisions)
    if not 1 <= len(mesh.nodes) <= MAX_NODES or len(mesh.elements) != nx * ny * nz:
        raise ValueError("Beam mesh node/cell bound or count invalid")
    if len(mesh.elements) > MAX_ELEMENTS:
        raise ValueError("Initial beam element budget exceeded")
    dimensions = (beam.length_m, beam.width_m, beam.height_m)
    origins = (0, -beam.width_m / 2, -beam.height_m / 2)
    delta = tuple(d / n for d, n in zip(dimensions, (nx, ny, nz)))
    lattice = {}
    for identifier, p in enumerate(mesh.nodes, 1):
        if not isinstance(p, tuple) or len(p) != 3:
            raise ValueError("Explicit three-dimensional node required")
        key = []
        for value, origin, spacing, n in zip(p, origins, delta, (nx, ny, nz)):
            number(value, "node coordinate m")
            index = round((value - origin) / (spacing / 2))
            if (
                not 0 <= index <= 2 * n
                or abs(value - (origin + index * spacing / 2)) > 1e-12
            ):
                raise ValueError("Node lies outside exact affine beam lattice")
            key.append(index)
        key = tuple(key)
        if sum(n % 2 for n in key) > 1 or key in lattice:
            raise ValueError("Duplicate or unsupported serendipity node")
        lattice[key] = identifier
    expected_nodes = (
        (nx + 1) * (ny + 1) * (nz + 1)
        + nx * (ny + 1) * (nz + 1)
        + (nx + 1) * ny * (nz + 1)
        + (nx + 1) * (ny + 1) * nz
    )
    if len(lattice) != expected_nodes:
        raise ValueError("Missing shared corner/edge node")
    visited, used = set(), set()
    for cell in mesh.elements:
        if not isinstance(cell, tuple) or len(cell) != 20 or len(set(cell)) != 20:
            raise ValueError("C3D20R requires20 distinct nodes")
        for node in cell:
            integer(node, "connectivity node", 1, len(mesh.nodes))
        p0 = mesh.nodes[cell[0] - 1]
        ijk = tuple(round((v - o) / s) for v, o, s in zip(p0, origins, delta))
        if any(not 0 <= i < n for i, n in zip(ijk, (nx, ny, nz))) or ijk in visited:
            raise ValueError("Repeated/out-of-domain cell")
        visited.add(ijk)
        for node, natural in zip(cell, NATURAL_NODES):
            key = tuple(2 * i + r + 1 for i, r in zip(ijk, natural))
            if lattice.get(key) != node:
                raise ValueError(
                    "Affine element corner/edge ordering or sharing differs"
                )
        used.update(cell)
    if len(visited) != nx * ny * nz or used != set(range(1, len(mesh.nodes) + 1)):
        raise ValueError("Incomplete disjoint cell coverage or unused node")
    fixed = tuple(i for i, p in enumerate(mesh.nodes, 1) if p[0] == 0)
    tip = tuple(i for i, p in enumerate(mesh.nodes, 1) if p[0] == beam.length_m)
    if mesh.fixed != fixed or mesh.tip != tip or set(fixed) & set(tip):
        raise ValueError("FIXED/TIP must contain all and only their boundary nodes")
    expected = _tip_weights(mesh.elements, mesh.nodes, beam.length_m)
    if mesh.tip_weights != expected or {i for i, _ in expected} != set(tip):
        raise ValueError("Consistent quadratic tip load/average weights differ")
    if not math.isclose(math.fsum(w for _, w in expected), 1, abs_tol=1e-14):
        raise ValueError("Tip weights do not integrate constant traction")
    return {
        "status": "PASS",
        "element_type": "C3D20R",
        "nodes": len(mesh.nodes),
        "elements": len(mesh.elements),
        "integration_points": 8 * len(mesh.elements),
        "fixed_nodes": len(fixed),
        "tip_nodes": len(tip),
        "positive_constant_Jacobian_m3": math.prod(delta) / 8,
        "coordinate_comparison_abs_tolerance_m": 1e-12,
        "Jacobian_qualification": "nominal affine map after all corner/edge checks",
        "volume_m3": math.prod(dimensions),
        "geometry": "complete nonoverlapping affine tensor cells",
        "scope": "known rectangular solid only; not arbitrary CAD meshing",
    }


def mesh_from_dict(raw, beam):
    fields(
        raw,
        (
            "schema_version",
            "element_type",
            "length_unit",
            "frame",
            "divisions",
            "nodes",
            "elements",
            "groups",
            "tip_average_weights",
        ),
        "beam mesh",
    )
    integer(raw["schema_version"], "beam mesh schema", 1, 1)
    if (
        raw["schema_version"],
        raw["element_type"],
        raw["length_unit"],
        raw["frame"],
    ) != (1, "C3D20R", "m", STRUCTURAL_FRAME):
        raise ValueError("Explicit supported mesh format/units/frame required")
    for name, limit in (("nodes", MAX_NODES), ("elements", MAX_ELEMENTS)):
        if not isinstance(raw[name], list) or not 1 <= len(raw[name]) <= limit:
            raise ValueError("Bounded mesh records required")
        if any(
            not isinstance(row, list)
            or not row
            or type(row[0]) is not int
            or row[0] != i
            for i, row in enumerate(raw[name], 1)
        ):
            raise ValueError("Contiguous explicit node/element IDs required")
    fields(raw["groups"], ("FIXED", "TIP"), "boundary groups")
    for group in raw["groups"].values():
        if not isinstance(group, list) or not 1 <= len(group) <= MAX_NODES:
            raise ValueError("Bounded explicit boundary node list required")
        for node in group:
            integer(node, "boundary node ID", 1, len(raw["nodes"]))
    weights = raw["tip_average_weights"]
    if not isinstance(weights, list) or not 1 <= len(weights) <= MAX_NODES:
        raise ValueError("Bounded tip weight list required")
    for row in weights:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("Explicit node/weight pair required")
        integer(row[0], "tip weight node ID", 1, len(raw["nodes"]))
        number(row[1], "dimensionless tip weight", -1, 1)
    mesh = BeamMesh(
        _divisions(raw["divisions"]),
        tuple(tuple(row[1:]) for row in raw["nodes"]),
        tuple(tuple(row[1:]) for row in raw["elements"]),
        tuple(raw["groups"]["FIXED"]),
        tuple(raw["groups"]["TIP"]),
        tuple(tuple(row) for row in raw["tip_average_weights"]),
    )
    verify_mesh(mesh, beam)
    return mesh
