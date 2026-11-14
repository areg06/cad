"""Bounded reads and atomic sidecar replacement with a last-good backup."""

import os
import tempfile
from pathlib import Path

from aeroworkbench.domain.manifest import MAX_BYTES, Manifest
from aeroworkbench.domain.validation import ValidationError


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
