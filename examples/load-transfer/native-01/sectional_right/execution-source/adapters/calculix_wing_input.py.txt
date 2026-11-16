"""Separate C3D8 wing-reference mesh/deck profile; no CAD or solver imports."""

import math
from dataclasses import dataclass

from aeroworkbench.domain.jobs import canonical, digest
from aeroworkbench.domain.load_transfer import (
    MAP_LIMIT,
    ReceiverGrid,
    WingGeometry,
    conservation,
    to_solver,
)
from aeroworkbench.domain.structures import (
    IsotropicMaterial,
    resultants,
    rigid_body_rank,
)
from aeroworkbench.domain.validation import array, fields, integer

from .calculix_beam_input import _identifier, _numeric, _real, _sets, _tokens

CORNERS = (
    (0, 0, 0),
    (1, 0, 0),
    (1, 1, 0),
    (0, 1, 0),
    (0, 0, 1),
    (1, 0, 1),
    (1, 1, 1),
    (0, 1, 1),
)
GRAMMAR = (
    ("NODE", {}),
    ("ELEMENT", {"TYPE": "C3D8", "ELSET": "EALL"}),
    ("NSET", {"NSET": "NALL"}),
    ("NSET", {"NSET": "FIXED"}),
    ("MATERIAL", {"NAME": "WING"}),
    ("ELASTIC", {}),
    ("DENSITY", {}),
    ("SOLID SECTION", {"ELSET": "EALL", "MATERIAL": "WING"}),
    ("BOUNDARY", {}),
    ("STEP", {"NLGEOM": "NO"}),
    ("STATIC", {"SOLVER": "SPOOLES"}),
    ("CLOAD", {}),
    ("NODE PRINT", {"NSET": "NALL", "GLOBAL": "YES"}),
    ("NODE PRINT", {"NSET": "FIXED", "GLOBAL": "YES"}),
    ("END STEP", {}),
)


@dataclass(frozen=True)
class WingMesh:
    geometry: WingGeometry
    divisions: tuple
    nodes: tuple  # Solver XYZ: span, chord, up; all coordinates in metres.
    elements: tuple
    fixed: tuple
    receiver: ReceiverGrid

    def to_dict(self):
        return {
            "schema_version": 1,
            "element_type": "C3D8",
            "frame": "structural_xyz",
            "length_unit": "m",
            "geometry": self.geometry.to_dict(),
            "divisions_span_chord_thickness": list(self.divisions),
            "nodes_m": [list(p) for p in self.nodes],
            "elements": [list(row) for row in self.elements],
            "fixed_nodes": list(self.fixed),
            "top_receiver": self.receiver.to_dict(),
        }

    def bytes(self):
        return (canonical(self.to_dict()) + "\n").encode()


def _divisions(values, geometry):
    if not isinstance(values, tuple) or len(values) != 3:
        raise ValueError("Three structured wing divisions required")
    for value in values:
        integer(value, "wing mesh divisions", 2, 40)
    if math.prod(values) > 2000 or (geometry.side == "full" and values[0] % 2):
        raise ValueError("Bounded mesh with exact full-wing central clamp required")


def generate_wing_mesh(geometry, divisions=(10, 4, 2)):
    if not isinstance(geometry, WingGeometry):
        raise ValueError("Typed supported wing geometry required")
    _divisions(divisions, geometry)
    ns, nc, nz = divisions
    spans = tuple(
        geometry.y_min + (geometry.semispan_m - geometry.y_min) * i / ns
        for i in range(ns + 1)
    )
    chords = tuple(geometry.chord_m * j / nc for j in range(nc + 1))
    heights = tuple(
        -geometry.thickness_m / 2 + geometry.thickness_m * k / nz for k in range(nz + 1)
    )
    nodes = tuple((y, x, z) for y in spans for x in chords for z in heights)

    def node(i, j, k):
        return 1 + (i * (nc + 1) + j) * (nz + 1) + k

    elements = tuple(
        tuple(node(i + a, j + b, k + c) for a, b, c in CORNERS)
        for i in range(ns)
        for j in range(nc)
        for k in range(nz)
    )
    receiver = ReceiverGrid(
        geometry,
        chords,
        spans,
        tuple(tuple(node(i, j, nz) for i in range(ns + 1)) for j in range(nc + 1)),
    )
    mesh = WingMesh(
        geometry,
        divisions,
        nodes,
        elements,
        tuple(n for n, p in enumerate(nodes, 1) if abs(p[0]) < 1e-14),
        receiver,
    )
    verify_wing_mesh(mesh)
    return mesh


