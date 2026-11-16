"""Bounded data readers for the exact SU2 8.6 Euler ONERA M6 release case.

Surface extraction is an identity/coordinate operation, not full mesh validation.
The independent hybrid verifier runs in a separate process before native CFD.
"""

import hashlib
import io
import math
import re
from collections import Counter

from aeroworkbench.domain.cfd_quality import SteadyPolicy

from .su2_data import _csv, _finite, _integer, _printed_error

MESH_NAME = "mesh_ONERAM6_inv_ffd.su2"
MESH_SHA256 = "059f0cb979e2426cc64f8bbc320129e16cd49fb291744499b0545bbd4f68bcf4"
CONFIG_SHA256 = "f0f81240d05730b51c36575991c864733ed2243e7a69008b07203ebe119d9f58"
SECTION_BYTES = 8017273
SECTION_SHA256 = "a5c4459ba7cee14c36060c3c2cb1260e8013ac40af20daa606c79d08348788e4"
TRAILER_SHA256 = "a8001187ccc156435d10f07aeab4cd24496b74c19c864d2f7189b6380efa5ed2"
MAX_BYTES = 16 * 1024 * 1024
MARKERS = ("FARFIELD", "SYMMETRY", "WING")
COUNTS = {"10": 104141, "13": 34201, "14": 1902}
SURFACE_HEADERS = (
    "PointID",
    "x",
    "y",
    "z",
    "Density",
    "Momentum_x",
    "Momentum_y",
    "Momentum_z",
    "Energy",
    "Pressure",
    "Temperature",
    "Mach",
    "Pressure_Coefficient",
    "Velocity_x",
    "Velocity_y",
    "Velocity_z",
)
HISTORY_REQUIRED = frozenset(
    (
        "Inner_Iter",
        "rms[Rho]",
        "rms[RhoU]",
        "rms[RhoV]",
        "rms[RhoW]",
        "rms[RhoE]",
        "RefForce",
        "CL",
        "CD",
        "CSF",
        "CMx",
        "CMy",
        "CMz",
        "CFx",
        "CFy",
        "CFz",
    )
)
HISTORY_HEADERS = HISTORY_REQUIRED | {"Time_Iter", "Outer_Iter", "CEff"}
REGRESSION_FIELDS = ("rms[Rho]", "rms[RhoE]", "CL", "CD")
REGRESSION_TARGETS = (-4.825509, -4.205271, 0.277086, 0.006619)


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def mesh_sections(raw):
    """Bind the opaque periodic/FFD suffix to the exact official source bytes."""
    if (
        not isinstance(raw, bytes)
        or len(raw) > MAX_BYTES
        or checksum(raw) != MESH_SHA256
    ):
        raise ValueError("Exact supplied ONERA M6 raw mesh required")
    section, trailer = raw[:SECTION_BYTES], raw[SECTION_BYTES:]
    if checksum(section) != SECTION_SHA256 or checksum(trailer) != TRAILER_SHA256:
        raise ValueError("Pinned mesh section/trailer mismatch")
    if trailer.lstrip().splitlines()[0].strip() != b"NPERIODIC= 1":
        raise ValueError("Unexpected supplied periodic/FFD suffix")
    return section, {
        "raw_sha256": MESH_SHA256,
        "raw_bytes": len(raw),
        "mesh_section_sha256": SECTION_SHA256,
        "mesh_section_bytes": len(section),
        "trailer_sha256": TRAILER_SHA256,
        "trailer_bytes": len(trailer),
        "native_input": "unchanged full raw source including periodic/FFD suffix",
        "independent_parser_input": "separately hashed mesh section only",
    }


