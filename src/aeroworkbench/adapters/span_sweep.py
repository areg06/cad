"""Serial bounded mathematical cases with immutable provenance and owned outputs."""

import fcntl
import hashlib
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from aeroworkbench.domain.jobs import digest
from aeroworkbench.domain.manifest import Manifest, decode_json
from aeroworkbench.domain.sweeps import LIMITATION, SpanSweep, metrics

from .job_store import write_json
from .preliminary_study import load_study

ROOT = Path(__file__).resolve().parents[3]
SOURCES = (
    "src/aeroworkbench/domain/sweeps.py",
    "src/aeroworkbench/adapters/span_sweep.py",
    "src/aeroworkbench/domain/performance.py",
    "src/aeroworkbench/adapters/preliminary_study.py",
    "src/aeroworkbench/domain/model.py",
    "src/aeroworkbench/domain/aerodynamics.py",
    "src/aeroworkbench/domain/validation.py",
    "src/aeroworkbench/domain/manifest.py",
    "src/aeroworkbench/domain/jobs.py",
    "src/aeroworkbench/domain/frames.py",
    "src/aeroworkbench/domain/units.py",
    "src/aeroworkbench/domain/wing.py",
    "src/aeroworkbench/adapters/job_store.py",
    "src/aeroworkbench/adapters/sidecar.py",
    "scripts/check_span_sweep.py",
    "scripts/check_performance.py",
)


