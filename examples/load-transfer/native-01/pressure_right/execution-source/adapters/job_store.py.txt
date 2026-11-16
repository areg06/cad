"""Private durable job records, input snapshots and immutable accepted results."""

import fcntl
import hashlib
import os
import shutil
import threading
import time
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.domain.jobs import (
    GeometryStamp,
    JobSpec,
    JobState,
    canonical,
    freshness,
    sha256,
)
from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.validation import stable_id

from .sidecar import atomic_bytes

KIND = "AeroWorkbench analysis job"
MAX_STORE_BYTES = 128 * 1024 * 1024


def file_digest(path, limit):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as source:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise ValueError("File exceeds job byte bound")
            digest.update(chunk)
    return size, digest.hexdigest()


def read_json(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular job JSON file")
    with path.open("rb") as source:
        return decode_json(source.read(2_000_001).decode())


def write_json(path, data):
    raw = (canonical(data) + "\n").encode()
    if len(raw) > 2_000_000:
        raise ValueError("Job JSON exceeds2MB")
    atomic_bytes(path, raw)


class JobStore:
    def __init__(self, root):
        self.root = Path(root)
        if self.root.is_symlink():
            raise ValueError("Job root must not be a symlink")
        self.root.mkdir(parents=True, exist_ok=True)
        marker = self.root / "job-root.json"
        if not marker.exists():
            if any(self.root.iterdir()):
                raise ValueError("Refuse to adopt a nonempty unowned job root")
            write_json(marker, {"schema_version": 1, "kind": "AeroWorkbench job store"})
        if read_json(marker) != {
            "schema_version": 1,
            "kind": "AeroWorkbench job store",
        }:
            raise ValueError("Unsupported job-store marker")
        if (self.root / "owner.lock").is_symlink():
            raise ValueError("Job owner-lock symlink refused")
        self._owner = (self.root / "owner.lock").open("a+b")
        try:
            fcntl.flock(self._owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._owner.close()
            raise ValueError("Another job manager owns this store") from None
        os.chmod(self.root, 0o700)
        os.chmod(self.root / "owner.lock", 0o600)
        self.lock = threading.RLock()
        self.closed = False
        self.context_error = False
        self.context_path = self.root / "contexts.json"
        try:
            self.contexts = (
                read_json(self.context_path)
                if self.context_path.exists()
                else {"schema_version": 1, "geometry": {}, "settings": {}}
            )
            if (
                set(self.contexts) != {"schema_version", "geometry", "settings"}
                or self.contexts["schema_version"] != 1
            ):
                raise ValueError("Unsupported job context schema")
            for key in ("geometry", "settings"):
                if (
                    not isinstance(self.contexts[key], dict)
                    or len(self.contexts[key]) > 256
                ):
                    raise ValueError("Invalid or excessive job contexts")
            for key, value in self.contexts["geometry"].items():
                stamp = GeometryStamp(**value)
                if key != stamp.project_id:
                    raise ValueError("Geometry context project mismatch")
            for key, value in self.contexts["settings"].items():
                stable_id(key)
                sha256(value)
            self._recover()
        except Exception:
            self.close()
            raise

    def close(self):
        with self.lock:
            if not self.closed:
                fcntl.flock(self._owner.fileno(), fcntl.LOCK_UN)
                self._owner.close()
                self.closed = True

    def _path(self, identifier):
        stable_id(identifier, "job id")
        path = self.root / identifier
        if path.is_symlink():
            raise ValueError("Job directory symlink refused")
        return path

    def _recover(self):
        for record in self.list():
            if record["state"] == "running":
                # Never kill a possibly reused persisted PID or replay an uncertain job.
                self.update(
                    record["spec"]["id"],
                    state="interrupted",
                    reason="manager_restarted_outcome_unknown",
                    finished_at=time.time(),
                )

    def list(self):
        with self.lock:
            result = []
            for path in self.root.iterdir():
                if not path.is_dir() or path.is_symlink():
                    continue
                try:
                    stable_id(path.name)
                except ValueError:
                    continue
                result.append(self.get(path.name))
                if len(result) > 64:
                    raise ValueError("Job store exceeds64 jobs")
            return sorted(result, key=lambda item: item["created_at"])

    def get(self, identifier):
        with self.lock:
            record = read_json(self._path(identifier) / "record.json")
            spec = JobSpec.from_dict(record["spec"])
            JobState(record["state"])
            if (
                record.get("kind") != KIND
                or record.get("schema_version") != 1
                or spec.id != identifier
                or record["fingerprint"] != spec.fingerprint
            ):
                raise ValueError("Invalid or modified job record")
            record["freshness"] = freshness(
                spec,
                self.contexts["geometry"].get(spec.geometry.project_id),
                self.contexts["settings"].get(spec.case_id),
            )
            if self.context_error:
                record["freshness"] = {
                    "status": "stale",
                    "reasons": ["context_sync_failed"],
                }
            record["display_label"] = (
                "SYNTHETIC — lifecycle test only"
                if spec.data_class == "synthetic"
                else "ANALYSIS — physical validation not established"
            )
            return record

    def update(self, identifier, **changes):
        with self.lock:
            path = self._path(identifier) / "record.json"
            record = read_json(path)
            if set(changes) & {
                "spec",
                "fingerprint",
                "kind",
                "schema_version",
                "created_at",
            }:
                raise ValueError("Immutable job provenance cannot be changed")
            record.update(changes)
            record["updated_at"] = time.time()
            write_json(path, record)

    def quota(self, extra=0):
        size = 0
        count = 0
        for path in self.root.rglob("*"):
            count += 1
            if count > 10000 or path.is_symlink():
                raise ValueError("Unsupported job-store contents")
            if path.is_file():
                size += path.stat().st_size
            if size + extra > MAX_STORE_BYTES:
                raise ValueError(
                    "Job store exceeds128MiB; preserve/archive results explicitly"
                )
        return size

    def note_geometry(self, stamp):
        if not isinstance(stamp, GeometryStamp):
            raise ValueError("Validated geometry stamp required")
        with self.lock:
            if (
                stamp.project_id not in self.contexts["geometry"]
                and len(self.contexts["geometry"]) >= 256
            ):
                self.context_error = True
                raise ValueError(
                    "Geometry context limit reached; explicit archival required"
                )
            value = asdict(stamp)
            previous = self.contexts["geometry"].get(stamp.project_id)
            if previous != value or self.context_error:
                self.contexts["geometry"][stamp.project_id] = value
                try:
                    write_json(self.context_path, self.contexts)
                    self.context_error = False
                except Exception:
                    self.context_error = True
                    raise

    def note_settings(self, case_id, settings_digest):
        from aeroworkbench.domain.jobs import sha256

        stable_id(case_id, "case id")
        sha256(settings_digest, "settings digest")
        with self.lock:
            if (
                case_id not in self.contexts["settings"]
                and len(self.contexts["settings"]) >= 256
            ):
                self.context_error = True
                raise ValueError(
                    "Settings context limit reached; explicit archival required"
                )
            if (
                self.contexts["settings"].get(case_id) != settings_digest
                or self.context_error
            ):
                self.contexts["settings"][case_id] = settings_digest
                try:
                    write_json(self.context_path, self.contexts)
                    self.context_error = False
                except Exception:
                    self.context_error = True
                    raise

    def submit(self, spec, sources, force_new=False):
        if not isinstance(spec, JobSpec):
            raise ValueError("Validated job spec required")
        with self.lock:
            if self.closed:
                raise ValueError("Job store is closed")
            current = self.contexts["geometry"].get(spec.geometry.project_id)
            if current is not None and current != asdict(spec.geometry):
                raise ValueError(
                    "Submission geometry is stale; capture the current source"
                )
            for record in self.list():
                if (
                    record["spec"]["case_id"] == spec.case_id
                    and record["spec"]["geometry"]["project_id"]
                    != spec.geometry.project_id
                ):
                    raise ValueError("Case id belongs to another project")
                if record["spec"]["id"] == spec.id:
                    if record["fingerprint"] != spec.fingerprint:
                        raise ValueError("Job id reused with different provenance")
                    self.note_settings(spec.case_id, spec.settings_digest)
                    return record["spec"]["id"], False
                if not force_new and record["fingerprint"] == spec.fingerprint:
                    self.note_settings(spec.case_id, spec.settings_digest)
                    return record["spec"]["id"], False
            if len(self.list()) >= 64:
                raise ValueError("Job store has64 jobs; explicit archival required")
            current = self.contexts["geometry"].get(spec.geometry.project_id)
            if current is not None and current != asdict(spec.geometry):
                raise ValueError(
                    "Submission geometry is stale; capture the current source"
                )
            if set(sources) != {item.name for item in spec.inputs}:
                raise ValueError("Input inventory differs from spec")
            self.quota(sum(item.bytes for item in spec.inputs) + 65536)
            destination = self._path(spec.id)
            destination.mkdir(mode=0o700)
            try:
                inputs = destination / "inputs"
                inputs.mkdir(mode=0o700)
                (destination / "work").mkdir(mode=0o700)
                for item in spec.inputs:
                    source = Path(sources[item.name])
                    if source.is_symlink() or not source.is_file():
                        raise ValueError("Input must be a regular nonsymlink file")
                    if file_digest(source, item.bytes) != (item.bytes, item.sha256):
                        raise ValueError("Input hash/size changed before capture")
                    target = inputs / item.name
                    shutil.copyfile(source, target)
                    if file_digest(target, item.bytes) != (item.bytes, item.sha256):
                        raise ValueError("Input changed while copying")
                    target.chmod(0o400)
                write_json(destination / "spec.json", spec.to_dict())
                now = time.time()
                write_json(
                    destination / "record.json",
                    {
                        "schema_version": 1,
                        "kind": KIND,
                        "spec": spec.to_dict(),
                        "fingerprint": spec.fingerprint,
                        "state": "queued",
                        "reason": None,
                        "created_at": now,
                        "updated_at": now,
                        "progress": {"fraction": 0, "message": "Queued"},
                        "events": [],
                        "owner": None,
                        "result_sha256": None,
                    },
                )
            except Exception:
                shutil.rmtree(destination)
                raise
            self.note_geometry(spec.geometry)
            self.note_settings(spec.case_id, spec.settings_digest)
            return spec.id, True

    def result(self, identifier):
        with self.lock:
            record = self.get(identifier)
            if record["state"] != "completed":
                return None
            path = self._path(identifier) / "result.json"
            if file_digest(path, 2_000_000)[1] != record["result_sha256"]:
                raise ValueError("Accepted job result changed on disk")
            result = read_json(path)
            for artifact in result["artifacts"]:
                target = self._path(identifier) / "artifacts" / artifact["name"]
                if target.is_symlink() or file_digest(target, artifact["bytes"]) != (
                    artifact["bytes"],
                    artifact["sha256"],
                ):
                    raise ValueError("Accepted result artifact changed on disk")
            result["freshness"] = record["freshness"]
            result["display_label"] = record["display_label"]
            return result
