"""Actual native asymmetric scene, Blender still and owned process cancellation."""

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.blender import render_job  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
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
                str(ROOT / "tests/freecad/rendering.FCMacro"),
            ],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=dict(
                os.environ,
                PYTHONDONTWRITEBYTECODE="1",
                AWB_SOURCE_ROOT=str(ROOT),
                AWB_WORK_DIR=str(work),
            ),
        )
        print("RENDER_HOST", host.pid, flush=True)
        try:
            code = host.wait(timeout=120)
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
            report["actual_render"] = render_job(report["scene"]["directory"])
            cancel = threading.Event()
            result = {}
            directory = Path(report["cancellation_scene"]["directory"])

            def worker():
                try:
                    result["unexpected_success"] = render_job(directory, cancel=cancel)
                except Exception as exc:
                    result["error"] = str(exc)

            thread = threading.Thread(target=worker)
            thread.start()
            try:
                deadline = time.monotonic() + 60
                while (
                    thread.is_alive()
                    and not (directory / "render-phase.json").exists()
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.05)
                phase = json.loads((directory / "render-phase.json").read_text())
            finally:
                cancel.set()
                thread.join(timeout=6)
            assert not thread.is_alive() and "cancelled" in result.get("error", ""), (
                result
            )
            assert not (directory / "preview.png").exists()
            assert (
                subprocess.run(
                    ["ps", "-p", str(phase["pid"])], capture_output=True
                ).returncode
                != 0
            )
            report["actual_owned_cancellation"] = {
                "stage": phase,
                "result": result,
                "owned_process_exited": True,
                "partial_image_removed": True,
                "kind": "real background renderer cancellation at render boundary",
            }
        except Exception as exc:
            report.update(status="FAIL", render_error=str(exc))
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("RENDER_ACCEPTANCE", report["status"], flush=True)
    if report["status"] != "PASS":
        raise SystemExit(report.get("error", report.get("render_error", "Host failed")))


if __name__ == "__main__":
    main()