def verify_wing_mesh(mesh):
    if not isinstance(mesh, WingMesh) or not isinstance(mesh.geometry, WingGeometry):
        raise ValueError("Typed prismatic C3D8 wing mesh required")
    g = mesh.geometry
    _divisions(mesh.divisions, g)
    ns, nc, nz = mesh.divisions
    if (
        len(mesh.nodes) != (ns + 1) * (nc + 1) * (nz + 1)
        or len(mesh.elements) != ns * nc * nz
    ):
        raise ValueError("Complete structured wing mesh required")
    logical = {}
    index = {}
    for n, p in enumerate(mesh.nodes, 1):
        if len(p) != 3 or any(
            not isinstance(v, (int, float))
            or isinstance(v, bool)
            or not math.isfinite(v)
            for v in p
        ):
            raise ValueError("Finite explicit SI mesh coordinates required")
        scaled = (
            (p[0] - g.y_min) / (g.semispan_m - g.y_min) * ns,
            p[1] / g.chord_m * nc,
            (p[2] + g.thickness_m / 2) / g.thickness_m * nz,
        )
        cell = tuple(round(v) for v in scaled)
        if (
            any(
                not 0 <= v <= bound or abs(v - s) > 1e-9
                for v, s, bound in zip(cell, scaled, (ns, nc, nz))
            )
            or cell in logical
        ):
            raise ValueError("Wing nodes must form one shared affine lattice")
        logical[cell] = n
        index[n] = cell
    origins = set()
    for row in mesh.elements:
        if len(row) != 8 or any(type(n) is not int or n not in index for n in row):
            raise ValueError("Eight valid shared corner nodes required per C3D8")
        a = index[row[0]]
        if a in origins or any(not 0 <= v < bound for v, bound in zip(a, (ns, nc, nz))):
            raise ValueError("Duplicate or invalid cell origin")
        expected = tuple(
            logical[tuple(x + y for x, y in zip(a, offset))] for offset in CORNERS
        )
        if row != expected:
            raise ValueError("C3D8 ordering/positive Jacobian or sharing differs")
        origins.add(a)
    fixed = {n for n, p in enumerate(mesh.nodes, 1) if abs(p[0]) < 1e-14}
    if not fixed or len(set(mesh.fixed)) != len(mesh.fixed) or set(mesh.fixed) != fixed:
        raise ValueError("All-and-only central/root clamp nodes required")
    rank = rigid_body_rank(
        [(mesh.nodes[n - 1], d) for n in mesh.fixed for d in (1, 2, 3)],
        reference_length_m=g.semispan_m,
    )
    if rank != 6 or mesh.receiver.geometry.stamp != g.stamp:
        raise ValueError("Matched interface and full rigid constraint rank required")
    top = {
        n for n, p in enumerate(mesh.nodes, 1) if abs(p[2] - g.thickness_m / 2) < 1e-14
    }
    if set(mesh.receiver.positions) != top:
        raise ValueError("All-and-only top structural nodes required")
    for n, p in mesh.receiver.positions.items():
        if any(abs(a - b) > 1e-12 for a, b in zip(to_solver(p), mesh.nodes[n - 1])):
            raise ValueError(
                "Receiver position/identity/frame differs from structural mesh"
            )
    return {
        "status": "PASS",
        "nodes": len(mesh.nodes),
        "elements": len(mesh.elements),
        "top_nodes": len(top),
        "fixed_nodes": len(fixed),
        "constraint_rank": rank,
        "nominal_jacobian_m3": (g.semispan_m - g.y_min)
        * g.chord_m
        * g.thickness_m
        / (8 * ns * nc * nz),
        "element_formulation": "C3D8 full2x2x2; equilibrium only, "
        "bending stiffness accuracy unverified",
    }


