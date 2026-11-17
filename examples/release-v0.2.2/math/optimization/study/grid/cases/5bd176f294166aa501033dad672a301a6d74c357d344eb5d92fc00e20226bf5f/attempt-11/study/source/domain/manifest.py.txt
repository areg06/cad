"""Strict portable saved-snapshot manifest, independent of the CAD host."""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath

from .model import Project
from .references import WingDatum
from .validation import (
    UnsupportedSchema,
    ValidationError,
    array,
    fields,
    integer,
    number,
    records,
    stable_id,
    text,
    vector3,
)

SCHEMA_VERSION = 1
MAX_BYTES = 2_000_000


def portable_path(value, *, filename=False):
    text(value, "project-relative path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or "\\" in value
        or ":" in value
        or str(path) != value
        or (filename and len(path.parts) != 1)
    ):
        raise ValidationError("Use a normalized project-relative path")
    return value


def decode_json(source):
    if not isinstance(source, str) or len(source.encode("utf-8")) > MAX_BYTES:
        raise ValidationError("Manifest JSON exceeds the supported size")

    def unique(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValidationError("Duplicate manifest JSON key")
            data[key] = value
        return data

    def nonfinite(value):
        raise ValidationError("Non-finite manifest JSON value")

    try:
        return json.loads(source, object_pairs_hook=unique, parse_constant=nonfinite)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValidationError("Invalid manifest JSON") from exc


@dataclass(frozen=True)
class SavedObject:
    id: str
    native_name: str
    native_type: str
    dimensions_mm: tuple[float, float, float]
    volume_mm3: float

    def __post_init__(self):
        stable_id(self.id, "saved object id")
        text(self.native_name, "native object name")
        text(self.native_type, "native object type")
        dimensions = vector3(self.dimensions_mm, "saved dimensions mm")
        if any(v <= 0 for v in dimensions):
            raise ValidationError("Saved solid dimensions must be positive")
        object.__setattr__(self, "dimensions_mm", dimensions)
        object.__setattr__(
            self, "volume_mm3", number(self.volume_mm3, "saved volume mm3", 0)
        )
        if self.volume_mm3 <= 0:
            raise ValidationError("Saved solid volume must be positive")

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**fields(data, cls.__dataclass_fields__, "saved object"))


@dataclass(frozen=True)
class Manifest:
    native_filename: str
    native_sha256: str
    project: Project
    objects: tuple[SavedObject, ...]
    references: tuple[WingDatum, ...] = ()
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self):
        if type(self.schema_version) is int and self.schema_version > SCHEMA_VERSION:
            raise UnsupportedSchema("Unsupported future manifest schema")
        integer(self.schema_version, "manifest schema", SCHEMA_VERSION, SCHEMA_VERSION)
        portable_path(self.native_filename, filename=True)
        if not self.native_filename.lower().endswith(".fcstd"):
            raise ValidationError("Manifest must link a native FCStd document")
        if not isinstance(self.native_sha256, str) or not re.fullmatch(
            "[0-9a-f]{64}", self.native_sha256
        ):
            raise ValidationError("Invalid native document SHA256")
        if not isinstance(self.project, Project):
            raise ValidationError("A validated project snapshot is required")
        records(self.objects, SavedObject, "saved objects")
        records(self.references, WingDatum, "semantic references")
        ids = {o.id for o in self.objects}
        components = {c.id for c in self.project.geometry.components}
        if not components <= ids or any(
            r.component_id not in components for r in self.references
        ):
            raise ValidationError(
                "Manifest object/reference identities are inconsistent"
            )
        if ids & {r.id for r in self.references}:
            raise ValidationError("Datum and solid identities must be distinct")

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "native_filename": self.native_filename,
            "native_sha256": self.native_sha256,
            "project": self.project.to_dict(),
            "objects": [o.to_dict() for o in self.objects],
            "references": [r.to_dict() for r in self.references],
        }

    def to_json(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, allow_nan=False) + "\n"
        )

    @classmethod
    def from_json(cls, source):
        data = decode_json(source)
        if (
            isinstance(data, dict)
            and type(data.get("schema_version")) is int
            and data["schema_version"] > SCHEMA_VERSION
        ):
            raise UnsupportedSchema("Unsupported future manifest schema")
        data = fields(data, cls.__dataclass_fields__, "manifest")
        return cls(
            data["native_filename"],
            data["native_sha256"],
            Project.from_dict(data["project"]),
            tuple(
                SavedObject.from_dict(o)
                for o in array(data["objects"], "saved objects")
            ),
            tuple(
                WingDatum.from_dict(r) for r in array(data["references"], "references")
            ),
            data["schema_version"],
        )
