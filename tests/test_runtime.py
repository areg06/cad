"""Host-free limits and real-file recovery faults; native tests are separate."""

import hashlib
import json
import logging
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path

from test_persistence import snapshot

from aeroworkbench.adapters.bounded_logs import BoundedLog
from aeroworkbench.adapters.process_metrics import own_process_memory
from aeroworkbench.adapters.recovery_store import RecoveryStore, read_record
from aeroworkbench.adapters.runtime_state import RuntimeSession
from aeroworkbench.adapters.sidecar import (
    read_manifest,
    recover_manifest,
    write_manifest,
)
from aeroworkbench.domain.validation import UnsupportedSchema, new_id
from aeroworkbench.workers.resources import (
    Admission,
    AdmissionRejected,
    MeshData,
    MeshKey,
    RuntimePolicy,
    TessellationCache,
)


class ResourceTests(unittest.TestCase):
    def test_runtime_settings_validate_without_rewriting_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "runtime.json"
            data = {
                "schema_version": 1,
                "policy": asdict(RuntimePolicy(cache_entries=1)),
            }
            path.write_text(json.dumps(data))
            self.assertEqual(RuntimeSession(directory).policy.cache_entries, 1)
            for version in (True, 99):
                data["schema_version"] = version
                raw = json.dumps(data)
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    RuntimeSession(directory)
                self.assertEqual(path.read_text(), raw)

    def test_estimate_busy_and_error_release_are_honest_soft_limits(self):
        admission = Admission(
            RuntimePolicy(process_budget_bytes=100, estimated_job_bytes=40)
        )
        with self.assertRaises(AdmissionRejected):
            with admission.claim(61):
                self.fail("Over-budget estimate admitted")
        with self.assertRaisesRegex(RuntimeError, "job failed"):
            with admission.claim(60) as evidence:
                self.assertFalse(evidence["hard_cap"])
                with self.assertRaises(AdmissionRejected):
                    with admission.claim(0):
                        self.fail("Second heavy job admitted")
                raise RuntimeError("job failed")
        self.assertEqual(admission.active_jobs, 0)

    def test_mesh_cache_lru_byte_limits_and_revision_release(self):
        revision, obj = new_id(), new_id()
        keys = [MeshKey(revision, obj, str(i) * 64, 1, 30) for i in range(4)]
        data = MeshData(b"STL bytes", 2, 4)
        cache = TessellationCache(2, 20)
        cache.put(keys[0], data)
        cache.put(keys[1], data)
        self.assertIs(cache.get(keys[0]), data)
        cache.put(keys[2], data)
        self.assertIsNone(cache.get(keys[1]))
        self.assertEqual((cache.entries, cache.payload_bytes), (2, 18))
        self.assertFalse(cache.put(keys[3], MeshData(b"x" * 21, 1, 3)))
        cache.select_revision(new_id())
        self.assertEqual((cache.entries, cache.payload_bytes), (0, 0))
        with self.assertRaises(ValueError):
            MeshData(bytearray(b"native-like mutable data"), 1, 3)

    def test_opt_in_log_bounds_sanitization_and_owned_handler_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            log = BoundedLog(directory, 1024, 2)
            self.assertFalse(list(Path(directory).iterdir()))
            initial = len(log.logger.handlers)
            log.enable()
            log.enable()
            self.assertEqual(len(log.logger.handlers), initial + 1)
            for _ in range(100):
                log.event(
                    "command",
                    "ok",
                    command="apply_edits",
                    path="PRIVATE_PATH",
                    credentials="PRIVATE_KEY",
                )
            logging.getLogger("aeroworkbench.commands").error("PRIVATE_EXCEPTION")
            log.close()
            self.assertEqual(len(log.logger.handlers), initial)
            paths = list(Path(directory).iterdir())
            self.assertEqual(len(paths), 3)
            for path in paths:
                raw = path.read_text()
                self.assertLessEqual(path.stat().st_size, 1024)
                self.assertNotIn("PRIVATE", raw)
                for line in raw.splitlines():
                    self.assertEqual(json.loads(line)["event"], "command")

    def test_own_process_metrics_label_scope_and_diagnostic_retention(self):
        memory = own_process_memory()
        self.assertGreater(memory["rss_bytes"], 0)
        self.assertFalse(memory["system_pressure_measured"])
        with tempfile.TemporaryDirectory() as directory:
            runtime = RuntimeSession(directory)
            folder = Path(directory) / "diagnostics"
            folder.mkdir()
            foreign = folder / "diagnostic-user.json"
            foreign.write_text("[]")
            for _ in range(7):
                identifier = new_id()
                (folder / f"mesh-{identifier}.stl").write_bytes(b"fixture")
                runtime.save_diagnostic(
                    identifier,
                    {"kind": "AeroWorkbench diagnostic", "diagnostic_id": identifier},
                )
            self.assertEqual(len(list(folder.glob("mesh-*.stl"))), 5)
            self.assertEqual(foreign.read_text(), "[]")
            runtime.close()


