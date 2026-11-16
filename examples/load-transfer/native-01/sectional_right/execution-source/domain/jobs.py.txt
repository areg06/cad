"""Portable immutable analysis provenance and separate execution/validation states."""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from enum import Enum

from .frames import Frame
from .manifest import decode_json, portable_path
from .validation import array, fields, integer, number, stable_id, text

MAX_INPUT_BYTES = 16 * 1024 * 1024
FRAMES = {frame.value for frame in Frame} | {
    "airfoil_xy_aft_up",
    "openvsp_aft_right_up",
    "cfd_aft_right_up",
    "channel_xy_downstream_up",
    "structural_xyz",
}
UNITS = {
    "1",
    "m",
    "mm",
    "m^2",
    "m^3",
    "m^4",
    "kg",
    "s",
    "K",
    "N",
    "N/m",
    "Pa",
    "m/s",
    "kg/m^3",
    "Pa*s",
    "deg",
    "rad",
    "1/m",
    "Hz",
    "1/s",
    "N*m",
    "J",
    "W",
    "m/s^2",
    "kg/m^2",
    "W/(m*K)",
    "W/m^2",
    "K/m",
    "J/(kg*K)",
}


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(canonical(data).encode()).hexdigest()


def sha256(value, name="SHA256"):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError(name + " must be a lowercase SHA256 digest")
    return value


def geometry_digest(geometry):
    """Canonical domain snapshot, not a promise of byte-identical OCCT serialization."""
    return digest(geometry.to_dict())


class JobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    INTERRUPTED = "interrupted"


TERMINAL = frozenset(
    state.value
    for state in JobState
    if state not in (JobState.QUEUED, JobState.RUNNING)
)


@dataclass(frozen=True)
class GeometryStamp:
    project_id: str
    revision_id: str
    sha256: str
    representation: str
    length_unit: str
    frame: str
    angle_unit: str

    def __post_init__(self):
        stable_id(self.project_id, "job project")
        stable_id(self.revision_id, "job geometry revision")
        sha256(self.sha256)
        if self.representation not in (
            "canonical_project_geometry",
            "brep",
            "airfoil_coordinates",
            "surface_coordinates",
            "primitive_solid",
            "synthetic_fixture",
        ):
            raise ValueError("Explicit supported geometry representation required")
        if self.length_unit not in ("m", "mm", "1"):
            raise ValueError("Explicit geometry length unit required")
        if self.frame not in FRAMES or self.angle_unit not in ("deg", "rad"):
            raise ValueError("Explicit supported geometry frame/angle unit required")


@dataclass(frozen=True)
class MeshStamp:
    id: str
    sha256: str

    def __post_init__(self):
        stable_id(self.id, "mesh id")
        sha256(self.sha256, "mesh SHA256")


@dataclass(frozen=True)
class QuantityInput:
    name: str
    value: float
    unit: str
    source: str

    def __post_init__(self):
        text(self.name, "quantity name")
        number(self.value, "quantity value")
        text(self.source, "quantity source")
        if self.unit not in UNITS:
            raise ValueError("Declare a supported quantity unit")


@dataclass(frozen=True)
class InputFile:
    name: str
    sha256: str
    bytes: int
    role: str

    def __post_init__(self):
        portable_path(self.name, filename=True)
        if (
            self.name.startswith(".")
            or len(self.name) > 160
            or any(ord(c) < 32 for c in self.name)
        ):
            raise ValueError("Use a bounded visible input basename")
        sha256(self.sha256)
        integer(self.bytes, "input bytes", 0, MAX_INPUT_BYTES)
        if self.role not in (
            "geometry",
            "mesh",
            "configuration",
            "reference",
            "synthetic",
        ):
            raise ValueError("Input role must be explicit")


