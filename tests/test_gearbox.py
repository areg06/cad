"""Analytic design checks, not a native solid or physical acceptance test."""

import math
import unittest

from aeroworkbench.domain.gearbox import GEARS, angles, validate_layout


class GearboxInputs(unittest.TestCase):
    def test_supplied_dimensions_and_layout(self):
        result = validate_layout()
        self.assertEqual(result["center_distances_mm"], [200, 200])
        self.assertEqual(result["shaft_end_gap_mm"], 5)
        for gear, dims in zip(
            GEARS,
            (
                (76.683938, 80.683938, 71.683938),
                (323.316062, 327.316062, 318.316062),
                (82.5, 87.5, 76.25),
                (317.5, 322.5, 311.25),
            ),
        ):
            for actual, expected in zip((gear.pitch, gear.outside, gear.root), dims):
                self.assertAlmostEqual(actual, expected, places=6)

    def test_tooth_to_space_phase_at_several_depths_and_angles(self):
        # Tooth-centre phase is zero mod 2pi; space-centre phase is pi.
        # At the line of centres, weighted phases must sum to pi mod 2pi.
        for input_angle in (0, 13.7, 360, 10000):
            rotation = angles(input_angle)
            for start, directions in ((0, (180, 0)), (2, (0, 180))):
                for offset_z in (-20, 0, 20):
                    total = 0
                    for gear, direction in zip(GEARS[start : start + 2], directions):
                        phi = (
                            gear.phase
                            + rotation[gear.shaft - 1]
                            + gear.twist * offset_z / gear.width
                        )
                        total += gear.teeth * math.radians(direction - phi)
                    self.assertAlmostEqual(math.cos(total), -1, places=10)

    def test_signed_ratios(self):
        one, two, three = angles(7950)
        self.assertAlmostEqual(two / one, -37 / 156)
        self.assertAlmostEqual(three / two, -33 / 127)
        self.assertAlmostEqual(one / three, 16.226044226044227)
        self.assertGreater(one * three, 0)


if __name__ == "__main__":
    unittest.main()
