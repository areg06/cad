"""Steady CFD quality screens, independent of the solver and CAD host.

Thresholds and controlled-study identities must be declared by the caller before
examining new results. Numerical PASS never implies experimental validation.
"""

import math
from dataclasses import dataclass

from .jobs import sha256
from .validation import integer, number, text

STATES = frozenset(("PASS", "FAIL", "UNAVAILABLE", "NOT_APPLICABLE"))


def _names(values, label):
    if not isinstance(values, tuple) or not 1 <= len(values) <= 16:
        raise ValueError(label + " requires a bounded immutable tuple")
    if any(not isinstance(row, tuple) or not row for row in values):
        raise ValueError(label + " entries require immutable nonempty tuples")
    names = [text(row[0], label) for row in values]
    if len(names) != len(set(names)) or any(len(name) > 64 for name in names):
        raise ValueError(label + " names must be unique and bounded")


@dataclass(frozen=True)
class SteadyPolicy:
    """Residuals are log10 values; coefficient step/range are normalized."""

    window: int
    residual_limits: tuple
    coefficient_limits: tuple
    normalization_floor: float
    divergence_log10: float

    def __post_init__(self):
        integer(self.window, "coefficient difference window", 2, 1000)
        _names(self.residual_limits, "residual")
        _names(self.coefficient_limits, "coefficient")
        for row in self.residual_limits:
            if not isinstance(row, tuple) or len(row) != 2:
                raise ValueError("Residual entry requires name/log10 limit")
            number(row[1], "residual log10 limit", -300, 20)
        for row in self.coefficient_limits:
            if not isinstance(row, tuple) or len(row) != 3:
                raise ValueError("Coefficient entry requires name/step/range limits")
            number(row[1], "mean normalized step limit", 1e-15, 1)
            number(row[2], "normalized range limit", 1e-15, 1)
        names = [r[0] for r in (*self.residual_limits, *self.coefficient_limits)]
        if len(names) != len(set(names)) or "Inner_Iter" in names:
            raise ValueError("Residual/coefficient fields must be disjoint")
        number(self.normalization_floor, "coefficient scale floor", 1e-15, 1e15)
        number(self.divergence_log10, "divergence residual threshold", 0, 300)


def assess_steady(rows, policy, *, execution_completed):
    """Separate complete execution, missing samples and unmet numeric criteria.

    Only steady, contiguous iteration IDs starting at zero are supported. A
    coefficient window of N differences needs N+1 samples. No smoothing removes
    oscillations. Invalid/nonfinite input raises rather than producing a report.
    """
    if not isinstance(policy, SteadyPolicy) or type(execution_completed) is not bool:
        raise ValueError(
            "Validated steady policy and explicit execution state required"
        )
    if not isinstance(rows, (list, tuple)) or len(rows) > 10_000:
        raise ValueError("History requires at most10000 rows")
    names = [r[0] for r in (*policy.residual_limits, *policy.coefficient_limits)]
    for index, row in enumerate(rows):
        if (
            not isinstance(row, dict)
            or integer(row.get("Inner_Iter"), "iteration") != index
        ):
            raise ValueError("History iterations must be contiguous from zero")
        for name in names:
            number(row.get(name), "history " + name, -1e100, 1e100)
        for name in ("Time_Iter", "Outer_Iter"):
            if row.get(name, 0) != 0 or type(row.get(name, 0)) is not int:
                raise ValueError("Only steady single-zone history is supported")
    checks = [
        {
            "name": "execution_completed",
            "status": "PASS" if execution_completed else "FAIL",
            "observed": execution_completed,
        }
    ]
    enough = len(rows) >= policy.window + 1
    checks.append(
        {
            "name": "coefficient_window_available",
            "status": "PASS" if enough else "UNAVAILABLE",
            "observed": len(rows),
            "required_samples": policy.window + 1,
        }
    )
    residuals, coefficients = {}, {}
    for name, limit in policy.residual_limits:
        if not rows:
            residuals[name] = {"status": "UNAVAILABLE"}
            checks.append({"name": name + "_final", "status": "UNAVAILABLE"})
            continue
        values = [float(row[name]) for row in rows]
        valid = max(values) < policy.divergence_log10 and values[-1] <= limit
        residuals[name] = {
            "status": "PASS" if valid else "FAIL",
            "final_log10": values[-1],
            "max_log10": max(values),
            "final_limit_log10": limit,
            "drop_from_max_orders": max(values) - values[-1],
            "divergence_limit_log10": policy.divergence_log10,
        }
        checks.append({"name": name + "_final", "status": residuals[name]["status"]})
    for name, step_limit, range_limit in policy.coefficient_limits:
        if not enough:
            coefficients[name] = {"status": "UNAVAILABLE"}
            checks.append({"name": name + "_stability", "status": "UNAVAILABLE"})
            continue
        values = [float(row[name]) for row in rows[-policy.window - 1 :]]
        steps = [
            abs(b - a) / max(policy.normalization_floor, abs(a), abs(b))
            for a, b in zip(values, values[1:])
        ]
        average = math.fsum(values) / len(values)
        step = math.fsum(steps) / policy.window
        spread = (max(values) - min(values)) / max(
            policy.normalization_floor, abs(average)
        )
        valid = step <= step_limit and spread <= range_limit
        coefficients[name] = {
            "status": "PASS" if valid else "FAIL",
            "mean_normalized_step": step,
            "normalized_window_range": spread,
            "step_limit": step_limit,
            "range_limit": range_limit,
            "final": values[-1],
            "window_min": min(values),
            "window_max": max(values),
        }
        checks.append(
            {"name": name + "_stability", "status": coefficients[name]["status"]}
        )
    statuses = {c["status"] for c in checks}
    return {
        "status": "FAIL"
        if "FAIL" in statuses
        else "UNAVAILABLE"
        if "UNAVAILABLE" in statuses
        else "PASS",
        "rows": len(rows),
        "window_differences": policy.window,
        "coefficient_normalization_floor": policy.normalization_floor,
        "residuals": residuals,
        "coefficients": coefficients,
        "checks": checks,
        "physical_validation": "not_validated",
    }


