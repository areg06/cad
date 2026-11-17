"""Bounded preliminary algebra; no host, aerodynamic solver or flight approval."""

import hashlib
import json
import math
from dataclasses import dataclass

from .validation import fields, number, stable_id, text

METHOD = "preliminary.linear_parabolic/1"
CONVENTIONS = {
    "performance_axes": "wind_lift_up_drag_aft",
    "moment_axes": "equilibrium_stability_FRD",
    "pitch_moment_positive": "nose_up",
    "alpha_unit": "rad",
    "cg_coordinate": "aft_from_declared_origin_in_stability_x_over_cbar",
}
BLOCKS = {
    "geometry": ("area_m2", "mac_m", "source_geometry_sha256", "representation"),
    "weight": ("weight_N",),
    "atmosphere": (
        "density_kg_m3",
        "dynamic_viscosity_Pa_s",
        "sound_speed_m_s",
    ),
    "aerodynamics": (
        "CL0",
        "CL_alpha_per_rad",
        "CD0",
        "k",
        "alpha_min_rad",
        "alpha_max_rad",
        "speed_min_m_s",
        "speed_max_m_s",
        "Re_min",
        "Re_max",
        "Mach_max",
    ),
    "propulsion": ("points",),
    "stability": (
        "reference_h",
        "CZ_alpha_per_rad",
        "Cm_alpha_per_rad",
        "alpha_reference_rad",
        "speed_reference_m_s",
        "Mach_reference",
        "origin_description",
        "reference_conditions",
        "cg_min_h",
        "cg_max_h",
    ),
    "cl_max": (
        "CL_max",
        "justification",
        "Re_min",
        "Re_max",
        "Mach_max",
    ),
}
DEPENDENCIES = {
    "wing_loading": ("geometry", "weight"),
    "level_balance": (
        "geometry",
        "weight",
        "atmosphere",
        "aerodynamics",
        "propulsion",
        "speeds_m_s",
    ),
    "cg_sensitivity": ("geometry", "stability", "cg_h"),
    "stall_speed": ("geometry", "weight", "atmosphere", "cl_max"),
}
OPTIONAL_DEPENDENCIES = {"level_balance": ("cl_max",)}
LIMITATIONS = [
    "Declared preliminary inputs; physical validation not established.",
    "Steady wings-level force/power feasibility is not pitch trim or flight approval.",
    "Local fixed-control longitudinal static derivatives only; no dynamic response, "
    "lateral stability, controls, aeroelasticity or flutter clearance.",
    "No automatic aircraft polar or CLmax inference from wing/airfoil/CFD results.",
    "No extrapolated numerical predictions outside the declared envelope.",
]


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(canonical(data).encode()).hexdigest()


def _source(data):
    fields(data, ("kind", "reference", "qualification"), "input provenance")
    if data["kind"] not in (
        "analytic_verification",
        "documented_reference",
        "declared_preliminary",
    ):
        raise ValueError("Unsupported provenance; never infer aircraft qualification")
    text(data["reference"], "source reference")
    text(data["qualification"], "source qualification")


def _interval(data, low, high):
    if data[low] >= data[high]:
        raise ValueError(f"Require {low} < {high}")


def _positive(data, names):
    for name in names:
        number(data[name], name, 1e-12, 1e12)


def _array(data, name, maximum, lower, upper):
    if not isinstance(data, list) or not 1 <= len(data) <= maximum:
        raise ValueError(f"{name} requires1..{maximum} explicit points")
    for value in data:
        number(value, name, lower, upper)
    if len(set(data)) != len(data):
        raise ValueError(f"Duplicate {name} points")


