"""Editable rigid aircraft assemblies and SI mass properties, without a CAD host.

Local/project coordinates use aircraft FRD and millimetres. Tensors and mass
calculations use metres, kilograms and kg*m². Active Rz Ry Rx rotates a local
tensor as R I R^T; parallel-axis terms use m[(d.d)Id - d d^T].
"""

import hashlib
import itertools
import json
import math
from dataclasses import dataclass, field, replace

from .frames import Transform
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
    vector3,
)

ROLES = frozenset(("wing", "tail", "fuselage", "propulsion", "payload", "other"))
ZERO_TENSOR = ((0.0, 0.0, 0.0),) * 3


def _diagonal(values):
    return tuple(
        tuple(values[i] if i == j else 0.0 for j in range(3)) for i in range(3)
    )


@dataclass(frozen=True)
class PrimitiveSubmodel:
    """Box corner origin; cylinders/sleeves along local+X (millimetres)."""

    kind: str
    dimensions_mm: tuple

    def __post_init__(self):
        if not isinstance(self.kind, str):
            raise ValidationError("Shape kind must be text")
        count = {"box": 3, "cylinder": 2, "sleeve": 3}.get(self.kind)
        if (
            count is None
            or not isinstance(self.dimensions_mm, tuple)
            or len(self.dimensions_mm) != count
        ):
            raise ValidationError(
                "Box L/W/H, cylinder L/R or sleeve L/Router/Rinner required"
            )
        object.__setattr__(
            self,
            "dimensions_mm",
            tuple(
                number(v, "submodel dimension mm", 0.001, 100000)
                for v in self.dimensions_mm
            ),
        )
        if self.kind == "sleeve":
            from .recipes import SleeveRecipe

            length, outer, inner = self.dimensions_mm
            SleeveRecipe(outer, inner, length)

    @property
    def volume_m3(self):
        d = tuple(v * 0.001 for v in self.dimensions_mm)
        if self.kind == "box":
            return math.prod(d)
        return (
            math.pi * (d[1] ** 2 - (d[2] ** 2 if self.kind == "sleeve" else 0)) * d[0]
        )

    @property
    def center_m(self):
        d = self.dimensions_mm
        return (
            tuple(v * 0.0005 for v in d)
            if self.kind == "box"
            else (d[0] * 0.0005, 0.0, 0.0)
        )

    def mass_properties(self, mass_kg):
        d = tuple(v * 0.001 for v in self.dimensions_mm)
        if self.kind == "box":
            inertia = tuple(
                mass_kg * (d[(i + 1) % 3] ** 2 + d[(i + 2) % 3] ** 2) / 12
                for i in range(3)
            )
        else:
            length, radius = d[:2]
            radius_squared = radius**2 + (d[2] ** 2 if self.kind == "sleeve" else 0)
            inertia = (
                mass_kg * radius_squared / 2,
                mass_kg * (length**2 + 3 * radius_squared) / 12,
                mass_kg * (length**2 + 3 * radius_squared) / 12,
            )
        return LocalMass(mass_kg, self.center_m, _diagonal(inertia))

    def to_dict(self):
        return {
            "kind": self.kind,
            "dimensions_mm": list(self.dimensions_mm),
            "frame": "aircraft_frd",
            "origin": "corner" if self.kind == "box" else "axis_start",
        }

    @classmethod
    def from_dict(cls, raw):
        fields(raw, ("kind", "dimensions_mm", "frame", "origin"), "editable submodel")
        if raw["frame"] != "aircraft_frd" or raw["origin"] != (
            "corner" if raw["kind"] == "box" else "axis_start"
        ):
            raise ValidationError("Explicit supported local frame/origin required")
        return cls(
            raw["kind"], tuple(array(raw["dimensions_mm"], "submodel dimensions"))
        )

    @property
    def geometry_sha256(self):
        return hashlib.sha256(
            json.dumps(self.to_dict(), sort_keys=True).encode()
        ).hexdigest()


@dataclass(frozen=True)
class MassInput:
    """Exactly one source mode, so density and explicit mass cannot be summed."""

    mode: str = "missing"
    value: float | None = None
    source: str = "Not supplied"

    def __post_init__(self):
        if self.mode not in ("missing", "explicit_mass", "density"):
            raise ValidationError("Choose missing, explicit_mass or density")
        text(self.source, "mass/material provenance")
        if self.mode == "missing":
            if self.value is not None:
                raise ValidationError("Missing mass must not contain an assumed value")
        else:
            if self.source.strip().casefold() == "not supplied":
                raise ValidationError("A provided mass/density needs its own source")
            object.__setattr__(
                self, "value", number(self.value, "mass or density", 1e-12, 1e9)
            )

    @property
    def unit(self):
        return {"missing": None, "explicit_mass": "kg", "density": "kg/m^3"}[self.mode]

    def mass_kg(self, shape):
        if self.mode == "missing":
            return None
        result = (
            self.value if self.mode == "explicit_mass" else self.value * shape.volume_m3
        )
        return number(result, "resolved mass kg", 1e-15, 1e12)

    def to_dict(self):
        return {
            "mode": self.mode,
            "value": self.value,
            "unit": self.unit,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, raw):
        fields(raw, ("mode", "value", "unit", "source"), "mass input")
        result = cls(raw["mode"], raw["value"], raw["source"])
        if raw["unit"] != result.unit:
            raise ValidationError("Explicit mass/density units differ")
        return result


