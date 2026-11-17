"""Local immutable records for small analytic studies; no solver or CAD process."""

import hashlib
import json
import os
from pathlib import Path

from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.performance import (
    METHOD,
    StudyInputs,
    canonical,
    evaluate,
    freshness,
)
from aeroworkbench.domain.validation import fields

SOURCE_ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "domain/performance.py",
    "domain/validation.py",
    "domain/manifest.py",
    "adapters/preliminary_study.py",
)
LIMIT = 131072


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _read(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("Missing, linked or oversized preliminary record")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Preliminary record exceeded byte limit")
    return raw


def read_inputs(path):
    return StudyInputs.from_dict(decode_json(_read(path).decode("utf-8")))


def _write_new(path, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > LIMIT:
        raise ValueError("Preliminary output exceeded byte limit")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return _hash(raw)


def save_study(directory, inputs):
    """Fresh directory only. An interrupted write never has an accepted record."""
    if not isinstance(inputs, StudyInputs):
        raise TypeError("Validated StudyInputs required")
    directory = Path(directory).expanduser().absolute()
    source_raw = {name: _read(SOURCE_ROOT / name) for name in SOURCES}
    source_hashes = {name: _hash(raw) for name, raw in source_raw.items()}
    result = evaluate(inputs)
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir(mode=0o700, exist_ok=False)
    input_hash = _write_new(directory / "inputs.json", inputs.to_dict())
    result_hash = _write_new(directory / "results.json", result)
    frozen = directory / "source"
    frozen.mkdir(mode=0o700)
    for name, raw in source_raw.items():
        dest = frozen / (name + ".txt")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(raw)
        dest.chmod(0o600)
    if any(_hash(_read(SOURCE_ROOT / n)) != h for n, h in source_hashes.items()):
        raise ValueError(
            "Implementation changed during calculation; record not published"
        )
    record = {
        "schema_version": 1,
        "kind": "analytic_preliminary_calculation",
        "method": METHOD,
        "input_file_sha256": input_hash,
        "canonical_input_sha256": inputs.sha256,
        "result_file_sha256": result_hash,
        "implementation_sha256": source_hashes,
        "physical_validation": "not_validated",
    }
    # Publish last: no record means incomplete, never inferred success.
    _write_new(directory / "record.json", record)
    return result


def load_study(directory, current=None):
    """Replay saved algebra and bind exact bytes before reporting freshness."""
    directory = Path(directory).expanduser().absolute()
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Choose a regular preliminary study directory")
    record = decode_json(_read(directory / "record.json").decode("utf-8"))
    fields(
        record,
        (
            "schema_version",
            "kind",
            "method",
            "input_file_sha256",
            "canonical_input_sha256",
            "result_file_sha256",
            "implementation_sha256",
            "physical_validation",
        ),
        "preliminary record",
    )
    if (
        type(record["schema_version"]) is not int
        or record["schema_version"] != 1
        or record["kind"] != "analytic_preliminary_calculation"
        or record["method"] != METHOD
        or record["physical_validation"] != "not_validated"
        or set(record["implementation_sha256"]) != set(SOURCES)
    ):
        raise ValueError("Unsupported preliminary record/method/classification")
    for name, expected in record["implementation_sha256"].items():
        raw = _read(directory / "source" / (name + ".txt"))
        if _hash(raw) != expected or _hash(_read(SOURCE_ROOT / name)) != expected:
            raise ValueError("Changed implementation; saved historical output is stale")
    raw = _read(directory / "inputs.json")
    if _hash(raw) != record["input_file_sha256"]:
        raise ValueError("Saved input bytes changed")
    inputs = StudyInputs.from_dict(decode_json(raw.decode("utf-8")))
    if inputs.sha256 != record["canonical_input_sha256"]:
        raise ValueError("Saved input identity changed")
    raw = _read(directory / "results.json")
    if _hash(raw) != record["result_file_sha256"]:
        raise ValueError("Saved result bytes changed")
    result = decode_json(raw.decode("utf-8"))
    if canonical(evaluate(inputs)) != canonical(result):
        raise ValueError("Saved result differs from independent algebra replay")
    return {
        "kind": record["kind"],
        "result": result,
        "freshness": freshness(result, current),
        "freshness_basis": "Last explicitly supplied input snapshot; "
        "live CAD geometry not observed",
    }
