"""Ideal constant-cp cycle reference algebra, independent of CAD and real engines."""

import hashlib
import json
import math
from dataclasses import asdict, dataclass

from .engine_requirements import EngineFamily, EngineSelection
from .validation import fields, integer, number, stable_id, text

METHOD = "gas_turbine.ideal_brayton_constant_cp/1"
UNITS = {
    "temperature": "K",
    "pressure": "Pa",
    "specific_heat": "J/(kg*K)",
    "specific_energy": "J/kg",
    "ratio": "1",
}
PARAMETERS = (
    "cold_temperature_K",
    "hot_temperature_K",
    "low_pressure_Pa",
    "pressure_ratio",
    "cp_J_kg_K",
    "gamma",
)
ASSUMPTIONS = "fixed_mass_calorically_perfect_reversible_isobaric_heat_cycle"


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _factor(data):
    exponent = (data["gamma"] - 1) / data["gamma"] * math.log(data["pressure_ratio"])
    return exponent, math.exp(exponent)


def _validate(data):
    fields(
        data,
        (
            "schema_version",
            "case_id",
            "selection",
            "method",
            "units",
            "assumptions",
            "source",
            *PARAMETERS,
        ),
        "ideal Brayton input",
    )
    integer(data["schema_version"], "ideal cycle schema", 1, 1)
    stable_id(data["case_id"], "cycle case")
    selection = EngineSelection.from_dict(data["selection"])
    if selection.family != EngineFamily.GAS_TURBINE or selection.intended_use is None:
        raise ValueError("Gas-turbine family and explicit intended use required")
    if (
        data["method"] != METHOD
        or data["units"] != UNITS
        or data["assumptions"] != ASSUMPTIONS
    ):
        raise ValueError("Supported ideal-cycle method, units and assumptions required")
    source = fields(data["source"], ("kind", "reference", "qualification"), "source")
    if source["kind"] not in (
        "constructed_analytic_verification",
        "declared_ideal_case",
    ):
        raise ValueError("Explicit ideal-case provenance required")
    text(source["reference"], "cycle reference")
    text(source["qualification"], "cycle qualification")
    for name in PARAMETERS:
        if number(data[name], name) <= 0:
            raise ValueError(f"{name} must be positive")
    if data["gamma"] <= 1 or data["pressure_ratio"] <= 1:
        raise ValueError("Require gamma>1 and pressure ratio>1")
    _, factor = _factor(data)
    compressed = number(data["cold_temperature_K"] * factor, "compressed temperature")
    number(data["low_pressure_Pa"] * data["pressure_ratio"], "high pressure")
    if data["hot_temperature_K"] <= compressed:
        raise ValueError("Positive heat input required: hot state exceeds compression")


@dataclass(frozen=True)
class IdealBraytonInputs:
    """Immutable strict JSON boundary; all named quantities carry explicit SI units."""

    _json: str

    def __post_init__(self):
        data = json.loads(self._json)
        _validate(data)
        if canonical(data) != self._json:
            raise ValueError("Use IdealBraytonInputs.from_dict for canonical capture")

    @classmethod
    def from_dict(cls, data):
        return cls(canonical(data))

    def to_dict(self):
        return json.loads(self._json)

    @property
    def sha256(self):
        return hashlib.sha256(self._json.encode()).hexdigest()


@dataclass(frozen=True)
class CycleState:
    station: int
    pressure_Pa: float
    temperature_K: float

    def __post_init__(self):
        integer(self.station, "abstract cycle state", 1, 4)
        for name in ("pressure_Pa", "temperature_K"):
            if number(getattr(self, name), name) <= 0:
                raise ValueError("Positive absolute cycle states required")


