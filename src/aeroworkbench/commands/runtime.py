"""Explicit opt-in diagnostics and recovery command contracts."""

from dataclasses import dataclass

from aeroworkbench.domain.validation import number, stable_id, text


@dataclass(frozen=True)
class CreateCheckpoint:
    expected_revision: str

    def __post_init__(self):
        stable_id(self.expected_revision, "expected revision")


@dataclass(frozen=True)
class RecoverCheckpoint:
    path: str

    def __post_init__(self):
        text(self.path, "recovery record path")


@dataclass(frozen=True)
class RunDiagnostics:
    object_id: str
    expected_revision: str
    linear_deflection_mm: float = 1.0
    angular_deflection_deg: float = 30.0

    def __post_init__(self):
        stable_id(self.object_id, "diagnostic object")
        stable_id(self.expected_revision, "expected revision")
        object.__setattr__(
            self,
            "linear_deflection_mm",
            number(self.linear_deflection_mm, "linear deflection mm", 0.001, 100),
        )
        object.__setattr__(
            self,
            "angular_deflection_deg",
            number(self.angular_deflection_deg, "angular deflection degrees", 1, 90),
        )


@dataclass(frozen=True)
class CheckpointOutcome:
    project_id: str
    geometry_revision_id: str
    record_path: str
    native_bytes: int


@dataclass(frozen=True)
class DiagnosticOutcome:
    report_path: str
    report: dict
