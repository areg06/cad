#!/usr/bin/env python3
# ruff: noqa: E402 -- portable package/source bootstrap
"""Build/install/inspect/remove a local owned package, diagnose or migrate JSON."""

import argparse
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aeroworkbench.adapters.distribution import (
    build_package,
    inspect_install,
    install_package,
    uninstall_package,
)
from aeroworkbench.adapters.release_diagnostics import (
    migrate_snapshot,
    runtime_diagnostics,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--output", type=Path, required=True)
    install = sub.add_parser("install")
    install.add_argument("--archive", type=Path, required=True)
    install.add_argument("--mod-directory", type=Path, required=True)
    for name in ("inspect", "remove"):
        item = sub.add_parser(name)
        item.add_argument("--target", type=Path, required=True)
    sub.add_parser("diagnose")
    migrate = sub.add_parser("migrate-snapshot")
    migrate.add_argument("--input", type=Path, required=True)
    migrate.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            result = build_package(args.output)
        elif args.command == "install":
            result = {
                "installed": str(install_package(args.archive, args.mod_directory))
            }
        elif args.command == "inspect":
            result = inspect_install(args.target)
        elif args.command == "remove":
            result = uninstall_package(args.target)
        elif args.command == "diagnose":
            result = runtime_diagnostics()
        else:
            result = migrate_snapshot(args.input, args.output)
    except (OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Local package action refused: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
