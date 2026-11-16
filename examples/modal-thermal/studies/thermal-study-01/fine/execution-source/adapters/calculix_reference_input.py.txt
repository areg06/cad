"""Bounded, separately verified modal and C3D8 steady-thermal input profiles."""

import math
from dataclasses import dataclass

from aeroworkbench.domain.jobs import canonical
from aeroworkbench.domain.structural_benchmarks import (
    ThermalMaterial,
    steady_conduction,
)
from aeroworkbench.domain.validation import fields, integer

from .calculix_beam_data import _real
from .calculix_beam_input import _numeric, _sets, generate_deck, verify_deck
from .calculix_beam_mesh import GAUSS_SIGNS, mesh_from_dict, verify_mesh

MODES = 6
MODAL_STEP = (
    "*STEP,NLGEOM=NO\n*FREQUENCY,SOLVER=SPOOLES\n6\n"
    "*NODE PRINT,NSET=NALL,GLOBAL=YES\nU\n*END STEP\n"
)


def _input_real(token):
    if len(token) > 20:
        raise ValueError("Native F20.0 real token exceeds20 characters")
    return _real(token)


def modal_deck(beam, material, mesh):
    """Reuse the independently checked solid/material/clamp, with no static load."""
    normal = generate_deck(beam, material, mesh, -1)
    prefix = normal.split(b"*STEP,NLGEOM=NO\n", 1)[0]
    return prefix + MODAL_STEP.encode("ascii")


def verify_modal_deck(raw, beam, material, mesh):
    if not isinstance(raw, bytes) or len(raw) > 2 * 1024 * 1024:
        raise ValueError("Bounded modal input required")
    if raw.count(b"*STEP,") != 1 or not raw.endswith(MODAL_STEP.encode("ascii")):
        raise ValueError("Exactly six unfiltered unloaded modes and DAT U required")
    prefix = raw[: -len(MODAL_STEP)]
    # Independently parse actual coordinates/material/supports with the existing
    # static input verifier. Only its known static step is supplied separately.
    tail = generate_deck(beam, material, mesh, -1).split(b"*STEP,NLGEOM=NO\n", 1)[1]
    report = verify_deck(prefix + b"*STEP,NLGEOM=NO\n" + tail, beam, material, mesh, -1)
    return {
        "status": "PASS",
        "solid_material_support_verification": report,
        "requested_modes": MODES,
        "density_required": True,
        "rigid_body_constraint_rank": 6,
        "frequency_range_filter": "NONE; negative/near-zero modes must remain visible",
        "loads": "NONE; no prestress or preceding static step",
        "native_execution": "UNRUN",
    }


@dataclass(frozen=True)
class LinearRodMesh:
    divisions: tuple
    nodes: tuple
    elements: tuple
    fixed: tuple
    tip: tuple

    def to_dict(self):
        return {
            "schema_version": 1,
            "element_type": "C3D8",
            "length_unit": "m",
            "frame": "structural_xyz",
            "divisions_xyz": list(self.divisions),
            "nodes_m": [list(p) for p in self.nodes],
            "elements": [list(c) for c in self.elements],
            "cold_nodes": list(self.fixed),
            "hot_nodes": list(self.tip),
        }

    def bytes(self):
        return (canonical(self.to_dict()) + "\n").encode()

    def gauss_point(self, element, ip):
        integer(element, "thermal element", 1, len(self.elements))
        integer(ip, "thermal integration point", 1, 8)
        points = [self.nodes[n - 1] for n in self.elements[element - 1]]
        return tuple(
            (min(p[j] for p in points) + max(p[j] for p in points)) / 2
            + GAUSS_SIGNS[ip - 1][j]
            * 0.577350269189626
            * (max(p[j] for p in points) - min(p[j] for p in points))
            / 2
            for j in range(3)
        )


def linear_mesh(rod, divisions):
    if tuple(divisions) not in ((4, 1, 1), (8, 2, 2), (16, 4, 4)):
        raise ValueError("Registered C3D8 thermal mesh family required")
    nx, ny, nz = divisions
    nodes = tuple(
        (
            rod.length_m * i / nx,
            -rod.width_m / 2 + rod.width_m * j / ny,
            -rod.height_m / 2 + rod.height_m * k / nz,
        )
        for i in range(nx + 1)
        for j in range(ny + 1)
        for k in range(nz + 1)
    )

    def node(i, j, k):
        return 1 + (i * (ny + 1) + j) * (nz + 1) + k

    elements = tuple(
        tuple(
            node(i + a, j + b, k + c)
            for a, b, c in (
                (0, 0, 0),
                (1, 0, 0),
                (1, 1, 0),
                (0, 1, 0),
                (0, 0, 1),
                (1, 0, 1),
                (1, 1, 1),
                (0, 1, 1),
            )
        )
        for i in range(nx)
        for j in range(ny)
        for k in range(nz)
    )
    mesh = LinearRodMesh(
        tuple(divisions),
        nodes,
        elements,
        tuple(n for n, p in enumerate(nodes, 1) if p[0] == 0),
        tuple(n for n, p in enumerate(nodes, 1) if p[0] == rod.length_m),
    )
    verify_linear_mesh(mesh, rod)
    return mesh


