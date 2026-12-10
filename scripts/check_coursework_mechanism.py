#!/usr/bin/env python3
"""Source-pinned sequential native solid/cycle/mesh/fresh-reopen checks."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def harness():
    spec = importlib.util.spec_from_file_location(
        "coursework_native_harness", ROOT / "scripts/check_assemblies.py"
    )
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    h.MACRO = "tests/freecad/coursework_mechanism.FCMacro"
    h.SOURCES = tuple(
        sorted(
            {
                *h.SOURCES,
                *(str(p.relative_to(ROOT)) for p in (ROOT / "src").rglob("*.py")),
                h.MACRO,
                "scripts/check_coursework_mechanism.py",
                "projects/coursework-variant1/source-reference.json",
            }
        )
    )
    h.CASE_KIND = "actual Variant1 six-link kit; sampled cycle; physical fit PENDING"
    h.POLICY = {**h.POLICY, "prelaunch_wait_s": 30}
    return h


if __name__ == "__main__":
    harness().main()
