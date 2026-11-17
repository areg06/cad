#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Evaluate one ideal-cycle reference; no CAD, solver install or real engine."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.domain.gas_turbine import IdealBraytonInputs, evaluate_ideal_brayton
from aeroworkbench.domain.manifest import decode_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.inputs.open("rb") as stream:
            raw = stream.read(32769)
        if len(raw) > 32768:
            raise ValueError("Ideal-cycle input exceeds32KiB")
        inputs = IdealBraytonInputs.from_dict(decode_json(raw.decode("utf-8")))
        result = evaluate_ideal_brayton(inputs).to_dict()
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        parser.exit(1, f"Ideal cycle refused: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
