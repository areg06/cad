"""Assembly-specific native/JSON pairing; existing project schemas are preserved."""

import hashlib
import json
from pathlib import Path

from aeroworkbench.domain.assembly import AircraftAssembly
from aeroworkbench.domain.manifest import MAX_BYTES, decode_json, portable_path
from aeroworkbench.domain.validation import UnsupportedSchema, ValidationError, fields

from .sidecar import atomic_bytes


def sidecar_path(native):
    return Path(native).with_suffix(".awb-assembly.json")


def native_digest(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 128 * 1024 * 1024:
        raise ValidationError("Regular native assembly up to128MiB required")
    h = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def parse_record(raw):
    d = decode_json(raw)
    if (
        isinstance(d, dict)
        and type(d.get("schema_version")) is int
        and d["schema_version"] > 1
    ):
        raise UnsupportedSchema("Future native assembly record; preserve original")
    fields(
        d,
        ("schema_version", "native_filename", "native_sha256", "assembly"),
        "native assembly record",
    )
    if type(d["schema_version"]) is not int or d["schema_version"] != 1:
        raise ValidationError("Native assembly record schema1 required")
    portable_path(d["native_filename"], filename=True)
    h = d["native_sha256"]
    if (
        not isinstance(h, str)
        or len(h) != 64
        or any(c not in "0123456789abcdef" for c in h)
    ):
        raise ValidationError("Native assembly SHA256 required")
    assembly = AircraftAssembly.from_dict(d["assembly"])
    return d, assembly


def read_record(path, *, native=None):
    p = Path(path)
    with p.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValidationError("Assembly record exceeds2MB")
    d, assembly = parse_record(raw.decode("utf-8"))
    if native is not None:
        native = Path(native)
        if (
            native.name != d["native_filename"]
            or native_digest(native) != d["native_sha256"]
        ):
            raise ValidationError(
                "Native/assembly record mismatch; preserve files "
                "and use a matching pair"
            )
    return d, assembly


def write_record(path, native, assembly):
    if not isinstance(assembly, AircraftAssembly):
        raise ValidationError("Validated assembly required")
    path, native = Path(path), Path(native)
    record = {
        "schema_version": 1,
        "native_filename": native.name,
        "native_sha256": native_digest(native),
        "assembly": assembly.to_dict(),
    }
    raw = (
        json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()
    parse_record(raw.decode())
    if len(raw) > MAX_BYTES:
        raise ValidationError("Assembly record exceeds2MB")
    if path.exists():
        _, previous = read_record(path)
        if previous.id != assembly.id:
            raise ValidationError(
                "Existing assembly record belongs to another assembly"
            )
        atomic_bytes(path.with_name(path.name + ".bak"), path.read_bytes())
    atomic_bytes(path, raw)
    read_record(path, native=native)
