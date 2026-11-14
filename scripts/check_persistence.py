"""Run sequential native acceptance processes and move their saved project."""

import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--evidence-dir", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    work, evidence = args.work_dir.resolve(), args.evidence_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    evidence.mkdir(parents=True, exist_ok=True)
    created, moved = work / "created", work / "moved"
    created.mkdir()
    runs = []

    def run(phase, name, fixture):
        output = evidence / f"prompt10-{name}.json"
        env = dict(os.environ)
        env.update(
            PYTHONDONTWRITEBYTECODE="1",
            AWB_SOURCE_ROOT=str(root),
            AWB_PHASE=phase,
            AWB_FIXTURE_DIR=str(fixture),
            AWB_EVIDENCE_FILE=str(output),
        )
        if output.exists():
            output.unlink()
        started = time.perf_counter()
        with (work / f"{name}.log").open("wb") as log:
            result = subprocess.run(
                [
                    str(args.host.resolve()),
                    "--user-cfg",
                    str(work / f"{name}.user.cfg"),
                    "--system-cfg",
                    str(work / f"{name}.system.cfg"),
                    str(root / "tests/freecad/persistence.FCMacro"),
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=180,
            )
        data = json.loads(output.read_text()) if output.is_file() else {}
        run = {
            "phase": name,
            "exit_code": result.returncode,
            "status": data.get("status", "NO_REPORT"),
            "native_pid": data.get("pid"),
            "elapsed_seconds": time.perf_counter() - started,
        }
        runs.append(run)
        print(json.dumps(run), flush=True)
        if result.returncode or data.get("status") != "PASS":
            raise RuntimeError(f"Native {name} failed; inspect its report and log")

    report = {
        "status": "FAIL",
        "kind": "sequential native processes and filesystem move",
        "runs": runs,
    }
    try:
        run("create", "create", created)
        run("reopen", "fresh-reopen", created)
        shutil.move(created, moved)
        if created.exists() or not moved.is_dir():
            raise RuntimeError("Whole project move did not complete")
        run("reopen", "moved-reopen", moved)
        run("rejections", "rejections", moved)
        pids = {r["native_pid"] for r in runs}
        if None in pids or len(pids) != len(runs):
            raise RuntimeError(
                "Acceptance phases did not use distinct native processes"
            )
        report.update(
            status="PASS", project_folder_moved=True, distinct_native_processes=True
        )
    finally:
        (evidence / "prompt10-process-roundtrip.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
