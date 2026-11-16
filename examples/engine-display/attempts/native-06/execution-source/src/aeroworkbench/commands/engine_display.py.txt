"""Typed static-display requests on the common dispatcher, independent of host."""

from dataclasses import dataclass, field

from aeroworkbench.domain.engine_display import EngineDisplayParameters
from aeroworkbench.domain.printing import PrinterProfile
from aeroworkbench.domain.validation import number, stable_id

from .exporting import ExportSettings
from .inspection import ReadRequest


@dataclass(frozen=True)
class CreateEngineDisplay:
    parameters: EngineDisplayParameters = field(default_factory=EngineDisplayParameters)

    def __post_init__(self):
        if not isinstance(self.parameters, EngineDisplayParameters):
            raise ValueError("Validated static display dimensions required")


@dataclass(frozen=True)
class GetEngineDisplayState(ReadRequest):
    pass


@dataclass(frozen=True)
class UpdateEngineDisplay(CreateEngineDisplay):
    expected_revision: str = ""

    def __post_init__(self):
        super().__post_init__()
        stable_id(self.expected_revision, "expected display revision")


@dataclass(frozen=True)
class InspectExplodedDisplay(ReadRequest):
    separation_mm: float = 80

    def __post_init__(self):
        super().__post_init__()
        number(self.separation_mm, "derived exploded inspection separation mm", 10, 500)


@dataclass(frozen=True)
class ExportStaticDisplayCasing(ReadRequest):
    profile: PrinterProfile = field(default_factory=PrinterProfile)
    settings: ExportSettings = field(default_factory=ExportSettings)

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.profile, PrinterProfile) or not isinstance(
            self.settings, ExportSettings
        ):
            raise ValueError(
                "Explicit validated print profile and mesh settings required"
            )
        if (
            self.settings.stl_encoding != "binary"
            or self.settings.step_file_unit != "mm"
        ):
            raise ValueError("Static display export uses 3MF in millimetres")
