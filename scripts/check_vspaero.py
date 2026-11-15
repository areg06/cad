"""Real OpenVSP/VSPAERO ABI, native CAD comparison, wing cases and ownership gate."""
# ruff: noqa: E402 -- source bootstrap for separate compatible interpreters

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.openvsp import capture_case, inspect_distribution
from aeroworkbench.domain.aerodynamics import VspaeroSettings, wing_references
from aeroworkbench.domain.airfoil_analysis import AirfoilConditions, Atmosphere
from aeroworkbench.domain.model import (
    GeometryRevision,
    Project,
    WingComponent,
    WingParameters,
)
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.manager import JobManager


def not_running(pid):
    run = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True
    )
    return run.returncode != 0 or run.stdout.strip().startswith("Z")


def native_child(record):
    owner = record.get("owner") or {}
    adapter = owner.get("adapter_pid")
    if adapter is None:
        return None
    pids = subprocess.run(
        ["pgrep", "-P", str(adapter)], capture_output=True, text=True
    ).stdout.split()
    for pid in pids:
        row = subprocess.run(
            ["ps", "-o", "pid=,ppid=,pgid=,rss=,comm=", "-p", pid],
            capture_output=True,
            text=True,
        ).stdout.split(maxsplit=4)
        if (
            len(row) == 5
            and int(row[1]) == adapter
            and row[4].strip().endswith("/vspaero")
        ):
            return {
                "pid": int(row[0]),
                "ppid": int(row[1]),
                "pgid": int(row[2]),
                "observed_rss_bytes": int(row[3]) * 1024,
            }
    return None


def wait_for(predicate, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.01)
    raise TimeoutError("Required owned native lifecycle observation was not reached")


