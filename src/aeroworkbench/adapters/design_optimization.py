"""Constrained discrete design study around the benchmarked preliminary calculator."""

import copy
import hashlib
import math
import subprocess
import sys
import time
from decimal import Decimal, localcontext
from pathlib import Path

from aeroworkbench.domain.manifest import Manifest
from aeroworkbench.domain.optimization import DesignVariable, constrained_enumeration
from aeroworkbench.domain.sweeps import ASSUMPTION, SpanSweep
from aeroworkbench.domain.validation import integer, number

from .job_store import read_json, write_json
from .span_sweep import ROOT, create_sweep, inspect_sweep, run_sweep
from .span_sweep import SOURCES as SWEEP_SOURCES

SOURCES = (
    *SWEEP_SOURCES,
    "src/aeroworkbench/domain/optimization.py",
    "src/aeroworkbench/adapters/design_optimization.py",
    "scripts/check_optimization.py",
)


def implementation():
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in SOURCES}


def known_answer():
    variable = DesignVariable("x", "1", 0, 1, (0, 0.25, 0.5, 0.75, 1))
    result = constrained_enumeration(
        variable,
        lambda x: {
            "objective": (x - 0.3) ** 2,
            "objective_unit": "1",
            "margins": {
                "x_minimum": {"value": x - 0.5, "unit": "1", "arithmetic_tolerance": 0}
            },
            "provenance": "Constructed f=(x-.3)^2, x>=.5; exact constrained optimum.5",
        },
        case_budget=5,
    )
    if result["status"] != "GRID_COMPLETE" or result["selected"]["value"] != 0.5:
        raise ValueError("Independent known-answer optimization failed")
    return result