def extract_wall_geometry(raw):
    """Cheap, source-pinned extraction without cell-face incidence/adjacency."""
    section, identity = mesh_sections(raw)
    stream = io.BytesIO(section)

    def take():
        while line := stream.readline():
            line = line.split(b"%", 1)[0].strip()
            if line:
                return line.decode("ascii")
        raise ValueError("Truncated supplied mesh section")

    def header(key):
        parts = take().split("=", 1)
        if len(parts) != 2 or parts[0].strip() != key:
            raise ValueError("Expected supplied mesh header " + key)
        return parts[1].strip()

    if header("NDIME") != "3" or header("NELEM") != "140244":
        raise ValueError("Supplied hybrid mesh dimension/count mismatch")
    kinds = Counter()
    for index in range(140244):
        tokens = take().split()
        kind = tokens[0]
        if (
            kind not in COUNTS
            or len(tokens) != {"10": 6, "13": 8, "14": 7}[kind]
            or _integer(tokens[-1], "cell ID") != index
        ):
            raise ValueError("Supplied hybrid mesh cell syntax mismatch")
        kinds[kind] += 1
    if dict(kinds) != COUNTS or header("NPOIN") != "38810":
        raise ValueError("Supplied hybrid mesh type/point counts mismatch")
    points = []
    for index in range(38810):
        tokens = take().split()
        if len(tokens) != 4 or _integer(tokens[-1], "point ID") != index:
            raise ValueError("Supplied mesh point syntax mismatch")
        points.append([_finite(t, "mesh coordinate") for t in tokens[:3]])
    if header("NMARK") != "3":
        raise ValueError("Supplied mesh marker count mismatch")
    triangles = []
    counts = {}
    for expected in MARKERS:
        name = header("MARKER_TAG")
        if name != expected:
            raise ValueError("Supplied raw marker identity/order mismatch")
        count = _integer(header("MARKER_ELEMS"), "boundary faces", 60000)
        counts[name] = count
        for _ in range(count):
            tokens = take().split()
            kind = tokens[0]
            if kind not in ("5", "9") or len(tokens) != {"5": 4, "9": 5}[kind]:
                raise ValueError("Supplied boundary face syntax mismatch")
            ids = [_integer(t, "boundary point", 38809) for t in tokens[1:]]
            if name == "WING":
                if kind != "5":
                    raise ValueError("Source WING requires original triangles")
                triangles.append(ids)
    if counts != {"FARFIELD": 4506, "SYMMETRY": 4145, "WING": 5640}:
        raise ValueError("Supplied boundary face counts mismatch")
    if stream.read().strip():
        raise ValueError("Unexpected bytes in selected mesh prefix")
    ids = sorted({i for face in triangles for i in face})
    return {
        "schema_version": 1,
        "representation": "surface_coordinates",
        "length_unit": "m",
        "frame": "cfd_aft_right_up",
        "marker": "WING",
        "source": "official SU2 v8.6.0 TestCases Euler ONERA M6",
        "source_mesh": identity,
        "point_ids": ids,
        "points": [points[i] for i in ids],
        "triangles": triangles,
        "connectivity": "original raw global point IDs; raw source winding",
        "validation": "identity and bounded surface extraction; full topology separate",
    }


def parse_history(raw):
    rows = _csv(raw, HISTORY_REQUIRED, HISTORY_HEADERS, 2000, "3D SU2 history")
    result = []
    for index, row in enumerate(rows):
        numeric = {
            k: _integer(v, k, 2000)
            if k in ("Time_Iter", "Outer_Iter", "Inner_Iter")
            else _finite(v, "history " + k)
            for k, v in row.items()
        }
        if numeric["Inner_Iter"] != index or any(
            numeric.get(k, 0) != 0 for k in ("Time_Iter", "Outer_Iter")
        ):
            raise ValueError("Expected steady contiguous history IDs from zero")
        if numeric["RefForce"] <= 0:
            raise ValueError("Positive native force reference required")
        result.append(numeric)
    return tuple(result)


def reference_scales():
    """STANDARD_AIR with FREESTREAM_VEL_EQ_ONE; source conditions unchanged."""
    p, t, gas, gamma, mach = 101325.0, 288.15, 287.058, 1.4, 0.8395
    rho = p / (gas * t)
    velocity = mach * math.sqrt(gamma * gas * t)
    pressure = rho * velocity**2
    return {
        "pressure_Pa": pressure,
        "temperature_K": t,
        "density_kg_m3": rho,
        "velocity_m_s": velocity,
        "momentum_kg_m2_s": rho * velocity,
        "energy_density_J_m3": pressure,
        "dynamic_pressure_Pa": pressure / 2,
        "dynamic_pressure_nondimensional": 0.5,
        "freestream_pressure_nondimensional": p / pressure,
        "freestream_pressure_Pa": p,
        "freestream_temperature_K": t,
        "mach": mach,
        "gamma": gamma,
        "gas_constant_J_kg_K": gas,
        "reference_length_m": 1.0,
        "moment_origin_m": [0.25, 0.0, 0.0],
        "frame": "cfd_aft_right_up",
        "angle_of_attack_deg": 3.06,
        "reference_area_input": "0: native automatic, pending actual history/log",
        "reference_area_formula": "Aref=RefForce/qND=2*RefForce (qND=.5)",
        "source_proof": {
            "commit": "7048fd35f56d4bf52e586429d6746a36a10255f8",
            "force_reference": "SU2_CFD/src/solvers/CEulerSolver.cpp:1452-1477",
            "automatic_area": "Common/src/geometry/CPhysicalGeometry.cpp:4368-4383",
            "area_algorithm": (
                "negative inward dual vertex normal z, clipped per vertex"
            ),
        },
    }


