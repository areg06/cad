"""Run the registered cantilever cases with explicit provenance and study gates."""
# ruff: noqa: E402 -- standalone source bootstrap

import argparse
import fcntl
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
from contextlib import closing, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.calculix_beam import (
    LEVELS,
    MEMORY_BYTES,
    MESH_FAMILY_SHA256,
    NEGATIVE_SHA256,
    PROPOSAL_SHA256,
    RUNTIME_SHA256,
    SOURCE_FILES,
    adapter_for,
    capture_case,
    diagnostic_deck,
    implementation_hashes,
    protocol,
    quantities,
    resource_policy,
    supported_sampling,
)
from aeroworkbench.adapters.calculix_beam_data import assess_output, parse_dat
from aeroworkbench.adapters.calculix_beam_input import generate_deck, verify_deck
from aeroworkbench.adapters.calculix_beam_mesh import generate_mesh, mesh_from_dict
from aeroworkbench.adapters.calculix_runtime import CalculixBinary
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import memory_pressure_flag
from aeroworkbench.domain.jobs import JobSpec
from aeroworkbench.domain.manifest import portable_path
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.contracts import validate_accepted
from aeroworkbench.workers.manager import JobManager

DISK_RESERVE = 512 * 1024 * 1024
PILOT_PEAK_FRACTION = 0.75
PILOT_ELAPSED_LIMIT = 90.0
TERMINAL = {"completed", "failed", "cancelled", "timed_out", "interrupted"}
MAIN = "calculix-beam-results.json"


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def binary():
    receipt = ROOT / "docs/evidence/prompt32-calculix-runtime/runtime-receipt.json"
    data = read_json(receipt)
    return CalculixBinary(
        data["binary_path"], data["binary_sha256"], receipt, RUNTIME_SHA256
    )


def _runner_hash():
    return _hash(Path(__file__).read_bytes())


def _head():
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
    ).strip()


def prospective_plan():
    """Prepare before any engine run; the caller must separately review its pin."""
    return {
        "schema_version": 1,
        "kind": "prospective CalculiX beam execution plan",
        "positive_proposal_sha256": PROPOSAL_SHA256,
        "negative_proposal_sha256": NEGATIVE_SHA256,
        "runtime_receipt_sha256": RUNTIME_SHA256,
        "adapter_contract_version": "2",
        "mesh_family_sha256": MESH_FAMILY_SHA256,
        "effective_divisions_xyz": {
            name: list(divisions) for name, divisions in LEVELS.items()
        },
        "source_files": list(SOURCE_FILES),
        "implementation_sha256": implementation_hashes(),
        "runner_sha256": _runner_hash(),
        "prepared_git_head": _head(),
        "positive_sequence": list(LEVELS),
        "negative_sequence": ["underconstrained", "missing_material"],
        "resources": {
            mode: resource_policy(mode)
            for mode in ("normal", "underconstrained", "missing_material")
        },
        "disk_reserve_bytes": DISK_RESERVE,
        "expansion_gate": {
            "previous_numerical_status": "PASS",
            "normal_pressure_flag": 1,
            "native_peak_strictly_below_fraction_of_memory_stop": PILOT_PEAK_FRACTION,
            "peak_basis": "max sampled RSS, sampled footprint and child-lifetime RSS",
            "native_elapsed_strictly_below_s": PILOT_ELAPSED_LIMIT,
            "sources_unchanged_and_fresh_owned_process_absence": True,
        },
        "study_criteria": {
            "fine_tip_EB_relative_error_limit": 0.01,
            "medium_fine_tip_relative_change_limit": 0.005,
            "fine_stress_region_and_each_probe_limit": 0.05,
        },
        "negative_assertion_scope": "Invalid setup observed, bounded native child "
        "observed, terminal failure/timeout, no accepted result; never physical PASS",
        "no_order_Richardson_GCI_or_physical_validation_claim": True,
        "native_execution_authorization": "Separate root GO after code/plan commit",
    }


