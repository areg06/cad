"""Small explicit recipe catalog. Lengths are mm in local CAD FLU axes."""

import math
from dataclasses import asdict, dataclass, field

from .cfm56 import CFM56Recipe
from .validation import ValidationError, array, fields, new_id, number, stable_id, text


@dataclass(frozen=True)
class PlateRecipe:
    length_mm: float = 120
    width_mm: float = 80
    thickness_mm: float = 6
    hole_diameter_mm: float = 6
    edge_inset_mm: float = 15
    corner_radius_mm: float = 4

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            object.__setattr__(
                self, name, number(getattr(self, name), name, 0.1, 10000)
            )
        short = min(self.length_mm, self.width_mm)
        if self.corner_radius_mm > short / 4:
            raise ValidationError("Corner fillet radius exceeds the supported range")
        if not self.corner_radius_mm + self.hole_diameter_mm / 2 < self.edge_inset_mm:
            raise ValidationError("Holes must clear the rounded corners")
        if 2 * self.edge_inset_mm + self.hole_diameter_mm >= short:
            raise ValidationError("The four-hole pattern overlaps or exceeds the plate")

    @property
    def net_volume_mm3(self):
        area = self.length_mm * self.width_mm
        area -= math.pi * self.hole_diameter_mm**2
        area -= (4 - math.pi) * self.corner_radius_mm**2
        return area * self.thickness_mm


@dataclass(frozen=True)
class CircularStation:
    x_mm: float
    radius_mm: float

    def __post_init__(self):
        object.__setattr__(
            self, "x_mm", number(self.x_mm, "station X mm", -10000, 10000)
        )
        object.__setattr__(
            self, "radius_mm", number(self.radius_mm, "station radius mm", 1, 1000)
        )


@dataclass(frozen=True)
class FuselageRecipe:
    stations: tuple[CircularStation, ...] = field(
        default_factory=lambda: (
            CircularStation(0, 60),
            CircularStation(200, 80),
            CircularStation(400, 60),
        )
    )
    radial_wall_mm: float = 2

    def __post_init__(self):
        if (
            not isinstance(self.stations, tuple)
            or not 2 <= len(self.stations) <= 8
            or any(not isinstance(s, CircularStation) for s in self.stations)
        ):
            raise ValidationError("Use 2–8 explicit circular stations")
        object.__setattr__(
            self,
            "radial_wall_mm",
            number(self.radial_wall_mm, "radial wall mm", 0.1, 100),
        )
        if self.radial_wall_mm > min(s.radius_mm for s in self.stations) / 4:
            raise ValidationError("Wall exceeds one quarter of the smallest radius")
        for left, right in zip(self.stations, self.stations[1:]):
            dx = right.x_mm - left.x_mm
            if dx < 1 or abs(right.radius_mm - left.radius_mm) / dx > 0.5:
                raise ValidationError(
                    "Station X must increase by >=1 mm with radial slope <=0.5"
                )

    @property
    def minimum_normal_wall_mm(self):
        return min(
            self.radial_wall_mm
            / math.sqrt(1 + ((b.radius_mm - a.radius_mm) / (b.x_mm - a.x_mm)) ** 2)
            for a, b in zip(self.stations, self.stations[1:])
        )


@dataclass(frozen=True)
class SleeveRecipe:
    outer_radius_mm: float = 20
    inner_radius_mm: float = 15
    length_mm: float = 60

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            object.__setattr__(self, name, number(getattr(self, name), name, 0.1, 1000))
        if self.outer_radius_mm - self.inner_radius_mm < 0.1:
            raise ValidationError("Sleeve must have positive wall thickness >=0.1 mm")


RECIPES = {
    "plate": PlateRecipe,
    "fuselage": FuselageRecipe,
    "sleeve": SleeveRecipe,
    "cfm56_5b": CFM56Recipe,
}


@dataclass(frozen=True)
class RecipeComponent:
    id: str = field(default_factory=new_id)
    name: str = "Mechanical part"
    recipe: PlateRecipe | FuselageRecipe | SleeveRecipe | CFM56Recipe = field(
        default_factory=PlateRecipe
    )

    def __post_init__(self):
        stable_id(self.id)
        text(self.name, "recipe component name")
        if type(self.recipe) not in RECIPES.values():
            raise ValidationError("Unsupported mechanical recipe")

    @property
    def recipe_type(self):
        return next(name for name, cls in RECIPES.items() if type(self.recipe) is cls)

    def to_dict(self):
        values = asdict(self.recipe)
        if isinstance(self.recipe, FuselageRecipe):
            values["stations"] = list(values["stations"])
        return {
            "kind": "recipe",
            "id": self.id,
            "name": self.name,
            "recipe_type": self.recipe_type,
            "parameters": values,
        }

    @classmethod
    def from_dict(cls, data):
        data = fields(
            data,
            ("kind", "id", "name", "recipe_type", "parameters"),
            "recipe component",
        )
        if (
            data["kind"] != "recipe"
            or not isinstance(data["recipe_type"], str)
            or data["recipe_type"] not in RECIPES
        ):
            raise ValidationError("Unsupported mechanical recipe kind")
        kind = RECIPES[data["recipe_type"]]
        values = fields(
            data["parameters"], kind.__dataclass_fields__, "recipe parameters"
        ).copy()
        if kind is FuselageRecipe:
            values["stations"] = tuple(
                CircularStation(
                    **fields(
                        s, CircularStation.__dataclass_fields__, "circular station"
                    )
                )
                for s in array(values["stations"], "stations")
            )
        return cls(data["id"], data["name"], kind(**values))
