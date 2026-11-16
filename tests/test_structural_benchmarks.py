"""Independent analytical/unit-boundary checks; no native solver is launched."""

import copy
import math
import unittest

from aeroworkbench.domain.structural_benchmarks import (
    BETA1,
    ThermalMaterial,
    first_bending_frequency,
    steady_conduction,
)
from aeroworkbench.domain.structures import IsotropicMaterial, RectangularBeam


class ReferenceTests(unittest.TestCase):
    def test_modal_root_units_scaling_and_density_requirement(self):
        b = RectangularBeam(1, 0.02, 0.01)
        m = IsotropicMaterial("verification", 200e9, 0.3, 7850, "chosen SI inputs")
        r = first_bending_frequency(b, m)
        self.assertAlmostEqual(math.cos(BETA1) * math.cosh(BETA1), -1, places=13)
        self.assertAlmostEqual(r["frequency_Hz"], 8.153807054677, places=10)
        self.assertAlmostEqual(
            r["angular_frequency_rad_s"], 2 * math.pi * r["frequency_Hz"]
        )
        self.assertAlmostEqual(
            r["eigenvalue_s_minus2"], r["angular_frequency_rad_s"] ** 2
        )
        longer = first_bending_frequency(RectangularBeam(2, 0.02, 0.01), m)
        self.assertAlmostEqual(longer["frequency_Hz"] * 4, r["frequency_Hz"])
        for density in (None, 0, -1, True, float("nan")):
            with self.assertRaises(ValueError):
                IsotropicMaterial("bad", 200e9, 0.3, density, "explicit")

    def test_thermal_known_gradient_flux_and_reaction_signs(self):
        m = ThermalMaterial("chosen_constant", 10, "mathematical constant SI input")
        self.assertEqual(ThermalMaterial.from_dict(m.to_dict()), m)
        r = steady_conduction(RectangularBeam(0.1, 0.01, 0.01), m, 300, 400)
        self.assertEqual(r["gradient_K_m"], 1000)
        self.assertEqual(r["heat_flux_x_W_m2"], -10000)
        self.assertEqual(r["left_external_heat_W"], -1)
        self.assertEqual(r["right_external_heat_W"], 1)
        self.assertEqual(r["left_external_heat_W"] + r["right_external_heat_W"], 0)

    def test_thermal_has_no_stiffness_appearance_or_unsourced_temperature_curve(self):
        m = ThermalMaterial("chosen", 10, "verification input")
        for key, value in (
            ("elastic_modulus", 1),
            ("appearance", "red"),
            ("temperature_dependence", [1, 2]),
        ):
            raw = copy.deepcopy(m.to_dict())
            raw[key] = value
            with self.assertRaises(ValueError):
                ThermalMaterial.from_dict(raw)
        for conductivity in (0, -1, None, True, float("inf")):
            with self.assertRaises(ValueError):
                ThermalMaterial("bad", conductivity, "source")
        for temperatures in ((300, 300), (400, 300), (-1, 300)):
            with self.assertRaises(ValueError):
                steady_conduction(RectangularBeam(0.1, 0.01, 0.01), m, *temperatures)


if __name__ == "__main__":
    unittest.main()
