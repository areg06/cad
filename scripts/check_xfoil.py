"""Actual documented airfoil reference, project section and failed-point acceptance."""
# ruff: noqa: E402 -- source bootstrap for an independently selected interpreter

import argparse
import hashlib
import json
import shutil
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.xfoil import XfoilBinary, capture_case, inspect_binary
from aeroworkbench.domain.airfoil import naca4
from aeroworkbench.domain.airfoil_analysis import AirfoilConditions, AirfoilSweep
from aeroworkbench.domain.jobs import GeometryStamp, canonical, geometry_digest
from aeroworkbench.domain.manifest import Manifest
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.manager import JobManager


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pid_exited(pid):
    import subprocess

    run = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True
    )
    return run.returncode != 0 or run.stdout.strip().startswith("Z")


def wait_for(predicate, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.005)
    raise TimeoutError("Required actual solver lifecycle event not observed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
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
        raise SystemExit("Use a new example directory; preserve prior evidence")
    binary = inspect_binary(args.binary, work / "binary-probe")
    build = json.loads((Path(binary.path).parent.parent / "build.json").read_text())
    report = {
        "status": "FAIL",
        "kind": "actual native XFOIL isolated2D, no physical validation",
        "build": build,
    }
    manager = JobManager(work / "jobs", adapters=(binary.adapter,))
    successful = {}

    def run(name, profile, conditions, sweep, **kwargs):
        spec, sources = capture_case(
            work / (name + "-inputs"),
            binary,
            profile,
            conditions,
            sweep,
            project_id=kwargs.pop("project_id", new_id()),
            revision_id=kwargs.pop("revision_id", new_id()),
            **kwargs,
        )
        manager.submit(spec, sources)
        record = manager.wait(spec.id, timeout=30)
        assert record["state"] == "completed", record
        result = manager.store.result(spec.id)
        data = json.loads(
            (
                manager.store.root / spec.id / "artifacts/airfoil-results.json"
            ).read_text()
        )
        assert result["data_class"] == "analysis"
        assert result["physical_validation"]["status"] == "not_validated"
        assert result["engineering_validity"] == "not_established"
        assert pid_exited(data["native_solver_execution"]["pid"])
        successful[name] = spec.id
        return spec, sources, record, result, data

    try:
        # Predeclared comparison to the author's rounded numerical example.
        reference = {
            "source": "https://web.mit.edu/drela/Public/web/xfoil/xfoil_doc.txt",
            "section": "Units: NACA4412, chord1, Re500000, alpha3",
            "cl": 0.80,
            "cd": 0.0082,
            "abs_tolerance_cl": 0.02,
            "abs_tolerance_cd": 0.0006,
            "basis": "rounded historical solver example, not experimental validation",
        }
        ref, sources, record, result, data = run(
            "reference-4412",
            naca4("4412", 81, "original_finite_gap"),
            AirfoilConditions(1, 500000, 0),
            AirfoilSweep(),
        )
        point = data["points"][-1]
        assert all(p["status"] == "converged" for p in data["points"])
        assert abs(point["cl"] - reference["cl"]) <= reference["abs_tolerance_cl"]
        assert abs(point["cd"] - reference["cd"]) <= reference["abs_tolerance_cd"]
        assert manager.submit(replace(ref, id=new_id()), sources) == (ref.id, False)
        assert manager.store.get(ref.id)["owner"] == record["owner"]
        report["reference"] = {
            **reference,
            "status": "PASS",
            "actual": {k: v for k, v in point.items() if k != "pressure"},
            "exact_repeat_reused_existing_job": True,
            "execution": data["native_solver_execution"],
        }
        print("XFOIL_REFERENCE PASS", flush=True)

        # Only after the documented reference passes, use the saved project's profile.
        manifest_hash = sha(args.manifest)
        manifest = Manifest.from_json(args.manifest.read_text())
        native = args.manifest.parent / manifest.native_filename
        assert sha(native) == manifest.native_sha256
        project = manifest.project
        component = project.geometry.components[0]
        stamp = GeometryStamp(
            project.id,
            project.geometry.id,
            geometry_digest(project.geometry),
            "canonical_project_geometry",
            "mm",
            "aircraft_frd",
            "deg",
        )
        wing = run(
            "project-0012-root",
            naca4(component.parameters.airfoil),
            AirfoilConditions(component.parameters.root_chord_mm / 1000, 500000, 0),
            AirfoilSweep((-2, -1, 0, 1, 2, 3, 4)),
            project_id=project.id,
            revision_id=project.geometry.id,
            source_geometry=(stamp, canonical(project.geometry.to_dict()).encode()),
            source_component_id=component.id,
        )
        assert all(p["status"] == "converged" for p in wing[-1]["points"])
        assert (
            sha(args.manifest) == manifest_hash
            and sha(native) == manifest.native_sha256
        )
        report["project_section"] = {
            "status": "PASS",
            "component_id": component.id,
            "source_geometry": wing[0].to_dict()["geometry"],
            "conditions": wing[-1]["conditions"],
            "assumption": "Re500000/Mach0 chosen demonstration conditions; "
            "no actual user atmosphere inferred",
            "section": "root, isolated2D; sweep/span/tip/3D effects excluded",
            "source_files_unchanged": True,
            "points": [
                {k: v for k, v in p.items() if k != "pressure"}
                for p in wing[-1]["points"]
            ],
            "execution": wing[-1]["native_solver_execution"],
        }

        failed = run(
            "underiterated-4412",
            naca4("4412", 81, "original_finite_gap"),
            AirfoilConditions(1, 500000, 0),
            AirfoilSweep(tuple(range(7)), iteration_limit=5),
        )
        gaps = [p for p in failed[-1]["points"] if p["status"] == "nonconverged"]
        assert gaps and len(gaps) < len(failed[-1]["points"])
        assert all(
            p["cl"] is None
            and p["cd"] is None
            and p["cm_c4"] is None
            and p["pressure"] is None
            for p in gaps
        )
        assert (
            failed[-2]["execution"]["status"] == "completed"
            and failed[-2]["numerical_checks"]["status"] == "failed"
        )
        report["real_nonconvergence"] = {
            "status": "PASS",
            "iteration_limit": 5,
            "execution": "completed",
            "numerical_checks": "failed",
            "points": [
                {k: v for k, v in p.items() if k != "pressure"}
                for p in failed[-1]["points"]
            ],
        }

        # Source/settings changes affect applicability; immutable output is retained.
        manager.note_geometry(replace(stamp, revision_id=new_id()))
        assert manager.store.result(wing[0].id)["freshness"]["status"] == "stale"
        manager.note_geometry(stamp)
        manager.note_settings(wing[0].case_id, "b" * 64)
        assert manager.store.result(wing[0].id)["freshness"]["status"] == "stale"
        manager.note_settings(wing[0].case_id, wing[0].settings_digest)
        assert manager.store.result(wing[0].id)["freshness"]["status"] == "current"
        report["actual_result_staleness"] = "PASS"

        for name, deadline in (("cancel", 30), ("timeout", 0.6)):
            spec, sources = capture_case(
                work / (name + "-inputs"),
                binary,
                naca4("4412", 81, "original_finite_gap"),
                AirfoilConditions(1, 100000, 0),
                AirfoilSweep(tuple(range(25)), panels=240, iteration_limit=200),
                project_id=new_id(),
                revision_id=new_id(),
                timeout_s=deadline,
            )
            manager.submit(spec, sources)
            marker = manager.store.root / spec.id / "work/solver-process.json"
            wait_for(marker.exists)
            # Marker contents are atomically published by the actual adapter.
            pid = json.loads(marker.read_text())["pid"]
            if name == "cancel":
                assert manager.cancel(spec.id)
            state = manager.wait(spec.id, 10)
            assert state["state"] == (
                "cancelled" if name == "cancel" else "timed_out"
            ), state
            assert manager.store.result(spec.id) is None
            wait_for(lambda: pid_exited(pid))
            report[name] = {
                "status": "PASS",
                "actual_job_state": state["state"],
                "native_solver_pid": pid,
                "native_solver_exited": True,
                "accepted_result": None,
                "raw_partial_outputs_retained": (
                    manager.store.root / spec.id / "work/xfoil.log"
                ).exists(),
            }
        try:
            XfoilBinary(str(work / "absent-xfoil"), binary.sha256).verify_file()
        except ValueError:
            report["missing_binary"] = (
                "PASS: diagnosed before submission; no guessed output"
            )
        else:
            raise AssertionError("Missing solver accepted")

        args.example_dir.mkdir(parents=True)
        for name, identifier in successful.items():
            manager.store.result(identifier)  # Verify accepted hashes before copying.
            shutil.copytree(manager.store.root / identifier, args.example_dir / name)
        report["saved_examples"] = successful
        report["status"] = "PASS"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {str(exc)[:1000]}"
        raise
    finally:
        manager.close()
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("XFOIL_ACCEPTANCE", report["status"], flush=True)


if __name__ == "__main__":
    main()
