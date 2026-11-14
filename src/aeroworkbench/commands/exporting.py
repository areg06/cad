"""Digital export contract; destination is a trusted adapter-owned directory."""

from dataclasses import dataclass

from aeroworkbench.domain.validation import stable_id


@dataclass(frozen=True)
class ExportPart:
    object_id: str
    expected_revision: str
    format: str
    length_unit: str

    def __post_init__(self):
        stable_id(self.object_id, "export object")
        stable_id(self.expected_revision, "expected revision")
        if self.format not in ("step", "stl") or self.length_unit != "mm":
            raise ValueError("Export requires step/stl and explicit model units mm")


@dataclass(frozen=True)
class ExportOutcome:
    project_id: str
    geometry_revision_id: str
    object_id: str
    path: str
    format: str
    model_length_unit: str
    file_units: str
    bytes: int
    sha256: str
    manufacturing_validated: bool = False
