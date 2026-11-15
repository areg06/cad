"""Native CAD/stale integration with actual external synthetic worker processes."""

import argparse
import importlib.util
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--worker-python", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location(
        "profile", ROOT / "scripts/freecad_ui_profile.py"
    )
    profile = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    cfg = work / "host.user.cfg"
    cfg.write_bytes(
        profile.profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    with (work / "host.log").open("wb") as log:
        host = subprocess.Popen(
            [
                str(args.host),
                "--user-cfg",
                str(cfg),
                "--system-cfg",
                str(work / "host.system.cfg"),
                str(ROOT / "tests/freecad/jobs.FCMacro"),
            ],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=dict(
                os.environ,
                PYTHONDONTWRITEBYTECODE="1",
                AWB_SOURCE_ROOT=str(ROOT),
                AWB_WORK_DIR=str(work),
                AWB_WORKER_PYTHON=str(args.worker_python.resolve()),
            ),
        )
        print("JOBS_NATIVE_HOST", host.pid, flush=True)
        try:
            code = host.wait(timeout=60)
        except subprocess.TimeoutExpired:
            host.terminate()
            code = host.wait(timeout=10)
    report = (
        json.loads((work / "result.json").read_text())
        if (work / "result.json").exists()
        else {"status": "FAIL", "error": "No native result"}
    )
    report["host_exit_code"] = code
    if code:
        report["status"] = "FAIL"
    if report["status"] == "PASS":
        try:
            owner = report["owned_process_before_quit"]
            for key in ("supervisor_pid", "adapter_pid"):
                assert (
                    subprocess.run(
                        ["ps", "-p", str(owner[key])], capture_output=True
                    ).returncode
                    != 0
                )
            report["owned_worker_processes_exited"] = True
            assert (
                report["result_after_native_edit"]["physical_validation"]["status"]
                == "not_applicable_synthetic"
            )
            assert report["quit_cancelled_job"]["freshness"]["status"] == "current"
        except Exception as exc:
            report.update(status="FAIL", external_error=str(exc))
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("JOBS_NATIVE_ACCEPTANCE", report["status"], flush=True)
    if report["status"] != "PASS":
        raise SystemExit(
            report.get("error", report.get("external_error", "Host failed"))
        )


if __name__ == "__main__":
    main()