@dataclass(frozen=True)
class RefinementLevel:
    label: str
    h: float
    value: float
    numerical_status: str
    controls_sha256: str

    def __post_init__(self):
        text(self.label, "mesh level")
        number(self.h, "explicit representative spacing", 1e-15, 1e15)
        number(self.value, "refinement quantity", -1e100, 1e100)
        if self.numerical_status not in STATES:
            raise ValueError("Explicit mesh-level numerical status required")
        sha256(self.controls_sha256)


def assess_refinement(levels, *, formal_order, order_tolerance, systematic_verified):
    """Conservative equal-ratio study; never infer asymptotic validity from3 points.

    At least4 independently converged, controlled levels are required for a
    conditional estimate, with two consistent observed orders near the declared
    formal order. This is a screen, not proof of a single-term error expansion.
    """
    number(formal_order, "declared formal order", 0.1, 10)
    number(order_tolerance, "registered absolute order tolerance", 1e-6, 1)
    if type(systematic_verified) is not bool:
        raise ValueError("Explicit systematic-refinement evidence flag required")
    if not isinstance(levels, (tuple, list)) or not 1 <= len(levels) <= 5:
        raise ValueError("One to five explicit mesh levels required")
    if any(not isinstance(level, RefinementLevel) for level in levels):
        raise ValueError("Validated mesh levels required")
    if len({level.label for level in levels}) != len(levels):
        raise ValueError("Unique mesh-level identities required")
    ordered = sorted(levels, key=lambda level: level.h)
    report = {
        "status": "UNAVAILABLE",
        "classification": "insufficient_levels",
        "levels": [level.label for level in ordered],
        "observed_orders": [],
        "extrapolated_value": None,
        "absolute_GCI_fine": None,
        "relative_GCI_fine": None,
        "physical_validation": "not_validated",
        "caveat": "Conditional equal-ratio leading-error model; no physical validation",
    }
    if len(ordered) < 3:
        return report
    if (
        not systematic_verified
        or len({level.controls_sha256 for level in ordered}) != 1
    ):
        return {**report, "classification": "refinement_controls_unverified"}
    if any(level.numerical_status != "PASS" for level in ordered):
        return {**report, "status": "FAIL", "classification": "unconverged_level"}
    ratios = [b.h / a.h for a, b in zip(ordered, ordered[1:])]
    r = ratios[0]
    report["refinement_ratios"] = ratios
    if r < 1.1 or any(not math.isclose(v, r, rel_tol=1e-6) for v in ratios):
        return {
            **report,
            "classification": "unsupported_or_insufficient_spacing_ratios",
        }
    differences = [b.value - a.value for a, b in zip(ordered, ordered[1:])]
    if any(v == 0 for v in differences):
        return {**report, "classification": "stagnation_or_roundoff"}
    if any(a * b <= 0 for a, b in zip(differences, differences[1:])):
        return {
            **report,
            "status": "FAIL",
            "classification": "oscillatory_non_asymptotic",
        }
    orders = [
        math.log(abs(b / a)) / math.log(r) for a, b in zip(differences, differences[1:])
    ]
    report["observed_orders"] = orders
    if any(
        not math.isfinite(p) or p <= 0 or abs(p - formal_order) > order_tolerance
        for p in orders
    ):
        return {
            **report,
            "status": "FAIL",
            "classification": "non_asymptotic_order_screen",
        }
    if len(ordered) == 3:
        return {**report, "classification": "three_point_candidate_only"}
    if max(orders) - min(orders) > order_tolerance:
        return {
            **report,
            "status": "FAIL",
            "classification": "inconsistent_observed_orders",
        }
    p = math.fsum(orders) / len(orders)
    factor = r**p - 1
    fine = ordered[0].value
    correction = -differences[0] / factor
    absolute_gci = 1.25 * abs(differences[0]) / factor
    return {
        **report,
        "status": "PASS",
        "classification": "consistent_asymptotic_screen",
        "extrapolated_value": fine + correction,
        "absolute_GCI_fine": absolute_gci,
        "relative_GCI_fine": absolute_gci / abs(fine) if fine != 0 else None,
        "safety_factor": 1.25,
    }