def read_wing_mesh(raw):
    fields(
        raw,
        (
            "schema_version",
            "element_type",
            "frame",
            "length_unit",
            "geometry",
            "divisions_span_chord_thickness",
            "nodes_m",
            "elements",
            "fixed_nodes",
            "top_receiver",
        ),
        "wing mesh",
    )
    integer(raw["schema_version"], "wing mesh schema", 1, 1)
    if (
        raw["element_type"] != "C3D8"
        or raw["frame"] != "structural_xyz"
        or raw["length_unit"] != "m"
    ):
        raise ValueError("Supported SI C3D8 structural mesh required")
    if (
        not isinstance(raw["nodes_m"], list)
        or len(raw["nodes_m"]) > 10000
        or not isinstance(raw["elements"], list)
        or len(raw["elements"]) > 2000
    ):
        raise ValueError("Wing mesh inventory exceeds bound")
    mesh = WingMesh(
        WingGeometry.from_dict(raw["geometry"]),
        tuple(array(raw["divisions_span_chord_thickness"], "mesh divisions")),
        tuple(tuple(array(p, "mesh node")) for p in raw["nodes_m"]),
        tuple(tuple(array(row, "mesh element")) for row in raw["elements"]),
        tuple(array(raw["fixed_nodes"], "mesh clamp")),
        ReceiverGrid.from_dict(raw["top_receiver"]),
    )
    verify_wing_mesh(mesh)
    return mesh


def _blocks(raw):
    if (
        not isinstance(raw, bytes)
        or not 1 <= len(raw) <= 2 * 1024 * 1024
        or not raw.endswith(b"\n")
    ):
        raise ValueError("Bounded complete ASCII wing input required")
    if any(c < 32 and c != 10 or c == 127 for c in raw):
        raise ValueError("Printable LF input required")
    blocks = []
    for line in raw.decode("ascii").splitlines():
        if len(line) > 132:
            raise ValueError("Native input line exceeds132columns")
        line = line.strip()
        if not line or line.startswith("**"):
            continue
        if line.startswith("*"):
            tokens = _tokens(line[1:])
            params = {}
            for token in tokens[1:]:
                if token.count("=") != 1:
                    raise ValueError("Explicit supported keyword parameters required")
                key, value = token.upper().split("=")
                if key in params or not value:
                    raise ValueError("Duplicate or empty keyword parameter")
                params[key] = value
            if (
                len(blocks) >= len(GRAMMAR)
                or (tokens[0].upper(), params) != GRAMMAR[len(blocks)]
            ):
                raise ValueError(
                    "Only the registered global static wing profile is supported"
                )
            blocks.append([])
        else:
            if not blocks or len(blocks[-1]) >= 30000:
                raise ValueError("Invalid or excessive native input records")
            blocks[-1].append(line)
    if len(blocks) != len(GRAMMAR):
        raise ValueError("Missing native wing input block")
    return blocks