def measure_native(args, work):
    manifest_before = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    fixtures = {
        "reference": Project(
            name="Documented API sharp-wing geometry",
            geometry=GeometryRevision(
                components=(
                    WingComponent(
                        parameters=WingParameters(
                            total_span_mm=50000 / 3,
                            root_chord_mm=3000,
                            tip_chord_mm=3000,
                        )
                    ),
                )
            ),
        ).to_dict(),
        "asymmetric": Project(
            name="Sweep-dihedral-twist mapping fixture",
            geometry=GeometryRevision(
                components=(
                    WingComponent(
                        parameters=WingParameters(
                            total_span_mm=1100,
                            root_chord_mm=200,
                            tip_chord_mm=120,
                            sweep_deg=10,
                            dihedral_deg=5,
                            twist_deg=-3,
                        )
                    ),
                )
            ),
        ).to_dict(),
    }
    (work / "native-input.json").write_text(
        json.dumps(
            {"source_manifest": str(args.manifest.resolve()), "fixtures": fixtures},
            indent=2,
        )
        + "\n"
    )
    env = {
        "HOME": str(Path.home()),
        "PATH": os.defpath,
        "PYTHONDONTWRITEBYTECODE": "1",
        "AWB_SOURCE_ROOT": str(ROOT),
        "AWB_WORK_DIR": str(work),
    }
    command = [
        str(args.freecadcmd.resolve()),
        "--user-cfg",
        str(work / "host.user.cfg"),
        "--system-cfg",
        str(work / "host.system.cfg"),
        str(ROOT / "tests/freecad/aerodynamics.FCMacro"),
    ]
    with (work / "host.log").open("wb") as log:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=env,
        )
        try:
            code = process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=5)
            raise
    log = work / "host.log"
    log.write_text(
        "".join(
            line
            for line in log.read_text(errors="replace").splitlines(keepends=True)
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", line)
        )
    )
    report = json.loads((work / "native-report.json").read_text())
    report["host_exit_code"] = code
    assert code == 0 and report["status"] == "PASS", report
    assert hashlib.sha256(args.manifest.read_bytes()).hexdigest() == manifest_before
    report["source_manifest_unchanged"] = True
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--distribution", type=Path, required=True)
    parser.add_argument("--worker-python", type=Path, required=True)
    parser.add_argument("--freecadcmd", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--example-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "examples/release-v0.1/project/release.awb.json",
    )
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    if args.example_dir.exists():
        raise SystemExit("Preserve prior examples; use a new output directory")
    distribution, probe = inspect_distribution(
        args.distribution, args.worker_python, work / "probe"
    )
    report = {
        "status": "FAIL",
        "kind": "actual native CAD/OpenVSP/VSPAERO integration; no physical validation",
        "probe": probe,
    }
    native = measure_native(args, work)
    report["native_cad"] = native
    manager = JobManager(
        work / "jobs",
        worker_python=args.worker_python,
        adapters=(distribution.adapter,),
    )
    successful = {}

    def prepare(name, case, settings=VspaeroSettings((0, 4)), **kwargs):
        project = Project.from_dict(case["project"])
        component = project.geometry.components[0]
        references = wing_references(component)
        conditions = AirfoilConditions(
            references["mac_m"],
            speed_m_s=34,
            atmosphere=Atmosphere(
                1.225,
                1.7894e-5,
                340,
                "chosen demonstration properties; no measured user atmosphere",
            ),
        )
        return capture_case(
            work / (name + "-input"),
            distribution,
            project,
            component.id,
            conditions,
            settings,
            case["native"],
            **kwargs,
        )

    try:
        for name in ("reference", "project", "asymmetric"):
            case = native["cases"][name]
            settings = (
                VspaeroSettings((4,))
                if name == "asymmetric"
                else VspaeroSettings((0, 4))
            )
            spec, sources = prepare(name, case, settings)
            manager.submit(spec, sources)
            record = manager.wait(spec.id, 30)
            assert record["state"] == "completed", record
            result = manager.store.result(spec.id)
            data = json.loads(
                (
                    manager.store.root / spec.id / "artifacts/vspaero-results.json"
                ).read_text()
            )
            assert data["geometry_check"]["status"] == "PASS"
            assert (
                result["data_class"] == "analysis"
                and result["physical_validation"]["status"] == "not_validated"
            )
            assert result["engineering_validity"] == "not_established"
            assert all(
                p["numerical_status"] in ("passed", "not_run") for p in data["points"]
            )
            nonzero = [p for p in data["points"] if p["alpha_deg"] != 0]
            assert nonzero and all(
                p["CLi"] > 0 and p["CDi"] > 0 and p["numerical_status"] == "passed"
                for p in nonzero
            )
            if name != "asymmetric":
                zero = data["points"][0]
                assert abs(zero["CLi"]) <= 1e-10 and abs(zero["CDi"]) <= 1e-10
            assert manager.submit(replace(spec, id=new_id()), sources) == (
                spec.id,
                False,
            )
            manager.note_settings(spec.case_id, "b" * 64)
            assert manager.store.result(spec.id)["freshness"]["status"] == "stale"
            manager.note_settings(spec.case_id, spec.settings_digest)
            changed = replace(spec.geometry, revision_id=new_id())
            manager.note_geometry(changed)
            assert manager.store.result(spec.id)["freshness"]["status"] == "stale"
            manager.note_geometry(spec.geometry)
            successful[name] = spec.id
            report[name] = {
                "status": "PASS",
                "geometry_check": data["geometry_check"],
                "execution": data["execution"],
                "points": [
                    {k: v for k, v in p.items() if k not in ("history", "spanwise")}
                    for p in data["points"]
                ],
                "numerical_checks": result["numerical_checks"],
                "exact_repeat_reused": True,
                "stale_context_checks": "PASS",
            }
            print("VSPAERO_CASE", name, "PASS", flush=True)
        report["reference"]["documentation"] = {
            "source": "https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/examples/scripts/TestAnalysisVSPAERO.vspscript",
            "case": "TestVSPAeroSharpTrailingEdge",
            "geometry": "section area25/root=tip3 -> full span50/3 "
            "and full area50; SI interpreted here",
            "adaptation": "current thin-set Analysis Manager, explicit "
            "sharp domain0012 points and smaller33x6 mesh, chosen MKS conditions; "
            "no experimental equality claimed",
        }

        broken = copy.deepcopy(native["cases"]["asymmetric"])
        broken["native"]["stations"][-1]["points"]["le"][0] += 0.01
        spec, sources = prepare(
            "injected-geometry-mismatch", broken, VspaeroSettings((4,))
        )
        manager.submit(spec, sources)
        state = manager.wait(spec.id, 15)
        assert state["state"] == "failed" and manager.store.result(spec.id) is None
        assert not (manager.store.root / spec.id / "work/solver.log").exists()
        report["geometry_mismatch"] = {
            "status": "PASS",
            "kind": "explicit injected erroneous native-reference point; "
            "genuine worker rejects exported geometry before solver",
            "state": state["state"],
        }
        try:
            replace(distribution, root=str(work / "absent-distribution")).verify_files()
        except ValueError:
            report["missing_binary"] = "PASS: diagnosed; no placeholder coefficients"
        else:
            raise AssertionError("Missing solver accepted")

        for name, deadline in (("cancel", 30), ("timeout", 1.5)):
            spec, sources = prepare(
                name,
                native["cases"]["project"],
                VspaeroSettings(
                    (0, 2, 4, 6, 8),
                    tess_w=49,
                    span_nodes_per_section=12,
                    wake_nodes=32,
                    wake_iterations=15,
                ),
                timeout_s=deadline,
            )
            manager.submit(spec, sources)
            child = wait_for(lambda: native_child(manager.store.get(spec.id)))
            owner = manager.store.get(spec.id)["owner"]
            assert child["pgid"] == owner["supervisor_pid"]
            if name == "cancel":
                assert manager.cancel(spec.id)
            state = manager.wait(spec.id, 15)
            assert state["state"] == (
                "cancelled" if name == "cancel" else "timed_out"
            ), state
            wait_for(lambda: not_running(child["pid"]))
            assert manager.store.result(spec.id) is None
            report[name] = {
                "status": "PASS",
                "state": state["state"],
                "actual_owned_native_child": child,
                "native_not_running_after_cleanup": True,
                "accepted_result": None,
            }
        args.example_dir.mkdir(parents=True)
        for name, identifier in successful.items():
            manager.store.result(identifier)
            shutil.copytree(manager.store.root / identifier, args.example_dir / name)
        report["saved_cases"] = successful
        report["status"] = "PASS"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {str(exc)[:1500]}"
        raise
    finally:
        manager.close()
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("VSPAERO_ACCEPTANCE", report["status"], flush=True)


if __name__ == "__main__":
    main()
