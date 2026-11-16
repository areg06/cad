"""Strict CalculiX2.23 DAT readers and independent modal/thermal checks."""

import math
import re
from dataclasses import dataclass

from aeroworkbench.domain.structural_benchmarks import (
    first_bending_frequency,
    steady_conduction,
)

from .calculix_beam_data import _real, _tokens
from .calculix_reference_input import MODES


def _compact(line):
    return "".join(line.lower().split())


def _lines(raw):
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 8 * 1024 * 1024:
        raise ValueError("Bounded complete native DAT bytes required")
    return [line.strip() for line in raw.decode("ascii").splitlines() if line.strip()]


def _row(line, count, *, identifier=None):
    tokens = _tokens(line)
    if len(tokens) != count or (
        identifier is not None and tokens[0] != str(identifier)
    ):
        raise ValueError("Native row coverage/column count differs")
    return tuple(_real(t) for t in tokens)


@dataclass(frozen=True)
class ModalOutput:
    eigenvalues: tuple  # (lambda, real omega, real Hz, imaginary omega)
    vectors: tuple  # Per mode, complete node-ID -> XYZ mapping.
    auxiliary: dict


def parse_modal(raw, mesh):
    lines = _lines(raw)
    cursor = 0

    def take():
        nonlocal cursor
        if cursor >= len(lines):
            raise ValueError("Incomplete modal DAT")
        line = lines[cursor]
        cursor += 1
        return line

    def header(expected):
        if _compact(take()) != expected:
            raise ValueError("Unexpected modal DAT header")

    if _compact(lines[0]) == "step1":
        cursor += 1
    header("eigenvalueoutput")
    for h in (
        "modenoeigenvaluefrequency",
        "realpartimaginarypart",
        "(rad/time)(cycles/time(rad/time)",
    ):
        header(h)
    values = tuple(_row(take(), 5, identifier=n)[1:] for n in range(1, MODES + 1))
    columns = "x-componenty-componentz-componentx-rotationy-rotationz-rotation"
    auxiliary = {}
    for name in ("participationfactors", "effectivemodalmass"):
        header(name)
        header("modeno." + columns)
        auxiliary[name] = [
            list(_row(take(), 7, identifier=n)[1:]) for n in range(1, MODES + 1)
        ]
        if name == "effectivemodalmass":
            total = take()
            if not total.startswith("TOTAL"):
                raise ValueError("Missing effective mass total")
            auxiliary["summed_effective_mass"] = list(_row(total[5:], 6))
    for name in ("totaleffectivemass", "fractionoftotals"):
        header(name)
        header(columns)
        auxiliary[name] = list(_row(take(), 6))
    vectors = []
    for n in range(1, MODES + 1):
        header("eigenvaluenumber" + str(n))
        h = _compact(take())
        prefix = "displacements(vx,vy,vz)forsetnallandtime"
        if not h.startswith(prefix) or _real(h[len(prefix) :]) != 1:
            raise ValueError("Complete modal U table at step time1 required")
        vectors.append(
            {
                node: _row(take(), 4, identifier=node)[1:]
                for node in range(1, len(mesh.nodes) + 1)
            }
        )
    if cursor != len(lines):
        raise ValueError("Unexpected extra modal DAT data")
    return ModalOutput(values, tuple(vectors), auxiliary)