def _validate(data):
    fields(
        data,
        (
            "schema_version",
            "case_id",
            "project_id",
            "geometry_revision_id",
            "configuration",
            "units",
            "conventions",
            *BLOCKS,
            "speeds_m_s",
            "cg_h",
        ),
        "preliminary study",
    )
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported preliminary study schema")
    for name in ("case_id", "project_id", "geometry_revision_id"):
        stable_id(data[name], name)
    text(data["configuration"], "explicit aircraft configuration")
    if data["units"] != "SI" or data["conventions"] != CONVENTIONS:
        raise ValueError("Explicit SI/radian/wind/body/CG conventions required")
    for name, keys in BLOCKS.items():
        block = data[name]
        if block is None:
            continue
        extra = ("scope",) if name in ("aerodynamics", "stability", "cl_max") else ()
        fields(block, (*keys, *extra, "source"), name)
        _source(block["source"])
        if extra and block["scope"] != "complete_aircraft_fixed_configuration":
            raise ValueError("Aircraft inputs required; isolated wing/airfoil refused")
        for key in keys:
            if key not in (
                "points",
                "justification",
                "origin_description",
                "reference_conditions",
                "source_geometry_sha256",
                "representation",
            ):
                number(block[key], f"{name}.{key}", -1e12, 1e12)
    if data["geometry"]:
        _positive(data["geometry"], ("area_m2", "mac_m"))
        g = data["geometry"]
        sha = g["source_geometry_sha256"]
        if (
            not isinstance(sha, str)
            or len(sha) != 64
            or any(c not in "0123456789abcdef" for c in sha)
        ):
            raise ValueError("Explicit source geometry SHA256 required")
        if g["representation"] != "declared_reference_geometry":
            raise ValueError("Initial calculator requires declared reference geometry")
    if data["weight"]:
        _positive(data["weight"], ("weight_N",))
    if data["atmosphere"]:
        _positive(data["atmosphere"], BLOCKS["atmosphere"])
    aero = data["aerodynamics"]
    if aero:
        _positive(aero, ("CL_alpha_per_rad", "CD0", "k"))
        _flow_envelope(aero)
        _interval(aero, "alpha_min_rad", "alpha_max_rad")
        for name in ("alpha_min_rad", "alpha_max_rad"):
            number(aero[name], name, -0.3, 0.3)
        _positive(aero, ("speed_min_m_s", "speed_max_m_s"))
        _interval(aero, "speed_min_m_s", "speed_max_m_s")
    prop = data["propulsion"]
    if prop:
        pts = prop["points"]
        if not isinstance(pts, list) or not 2 <= len(pts) <= 16:
            raise ValueError("Propulsion requires2..16 speed/power/efficiency rows")
        for p in pts:
            fields(p, ("speed_m_s", "shaft_power_W", "efficiency"), "power row")
            _positive(p, ("speed_m_s",))
            number(p["shaft_power_W"], "available shaft power", 0, 1e12)
            number(p["efficiency"], "propeller efficiency", 1e-6, 1)
        if any(b["speed_m_s"] <= a["speed_m_s"] for a, b in zip(pts, pts[1:])):
            raise ValueError("Propulsion speeds must strictly increase")
    stability = data["stability"]
    if stability:
        number(stability["CZ_alpha_per_rad"], "CZ_alpha", -100, -1e-6)
        number(stability["Cm_alpha_per_rad"], "Cm_alpha", -100, 100)
        _positive(stability, ("speed_reference_m_s",))
        number(stability["alpha_reference_rad"], "stability alpha", -0.3, 0.3)
        if stability["alpha_reference_rad"] != 0:
            raise ValueError(
                "Equilibrium stability axes require zero reference perturbation alpha"
            )
        number(stability["Mach_reference"], "documented reference Mach", 0, 5)
        text(stability["origin_description"], "declared CG-coordinate origin")
        text(stability["reference_conditions"], "fixed derivative conditions")
        _interval(stability, "cg_min_h", "cg_max_h")
        for name in ("reference_h", "cg_min_h", "cg_max_h"):
            number(stability[name], name, -2, 3)
        if (
            not stability["cg_min_h"]
            <= stability["reference_h"]
            <= stability["cg_max_h"]
        ):
            raise ValueError("Derivative reference lies outside declared CG range")
    clmax = data["cl_max"]
    if clmax:
        number(clmax["CL_max"], "explicit aircraft CLmax", 1e-6, 10)
        text(clmax["justification"], "aircraft CLmax justification")
        _flow_envelope(clmax)
    _array(data["speeds_m_s"], "speeds", 16, 1e-6, 1000)
    _array(data["cg_h"], "CG fractions", 9, -2, 3)


def _flow_envelope(block):
    _positive(block, ("Re_min", "Re_max", "Mach_max"))
    _interval(block, "Re_min", "Re_max")
    number(block["Mach_max"], "subsonic preliminary Mach bound", 1e-6, 0.3)