class RecoveryFileTests(unittest.TestCase):
    def test_generation_retention_hash_verification_fallback_and_foreign_preservation(
        self,
    ):
        manifest = snapshot()
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryStore(directory)
            project_dir = Path(directory) / manifest.project.id
            project_dir.mkdir()
            foreign = project_dir / "user-notes"
            foreign.mkdir()
            (foreign / "keep.txt").write_text("user data")
            for _ in range(5):
                path, record, size = store.save(
                    manifest.project,
                    manifest.objects,
                    manifest.references,
                    "wing.FCStd",
                    lambda p: p.write_bytes(b"FAKE NATIVE FILE: file-IO fixture only"),
                )
            self.assertEqual(size, len(b"FAKE NATIVE FILE: file-IO fixture only"))
            self.assertEqual(read_record(path)[0], record)
            self.assertEqual(store.latest(manifest.project.id), path)
            self.assertEqual(len(list(project_dir.glob("*/recovery.json"))), 3)
            (project_dir / "latest.json").write_text("interrupted fixture")
            self.assertNotEqual(store.latest(manifest.project.id), path)
            (project_dir / "latest.json").write_text('{"schema_version":99}')
            with self.assertRaises(UnsupportedSchema):
                store.latest(manifest.project.id)
            self.assertEqual((foreign / "keep.txt").read_text(), "user data")
            (path.parent / "checkpoint.FCStd").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "checksum"):
                read_record(path)

    def test_failed_copy_does_not_publish_over_prior_record(self):
        manifest = snapshot()
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryStore(directory, max_native_bytes=8)
            old, _, _ = store.save(
                manifest.project,
                manifest.objects,
                (),
                "",
                lambda p: p.write_bytes(b"tiny"),
            )
            with self.assertRaisesRegex(ValueError, "size"):
                store.save(
                    manifest.project,
                    manifest.objects,
                    (),
                    "",
                    lambda p: p.write_bytes(b"x" * 9),
                )
            self.assertEqual(store.latest(manifest.project.id), old)
            self.assertEqual(len(list(Path(directory).glob("*/*/recovery.json"))), 1)

    def test_child_exit_before_atomic_head_replace_retains_valid_previous_file(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            native, head = folder / "wing.FCStd", folder / "wing.awb.json"
            native.write_bytes(b"Native bytes are a file-IO fixture, not CAD")
            manifest = replace(
                snapshot(),
                native_sha256=hashlib.sha256(native.read_bytes()).hexdigest(),
            )
            write_manifest(head, manifest)
            previous = head.read_bytes()
            child = """import os,sys
from dataclasses import replace
from pathlib import Path
from aeroworkbench.adapters import sidecar
head=Path(sys.argv[1])
old=sidecar.read_manifest(head)
real=sidecar.os.replace
def interrupted(source,target):
    if Path(target)==head:
        os._exit(71)
    return real(source,target)
sidecar.os.replace=interrupted
sidecar.write_manifest(head,replace(old,native_sha256='1'*64))
"""
            child_env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            child_env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
            result = subprocess.run(
                [sys.executable, "-c", child, str(head)],
                env=child_env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 71, result.stderr)
            self.assertEqual(head.read_bytes(), previous)
            self.assertEqual(recover_manifest(head, native), ("current", manifest))
            self.assertTrue(list(folder.glob(".awb-*")))
            head.write_bytes(b"corrupt head")
            self.assertEqual(recover_manifest(head, native), ("backup", manifest))
            self.assertEqual(read_manifest(head), manifest)
            head.write_text('{"schema_version":99}')
            with self.assertRaises(UnsupportedSchema):
                recover_manifest(head, native)
            self.assertEqual(head.read_text(), '{"schema_version":99}')
            head.write_bytes(b"corrupt head")
            native.write_bytes(b"newer native content")
            with self.assertRaisesRegex(ValueError, "does not match"):
                recover_manifest(head, native)
            self.assertEqual(head.read_bytes(), b"corrupt head")


if __name__ == "__main__":
    unittest.main()