def assess_modal(beam, material, mesh, output, *, fine):
    reference = first_bending_frequency(beam, material)
    fref = reference["frequency_Hz"]
    cutoff = fref * 1e-4
    classifications, consistency = [], []
    for lam, omega, hz, imaginary in output.eigenvalues:
        if lam < 0:
            classifications.append("NEGATIVE_EIGENVALUE_INSTABILITY")
        elif hz <= cutoff:
            classifications.append("NEAR_ZERO_RIGID_OR_MECHANISM")
        else:
            classifications.append("POSITIVE_ELASTIC")
        consistency.append(
            abs(lam - (omega**2 - imaginary**2)) / max(abs(lam), fref**2) <= 2e-6
            and abs(hz - omega / (2 * math.pi)) / max(abs(hz), fref) <= 2e-6
        )
    magnitudes = [
        max(math.sqrt(sum(v * v for v in xyz)) for xyz in mode.values())
        for mode in output.vectors
    ]
    clamp_errors = [
        max(abs(v) for node in mesh.fixed for v in mode[node]) / scale
        if scale > 0
        else 1.0
        for mode, scale in zip(output.vectors, magnitudes)
    ]
    first = output.eigenvalues[0][2]
    error = abs(first - fref) / fref
    first_mode = output.vectors[0]
    z_energy = sum(v[2] ** 2 for v in first_mode.values())
    transverse = sum(v[1] ** 2 + v[2] ** 2 for v in first_mode.values())
    # Rectangular section deliberately separates its first two bending directions.
    z_fraction = z_energy / transverse if transverse else 0
    checks = [
        ("six_complete_modes", len(output.eigenvalues) == len(output.vectors) == MODES),
        ("frequency_units_and_eigenvalue_consistent", all(consistency)),
        (
            "no_rigid_or_unstable_modes_discarded",
            classifications == ["POSITIVE_ELASTIC"] * MODES,
        ),
        ("real_eigenfrequencies", all(row[3] == 0 for row in output.eigenvalues)),
        (
            "ascending_eigenvalues",
            all(
                a[0] <= b[0] for a, b in zip(output.eigenvalues, output.eigenvalues[1:])
            ),
        ),
        ("nonzero_mode_vectors", all(math.isfinite(v) and v > 0 for v in magnitudes)),
        ("normalized_clamp_zero", max(clamp_errors) <= 1e-10),
        ("first_mode_is_weak_axis_bending", z_fraction >= 0.99),
        ("fine_first_frequency_EB_error", not fine or error <= 0.01),
    ]
    return {
        "status": "PASS" if all(p for _, p in checks) else "FAIL",
        "checks": [{"name": n, "status": "PASS" if p else "FAIL"} for n, p in checks],
        "analytical": reference,
        "first_frequency_Hz": first,
        "first_frequency_relative_error": error,
        "frequencies_Hz": [v[2] for v in output.eigenvalues],
        "mode_classifications": classifications,
        "rigid_mode_cutoff_Hz": cutoff,
        "rigid_modes_policy": "Report every requested mode; refuse acceptance if "
        "any is near-zero or negative. No lower-frequency filter.",
        "max_normalized_clamp_motion": max(clamp_errors),
        "first_mode_z_fraction": z_fraction,
        "visualization": {
            "native_normalization": "mass-normalized generalized eigenvectors",
            "display_normalization": "divide each mode by max nodal vector norm; "
            "arbitrary visual scale only",
            "physical_vibration_amplitude": "NOT_DEFINED",
        },
    }


@dataclass(frozen=True)
class ThermalOutput:
    temperatures: dict
    heat_reactions: dict
    fluxes: dict
    coordinates: dict