@dataclass(frozen=True)
class StudyInputs:
    """Canonical immutable JSON snapshot; callers never receive shared mutable data."""

    _json: str

    def __post_init__(self):
        data = json.loads(self._json)
        _validate(data)
        if canonical(data) != self._json:
            raise ValueError("Use StudyInputs.from_dict for canonical capture")

    @classmethod
    def from_dict(cls, data):
        return cls(canonical(data))

    def to_dict(self):
        return json.loads(self._json)

    @property
    def sha256(self):
        return hashlib.sha256(self._json.encode()).hexdigest()

    def fingerprints(self):
        d = self.to_dict()
        context = {
            k: d[k]
            for k in ("case_id", "project_id", "geometry_revision_id", "configuration")
        }
        return {
            name: digest(
                {
                    "method": METHOD,
                    "context": context,
                    **{k: d[k] for k in (*keys, *OPTIONAL_DEPENDENCIES.get(name, ()))},
                }
            )
            for name, keys in DEPENDENCIES.items()
        }


def _flow(data, speed):
    a, g = data["atmosphere"], data["geometry"]
    return (
        speed / a["sound_speed_m_s"],
        a["density_kg_m3"] * speed * g["mac_m"] / a["dynamic_viscosity_Pa_s"],
    )


def _flow_reasons(block, mach, reynolds):
    reasons = []
    if mach > block["Mach_max"]:
        reasons.append("Mach outside declared envelope")
    if not block["Re_min"] <= reynolds <= block["Re_max"]:
        reasons.append("Reynolds number outside declared envelope")
    return reasons


def _power(prop, speed):
    points = prop["points"]
    if not points[0]["speed_m_s"] <= speed <= points[-1]["speed_m_s"]:
        return None
    for a, b in zip(points, points[1:]):
        if a["speed_m_s"] <= speed <= b["speed_m_s"]:
            t = (speed - a["speed_m_s"]) / (b["speed_m_s"] - a["speed_m_s"])
            return tuple(
                a[k] + t * (b[k] - a[k]) for k in ("shaft_power_W", "efficiency")
            )
    raise ValueError("No propulsion interpolation interval")


def _balance(data):
    a, g, w = data["aerodynamics"], data["geometry"], data["weight"]["weight_N"]
    rows = []
    for speed in data["speeds_m_s"]:
        mach, re = _flow(data, speed)
        reasons = _flow_reasons(a, mach, re)
        if not a["speed_min_m_s"] <= speed <= a["speed_max_m_s"]:
            reasons.append("speed outside aerodynamic envelope")
        prop = _power(data["propulsion"], speed)
        if prop is None:
            reasons.append("speed outside propulsion data; no extrapolation")
        q = data["atmosphere"]["density_kg_m3"] * speed**2 / 2
        cl = w / (q * g["area_m2"])
        alpha = (cl - a["CL0"]) / a["CL_alpha_per_rad"]
        if not a["alpha_min_rad"] <= alpha <= a["alpha_max_rad"]:
            reasons.append("required lift outside linear-alpha envelope")
        if data["cl_max"]:
            reasons.extend(_flow_reasons(data["cl_max"], mach, re))
            if cl > data["cl_max"]["CL_max"]:
                reasons.append("required lift exceeds explicit aircraft CLmax")
        row = {
            "speed_m_s": speed,
            "Mach": mach,
            "Re": re,
            "extrapolation": bool(reasons),
        }
        if reasons:
            row.update(status="OUT_OF_ENVELOPE", reasons=reasons, prediction=None)
        else:
            shaft, eta = prop
            cd = a["CD0"] + a["k"] * cl**2
            drag = q * g["area_m2"] * cd
            required = drag * speed
            row.update(
                status="CALCULATED",
                prediction={
                    "dynamic_pressure_Pa": q,
                    "required_CL": cl,
                    "required_alpha_rad": alpha,
                    "CD": cd,
                    "drag_N": drag,
                    "propulsive_power_required_W": required,
                    "shaft_power_required_W": required / eta,
                    "shaft_power_available_W": shaft,
                    "propeller_efficiency": eta,
                    "propulsive_power_available_W": eta * shaft,
                    "excess_propulsive_power_W": eta * shaft - required,
                    "force_power_feasible": eta * shaft >= required,
                    "pitch_trim": "NOT_ASSESSED",
                    "stall_assessment": "explicit_CLmax_bound_only"
                    if data["cl_max"]
                    else "NOT_ASSESSED_NO_CLMAX",
                },
            )
        rows.append(row)
    return {"status": "CALCULATED", "points": rows}


