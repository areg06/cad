"""Digital export contract; destination is a trusted adapter-owned directory."""

import re
from dataclasses import dataclass, field

from aeroworkbench.domain.validation import number, stable_id


@dataclass(frozen=True)
class ExportSettings:
    linear_deflection_mm: float = 0.1
    angular_deflection_deg: float = 10.0
    stl_encoding: str = "binary"
    step_file_unit: str = "mm"

    def __post_init__(self):
        number(self.linear_deflection_mm, "linear deflection mm", 0.01, 5)
        number(self.angular_deflection_deg, "angular deflection degrees", 1, 60)
        if self.stl_encoding not in ("binary", "ascii"):
            raise ValueError("STL encoding must be binary or ascii")
        if self.step_file_unit not in ("mm", "inch"):
            raise ValueError("STEP file unit must be mm or inch")


@dataclass(frozen=True)
class ExportPart:
    object_id: str
    expected_revision: str
    format: str
    length_unit: str
    settings: ExportSettings = field(default_factory=ExportSettings)
    filename: str | None = None
    replace_sha256: str | None = None

    def __post_init__(self):
        stable_id(self.object_id, "export object")
        stable_id(self.expected_revision, "expected revision")
        if self.format not in ("step", "stl", "3mf") or self.length_unit != "mm":
            raise ValueError("Export requires step/stl/3mf and explicit model units mm")
        if not isinstance(self.settings, ExportSettings):
            raise ValueError("Validated format settings required")
        if self.format != "step" and self.settings.step_file_unit != "mm":
            raise ValueError(
                "Mesh coordinates use mm; STEP file units apply only to STEP"
            )
        if self.format != "stl" and self.settings.stl_encoding != "binary":
            raise ValueError("STL encoding applies only to STL")
        if self.format == "step" and (
            self.settings.linear_deflection_mm != 0.1
            or self.settings.angular_deflection_deg != 10
        ):
            raise ValueError("Mesh tessellation settings do not apply to precise STEP")
        if self.filename is not None:
            name = self.filename
            if (
                not isinstance(name, str)
                or not name
                or name.startswith(".")
                or len(name.encode()) > 160
                or any(c in name for c in "/\\\x00")
                or any(ord(c) < 32 for c in name)
                or not name.lower().endswith("." + self.format)
            ):
                raise ValueError(
                    "Choose a file name matching the format inside exports"
                )
        if self.replace_sha256 is not None:
            if not isinstance(self.replace_sha256, str) or not re.fullmatch(
                "[0-9a-f]{64}", self.replace_sha256
            ):
                raise ValueError("Invalid overwrite fingerprint")
            if self.filename is None:
                raise ValueError("Overwrite requires an explicit target file name")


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
    metadata_path: str = ""
    elapsed_ms: float = 0.0
    verification: dict = field(default_factory=dict)
