"""Project-contained staging and atomic final-file publication, independent of CAD."""

import hashlib
import json
import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from aeroworkbench.domain.validation import new_id

from .sidecar import atomic_bytes


def prepare_root(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Export root must not be a symlink")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not path.is_dir():
        raise ValueError("Export root must be a directory")
    return path.resolve()


def target_fingerprint(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Export target must not be a symlink")
    if not path.exists():
        return None
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 16 * 1024 * 1024:
        raise ValueError("Existing export is not a supported regular file")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_target(path, expected):
    actual = target_fingerprint(path)
    if actual != expected:
        raise ValueError("Export target changed or overwrite was not confirmed")


@contextmanager
def staging_file(root, format):
    descriptor, name = tempfile.mkstemp(
        prefix=".awb-export-", suffix="." + format, dir=root
    )
    os.close(descriptor)
    path = Path(name)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def publish_export(stage, target, metadata, expected=None):
    """Immutable record is ready before the one atomic final-file publication."""
    stage, target = Path(stage), Path(target)
    if stage.parent != target.parent or target.is_symlink():
        raise ValueError("Staging and destination must share the export root")
    check_target(target, expected)
    records = target.parent / ".awb-export-records"
    if records.is_symlink():
        raise ValueError("Export records must remain inside the export root")
    records.mkdir(mode=0o700, exist_ok=True)
    record = records / (new_id() + ".json")
    with stage.open("rb") as stream:
        os.fsync(stream.fileno())
    # No final data file is visible until validation and immutable metadata finish.
    try:
        atomic_bytes(
            record,
            json.dumps(metadata, allow_nan=False, sort_keys=True, indent=2).encode()
            + b"\n",
        )
        check_target(target, expected)
        if expected is None:
            os.link(
                stage, target
            )  # Atomic exclusive creation; never a blind overwrite.
        else:
            os.replace(stage, target)
    except Exception:
        record.unlink(missing_ok=True)
        raise
    return record
