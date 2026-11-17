"""Small derivative-free constrained enumeration over explicit bounded candidates."""

import time
from dataclasses import asdict, dataclass

from .validation import fields, integer, number, text

METHOD = "stdlib.constrained_discrete_enumeration/1"


@dataclass(frozen=True)
class DesignVariable:
    name: str
    unit: str
    lower: float
    upper: float
    candidates: tuple

    def __post_init__(self):
        text(self.name, "design variable")
        if self.unit not in ("mm", "1"):
            raise ValueError("Explicit supported design-variable unit required")
        number(self.lower, "lower bound")
        number(self.upper, "upper bound")
        if self.lower >= self.upper:
            raise ValueError("Ordered distinct variable bounds required")
        if (
            not isinstance(self.candidates, tuple)
            or not 1 <= len(self.candidates) <= 16
        ):
            raise ValueError("Explicit tuple of1..16 candidates required")
        for candidate in self.candidates:
            number(candidate, "candidate", self.lower, self.upper)


def constrained_enumeration(
    variable, evaluate, case_budget=16, time_budget_s=5, objective_unit="1"
):
    """Evaluate a trusted bounded scalar/read-only callback; heavy work stays outside.

    Actual design analyses use the separately supervised sweep, not this callback.
    No derivative or continuous/global convergence claim follows from enumeration.
    """
    if not isinstance(variable, DesignVariable):
        raise TypeError("Validated DesignVariable required")
    integer(case_budget, "selection evaluation budget", 1, 16)
    number(time_budget_s, "selection active budget", 0.001, 10)
    if objective_unit not in ("1", "W"):
        raise ValueError("Explicit supported objective unit required")
    started = time.monotonic()
    points = []
    status = "GRID_COMPLETE"
    for value in dict.fromkeys(variable.candidates):
        if len(points) >= case_budget or time.monotonic() - started >= time_budget_s:
            status = "BUDGET_EXHAUSTED"
            break
        point = {"value": value, "status": "FAILED"}
        try:
            data = fields(
                evaluate(value),
                ("objective", "objective_unit", "margins", "provenance"),
                "objective evaluation",
            )
            number(data["objective"], "objective")
            if data["objective_unit"] != objective_unit:
                raise ValueError("Objective unit differs between candidates")
            text(data["provenance"], "evaluation provenance")
            margins = data["margins"]
            if not isinstance(margins, dict) or not 1 <= len(margins) <= 8:
                raise ValueError("Explicit named constraint margins required")
            feasible = True
            for name, margin in margins.items():
                text(name, "constraint name")
                fields(margin, ("value", "unit", "arithmetic_tolerance"), "margin")
                number(margin["value"], name)
                tolerance = number(margin["arithmetic_tolerance"], "tolerance", 0, 1e-6)
                if margin["unit"] not in ("1", "N", "W", "N/m^2"):
                    raise ValueError("Supported constraint unit required")
                feasible = feasible and margin["value"] >= -tolerance
            point.update(status="EVALUATED", feasible=feasible, **data)
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            point["error"] = str(exc)[:1000]
        points.append(point)
        if time.monotonic() - started >= time_budget_s:
            status = "BUDGET_EXHAUSTED"
            break
    accepted = [p for p in points if p["status"] == "EVALUATED" and p["feasible"]]
    selected = (
        min(accepted, key=lambda p: (p["objective"], p["value"])) if accepted else None
    )
    return {
        "method": METHOD,
        "status": status,
        "design_variable": asdict(variable),
        "objective_direction": "minimize",
        "objective_unit": objective_unit,
        "points": points,
        "selected": selected,
        "evaluations": len(points),
        "elapsed_s": time.monotonic() - started,
        "claim": "best feasible evaluated candidate only",
        "continuous_or_global_optimum_established": False,
        "physical_validation": "not_validated",
    }
