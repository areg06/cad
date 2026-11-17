"""Independent geometry arithmetic for the original reference construction."""

import math
import unittest

from cfm56_layout import Parameters, blade_rows, revolved_volume, sections


class LayoutTests(unittest.TestCase):
    def test_known_annulus_and_partial_frustum_volumes(self):
        self.assertAlmostEqual(
            revolved_volume(((10, 2), (20, 2), (20, 4), (10, 4))), 120 * math.pi
        )
        # Conical annulus: outer radii4->6, inner2->3, length10.
        expected = math.pi * 10 / 3 * ((16 + 24 + 36) - (4 + 6 + 9))
        self.assertAlmostEqual(
            revolved_volume(((10, 2), (20, 3), (20, 6), (10, 4)), 270), expected * 0.75
        )

    def test_stage_counts_and_reference_fan_count(self):
        names = [s.name for s in sections()]
        self.assertEqual(
            [
                sum(n.startswith(prefix) for n in names)
                for prefix in ("LPC", "HPC", "HPT", "LPT")
            ],
            [3, 9, 1, 4],
        )
        fan = blade_rows()[0]
        self.assertEqual(fan.count, 24)
        self.assertTrue(fan.actual_blade_count)
        self.assertTrue(all(not row.actual_blade_count for row in blade_rows()[1:]))

    def test_schematic_sections_fit_declared_axial_envelope_and_positive_volumes(self):
        p = Parameters()
        for section in sections():
            points = section.coordinates(p)
            self.assertTrue(all(0 < x < p.length_mm and r > 0 for x, r in points))
            self.assertGreater(revolved_volume(points), 0)

    def test_invalid_nonfinite_units_and_edit_ranges_refuse(self):
        for kw in (
            {"length_mm": True},
            {"fan_diameter_mm": float("nan")},
            {"shell_sweep_deg": 90},
            {"length_mm": 100},
        ):
            with self.assertRaises(ValueError):
                Parameters(**kw)


if __name__ == "__main__":
    unittest.main()
