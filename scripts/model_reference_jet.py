#!/usr/bin/env python3
"""Prospective guarded native create/reopen/export of the CFM56-7B study."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def harness():
    spec = importlib.util.spec_from_file_location(
        "reference_jet_harness", ROOT / "scripts/check_assemblies.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.MACRO = "projects/cfm56-7b/build_native.FCMacro"
    module.SOURCES = (
        "scripts/model_reference_jet.py",
        module.MACRO,
        "projects/cfm56-7b/cfm56_build.py",
        "projects/cfm56-7b/cfm56_layout.py",
        "projects/cfm56-7b/sources.json",
        "projects/cfm56-7b/README.md",
        "scripts/check_assemblies.py",
        "scripts/check_structural_beam.py",
        "scripts/freecad_ui_profile.py",
        "src/aeroworkbench/adapters/freecad/host.py",
        "src/aeroworkbench/adapters/process_metrics.py",
        "src/aeroworkbench/adapters/simulation_process.py",
    )
    module.CASE_KIND = "prospective CFM56-7B schematic reference native model"
    module.POLICY = {**module.POLICY, "prelaunch_wait_s": 30}
    return module


if __name__ == "__main__":
    harness().main()
