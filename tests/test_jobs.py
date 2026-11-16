"""Actual external SYNTHETIC workers; none of these tests validate a solver."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import venv
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.job_store import JobStore
from aeroworkbench.domain.jobs import (
    GeometryStamp,
    InputFile,
    JobSpec,
    MeshStamp,
    QuantityInput,
)
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.contracts import SYNTHETIC
from aeroworkbench.workers.manager import JobManager


def synthetic_spec(geometry=None, case_id=None, **settings):
    return JobSpec(
        new_id(),
        case_id or new_id(),
        geometry
        or GeometryStamp(
            new_id(),
            new_id(),
            "a" * 64,
            "synthetic_fixture",
            "1",
            "aircraft_frd",
            "rad",
        ),
        SYNTHETIC.id,
        SYNTHETIC.version,
        SYNTHETIC.solver_name,
        SYNTHETIC.solver_version,
        "synthetic",
        "aircraft_frd",
        "SI_explicit_quantities",
        (QuantityInput("synthetic_condition", 1, "1", "SYNTHETIC lifecycle fixture"),),
        (
            QuantityInput(
                "synthetic_reference", 1, "m", "SYNTHETIC not a real reference"
            ),
        ),
        ("not_applicable: SYNTHETIC lifecycle; no physical material",),
        (),
        json.dumps(settings),
    )


def wait_for(predicate, timeout=6):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for lifecycle event")


def alive(pid):
    query = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True
    )
    return (
        query.returncode == 0
        and bool(query.stdout.strip())
        and not query.stdout.strip().startswith("Z")
    )


class JobContractTests(unittest.TestCase):
    def test_only_trusted_adapter_registration_can_raise_workspace_budget(self):
        large = replace(
            SYNTHETIC, id="synthetic.large_workspace", workspace_bytes=16 * 1024 * 1024
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            work = root / "work"
            work.mkdir()
            with (work / "synthetic-output.bin").open("wb") as stream:
                stream.truncate(9 * 1024 * 1024)
            manager = JobManager(
                root / "jobs", adapters=(SYNTHETIC, large), autostart=False
            )
            try:
                spec = synthetic_spec(workspace_bytes=16 * 1024 * 1024)
                with self.assertRaisesRegex(ValueError, "workspace exceeds"):
                    manager._workspace_bound(work, spec.adapter_id)
                manager._workspace_bound(work, large.id)
                with (work / "synthetic-output.bin").open("wb") as stream:
                    stream.truncate(16 * 1024 * 1024 + 1)
                with self.assertRaisesRegex(ValueError, "workspace exceeds"):
                    manager._workspace_bound(work, large.id)
            finally:
                manager.close()
        for value in (True, 0, 16 * 1024 * 1024 + 1):
            with self.assertRaises(ValueError):
                replace(SYNTHETIC, workspace_bytes=value)

    def test_configured_venv_runtime_is_retained_through_supervisor_and_adapter(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / "isolated-python"
            venv.EnvBuilder(with_pip=False).create(prefix)
            manager = JobManager(
                Path(temp) / "jobs", worker_python=prefix / "bin/python"
            )
            try:
                spec = synthetic_spec(expected_python_prefix=str(prefix))
                manager.submit(spec)
                self.assertEqual(manager.wait(spec.id)["state"], "completed")
            finally:
                manager.close()

    def test_cancellation_at_publication_boundary_prevents_accepted_result(self):
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root, autostart=False)
            publish = manager._publish

            def cancel_before_publication(spec, *args):
                # Inject the scheduling boundary; the worker/processes are real.
                self.assertTrue(manager.cancel(spec.id))
                return publish(spec, *args)

            manager._publish = cancel_before_publication
            try:
                spec = synthetic_spec()
                manager.submit(spec)
                manager.start()
                self.assertEqual(manager.wait(spec.id)["state"], "cancelled")
                self.assertIsNone(manager.store.result(spec.id))
                self.assertFalse((Path(root) / spec.id / "result.json").exists())
            finally:
                manager.close()

    def test_context_io_failure_is_fail_closed_and_same_context_can_resynchronize(self):
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root, autostart=False)
            try:
                spec = synthetic_spec()
                manager.submit(spec)
                changed = replace(spec.geometry, revision_id=new_id())
                with patch(
                    "aeroworkbench.adapters.job_store.write_json",
                    side_effect=OSError("synthetic storage failure"),
                ):
                    with self.assertRaises(OSError):
                        manager.note_geometry(changed)
                self.assertEqual(
                    manager.store.get(spec.id)["freshness"]["reasons"],
                    ["context_sync_failed"],
                )
                manager.note_geometry(changed)
                self.assertFalse(manager.store.context_error)
                self.assertIn(
                    "geometry_changed",
                    manager.store.get(spec.id)["freshness"]["reasons"],
                )
            finally:
                manager.close()

    def test_strict_portable_provenance_roundtrip_and_content_identity(self):
        spec = synthetic_spec(duration_s=0.05)
        raw = spec.to_dict()
        self.assertEqual(JobSpec.from_dict(raw), spec)
        self.assertEqual(replace(spec, id=new_id()).fingerprint, spec.fingerprint)
        self.assertNotEqual(
            replace(spec, settings_json='{"duration_s":0.2}').settings_digest,
            spec.settings_digest,
        )
        bad_cases = (
            dict(data_class="real"),
            dict(material_sources=()),
            dict(frame="gltf"),
            dict(unit_convention="implicit"),
            dict(timeout_s=float("nan")),
            dict(schema_version=True),
        )
        for changes in bad_cases:
            with self.assertRaises(ValueError):
                replace(spec, **changes)
        raw["operating_conditions"] = None
        with self.assertRaises(ValueError):
            JobSpec.from_dict(raw)
        with self.assertRaises(ValueError):
            InputFile("../escape", "a" * 64, 1, "geometry")
        with self.assertRaises(ValueError):
            replace(spec, mesh=MeshStamp(new_id(), "b" * 64))
        with self.assertRaises(ValueError):
            replace(spec.geometry, length_unit="implicit")
        with self.assertRaises(ValueError):
            replace(spec, geometry=replace(spec.geometry, representation="brep"))

    def test_actual_queue_duplicate_results_and_three_separate_validation_levels(self):
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root)
            try:
                first = synthetic_spec(duration_s=0.15)
                self.assertEqual(manager.submit(first), (first.id, True))
                self.assertEqual(
                    manager.submit(replace(first, id=new_id())), (first.id, False)
                )
                second = synthetic_spec(duration_s=0.05)
                manager.submit(second)
                a = manager.wait(first.id)
                b = manager.wait(second.id)
                self.assertEqual((a["state"], b["state"]), ("completed", "completed"))
                self.assertGreaterEqual(b["started_at"], a["finished_at"])
                self.assertNotEqual(a["owner"]["supervisor_pid"], os.getpid())
                self.assertFalse(alive(a["owner"]["supervisor_pid"]))
                self.assertFalse(alive(a["owner"]["adapter_pid"]))
                result = manager.store.result(first.id)
                self.assertEqual(result["data_class"], "synthetic")
                self.assertTrue(result["label"].startswith("SYNTHETIC"))
                self.assertEqual(result["numerical_checks"]["status"], "passed")
                self.assertEqual(
                    result["physical_validation"]["status"], "not_applicable_synthetic"
                )
                self.assertEqual(result["engineering_validity"], "not_established")
                self.assertTrue(a["events"])
            finally:
                manager.close()

    def test_crashes_partial_zero_exit_invalid_physical_claim_and_log_flood(self):
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root)
            try:
                for mode in (
                    "crash",
                    "partial",
                    "zero_no_result",
                    "invalid_result",
                    "false_analysis",
                    "physical_claim",
                    "log_flood",
                    "forge_finished",
                ):
                    spec = synthetic_spec(mode=mode, duration_s=0.01)
                    manager.submit(spec)
                    result = manager.wait(spec.id)
                    self.assertEqual(result["state"], "failed", (mode, result))
                    self.assertIsNone(manager.store.result(spec.id))
                    self.assertFalse((Path(root) / spec.id / "result.json").exists())
                    self.assertLessEqual(
                        (Path(root) / spec.id / "worker.log").stat().st_size, 65536
                    )
                    if mode == "partial":
                        self.assertTrue(
                            (
                                Path(root) / spec.id / "work/synthetic-partial.txt"
                            ).exists()
                        )
                fake = replace(synthetic_spec(), data_class="analysis")
                with self.assertRaises(ValueError):
                    manager.submit(fake)
            finally:
                manager.close()

    def test_numerical_failure_is_completed_execution_and_never_physical_pass(self):
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root)
            try:
                spec = synthetic_spec(mode="numerical_fail")
                manager.submit(spec)
                self.assertEqual(manager.wait(spec.id)["state"], "completed")
                result = manager.store.result(spec.id)
                self.assertEqual(result["numerical_checks"]["status"], "failed")
                self.assertEqual(result["engineering_validity"], "not_established")
            finally:
                manager.close()

    def test_cancel_timeout_descendant_cleanup_and_unrelated_process_survives(self):
        unrelated = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"]
        )
        try:
            with tempfile.TemporaryDirectory() as root:
                manager = JobManager(root)
                try:
                    spec = synthetic_spec(mode="spawn_child", duration_s=10)
                    manager.submit(spec)
                    child = Path(root) / spec.id / "work/synthetic-child.json"
                    wait_for(child.exists)
                    pid = json.loads(child.read_text())["pid"]
                    manager.cancel(spec.id)
                    self.assertEqual(manager.wait(spec.id)["state"], "cancelled")
                    wait_for(lambda: not alive(pid))
                    self.assertIsNone(unrelated.poll())
                    timed = replace(synthetic_spec(duration_s=10), timeout_s=0.35)
                    manager.submit(timed)
                    self.assertEqual(manager.wait(timed.id)["state"], "timed_out")
                    self.assertIsNone(manager.store.result(timed.id))
                finally:
                    manager.close()
        finally:
            unrelated.terminate()
            unrelated.wait(timeout=3)

    def test_geometry_settings_stale_running_results_and_queued_jobs(self):
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root)
            try:
                spec = synthetic_spec(duration_s=0.25)
                manager.submit(spec)
                wait_for(lambda: manager.store.get(spec.id)["state"] == "running")
                changed = replace(spec.geometry, revision_id=new_id(), sha256="b" * 64)
                manager.note_geometry(changed)
                self.assertEqual(manager.wait(spec.id)["state"], "completed")
                self.assertEqual(
                    manager.store.result(spec.id)["freshness"]["status"], "stale"
                )
                with self.assertRaises(ValueError):
                    manager.submit(replace(spec, id=new_id()))
                manager.note_geometry(spec.geometry)
                self.assertEqual(
                    manager.store.result(spec.id)["freshness"]["status"], "current"
                )
                manager.note_settings(spec.case_id, "c" * 64)
                self.assertIn(
                    "settings_changed",
                    manager.store.result(spec.id)["freshness"]["reasons"],
                )
                manager.note_settings(spec.case_id, spec.settings_digest)
                self.assertEqual(
                    manager.store.result(spec.id)["freshness"]["status"], "current"
                )
                manager.note_geometry(replace(spec.geometry, length_unit="mm"))
                self.assertIn(
                    "geometry_changed",
                    manager.store.result(spec.id)["freshness"]["reasons"],
                )
                manager.note_geometry(spec.geometry)
            finally:
                manager.close()
        with tempfile.TemporaryDirectory() as root:
            manager = JobManager(root, autostart=False)
            try:
                cancelled = synthetic_spec()
                manager.submit(cancelled)
                manager.cancel(cancelled.id)
                self.assertEqual(manager.store.get(cancelled.id)["state"], "cancelled")
                self.assertIsNone(manager.store.get(cancelled.id)["owner"])
                spec = synthetic_spec()
                manager.submit(spec)
                manager.note_geometry(replace(spec.geometry, revision_id=new_id()))
                manager.start()
                self.assertEqual(manager.wait(spec.id)["reason"], "stale_before_start")
                self.assertIsNone(manager.store.get(spec.id)["owner"])
            finally:
                manager.close()

    def test_inputs_are_snapshotted_and_artifact_tampering_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = base / "input.txt"
            source.write_text("SYNTHETIC input\n")
            raw = source.read_bytes()
            file = InputFile(
                source.name, hashlib.sha256(raw).hexdigest(), len(raw), "synthetic"
            )
            manager = JobManager(base / "jobs", autostart=False)
            try:
                spec = replace(synthetic_spec(), inputs=(file,))
                manager.submit(spec, {file.name: source})
                source.write_text(
                    "Changed original; captured input remains independent\n"
                )
                self.assertEqual(
                    (base / "jobs" / spec.id / "inputs" / file.name).read_bytes(), raw
                )
                manager.start()
                self.assertEqual(manager.wait(spec.id)["state"], "completed")
                artifact = base / "jobs" / spec.id / "artifacts/synthetic-output.txt"
                artifact.write_text("tampered")
                with self.assertRaises(ValueError):
                    manager.store.result(spec.id)
            finally:
                manager.close()

    def test_restart_preserves_queue_results_and_exclusive_owner(self):
        with tempfile.TemporaryDirectory() as root:
            first = JobManager(root, autostart=False)
            spec = synthetic_spec()
            first.submit(spec)
            try:
                with self.assertRaises(ValueError):
                    JobStore(root)
            finally:
                first.close()
            second = JobManager(root)
            try:
                self.assertEqual(second.wait(spec.id)["state"], "completed")
            finally:
                second.close()
            third = JobManager(root)
            try:
                self.assertEqual(third.store.result(spec.id)["data_class"], "synthetic")
            finally:
                third.close()

    def test_abrupt_manager_death_cleans_lease_and_restart_never_replays_running_job(
        self,
    ):
        with tempfile.TemporaryDirectory() as root:
            # A real separate controller is killed abruptly, not a mocked exit flag.
            spec = synthetic_spec(mode="spawn_child", duration_s=20)
            jobroot = Path(root) / "jobs"
            specfile = Path(root) / "spec.json"
            specfile.write_text(json.dumps(spec.to_dict()))
            script = """import json,os,sys,time