def parse_surface(raw, geometry):
    rows = _csv(raw, set(SURFACE_HEADERS), SURFACE_HEADERS, 38810, "3D SU2 surface")
    expected = dict(zip(geometry["point_ids"], geometry["points"]))
    seen, result = set(), []
    scales = reference_scales()
    q, p_inf = 0.5, scales["freestream_pressure_nondimensional"]
    for row in rows:
        node = _integer(row["PointID"], "surface PointID", 38809)
        if node in seen or node not in expected:
            raise ValueError("Duplicate or unrelated native WING PointID")
        seen.add(node)
        numeric = {
            k: _finite(v, "surface " + k) for k, v in row.items() if k != "PointID"
        }
        numeric["PointID"] = node
        for key, value in zip(("x", "y", "z"), expected[node]):
            if abs(numeric[key] - value) > _printed_error(numeric[key]) + 4 * math.ulp(
                value
            ):
                raise ValueError("Native WING coordinate differs from raw source")
        if any(
            numeric[k] <= 0 for k in ("Density", "Energy", "Pressure", "Temperature")
        ):
            raise ValueError("Positive surface thermodynamic primitives required")
        if numeric["Mach"] < 0:
            raise ValueError("Nonnegative Mach required")
        pressure, cp = numeric["Pressure"], numeric["Pressure_Coefficient"]
        expected_cp = (pressure - p_inf) / q
        bound = (
            _printed_error(pressure) / q
            + _printed_error(cp)
            + 32 * (math.ulp(pressure) / q + math.ulp(expected_cp))
        )
        if abs(cp - expected_cp) > bound:
            raise ValueError("Native Cp/pressure disagrees with supplied-case scales")
        result.append(numeric)
    if seen != set(expected):
        raise ValueError("Native surface does not cover complete supplied WING")
    return tuple(result)


def surface_to_si(rows):
    """Explicit scale conversion; input is native data validated by parse_surface."""
    s = reference_scales()
    result = []
    for row in rows:
        item = {
            "point_id": row["PointID"],
            "mach": row["Mach"],
            "cp": row["Pressure_Coefficient"],
        }
        for axis in "xyz":
            item[axis + "_m"] = row[axis]
            item["velocity_" + axis + "_m_s"] = (
                row["Velocity_" + axis] * s["velocity_m_s"]
            )
            item["momentum_" + axis + "_kg_m2_s"] = (
                row["Momentum_" + axis] * s["momentum_kg_m2_s"]
            )
        item.update(
            {
                "pressure_Pa": row["Pressure"] * s["pressure_Pa"],
                "temperature_K": row["Temperature"] * s["temperature_K"],
                "density_kg_m3": row["Density"] * s["density_kg_m3"],
                "total_energy_density_J_m3": row["Energy"] * s["energy_density_J_m3"],
            }
        )
        if any(not math.isfinite(v) for v in item.values()):
            raise ValueError("Surface SI conversion overflow")
        result.append(item)
    return tuple(result)


def actual_scales(history, screen):
    """Confirm native automatic area from independent printed and history fields."""
    values = re.findall(rb"Reference area = ([+0-9.eE-]+) m\^2\.", screen)
    if len(values) != 1:
        raise ValueError("Unique native automatic reference area print required")
    token = values[0].decode("ascii")
    printed = _finite(token, "native printed reference area")
    reference = 2 * history[-1]["RefForce"]
    mantissa, _, exponent = token.lower().partition("e")
    quantum = 10 ** (int(exponent or "0") - len(mantissa.partition(".")[2]))
    if printed <= 0 or abs(reference - printed) > quantum / 2 + 1e-8:
        raise ValueError("Native RefForce and printed reference area disagree")
    if any(abs(2 * row["RefForce"] - reference) > 1e-8 for row in history):
        raise ValueError("Native reference area changed during static case")
    return {
        **reference_scales(),
        "reference_area_m2": reference,
        "native_printed_reference_area_m2": printed,
        "native_area_print_quantum_m2": quantum,
        "native_RefForce": history[-1]["RefForce"],
        "load_basis": "q_inf_SI*Aref; half-wing, no implicit doubling",
        "CMy_convention": "positive +Y pitch/nose-up; q_inf*Aref*REF_LENGTH",
    }


def evaluate_regression(values, *, returncode):
    if len(values) != 4 or not all(math.isfinite(v) for v in values):
        raise ValueError("Four finite printed regression values required")
    errors = [abs(a - b) for a, b in zip(values, REGRESSION_TARGETS)]
    passed = type(returncode) is int and returncode == 0 and max(errors) <= 1e-5
    return {
        "kind": "official_serial_release_regression",
        "status": "PASS" if passed else "FAIL",
        "iteration": 10,
        "iteration_count": 11,
        "fields": list(REGRESSION_FIELDS),
        "expected": list(REGRESSION_TARGETS),
        "observed": list(values),
        "absolute_errors": errors,
        "absolute_tolerance_inclusive": 1e-5,
        "source": "SU2 7048fd35 TestCases/serial_regression.py:125-132",
        "convergence_claim": False,
        "physical_validation": "not_validated",
    }


def steady_policy():
    return SteadyPolicy(
        100,
        (("rms[Rho]", -12.0),),
        tuple((k, 1e-6, 1e-4) for k in ("CL", "CD", "CMy")),
        0.1,
        20.0,
    )
