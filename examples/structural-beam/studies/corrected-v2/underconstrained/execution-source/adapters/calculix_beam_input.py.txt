"""Narrow SI CalculiX 2.23 beam deck writer and independent field verifier.

The documented input grammar/source proofs are retained under
benchmarks/structural-beam/proofs. This module performs no native execution.
Only the selected affine C3D20R, full-clamp, linear-static profile is supported.
"""

import math
import re

from aeroworkbench.adapters.calculix_beam_mesh import (
    MAX_ELEMENTS,
    MAX_NODES,
    BeamMesh,
    verify_mesh,
)
from aeroworkbench.domain.structures import (
    IsotropicMaterial,
    RectangularBeam,
    euler_bernoulli,
    resultants,
    rigid_body_rank,
)
from aeroworkbench.domain.validation import integer

MAX_DECK_BYTES = 2 * 1024 * 1024
MATERIAL_ID = "verification_isotropic"
INPUT_REAL_RELATIVE_TOLERANCE = 5.1e-13
GEOMETRY_ABSOLUTE_TOLERANCE_M = 1e-12
_INTEGER = re.compile(r"[1-9][0-9]{0,9}\Z")
_REAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[EeDd][+-]?[0-9]+)?\Z")
_GRAMMAR = (
    ("NODE", {}),
    ("ELEMENT", {"TYPE": "C3D20R", "ELSET": "EALL"}),
    ("NSET", {"NSET": "NALL"}),
    ("NSET", {"NSET": "FIXED"}),
    ("NSET", {"NSET": "TIP"}),
    ("MATERIAL", {"NAME": MATERIAL_ID.upper()}),
    ("ELASTIC", {}),
    ("DENSITY", {}),
    ("SOLID SECTION", {"ELSET": "EALL", "MATERIAL": MATERIAL_ID.upper()}),
    ("BOUNDARY", {}),
    ("STEP", {"NLGEOM": "NO"}),
    ("STATIC", {"SOLVER": "SPOOLES"}),
    ("CLOAD", {}),
    ("NODE PRINT", {"NSET": "NALL", "GLOBAL": "YES"}),
    ("NODE PRINT", {"NSET": "FIXED", "GLOBAL": "YES"}),
    ("EL PRINT", {"ELSET": "EALL", "GLOBAL": "YES"}),
    ("END STEP", {}),
)
_ROW_LIMITS = (
    MAX_NODES,
    2 * MAX_ELEMENTS,
    MAX_NODES,
    MAX_NODES,
    MAX_NODES,
    0,
    1,
    1,
    0,
    1,
    0,
    0,
    MAX_NODES,
    1,
    1,
    1,
    0,
)


def _inputs(beam, material, mesh, force, support_dofs):
    if not isinstance(beam, RectangularBeam) or not isinstance(
        material, IsotropicMaterial
    ):
        raise ValueError("Typed beam and sourced isotropic material required")
    if not isinstance(mesh, BeamMesh):
        raise ValueError("Typed affine beam mesh required")
    # Round-trip validation also checks explicit source, units and no allowable.
    IsotropicMaterial.from_dict(material.to_dict())
    euler_bernoulli(beam, material, force)
    report = verify_mesh(mesh, beam)
    for node in (*mesh.fixed, *mesh.tip, *(n for n, _ in mesh.tip_weights)):
        integer(node, "boundary/load node ID", 1, len(mesh.nodes))
    if not isinstance(support_dofs, (tuple, list)):
        raise ValueError("Explicit full-clamp displacement DOFs required")
    for dof in support_dofs:
        integer(dof, "clamp displacement DOF", 1, 3)
    if tuple(sorted(support_dofs)) != (1, 2, 3):
        raise ValueError("Under-constrained or duplicate clamp DOFs refused")
    rank = rigid_body_rank(
        [(mesh.nodes[n - 1], dof) for n in mesh.fixed for dof in support_dofs],
        reference_length_m=beam.length_m,
    )
    if rank != 6:
        raise ValueError("Full clamp must constrain all six rigid-body modes")
    if any(not math.isfinite(force * w) or force * w == 0 for _, w in mesh.tip_weights):
        raise ValueError("Consistent tip loads must be finite and representable")
    return report, rank


def _numeric(value):
    # nodes.f/cloads.f/elastics.f read only textpart(...)(1:20), F20.0.
    # A longer exponent can be silently truncated, changing its physical value.
    text = format(value, ".13E")
    return text if len(text) <= 20 else format(value, ".12E")


