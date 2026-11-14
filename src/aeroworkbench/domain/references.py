"""Semantic chord datums; no persistent face or edge indices."""

from dataclasses import asdict, dataclass, field

from .model import WingComponent
from .validation import ValidationError, fields, new_id, number, stable_id, text
from .wing import station_point, wing_stations


class UnresolvedReference(ValidationError):
    pass


@dataclass(frozen=True)
class WingDatum:
    component_id: str
    station: str
    chord_fraction: float = 0.25
    id: str = field(default_factory=new_id)

    def __post_init__(self):
        stable_id(self.id, "reference id")
        stable_id(self.component_id, "referenced wing id")
        text(self.station, "semantic station")
        object.__setattr__(
            self, "chord_fraction", number(self.chord_fraction, "chord fraction", 0, 1)
        )

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**fields(data, cls.__dataclass_fields__, "wing datum"))


def resolve_wing_datum(component, reference):
    if not isinstance(reference, WingDatum) or not isinstance(component, WingComponent):
        raise UnresolvedReference("A validated semantic wing datum is required")
    if component.id != reference.component_id:
        raise UnresolvedReference("Referenced wing identity no longer matches")
    candidates = [
        station
        for side in ("left", "right")
        for station in wing_stations(component.parameters, side)
        if station.name == reference.station
    ]
    if len(candidates) != 1:
        raise UnresolvedReference(
            "Unresolved or ambiguous wing station; numeric face/edge indices "
            "are not durable references"
        )
    return station_point(component, candidates[0], reference.chord_fraction, 0)