@dataclass(frozen=True)
class PartDefinition:
    id: str
    name: str
    submodel: PrimitiveSubmodel
    mass: MassInput = field(default_factory=MassInput)

    def __post_init__(self):
        stable_id(self.id, "part definition ID")
        text(self.name, "part definition name")
        if not isinstance(self.submodel, PrimitiveSubmodel) or not isinstance(
            self.mass, MassInput
        ):
            raise ValidationError(
                "Typed editable submodel and mass definition required"
            )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "submodel": self.submodel.to_dict(),
            "mass": self.mass.to_dict(),
        }

    @classmethod
    def from_dict(cls, raw):
        fields(raw, ("id", "name", "submodel", "mass"), "part definition")
        return cls(
            raw["id"],
            raw["name"],
            PrimitiveSubmodel.from_dict(raw["submodel"]),
            MassInput.from_dict(raw["mass"]),
        )


@dataclass(frozen=True)
class ComponentInstance:
    id: str
    name: str
    part_id: str
    role: str
    transform: Transform = field(default_factory=Transform)
    mass_override: MassInput | None = None

    def __post_init__(self):
        stable_id(self.id, "instance ID")
        stable_id(self.part_id, "referenced part ID")
        text(self.name, "instance name")
        if (
            not isinstance(self.role, str)
            or self.role not in ROLES
            or not isinstance(self.transform, Transform)
        ):
            raise ValidationError("Named component role and rigid transform required")
        if any(abs(v) > 1e6 for v in self.transform.translation_mm):
            raise ValidationError("Supported assembly translations are bounded to1000m")
        if self.mass_override is not None and not isinstance(
            self.mass_override, MassInput
        ):
            raise ValidationError(
                "An instance override must be an explicit typed mass input"
            )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "part_id": self.part_id,
            "role": self.role,
            "transform": self.transform.to_dict(),
            "mass_override": self.mass_override.to_dict()
            if self.mass_override is not None
            else None,
        }

    @classmethod
    def from_dict(cls, raw):
        fields(
            raw,
            ("id", "name", "part_id", "role", "transform", "mass_override"),
            "assembly instance",
        )
        return cls(
            raw["id"],
            raw["name"],
            raw["part_id"],
            raw["role"],
            Transform.from_dict(raw["transform"]),
            MassInput.from_dict(raw["mass_override"])
            if raw["mass_override"] is not None
            else None,
        )


