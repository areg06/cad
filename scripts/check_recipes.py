"""Run real feature creation and fresh-process recipe acceptance sequentially."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    evidence = args.evidence_dir.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    runs = []
    for phase in ("create", "reopen"):
        output = evidence / f"prompt12-{phase}.json"
        output.unlink(missing_ok=True)
        env = dict(
            os.environ,
            PYTHONDONTWRITEBYTECODE="1",
            AWB_SOURCE_ROOT=str(root),
            AWB_PHASE=phase,
            AWB_FIXTURE_DIR=str(work / "fixtures"),
            AWB_WORK_DIR=str(work / "edited"),
            AWB_EVIDENCE_FILE=str(output),
        )
        started = time.perf_counter()
        with (work / f"{phase}.log").open("wb") as log:
            process = subprocess.run(
                [
                    str(args.host.resolve()),
                    "--user-cfg",
                    str(work / f"{phase}.user.cfg"),
                    "--system-cfg",
                    str(work / f"{phase}.system.cfg"),
                    str(root / "tests/freecad/recipes.FCMacro"),
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=120,
            )
        report = json.loads(output.read_text()) if output.is_file() else {}
        run = {
            "phase": phase,
            "pid": report.get("pid"),
            "exit_code": process.returncode,
            "status": report.get("status", "NO_REPORT"),
            "elapsed_s": time.perf_counter() - started,
        }
        runs.append(run)
        print(json.dumps(run), flush=True)
        if process.returncode or report.get("status") != "PASS":
            raise RuntimeError("Native recipe acceptance failed; inspect report/log")
    assert runs[0]["pid"] != runs[1]["pid"]
    (evidence / "prompt12-processes.json").write_text(
        json.dumps(
            {
                "status": "PASS",
                "kind": "sequential live native processes",
                "runs": runs,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
