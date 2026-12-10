#!/usr/bin/env python3
"""Native Qt/Coin linkage preview proof with source-pinned assembly and reopen."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    spec = importlib.util.spec_from_file_location(
        "coursework_gui_runner", ROOT / "scripts/check_engine_motion.py"
    )
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    old_harness = runner.harness

    def harness():
        h = old_harness()
        h.MACRO = "tests/freecad/coursework_motion.FCMacro"
        h.SOURCES = tuple(
            sorted(
                {
                    *h.SOURCES,
                    h.MACRO,
                    "scripts/check_coursework_motion.py",
                    "scripts/open_coursework_mechanism.py",
                    "scripts/open_workspace.py",
                    "freecad/launch_workspace.FCMacro",
                    "projects/coursework-variant1/print-kit-v2/Open-3D.FCMacro",
                }
            )
        )
        return h

    def plan(h, host):
        data = h.plan(host)
        data["kind"] = "native GUI API Variant1 linked motion; physical fit PENDING"
        data["phases"] = ["gui", "reopen"]
        path = "projects/coursework-variant1/print-kit-v2/Variant1-assembly.FCStd"
        data["input_model"] = {"path": path, "sha256": h.digest(ROOT / path)}
        return data

    runner.harness, runner.plan = harness, plan
    return runner.main()


if __name__ == "__main__":
    raise SystemExit(main())
