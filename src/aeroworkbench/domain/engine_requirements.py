"""Engine selection boundary only; no engine model, solver or numerical output."""

from dataclasses import dataclass
from enum import Enum

from .validation import fields, integer, text


class EngineFamily(str, Enum):
    ELECTRIC = "electric_propulsion"
    PISTON = "piston_engine"
    GAS_TURBINE = "gas_turbine"


class EngineDiscipline(str, Enum):
    SYSTEM_PERFORMANCE = "system_performance"
    COMPONENT_FLOW = "component_flow"
    THERMAL_LOADING = "thermal_loading"
    STRUCTURAL_LIFE = "structural_life"
    ROTOR_DYNAMICS = "rotor_dynamics"


@dataclass(frozen=True)
class EngineSelection:
    """Explicit user choices, including partial/unresolved choices without defaults."""

    family: EngineFamily | None
    intended_use: str | None
    selection_reference: str | None

    def __post_init__(self):
        if self.family is not None and not isinstance(self.family, EngineFamily):
            raise ValueError("Explicit supported EngineFamily or None required")
        if self.intended_use is not None:
            text(self.intended_use, "user's intended use")
        if self.selection_reference is not None:
            text(self.selection_reference, "user selection evidence")
        if (self.family is not None or self.intended_use is not None) and (
            self.selection_reference is None
        ):
            raise ValueError("A provided choice requires its user selection evidence")

    @classmethod
    def from_dict(cls, data):
        fields(
            data,
            ("schema_version", "family", "intended_use", "selection_reference"),
            "engine selection",
        )
        integer(data["schema_version"], "engine selection schema", 1, 1)
        family = data["family"]
        if family is not None:
            if not isinstance(family, str):
                raise ValueError("Engine family must be an explicit supported string")
            family = EngineFamily(family)
        return cls(family, data["intended_use"], data["selection_reference"])

    def to_dict(self):
        return {
            "schema_version": 1,
            "family": self.family.value if self.family is not None else None,
            "intended_use": self.intended_use,
            "selection_reference": self.selection_reference,
        }


@dataclass(frozen=True)
class EngineSelectionReport:
    """Requirements evidence, never an analysis result or permission to launch."""

    selection: EngineSelection

    def __post_init__(self):
        if not isinstance(self.selection, EngineSelection):
            raise TypeError("Validated EngineSelection required")

    @property
    def missing_selection(self) -> tuple[str, ...]:
        return tuple(
            name
            for name in ("family", "intended_use")
            if getattr(self.selection, name) is None
        )

    def to_dict(self):
        missing = self.missing_selection
        labels = {"family": "engine family", "intended_use": "intended use"}
        return {
            "schema_version": 1,
            "kind": "engine_selection_requirements_only",
            "selection": self.selection.to_dict(),
            "selection_status": "INCOMPLETE" if missing else "SELECTED",
            "missing_selection": list(missing),
            "advanced_physics_status": "BLOCKED",
            "reason": "Required user selection missing: "
            + ", ".join(labels[name] for name in missing)
            if missing
            else "First analysis, primary reference, data and validation gate required",
            "first_analysis": None,
            "numerical_prediction": None,
            "physical_validation": "not_validated",
        }
