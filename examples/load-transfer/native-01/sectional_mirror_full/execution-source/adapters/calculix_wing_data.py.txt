"""Bounded native wing U/RF parsing and separate transfer/solver error checks."""

import math
import re
from dataclasses import dataclass

from aeroworkbench.domain.load_transfer import conservation, to_solver
from aeroworkbench.domain.structures import resultants

from .calculix_beam_data import _real, _tokens
from .calculix_wing_input import verify_wing_mesh

REACTION_LIMIT = 1e-4
CLAMP_LIMIT_M = 1e-12
SMALL_DISPLACEMENT_RATIO = 1e-3
HEADERS = {
    "u": "displacements(vx,vy,vz)forsetnallandtime",
    "rf": "forces(fx,fy,fz)forsetfixedandtime",
}


@dataclass(frozen=True)
class WingOutput:
    displacements: dict
    printed_external_RF: dict


def parse_wing_dat(raw, mesh):
    verify_wing_mesh(mesh)
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 4 * 1024 * 1024:
        raise ValueError("Bounded complete native wing DAT required")
    tables = {}
    current = None
    prologue = []
    for line in raw.decode("ascii").splitlines():
        if not line.strip():
            continue
        compact = "".join(line.lower().split())
        if compact in ("step1", "increment1") and not tables:
            expected = "step1" if not prologue else "increment1"
            if compact != expected or len(prologue) >= 2:
                raise ValueError("Unexpected static step/increment")
            prologue.append(compact)
            continue
        matched = False
        for name, prefix in HEADERS.items():
            if compact.startswith(prefix):
                if name in tables or _real(compact[len(prefix) :]) != 1:
                    raise ValueError("Duplicate table or nonfinal static time")
                tables[name] = {}
                current = name
                matched = True
                break
        if matched:
            continue
        if current is None:
            raise ValueError("Unknown native output before requested header")
        values = _tokens(line)
        if len(values) != 4 or not re.fullmatch(r"[1-9]\d*", values[0]):
            raise ValueError("Native nodeID plus3finite components required")
        node = int(values[0])
        if node in tables[current]:
            raise ValueError("Duplicate native node output")
        tables[current][node] = tuple(_real(v) for v in values[1:])
    if set(tables) != {"u", "rf"} or (prologue and prologue != ["step1", "increment1"]):
        raise ValueError("Complete final U/RF static tables required")
    if set(tables["u"]) != set(range(1, len(mesh.nodes) + 1)) or set(
        tables["rf"]
    ) != set(mesh.fixed):
        raise ValueError("Native displacement/root-RF coverage differs")
    return WingOutput(tables["u"], tables["rf"])


def _negated(totals):
    return {
        "force_N": [-v for v in totals["force_N"]],
        "moment_N_m": [-v for v in totals["moment_N_m"]],
    }


def assess_wing_output(mesh, mapping, input_report, output):
    """RF is external force, not pure reaction where a fixed node has CLOAD."""
    verify_wing_mesh(mesh)
    if not isinstance(output, WingOutput) or input_report["status"] != "PASS":
        raise ValueError(
            "Parsed output and independently verified actual input required"
        )
    if set(output.displacements) != set(range(1, len(mesh.nodes) + 1)) or set(
        output.printed_external_RF
    ) != set(mesh.fixed):
        raise ValueError("Complete native field coverage required")
    nodes = input_report["decoded_nodes_solver_m"]
    applied = {
        row["node"]: tuple(row["force_N"])
        for row in input_report["decoded_nodal_loads_solver_N"]
    }
    origin = tuple(mapping["origin_m"])

    def totals(forces):
        return resultants(
            tuple((to_solver(nodes[n - 1]), to_solver(f)) for n, f in forces.items()),
            origin_m=origin,
        )

    raw = totals(output.printed_external_RF)
    root_applied = {n: applied.get(n, (0, 0, 0)) for n in mesh.fixed}
    root_applied_totals = totals(root_applied)
    corrected = {
        n: tuple(a - b for a, b in zip(output.printed_external_RF[n], root_applied[n]))
        for n in mesh.fixed
    }
    support = totals(corrected)
    source_check = conservation(
        _negated(mapping["source_totals"]), support, REACTION_LIMIT
    )
    solver_check = conservation(
        _negated(input_report["decoded_load_totals_FRD"]), support, REACTION_LIMIT
    )
    clamp = max(abs(v) for n in mesh.fixed for v in output.displacements[n])
    max_displacement = max(
        math.sqrt(sum(v * v for v in u)) for u in output.displacements.values()
    )
    work = math.fsum(
        sum(a * b for a, b in zip(force, output.displacements[n]))
        for n, force in applied.items()
    )
    small_ratio = max_displacement / mesh.geometry.semispan_m
    checks = [
        {
            "name": "analytic_to_receiver_force_and_moment",
            "status": mapping["mapping_checks"]["status"],
        },
        {
            "name": "actual_serialized_load_force_and_moment",
            "status": input_report["serialization_checks"]["status"],
        },
        {
            "name": "corrected_support_vs_actual_solver_loads",
            "status": solver_check["status"],
        },
        {
            "name": "corrected_support_vs_analytic_source",
            "status": source_check["status"],
        },
        {"name": "full_native_U_and_RF_coverage", "status": "PASS"},
        {
            "name": "zero_clamp_displacement",
            "status": "PASS" if clamp <= CLAMP_LIMIT_M else "FAIL",
        },
        {
            "name": "nonzero_positive_linear_load_work",
            "status": "PASS" if work > 0 and max_displacement > 0 else "FAIL",
        },
        {
            "name": "small_displacement_reference_scope",
            "status": "PASS" if small_ratio <= SMALL_DISPLACEMENT_RATIO else "FAIL",
        },
    ]
    return {
        "status": "PASS" if all(row["status"] == "PASS" for row in checks) else "FAIL",
        "checks": checks,
        "frame": "aircraft_frd",
        "moment_origin_m": list(origin),
        "mapping_error": mapping["mapping_checks"],
        "input_serialization_error": input_report["serialization_checks"],
        "native_solver_equilibrium": solver_check,
        "support_vs_analytic_source": source_check,
        "raw_printed_RF_FRD": raw,
        "applied_CLOAD_on_FIXED_FRD": root_applied_totals,
        "physical_support_reaction_FRD": support,
        "reaction_rule": "RFprinted = reaction + CLOAD + DLOAD. No DLOAD here; "
        "support = RFprinted - decoded root CLOAD.",
        "maximum_clamp_displacement_m": clamp,
        "clamp_limit_m": CLAMP_LIMIT_M,
        "maximum_nodal_displacement_m": max_displacement,
        "displacement_over_semispan": small_ratio,
        "small_displacement_ratio_limit": SMALL_DISPLACEMENT_RATIO,
        "external_linear_load_work_J": work,
        "displacement_or_stress_accuracy": "NOT_ASSESSED; "
        "full C3D8 can be too stiff in bending",
        "coupling": "one_way_static",
        "physical_validation": "not_validated",
    }
