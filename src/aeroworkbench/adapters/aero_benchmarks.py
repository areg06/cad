"""Portable regression arithmetic and independent native-text/unit/sign checks."""

import math
import re

from aeroworkbench.domain.validation import number

from .analysis_results import WING_KEYS


def compare_values(expected, actual, tolerances):
    if not isinstance(expected, dict) or not 1 <= len(expected) <= 96:
        raise ValueError("Require1..96 frozen benchmark quantities")
    if not isinstance(actual, dict) or len(actual) > 96:
        raise ValueError("Bounded observed quantities required")
    rows = []
    for name in sorted(set(expected) | set(actual)):
        if name not in expected or name not in actual:
            rows.append(
                {"name": name, "status": "FAIL", "reason": "missing_or_extra_quantity"}
            )
            continue
        reference, value = expected[name], actual[name]
        number(reference, "finite reference")
        tolerance = tolerances[name.split("_alpha_")[0]]
        absolute = number(tolerance["absolute"], "absolute tolerance", 0, 1)
        relative = number(tolerance["relative"], "relative tolerance", 0, 1)
        if absolute == relative == 0:
            raise ValueError("Declare a nonzero justified tolerance")
        if type(value) not in (float, int) or not math.isfinite(value):
            rows.append(
                {
                    "name": name,
                    "status": "FAIL",
                    "reason": "nonfinite_or_invalid_observation",
                }
            )
            continue
        difference = value - reference
        allowance = absolute + relative * abs(reference)
        rows.append(
            {
                "name": name,
                "expected": reference,
                "actual": value,
                "signed_difference": difference,
                "absolute_difference": abs(difference),
                "relative_difference": difference / reference if reference else None,
                "allowance": allowance,
                "unit": "1",
                "status": "PASS" if abs(difference) <= allowance else "FAIL",
            }
        )
    return {
        "status": "PASS" if all(r["status"] == "PASS" for r in rows) else "FAIL",
        "quantities": rows,
    }