def quality_summary(*, setup, execution, numerical, experimental):
    """UI/report states: a completed process cannot supply a green CFD result."""
    values = {
        "setup": setup,
        "execution": execution,
        "numerical": numerical,
        "experimental": experimental,
    }
    if any(v not in STATES for v in values.values()):
        raise ValueError("Explicit independent quality states required")
    if any(v == "NOT_APPLICABLE" for v in (setup, execution, numerical)):
        raise ValueError("Setup/execution/numerical states cannot be inapplicable")
    statuses = set(values.values())
    overall = (
        "FAIL"
        if "FAIL" in statuses
        else "UNAVAILABLE"
        if statuses & {"UNAVAILABLE", "NOT_APPLICABLE"}
        else "PASS"
    )
    return {
        **values,
        "overall": overall,
        "success_summary_allowed": all(v == "PASS" for v in values.values()),
        "physical_validation": "not_validated",
    }


@dataclass(frozen=True)
class DomainSizeCase:
    label: str
    outer_scale: float
    values: tuple
    numerical_status: str
    controls_sha256: str

    def __post_init__(self):
        text(self.label, "domain case")
        number(self.outer_scale, "explicit outer-domain scale", 1e-15, 1e15)
        _names(self.values, "domain quantity")
        for row in self.values:
            if len(row) != 2:
                raise ValueError("Domain quantity requires name/value")
            number(row[1], "domain quantity", -1e100, 1e100)
        if self.numerical_status not in STATES:
            raise ValueError("Explicit domain-case numerical status required")
        sha256(self.controls_sha256)


def assess_domain_sensitivity(cases, *, limits, normalization_floor, controls_verified):
    """Compare adjacent increasing domains with fixed declared nearfield controls.

    The controls digest must bind geometry, physics, discretization, nearfield
    mesh/spacing and reference quantities. Matching a caller-provided digest
    alone is not independent proof; verified captured controls are required.
    """
    if type(controls_verified) is not bool:
        raise ValueError("Explicit domain-control evidence flag required")
    number(normalization_floor, "domain quantity scale floor", 1e-15, 1e15)
    _names(limits, "domain sensitivity tolerance")
    for row in limits:
        if len(row) != 2:
            raise ValueError("Domain tolerance requires name/value")
        number(row[1], "domain change tolerance", 1e-15, 1)
    if not isinstance(cases, (list, tuple)) or not 1 <= len(cases) <= 5:
        raise ValueError("One to five bounded domain cases required")
    if any(not isinstance(c, DomainSizeCase) for c in cases):
        raise ValueError("Validated domain cases required")
    if len({c.label for c in cases}) != len(cases):
        raise ValueError("Unique domain case names required")
    ordered = sorted(cases, key=lambda c: c.outer_scale)
    report = {
        "status": "UNAVAILABLE",
        "classification": "insufficient_domains",
        "cases": [c.label for c in ordered],
        "comparisons": [],
        "normalization_floor": normalization_floor,
        "physical_validation": "not_validated",
    }
    if len(cases) < 2:
        return report
    if not controls_verified or len({c.controls_sha256 for c in cases}) != 1:
        return {**report, "classification": "domain_controls_unverified"}
    if any(c.numerical_status != "PASS" for c in cases):
        return {**report, "status": "FAIL", "classification": "unconverged_domain_case"}
    if any(b.outer_scale / a.outer_scale < 1.01 for a, b in zip(ordered, ordered[1:])):
        raise ValueError("Distinct increasing domain scales required")
    required = {name for name, _ in limits}
    if any({name for name, _ in c.values} != required for c in cases):
        raise ValueError("Consistent domain quantities/tolerances required")
    comparisons = []
    for smaller, larger in zip(ordered, ordered[1:]):
        a, b = dict(smaller.values), dict(larger.values)
        for name, limit in limits:
            delta = abs(b[name] - a[name]) / max(normalization_floor, abs(b[name]))
            comparisons.append(
                {
                    "smaller": smaller.label,
                    "larger": larger.label,
                    "quantity": name,
                    "normalized_change": delta,
                    "limit": limit,
                    "status": "PASS" if delta <= limit else "FAIL",
                }
            )
    return {
        **report,
        "classification": "controlled_domain_comparison",
        "status": "PASS" if all(c["status"] == "PASS" for c in comparisons) else "FAIL",
        "comparisons": comparisons,
    }
