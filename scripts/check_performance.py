#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap
"""Save/replay bounded preliminary algebra; never launches a solver or host."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.adapters.preliminary_study import (
    load_study,
    read_inputs,
    save_study,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    save = sub.add_parser("evaluate")
    save.add_argument("--inputs", type=Path, required=True)
    save.add_argument("--directory", type=Path, required=True)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("--directory", type=Path, required=True)
    inspect.add_argument("--current", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "evaluate":
            data = save_study(args.directory, read_inputs(args.inputs))
        else:
            current = read_inputs(args.current) if args.current else None
            data = load_study(args.directory, current)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Preliminary study refused: {exc}\n")
    print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