def _text(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular native benchmark file")
    with path.open("rb") as stream:
        raw = stream.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Native benchmark text exceeds2MB")
    return raw.decode("ascii")


def native_values(study):
    """Reads native polar text, not worker JSON or adapter/API result arrays."""
    values, polar = {}, []
    if study.method == "wing_3d":
        lines = _text(study.directory / "artifacts/model.polar").splitlines()
        header = next(
            i for i, row in enumerate(lines) if "AoA" in row and "CLtot" in row
        )
        names = lines[header].split()
        for line in lines[header + 1 :]:
            if not line.strip():
                continue
            row = dict(zip(names, map(float, line.split())))
            if len(row) != len(names):
                raise ValueError("Incomplete native wing polar")
            polar.append(row)
            for key in WING_KEYS:
                name = f"{key}_alpha_{row['AoA']:g}_deg"
                if name in values:
                    raise ValueError("Duplicate native condition")
                values[name] = row[key]
    else:
        lines = _text(study.directory / "artifacts/polar.txt").splitlines()
        start = next(i for i, line in enumerate(lines) if "------" in line)
        for line in lines[start + 1 :]:
            if not line.strip():
                continue
            items = list(map(float, line.split()))
            if len(items) < 5:
                raise ValueError("Incomplete native airfoil polar")
            row = dict(zip(("AoA", "cl", "cd", "cd_pressure", "cm_c4"), items))
            polar.append(row)
            for key in ("cl", "cd", "cm_c4"):
                name = f"{key}_alpha_{row['AoA']:g}_deg"
                if name in values:
                    raise ValueError("Duplicate native condition")
                values[name] = row[key]
    return values, polar


def invariants(identifier, study, polar):
    checks = []

    def check(name, condition, observed):
        checks.append(
            {
                "name": name,
                "status": "PASS" if condition else "FAIL",
                "observed": observed,
            }
        )

    data = study.data
    by_angle = {p["AoA"]: p for p in polar}
    if study.method == "wing_3d":
        ref = data["references"]
        p = data["component"]["parameters"]
        span = p["total_span_mm"] / 1000
        root, tip = p["root_chord_mm"] / 1000, p["tip_chord_mm"] / 1000
        area = span * (root + tip) / 2
        taper = tip / root
        mac = 2 * root / 3 * (1 + taper + taper**2) / (1 + taper)
        derived = {"span_m": span, "area_m2": area, "mac_m": mac}
        primary = {"span_m": 50 / 3, "area_m2": 50, "mac_m": 3}
        for key in derived:
            check(
                "independent mm-to-SI/primary full-wing " + key,
                abs(derived[key] - primary[key]) <= 1e-10
                and abs(ref[key] - derived[key]) <= 1e-10,
                {
                    "derived": derived[key],
                    "primary_geometry": primary[key],
                    "reported": ref[key],
                },
            )
        flow = data["conditions"]
        air = flow["atmosphere"]
        reynolds = (
            air["density_kg_m3"]
            * flow["speed_m_s"]
            * mac
            / air["dynamic_viscosity_pa_s"]
        )
        mach = flow["speed_m_s"] / air["speed_of_sound_m_s"]
        for point in polar:
            angle = point["AoA"]
            check(
                f"native Re/1e6 and Mach units at {angle:g}deg",
                abs(point["Re/1e6"] * 1e6 - reynolds) <= 1e-6
                and abs(point["Mach"] - mach) <= 1e-12,
                {
                    "native_reynolds": point["Re/1e6"] * 1e6,
                    "independent_reynolds": reynolds,
                    "native_mach": point["Mach"],
                    "independent_mach": mach,
                },
            )
            residual = point["CDtot"] - point["CDi"] - point["CDo"]
            check(
                f"CDtot = CDi+CDo, alternate CDiw excluded at {angle:g}deg",
                abs(residual) <= 3e-12,
                residual,
            )
        zero, lifting = by_angle[0], by_angle[4]
        check(
            "zero-angle symmetric wing lift/induced drag/moment signs",
            abs(zero["CLtot"]) <= 5e-10
            and abs(zero["CDi"]) <= 5e-12
            and abs(zero["CMytot"]) <= 5e-11,
            {key: zero[key] for key in ("CLtot", "CDi", "CMytot")},
        )
        check(
            "positive-alpha wing lift and induced drag",
            lifting["CLtot"] > 0 and lifting["CDi"] > 0,
            {key: lifting[key] for key in ("CLtot", "CDi")},
        )
    else:
        coords = []
        for line in _text(study.directory / "inputs/airfoil.dat").splitlines()[1:]:
            coords.append(tuple(map(float, line.split())))
        # These frozen NACA4 contours run TE-upper -> nominal LE -> TE-lower.
        # Normal thickness offsets on cambered profiles extend beyond the
        # nominal x/c interval. Their x bounding box is not the reference chord.
        if len(coords) % 2 != 1:
            raise ValueError("Expected the captured odd-point NACA contour")
        leading = coords[len(coords) // 2]
        trailing = tuple((a + b) / 2 for a, b in zip(coords[0], coords[-1]))
        chord = math.hypot(*(b - a for a, b in zip(leading, trailing)))
        check(
            "normalized DAT chord (not physical chord SCAL)",
            abs(chord - 1) <= 1e-9,
            chord,
        )
        text = _text(study.directory / "artifacts/polar.txt")
        match = re.search(
            r"Mach\s*=\s*([\d.]+)\s+Re\s*=\s*([\d.]+)\s+e\s*([+-]?\d+)", text
        )
        if match is None:
            raise ValueError("Missing explicit native Re/Mach header")
        mach, mantissa, exponent = map(float, match.groups())
        re_native = mantissa * 10**exponent
        flow = data["conditions"]
        check(
            "native fixed chord Re/Mach",
            re_native == flow["reynolds"] and mach == flow["mach"],
            {"reynolds": re_native, "mach": mach},
        )
        check(
            "positive profile drag",
            all(p["cd"] > 0 for p in polar),
            [p["cd"] for p in polar],
        )
        if identifier == "symmetric-0012":
            error = max(
                min(math.hypot(x - a, y + b) for a, b in coords) for x, y in coords
            )
            check("independent mirror geometry", error <= 1e-10, error)
            zero, low, high = by_angle[0], by_angle[-2], by_angle[2]
            check(
                "symmetric zero-alpha lift and moment",
                abs(zero["cl"]) <= 1e-4 and abs(zero["cm_c4"]) <= 1e-4,
                {key: zero[key] for key in ("cl", "cm_c4")},
            )
            check(
                "opposite-alpha lift signs and reflection",
                low["cl"] < 0 < high["cl"] and abs(low["cl"] + high["cl"]) <= 2e-4,
                {"negative_alpha_cl": low["cl"], "positive_alpha_cl": high["cl"]},
            )
            check(
                "opposite-alpha drag reflection",
                abs(low["cd"] - high["cd"]) <= 2e-5,
                high["cd"] - low["cd"],
            )
            check(
                "physical root chord in metres",
                flow["chord_m"] == 200 / 1000,
                flow["chord_m"],
            )
        elif identifier == "lifting-4412":
            check(
                "positive lift and nose-down quarter-chord moment",
                by_angle[3]["cl"] > 0 and by_angle[3]["cm_c4"] < 0,
                {key: by_angle[3][key] for key in ("cl", "cm_c4")},
            )
        else:
            raise ValueError("Unknown benchmark case")
    return {
        "status": "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL",
        "checks": checks,
    }
