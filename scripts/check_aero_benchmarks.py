"""Run SHA-pinned aerodynamic regression criteria, serial real local workers."""
# ruff: noqa: E402 -- source bootstrap before imports

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.aero_benchmarks import (
    compare_values,
    invariants,
    native_values,
)
from aeroworkbench.adapters.analysis_results import load_study
from aeroworkbench.adapters.openvsp import FILES, VspDistribution, inspect_distribution
from aeroworkbench.adapters.xfoil import inspect_binary
from aeroworkbench.domain.jobs import JobSpec
from aeroworkbench.domain.manifest import decode_json, portable_path
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.manager import JobManager


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite", type=Path, default=ROOT / "benchmarks/aerodynamics/suite.json"
    )
    parser.add_argument("--suite-sha256", required=True)
    parser.add_argument("--worker-python", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--examples", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    raw = args.suite.read_bytes()
    if len(raw) > 131072 or hashlib.sha256(raw).hexdigest() != args.suite_sha256:
        raise SystemExit(
            "Suite differs from explicitly preregistered SHA; no solver launched"
        )
    suite = decode_json(raw.decode())
    if (
        suite["schema_version"] != 1
        or len(suite["cases"]) != 3
        or {c["id"] for c in suite["cases"]}
        != {"symmetric-0012", "lifting-4412", "finite-wing"}
    ):
        raise SystemExit("Unsupported benchmark suite")
    work = args.work_dir.absolute()
    work.mkdir(parents=True, exist_ok=False)
    args.examples.mkdir(parents=True, exist_ok=False)
    (work / "suite.json").write_bytes(raw)
    report = {
        "status": "FAIL",
        "kind": "actual local numerical regression; other evidence categories separate",
        "suite_id": suite["id"],
        "suite_sha256": args.suite_sha256,
        "suite_registration": suite["pre_registered_utc"],
        "execution_code_git_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip(),
        "cases": [],
        "categories": suite["categories"],
        "physical_validation": "not_validated",
        "engineering_validity": "not_established",
        "working_tree_modified": bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            ).stdout
        ),
        "execution_source_sha256": {
            name: checksum(ROOT / name)
            for name in (
                "scripts/check_aero_benchmarks.py",
                "src/aeroworkbench/adapters/aero_benchmarks.py",
                "src/aeroworkbench/adapters/analysis_results.py",
                "src/aeroworkbench/adapters/xfoil.py",
                "src/aeroworkbench/adapters/openvsp.py",
                "src/aeroworkbench/workers/manager.py",
                "src/aeroworkbench/workers/xfoil.py",
                "src/aeroworkbench/workers/openvsp.py",
            )
        },
    }
    prepared, adapters = [], {}
    for case in suite["cases"]:
        item = {"id": case["id"], "status": "FAIL", "scope": case["scope"]}
        report["cases"].append(item)
        try:
            baseline = ROOT / portable_path(case["baseline_directory"])
            if (
                checksum(baseline / "spec.json") != case["baseline_spec_sha256"]
                or checksum(baseline / "result.json") != case["baseline_receipt_sha256"]
            ):
                raise ValueError("Frozen original case/spec/receipt changed")
            study = load_study(baseline)
            if study.error or not study.data:
                raise ValueError("Original accepted study incomplete: " + study.error)
            spec = JobSpec.from_dict(case["frozen_spec"])
            if spec.to_dict() != study.spec.to_dict():
                raise ValueError("Frozen physical/version spec differs from original")
            if not args.worker_python.is_file() or not os.access(
                args.worker_python, os.X_OK
            ):
                raise FileNotFoundError("Compatible worker Python is unavailable")
            if spec.adapter_id not in adapters:
                settings = spec.to_dict()["settings"]
                if spec.adapter_id == "xfoil.isolated2d":
                    binary = Path(settings["binary"]["path"])
                    if not binary.is_file() or not os.access(binary, os.X_OK):
                        raise FileNotFoundError(
                            "Compatible XFOIL binary is unavailable"
                        )
                    dependency = inspect_binary(binary, work / "probe-xfoil")
                else:
                    dependency = VspDistribution(**settings["distribution"])
                    if any(
                        not (Path(dependency.root) / path).is_file()
                        for path in FILES.values()
                    ):
                        raise FileNotFoundError(
                            "Compatible OpenVSP/VSPAERO distribution is unavailable"
                        )
                    dependency, probe = inspect_distribution(
                        Path(dependency.root),
                        args.worker_python,
                        work / "probe-openvsp",
                    )
                    item["dependency_probe"] = probe
                adapters[spec.adapter_id] = dependency.adapter
            adapters[spec.adapter_id].validate_spec(spec)
            prepared.append((case, spec, baseline, item))
            item["status"] = "PENDING"
        except FileNotFoundError as exc:
            item.update(status="PENDING", reason=str(exc))
        except (ValueError, OSError, KeyError, TypeError) as exc:
            item.update(status="FAIL", reason=str(exc))
    manager = None
    try:
        if prepared:
            manager = JobManager(
                work / "jobs",
                worker_python=args.worker_python.absolute(),
                adapters=tuple(adapters.values()),
            )
        for case, original, baseline, item in prepared:
            try:
                spec = replace(original, id=new_id(), case_id=new_id())
                manager.submit(
                    spec, {i.name: baseline / "inputs" / i.name for i in spec.inputs}
                )
                record = manager.wait(spec.id, spec.timeout_s + 10)
                item.update(
                    job_id=spec.id,
                    execution_state=record["state"],
                    execution_reason=record["reason"],
                )
                if record["state"] != "completed":
                    raise ValueError(
                        "Real worker did not complete; raw outcome retained"
                    )
                output = args.examples / case["id"]
                shutil.copytree(manager.store.root / spec.id, output)
                actual = load_study(output)
                if actual.error or not actual.data:
                    raise ValueError(actual.error or "No accepted real data")
                observed = {v["name"]: v["value"] for v in actual.result["values"]}
                native, polar = native_values(actual)
                raw_agrees = native == observed
                regression = compare_values(
                    case["expected_values"], observed, case["tolerances"]
                )
                units_signs = invariants(case["id"], actual, polar)
                quality_matches = (
                    actual.result["numerical_checks"]["status"]
                    == case["baseline_numerical_status"]
                )
                item.update(
                    regression=regression,
                    independent_native_text_agreement=raw_agrees,
                    units_and_signs=units_signs,
                    numerical_status_matches_baseline=quality_matches,
                    numerical_checks=actual.result["numerical_checks"],
                    execution=actual.result["execution"],
                    solver_data_execution=actual.data.get(
                        "execution", actual.data.get("native_solver_execution")
                    ),
                    example_directory=str(output.absolute()),
                    input_geometry=spec.to_dict()["geometry"],
                )
                if case["id"] == "lifting-4412":
                    reference = suite["historical_example"]
                    point = next(p for p in polar if p["AoA"] == reference["alpha_deg"])
                    historical = {
                        key: {
                            "reference": reference[key],
                            "actual": point[key],
                            "signed_difference": point[key] - reference[key],
                            "absolute_tolerance": reference["absolute_tolerances"][key],
                            "status": "PASS"
                            if abs(point[key] - reference[key])
                            <= reference["absolute_tolerances"][key]
                            else "FAIL",
                        }
                        for key in ("cl", "cd")
                    }
                    item["qualified_historical_same_code_example"] = historical
                item["status"] = (
                    "PASS"
                    if raw_agrees
                    and quality_matches
                    and regression["status"] == units_signs["status"] == "PASS"
                    else "FAIL"
                )
            except (ValueError, OSError, KeyError, TypeError, StopIteration) as exc:
                item.update(status="FAIL", reason=str(exc))
    finally:
        if manager is not None:
            manager.close()
    if checksum(args.suite) != args.suite_sha256:
        report["criteria_changed_during_run"] = True
        report["status"] = "FAIL"
    else:
        states = [c["status"] for c in report["cases"]]
        report["status"] = (
            "FAIL" if "FAIL" in states else "PENDING" if "PENDING" in states else "PASS"
        )
    report["categories"]["numerical_regression"] = {
        "status": report["status"],
        "case_statuses": {c["id"]: c["status"] for c in report["cases"]},
    }
    report["gate_qualification"] = (
        "Numerical-suite outcome only; code-to-code and experimental checks "
        "remain PENDING"
    )
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "status": report["status"],
                "cases": {c["id"]: c["status"] for c in report["cases"]},
                "categories": report["categories"],
            },
            indent=2,
        )
    )
    if report["status"] != "PASS":
        raise SystemExit(2 if report["status"] == "PENDING" else 1)


if __name__ == "__main__":
    main()
