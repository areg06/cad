"""Immutable project snapshots and explicit versioned JSON serialization."""

import json
from dataclasses import asdict, dataclass, field

from .frames import Frame, Transform
from .recipes import RecipeComponent
from .units import UnitSystem
from .validation import (
    UnsupportedSchema,
    ValidationError,
    array,
    fields,
    integer,
    new_id,
    number,
    records,
    stable_id,
    text,
)

SCHEMA_VERSION = 2


@dataclass(frozen=True)
class WingParameters:
    total_span_mm: float = 1000.0
    root_chord_mm: float = 200.0
    tip_chord_mm: float = 120.0
    sweep_deg: float = 0.0
    dihedral_deg: float = 0.0
    twist_deg: float = 0.0
    airfoil: str = "0012"

    def __post_init__(self):
        for name in ("total_span_mm", "root_chord_mm", "tip_chord_mm"):
            object.__setattr__(self, name, number(getattr(self, name), name, 1, 100000))
        for name, limit in (("sweep_deg", 60), ("dihedral_deg", 45), ("twist_deg", 30)):
            object.__setattr__(
                self, name, number(getattr(self, name), name, -limit, limit)
            )
        if self.airfoil != "0012":
            raise ValidationError(
                "Only the initial NACA 0012 parameter schema is supported"
            )

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**fields(data, cls.__dataclass_fields__, "wing parameters"))


@dataclass(frozen=True)
class WingComponent:
    id: str = field(default_factory=new_id)
    name: str = "Wing"
    parameters: WingParameters = field(default_factory=WingParameters)
    transform: Transform = field(default_factory=Transform)

    def __post_init__(self):
        stable_id(self.id)
        text(self.name, "component name")
        if not isinstance(self.parameters, WingParameters):
            raise ValidationError("Wing parameters must be validated WingParameters")
        if not isinstance(self.transform, Transform):
            raise ValidationError("Component transform must be a validated Transform")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "parameters": self.parameters.to_dict(),
            "transform": self.transform.to_dict(),
        }

    @classmethod
    def from_dict(cls, data):
        data = fields(data, {"id", "name", "parameters", "transform"}, "wing component")
        return cls(
            data["id"],
            data["name"],
            WingParameters.from_dict(data["parameters"]),
            Transform.from_dict(data["transform"]),
        )


@dataclass(frozen=True)
class GeometryRevision:
    id: str = field(default_factory=new_id)
    number: int = 0
    components: tuple = ()

    def __post_init__(self):
        stable_id(self.id)
        integer(self.number, "geometry revision")
        records(self.components, (WingComponent, RecipeComponent), "components")

    def to_dict(self):
        return {
            "id": self.id,
            "number": self.number,
            "components": [c.to_dict() for c in self.components],
        }

    @classmethod
    def from_dict(cls, data):
        data = fields(data, {"id", "number", "components"}, "geometry revision")
        components = tuple(
            (
                RecipeComponent.from_dict(c)
                if isinstance(c, dict) and c.get("kind") == "recipe"
                else WingComponent.from_dict(c)
            )
            for c in array(data["components"], "components")
        )
        return cls(data["id"], data["number"], components)


@dataclass(frozen=True)
class AnalysisReference:
    """Provenance pointer only; contains no computed or assumed solver result."""

    id: str
    project_id: str
    geometry_revision_id: str
    method: str
    result_uri: str

    def __post_init__(self):
        for name in ("id", "project_id", "geometry_revision_id"):
            stable_id(getattr(self, name), name)
        text(self.method, "analysis method")
        text(self.result_uri, "result URI")

    def is_stale(self, geometry):
        return self.geometry_revision_id != geometry.id

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**fields(data, cls.__dataclass_fields__, "analysis reference"))


@dataclass(frozen=True)
class ViewSettings:
    display_mode: str = "shaded"
    zoom: float = 1.0

    def __post_init__(self):
        if self.display_mode not in ("shaded", "wireframe"):
            raise ValidationError("Unsupported display mode")
        object.__setattr__(self, "zoom", number(self.zoom, "zoom", 1e-6, 1e6))

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**fields(data, cls.__dataclass_fields__, "view settings"))


@dataclass(frozen=True)
class Project:
    id: str = field(default_factory=new_id)
    name: str = "Untitled"
    geometry: GeometryRevision = field(default_factory=GeometryRevision)
    view: ViewSettings = field(default_factory=ViewSettings)
    analyses: tuple = ()
    units: UnitSystem = field(default_factory=UnitSystem)
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self):
        stable_id(self.id)
        text(self.name, "project name")
        integer(self.schema_version, "schema version", 1, SCHEMA_VERSION)
        if (
            self.schema_version == 1
            and isinstance(self.geometry, GeometryRevision)
            and any(isinstance(c, RecipeComponent) for c in self.geometry.components)
        ):
            raise ValidationError("Mechanical recipes require project schema 2")
        for name, cls in (
            ("geometry", GeometryRevision),
            ("view", ViewSettings),
            ("units", UnitSystem),
        ):
            if not isinstance(getattr(self, name), cls):
                raise ValidationError(f"{name} must be a validated {cls.__name__}")
        records(self.analyses, AnalysisReference, "analysis references")
        if any(a.project_id != self.id for a in self.analyses):
            raise ValidationError("Analysis reference belongs to a different project")

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "id": self.id,
            "name": self.name,
            "units": self.units.to_dict(),
            "frames": {"aircraft": Frame.AIRCRAFT.value, "cad": Frame.CAD.value},
            "geometry": self.geometry.to_dict(),
            "view": self.view.to_dict(),
            "analyses": [a.to_dict() for a in self.analyses],
        }

    def to_json(self):
        return (
            json.dumps(self.to_dict(), indent=2, sort_keys=True, allow_nan=False) + "\n"
        )

    @classmethod
    def from_dict(cls, data):
        if (
            isinstance(data, dict)
            and type(data.get("schema_version")) is int
            and data["schema_version"] > SCHEMA_VERSION
        ):
            raise UnsupportedSchema("Unsupported future project schema")
        data = fields(
            data,
            {
                "schema_version",
                "id",
                "name",
                "units",
                "frames",
                "geometry",
                "view",
                "analyses",
            },
            "project",
        )
        integer(data["schema_version"], "schema version", 1, SCHEMA_VERSION)
        frame_data = fields(data["frames"], {"aircraft", "cad"}, "frames")
        if frame_data != {"aircraft": Frame.AIRCRAFT.value, "cad": Frame.CAD.value}:
            raise ValidationError("Project frame declarations are incompatible")
        return cls(
            id=data["id"],
            name=data["name"],
            units=UnitSystem.from_dict(data["units"]),
            schema_version=data["schema_version"],
            geometry=GeometryRevision.from_dict(data["geometry"]),
            view=ViewSettings.from_dict(data["view"]),
            analyses=tuple(
                AnalysisReference.from_dict(a)
                for a in array(data["analyses"], "analyses")
            ),
        )

    @classmethod
    def from_json(cls, source):
        def unique_object(pairs):
            data = {}
            for key, value in pairs:
                if key in data:
                    raise ValidationError(f"Duplicate JSON key: {key}")
                data[key] = value
            return data

        def invalid_constant(value):
            raise ValidationError(f"Non-finite JSON number: {value}")

        try:
            return cls.from_dict(
                json.loads(
                    source,
                    object_pairs_hook=unique_object,
                    parse_constant=invalid_constant,
                )
            )
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValidationError("Invalid project JSON") from exc
