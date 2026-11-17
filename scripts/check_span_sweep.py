#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Create/run/cancel/inspect bounded span studies without altering the source CAD."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.adapters.job_store import read_json
from aeroworkbench.adapters.sidecar import read_manifest
from aeroworkbench.adapters.span_sweep import (
    cancel_sweep,
    create_sweep,
    inspect_sweep,
    run_sweep,
)
from aeroworkbench.domain.sweeps import ASSUMPTION, SpanSweep


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--directory", type=Path, required=True)
    create.add_argument("--manifest", type=Path, required=True)
    create.add_argument("--template", type=Path, required=True)
    create.add_argument("--spans-mm", nargs="+", type=float, required=True)
    create.add_argument("--weight-N", type=float, default=25)
    create.add_argument("--speed-m-s", type=float, default=20)
    create.add_argument("--case-budget", type=int, default=4)
    create.add_argument("--time-budget-s", type=float, default=10)
    create.add_argument("--max-power-W", type=float, default=100)
    create.add_argument("--max-wing-loading-N-m2", type=float, default=200)
    create.add_argument("--prior-cost", type=Path)
    for name in ("run", "cancel", "inspect"):
        item = sub.add_parser(name)
        item.add_argument("--directory", type=Path, required=True)
        if name == "run":
            item.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "create":
            manifest = read_manifest(args.manifest)
            template = read_json(args.template)
            template["speeds_m_s"] = [args.speed_m_s]
            template["cg_h"] = [0]
            template["stability"] = None
            template["cl_max"] = None
            template["weight"] = {
                "weight_N": args.weight_N,
                "source": {
                    "kind": "analytic_verification",
                    "reference": "Explicit bounded preliminary span-study input",
                    "qualification": "Chosen study weight, not measured aircraft mass",
                },
            }
            spec = SpanSweep.from_dict(
                {
                    "schema_version": 1,
                    "source_manifest": manifest.to_dict(),
                    "analysis_template": template,
                    "spans_mm": args.spans_mm,
                    "case_budget": args.case_budget,
                    "time_budget_s": args.time_budget_s,
                    "model_assumption": ASSUMPTION,
                    "constraints": {
                        "required_lift_N": args.weight_N,
                        "max_shaft_power_W": args.max_power_W,
                        "max_wing_loading_N_m2": args.max_wing_loading_N_m2,
                    },
                }
            )
            result = create_sweep(args.directory, spec, args.manifest, args.prior_cost)
        elif args.command == "run":
            result = run_sweep(args.directory, args.resume)
        elif args.command == "cancel":
            cancel_sweep(args.directory)
            result = {"status": "cancel_requested"}
        else:
            result = inspect_sweep(args.directory)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Span study refused: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 2 if args.command == "run" and result["status"] != "complete" else 0


if __name__ == "__main__":
    sys.exit(main())
