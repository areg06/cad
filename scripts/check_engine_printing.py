#!/usr/bin/env python3
"""Source-pinned native roots/slots and separately printable prototype checks."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def harness():
    spec = importlib.util.spec_from_file_location(
        "engine_print_harness", ROOT / "scripts/check_assemblies.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.MACRO = "tests/freecad/engine_printing.FCMacro"
    module.SOURCES = tuple(
        sorted(
            {
                *module.SOURCES,
                *(str(p.relative_to(ROOT)) for p in (ROOT / "src").rglob("*.py")),
                module.MACRO,
                "scripts/check_engine_printing.py",
                "src/aeroworkbench/domain/engine_printing.py",
                "src/aeroworkbench/adapters/freecad/engine_print_geometry.py",
                "src/aeroworkbench/adapters/freecad/print_geometry.py",
                "src/aeroworkbench/adapters/freecad/exporting.py",
            }
        )
    )
    module.CASE_KIND = "original modular FDM engine kit; physical tests unrun"
    module.POLICY = {**module.POLICY, "prelaunch_wait_s": 30}
    return module


if __name__ == "__main__":
    harness().main()