def _sets(name, nodes):
    return [f"*NSET,NSET={name}"] + [
        ",".join(str(n) for n in nodes[i : i + 16]) for i in range(0, len(nodes), 16)
    ]


def generate_deck(beam, material, mesh, force_z_N, *, support_dofs=(1, 2, 3)):
    """Return checked ASCII bytes; incomplete supports/material never launch."""
    _inputs(beam, material, mesh, force_z_N, support_dofs)
    lines = [
        "** AeroWorkbench CalculiX 2.23 mathematical beam verification",
        "** SI units: m, kg, s, N, Pa; no strength allowable.",
        "*NODE",
    ]
    lines.extend(
        ",".join((str(i), *(_numeric(v) for v in point)))
        for i, point in enumerate(mesh.nodes, 1)
    )
    lines.append("*ELEMENT,TYPE=C3D20R,ELSET=EALL")
    for identifier, cell in enumerate(mesh.elements, 1):
        lines.append(",".join(str(n) for n in (identifier, *cell[:15])) + ",")
        lines.append(",".join(str(n) for n in cell[15:]))
    lines += _sets("NALL", tuple(range(1, len(mesh.nodes) + 1)))
    lines += _sets("FIXED", mesh.fixed)
    lines += _sets("TIP", mesh.tip)
    lines += [
        f"*MATERIAL,NAME={MATERIAL_ID}",
        "*ELASTIC",
        f"{_numeric(material.youngs_modulus_Pa)},{_numeric(material.poisson_ratio)}",
        "*DENSITY",
        _numeric(material.density_kg_m3),
        f"*SOLID SECTION,ELSET=EALL,MATERIAL={MATERIAL_ID}",
        "*BOUNDARY",
        "FIXED,1,3,0",
        "*STEP,NLGEOM=NO",
        "*STATIC,SOLVER=SPOOLES",
        "*CLOAD",
    ]
    lines.extend(f"{node},3,{_numeric(force_z_N * w)}" for node, w in mesh.tip_weights)
    lines += [
        "*NODE PRINT,NSET=NALL,GLOBAL=YES",
        "U",
        "*NODE PRINT,NSET=FIXED,GLOBAL=YES",
        "RF",
        "*EL PRINT,ELSET=EALL,GLOBAL=YES",
        "S,COORD",
        "*END STEP",
    ]
    raw = ("\n".join(lines) + "\n").encode("ascii")
    verify_deck(raw, beam, material, mesh, force_z_N)
    return raw


def _tokens(line, *, trailing=False):
    values = [v.strip() for v in line.split(",")]
    if trailing and values[-1] == "":
        values.pop()
    if not values or any(not v for v in values) or len(values) > 16:
        raise ValueError("At most16 nonempty fields per data line required")
    return values


def _blocks(raw):
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_DECK_BYTES:
        raise ValueError("Bounded ASCII input-deck bytes required")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("ASCII input deck required") from exc
    if not text.endswith("\n") or any(c < 32 and c != 10 or c == 127 for c in raw):
        raise ValueError("Complete LF-terminated input deck required")
    blocks = []
    for line in text.splitlines():
        if len(line) > 132:
            raise ValueError("Bounded printable input-deck lines required")
        line = line.strip()
        if not line or line.startswith("**"):
            continue
        if line.startswith("*"):
            entries = _tokens(line[1:])
            parameters = {}
            for entry in entries[1:]:
                if entry.count("=") != 1:
                    raise ValueError("Explicit supported keyword parameter required")
                key, value = (v.strip().upper() for v in entry.split("="))
                if not key or not value or key in parameters:
                    raise ValueError("Duplicate or empty keyword parameter")
                parameters[key] = value
            header = (entries[0].upper(), parameters)
            if len(blocks) >= len(_GRAMMAR) or header != _GRAMMAR[len(blocks)]:
                raise ValueError(
                    "Only the registered single static beam step is supported"
                )
            blocks.append((*header, []))
        else:
            if not blocks:
                raise ValueError("Data before the first keyword refused")
            if len(blocks[-1][2]) >= _ROW_LIMITS[len(blocks) - 1]:
                raise ValueError("Input-deck block row bound exceeded")
            blocks[-1][2].append(line)
    if [(name, params) for name, params, _ in blocks] != list(_GRAMMAR):
        raise ValueError("Only the registered single static beam step is supported")
    return [rows for _, _, rows in blocks]