def verify_linear_mesh(mesh, rod):
    if not isinstance(mesh, LinearRodMesh) or mesh.divisions not in (
        (4, 1, 1),
        (8, 2, 2),
        (16, 4, 4),
    ):
        raise ValueError("Typed supported thermal mesh required")
    nx, ny, nz = mesh.divisions
    if (
        len(mesh.nodes) != (nx + 1) * (ny + 1) * (nz + 1)
        or len(mesh.elements) != nx * ny * nz
    ):
        raise ValueError("Complete thermal lattice required")
    lookup = {}
    for n, p in enumerate(mesh.nodes, 1):
        if len(p) != 3 or any(not math.isfinite(v) for v in p):
            raise ValueError("Finite thermal coordinates required")
        cell = tuple(
            round(v)
            for v in (
                p[0] / rod.length_m * nx,
                (p[1] / rod.width_m + 0.5) * ny,
                (p[2] / rod.height_m + 0.5) * nz,
            )
        )
        expected = (
            cell[0] * rod.length_m / nx,
            (cell[1] / ny - 0.5) * rod.width_m,
            (cell[2] / nz - 0.5) * rod.height_m,
        )
        if (
            cell in lookup
            or any(not 0 <= a <= b for a, b in zip(cell, (nx, ny, nz)))
            or any(abs(a - b) > 1e-12 for a, b in zip(p, expected))
        ):
            raise ValueError("Unique complete affine thermal lattice required")
        lookup[cell] = n
    seen = set()
    for c in mesh.elements:
        if len(c) != 8 or len(set(c)) != 8:
            raise ValueError("Eight distinct thermal corners required")
        for n in c:
            integer(n, "thermal connectivity", 1, len(mesh.nodes))
        p = [mesh.nodes[n - 1] for n in c]
        lower = tuple(min(q[j] for q in p) for j in range(3))
        cell = (
            round(lower[0] / rod.length_m * nx),
            round((lower[1] / rod.width_m + 0.5) * ny),
            round((lower[2] / rod.height_m + 0.5) * nz),
        )
        expected = tuple(
            lookup.get((cell[0] + a, cell[1] + b, cell[2] + d))
            for a, b, d in (
                (0, 0, 0),
                (1, 0, 0),
                (1, 1, 0),
                (0, 1, 0),
                (0, 0, 1),
                (1, 0, 1),
                (1, 1, 1),
                (0, 1, 1),
            )
        )
        if cell in seen or c != expected or None in expected:
            raise ValueError("Complete positively oriented C3D8 coverage required")
        seen.add(cell)
    if mesh.fixed != tuple(
        n for n, p in enumerate(mesh.nodes, 1) if p[0] == 0
    ) or mesh.tip != tuple(
        n for n, p in enumerate(mesh.nodes, 1) if p[0] == rod.length_m
    ):
        raise ValueError("All-and-only prescribed-temperature groups required")
    return {
        "status": "PASS",
        "nodes": len(mesh.nodes),
        "elements": len(mesh.elements),
        "integration_points_per_element": 8,
        "boundary_nodes": [len(mesh.fixed), len(mesh.tip)],
    }


def read_mesh(feature, raw, beam):
    if feature == "modal":
        mesh = mesh_from_dict(raw, beam)
        verify_mesh(mesh, beam)
        return mesh
    fields(
        raw,
        (
            "schema_version",
            "element_type",
            "length_unit",
            "frame",
            "divisions_xyz",
            "nodes_m",
            "elements",
            "cold_nodes",
            "hot_nodes",
        ),
        "thermal mesh",
    )
    if (
        raw["schema_version"],
        raw["element_type"],
        raw["length_unit"],
        raw["frame"],
    ) != (1, "C3D8", "m", "structural_xyz"):
        raise ValueError("Explicit C3D8/SI thermal mesh required")
    mesh = LinearRodMesh(
        tuple(raw["divisions_xyz"]),
        tuple(tuple(p) for p in raw["nodes_m"]),
        tuple(tuple(c) for c in raw["elements"]),
        tuple(raw["cold_nodes"]),
        tuple(raw["hot_nodes"]),
    )
    verify_linear_mesh(mesh, beam)
    return mesh