def verify_plan(path, expected):
    if not path or not expected:
        raise ValueError("Explicit reviewed execution-plan path and SHA256 required")
    path = Path(path)
    if path.is_symlink() or file_digest(path, 256 * 1024)[1] != expected:
        raise ValueError("Pinned structural execution plan changed")
    data = read_json(path)
    fresh = prospective_plan()
    for value in (data, fresh):
        value.pop("prepared_git_head", None)  # The registration commit follows prep.
    if data != fresh:
        raise ValueError("Execution source, runner or prospective study policy changed")


@contextmanager
def _heavy_lease():
    path = ROOT / "tmp/prompt32/native-heavy.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("Linked structural lease refused")
    with path.open("a+b") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Another structural runner owns the heavy slot") from error
        yield


def _json(path):
    file_digest(path, 2_000_000)
    return read_json(path)


def _inventory(job, folder, entries):
    base = job / folder
    if base.is_symlink() or not base.is_dir():
        raise ValueError("Regular structural inventory directory required")
    names, total = set(), 0
    for item in entries:
        name = portable_path(item["name"], filename=True)
        path = base / name
        if name in names or path.is_symlink() or not path.is_file():
            raise ValueError("Unique regular structural inventory file required")
        names.add(name)
        if file_digest(path, 8 * 1024 * 1024) != (item["bytes"], item["sha256"]):
            raise ValueError("Structural input/artifact hash mismatch: " + name)
        total += item["bytes"]
        if total > 64 * 1024 * 1024:
            raise ValueError("Structural inventory exceeds64MiB")
    return names


def _captured(job):
    job = Path(job)
    if job.is_symlink() or not job.is_dir():
        raise ValueError("Regular saved structural job directory required")
    spec = JobSpec.from_dict(_json(job / "spec.json"))
    record = _json(job / "record.json")
    if record["spec"] != spec.to_dict() or record["fingerprint"] != spec.fingerprint:
        raise ValueError("Structural record/spec identity mismatch")
    _inventory(job, "inputs", spec.to_dict()["inputs"])
    return spec, record


def _native(execution, marker, log, *, completed):
    if (
        type(marker.get("pid")) is not int
        or marker["pid"] <= 0
        or marker["pid"] != execution.get("pid")
        or type(marker.get("pgid")) is not int
        or marker["pgid"] <= 0
        or "test_only" in execution
        or type(execution.get("exit_code")) is not int
        or not log
        or b"CalculiX Version 2.23" not in log
    ):
        raise ValueError(
            "Independent native CalculiX process, monitor and log required"
        )
    if (
        execution.get("pressure_flags_seen") != [1]
        or execution.get("memory_stop_threshold_bytes") != MEMORY_BYTES
        or execution.get("memory_hard_cap") is not False
    ):
        raise ValueError("Registered native structural resource monitor required")
    if completed and (
        execution.get("exit_code") != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
    ):
        raise ValueError("Complete native exit0 structural execution required")
    for key in (
        "elapsed_s",
        "max_sampled_rss_bytes",
        "max_sampled_footprint_bytes",
        "process_child_lifetime_max_rss_bytes",
    ):
        value = execution.get(key)
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Finite observed native resource metrics required")
    if completed and (
        execution["elapsed_s"] > 120
        or max(
            execution["max_sampled_rss_bytes"], execution["max_sampled_footprint_bytes"]
        )
        > MEMORY_BYTES
    ):
        raise ValueError("Completed structural execution exceeded registered resources")


