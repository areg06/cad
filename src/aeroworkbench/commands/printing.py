"""Bounded print preparation requests/results; never a physical-printer command."""

from dataclasses import dataclass, field

from aeroworkbench.domain.printing import PrinterProfile, PrintSection
from aeroworkbench.domain.validation import new_id, stable_id


@dataclass(frozen=True)
class PreparePrint:
    object_id: str
    expected_revision: str
    profile: PrinterProfile = field(default_factory=PrinterProfile)
    section: PrintSection = field(default_factory=PrintSection)

    def __post_init__(self):
        stable_id(self.object_id, "source wing")
        stable_id(self.expected_revision, "source revision")
        if not isinstance(self.profile, PrinterProfile) or not isinstance(
            self.section, PrintSection
        ):
            raise ValueError("Validated profile and section required")


@dataclass(frozen=True)
class PrintPreparationOutcome:
    parent_project_id: str
    parent_revision_id: str
    source_object_id: str
    output_dir: str
    preview_path: str
    parts: tuple
    digital_status: str
    physical_fit_status: str = "PENDING"
    preparation_id: str = field(default_factory=new_id)
    elapsed_ms: float = 0.0
