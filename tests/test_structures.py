"""Independent beam mechanics and boundary checks; no FE or CAD engine is run."""

import copy
import unittest
from dataclasses import replace

from aeroworkbench.domain.structures import (
    IsotropicMaterial,
    RectangularBeam,
    bending_stress_xx_Pa,
    euler_bernoulli,
    resultants,
    rigid_body_rank,
)


class BeamMechanicsTests(unittest.TestCase):
    def setUp(self):
        self.beam = RectangularBeam(1, 0.02, 0.02)
        self.material = IsotropicMaterial(
            "SYNTHETIC mathematical verification material",
            200e9,
            0.3,
            7850,
            "SYNTHETIC test definition; no alloy or strength allowable",
        )

    def test_SI_solution_matches_independent_mm_N_hand_calculation(self):
        # mm/N units: I=20*20^3/12; E=200000N/mm2; PL^3/(3EI)=0.125mm.
        solution = euler_bernoulli(self.beam, self.material, -1)
        self.assertAlmostEqual(
            solution["second_moment_y_m4"] / (1 / 75_000_000), 1, places=12
        )
        self.assertAlmostEqual(solution["tip_displacement_z_m"], -0.000125, delta=1e-15)
        self.assertAlmostEqual(solution["tip_slope_dz_dx_rad"], -0.0001875)
        self.assertAlmostEqual(solution["tip_rotation_y_rad"], 0.0001875)
        self.assertEqual(solution["support_force_N"], [0, 0, 1])
        self.assertEqual(solution["support_moment_N_m"], [0, -1, 0])
        self.assertEqual(solution["physical_validation"], "not_validated")
        self.assertAlmostEqual(
            bending_stress_xx_Pa(self.beam, self.material, -1, 0.5, 0.005),
            187500,
        )
        self.assertAlmostEqual(
            bending_stress_xx_Pa(self.beam, self.material, -1, 0.5, -0.005),
            -187500,
        )

    def test_static_density_independence_and_reversed_load_sign(self):
        a = euler_bernoulli(self.beam, self.material, -1)
        b = euler_bernoulli(self.beam, replace(self.material, density_kg_m3=1), 1)
        self.assertEqual(a["tip_displacement_z_m"], -b["tip_displacement_z_m"])
        self.assertEqual(a["support_moment_N_m"][1], -b["support_moment_N_m"][1])

    def test_invalid_geometry_material_units_or_strength_allowable_refused(self):
        for beam in ((0, 1, 1), (1, -0.1, 0.1), (True, 0.02, 0.02)):
            with self.subTest(beam=beam), self.assertRaises(ValueError):
                RectangularBeam(*beam)
        for change in (
            {"youngs_modulus_Pa": 0},
            {"poisson_ratio": 0.5},
            {"poisson_ratio": -1},
            {"density_kg_m3": -1},
            {"source": ""},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(self.material, **change)
        raw = self.material.to_dict()
        self.assertEqual(IsotropicMaterial.from_dict(raw), self.material)
        for mutation in ("unit", "missing_material", "allowable"):
            wrong = copy.deepcopy(raw)
            if mutation == "unit":
                wrong["properties"]["youngs_modulus"]["unit"] = "MPa"
            elif mutation == "missing_material":
                del wrong["properties"]["youngs_modulus"]
            else:
                wrong["allowable_strength"] = 250e6
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                IsotropicMaterial.from_dict(wrong)
        with self.assertRaisesRegex(ValueError, "slender"):
            euler_bernoulli(RectangularBeam(0.1, 0.02, 0.02), self.material, -1)

    def test_force_balance_alone_does_not_hide_missing_support_moment(self):
        # A force couple of +/-50N across20mm provides the -1Nm support moment.
        reactions = [
            ((0, 0, 0), (0, 0, 1)),
            ((0, 0, 0.01), (-50, 0, 0)),
            ((0, 0, -0.01), (50, 0, 0)),
        ]
        loads = [((1, 0, 0), (0, 0, -1))]
        complete = resultants(reactions + loads)
        self.assertEqual(complete["force_N"], [0, 0, 0])
        self.assertEqual(complete["moment_N_m"], [0, 0, 0])
        missing_couple = resultants(reactions[:1] + loads)
        self.assertEqual(missing_couple["force_N"], [0, 0, 0])
        self.assertEqual(missing_couple["moment_N_m"], [0, 1, 0])

    def test_full_face_removes_rigid_modes_but_single_node_or_axial_only_does_not(self):
        points = [(0, -0.01, -0.01), (0, 0.01, -0.01), (0, 0, 0.01)]
        full = [(point, dof) for point in points for dof in (1, 2, 3)]
        self.assertEqual(rigid_body_rank(full, reference_length_m=1), 6)
        self.assertEqual(rigid_body_rank(full[:3], reference_length_m=1), 3)
        axial = [(point, 1) for point in points]
        self.assertEqual(rigid_body_rank(axial, reference_length_m=1), 3)
        with self.assertRaises(ValueError):
            rigid_body_rank([((0, 0, 0), 4)], reference_length_m=1)


if __name__ == "__main__":
    unittest.main()