@dataclass(frozen=True)
class JobSpec:
    id: str
    case_id: str
    geometry: GeometryStamp
    adapter_id: str
    adapter_version: str
    solver_name: str
    solver_version: str
    data_class: str
    frame: str
    unit_convention: str
    operating_conditions: tuple
    reference_quantities: tuple
    material_sources: tuple
    inputs: tuple
    settings_json: str
    mesh: MeshStamp | None = None
    timeout_s: float = 30
    estimated_memory_bytes: int = 256 * 1024 * 1024
    schema_version: int = 1

    def __post_init__(self):
        integer(self.schema_version, "job schema", 1, 1)
        stable_id(self.id, "job id")
        stable_id(self.case_id, "case id")
        if not isinstance(self.geometry, GeometryStamp):
            raise ValueError("Geometry provenance required")
        for name in ("adapter_id", "adapter_version", "solver_name", "solver_version"):
            text(getattr(self, name), name)
        if not re.fullmatch("[a-z][a-z0-9_.-]{0,79}", self.adapter_id):
            raise ValueError("Adapter id must be a portable identifier")
        if self.data_class not in ("synthetic", "analysis"):
            raise ValueError("Data class must distinguish synthetic from analysis")
        if self.frame not in FRAMES:
            raise ValueError("Explicit supported analysis frame required")
        if self.unit_convention != "SI_explicit_quantities":
            raise ValueError(
                "Declare SI reference convention with explicit quantity units"
            )
        for name in ("operating_conditions", "reference_quantities"):
            values = getattr(self, name)
            if (
                not isinstance(values, tuple)
                or len(values) > 64
                or any(not isinstance(v, QuantityInput) for v in values)
            ):
                raise ValueError("Bounded typed quantities required")
            if len({v.name for v in values}) != len(values):
                raise ValueError("Duplicate quantity name")
        if (
            not isinstance(self.material_sources, tuple)
            or not self.material_sources
            or len(self.material_sources) > 32
        ):
            raise ValueError(
                "Declare material sources or explicit not-applicable reason"
            )
        for source in self.material_sources:
            text(source, "material source")
        if (
            not isinstance(self.inputs, tuple)
            or len(self.inputs) > 32
            or any(not isinstance(v, InputFile) for v in self.inputs)
        ):
            raise ValueError("Bounded typed input inventory required")
        if len({v.name for v in self.inputs}) != len(self.inputs):
            raise ValueError("Duplicate input filename")
        if self.geometry.representation != "synthetic_fixture" and not any(
            v.role == "geometry" and v.sha256 == self.geometry.sha256
            for v in self.inputs
        ):
            raise ValueError("Geometry identity must match a captured geometry input")
        if self.mesh is not None:
            if not isinstance(self.mesh, MeshStamp) or not any(
                v.role == "mesh" and v.sha256 == self.mesh.sha256 for v in self.inputs
            ):
                raise ValueError("Mesh identity must match a captured mesh input")
        data = decode_json(self.settings_json)
        if not isinstance(data, dict) or len(canonical(data).encode()) > 65536:
            raise ValueError("Solver settings must be a bounded JSON object")
        object.__setattr__(self, "settings_json", canonical(data))
        number(self.timeout_s, "job timeout seconds", 0.1, 3600)
        integer(
            self.estimated_memory_bytes,
            "estimated worker memory",
            1024 * 1024,
            4 * 1024**3,
        )

    def to_dict(self):
        data = asdict(self)
        data["settings"] = json.loads(data.pop("settings_json"))
        return json.loads(canonical(data))

    @classmethod
    def from_dict(cls, data):
        names = set(cls.__dataclass_fields__) - {"settings_json"} | {"settings"}
        data = dict(fields(data, names, "job spec"))
        data["geometry"] = GeometryStamp(
            **fields(
                data["geometry"], GeometryStamp.__dataclass_fields__, "geometry stamp"
            )
        )
        data["mesh"] = (
            None
            if data["mesh"] is None
            else MeshStamp(
                **fields(data["mesh"], MeshStamp.__dataclass_fields__, "mesh stamp")
            )
        )
        for key in ("operating_conditions", "reference_quantities"):
            data[key] = tuple(
                QuantityInput(
                    **fields(v, QuantityInput.__dataclass_fields__, "quantity")
                )
                for v in array(data[key], key)
            )
        data["inputs"] = tuple(
            InputFile(**fields(v, InputFile.__dataclass_fields__, "input"))
            for v in array(data["inputs"], "inputs")
        )
        data["material_sources"] = tuple(
            array(data["material_sources"], "material sources")
        )
        data["settings_json"] = canonical(data.pop("settings"))
        return cls(**data)

    @property
    def fingerprint(self):
        data = self.to_dict()
        data.pop("id")
        return digest(data)

    @property
    def settings_digest(self):
        data = self.to_dict()
        for key in ("id", "case_id", "geometry"):
            data.pop(key)
        return digest(data)


def freshness(spec, geometry, settings):
    reasons = []
    if geometry is None:
        reasons.append("current_geometry_unknown")
    elif geometry != asdict(spec.geometry):
        reasons.append("geometry_changed")
    if settings is None:
        reasons.append("current_settings_unknown")
    elif settings != spec.settings_digest:
        reasons.append("settings_changed")
    return {"status": "current" if not reasons else "stale", "reasons": reasons}
