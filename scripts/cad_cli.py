"""Supported terminal CAD commands: guarded private bridge, never raw host code."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.local_bridge import (  # noqa: E402
    PROTOCOL_VERSION,
    call_local,
    error_result,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", type=Path, required=True)
    parser.add_argument("--timeout-ms", type=int, default=10000)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("state", help="Inspect active project/session/revision")
    for operation in ("set", "measure", "undo"):
        command = commands.add_parser(operation)
        command.add_argument("--session", required=True)
        command.add_argument("--revision", required=True)
        if operation != "undo":
            command.add_argument("--object", required=True)
        if operation == "set":
            command.add_argument(
                "--parameter",
                required=True,
                choices=(
                    "total_span_mm",
                    "root_chord_mm",
                    "tip_chord_mm",
                    "sweep_deg",
                    "dihedral_deg",
                    "twist_deg",
                ),
            )
            command.add_argument("--value", required=True, type=float)
            command.add_argument("--unit", required=True, choices=("mm", "deg"))
            command.add_argument("--discard-redo", action="store_true")
    args = parser.parse_args()
    method = {
        "state": "get_project_state",
        "set": "set_parameter",
        "measure": "measure_object",
        "undo": "undo_transaction",
    }[args.command]
    arguments = {"expected_revision": getattr(args, "revision", None)}
    if args.command in ("set", "measure"):
        arguments["object_id"] = args.object
    if args.command == "set":
        arguments.update(
            parameter=args.parameter,
            value=args.value,
            unit=args.unit,
            discard_redo=args.discard_redo,
        )
    try:
        result = call_local(
            args.endpoint,
            method,
            arguments,
            getattr(args, "session", None),
            args.timeout_ms,
        )
    except ValueError:
        result = {
            "document_session_id": None,
            "request_id": None,
            "version": PROTOCOL_VERSION,
            **error_result(
                method, "invalid_request", "Invalid supported command input"
            ),
        }
    print(json.dumps(result, allow_nan=False))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
