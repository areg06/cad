"""Independent modal and steady-conduction references, with explicit SI inputs."""

import math
from dataclasses import dataclass

from .structures import IsotropicMaterial, RectangularBeam
from .validation import fields, number, text

BETA1 = 1.875104068711961  # First positive cos(beta)*cosh(beta) = -1 root.


def first_bending_frequency(beam, material):
    """Euler-Bernoulli, uniform slender cantilever, no attached mass/prestress.

    This is the weaker bending direction; a square section has a degenerate
    pair. The eigenvector sign and normalization do not define an amplitude.
    """
    if not isinstance(beam, RectangularBeam) or not isinstance(
        material, IsotropicMaterial
    ):
        raise ValueError("Typed geometry and sourced stiffness/density required")
    inertia = min(beam.second_moment_y_m4, beam.height_m * beam.width_m**3 / 12)
    omega = (
        BETA1**2
        / beam.length_m**2
        * math.sqrt(
            material.youngs_modulus_Pa
            * inertia
            / (material.density_kg_m3 * beam.area_m2)
        )
    )
    return {
        "beta1": BETA1,
        "eigenvalue_s_minus2": omega**2,
        "angular_frequency_rad_s": omega,
        "frequency_Hz": omega / (2 * math.pi),
        "assumptions": "homogeneous slender Euler-Bernoulli cantilever; "
        "small linear vibration; no shear/rotary inertia, attached mass or prestress",
    }


@dataclass(frozen=True)
class ThermalMaterial:
    """Conductivity is independent of mechanical stiffness and appearance."""

    name: str
    conductivity_W_m_K: float
    source: str

    def __post_init__(self):
        text(self.name, "thermal material name")
        number(self.conductivity_W_m_K, "conductivity W/(m*K)", 1e-12, 1e8)
        text(self.source, "thermal conductivity provenance")

    def to_dict(self):
        return {
            "name": self.name,
            "conductivity": {
                "value": self.conductivity_W_m_K,
                "unit": "W/(m*K)",
                "source": self.source,
            },
            "temperature_dependence": "NOT_SUPPLIED",
        }

    @classmethod
    def from_dict(cls, raw):
        fields(raw, ("name", "conductivity", "temperature_dependence"), "thermal")
        p = fields(raw["conductivity"], ("value", "unit", "source"), "conductivity")
        if p["unit"] != "W/(m*K)" or raw["temperature_dependence"] != "NOT_SUPPLIED":
            raise ValueError("Explicit constant SI conductivity/provenance required")
        return cls(raw["name"], p["value"], p["source"])


def steady_conduction(rod, material, cold_K, hot_K):
    """Constant-k rectangular rod, prescribed end T, insulated sides, no source."""
    if not isinstance(rod, RectangularBeam) or not isinstance(
        material, ThermalMaterial
    ):
        raise ValueError("Typed rod and independently sourced conductivity required")
    number(cold_K, "left absolute temperature K", 0, 1e6)
    number(hot_K, "right absolute temperature K", 0, 1e6)
    if hot_K <= cold_K:
        raise ValueError("This benchmark requires distinct increasing end temperatures")
    gradient = (hot_K - cold_K) / rod.length_m
    flux = -material.conductivity_W_m_K * gradient
    return {
        "left_temperature_K": cold_K,
        "right_temperature_K": hot_K,
        "gradient_K_m": gradient,
        "heat_flux_x_W_m2": flux,
        "left_external_heat_W": flux * rod.area_m2,
        "right_external_heat_W": -flux * rod.area_m2,
        "assumptions": "constant isotropic conductivity; steady state; "
        "insulated lateral faces; prescribed uniform end temperatures; no sources",
    }
