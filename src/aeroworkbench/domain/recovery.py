"""Versioned recovery record wrapping a measured native snapshot."""

import json
from dataclasses import dataclass
from datetime import datetime

from .manifest import Manifest, decode_json, portable_path
from .validation import UnsupportedSchema, ValidationError, fields, integer, stable_id


@dataclass(frozen=True)
class RecoveryRecord:
    generation_id: str
    created_utc: str
    source_filename: str
    snapshot: Manifest
    schema_version: int = 1

    def __post_init__(self):
        stable_id(self.generation_id, "recovery generation")
        integer(self.schema_version, "recovery schema", 1, 1)
        try:
            timestamp = datetime.fromisoformat(self.created_utc)
            if timestamp.tzinfo is None or timestamp.utcoffset().total_seconds() != 0:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ValidationError("Recovery timestamp must be UTC") from None
        if not isinstance(self.source_filename, str):
            raise ValidationError("Recovery source filename must be text")
        if self.source_filename:
            portable_path(self.source_filename, filename=True)
        if not isinstance(self.snapshot, Manifest):
            raise ValidationError("Recovery requires a validated snapshot")

    def to_json(self):
        return (
            json.dumps(
                {
                    "schema_version": self.schema_version,
                    "generation_id": self.generation_id,
                    "created_utc": self.created_utc,
                    "source_filename": self.source_filename,
                    "snapshot": self.snapshot.to_dict(),
                },
                sort_keys=True,
                indent=2,
                allow_nan=False,
            )
            + "\n"
        )

    @classmethod
    def from_json(cls, source):
        data = decode_json(source)
        if (
            isinstance(data, dict)
            and type(data.get("schema_version")) is int
            and data["schema_version"] > 1
        ):
            raise UnsupportedSchema("Unsupported future recovery schema")
        data = fields(data, cls.__dataclass_fields__, "recovery record")
        return cls(
            data["generation_id"],
            data["created_utc"],
            data["source_filename"],
            Manifest.from_json(json.dumps(data["snapshot"])),
            data["schema_version"],
        )
