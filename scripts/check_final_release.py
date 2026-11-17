#!/usr/bin/env python3
"""Guarded fresh installed-host verification of the actual UI-generated project."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI = "tmp/prompt42/gui-01/generated-project/final.FCStd"


def harness():
    spec = importlib.util.spec_from_file_location(
        "final_package_harness", ROOT / "scripts/check_local_package.py"
    )
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    package.ARCHIVE = "releases/0.2.2/AeroWorkbench-0.2.2-local.zip"
    module = package.harness()
    module.MACRO = "tests/freecad/final_release_verify.FCMacro"
    module.CASE_KIND = "actual installed final release independent native verification"
    inputs = (GUI, str(Path(GUI).with_suffix(".awb.json")))
    exports = tuple(
        str(p.relative_to(ROOT))
        for p in sorted(
            (ROOT / "tmp/prompt42/gui-02/generated-project/exports").glob("*")
        )
        if p.is_file()
    )
    module.SOURCES = tuple(
        dict.fromkeys(
            (
                *module.SOURCES,
                "scripts/check_final_release.py",
                module.MACRO,
                *inputs,
                *exports,
            )
        )
    )
    return module


if __name__ == "__main__":
    harness().main()
