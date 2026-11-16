#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Inspect explicit engine selection; no solver, host, filesystem writes or defaults."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.domain.engine_requirements import (
    EngineSelection,
    EngineSelectionReport,
)
from aeroworkbench.domain.manifest import decode_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.selection.open("rb") as stream:
            data = stream.read(16385)
        if len(data) > 16384:
            raise ValueError("Engine selection exceeds16KiB boundary")
        selection = EngineSelection.from_dict(decode_json(data.decode("utf-8")))
        report = EngineSelectionReport(selection).to_dict()
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"Engine requirements refused: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 2 if report["advanced_physics_status"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
