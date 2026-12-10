"""Independent nominal-fit/layout checks; physical print/rotation is separate."""

import math
import unittest

from aeroworkbench.domain.engine_printing import (
    EnginePrintSpec,
    airfoil_chains,
    blade_sections,
    root_polygon,
    rotor_rows,
    rotor_spigot_limits,
)


class EnginePrintingTests(unittest.TestCase):
    def test_integral_sleeves_extend_through_both_retainer_bores(self):
        spec = EnginePrintSpec()
        for row in rotor_rows(spec):
            lo, hi = rotor_spigot_limits(row, spec)
            x = row.station * spec.length_mm
            half = row.root_length_mm / 2 + spec.axial_clearance_mm
            ring = 2.4 if row.role == "fan" else 1.6
            self.assertLess(lo, x - half - ring)
            self.assertGreater(hi, x + half + ring)

    def test_scaled_architecture_fan_count_web_and_drive_bound(self):
        s = EnginePrintSpec()
        rows = rotor_rows(s)
        self.assertAlmostEqual(s.length_mm, 404.1011151757608)
        self.assertEqual(
            [
                sum(r.role == role for r in rows)
                for role in ("fan", "lpc", "hpc", "hpt", "lpt")
            ],
            [1, 4, 9, 1, 4],
        )
        self.assertEqual(rows[0].blade_count, 36)
        self.assertGreaterEqual(s.fan_root_web_mm, s.minimum_wall_mm)
        self.assertAlmostEqual(s.specified_rotor_max_rpm, 34.2)
        self.assertTrue(s.profile.demonstration)

    def test_mating_profile_has_declared_width_and_floor_clearance(self):
        male = root_polygon(36)
        female = root_polygon(36, clearance=0.4, floor_clearance=0.2)
        self.assertAlmostEqual(min(p[0] for p in male) - min(p[0] for p in female), 0.2)
        self.assertAlmostEqual(
            max(abs(z) for _, z in female) - max(abs(z) for _, z in male), 0.2
        )
        self.assertAlmostEqual(
            max(z for y, z in male if y == 36) - min(z for y, z in male if y == 36), 2
        )

    def test_loft_stations_have_finite_thickness_and_noncollapsed_trailing_edge(self):
        s = EnginePrintSpec()
        for row in rotor_rows(s):
            stations = blade_sections(row, s)
            self.assertTrue(
                all(
                    b["radius_mm"] > a["radius_mm"]
                    for a, b in zip(stations, stations[1:])
                )
            )
            for section in stations:
                upper, lower = airfoil_chains(section, s.trailing_edge_mm)
                self.assertEqual(upper[0], lower[-1])
                self.assertAlmostEqual(
                    math.dist(upper[-1], lower[0]), s.trailing_edge_mm
                )
                self.assertTrue(all(math.isfinite(v) for p in upper + lower for v in p))
                self.assertGreater(len(upper), 6)

    def test_invalid_units_web_and_speed_requests_refuse(self):
        for values in (
            {"fan_diameter_mm": True},
            {"width_clearance_mm": float("nan")},
            {"fan_diameter_mm": 220},
            {"motor_max_rpm": 120, "belt_reduction": 1.5},
            {"fan_diameter_mm": 100},
        ):
            with self.assertRaises(ValueError):
                EnginePrintSpec(**values)