def _read(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("Regular bounded sweep input required")
    raw = path.read_bytes()
    if len(raw) > 2_000_000:
        raise ValueError("Sweep input exceeds byte limit")
    return raw


def _hash(path):
    return hashlib.sha256(_read(path)).hexdigest()


def _json(path):
    return decode_json(_read(path).decode("utf-8"))


def _implementation():
    return {name: _hash(ROOT / name) for name in SOURCES}


def _tree(root):
    paths = list(root.rglob("*"))
    if len(paths) > 1600 or any(p.is_symlink() for p in paths):
        raise ValueError("Linked or excessive sweep tree refused")
    if sum(p.stat().st_size for p in paths if p.is_file()) > 32 * 1024**2:
        raise ValueError("Sweep workspace exceeds32MiB")


def _load(root):
    root = Path(root).absolute()
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Regular owned sweep root required")
    root = root.resolve()
    _tree(root)
    spec = SpanSweep.from_dict(_json(root / "spec.json"))
    plan = _json(root / "plan.json")
    if plan.get("kind") != "bounded_span_preliminary_study" or (
        plan.get("spec_sha256") != spec.sha256
        or plan.get("implementation") != _implementation()
        or plan.get("context") != spec.context(_implementation())
    ):
        raise ValueError(
            "Changed study/implementation dependencies; cached cases stale"
        )
    return root, spec, plan


def _current(plan):
    try:
        return all(
            _hash(Path(name)) == value for name, value in plan["source_files"].items()
        )
    except (ValueError, OSError):
        return False


@contextmanager
def _lock(root):
    path = root / "owner.lock"
    if path.is_symlink():
        raise ValueError("Sweep ownership link refused")
    with path.open("a+b") as stream:
        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("Another runner owns this sweep") from None
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def create_sweep(directory, spec, source_manifest, prior_cost=None):
    if not isinstance(spec, SpanSweep):
        raise TypeError("Validated SpanSweep required")
    directory = Path(directory).absolute()
    if directory.is_symlink() or directory.exists():
        raise ValueError("Fresh sweep directory required")
    source_manifest = Path(source_manifest).absolute()
    manifest = Manifest.from_json(_read(source_manifest).decode("utf-8"))
    native = source_manifest.parent / manifest.native_filename
    source_files = {str(p): _hash(p) for p in (source_manifest, native)}
    if source_files[str(native)] != manifest.native_sha256 or (
        digest(manifest.to_dict()) != digest(spec.to_dict()["source_manifest"])
    ):
        raise ValueError("Source manifest/native pair does not match study")
    implementation = _implementation()
    context = spec.context(implementation)
    count = len(spec.unique_spans)
    cost = None
    if count > 4 or spec.to_dict()["case_budget"] > 4:
        if prior_cost is None:
            raise ValueError("Measure a <=4case study before larger studies")
        measured = inspect_sweep(prior_cost)
        old_plan = _json(Path(prior_cost) / "plan.json")
        if (
            old_plan["context"] != context
            or measured["freshness"] != "current_source_files"
            or measured["completed_unique"] < 2
            or measured["elapsed_active_s"] <= 0
        ):
            raise ValueError("Compatible measured preliminary study required")
        cost = {
            "study": str(Path(prior_cost).absolute()),
            "summary_sha256": digest(measured),
            "elapsed_active_s": measured["elapsed_active_s"],
        }
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir(mode=0o700)
    write_json(directory / "spec.json", spec.to_dict())
    write_json(
        directory / "plan.json",
        {
            "kind": "bounded_span_preliminary_study",
            "schema_version": 1,
            "spec_sha256": spec.sha256,
            "context": context,
            "implementation": implementation,
            "source_files": source_files,
            "configured_candidates": spec.to_dict()["spans_mm"],
            "unique_candidates": count,
            "max_concurrent_children": 1,
            "estimate_s": 2 * count,
            "estimate_basis": "Unmeasured initial2s/case estimate",
            "measured_scaling_prerequisite": cost,
            "execution_class": "lightweight stdlib algebra; no native/remote solver",
            "limitation": LIMITATION,
        },
    )
    write_json(
        directory / "state.json",
        {
            "status": "ready",
            "attempts_used": 0,
            "elapsed_active_s": 0,
            "sessions": [],
        },
    )
    (directory / "cases").mkdir()
    return inspect_sweep(directory)


def _key(plan, span):
    return digest({"context": plan["context"], "span_mm": float(span)})


def _point(root, spec, plan, span):
    key = _key(plan, span)
    path = root / "cases" / key
    if not path.exists():
        return {"fingerprint": key, "span_mm": span, "status": "pending"}
    point = _json(path / "point.json")
    if point["fingerprint"] != key or point["span_mm"] != span:
        raise ValueError("Candidate identity changed")
    if point["status"] == "completed":
        project, inputs = spec.candidate(span)
        if _json(path / "candidate-project.json") != project.to_dict():
            raise ValueError("Candidate geometry changed")
        if _json(path / "performance-inputs.json") != inputs.to_dict():
            raise ValueError("Candidate operating conditions changed")
        study = path / point["attempt"] / "study"
        if study.parent.parent != path or not point["attempt"].startswith("attempt-"):
            raise ValueError("Invalid owned attempt path")
        if _json(study.parent / "job.json") != {
            "kind": "actual_preliminary_math_candidate",
            "fingerprint": key,
            "context": plan["context"],
            "revision_id": project.geometry.id,
            "input_sha256": inputs.sha256,
            "span_mm": span,
        }:
            raise ValueError("Candidate job manifest changed")
        result = load_study(study, inputs)["result"]
        if result["input_sha256"] != inputs.sha256:
            raise ValueError("Candidate output belongs to different inputs")
        point["metrics"] = metrics(
            result,
            spec.to_dict()["constraints"],
            inputs.to_dict()["geometry"]["area_m2"],
        )
        point["input_sha256"] = inputs.sha256
    return point


def inspect_sweep(directory):
    root, spec, plan = _load(directory)
    state = _json(root / "state.json")
    points = [_point(root, spec, plan, span) for span in spec.unique_spans]
    ranked = sorted(
        (
            p
            for p in points
            if p["status"] == "completed"
            and p["metrics"] is not None
            and p["metrics"]["feasible"]
        ),
        key=lambda p: (p["metrics"]["shaft_power_required_W"], p["fingerprint"]),
    )
    return {
        "status": state["status"],
        "context": plan["context"],
        "configured_candidates": spec.to_dict()["spans_mm"],
        "configured_entries": len(spec.to_dict()["spans_mm"]),
        "unique_candidates": len(points),
        "case_budget": spec.to_dict()["case_budget"],
        "time_budget_s": spec.to_dict()["time_budget_s"],
        "estimated_work_s": plan["estimate_s"],
        "estimate_basis": plan["estimate_basis"],
        "constraints": spec.to_dict()["constraints"],
        "max_concurrent_children": 1,
        "points": points,
        "completed_unique": sum(p["status"] == "completed" for p in points),
        "failed_unique": sum(p["status"] == "failed" for p in points),
        "ranking": [p["fingerprint"] for p in ranked],
        "objective": "minimum shaft_power_required_W subject to explicit constraints",
        "attempts_used": state["attempts_used"],
        "elapsed_active_s": state["elapsed_active_s"],
        "freshness": "current_source_files" if _current(plan) else "stale_source_files",
        "candidate_geometry": "domain snapshots; new native CAD rebuild not performed",
        "active_design_replaced": False,
        "physical_validation": "not_validated",
        "limitation": LIMITATION,
    }


def cancel_sweep(directory):
    root, spec, _ = _load(directory)
    write_json(root / "cancel.json", {"spec_sha256": spec.sha256})


def _child(command, log, deadline, cancelled):
    started = time.monotonic()
    process = None
    reason = None
    try:
        with log.open("xb") as output:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            write_json(log.parent / "child.json", {"pid": process.pid})
            while process.poll() is None:
                if cancelled():
                    reason = "cancelled"
                    break
                if time.monotonic() >= deadline:
                    reason = "time_budget_exhausted"
                    break
                if log.stat().st_size > 131072:
                    reason = "log_limit"
                    break
                time.sleep(0.005)
            if reason is None and time.monotonic() >= deadline:
                reason = "time_budget_exhausted"
            if reason is not None:
                return reason
            return "completed" if process.returncode == 0 else "failed"
    finally:
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=0.25)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=1)
            write_json(
                log.parent / "execution.json",
                {
                    "pid_historical_only": process.pid,
                    "exit_code": process.returncode,
                    "reason": reason,
                    "elapsed_s": time.monotonic() - started,
                    "owned_child_reaped": True,
                },
            )