def run_design(
    directory, manifest_path, template_path, spans, case_budget=16, time_budget_s=30
):
    integer(case_budget, "total actual analysis budget", 1, 16)
    number(time_budget_s, "total design wall budget", 1, 60)
    variable = DesignVariable("span", "mm", 800, 1300, tuple(spans))
    unique = tuple(dict.fromkeys(spans))
    if len(unique) + 4 > case_budget:
        raise ValueError(
            "Budget must include3pilot cases, grid and1independent evaluation"
        )
    started = time.monotonic()
    source_before = implementation()
    directory = Path(directory).absolute()
    if directory.is_symlink() or directory.exists():
        raise ValueError("Fresh optimization directory required")
    with Path(manifest_path).open("rb") as stream:
        manifest_raw = stream.read(2_000_001)
    if len(manifest_raw) > 2_000_000:
        raise ValueError("Source manifest exceeds2MB")
    manifest = Manifest.from_json(manifest_raw.decode())
    template = read_json(template_path)
    template["weight"] = {
        "weight_N": 25,
        "source": {
            "kind": "analytic_verification",
            "reference": "Explicit study input",
            "qualification": "Chosen25N load, not measured aircraft weight",
        },
    }
    template.update(speeds_m_s=[20], cg_h=[0], stability=None, cl_max=None)
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir(mode=0o700)
    # Publish this proof before running any actual design analysis.
    write_json(directory / "known-answer.json", known_answer())

    def spec(values, budget):
        remaining = time_budget_s - (time.monotonic() - started)
        if remaining < 0.05:
            raise ValueError("Optimization wall budget exhausted")
        return SpanSweep.from_dict(
            {
                "schema_version": 1,
                "source_manifest": manifest.to_dict(),
                "analysis_template": copy.deepcopy(template),
                "spans_mm": list(values),
                "case_budget": budget,
                "time_budget_s": min(10, remaining),
                "model_assumption": ASSUMPTION,
                "constraints": {
                    "required_lift_N": 25,
                    "max_shaft_power_W": 100,
                    "max_wing_loading_N_m2": 170,
                },
            }
        )

    pilot = directory / "pilot"
    create_sweep(pilot, spec((800, 1000, 1200), 3), manifest_path)
    pilot_result = run_sweep(pilot)
    if pilot_result["status"] != "complete":
        raise ValueError("Measured design pilot incomplete")
    grid = directory / "grid"
    create_sweep(grid, spec(unique, len(unique)), manifest_path, prior_cost=pilot)
    actual = run_sweep(grid)
    if actual["status"] != "complete":
        raise ValueError("Design grid incomplete within budget")
    actual = inspect_sweep(grid)
    points = {point["span_mm"]: point for point in actual["points"]}

    def evaluate(span):
        point = points[span]
        if point["status"] != "completed" or point["metrics"] is None:
            raise ValueError("Failed or unavailable saved candidate analysis")
        m = point["metrics"]
        raw = read_json(
            grid
            / "cases"
            / point["fingerprint"]
            / point["attempt"]
            / "study/results.json"
        )
        prediction = raw["studies"]["level_balance"]["points"][0]["prediction"]
        return {
            "objective": m["shaft_power_required_W"],
            "objective_unit": "W",
            "margins": {
                "required_lift": {
                    "value": m["lift_N"] - 25,
                    "unit": "N",
                    "arithmetic_tolerance": 1e-9,
                },
                "available_power": {
                    "value": 100 - m["shaft_power_required_W"],
                    "unit": "W",
                    "arithmetic_tolerance": 0,
                },
                "propulsion_power": {
                    "value": prediction["shaft_power_available_W"]
                    - m["shaft_power_required_W"],
                    "unit": "W",
                    "arithmetic_tolerance": 0,
                },
                "wing_loading": {
                    "value": 170 - m["wing_loading_N_m2"],
                    "unit": "N/m^2",
                    "arithmetic_tolerance": 0,
                },
            },
            "provenance": point["fingerprint"],
        }

    result = constrained_enumeration(
        variable, evaluate, len(unique), objective_unit="W"
    )
    if result["status"] != "GRID_COMPLETE" or result["selected"] is None:
        raise ValueError("No completed feasible discrete solution")
    selected = points[result["selected"]["value"]]
    selected_case = grid / "cases" / selected["fingerprint"]
    inputs = selected_case / "performance-inputs.json"
    remaining = time_budget_s - (time.monotonic() - started)
    if remaining <= 0:
        raise ValueError("No independent-evaluation time remaining")
    reevaluation = directory / "independent-study"
    checked = subprocess.run(
        [
            sys.executable,
            "-B",
            str(ROOT / "scripts/check_performance.py"),
            "evaluate",
            "--inputs",
            str(inputs),
            "--directory",
            str(reevaluation),
        ],
        capture_output=True,
        text=True,
        timeout=min(5, remaining),
    )
    (directory / "independent.stdout.json").write_text(checked.stdout)
    (directory / "independent.stderr.txt").write_text(checked.stderr)
    if checked.returncode != 0:
        raise ValueError("Independent design calculation failed")
    data = read_json(inputs)
    saved = read_json(reevaluation / "results.json")
    measured = saved["studies"]["level_balance"]["points"][0]["prediction"][
        "shaft_power_required_W"
    ]
    with localcontext() as context:
        context.prec = 50

        def dec(value):
            return Decimal(str(value))

        weight = dec(data["weight"]["weight_N"])
        speed = dec(data["speeds_m_s"][0])
        q = dec(data["atmosphere"]["density_kg_m3"]) * speed**2 / 2
        area = dec(data["geometry"]["area_m2"])
        cl = weight / (q * area)
        cd0, k = (dec(data["aerodynamics"][key]) for key in ("CD0", "k"))
        rows = data["propulsion"]["points"]
        for first, second in zip(rows, rows[1:]):
            low, high = dec(first["speed_m_s"]), dec(second["speed_m_s"])
            if low <= speed <= high:
                t = (speed - low) / (high - low)
                eta = dec(first["efficiency"]) + t * (
                    dec(second["efficiency"]) - dec(first["efficiency"])
                )
                break
        else:
            raise ValueError("Independent propulsion interpolation unavailable")
        independent = weight * (cd0 / cl + k * cl) * speed / eta
        # Continuous optimum is an analytic comparison, not the selected CAD design.
        continuous_area = weight / q * (k / cd0).sqrt()
    if not math.isclose(measured, float(independent), rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError("Independent high-precision power comparison failed")
    if not math.isclose(measured, result["selected"]["objective"], rel_tol=1e-12):
        raise ValueError("Selected point failed independent re-evaluation")
    if Path(manifest_path).read_bytes() != manifest_raw:
        raise ValueError("Original source changed during optimization")
    result.update(
        independent_evaluation={
            "shaft_power_W": measured,
            "decimal50_power_W": str(independent),
            "analytic_continuous_area_comparison_m2": str(continuous_area),
            "comparison_passed": True,
        },
        actual_analysis_attempts=pilot_result["attempts_used"]
        + actual["attempts_used"]
        + 1,
        actual_elapsed_s=time.monotonic() - started,
        source_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
        selected_candidate_project=str(
            (selected_case / "candidate-project.json").relative_to(directory)
        ),
        source_geometry_replaced=False,
        assumption="Assigned analytic coefficients; no new aero polar/native BREP",
    )
    if (
        result["actual_analysis_attempts"] > case_budget
        or result["actual_elapsed_s"] > time_budget_s
    ):
        raise ValueError("Cumulative analysis case budget exceeded")
    result["verified_grid_context"] = inspect_sweep(grid)["context"]
    if implementation() != source_before:
        raise ValueError("Optimization implementation changed; no acceptance")
    result["implementation_sha256"] = source_before
    write_json(directory / "optimization.json", result)
    return result