def _loads(mesh, mapping):
    verify_wing_mesh(mesh)
    if (
        mapping["geometry_stamp"] != list(mesh.geometry.stamp)
        or mapping["receiver_sha256"] != digest(mesh.receiver.to_dict())
        or mapping["frame"] != "aircraft_frd"
    ):
        raise ValueError(
            "Mapped loads belong to unmatched structural geometry/interface"
        )
    expected = {}
    for row in mapping["nodal_loads"]:
        n = row["node"]
        if (
            n in expected
            or n not in mesh.receiver.positions
            or tuple(row["position_m"]) != mesh.receiver.positions[n]
        ):
            raise ValueError("Mapped node identity/position differs")
        force = to_solver(row["force_N"])
        expected[n] = force
    if set(expected) != set(mesh.receiver.positions):
        raise ValueError("Incomplete receiver nodal loads")
    return expected


def wing_deck(mesh, material, mapping):
    if not isinstance(material, IsotropicMaterial):
        raise ValueError("Explicit sourced isotropic material required")
    loads = _loads(mesh, mapping)
    lines = [
        "** One-way analytic aero-to-structural wing reference; physically unvalidated",
        "** SI m,N,Pa; solverXYZ=(FRDy,FRDx,-FRDz); full C3D8, no aeroelasticity",
        "*NODE",
    ]
    lines.extend(
        ",".join((str(n), *(_numeric(v) for v in p)))
        for n, p in enumerate(mesh.nodes, 1)
    )
    lines.append("*ELEMENT,TYPE=C3D8,ELSET=EALL")
    lines.extend(
        ",".join(str(v) for v in (n, *row)) for n, row in enumerate(mesh.elements, 1)
    )
    lines += _sets("NALL", tuple(range(1, len(mesh.nodes) + 1))) + _sets(
        "FIXED", mesh.fixed
    )
    lines += [
        "*MATERIAL,NAME=WING",
        "*ELASTIC",
        f"{_numeric(material.youngs_modulus_Pa)},{_numeric(material.poisson_ratio)}",
        "*DENSITY",
        _numeric(material.density_kg_m3),
        "*SOLID SECTION,ELSET=EALL,MATERIAL=WING",
        "*BOUNDARY",
        "FIXED,1,3,0",
        "*STEP,NLGEOM=NO",
        "*STATIC,SOLVER=SPOOLES",
        "*CLOAD",
    ]
    lines.extend(
        f"{n},{d},{_numeric(v)}"
        for n, force in sorted(loads.items())
        for d, v in enumerate(force, 1)
        if v != 0
    )
    lines += [
        "*NODE PRINT,NSET=NALL,GLOBAL=YES",
        "U",
        "*NODE PRINT,NSET=FIXED,GLOBAL=YES",
        "RF",
        "*END STEP",
    ]
    raw = ("\n".join(lines) + "\n").encode("ascii")
    verify_wing_deck(raw, mesh, material, mapping)
    return raw


