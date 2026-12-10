#!/usr/bin/env python3
"""Source-pinned native engine/tool acceptance using the shared serial harness."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def harness():
    spec = importlib.util.spec_from_file_location(
        "engine_schematic_harness", ROOT / "scripts/check_assemblies.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.MACRO = "tests/freecad/engine_schematic.FCMacro"
    module.SOURCES = tuple(
        sorted(
            {
                *module.SOURCES,
                module.MACRO,
                "scripts/check_engine_schematic.py",
                "src/aeroworkbench/domain/cfm56.py",
                "src/aeroworkbench/domain/recipes.py",
                "src/aeroworkbench/adapters/freecad/engine_schematic.py",
                "src/aeroworkbench/adapters/freecad/recipes.py",
                "src/aeroworkbench/adapters/freecad/bridge.py",
                "src/aeroworkbench/adapters/freecad/durability.py",
                "src/aeroworkbench/adapters/freecad/inspection.py",
                "src/aeroworkbench/adapters/freecad/editing.py",
                "src/aeroworkbench/adapters/local_bridge.py",
            }
        )
    )
    module.CASE_KIND = (
        "prospective actual CFM56-5B managed schematic/bridge/clone/Undo/reopen"
    )
    module.POLICY = {**module.POLICY, "prelaunch_wait_s": 30}
    return module


if __name__ == "__main__":
    harness().main()