from pathlib import Path
from aeroworkbench.domain.jobs import JobSpec
from aeroworkbench.workers.manager import JobManager
spec=JobSpec.from_dict(json.loads(Path(sys.argv[2]).read_text()))
manager=JobManager(Path(sys.argv[1]));manager.submit(spec)
marker=Path(sys.argv[1])/spec.id/'work/synthetic-child.json'
while not marker.exists():time.sleep(.02)
os._exit(7)
"""
            parent = subprocess.Popen(
                [sys.executable, "-c", script, str(jobroot), str(specfile)],
                env=dict(
                    os.environ,
                    PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"),
                    PYTHONDONTWRITEBYTECODE="1",
                ),
            )
            self.assertEqual(parent.wait(timeout=10), 7)
            record = json.loads((jobroot / spec.id / "record.json").read_text())
            child = json.loads(
                (jobroot / spec.id / "work/synthetic-child.json").read_text()
            )
            wait_for(lambda: not alive(record["owner"]["supervisor_pid"]))
            wait_for(lambda: not alive(record["owner"]["adapter_pid"]))
            wait_for(lambda: not alive(child["pid"]))
            manager = JobManager(jobroot)
            try:
                self.assertEqual(manager.store.get(spec.id)["state"], "interrupted")
                self.assertIsNone(manager.store.result(spec.id))
                self.assertEqual(manager.submit(spec), (spec.id, False))
            finally:
                manager.close()
