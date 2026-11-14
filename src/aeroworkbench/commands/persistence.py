"""Explicit native-file persistence requests, independent of host and dialogs."""

from dataclasses import dataclass

from aeroworkbench.domain.validation import stable_id, text


@dataclass(frozen=True)
class SaveProject:
    path: str
    expected_revision: str
    repair_manifest: bool = False

    def __post_init__(self):
        text(self.path, "native document path")
        stable_id(self.expected_revision, "expected revision")
        if type(self.repair_manifest) is not bool:
            raise ValueError("repair_manifest must be boolean")


@dataclass(frozen=True)
class OpenProject:
    path: str

    def __post_init__(self):
        text(self.path, "native document path")


@dataclass(frozen=True)
class PersistenceOutcome:
    project_id: str
    geometry_revision_id: str
    native_path: str
    manifest_path: str
    warnings: tuple[str, ...] = ()