@dataclass(frozen=True)
class IdealBraytonResult:
    input_sha256: str
    states: tuple[CycleState, ...]
    compressor_work_input_J_kg: float
    turbine_work_output_J_kg: float
    net_work_output_J_kg: float
    heat_added_J_kg: float
    heat_rejected_J_kg: float
    thermal_efficiency: float

    def __post_init__(self):
        if (
            not isinstance(self.input_sha256, str)
            or len(self.input_sha256) != 64
            or any(c not in "0123456789abcdef" for c in self.input_sha256)
        ):
            raise ValueError("Canonical input digest required")
        if (
            not isinstance(self.states, tuple)
            or any(not isinstance(s, CycleState) for s in self.states)
            or tuple(s.station for s in self.states) != (1, 2, 3, 4)
        ):
            raise ValueError("Four ordered typed abstract cycle states required")
        a, b, c, d = self.states
        if not (
            a.pressure_Pa < b.pressure_Pa
            and a.temperature_K < b.temperature_K < c.temperature_K
            and a.temperature_K < d.temperature_K < c.temperature_K
        ):
            raise ValueError("Positive compression, heating and expansion required")
        for first, second in (
            (a.pressure_Pa, d.pressure_Pa),
            (b.pressure_Pa, c.pressure_Pa),
            (b.temperature_K / a.temperature_K, c.temperature_K / d.temperature_K),
        ):
            if not math.isclose(first, second, rel_tol=1e-10, abs_tol=1e-6):
                raise ValueError("Isobaric/isentropic state consistency failed")
        for name in self.energy_names:
            if number(getattr(self, name), name) <= 0:
                raise ValueError("Positive heat and work required")
        if not 0 < number(self.thermal_efficiency, "thermal efficiency") < 1:
            raise ValueError("Ideal-cycle efficiency must be strictly between0 and1")
        for actual in (
            self.turbine_work_output_J_kg - self.compressor_work_input_J_kg,
            self.heat_added_J_kg - self.heat_rejected_J_kg,
            self.thermal_efficiency * self.heat_added_J_kg,
        ):
            if not math.isclose(
                self.net_work_output_J_kg, actual, rel_tol=1e-10, abs_tol=1e-6
            ):
                raise ValueError("Ideal-cycle heat/work/efficiency consistency failed")

    @property
    def energy_names(self):
        return (
            "compressor_work_input_J_kg",
            "turbine_work_output_J_kg",
            "net_work_output_J_kg",
            "heat_added_J_kg",
            "heat_rejected_J_kg",
        )

    def to_dict(self):
        data = asdict(self)
        data["states"] = [asdict(s) for s in self.states]
        return {
            "schema_version": 1,
            "method": METHOD,
            "kind": "ideal_cycle_mathematical_prediction",
            "units": dict(UNITS),
            **data,
            "physical_validation": "not_validated",
            "operating_limits_established": False,
            "limitations": [
                "Calorically perfect ideal power cycle; no real-engine qualification.",
                "Abstract states; no aircraft station/static-to-total mapping.",
                "No component maps, combustion, losses, cooling, nozzle or thrust.",
                "No material ratings, life, rotor dynamics or hardware limits.",
            ],
        }


def evaluate_ideal_brayton(inputs: IdealBraytonInputs) -> IdealBraytonResult:
    if not isinstance(inputs, IdealBraytonInputs):
        raise TypeError("Validated immutable IdealBraytonInputs required")
    d = inputs.to_dict()
    cold, hot, cp = (
        d[k] for k in ("cold_temperature_K", "hot_temperature_K", "cp_J_kg_K")
    )
    exponent, factor = _factor(d)
    p = d["low_pressure_Pa"]
    compressed, exhausted = cold * factor, hot / factor
    # expm1 preserves small positive pressure-ratio increments; no guessed losses.
    delta = math.expm1(exponent)
    result = IdealBraytonResult(
        inputs.sha256,
        (
            CycleState(1, p, cold),
            CycleState(2, p * d["pressure_ratio"], compressed),
            CycleState(3, p * d["pressure_ratio"], hot),
            CycleState(4, p, exhausted),
        ),
        cp * cold * delta,
        cp * hot * -math.expm1(-exponent),
        cp * delta * (exhausted - cold),
        cp * (hot - compressed),
        cp * (exhausted - cold),
        -math.expm1(-exponent),
    )
    canonical(result.to_dict())  # Refuse all nonfinite derived values too.
    return result
