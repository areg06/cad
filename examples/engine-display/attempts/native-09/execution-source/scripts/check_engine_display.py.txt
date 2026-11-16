#!/usr/bin/env python3
"""Use the shared isolated native assembly harness for the static display gate."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA_SOURCES = (
    "src/aeroworkbench/domain/engine_display.py",
    "src/aeroworkbench/domain/recipes.py",
    "src/aeroworkbench/domain/printing.py",
    "src/aeroworkbench/domain/export_validation.py",
    "src/aeroworkbench/commands/engine_display.py",
    "src/aeroworkbench/commands/exporting.py",
    "src/aeroworkbench/adapters/freecad/engine_display.py",
    "src/aeroworkbench/adapters/freecad/engine_display_panel.py",
    "src/aeroworkbench/adapters/freecad/recipes.py",
    "src/aeroworkbench/adapters/freecad/exporting.py",
    "src/aeroworkbench/adapters/export_files.py",
    "src/aeroworkbench/adapters/runtime_state.py",
    "tests/freecad/engine_display.FCMacro",
    "scripts/check_engine_display.py",
    "benchmarks/engine-display/selection.json",
    "benchmarks/engine-display/api-integration-review.json",
    "benchmarks/engine-display/source-receipts.json",
    "benchmarks/engine-display/angle-api-observation.json",
    "benchmarks/engine-display/resource-admission-deferral.json",
    "benchmarks/engine-display/constraint-api.json",
    "benchmarks/engine-display/expression-api-observation.json",
    "benchmarks/engine-display/export-root-guard.json",
)


def harness():
    spec = importlib.util.spec_from_file_location(
        "engine_display_native_harness", ROOT / "scripts/check_assemblies.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.SOURCES = tuple(dict.fromkeys((*module.SOURCES, *EXTRA_SOURCES)))
    module.MACRO = "tests/freecad/engine_display.FCMacro"
    module.CASE_KIND = "prospective non-operating static display native verification"
    module.POLICY = {
        **module.POLICY,
        "sampled_memory_stop_bytes": 512 * 1024 * 1024,
        "prelaunch_wait_s": 30,
    }
    return module


if __name__ == "__main__":
    harness().main()
