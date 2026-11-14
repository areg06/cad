"""Owned recovery generations; publish only after a complete native copy."""

import hashlib
import json
import re
import shutil
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from aeroworkbench.domain.manifest import MAX_BYTES, Manifest, decode_json
from aeroworkbench.domain.recovery import RecoveryRecord
from aeroworkbench.domain.validation import (
    UnsupportedSchema,
    ValidationError,
    fields,
    new_id,
    stable_id,
)

from .sidecar import atomic_bytes

TOKEN = "aeroworkbench-recovery-v1"


def _read(path):
    with Path(path).open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValidationError("Recovery metadata exceeds supported size")
    return raw


def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def read_record(path):
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    record = RecoveryRecord.from_json(raw.decode("utf-8"))
    if path.name != "recovery.json" or path.parent.name != record.generation_id:
        raise ValidationError("Recovery generation layout is incompatible")
    if path.parent.parent.name != record.snapshot.project.id:
        raise ValidationError("Recovery record belongs to another project folder")
    native = path.parent / record.snapshot.native_filename
    if digest_file(native) != record.snapshot.native_sha256:
        raise ValidationError("Recovery native copy checksum mismatch")
    return record, native


def _pointer(source):
    data = decode_json(source)
    if (
        isinstance(data, dict)
        and type(data.get("schema_version")) is int
        and data["schema_version"] > 1
    ):
        raise UnsupportedSchema("Unsupported future recovery pointer schema")
    data = fields(
        data,
        ("schema_version", "project_id", "generation_id", "record_sha256"),
        "recovery pointer",
    )
    if data["schema_version"] != 1 or type(data["schema_version"]) is not int:
        raise ValidationError("Unsupported recovery pointer schema")
    stable_id(data["project_id"])
    stable_id(data["generation_id"])
    if not isinstance(data["record_sha256"], str) or not re.fullmatch(
        "[0-9a-f]{64}", data["record_sha256"]
    ):
        raise ValidationError("Invalid recovery pointer digest")
    return data


class RecoveryStore:
    def __init__(self, root, keep=3, max_native_bytes=32 * 1024 * 1024):
        from aeroworkbench.domain.validation import integer

        self.root = Path(root)
        self.keep = integer(keep, "recovery generations", 2, 10)
        self.max_native_bytes = integer(max_native_bytes, "checkpoint bytes", 1)

    def save(self, project, objects, references, source_filename, write_native):
        snapshot = Manifest("checkpoint.FCStd", "0" * 64, project, objects, references)
        project_dir = self.root / project.id
        project_dir.mkdir(parents=True, exist_ok=True)
        latest = project_dir / "latest.json"
        previous = None
        if latest.exists():
            previous = _read(latest)
            _pointer(previous.decode("utf-8"))
        generation = new_id()
        directory = project_dir / generation
        directory.mkdir(exist_ok=False)
        marker = {"owner": TOKEN, "project_id": project.id, "generation_id": generation}
        atomic_bytes(directory / ".owner", json.dumps(marker).encode())
        try:
            native = directory / snapshot.native_filename
            write_native(native)
            if (
                not native.is_file()
                or not 0 < native.stat().st_size <= self.max_native_bytes
            ):
                raise ValidationError(
                    "Recovery copy exceeds configured snapshot size or is missing"
                )
            snapshot = replace(snapshot, native_sha256=digest_file(native))
            record = RecoveryRecord(
                generation,
                datetime.now(timezone.utc).isoformat(),
                source_filename,
                snapshot,
            )
            raw = record.to_json().encode("utf-8")
            if len(raw) > MAX_BYTES:
                raise ValidationError("Recovery metadata exceeds supported size")
            path = directory / "recovery.json"
            atomic_bytes(path, raw)
            pointer = json.dumps(
                {
                    "schema_version": 1,
                    "project_id": project.id,
                    "generation_id": generation,
                    "record_sha256": hashlib.sha256(raw).hexdigest(),
                },
                sort_keys=True,
            ).encode()
            if previous is not None:
                atomic_bytes(project_dir / "latest.json.bak", previous)
            atomic_bytes(latest, pointer)
            self._prune(project_dir)
            return path, record, native.stat().st_size
        except Exception:
            # Keep a complete generation if pointer publication may have completed.
            if not (directory / "recovery.json").exists():
                shutil.rmtree(directory)
            raise

    def latest(self, project_id):
        stable_id(project_id)
        directory = self.root / project_id
        errors = []
        for name in ("latest.json", "latest.json.bak"):
            try:
                raw = _read(directory / name).decode("utf-8")
                pointer = _pointer(raw)
                if pointer["project_id"] != project_id:
                    raise ValidationError("Recovery pointer project mismatch")
                path = directory / pointer["generation_id"] / "recovery.json"
                data = _read(path)
                if hashlib.sha256(data).hexdigest() != pointer["record_sha256"]:
                    raise ValidationError("Recovery record checksum mismatch")
                read_record(path)
                return path
            except UnsupportedSchema:
                raise
            except (ValueError, OSError) as exc:
                errors.append(type(exc).__name__)
        raise ValidationError("No valid current or previous recovery record")

    def _owned(self, directory):
        if directory.is_symlink() or not directory.is_dir():
            return False
        try:
            stable_id(directory.name)
            marker = json.loads(_read(directory / ".owner"))
            if marker != {
                "owner": TOKEN,
                "project_id": directory.parent.name,
                "generation_id": directory.name,
            }:
                return False
            allowed = {".owner", "recovery.json", "checkpoint.FCStd"}
            return all(
                not p.is_symlink() and (p.name in allowed or p.name.startswith(".awb-"))
                for p in directory.iterdir()
            )
        except (ValueError, OSError):
            return False

    def _prune(self, project_dir):
        protected = set()
        for name in ("latest.json", "latest.json.bak"):
            if (project_dir / name).is_file():
                protected.add(
                    _pointer(_read(project_dir / name).decode("utf-8"))["generation_id"]
                )
        complete = []
        for directory in project_dir.iterdir():
            if not self._owned(directory):
                continue
            try:
                record, _ = read_record(directory / "recovery.json")
                complete.append((record.created_utc, directory))
            except (ValueError, OSError):
                continue
        keep = set(protected)
        for _, directory in sorted(complete, reverse=True):
            if len(keep) >= self.keep:
                break
            keep.add(directory.name)
        for _, directory in complete:
            if directory.name not in keep:
                shutil.rmtree(directory)
