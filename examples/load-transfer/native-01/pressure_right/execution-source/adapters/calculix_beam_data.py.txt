"""CalculiX2.23 DAT U/RF/S/COORD and independent cantilever checks."""

import bisect
import itertools
import math
import re
from dataclasses import dataclass

from aeroworkbench.domain.structures import (
    bending_stress_xx_Pa,
    euler_bernoulli,
    resultants,
)

from .calculix_beam_mesh import BeamMesh, verify_mesh

NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?")
HEADERS = {
    "u": ("displacements(vx,vy,vz)forsetnallandtime", 1, 3),
    "rf": ("forces(fx,fy,fz)forsetfixedandtime", 1, 3),
    "s": ("stresses(elem,integ.pnt.,sxx,syy,szz,sxy,sxz,syz)forseteallandtime", 2, 6),
    "coord": ("globalcoordinates(elem,integ.pnt.,x,y,z)forseteallandtime", 2, 3),
}


def _real(token):
    if not NUMBER.fullmatch(token):
        raise ValueError("Finite native scientific number required")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value) or abs(value) > 1e40:
        raise ValueError("Nonfinite or unbounded structural output")
    return value


def _tokens(line):
    # Fixed-width Fortran fields can abut when the next value is negative.
    found = list(NUMBER.finditer(line))
    end = 0
    for i, match in enumerate(found):
        gap = line[end : match.start()]
        if gap.strip() or (i and not gap and match.group()[0] not in "+-"):
            raise ValueError("Malformed native numeric field separation")
        end = match.end()
    if not found or line[end:].strip():
        raise ValueError("Unexpected native DAT row")
    return [match.group() for match in found]


@dataclass(frozen=True)
class BeamOutput:
    displacements: dict
    reactions: dict
    stresses: dict
    coordinates: dict


def parse_dat(raw, mesh):
    """Accept exactly the four requested final-time tables, with full coverage."""
    if (
        not isinstance(mesh, BeamMesh)
        or not isinstance(raw, bytes)
        or len(raw) > 8 * 1024 * 1024
    ):
        raise ValueError("Validated mesh and bounded native DAT bytes required")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("Native DAT must be ASCII") from exc
    tables, current, prologue = {}, None, []
    for line in text.splitlines():
        if not line.strip():
            continue
        compact = "".join(line.lower().split())
        if compact in ("step1", "increment1") and not tables:
            expected = "step1" if not prologue else "increment1"
            if len(prologue) >= 2 or compact != expected:
                raise ValueError("Duplicate or unexpected DAT step/increment header")
            prologue.append(compact)
            continue
        matched = False
        for name, (prefix, _, _) in HEADERS.items():
            if compact.startswith(prefix):
                if name in tables or _real(compact[len(prefix) :]) != 1.0:
                    raise ValueError("Duplicate DAT table or unexpected static time")
                tables[name], current, matched = {}, name, True
                break
        if matched:
            continue
        if current is None:
            raise ValueError("DAT data before a known requested header")
        values = _tokens(line)
        _, nids, nvalues = HEADERS[current]
        if len(values) != nids + nvalues:
            raise ValueError("Native DAT row column count differs")
        if any(not re.fullmatch(r"[1-9]\d*", t) for t in values[:nids]):
            raise ValueError(
                "Native node/element/IP identifiers must be positive integers"
            )
        identifiers = tuple(int(t) for t in values[:nids])
        key = identifiers[0] if nids == 1 else identifiers
        if key in tables[current]:
            raise ValueError("Duplicate native output identifier")
        tables[current][key] = tuple(_real(t) for t in values[nids:])
    if set(tables) != set(HEADERS):
        raise ValueError("Missing displacement/reaction/stress/coordinate table")
    if prologue and prologue != ["step1", "increment1"]:
        raise ValueError("Incomplete native DAT step/increment header")
    ips = {
        (element, point)
        for element in range(1, len(mesh.elements) + 1)
        for point in range(1, 9)
    }
    for name, expected in (
        ("u", set(range(1, len(mesh.nodes) + 1))),
        ("rf", set(mesh.fixed)),
        ("s", ips),
        ("coord", ips),
    ):
        if set(tables[name]) != expected:
            raise ValueError("Native DAT table coverage differs: " + name)
    for key, observed in tables["coord"].items():
        expected = mesh.gauss_point(*key)
        if any(
            abs(a - b) > max(1e-14, 5.1e-7 * max(abs(a), abs(b)))
            for a, b in zip(observed, expected)
        ):
            raise ValueError(
                "Native original Gauss coordinates differ from source mesh"
            )
    return BeamOutput(tables["u"], tables["rf"], tables["s"], tables["coord"])


def _bracket(values, target):
    i = bisect.bisect_left(values, target)
    if i < len(values) and values[i] == target:
        return ((values[i], 1.0),)
    if i == 0 or i == len(values):
        raise ValueError("Fixed stress probe would require extrapolation")
    low, high = values[i - 1], values[i]
    fraction = (target - low) / (high - low)
    return ((low, 1 - fraction), (high, fraction))