def parse_thermal(raw, mesh):
    definitions = {
        "temperaturesforsetnallandtime": ("temperature", 1, 1),
        "heatgenerationforsetnallandtime": ("reaction", 1, 1),
        "heatflux(elem,integ.pnt.,qx,qy,qz)forseteallandtime": ("flux", 2, 3),
        "globalcoordinates(elem,integ.pnt.,x,y,z)forseteallandtime": ("coord", 2, 3),
    }
    tables = {}
    current = None
    prologue = []
    for line in _lines(raw):
        compact = _compact(line)
        if (
            current is None
            and not tables
            and re.fullmatch(r"(?:step|increment)1", compact)
        ):
            prologue.append(compact)
            if prologue not in (["step1"], ["step1", "increment1"]):
                raise ValueError("Unexpected thermal step/increment")
            continue
        matches = [(p, v) for p, v in definitions.items() if compact.startswith(p)]
        if matches:
            prefix, (name, ids, width) = matches[0]
            if name in tables or _real(compact[len(prefix) :]) != 1:
                raise ValueError("Unique final-time thermal table required")
            current = (name, ids, width)
            tables[name] = {}
            continue
        if current is None:
            raise ValueError("Thermal row before known table")
        name, ids, width = current
        tokens = _tokens(line)
        if len(tokens) != ids + width or any(
            not re.fullmatch(r"[1-9][0-9]*", t) for t in tokens[:ids]
        ):
            raise ValueError("Malformed thermal row")
        key = int(tokens[0]) if ids == 1 else tuple(int(t) for t in tokens[:ids])
        expected = (
            (1 <= key <= len(mesh.nodes))
            if ids == 1
            else (1 <= key[0] <= len(mesh.elements) and 1 <= key[1] <= 8)
        )
        if not expected or key in tables[name]:
            raise ValueError("Duplicate/out-of-range thermal sample")
        tables[name][key] = tuple(_real(t) for t in tokens[ids:])
    if set(tables) != {"temperature", "reaction", "flux", "coord"}:
        raise ValueError("All thermal native fields required")
    for name, count in (
        ("temperature", len(mesh.nodes)),
        ("reaction", len(mesh.nodes)),
        ("flux", len(mesh.elements) * 8),
        ("coord", len(mesh.elements) * 8),
    ):
        if len(tables[name]) != count:
            raise ValueError("Incomplete thermal field")
    for key, p in tables["coord"].items():
        if any(
            abs(a - b) > 1e-14 + 5.1e-7 * abs(b)
            for a, b in zip(p, mesh.gauss_point(*key))
        ):
            raise ValueError("Thermal native coordinates differ from original mesh")
    return ThermalOutput(
        {n: v[0] for n, v in tables["temperature"].items()},
        {n: v[0] for n, v in tables["reaction"].items()},
        tables["flux"],
        tables["coord"],
    )


def assess_thermal(rod, material, mesh, output, cold_K, hot_K):
    reference = steady_conduction(rod, material, cold_K, hot_K)
    span = hot_K - cold_K
    error = max(
        abs(output.temperatures[n] - (cold_K + reference["gradient_K_m"] * p[0])) / span
        for n, p in enumerate(mesh.nodes, 1)
    )
    # Least-squares slope uses only actual interior node temperatures, not BCs.
    interior = [
        (p[0], output.temperatures[n])
        for n, p in enumerate(mesh.nodes, 1)
        if n not in (*mesh.fixed, *mesh.tip)
    ]
    xbar = sum(x for x, _ in interior) / len(interior)
    tbar = sum(t for _, t in interior) / len(interior)
    gradient = sum((x - xbar) * (t - tbar) for x, t in interior) / sum(
        (x - xbar) ** 2 for x, _ in interior
    )
    cold = sum(output.heat_reactions[n] for n in mesh.fixed)
    hot = sum(output.heat_reactions[n] for n in mesh.tip)
    scale = abs(reference["right_external_heat_W"])
    flux_error = max(
        abs(v - expected) / abs(reference["heat_flux_x_W_m2"])
        for xyz in output.fluxes.values()
        for v, expected in zip(xyz, (reference["heat_flux_x_W_m2"], 0, 0))
    )
    internal_reaction = max(
        abs(output.heat_reactions[n]) / scale
        for n in output.heat_reactions
        if n not in (*mesh.fixed, *mesh.tip)
    )
    balance = abs(cold + hot) / scale
    mean_flux = sum(p[0] for p in output.fluxes.values()) / len(output.fluxes)
    checks = [
        ("temperature_linear_field", error <= 1e-5),
        (
            "interior_temperature_gradient",
            abs(gradient - reference["gradient_K_m"]) / reference["gradient_K_m"]
            <= 1e-5,
        ),
        ("all_native_heat_flux_components", flux_error <= 1e-5),
        (
            "cold_heat_removal",
            abs(cold - reference["left_external_heat_W"]) / scale <= 1e-5,
        ),
        (
            "hot_heat_supply",
            abs(hot - reference["right_external_heat_W"]) / scale <= 1e-5,
        ),
        ("boundary_heat_balance", balance <= 1e-5),
        (
            "volume_flux_matches_boundary_heat",
            abs(mean_flux * rod.area_m2 + hot) / scale <= 1e-5,
        ),
        ("no_internal_heat_sources", internal_reaction <= 1e-5),
        (
            "prescribed_temperatures",
            max(abs(output.temperatures[n] - cold_K) for n in mesh.fixed) <= 1e-6
            and max(abs(output.temperatures[n] - hot_K) for n in mesh.tip) <= 1e-6,
        ),
    ]
    return {
        "status": "PASS" if all(p for _, p in checks) else "FAIL",
        "checks": [{"name": n, "status": "PASS" if p else "FAIL"} for n, p in checks],
        "analytical": reference,
        "temperature_normalized_max_error": error,
        "interior_gradient_K_m": gradient,
        "flux_normalized_max_error": flux_error,
        "cold_external_heat_W": cold,
        "hot_external_heat_W": hot,
        "heat_balance_normalized": balance,
        "interior_reaction_normalized_max": internal_reaction,
        "mean_native_flux_x_W_m2": mean_flux,
    }