def _cg(data):
    s = data["stability"]
    cz, cm, ref = (
        s[k] for k in ("CZ_alpha_per_rad", "Cm_alpha_per_rad", "reference_h")
    )
    neutral = ref + cm / cz
    neutral_in_range = s["cg_min_h"] <= neutral <= s["cg_max_h"]
    rows = []
    for h in data["cg_h"]:
        if not s["cg_min_h"] <= h <= s["cg_max_h"]:
            rows.append(
                {
                    "h": h,
                    "status": "OUT_OF_ENVELOPE",
                    "extrapolation": True,
                    "prediction": None,
                }
            )
            continue
        derivative = cm - (h - ref) * cz
        classification = (
            "neutral"
            if abs(derivative) <= 1e-12
            else "stable"
            if derivative < 0
            else "unstable"
        )
        rows.append(
            {
                "h": h,
                "status": "CALCULATED",
                "extrapolation": False,
                "prediction": {
                    "Cm_alpha_per_rad": derivative,
                    "static_margin_reference_cbar": neutral - h
                    if neutral_in_range
                    else None,
                    "longitudinal_fixed_control_static": classification,
                },
            }
        )
    return {
        "status": "CALCULATED",
        "reference_alpha_rad": s["alpha_reference_rad"],
        "reference_speed_m_s": s["speed_reference_m_s"],
        "reference_Mach": s["Mach_reference"],
        "reference_conditions": s["reference_conditions"],
        "origin_description": s["origin_description"],
        "neutral_point_h": neutral if neutral_in_range else None,
        "neutral_point_m_aft_declared_origin": neutral * data["geometry"]["mac_m"]
        if neutral_in_range
        else None,
        "neutral_point_in_declared_cg_range": neutral_in_range,
        "neutral_point_status": "CALCULATED" if neutral_in_range else "OUT_OF_ENVELOPE",
        "points": rows,
        "scope": "local fixed-derivative reference translation in equilibrium "
        "stability axes; no absolute MAC-LE origin, fuselage CG mapping, re-trim "
        "or speed/alpha continuation inferred",
    }


def _stall(data):
    a, g, c = data["atmosphere"], data["geometry"], data["cl_max"]
    speed = math.sqrt(
        2
        * data["weight"]["weight_N"]
        / (a["density_kg_m3"] * g["area_m2"] * c["CL_max"])
    )
    mach, re = _flow(data, speed)
    reasons = _flow_reasons(c, mach, re)
    if reasons:
        return {
            "status": "OUT_OF_ENVELOPE",
            "extrapolation": True,
            "reasons": reasons,
            "prediction": None,
        }
    return {
        "status": "CALCULATED_FROM_EXPLICIT_CLMAX",
        "extrapolation": False,
        "prediction": {"speed_m_s": speed, "Mach": mach, "Re": re},
        "qualification": "Declared aircraft CLmax and fixed configuration; "
        "no inferred airfoil stall or flight approval",
    }


def evaluate(inputs):
    if not isinstance(inputs, StudyInputs):
        raise TypeError("Validated immutable StudyInputs required")
    d = inputs.to_dict()
    studies = {}
    for name, keys in DEPENDENCIES.items():
        missing = [k for k in keys if d[k] is None]
        if missing:
            studies[name] = {
                "status": "MISSING_INPUTS",
                "missing": missing,
                "prediction": None,
            }
        elif name == "wing_loading":
            studies[name] = {
                "status": "CALCULATED",
                "wing_loading_N_m2": d["weight"]["weight_N"] / d["geometry"]["area_m2"],
            }
        else:
            studies[name] = {
                "level_balance": _balance,
                "cg_sensitivity": _cg,
                "stall_speed": _stall,
            }[name](d)
    result = {
        "schema_version": 1,
        "method": METHOD,
        "input_sha256": inputs.sha256,
        "study_fingerprints": inputs.fingerprints(),
        "studies": studies,
        "limitations": LIMITATIONS,
        "physical_validation": "not_validated",
    }
    canonical(result)  # Fail on overflow/nonfinite derived values too.
    return result


def freshness(saved, current):
    """Compare declared current inputs; unknown context fails every study closed."""
    if current is None:
        return {k: "unknown_stale" for k in DEPENDENCIES}
    fresh = current.fingerprints()
    return {
        k: "current_declared_inputs"
        if saved["study_fingerprints"].get(k) == fresh[k]
        else "stale"
        for k in DEPENDENCIES
    }