@dataclass(frozen=True)
class AircraftAssembly:
    id: str = field(default_factory=new_id)
    name: str = "Aircraft assembly"
    revision_id: str = field(default_factory=new_id)
    revision_number: int = 0
    parts: tuple = ()
    instances: tuple = ()
    note: str = "Illustrative geometry and mass assumptions; not a flight-ready design"

    def __post_init__(self):
        stable_id(self.id, "assembly ID")
        stable_id(self.revision_id, "assembly revision")
        integer(self.revision_number, "assembly revision number")
        text(self.name, "assembly name")
        text(self.note, "assembly qualification")
        records(self.parts, PartDefinition, "part definitions")
        records(self.instances, ComponentInstance, "component instances")
        if len(self.parts) > 64 or len(self.instances) > 256:
            raise ValidationError("Assembly exceeds64 definitions/256 instances")
        identifiers = [
            self.id,
            self.revision_id,
            *(p.id for p in self.parts),
            *(i.id for i in self.instances),
        ]
        if len(set(identifiers)) != len(identifiers):
            raise ValidationError("Assembly identities must be distinct")
        if any(i.part_id not in {p.id for p in self.parts} for i in self.instances):
            raise ValidationError(
                "An instance references a missing editable part definition"
            )

    def to_dict(self):
        return {
            "schema_version": 1,
            "id": self.id,
            "name": self.name,
            "revision_id": self.revision_id,
            "revision_number": self.revision_number,
            "length_unit": "mm",
            "frame": "aircraft_frd",
            "parts": [p.to_dict() for p in self.parts],
            "instances": [i.to_dict() for i in self.instances],
            "note": self.note,
        }

    def to_json(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, allow_nan=False) + "\n"
        )

    @classmethod
    def from_dict(cls, raw):
        if (
            isinstance(raw, dict)
            and type(raw.get("schema_version")) is int
            and raw["schema_version"] > 1
        ):
            raise UnsupportedSchema(
                "Unsupported future assembly schema; preserve original file"
            )
        fields(
            raw,
            (
                "schema_version",
                "id",
                "name",
                "revision_id",
                "revision_number",
                "length_unit",
                "frame",
                "parts",
                "instances",
                "note",
            ),
            "aircraft assembly",
        )
        if (
            type(raw["schema_version"]) is not int
            or raw["schema_version"] != 1
            or raw["length_unit"] != "mm"
            or raw["frame"] != "aircraft_frd"
        ):
            raise ValidationError("Assembly schema1 uses explicit aircraft FRD/mm")
        return cls(
            raw["id"],
            raw["name"],
            raw["revision_id"],
            raw["revision_number"],
            tuple(
                PartDefinition.from_dict(p)
                for p in array(raw["parts"], "part definitions")
            ),
            tuple(
                ComponentInstance.from_dict(i)
                for i in array(raw["instances"], "instances")
            ),
            raw["note"],
        )

    @classmethod
    def from_json(cls, source):
        from .manifest import decode_json

        return cls.from_dict(decode_json(source))

    def revise(self, *, parts=None, instances=None):
        parts = self.parts if parts is None else parts
        instances = self.instances if instances is None else instances
        if (parts, instances) == (self.parts, self.instances):
            return self
        return replace(
            self,
            parts=parts,
            instances=instances,
            revision_id=new_id(),
            revision_number=self.revision_number + 1,
        )

    def make_independent(self, instance_id):
        instance = next((i for i in self.instances if i.id == instance_id), None)
        if instance is None:
            raise ValidationError("Instance is missing")
        part = next(p for p in self.parts if p.id == instance.part_id)
        independent = replace(part, id=new_id(), name=part.name + " independent")
        return self.revise(
            parts=(*self.parts, independent),
            instances=tuple(
                replace(i, part_id=independent.id) if i.id == instance_id else i
                for i in self.instances
            ),
        )


@dataclass(frozen=True)
class LocalMass:
    mass_kg: float
    center_m: tuple
    inertia_cg_kg_m2: tuple

    def __post_init__(self):
        number(self.mass_kg, "positive component mass kg", 1e-15, 1e12)
        object.__setattr__(self, "center_m", vector3(self.center_m, "local CG m"))
        if any(abs(v) > 1e6 for v in self.center_m):
            raise ValidationError(
                "Local mass centers exceed the supported numeric range"
            )
        a = self.inertia_cg_kg_m2
        if (
            not isinstance(a, tuple)
            or len(a) != 3
            or any(not isinstance(row, tuple) or len(row) != 3 for row in a)
        ):
            raise ValidationError("Explicit3x3 inertia tensor required")
        for row in a:
            for v in row:
                number(v, "inertia kg*m²", -1e30, 1e30)
        scale = max((abs(v) for row in a for v in row), default=0)
        tol = max(scale * 1e-10, 1e-30)
        if any(abs(a[i][j] - a[j][i]) > tol for i in range(3) for j in range(3)):
            raise ValidationError("Physical inertia tensor must be symmetric")
        # C=.5*tr(I)Id-I is the second-moment matrix. Its PSD implies both
        # nonnegative inertia and the principal-moment triangle inequalities.
        trace = sum(a[i][i] for i in range(3))
        c = tuple(
            tuple((trace / 2 if i == j else 0) - a[i][j] for j in range(3))
            for i in range(3)
        )
        if any(c[i][i] < -tol for i in range(3)) or any(
            c[i][i] * c[j][j] - c[i][j] ** 2 < -tol * max(scale, 1e-30)
            for i, j in itertools.combinations(range(3), 2)
        ):
            raise ValidationError("Inertia fails physical second-moment inequalities")
        determinant = sum(
            c[0][j]
            * (
                c[1][(j + 1) % 3] * c[2][(j + 2) % 3]
                - c[1][(j + 2) % 3] * c[2][(j + 1) % 3]
            )
            for j in range(3)
        )
        if determinant < -tol * max(scale**2, 1e-60):
            raise ValidationError(
                "Inertia second moments must be positive semidefinite"
            )


def _parallel(mass, offset):
    square = sum(v * v for v in offset)
    return tuple(
        tuple(
            mass * ((square if i == j else 0) - offset[i] * offset[j]) for j in range(3)
        )
        for i in range(3)
    )


