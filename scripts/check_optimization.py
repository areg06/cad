#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Constrained bounded grid example with actual preliminary design calculations."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.adapters.design_optimization import run_design


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument(
        "--spans-mm", nargs="+", type=float, default=list(range(800, 1301, 50))
    )
    parser.add_argument("--case-budget", type=int, default=16)
    parser.add_argument("--time-budget-s", type=float, default=30)
    args = parser.parse_args()
    try:
        result = run_design(
            args.directory,
            args.manifest,
            args.template,
            args.spans_mm,
            args.case_budget,
            args.time_budget_s,
        )
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Optimization refused: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