def thermal_convergence(sta, cvg, log):
    """A converged native increment plus retained, finite iteration diagnostics."""
    status_lines = _lines(sta)
    if (
        len(status_lines) != 3
        or _compact(status_lines[0]) != "summaryofjobinformation"
        or _compact(status_lines[1]) != "stepincattitrstottimesteptimeinctime"
    ):
        raise ValueError("Exactly one completed steady status row required")
    parts = status_lines[2].split()
    if len(parts) != 7 or any(not p.isdigit() for p in parts[:4]):
        raise ValueError("Unconverged/cutback status cannot establish completion")
    ids = [int(p) for p in parts[:4]]
    times = [_real(p) for p in parts[4:]]
    if ids[:2] != [1, 1] or min(ids[2:]) < 1 or any(abs(t - 1) > 1e-7 for t in times):
        raise ValueError("Final step1/increment1/time1 convergence required")
    lines = _lines(cvg)
    expected_headers = [
        "summaryofc0nvergenceinformation",
        "stepincattitercont.resid.corr.resid.corr.",
        "el.forcedispfluxtemp.",
        "(#)(%)(%)(%)(%)",
    ]
    if len(lines) <= 4 or [_compact(t) for t in lines[:4]] != expected_headers:
        raise ValueError("Source-defined thermal iteration table required")
    iterations = []
    for line in lines[4:]:
        tokens = _tokens(line)
        if len(tokens) != 9 or any(not t.isdigit() for t in tokens[:5]):
            raise ValueError("Complete native thermal iteration row required")
        ints = [int(t) for t in tokens[:5]]
        values = [_real(t) for t in tokens[5:]]
        if ints[:3] != ids[:3] or ints[4] != 0 or values[:2] != [0, 0]:
            raise ValueError("Pure no-contact steady thermal iteration IDs differ")
        iterations.append(
            {"step_inc_attempt_iteration_contact": ints, "percent_diagnostics": values}
        )
    if iterations[-1]["step_inc_attempt_iteration_contact"][:4] != ids or [
        v["step_inc_attempt_iteration_contact"][3] for v in iterations
    ] != list(range(1, ids[3] + 1)):
        raise ValueError("Thermal iterations and converged status disagree")
    if not any(
        line.strip().lower() == "convergence"
        for line in log.decode("ascii").splitlines()
    ):
        raise ValueError("Native thermal convergence message required")
    return {
        "status": "PASS",
        "step_increment_attempt_iterations": ids,
        "times": times,
        "iterations": iterations,
        "percent_diagnostics_scope": "Retained, not a universal accuracy criterion; "
        "finite denominator sentinels are permitted",
    }
