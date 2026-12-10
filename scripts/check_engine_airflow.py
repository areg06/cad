#!/usr/bin/env python3
"""Reuse the bounded native motion runner for engine air-path/section checks."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    spec = importlib.util.spec_from_file_location(
        "airflow_runner", ROOT / "scripts/check_engine_motion.py"
    )
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    old_harness, old_plan = runner.harness, runner.plan

    def harness():
        h = old_harness()
        h.MACRO = "tests/freecad/engine_airflow.FCMacro"
        h.SOURCES = tuple(
            sorted({*h.SOURCES, h.MACRO, "scripts/check_engine_airflow.py"})
        )
        return h

    def plan(h, host):
        data = old_plan(h, host)
        data["kind"] = (
            "native air paths and measured aerodynamic screening; CFD not run"
        )
        return data

    runner.harness = harness
    runner.plan = plan
    return runner.main()


if __name__ == "__main__":
    raise SystemExit(main())
