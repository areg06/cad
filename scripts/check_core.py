"""Run portable tests and retain observed, machine-readable results."""

import argparse
import json
import platform
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class ObservedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.observed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.observed.append({"test": test.id(), "status": "PASS"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-dir", type=Path, default=ROOT / "tests")
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.discover(str(args.test_dir), args.pattern)
    started = time.monotonic()
    result = unittest.TextTestRunner(verbosity=1, resultclass=ObservedResult).run(suite)
    observed = result.observed
    for status, items in (
        ("FAIL", result.failures),
        ("ERROR", result.errors),
        ("SKIPPED", result.skipped),
    ):
        observed.extend(
            {"test": test.id(), "status": status, "detail": detail}
            for test, detail in items
        )
    report = {
        "status": "PASS" if result.wasSuccessful() and result.testsRun else "FAIL",
        "kind": (
            "automated portable contracts, filesystem, lifecycle and mathematical "
            "process tests; no live native solver claim"
        ),
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "elapsed_s": time.monotonic() - started,
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "tests": observed,
        "job_test_qualifications": [
            "SYNTHETIC external workers test process lifecycle, not physics",
            "Context write failure is injected with unittest.mock.patch",
            "Publication cancellation injects a deterministic scheduling boundary",
            "Controller death and adapter crash use actual os._exit",
            "Sweep/optimization tests use actual preliminary mathematical children",
            "Native CAD, solvers, GUI and physical tests require separate evidence",
        ],
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