def saved_profile(spec, settings, proposal, inputs):
    """Separate immutable legacy scalar records from the supported v2 family."""
    if spec.adapter_version == "1":
        levels = {
            entry["name"]: tuple(entry["divisions_xyz"])
            for entry in proposal["mesh_levels"]
        }
        return levels, {
            "adapter_version": "1",
            "mesh_family_sha256": None,
            "acceptance_eligible": False,
            "status": "UNAVAILABLE",
            "qualification": "UNSAFE_LEGACY_COARSE_ZERO_STRAIN_MODE"
            if settings["level"] == "coarse"
            else "LEGACY_PROFILE_NOT_ELIGIBLE_FOR_ACCEPTANCE",
        }
    if spec.adapter_version != "2":
        raise ValueError("UNAVAILABLE: unsupported saved structural adapter version")
    family = Path(inputs) / "mesh-family-erratum.json"
    if (
        MESH_FAMILY_SHA256 == "0" * 64
        or settings.get("mesh_family_sha256") != MESH_FAMILY_SHA256
        or family.is_symlink()
        or file_digest(family, 256 * 1024)[1] != MESH_FAMILY_SHA256
    ):
        raise ValueError("Pinned corrected mesh-family erratum required")
    return LEVELS, {
        "adapter_version": "2",
        "mesh_family_sha256": MESH_FAMILY_SHA256,
        "acceptance_eligible": True,
        "status": "PASS_SUPPORTED_PROFILE",
        "qualification": "Corrected registered family only; no general rank claim",
    }


