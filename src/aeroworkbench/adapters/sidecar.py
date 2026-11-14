"""Bounded reads and atomic sidecar replacement with a last-good backup."""

import hashlib
import os
import tempfile
from pathlib import Path

from aeroworkbench.domain.manifest import MAX_BYTES, Manifest
from aeroworkbench.domain.validation import UnsupportedSchema, ValidationError


def read_manifest(path):
    with Path(path).open("rb") as source:
        content = source.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValidationError("Manifest exceeds the supported size")
    return Manifest.from_json(content.decode("utf-8"))


def atomic_bytes(path, content):
    path = Path(path)
    descriptor, name = tempfile.mkstemp(prefix=".awb-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(name).unlink(missing_ok=True)


def write_manifest(path, manifest):
    if not isinstance(manifest, Manifest):
        raise ValidationError("A validated manifest is required")
    path = Path(path)
    content = manifest.to_json().encode("utf-8")
    if len(content) > MAX_BYTES:
        raise ValidationError("Manifest exceeds the supported size")
    if path.exists():
        with path.open("rb") as source:
            previous = source.read(MAX_BYTES + 1)
        # Never promote malformed/future data as the last-known-good backup.
        Manifest.from_json(previous.decode("utf-8"))
        atomic_bytes(path.with_name(path.name + ".bak"), previous)
    atomic_bytes(path, content)


def recover_manifest(path, native_path):
    """Keep a valid matching head or restore a matching validated last-good file."""
    path, native_path = Path(path), Path(native_path)
    digest = hashlib.sha256()
    with native_path.open("rb") as source:
        while data := source.read(1024 * 1024):
            digest.update(data)
    expected = digest.hexdigest()
    try:
        current = read_manifest(path)
        if (
            current.native_filename == native_path.name
            and current.native_sha256 == expected
        ):
            return "current", current
    except UnsupportedSchema:
        raise
    except (ValueError, OSError):
        pass
    backup = path.with_name(path.name + ".bak")
    previous = read_manifest(backup)
    if (
        previous.native_filename != native_path.name
        or previous.native_sha256 != expected
    ):
        raise ValidationError(
            "Last-good manifest does not match the native file; use a checkpoint"
        )
    with backup.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    atomic_bytes(path, raw)
    return "backup", previous