def verify_wing_deck(raw, mesh, material, mapping):
    """Parse actual coordinates/connectivity/load fields, not regenerated bytes."""
    expected_loads = _loads(mesh, mapping)
    rows = _blocks(raw)
    nodes = {}
    tokens_used = []
    for line in rows[0]:
        t = _tokens(line)
        if len(t) != 4:
            raise ValueError("NodeID plus3globalSIcoordinates required")
        n = _identifier(t[0], len(mesh.nodes))
        if n in nodes:
            raise ValueError("Duplicate native node")
        nodes[n] = tuple(_real(v) for v in t[1:])
        tokens_used += t[1:]
    if set(nodes) != set(range(1, len(mesh.nodes) + 1)):
        raise ValueError("Incomplete native nodes")
    coordinate_error = max(
        abs(a - b) for n, p in nodes.items() for a, b in zip(p, mesh.nodes[n - 1])
    )
    if coordinate_error > 1e-12:
        raise ValueError("Serialized wing coordinates differ")
    cells = {}
    for line in rows[1]:
        t = _tokens(line)
        if len(t) != 9:
            raise ValueError("C3D8 needsID+8nodeIDs")
        n = _identifier(t[0], len(mesh.elements))
        if n in cells:
            raise ValueError("Duplicate native element")
        cells[n] = tuple(_identifier(v, len(mesh.nodes)) for v in t[1:])
    if cells != {n: row for n, row in enumerate(mesh.elements, 1)}:
        raise ValueError("Serialized connectivity differs")
    for index, expected in ((2, set(nodes)), (3, set(mesh.fixed))):
        actual = [
            _identifier(v, len(mesh.nodes))
            for line in rows[index]
            for v in _tokens(line)
        ]
        if len(actual) != len(set(actual)) or set(actual) != expected:
            raise ValueError("Native ALL/FIXEDgroup differs")
    for index in (4, 7, 9, 10, 14):
        if rows[index]:
            raise ValueError("Unexpected data under model/step keyword")

    def one(index, count):
        if len(rows[index]) != 1 or len(_tokens(rows[index][0])) != count:
            raise ValueError("Unexpected keyword data record")
        return _tokens(rows[index][0])

    elastic = one(5, 2)
    density = one(6, 1)
    tokens_used += elastic + density
    expected_material = (
        material.youngs_modulus_Pa,
        material.poisson_ratio,
        material.density_kg_m3,
    )
    if any(
        not math.isclose(_real(a), b, rel_tol=1e-12, abs_tol=1e-15)
        for a, b in zip(elastic + density, expected_material)
    ):
        raise ValueError("Native SI material differs from sourced properties")
    if one(8, 4) != ["FIXED", "1", "3", "0"]:
        raise ValueError("Complete zero translational clamp required")
    if one(12, 1) != ["U"] or one(13, 1) != ["RF"]:
        raise ValueError("Global U/RF output required")
    actual = {}
    for line in rows[11]:
        t = _tokens(line)
        if len(t) != 3:
            raise ValueError("CLOAD node, translationalDOF and N required")
        n, d = _identifier(t[0], len(mesh.nodes)), _identifier(t[1], 3)
        if (n, d) in actual:
            raise ValueError("Duplicate concentrated load")
        actual[n, d] = _real(t[2])
        tokens_used.append(t[2])
    expected = {
        (n, d): v
        for n, force in expected_loads.items()
        for d, v in enumerate(force, 1)
        if v != 0
    }
    if set(actual) != set(expected) or any(
        not math.isclose(actual[k], v, rel_tol=1e-12, abs_tol=1e-15)
        for k, v in expected.items()
    ):
        raise ValueError("Serialized CLOAD differs from transferred nodal forces")
    loads = {
        n: tuple(actual.get((n, d), 0.0) for d in (1, 2, 3)) for n in expected_loads
    }
    origin = tuple(mapping["origin_m"])
    decoded = resultants(
        tuple((to_solver(nodes[n]), to_solver(f)) for n, f in loads.items()),
        origin_m=origin,
    )
    check = conservation(mapping["mapped_totals"], decoded, MAP_LIMIT)
    if check["status"] != "PASS":
        raise ValueError("Serialized force/moment conservation failed")
    return {
        "status": "PASS",
        "native_execution": "UNRUN",
        "profile": "global single-step C3D8, one-way static",
        "mesh_validation": verify_wing_mesh(mesh),
        "maximum_coordinate_error_m": coordinate_error,
        "maximum_real_token_characters": max(map(len, tokens_used)),
        "maximum_nodal_load_rounding_N": max(
            (abs(actual[k] - v) for k, v in expected.items()), default=0
        ),
        "decoded_nodes_solver_m": [list(nodes[n]) for n in sorted(nodes)],
        "decoded_nodal_loads_solver_N": [
            {"node": n, "force_N": list(f)} for n, f in sorted(loads.items())
        ],
        "decoded_load_totals_FRD": decoded,
        "serialization_checks": check,
        "fixed_loaded_nodes": sorted(
            set(mesh.fixed) & {n for n, f in loads.items() if any(f)}
        ),
        "reaction_rule": "support = printed RF on FIXED minus decoded CLOAD on FIXED; "
        "do not omit root loads",
    }