def combine_mass_properties(components):
    """Each pair is (LocalMass, local-to-aircraft Transform); point fixtures allowed."""
    if not isinstance(components, tuple) or not components or len(components) > 256:
        raise ValidationError("Use1..256 explicit placed mass contributions")
    placed = []
    for local, transform in components:
        if not isinstance(local, LocalMass) or not isinstance(transform, Transform):
            raise ValidationError("Validated local mass and rigid pose required")
        if any(abs(v) > 1e9 for v in transform.translation_mm):
            raise ValidationError(
                "Placed mass translation exceeds supported numeric range"
            )
        center = tuple(
            v / 1000 for v in transform.apply(tuple(v * 1000 for v in local.center_m))
        )
        r = transform.rotation_matrix()
        a = local.inertia_cg_kg_m2
        tensor = tuple(
            tuple(
                sum(r[i][k] * a[k][n] * r[j][n] for k in range(3) for n in range(3))
                for j in range(3)
            )
            for i in range(3)
        )
        placed.append((local.mass_kg, center, tensor))
    total = math.fsum(m for m, _, _ in placed)
    cg = tuple(math.fsum(m * c[j] for m, c, _ in placed) / total for j in range(3))
    terms = [
        (a, _parallel(m, tuple(c[j] - cg[j] for j in range(3)))) for m, c, a in placed
    ]
    tensor = tuple(
        tuple(math.fsum(a[i][j] + p[i][j] for a, p in terms) for j in range(3))
        for i in range(3)
    )
    origin_term = _parallel(total, cg)
    return {
        "total_mass_kg": total,
        "center_of_gravity_m": list(cg),
        "inertia_about_CG_kg_m2": [list(row) for row in tensor],
        "inertia_about_origin_kg_m2": [
            [tensor[i][j] + origin_term[i][j] for j in range(3)] for i in range(3)
        ],
        "frame": "aircraft_frd",
        "inertia_convention": "symmetric tensor; off-diagonal=-integral(x_i*x_j dm)",
    }


def mass_balance(assembly):
    if not isinstance(assembly, AircraftAssembly):
        raise ValidationError("Validated aircraft assembly required")
    parts = {p.id: p for p in assembly.parts}
    missing = []
    contributions = []
    rows = []
    for instance in assembly.instances:
        part = parts[instance.part_id]
        selected = (
            instance.mass_override if instance.mass_override is not None else part.mass
        )
        mass = selected.mass_kg(part.submodel)
        rows.append(
            {
                "instance_id": instance.id,
                "name": instance.name,
                "part_id": part.id,
                "role": instance.role,
                "mass_kg": mass,
                "mass_input": selected.to_dict(),
                "precedence": "explicit_instance_override"
                if instance.mass_override is not None
                else "part_definition",
                "distribution_assumption": "uniform mass within supported solid; "
                "explicit component mass does not establish a measured distribution",
            }
        )
        if mass is None:
            missing.append(
                {
                    "instance_id": instance.id,
                    "name": instance.name,
                    "reason": selected.source,
                }
            )
        else:
            contributions.append(
                (part.submodel.mass_properties(mass), instance.transform)
            )
    result = {
        "status": "UNAVAILABLE"
        if missing or not contributions
        else "COMPLETE_ASSUMPTIONS",
        "known_mass_kg": math.fsum(p.mass_kg for p, _ in contributions),
        "missing": missing,
        "components": rows,
        "physical_validation": "not_validated",
        "note": assembly.note,
    }
    if missing or not contributions:
        result.update(
            total_mass_kg=None,
            center_of_gravity_m=None,
            inertia_about_CG_kg_m2=None,
            inertia_about_origin_kg_m2=None,
            frame="aircraft_frd",
        )
    else:
        result.update(combine_mass_properties(tuple(contributions)))
    return result


def component_bounds_mm(part, transform):
    """Exact enclosing AABB for supported rigidly placed boxes/cylinders."""
    if not isinstance(part, PartDefinition) or not isinstance(transform, Transform):
        raise ValidationError("Validated definition and rigid pose required")
    shape = part.submodel
    if shape.kind == "box":
        points = [
            transform.apply(p)
            for p in itertools.product(*[(0, d) for d in shape.dimensions_mm])
        ]
        return tuple(min(p[j] for p in points) for j in range(3)), tuple(
            max(p[j] for p in points) for j in range(3)
        )
    length, radius = shape.dimensions_mm[:2]
    center = transform.apply((length / 2, 0, 0))
    r = transform.rotation_matrix()
    half = tuple(
        abs(r[j][0]) * length / 2 + radius * math.sqrt(max(0, 1 - r[j][0] ** 2))
        for j in range(3)
    )
    return tuple(center[j] - half[j] for j in range(3)), tuple(
        center[j] + half[j] for j in range(3)
    )