def load_accepted(job):
    """Recheck saved bytes and reparse DAT, independent of current source hashes.

    Deliberately does not call verify_case: historical accepted cases remain
    inspectable when the current implementation changes.
    """
    job = Path(job)
    spec, record = _captured(job)
    settings = json.loads(spec.settings_json)
    if (
        spec.adapter_id != "calculix.cantilever3d"
        or spec.adapter_version not in {"1", "2"}
        or spec.data_class != "analysis"
        or settings["mode"] != "normal"
        or settings["level"] not in LEVELS
    ):
        raise ValueError("Registered normal structural profile required")
    if file_digest(job / "result.json", 2_000_000)[1] != record["result_sha256"]:
        raise ValueError("Accepted structural receipt changed")
    receipt = validate_accepted(spec, record, _json(job / "result.json"))
    names = _inventory(job, "artifacts", receipt["artifacts"])
    required = {
        MAIN,
        "beam.dat",
        "beam.inp",
        "solver.log",
        "solver-process.json",
        "simulation-monitor.json",
        "input-verification.json",
    }
    if not required <= names:
        raise ValueError("Complete accepted native beam artifacts required")
    artifacts, inputs = job / "artifacts", job / "inputs"
    data = _json(artifacts / MAIN)
    proposal, beam, material, force = protocol((inputs / "proposal.json").read_bytes())
    level = settings["level"]
    levels, profile = saved_profile(spec, settings, proposal, inputs)
    mesh = mesh_from_dict(_json(inputs / "mesh.json"), beam)
    geometry = _json(inputs / "geometry.json")
    operating, references = quantities(beam, material, force)
    if (
        spec.geometry.sha256 != _hash((inputs / "geometry.json").read_bytes())
        or geometry.get("geometry") != beam.to_dict()
        or data.get("component_id") != geometry.get("component_id")
        or _json(inputs / "material.json") != material.to_dict()
        or spec.mesh is None
        or spec.mesh.sha256 != _hash(mesh.bytes())
        or (spec.operating_conditions, spec.reference_quantities)
        != (operating, references)
        or spec.material_sources != (material.source,)
    ):
        raise ValueError(
            "Saved structural geometry/material/quantities contract differs"
        )
    if mesh.bytes() != generate_mesh(beam, levels[level]).bytes():
        raise ValueError("Saved structural mesh differs from registered level")
    if spec.adapter_version == "2" and (
        data.get("mesh_family_sha256") != MESH_FAMILY_SHA256
        or data.get("input_verification", {}).get("sampling_profile")
        != supported_sampling(mesh)
    ):
        raise ValueError(
            "Corrected structural sampling profile and analysis pin required"
        )
    if (inputs / "beam.inp").read_bytes() != (artifacts / "beam.inp").read_bytes():
        raise ValueError("Executed native deck differs from captured deck")
    verify_deck((inputs / "beam.inp").read_bytes(), beam, material, mesh, force)
    dat = (artifacts / "beam.dat").read_bytes()
    output = parse_dat(dat, mesh)
    assessment = assess_output(
        beam, material, mesh, output, force, fine=level == "fine"
    )
    expected = {
        "schema_version": 1,
        "data_class": "analysis",
        "fingerprint": spec.fingerprint,
        "source_geometry": spec.to_dict()["geometry"],
        "mesh": spec.to_dict()["mesh"],
        "level": level,
        "source_policy_sha256": PROPOSAL_SHA256,
        "material": material.to_dict(),
        "frame": spec.frame,
        "solver": {"name": spec.solver_name, "version": spec.solver_version},
        "assessment": assessment,
        "physical_validation": "not_validated",
        "raw_DAT": {"name": "beam.dat", "bytes": len(dat), "sha256": _hash(dat)},
        "native_table_coverage": {
            "displacements": len(output.displacements),
            "reactions": len(output.reactions),
            "stresses": len(output.stresses),
            "original_coordinates": len(output.coordinates),
        },
    }
    if any(data.get(k) != v for k, v in expected.items()):
        raise ValueError(
            "Cached structural analysis disagrees with independently parsed DAT"
        )
    execution = _json(artifacts / "simulation-monitor.json")
    marker = _json(artifacts / "solver-process.json")
    _native(execution, marker, (artifacts / "solver.log").read_bytes(), completed=True)
    checks = [
        {"name": c["name"], "status": "passed" if c["status"] == "PASS" else "failed"}
        for c in assessment["checks"]
    ]
    if (
        data["native_execution"] != execution
        or data["worker_environment"]["implementation_sha256"]
        != settings["implementation_sha256"]
        or receipt["numerical_checks"]["checks"] != checks
        or receipt["numerical_checks"]["status"]
        != ("passed" if assessment["status"] == "PASS" else "failed")
    ):
        raise ValueError("Accepted structural execution or numerical state disagrees")
    if data.get("quality_states") != {
        "setup": "PASS",
        "execution": "PASS",
        "numerical": assessment["status"],
        "experimental": "UNAVAILABLE",
    }:
        raise ValueError("Cached structural quality states disagree")
    if (
        settings["proposal_sha256"] != PROPOSAL_SHA256
        or settings["binary"]["receipt_sha256"] != RUNTIME_SHA256
        or settings["resource_policy"] != resource_policy("normal")
        or spec.solver_name != "CalculiX"
        or settings["binary"]["sha256"] != proposal["runtime"]["binary_sha256"]
        or _hash((inputs / "runtime-receipt.json").read_bytes()) != RUNTIME_SHA256
    ):
        raise ValueError("Saved structural controls differ from registered proposal")
    controls = {
        "geometry": spec.to_dict()["geometry"],
        "component_id": _json(inputs / "geometry.json")["component_id"],
        "geometry_sha256": _hash((inputs / "geometry.json").read_bytes()),
        "material_sha256": _hash((inputs / "material.json").read_bytes()),
        "proposal_sha256": PROPOSAL_SHA256,
        "runtime_receipt_sha256": RUNTIME_SHA256,
        "adapter_version": profile["adapter_version"],
        "mesh_family_sha256": profile["mesh_family_sha256"],
        "implementation_sha256": settings["implementation_sha256"],
        "resource_policy": settings["resource_policy"],
        **{
            key: spec.to_dict()[key]
            for key in (
                "operating_conditions",
                "reference_quantities",
                "material_sources",
                "frame",
                "unit_convention",
                "solver_name",
                "solver_version",
            )
        },
    }
    qualified = assessment
    if not profile["acceptance_eligible"]:
        qualified = {
            **assessment,
            "status": "UNAVAILABLE",
            "original_scalar_status": assessment["status"],
            "qualification": profile["qualification"],
        }
    return {
        "data": data,
        "assessment": qualified,
        "acceptance_eligible": profile["acceptance_eligible"],
        "profile": profile,
        "controls": controls,
        "native_execution": execution,
    }


