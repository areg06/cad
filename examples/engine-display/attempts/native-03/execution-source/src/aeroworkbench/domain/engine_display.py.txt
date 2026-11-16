"""Illustrative static display geometry; engine family and operating data absent."""

import math
from dataclasses import asdict, dataclass, replace
from uuid import UUID, uuid5

from .assembly import (
    AircraftAssembly,
    ComponentInstance,
    MassInput,
    PartDefinition,
    PrimitiveSubmodel,
)
from .frames import Transform
from .validation import fields, integer, new_id, number

NOTICE = (
    "DISPLAY PROTOTYPE: illustrative dimensions, non-operating separate parts; "
    "engine family UNRESOLVED; no RPM, thermal/pressure ratings, allowables "
    "or fatigue data"
)


@dataclass(frozen=True)
class EngineDisplayParameters:
    casing_radius_mm: float = 32
    casing_wall_mm: float = 2
    casing_length_mm: float = 40
    shaft_radius_mm: float = 3
    shaft_length_mm: float = 70
    hub_radius_mm: float = 8
    hub_bore_mm: float = 3.5
    rotor_length_mm: float = 4
    vane_inner_radius_mm: float = 9
    vane_radial_length_mm: float = 17
    vane_width_mm: float = 3
    vane_count: int = 8
    rotor_x_mm: float = 18

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            if name != "vane_count":
                object.__setattr__(
                    self, name, number(getattr(self, name), name, 0.1, 200)
                )
        integer(self.vane_count, "display vane count", 3, 16)
        if self.casing_wall_mm < 0.8 or self.casing_wall_mm > self.casing_radius_mm / 4:
            raise ValueError("Display casing wall must be .8mm..one quarter radius")
        if self.hub_bore_mm - self.shaft_radius_mm < 0.25:
            raise ValueError("Display shaft/hub radial gap must be at least .25mm")
        if self.hub_radius_mm - self.hub_bore_mm < 0.8:
            raise ValueError("Display hub wall must be at least .8mm")
        if self.vane_inner_radius_mm - self.hub_radius_mm < 0.5:
            raise ValueError("Separate display vanes need .5mm hub radial gap")
        tip = math.hypot(
            self.vane_inner_radius_mm + self.vane_radial_length_mm,
            self.vane_width_mm / 2,
        )
        if self.casing_radius_mm - self.casing_wall_mm - tip < 0.5:
            raise ValueError("Display vane tips need .5mm casing clearance")
        if (
            2 * math.atan2(self.vane_width_mm / 2, self.vane_inner_radius_mm)
            >= 2 * math.pi / self.vane_count
        ):
            raise ValueError("Display vane sectors overlap")
        if (
            not 0.5
            <= self.rotor_x_mm
            <= self.casing_length_mm - self.rotor_length_mm - 0.5
        ):
            raise ValueError("Display rotor must clear both casing ends by .5mm")
        if self.shaft_length_mm < self.casing_length_mm + 4:
            raise ValueError("Display shaft must extend at least2mm beyond each end")

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(
            **fields(data, cls.__dataclass_fields__, "engine display dimensions")
        )


def _id(assembly_id, name):
    return str(uuid5(UUID(assembly_id), "static-display:" + name))


def display_assembly(parameters=None, previous=None):
    """Stable definition/ordinal IDs; a removed ordinal retains its logical identity."""
    p = parameters or EngineDisplayParameters()
    if not isinstance(p, EngineDisplayParameters):
        raise TypeError("Validated display dimensions required")
    identifier = previous.id if previous else new_id()
    shapes = {
        "casing": PrimitiveSubmodel(
            "sleeve",
            (
                p.casing_length_mm,
                p.casing_radius_mm,
                p.casing_radius_mm - p.casing_wall_mm,
            ),
        ),
        "shaft": PrimitiveSubmodel("cylinder", (p.shaft_length_mm, p.shaft_radius_mm)),
        "hub": PrimitiveSubmodel(
            "sleeve", (p.rotor_length_mm, p.hub_radius_mm, p.hub_bore_mm)
        ),
        "vane": PrimitiveSubmodel(
            "box", (p.rotor_length_mm, p.vane_radial_length_mm, p.vane_width_mm)
        ),
    }
    old_parts = {x.id: x for x in previous.parts} if previous else {}
    parts = tuple(
        PartDefinition(
            _id(identifier, "part:" + name),
            "STATIC DISPLAY " + name,
            shape,
            old_parts[_id(identifier, "part:" + name)].mass
            if _id(identifier, "part:" + name) in old_parts
            else MassInput(source="Display prototype mass/density not supplied"),
        )
        for name, shape in shapes.items()
    )
    refs = dict(zip(shapes, (part.id for part in parts)))
    instances = []
    for name, x in (
        ("casing", 0),
        ("shaft", (p.casing_length_mm - p.shaft_length_mm) / 2),
        ("hub", p.rotor_x_mm),
    ):
        instances.append(
            ComponentInstance(
                _id(identifier, "instance:" + name),
                "STATIC DISPLAY " + name,
                refs[name],
                "propulsion",
                Transform((x, 0, 0)),
            )
        )
    for n in range(p.vane_count):
        theta = 2 * math.pi * n / p.vane_count
        y = p.vane_inner_radius_mm * math.cos(theta) + p.vane_width_mm / 2 * math.sin(
            theta
        )
        z = p.vane_inner_radius_mm * math.sin(theta) - p.vane_width_mm / 2 * math.cos(
            theta
        )
        instances.append(
            ComponentInstance(
                _id(identifier, f"vane:{n}"),
                f"STATIC DISPLAY vane {n + 1:02d}",
                refs["vane"],
                "propulsion",
                Transform((p.rotor_x_mm, y, z), roll_deg=360 * n / p.vane_count),
            )
        )
    if previous:
        overrides = {i.id: i.mass_override for i in previous.instances}
        instances = [replace(i, mass_override=overrides.get(i.id)) for i in instances]
    return AircraftAssembly(
        id=identifier,
        name="ILLUSTRATIVE non-operating engine display",
        revision_id=new_id(),
        revision_number=previous.revision_number + 1 if previous else 0,
        parts=parts,
        instances=tuple(instances),
        note=NOTICE,
    )


def verify_display_pattern(assembly, parameters):
    """Never silently overwrite independent common-command geometry/pose edits."""
    candidate = display_assembly(parameters, assembly)
    if candidate.parts != assembly.parts or candidate.instances != assembly.instances:
        raise ValueError(
            "Display geometry or poses were edited independently; preserve this "
            "assembly and create a new parameterized display"
        )
    return True
