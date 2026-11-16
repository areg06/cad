"""Host-free assembly requests on the shared serialized command dispatcher."""

from dataclasses import dataclass

from aeroworkbench.domain.assembly import AircraftAssembly
from aeroworkbench.domain.validation import number, stable_id, text

from .inspection import ReadRequest, Revision


@dataclass(frozen=True)
class CreateAircraftDemo:
    pass


@dataclass(frozen=True)
class CreateAssembly:
    assembly: AircraftAssembly

    def __post_init__(self):
        if not isinstance(self.assembly, AircraftAssembly):
            raise ValueError("A validated assembly is required")


@dataclass(frozen=True)
class GetAssemblyState(ReadRequest):
    pass


@dataclass(frozen=True)
class UpdateAssembly:
    assembly: AircraftAssembly
    expected_revision: str

    def __post_init__(self):
        if not isinstance(self.assembly, AircraftAssembly):
            raise ValueError("Validated assembly required")
        stable_id(self.expected_revision, "expected assembly revision")


@dataclass(frozen=True)
class MakeInstanceIndependent:
    instance_id: str
    expected_revision: str

    def __post_init__(self):
        stable_id(self.instance_id, "instance ID")
        stable_id(self.expected_revision, "expected assembly revision")


@dataclass(frozen=True)
class SaveAssembly:
    path: str
    expected_revision: str

    def __post_init__(self):
        text(self.path, "native assembly path")
        stable_id(self.expected_revision, "expected assembly revision")


@dataclass(frozen=True)
class OpenAssembly:
    path: str

    def __post_init__(self):
        text(self.path, "native assembly path")


@dataclass(frozen=True)
class CheckAssemblyClearance(ReadRequest):
    first_id: str
    second_id: str
    tolerance_mm: float = 0.001

    def __post_init__(self):
        super().__post_init__()
        stable_id(self.first_id, "first instance")
        stable_id(self.second_id, "second instance")
        if self.first_id == self.second_id:
            raise ValueError("Choose two different physical instances")
        number(self.tolerance_mm, "clearance classification tolerance mm", 1e-6, 1)


@dataclass(frozen=True)
class TessellateAssemblyPart(ReadRequest):
    instance_id: str
    linear_deflection_mm: float = 0.5
    angular_deflection_deg: float = 15

    def __post_init__(self):
        super().__post_init__()
        stable_id(self.instance_id, "physical instance")
        number(self.linear_deflection_mm, "linear deflection mm", 0.01, 10)
        number(self.angular_deflection_deg, "angular deflection deg", 1, 90)


@dataclass(frozen=True)
class AssemblyOutcome:
    assembly_id: str
    revision: Revision
    assembly: dict
    mass_balance: dict
    details: dict