def fresh_cleanup(job):
    """Read-only fresh PID/group queries; never signal persisted identifiers."""
    record = _json(Path(job) / "record.json")
    owner = record.get("owner") or {}
    pids = {owner.get("supervisor_pid"), owner.get("adapter_pid")}
    groups = {owner.get("supervisor_pid")}
    marker = Path(job) / "work/solver-process.json"
    if marker.is_file():
        process = _json(marker)
        pids.update((process.get("pid"), process.get("parent_pid")))
        groups.add(process.get("pgid"))
    queries = []
    for kind, identifiers in (("pid", pids), ("group", groups)):
        for value in sorted(i for i in identifiers if type(i) is int and i > 0):
            arguments = (
                ["/bin/ps", "-p", str(value), "-o", "pid=,ppid=,pgid=,stat="]
                if kind == "pid"
                else ["/usr/bin/pgrep", "-g", str(value)]
            )
            result = subprocess.run(
                arguments,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=5,
            )
            queries.append(
                {
                    "kind": kind,
                    "id": value,
                    "exit_code": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                }
            )
    passed = bool(queries) and all(
        q["exit_code"] == 1 and not q["stdout"].strip() and not q["stderr"].strip()
        for q in queries
    )
    return {
        "status": "PASS" if passed else "FAIL",
        "queries": queries,
        "signals_sent": False,
        "basis": "Fresh absence only; PID reuse is not killed",
    }


def diagnostic_assessment(job):
    spec, record = _captured(Path(job))
    settings = json.loads(spec.settings_json)
    mode = settings["mode"]
    if (
        mode not in {"underconstrained", "missing_material"}
        or spec.adapter_id != "calculix.beam_diagnostic"
        or spec.adapter_version != "2"
    ):
        raise ValueError("Registered intentional negative profile required")
    inputs, work = Path(job) / "inputs", Path(job) / "work"
    _, beam, material, force = protocol((inputs / "proposal.json").read_bytes())
    mesh = mesh_from_dict(_json(inputs / "mesh.json"), beam)
    saved_profile(spec, settings, _json(inputs / "proposal.json"), inputs)
    supported_sampling(mesh)
    normal = generate_deck(beam, material, mesh, force)
    verify_deck(normal, beam, material, mesh, force)
    if (
        settings["level"] != "coarse"
        or mesh.bytes() != generate_mesh(beam, LEVELS["coarse"]).bytes()
        or (inputs / "beam.inp").read_bytes() != diagnostic_deck(normal, mode)
        or _hash((inputs / "diagnostic-plan.json").read_bytes()) != NEGATIVE_SHA256
    ):
        raise ValueError("Exact registered intentional invalid setup required")
    rejected = False
    try:
        verify_deck((inputs / "beam.inp").read_bytes(), beam, material, mesh, force)
    except ValueError:
        rejected = True
    execution, marker = (
        _json(work / "simulation-monitor.json"),
        _json(work / "solver-process.json"),
    )
    _native(execution, marker, (work / "solver.log").read_bytes(), completed=False)
    accepted_absent = not (Path(job) / "result.json").exists()
    reason = execution.get("reason", "")
    if (
        execution["exit_code"] == 0
        and execution["status"] == "executed_not_yet_numerically_validated"
    ):
        kind = "worker_publication_refusal_after_native_exit0"
        forced = _json(work / "diagnostic-execution.json")
        native_outcome = (
            forced.get("accepted_publication_allowed") is False
            and forced.get("mode") == mode
        )
    elif reason == "solver_timeout":
        kind, native_outcome = "native_timeout", True
    elif reason.startswith("native_CalculiX_error:"):
        kind, native_outcome = "native_error_output_detected_and_stopped", True
    elif reason.startswith("solver_exit_"):
        kind, native_outcome = "native_nonzero_exit", True
    else:
        kind, native_outcome = "other_monitor_or_worker_stop", False
    passed = (
        rejected
        and accepted_absent
        and native_outcome
        and record["state"] in {"failed", "timed_out"}
    )
    return {
        "status": "PASS" if passed else "FAIL",
        "status_scope": "Negative assertion only",
        "ordinary_valid_setup_verifier_rejected": rejected,
        "accepted_result_absent": accepted_absent,
        "actual_native_outcome": kind,
        "native_execution": execution,
        "physical_validation": "not_validated",
    }