def thermal_deck(rod, material, mesh, cold_K, hot_K):
    steady_conduction(rod, material, cold_K, hot_K)
    verify_linear_mesh(mesh, rod)
    lines = [
        "** SI steady constant-k verification; no elastic/appearance properties",
        "*NODE",
    ]
    lines += [
        ",".join((str(n), *(_numeric(v) for v in p)))
        for n, p in enumerate(mesh.nodes, 1)
    ]
    lines += ["*ELEMENT,TYPE=C3D8,ELSET=EALL"]
    lines += [",".join(str(v) for v in (n, *c)) for n, c in enumerate(mesh.elements, 1)]
    lines += _sets("NALL", tuple(range(1, len(mesh.nodes) + 1)))
    lines += _sets("COLD", mesh.fixed) + _sets("HOT", mesh.tip)
    lines += [
        "*MATERIAL,NAME=THERMAL_CONSTANT",
        "*CONDUCTIVITY",
        _numeric(material.conductivity_W_m_K),
        "*SOLID SECTION,ELSET=EALL,MATERIAL=THERMAL_CONSTANT",
        "*INITIAL CONDITIONS,TYPE=TEMPERATURE",
        "NALL," + _numeric(cold_K),
        "*BOUNDARY",
        "COLD,11,11," + _numeric(cold_K),
        "HOT,11,11," + _numeric(hot_K),
        "*STEP,NLGEOM=NO",
        "*HEAT TRANSFER,STEADY STATE,SOLVER=SPOOLES,DIRECT",
        "1,1",
        "*NODE PRINT,NSET=NALL,TOTALS=NO",
        "NT,RFL",
        "*EL PRINT,ELSET=EALL,GLOBAL=YES",
        "HFL,COORD",
        "*END STEP",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def verify_thermal_deck(raw, rod, material, mesh, cold_K, hot_K):
    """Independent restricted grammar/field reader, rather than a writer hash."""
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 1024 * 1024:
        raise ValueError("Bounded thermal input bytes required")
    if not isinstance(material, ThermalMaterial):
        raise ValueError("Explicit thermal material required")
    report = verify_linear_mesh(mesh, rod)
    steady_conduction(rod, material, cold_K, hot_K)
    blocks = []
    for line in raw.decode("ascii").splitlines():
        if not line.strip() or line.startswith("**"):
            continue
        if len(line) > 132:
            raise ValueError("Thermal deck line bound exceeded")
        if line.startswith("*"):
            blocks.append((line.strip().upper(), []))
        else:
            if not blocks:
                raise ValueError("Thermal data before header")
            blocks[-1][1].append([t.strip() for t in line.split(",")])
    heads = [h for h, _ in blocks]
    expected = [
        "*NODE",
        "*ELEMENT,TYPE=C3D8,ELSET=EALL",
        "*NSET,NSET=NALL",
        "*NSET,NSET=COLD",
        "*NSET,NSET=HOT",
        "*MATERIAL,NAME=THERMAL_CONSTANT",
        "*CONDUCTIVITY",
        "*SOLID SECTION,ELSET=EALL,MATERIAL=THERMAL_CONSTANT",
        "*INITIAL CONDITIONS,TYPE=TEMPERATURE",
        "*BOUNDARY",
        "*STEP,NLGEOM=NO",
        "*HEAT TRANSFER,STEADY STATE,SOLVER=SPOOLES,DIRECT",
        "*NODE PRINT,NSET=NALL,TOTALS=NO",
        "*EL PRINT,ELSET=EALL,GLOBAL=YES",
        "*END STEP",
    ]
    if heads != expected:
        raise ValueError("Only registered steady-conduction grammar supported")
    rows = [r for _, r in blocks]
    if len(rows[0]) != len(mesh.nodes) or len(rows[1]) != len(mesh.elements):
        raise ValueError("Thermal deck coverage differs")
    for n, (row, point) in enumerate(zip(rows[0], mesh.nodes), 1):
        if (
            len(row) != 4
            or row[0] != str(n)
            or any(abs(_input_real(a) - b) > 1e-12 for a, b in zip(row[1:], point))
        ):
            raise ValueError("Thermal coordinates differ")
    for n, (row, cell) in enumerate(zip(rows[1], mesh.elements), 1):
        if [int(v) for v in row] != [n, *cell]:
            raise ValueError("Thermal connectivity differs")
    for index, group in (
        (2, tuple(range(1, len(mesh.nodes) + 1))),
        (3, mesh.fixed),
        (4, mesh.tip),
    ):
        if (
            any(len(row) > 16 for row in rows[index])
            or tuple(int(v) for row in rows[index] for v in row) != group
        ):
            raise ValueError("Thermal boundary group differs")
    if rows[5] or rows[7] or rows[10] or rows[14]:
        raise ValueError("Unexpected thermal keyword data")
    if (
        len(rows[6]) != 1
        or len(rows[6][0]) != 1
        or _input_real(rows[6][0][0]) != material.conductivity_W_m_K
    ):
        raise ValueError("Thermal conductivity differs")
    if rows[8] != [["NALL", _numeric(cold_K)]] or rows[9] != [
        ["COLD", "11", "11", _numeric(cold_K)],
        ["HOT", "11", "11", _numeric(hot_K)],
    ]:
        raise ValueError("Prescribed end temperatures/DOF11 differ")
    if rows[11:14] != [[["1", "1"]], [["NT", "RFL"]], [["HFL", "COORD"]]]:
        raise ValueError("Steady step or requested output differs")
    return {
        **report,
        "input": "PASS",
        "temperature_unit": "K",
        "input_temperature_DOF": 11,
        "lateral_boundary": "natural insulated; no applied heat sources",
        "elasticity_density_heat_capacity": "NOT_USED_STEADY_THERMAL",
        "native_execution": "UNRUN",
    }
