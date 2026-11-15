"""Actual local SYNTHETIC protocol workers; no remote host or physics claims."""

import hashlib
import json
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.job_bundles import (
    accept_result_bundle,
    copy_bundle,
    create_job_bundle,
    execution_site,
    transfer_status,
    verify_bundle,
)
from aeroworkbench.domain.jobs import GeometryStamp, InputFile, JobSpec
from aeroworkbench.domain.remote_jobs import WorkerPolicy
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.bundle_runner import (
    query_status,
    request_cancel,
    run_fixture,
)
from aeroworkbench.workers.contracts import SYNTHETIC


def fixture_spec(**settings):
    return JobSpec(
        new_id(),
        new_id(),
        GeometryStamp(
            new_id(),
            new_id(),
            "a" * 64,
            "synthetic_fixture",
            "1",
            "aircraft_frd",
            "deg",
        ),
        SYNTHETIC.id,
        SYNTHETIC.version,
        SYNTHETIC.solver_name,
        SYNTHETIC.solver_version,
        "synthetic",
        "aircraft_frd",
        "SI_explicit_quantities",
        (),
        (),
        ("not_applicable: SYNTHETIC transfer/process test only",),
        (),
        json.dumps(settings),
    )


def wait_for(predicate, timeout=8):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        result = predicate()
        if result:
            return result
        time.sleep(0.02)
    raise AssertionError("Local fixture lifecycle event did not occur")


class RemoteBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.spec = fixture_spec(duration_s=0.05)

    def tearDown(self):
        self.temp.cleanup()

    def job(self, spec=None, name="request"):
        spec = spec or self.spec
        bundle = create_job_bundle(spec, {}, self.root / name)
        return Path(bundle["directory"]), bundle["sha256"]

    def execute(self):
        request, digest = self.job()
        result = run_fixture(
            request,
            digest,
            self.root / "worker",
            self.root / "result",
            worker_python=sys.executable,
        )
        return request, digest, Path(result["directory"]), result["sha256"]

    def test_existing_contract_round_trip_keeps_identity_and_explicit_fixture_origin(
        self,
    ):
        request, digest, result, returned_sha = self.execute()
        manifest = verify_bundle(result, returned_sha, kind="result")
        self.assertEqual(manifest["spec"], self.spec.to_dict())
        imported = accept_result_bundle(
            result, returned_sha, request, digest, self.root / "accepted"
        )
        self.assertEqual(imported["state"], "completed")
        receipt = json.loads((self.root / "accepted/result.json").read_text())
        self.assertEqual(receipt["data_class"], "synthetic")
        self.assertEqual(
            receipt["physical_validation"]["status"], "not_applicable_synthetic"
        )
        self.assertFalse(
            execution_site(self.root / "accepted", self.spec)["remote_verified"]
        )
        self.assertIn(
            "LOCAL FIXTURE", execution_site(self.root / "accepted", self.spec)["label"]
        )
        site_path = self.root / "accepted/execution-site.json"
        site = json.loads(site_path.read_text())
        site["remote_verified"] = True  # explicit forged-origin fixture
        site_path.write_text(json.dumps(site))
        with self.assertRaisesRegex(ValueError, "cannot claim"):
            execution_site(self.root / "accepted", self.spec)
        rerun = run_fixture(request, digest, self.root / "worker", result)
        self.assertTrue(rerun["reused"])
        self.assertEqual(rerun["sha256"], returned_sha)

    def test_status_is_read_only_idempotent_and_does_not_infer_remote_stop(self):
        request, digest, result, returned_sha = self.execute()
        path = self.root / "worker/status" / (self.spec.id + ".json")
        before, stamp = path.read_bytes(), path.stat().st_mtime_ns
        first = query_status(self.root / "worker", self.spec.id, digest)
        self.assertEqual(
            first, query_status(self.root / "worker", self.spec.id, digest)
        )
        self.assertEqual((before, stamp), (path.read_bytes(), path.stat().st_mtime_ns))
        self.assertEqual(first["result_bundle_sha256"], returned_sha)
        self.assertFalse(first["worker_confirmed_stopped"])
        self.assertEqual(
            query_status(self.root / "absent", self.spec.id, digest)["state"], "unknown"
        )

    def test_interrupted_transfer_resumes_verified_prefix_and_is_idempotent(self):
        payload = self.root / "payload"
        payload.write_bytes(b"SYNTHETIC bytes only\n" * 1000)
        raw = payload.read_bytes()
        spec = replace(
            self.spec,
            inputs=(
                InputFile(
                    "synthetic-payload.txt",
                    hashlib.sha256(raw).hexdigest(),
                    len(raw),
                    "reference",
                ),
            ),
        )
        bundle = create_job_bundle(
            spec, {"synthetic-payload.txt": payload}, self.root / "request"
        )
        source, digest, target = (
            Path(bundle["directory"]),
            bundle["sha256"],
            self.root / "received",
        )
        state = copy_bundle(source, target, digest, byte_budget=37)
        self.assertEqual(state["transfer"], "incomplete")
        self.assertEqual(state["worker_state"], "unknown")
        with self.assertRaises(ValueError):
            verify_bundle(target, digest)
        complete = copy_bundle(source, target, digest)
        self.assertEqual(complete["transfer"], "complete")
        self.assertEqual(complete, copy_bundle(source, target, digest))
        self.assertEqual(complete, transfer_status(target, digest))
        self.assertEqual((target / "inputs/synthetic-payload.txt").read_bytes(), raw)

    def test_modified_partial_prefix_and_result_artifact_are_rejected(self):
        request, digest, result, returned_sha = self.execute()
        target = self.root / "partial"
        copy_bundle(request, target, digest, byte_budget=5)
        partial = next((target / ".parts").iterdir())
        partial.write_bytes(b"WRONG")
        with self.assertRaisesRegex(ValueError, "prefix changed"):
            copy_bundle(request, target, digest)
        (result / "artifacts/synthetic-output.txt").write_text(
            "SYNTHETIC injected corruption"
        )
        with self.assertRaises(ValueError):
            accept_result_bundle(
                result, returned_sha, request, digest, self.root / "not-accepted"
            )
        self.assertFalse((self.root / "not-accepted").exists())

    def test_result_from_other_submission_and_linked_files_refuse(self):
        request, digest, result, returned_sha = self.execute()
        other = fixture_spec(duration_s=0.05)
        other_request, other_sha = self.job(other, "other-request")
        with self.assertRaisesRegex(ValueError, "another job"):
            accept_result_bundle(
                result, returned_sha, other_request, other_sha, self.root / "wrong-job"
            )
        (request / "spec.json").rename(request / "unlisted-original")
        (request / "spec.json").symlink_to(request / "unlisted-original")
        with self.assertRaises(ValueError):
            verify_bundle(request, digest)

    def test_cancel_request_requires_worker_confirmation_and_owned_child_cleanup(self):
        spec = fixture_spec(duration_s=5, mode="spawn_child")
        request, digest = self.job(spec)
        spool = self.root / "worker"
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(
                run_fixture,
                request,
                digest,
                spool,
                self.root / "result",
                worker_python=sys.executable,
            )
            childfile = (
                spool
                / "executions"
                / spec.id
                / "jobs"
                / spec.id
                / "work/synthetic-child.json"
            )
            wait_for(childfile.is_file)
            child = json.loads(childfile.read_text())["pid"]
            response = request_cancel(spool, spec, digest)
            self.assertFalse(response["worker_confirmed_stopped"])
            self.assertEqual(response["state"], "cancel_requested")
            self.assertEqual(response, request_cancel(spool, spec, digest))
            result = future.result(timeout=8)
        status = query_status(spool, spec.id, digest)
        self.assertEqual(status["state"], "cancelled")
        self.assertTrue(status["worker_confirmed_stopped"])
        manifest = verify_bundle(
            Path(result["directory"]), result["sha256"], kind="result"
        )
        self.assertTrue(
            manifest["metadata"]["cancellation"]["worker_confirmed_stopped"]
        )
        query = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(child)], capture_output=True, text=True
        )
        self.assertTrue(query.returncode != 0 or query.stdout.strip().startswith("Z"))
        self.assertFalse((Path(result["directory"]) / "result.json").exists())

    def test_queued_cancel_and_policy_cannot_authorize_paid_execution(
        self,
    ):
        request, digest = self.job()
        spool = self.root / "worker"
        self.assertFalse(
            request_cancel(spool, self.spec, digest)["worker_confirmed_stopped"]
        )
        result = run_fixture(
            request, digest, spool, self.root / "result", worker_python=sys.executable
        )
        self.assertEqual(
            query_status(spool, self.spec.id, digest)["state"], "cancelled"
        )
        with self.assertRaises(ValueError):
            WorkerPolicy(paid=True)
        with self.assertRaisesRegex(ValueError, "not implemented"):
            WorkerPolicy(
                paid=True, user_configured=True, max_cost=1, currency="USD"
            ).check(self.spec)
        with self.assertRaisesRegex(ValueError, "resource policy"):
            WorkerPolicy(max_memory_bytes=128 * 1024 * 1024).check(self.spec)
        self.assertFalse(
            verify_bundle(Path(result["directory"]), result["sha256"])["metadata"][
                "placement"
            ]["remote_verified"]
        )

    def test_injected_interrupted_record_is_not_replayed_or_claimed_stopped(self):
        from aeroworkbench.adapters.job_store import JobStore

        request, digest = self.job()
        spool = self.root / "worker"
        store = JobStore(spool / "executions" / self.spec.id / "jobs")
        store.submit(self.spec, {})
        store.update(
            self.spec.id, state="running"
        )  # injected persisted state, no real PID
        store.close()
        result = run_fixture(
            request, digest, spool, self.root / "result", worker_python=sys.executable
        )
        status = query_status(spool, self.spec.id, digest)
        self.assertEqual(status["state"], "interrupted")
        self.assertFalse(status["worker_confirmed_stopped"])
        self.assertFalse((Path(result["directory"]) / "result.json").exists())


if __name__ == "__main__":
    unittest.main()