def _identifier(token, upper):
    if not _INTEGER.fullmatch(token):
        raise ValueError("Positive decimal integer ID required")
    value = int(token)
    integer(value, "input-deck ID", 1, upper)
    return value


def _real(token):
    if len(token) > 20:
        raise ValueError("Native real input tokens must fit20 characters")
    if not _REAL.fullmatch(token):
        raise ValueError("Finite explicit real number required")
    value = float(token.upper().replace("D", "E"))
    if not math.isfinite(value):
        raise ValueError("Finite input-deck number required")
    return value


def _same_real(actual, expected):
    return math.isclose(
        actual, expected, rel_tol=INPUT_REAL_RELATIVE_TOLERANCE, abs_tol=0
    )


def _one(rows, count):
    if len(rows) != 1:
        raise ValueError("One supported data record required")
    values = _tokens(rows[0])
    if len(values) != count:
        raise ValueError("Unexpected input-deck data field count")
    return values


def verify_deck(raw, beam, material, mesh, force_z_N):
    """Inspect actual fields and resultants; never compare regenerated bytes.

    PASS refers only to this input verification. Native execution and output
    acceptance are outside this module and remain explicitly UNRUN here.
    """
    _inputs(beam, material, mesh, force_z_N, (1, 2, 3))
    rows = _blocks(raw)
    nodes = {}
    real_tokens = []
    for line in rows[0]:
        values = _tokens(line)
        if len(values) != 4:
            raise ValueError("Node record requires ID and three coordinates")
        node = _identifier(values[0], len(mesh.nodes))
        if node in nodes:
            raise ValueError("Duplicate node ID")
        nodes[node] = tuple(_real(v) for v in values[1:])
        real_tokens.extend(values[1:])
    if set(nodes) != set(range(1, len(mesh.nodes) + 1)):
        raise ValueError("Missing source node")
    actual_nodes = tuple(nodes[i] for i in range(1, len(mesh.nodes) + 1))
    coordinate_error = max(
        abs(a - b)
        for point, source in zip(actual_nodes, mesh.nodes)
        for a, b in zip(point, source)
    )
    if coordinate_error > GEOMETRY_ABSOLUTE_TOLERANCE_M:
        raise ValueError("Deck coordinates differ from the supplied SI mesh")

    cells = {}
    if len(rows[1]) != 2 * len(mesh.elements):
        raise ValueError("C3D20R requires two data lines per element")
    for first, second in zip(rows[1][::2], rows[1][1::2]):
        a, b = _tokens(first, trailing=True), _tokens(second)
        if len(a) != 16 or len(b) != 5 or not first.endswith(","):
            raise ValueError("C3D20R requires16 first-line and5 continuation fields")
        element = _identifier(a[0], len(mesh.elements))
        if element in cells:
            raise ValueError("Duplicate element ID")
        cells[element] = tuple(_identifier(v, len(mesh.nodes)) for v in a[1:] + b)
    if set(cells) != set(range(1, len(mesh.elements) + 1)):
        raise ValueError("Missing source element")
    actual_cells = tuple(cells[i] for i in range(1, len(mesh.elements) + 1))
    if actual_cells != mesh.elements:
        raise ValueError("Deck connectivity differs from the supplied mesh")

    groups, max_entries = {}, 0
    for name, records, expected in zip(
        ("NALL", "FIXED", "TIP"),
        rows[2:5],
        (tuple(range(1, len(mesh.nodes) + 1)), mesh.fixed, mesh.tip),
    ):
        group = []
        for line in records:
            values = _tokens(line)
            max_entries = max(max_entries, len(values))
            group.extend(_identifier(v, len(mesh.nodes)) for v in values)
        if len(set(group)) != len(group) or set(group) != set(expected):
            raise ValueError("Deck boundary group has missing/duplicate/foreign nodes")
        groups[name] = tuple(sorted(group))
    for index in (5, 8, 10, 11, 16):
        if rows[index]:
            raise ValueError("Unexpected data below a model/step keyword")
    elastic_tokens, density_tokens = _one(rows[6], 2), _one(rows[7], 1)
    real_tokens.extend(elastic_tokens + density_tokens)
    elastic = tuple(_real(v) for v in elastic_tokens)
    density = _real(density_tokens[0])
    expected_material = (
        material.youngs_modulus_Pa,
        material.poisson_ratio,
        material.density_kg_m3,
    )
    if not all(
        _same_real(a, b) for a, b in zip((*elastic, density), expected_material)
    ):
        raise ValueError("Deck material values differ from the explicit SI material")
    boundary = _one(rows[9], 4)
    real_tokens.append(boundary[3])
    if (
        boundary[0].upper() != "FIXED"
        or tuple(_identifier(v, 3) for v in boundary[1:3]) != (1, 3)
        or _real(boundary[3]) != 0
    ):
        raise ValueError("Every FIXED translation1..3 must be zero")
    rank = rigid_body_rank(
        [(nodes[node], dof) for node in groups["FIXED"] for dof in range(1, 4)],
        reference_length_m=beam.length_m,
    )
    if rank != 6:
        raise ValueError("Deck supports leave a rigid-body mode")
    loads = {}
    for line in rows[12]:
        node, dof, value = _one([line], 3)
        node = _identifier(node, len(mesh.nodes))
        if _identifier(dof, 3) != 3 or node in loads:
            raise ValueError("Only one global Z load per tip node is supported")
        loads[node] = _real(value)
        real_tokens.append(value)
    expected_loads = {node: force_z_N * weight for node, weight in mesh.tip_weights}
    if set(loads) != set(expected_loads) or not all(
        _same_real(loads[node], value) for node, value in expected_loads.items()
    ):
        raise ValueError("Actual CLOAD differs from the consistent tip traction")
    applied = resultants([(nodes[n], (0, 0, value)) for n, value in loads.items()])
    for actual, expected in (
        (applied["force_N"], (0, 0, force_z_N)),
        (applied["moment_N_m"], (0, -force_z_N * beam.length_m, 0)),
    ):
        if any(abs(a - b) > 1e-12 for a, b in zip(actual, expected)):
            raise ValueError("Actual applied force/moment resultants differ")
    for index, fields in ((13, ("U",)), (14, ("RF",)), (15, ("S", "COORD"))):
        if tuple(v.upper() for v in _one(rows[index], len(fields))) != fields:
            raise ValueError("Required global U/RF/S/COORD output request differs")
    return {
        "status": "PASS",
        "classification": "Independently parsed CalculiX2.23 beam input fields",
        "native_execution": "UNRUN",
        "physical_validation": "not_validated",
        "nodes": len(nodes),
        "elements": len(cells),
        "groups": {name: len(ids) for name, ids in groups.items()},
        "material_values_SI": {
            "youngs_modulus_Pa": elastic[0],
            "poisson_ratio": elastic[1],
            "density_kg_m3": density,
        },
        "input_rounding": {
            "format": (
                "Scientific 14 significant digits within 20 columns; "
                "13 for long exponents"
            ),
            "maximum_real_token_characters": max(map(len, real_tokens)),
            "maximum_coordinate_abs_error_m": coordinate_error,
            "coordinate_comparison_abs_tolerance_m": GEOMETRY_ABSOLUTE_TOLERANCE_M,
            "maximum_material_relative_error": max(
                abs(a - b) / abs(b) if b else 0
                for a, b in zip((*elastic, density), expected_material)
            ),
            "material_load_relative_tolerance": INPUT_REAL_RELATIVE_TOLERANCE,
            "maximum_nodal_load_abs_error_N": max(
                abs(loads[n] - expected_loads[n]) for n in loads
            ),
            "force_resultant_abs_error_N": max(
                abs(a - b) for a, b in zip(applied["force_N"], (0, 0, force_z_N))
            ),
            "moment_resultant_abs_error_N_m": max(
                abs(a - b)
                for a, b in zip(
                    applied["moment_N_m"], (0, -force_z_N * beam.length_m, 0)
                )
            ),
            "resultant_abs_tolerance": 1e-12,
        },
        "rigid_body_rank": rank,
        "support_dofs": [1, 2, 3],
        "load_records": len(loads),
        "applied_force_N": applied["force_N"],
        "applied_moment_N_m": applied["moment_N_m"],
        "element_line_field_counts": [16, 5],
        "maximum_NSET_line_entries": max_entries,
        "single_linear_static_step": True,
        "linear_solver": "SPOOLES",
        "scope": "Known SI affine C3D20R beam; input verification only",
    }
