"""Actual local runner/transport fixture using XFOIL; remote remains unverified."""
# ruff: noqa: E402 -- source bootstrap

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
from aeroworkbench.adapters.aero_benchmarks import native_values
from aeroworkbench.adapters.analysis_results import load_study
from aeroworkbench.adapters.job_bundles import (
    accept_result_bundle,
    copy_bundle,
    create_job_bundle,
    verify_bundle,
)
from aeroworkbench.domain.validation import new_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--examples", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    work = args.work_dir.absolute()
    work.mkdir(parents=True, exist_ok=False)
    args.examples.mkdir(parents=True, exist_ok=False)
    source = load_study(ROOT / "examples/aerodynamic-benchmarks/symmetric-0012")
    assert source.data and not source.error
    spec = replace(source.spec, id=new_id(), case_id=new_id())
    bundle = create_job_bundle(
        spec,
        {i.name: source.directory / "inputs" / i.name for i in spec.inputs},
        work / "client-request",
        source_job_id=source.spec.id,
    )
    report = {
        "status": "FAIL",
        "kind": (
            "actual XFOIL job through documented runner on LOCAL fixture; "
            "no remote host"
        ),
        "remote_operation": "UNVERIFIED",
        "network_calls": 0,
        "paid_execution": "disabled",
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "geometry": spec.to_dict()["geometry"],
        "request_bundle_sha256": bundle["sha256"],
    }
    received = work / "worker-received"
    interrupted = copy_bundle(
        Path(bundle["directory"]), received, bundle["sha256"], byte_budget=257
    )
    assert (
        interrupted["transfer"] == "incomplete"
        and interrupted["worker_state"] == "unknown"
    )
    assert (
        copy_bundle(Path(bundle["directory"]), received, bundle["sha256"])["transfer"]
        == "complete"
    )
    assert (
        verify_bundle(received, bundle["sha256"], kind="job")["spec"] == spec.to_dict()
    )
    report["input_transfer"] = (
        "PASS: deliberately interrupted257bytes, verified resume; no execution inferred"
    )
    command = [sys.executable, "-m", "aeroworkbench.workers.bundle_runner"]
    common = [
        "--local-fixture",
        "--spool",
        str(work / "worker-spool"),
        "--bundle",
        str(received),
        "--bundle-sha256",
        bundle["sha256"],
    ]
    env = {
        "PATH": os.defpath,
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
    }
    run = subprocess.run(
        command
        + [
            "run",
            *common,
            "--result",
            str(work / "worker-result"),
            "--xfoil",
            spec.to_dict()["settings"]["binary"]["path"],
        ],
        capture_output=True,
        text=True,
        timeout=20,
        env=env,
    )
    if run.returncode:
        raise RuntimeError("Actual bundle runner failed: " + run.stderr[-1500:])
    returned = json.loads(run.stdout)
    report["runner_cli_exit"] = run.returncode
    report["result_bundle_sha256"] = returned["sha256"]
    worker_result = Path(returned["directory"])
    assert not load_study(
        worker_result
    ).data  # outer request binding cannot be bypassed
    status_file = work / "worker-spool/status" / (spec.id + ".json")
    before = (status_file.read_bytes(), status_file.stat().st_mtime_ns)
    statuses = []
    for _ in range(2):
        query = subprocess.run(
            command + ["status", *common],
            capture_output=True,
            text=True,
            timeout=5,
            env=env,
        )
        assert query.returncode == 0
        statuses.append(json.loads(query.stdout))
    assert statuses[0] == statuses[1] and before == (
        status_file.read_bytes(),
        status_file.stat().st_mtime_ns,
    )
    assert (
        statuses[0]["state"] == "completed"
        and statuses[0]["result_bundle_sha256"] == returned["sha256"]
    )
    report["idempotent_read_only_status"] = statuses[0]
    download = work / "client-download"
    assert (
        copy_bundle(worker_result, download, returned["sha256"], byte_budget=103)[
            "transfer"
        ]
        == "incomplete"
    )
    assert (
        copy_bundle(worker_result, download, returned["sha256"])["transfer"]
        == "complete"
    )
    accepted = accept_result_bundle(
        download,
        returned["sha256"],
        Path(bundle["directory"]),
        bundle["sha256"],
        args.examples / "bundle-airfoil",
    )
    actual = load_study(accepted["directory"])
    assert actual.data and not actual.error, actual.error
    assert (
        actual.spec.to_dict() == spec.to_dict()
        and actual.location["remote_verified"] is False
    )
    values, _ = native_values(actual)
    expected = {v["name"]: v["value"] for v in source.result["values"]}
    assert values == expected
    report["accepted_actual_values"] = values
    report["native_polar_coefficients_match_original"] = len(values)
    report["location"] = actual.location
    corrupt = work / "modified-result-INJECTED"
    copy_bundle(worker_result, corrupt, returned["sha256"])
    artifact = corrupt / "artifacts/airfoil-results.json"
    raw = bytearray(artifact.read_bytes())
    raw[-3] = ord("X")
    artifact.write_bytes(raw)
    try:
        accept_result_bundle(
            corrupt,
            returned["sha256"],
            Path(bundle["directory"]),
            bundle["sha256"],
            work / "not-accepted",
        )
    except ValueError as exc:
        report["modified_artifact_rejected"] = {
            "status": "PASS",
            "kind": "explicit one-byte corruption fixture",
            "reason": str(exc),
        }
    else:
        raise AssertionError("Modified artifact was accepted")
    assert not (work / "not-accepted").exists()
    shutil.copytree(bundle["directory"], args.examples / "request-bundle")
    shutil.copytree(worker_result, args.examples / "result-bundle")
    report["result_download"] = (
        "PASS: interrupted103bytes, verified resume, "
        "exact original request/revision accepted"
    )
    report["raw_outer_bundle_view"] = (
        "PASS: direct analysis view refuses; explicit request-bound import required"
    )
    report["status"] = "PASS"
    report["physical_validation"] = "not_validated"
    report["source_code_sha256"] = {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in (
            "src/aeroworkbench/adapters/job_bundles.py",
            "src/aeroworkbench/workers/bundle_runner.py",
            "src/aeroworkbench/workers/contracts.py",
            "scripts/check_worker_bundles.py",
        )
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "status": report["status"],
                "real_remote": "UNVERIFIED",
                "real_XFOIL_coefficients_checked": len(values),
                "transfers_and_integrity": "PASS",
                "network_calls": 0,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