def fixed_stress_probe(mesh, output, point):
    """Trilinear interpolation of native Sxx on verified original Gauss grid."""
    samples = {
        mesh.gauss_point(*key): stress[0] for key, stress in output.stresses.items()
    }
    axes = [sorted({p[i] for p in samples}) for i in range(3)]
    if math.prod(len(a) for a in axes) != len(samples):
        raise ValueError("Complete affine tensor Gauss grid required")
    brackets = [_bracket(a, value) for a, value in zip(axes, point)]
    terms, weights = [], []
    for corners in itertools.product(*brackets):
        location = tuple(p for p, _ in corners)
        weight = math.prod(w for _, w in corners)
        if location not in samples or weight < 0:
            raise ValueError("Missing bracketing stress or invalid interpolation")
        terms.append(weight * samples[location])
        weights.append(weight)
    if not math.isclose(math.fsum(weights), 1, abs_tol=1e-14):
        raise ValueError("Stress probe weights do not sum to one")
    return {
        "coordinates_m": list(point),
        "Sxx_Pa": math.fsum(terms),
        "sample_count": len(terms),
        "method": "trilinear interpolation between original native Gauss samples",
        "extrapolation": False,
        "native_exact_sample": False,
    }


def assess_output(beam, material, mesh, output, force_z_N, *, fine=False):
    """Registered numerical screens; actual execution is a separate worker state."""
    if type(fine) is not bool or not isinstance(output, BeamOutput):
        raise ValueError("Explicit fine-level flag and parsed beam output required")
    verify_mesh(mesh, beam)
    reference = euler_bernoulli(beam, material, force_z_N)
    tip = math.fsum(w * output.displacements[n][2] for n, w in mesh.tip_weights)
    clamp = max(abs(v) for n in mesh.fixed for v in output.displacements[n])
    loads = [(mesh.nodes[n - 1], (0, 0, w * force_z_N)) for n, w in mesh.tip_weights]
    reactions = [(mesh.nodes[n - 1], output.reactions[n]) for n in mesh.fixed]
    applied = resultants(loads)
    support = resultants(reactions)
    residual = resultants(loads + reactions)
    force_scale, moment_scale = abs(force_z_N), abs(force_z_N) * beam.length_m
    f_components = [abs(v) / force_scale for v in residual["force_N"]]
    m_components = [abs(v) / moment_scale for v in residual["moment_N_m"]]
    f_norm, m_norm = math.hypot(*f_components), math.hypot(*m_components)
    error = abs(tip - reference["tip_displacement_z_m"]) / abs(
        reference["tip_displacement_z_m"]
    )
    region_errors, peaks = [], []
    for key, stress in output.stresses.items():
        x, _, z = mesh.gauss_point(*key)
        if (
            0.4 * beam.length_m <= x <= 0.6 * beam.length_m
            and abs(z) >= beam.height_m / 4
        ):
            exact = bending_stress_xx_Pa(beam, material, force_z_N, x, z)
            region_errors.append((stress[0] - exact) / abs(exact))
        sx, sy, sz, xy, xz, yz = stress
        vm = math.sqrt(
            0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
            + 3 * (xy**2 + xz**2 + yz**2)
        )
        peaks.append((vm, key))
    if not region_errors:
        raise ValueError("No native integration points in registered stress region")
    stress_rms = math.sqrt(math.fsum(v * v for v in region_errors) / len(region_errors))
    probes = []
    for point in (
        (0.5 * beam.length_m, 0, beam.height_m / 4),
        (0.5 * beam.length_m, 0, -beam.height_m / 4),
    ):
        probe = fixed_stress_probe(mesh, output, point)
        exact = bending_stress_xx_Pa(beam, material, force_z_N, point[0], point[2])
        probe.update(
            EB_Sxx_Pa=exact, relative_error=abs(probe["Sxx_Pa"] - exact) / abs(exact)
        )
        probes.append(probe)
    checks = [
        {
            "name": "clamped_translations",
            "status": "PASS" if clamp <= 1e-12 else "FAIL",
        },
        {
            "name": "tip_displacement_direction",
            "status": "PASS" if tip * force_z_N > 0 else "FAIL",
        },
        {
            "name": "force_equilibrium",
            "status": "PASS"
            if f_norm <= 1e-4 and max(f_components) <= 1e-4
            else "FAIL",
        },
        {
            "name": "moment_equilibrium",
            "status": "PASS"
            if m_norm <= 1e-4 and max(m_components) <= 1e-4
            else "FAIL",
        },
    ]
    if fine:
        checks += [
            {
                "name": "fine_tip_Euler_Bernoulli",
                "status": "PASS" if error <= 0.01 else "FAIL",
            },
            {
                "name": "fine_native_stress_region",
                "status": "PASS" if stress_rms <= 0.05 else "FAIL",
            },
            {
                "name": "fine_fixed_stress_probes",
                "status": "PASS"
                if all(p["relative_error"] <= 0.05 for p in probes)
                else "FAIL",
            },
        ]
    peak, key = max(peaks)
    return {
        "status": "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL",
        "checks": checks,
        "analytical": reference,
        "tip_area_average_displacement_z_m": tip,
        "tip_EB_relative_error": error,
        "maximum_clamped_displacement_m": clamp,
        "equilibrium": {
            "applied": applied,
            "support": support,
            "residual": residual,
            "force_normalized_components": f_components,
            "moment_normalized_components": m_components,
            "force_normalized_L2": f_norm,
            "moment_normalized_L2": m_norm,
            "relative_limit": 1e-4,
        },
        "stress": {
            "native_region_samples": len(region_errors),
            "native_region_relative_RMS_error": stress_rms,
            "fixed_physical_probes": probes,
            "peak_native_integration_point_von_Mises_Pa": peak,
            "peak_element_and_IP": list(key),
            "peak_original_coordinates_m": list(mesh.gauss_point(*key)),
            "peak_qualification": (
                "local mesh diagnostic; clamp/load edges can be singular; "
                "no converged physical peak or allowable"
            ),
            "all_six_components_parsed": True,
        },
        "fine_only_screens_applied": fine,
        "physical_validation": "not_validated",
    }