def _freeze(directory, hashes):
    destination = directory / "execution-source"
    destination.mkdir()
    for name, checksum in hashes.items():
        raw = (ROOT / "src/aeroworkbench" / name).read_bytes()
        if _hash(raw) != checksum:
            raise ValueError("Structural source changed while freezing provenance")
        target = destination / (name + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    shutil.copyfile(__file__, destination / "runner.py.txt")


def normal_case_outcome(job):
    """Keep a failed worker's cause before considering accepted-result loading."""
    job = Path(job)
    record = _json(job / "record.json")
    summary = {
        "status": "FAIL",
        "state": record["state"],
        "terminal_reason": record.get("reason"),
    }
    if record["state"] != "completed":
        error_path = job / "work/worker-error.json"
        if error_path.exists():
            try:
                error = _json(error_path)
                summary["worker_error"] = {
                    key: str(error.get(key, ""))[:2000]
                    for key in ("error_type", "error")
                }
                summary.update(summary["worker_error"])
            except (OSError, TypeError, ValueError) as error:
                summary["worker_error_summary_unavailable"] = str(error)[:2000]
        return summary, None
    observed = load_accepted(job)
    summary.update(
        status=observed["assessment"]["status"],
        acceptance_eligible=observed["acceptance_eligible"],
        profile=observed["profile"],
        native_execution=observed["native_execution"],
        assessment=observed["assessment"],
    )
    return summary, observed


def run_case(
    directory,
    level,
    *,
    mode="normal",
    plan_path=None,
    plan_sha256=None,
    engine=None,
    project_id=None,
    revision_id=None,
    component_id=None,
):
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    report = {
        "schema_version": 1,
        "status": "FAIL",
        "level": level,
        "mode": mode,
        "physical_validation": "not_validated",
        "execution_plan_sha256": plan_sha256,
    }
    started, observed, job = time.monotonic(), None, None
    before = implementation_hashes()
    _freeze(directory, before)
    report.update(
        execution_sources_before=before, runner_sha256=_runner_hash(), git_head=_head()
    )
    try:
        verify_plan(plan_path, plan_sha256)
        with _heavy_lease():
            report.update(
                pressure_before=memory_pressure_flag(),
                disk_free_before=shutil.disk_usage(directory).free,
            )
            if (
                report["pressure_before"] != 1
                or report["disk_free_before"] < DISK_RESERVE
            ):
                raise ValueError("Normal pressure1 and512MiB disk reserve required")
            engine = engine or binary()
            spec, sources = capture_case(
                directory / "capture",
                engine,
                ROOT / "benchmarks/structural-beam",
                level,
                mode=mode,
                project_id=project_id,
                revision_id=revision_id,
                component_id=component_id,
            )
            job = directory / "jobs" / spec.id
            report.update(job_id=spec.id, fingerprint=spec.fingerprint)
            write_json(directory / "run.json", report)
            with closing(
                JobManager(
                    directory / "jobs",
                    worker_python=sys.executable,
                    adapters=(adapter_for(engine, diagnostic=mode != "normal"),),
                )
            ) as manager:
                manager.note_geometry(spec.geometry)
                manager.note_settings(spec.case_id, spec.settings_digest)
                identifier, fresh = manager.submit(spec, sources)
                if not fresh or identifier != spec.id:
                    raise ValueError(
                        "Fresh independently owned structural job required"
                    )
                print(
                    json.dumps(
                        {
                            "event": "started",
                            "job_id": identifier,
                            "level": level,
                            "mode": mode,
                        }
                    ),
                    flush=True,
                )
                previous, deadline = None, time.monotonic() + spec.timeout_s + 10
                while True:
                    if manager.fatal_error:
                        raise RuntimeError(manager.fatal_error)
                    record = manager.store.get(identifier)
                    if record.get("progress") != previous:
                        previous = record.get("progress")
                        print(
                            json.dumps(
                                {
                                    "event": "progress",
                                    "job_id": identifier,
                                    "progress": previous,
                                }
                            ),
                            flush=True,
                        )
                    if record["state"] in TERMINAL:
                        break
                    if (
                        time.monotonic() > deadline
                        or shutil.disk_usage(directory).free < DISK_RESERVE
                    ):
                        manager.cancel(identifier)
                        raise ValueError(
                            "Parent structural deadline or disk reserve stop"
                        )
                    time.sleep(0.1)
            # Manager is fully closed before accepted-data use or fresh PID queries.
            record = _json(job / "record.json")
            report.update(state=record["state"], terminal_reason=record.get("reason"))
            if mode == "normal":
                summary, observed = normal_case_outcome(job)
                report.update(summary)
            else:
                report["diagnostic_assertion"] = diagnostic_assessment(job)
                report["status"] = report["diagnostic_assertion"]["status"]
    except Exception as error:
        report.update(status="FAIL", error_type=type(error).__name__, error=str(error))
    finally:
        report["elapsed_s"] = time.monotonic() - started
        for name, check in (
            ("execution_sources_after", implementation_hashes),
            ("runner_sha256_after", _runner_hash),
            ("pressure_after", memory_pressure_flag),
            ("disk_free_after", lambda: shutil.disk_usage(directory).free),
        ):
            try:
                report[name] = check()
            except Exception as error:
                report.setdefault("finalization_errors", {})[name] = str(error)
        report["sources_unchanged"] = before == report.get(
            "execution_sources_after"
        ) and report["runner_sha256"] == report.get("runner_sha256_after")
        if job is not None and (job / "record.json").is_file():
            try:
                record = _json(job / "record.json")
                report.update(
                    state=record["state"], terminal_reason=record.get("reason")
                )
                if (job / "work/simulation-monitor.json").is_file():
                    report["observed_native_monitor"] = _json(
                        job / "work/simulation-monitor.json"
                    )
                report["cleanup"] = fresh_cleanup(job)
            except Exception as error:
                report["cleanup"] = {
                    "status": "FAIL",
                    "error": str(error),
                    "signals_sent": False,
                }
        if (
            not report["sources_unchanged"]
            or report.get("cleanup", {}).get("status") != "PASS"
            or report.get("pressure_after") != 1
            or report.get("disk_free_after", 0) < DISK_RESERVE
            or report.get("finalization_errors")
        ):
            report["status"] = "FAIL"
        write_json(directory / "run.json", report)
    print(
        json.dumps(
            {
                "event": "finished",
                "status": report["status"],
                "directory": str(directory),
            }
        ),
        flush=True,
    )
    return report, observed


def expansion_allowed(report):
    native = report.get("native_execution", {})
    values = [
        native.get(key)
        for key in (
            "max_sampled_rss_bytes",
            "max_sampled_footprint_bytes",
            "process_child_lifetime_max_rss_bytes",
        )
    ]
    return (
        report.get("status") == "PASS"
        and report.get("sources_unchanged") is True
        and report.get("cleanup", {}).get("status") == "PASS"
        and report.get("pressure_after") == 1
        and native.get("pressure_flags_seen") == [1]
        and all(
            isinstance(v, (int, float)) and math.isfinite(v) and v >= 0 for v in values
        )
        and values[-1] > 0
        and max(values) < PILOT_PEAK_FRACTION * MEMORY_BYTES
        and 0 < native.get("elapsed_s", math.inf) < PILOT_ELAPSED_LIMIT
    )


def assess_study(cases, negatives):
    complete = (
        len(cases) == 3
        and [c.get("level") for c in cases] == list(LEVELS)
        and all(c.get("data") is not None for c in cases)
    )
    common, change = False, None
    fine = None
    if complete:
        common = all(
            c["data"]["controls"] == cases[0]["data"]["controls"] for c in cases
        )
        medium = cases[1]["data"]["assessment"]["tip_area_average_displacement_z_m"]
        fine = cases[2]["data"]["assessment"]
        value = fine["tip_area_average_displacement_z_m"]
        change = abs(value - medium) / abs(value) if value else None
    positive = (
        complete
        and common
        and MESH_FAMILY_SHA256 != "0" * 64
        and all(
            c["data"].get("acceptance_eligible") is True
            and c["data"]["controls"].get("adapter_version") == "2"
            and c["data"]["controls"].get("mesh_family_sha256") == MESH_FAMILY_SHA256
            for c in cases
        )
        and all(c["execution"]["status"] == "PASS" for c in cases)
        and change is not None
        and change <= 0.005
        and fine["tip_EB_relative_error"] <= 0.01
        and fine["stress"]["native_region_relative_RMS_error"] <= 0.05
        and len(fine["stress"]["fixed_physical_probes"]) == 2
        and all(
            p["relative_error"] <= 0.05 for p in fine["stress"]["fixed_physical_probes"]
        )
    )
    negative = (
        len(negatives) == 2
        and {c["mode"] for c in negatives} == {"underconstrained", "missing_material"}
        and all(c["status"] == "PASS" for c in negatives)
    )
    return {
        "status": "PASS" if positive and negative else "FAIL",
        "positive_status": "PASS" if positive else "FAIL",
        "negative_assertions_status": "PASS" if negative else "FAIL",
        "common_controls_verified": common,
        "positive_levels_complete": complete,
        "medium_fine_tip_relative_change": change,
        "medium_fine_change_limit": 0.005,
        "scope": (
            "Three registered grids only; no order, Richardson, GCI, "
            "physical validation or strength allowable"
        ),
        "physical_validation": "not_validated",
    }


def controlled_study(directory, *, plan_path=None, plan_sha256=None, engine=None):
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    verify_plan(plan_path, plan_sha256)
    cases, negatives = [], []
    report = {
        "status": "FAIL",
        "cases": cases,
        "negative_cases": negatives,
        "physical_validation": "not_validated",
    }
    ids = {name: new_id() for name in ("project_id", "revision_id", "component_id")}
    try:
        for level in LEVELS:
            execution, data = run_case(
                directory / level,
                level,
                plan_path=plan_path,
                plan_sha256=plan_sha256,
                engine=engine,
                **ids,
            )
            cases.append({"level": level, "execution": execution, "data": data})
            if level != "fine" and not expansion_allowed(execution):
                report["later_levels_unrun_reason"] = (
                    "Previous numerical/resource/cleanup gate did not pass"
                )
                break
        for mode in ("underconstrained", "missing_material"):
            execution, _ = run_case(
                directory / mode,
                "coarse",
                mode=mode,
                plan_path=plan_path,
                plan_sha256=plan_sha256,
                engine=engine,
                **ids,
            )
            negatives.append(execution)
        report.update(assess_study(cases, negatives))
    finally:
        write_json(directory / "study.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "case", "study"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--level", choices=tuple(LEVELS), default="coarse")
    parser.add_argument(
        "--mode",
        choices=("normal", "underconstrained", "missing_material"),
        default="normal",
    )
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--plan-sha256")
    args = parser.parse_args()
    if args.action == "plan":
        args.directory.mkdir(parents=True, exist_ok=False)
        target = args.directory / "execution-plan.json"
        write_json(target, prospective_plan())
        print(
            json.dumps(
                {
                    "plan": str(target),
                    "sha256": _hash(target.read_bytes()),
                    "native_execution": "UNRUN",
                }
            )
        )
        return
    if args.action == "study":
        report = controlled_study(
            args.directory, plan_path=args.plan, plan_sha256=args.plan_sha256
        )
    else:
        report, _ = run_case(
            args.directory,
            args.level,
            mode=args.mode,
            plan_path=args.plan,
            plan_sha256=args.plan_sha256,
        )
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