def run_sweep(directory, resume=False):
    root, spec, plan = _load(directory)
    with _lock(root):
        if not _current(plan):
            raise ValueError("Original source dependencies changed; run refused")
        state = _json(root / "state.json")
        if state["status"] == "running":
            raise ValueError(
                "Interrupted controller outcome unknown; preserve and inspect"
            )
        if len(state["sessions"]) >= 64:
            raise ValueError("Sweep reached64 sessions; preserve its bounded archive")
        if resume:
            (root / "cancel.json").unlink(missing_ok=True)
        if (root / "cancel.json").exists():
            state["status"] = "cancelled"
            write_json(root / "state.json", state)
            return inspect_sweep(root)
        data = spec.to_dict()
        started = time.monotonic()
        previous_elapsed = state["elapsed_active_s"]
        deadline = started + max(0, data["time_budget_s"] - previous_elapsed)
        session = {"attempts_before": state["attempts_used"], "status": "running"}
        state["status"] = "running"
        state["sessions"].append(session)
        write_json(root / "state.json", state)
        try:
            for span in spec.unique_spans:
                _tree(root)
                point = _point(root, spec, plan, span)
                if point["status"] in ("completed", "failed"):
                    continue
                if (root / "cancel.json").exists():
                    state["status"] = "cancelled"
                    break
                if (
                    time.monotonic() >= deadline
                    or state["attempts_used"] >= data["case_budget"]
                ):
                    state["status"] = "budget_exhausted"
                    break
                path = root / "cases" / point["fingerprint"]
                path.mkdir(exist_ok=True)
                state["attempts_used"] += 1
                attempt = f"attempt-{state['attempts_used']:02d}"
                attempt_path = path / attempt
                attempt_path.mkdir()
                point.update(status="running", attempt=attempt)
                write_json(path / "point.json", point)
                write_json(root / "state.json", state)
                write_json(
                    attempt_path / "job.json",
                    {
                        "kind": "proposed_preliminary_math_candidate",
                        "fingerprint": point["fingerprint"],
                        "context": plan["context"],
                        "proposed_span_mm": span,
                        "source_revision_id": data["source_manifest"]["project"][
                            "geometry"
                        ]["id"],
                    },
                )
                try:
                    project, inputs = spec.candidate(span)
                    write_json(path / "candidate-project.json", project.to_dict())
                    write_json(path / "performance-inputs.json", inputs.to_dict())
                    write_json(
                        attempt_path / "job.json",
                        {
                            "kind": "actual_preliminary_math_candidate",
                            "fingerprint": point["fingerprint"],
                            "context": plan["context"],
                            "revision_id": project.geometry.id,
                            "input_sha256": inputs.sha256,
                            "span_mm": span,
                        },
                    )
                    outcome = _child(
                        [
                            sys.executable,
                            "-B",
                            str(ROOT / "scripts/check_performance.py"),
                            "evaluate",
                            "--inputs",
                            str(path / "performance-inputs.json"),
                            "--directory",
                            str(attempt_path / "study"),
                        ],
                        attempt_path / "output.log",
                        deadline,
                        lambda: (root / "cancel.json").exists(),
                    )
                    point["status"] = outcome
                except (ValueError, OSError) as exc:
                    point.update(status="failed", error=str(exc)[:1000])
                    write_json(
                        attempt_path / "failure.json",
                        {
                            "stage": "geometry_or_case",
                            "error": str(exc)[:1000],
                            "fingerprint": point["fingerprint"],
                            "span_mm": span,
                        },
                    )
                write_json(path / "point.json", point)
                # Never accept an output merely because a child exited successfully.
                _point(root, spec, plan, span)
                state["elapsed_active_s"] = (
                    previous_elapsed + time.monotonic() - started
                )
                write_json(root / "state.json", state)
                if point["status"] in ("cancelled", "time_budget_exhausted"):
                    state["status"] = point["status"]
                    break
            else:
                state["status"] = "complete"
            if _implementation() != plan["implementation"] or not _current(plan):
                raise ValueError(
                    "Dependencies changed during study; no current acceptance"
                )
        except BaseException:
            state["status"] = "interrupted"
            raise
        finally:
            state["elapsed_active_s"] = previous_elapsed + time.monotonic() - started
            session.update(
                status=state["status"], attempts_after=state["attempts_used"]
            )
            write_json(root / "state.json", state)
    return inspect_sweep(root)
