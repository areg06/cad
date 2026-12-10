"""Independent dimensional, direction and bounded diagram contracts."""

import math
import unittest

from aeroworkbench.domain.engine_airflow import (
    AirPath,
    FlowInputs,
    flow_paths,
    path_point,
    section_screening,
)


class EngineAirflowTests(unittest.TestCase):
    def section(self, group="lp"):
        return {
            "chord_mm": 10.0,
            "radius_mm": 100.0,
            "stagger_deg": 45.0,
            "group": group,
            "blade_count": 12,
            "trailing_edge_mm": 0.8,
        }

    def test_relative_triangle_units_and_low_re_limit(self):
        data = section_screening(self.section(), FlowInputs(lp_rpm=-60))
        self.assertAlmostEqual(data["surface_speed_m_s"], -2 * math.pi * 0.1)
        self.assertAlmostEqual(data["relative_speed_m_s"], 2 * math.pi * 0.1)
        self.assertAlmostEqual(data["flow_chord_misalignment_deg"], 45)
        self.assertAlmostEqual(
            data["reynolds"],
            data["density_kg_m3"]
            * 2
            * math.pi
            * 0.1
            * 0.01
            / data["dynamic_viscosity_pa_s"],
        )
        self.assertLess(data["reynolds"], 1000)
        self.assertIsNone(data["cl"])
        self.assertIsNone(data["mass_flow_kg_s"])
        opposite = section_screening(self.section(), FlowInputs(lp_rpm=60))
        self.assertAlmostEqual(opposite["flow_chord_misalignment_deg"], -135)
        self.assertTrue(any("trailing-edge side" in v for v in opposite["warnings"]))

    def test_fixed_vane_and_unpowered_hp_ignore_lp_rotation(self):
        for group in ("fixed", "hp"):
            data = section_screening(self.section(group), FlowInputs(lp_rpm=-30))
            self.assertEqual(data["relative_speed_m_s"], 0)
            self.assertIsNone(data["relative_flow_angle_deg"])
            self.assertIsNone(data["flow_chord_misalignment_deg"])
        moving = section_screening(
            self.section("fixed"), FlowInputs(axial_m_s=1, swirl_m_s=1)
        )
        self.assertAlmostEqual(moving["relative_speed_m_s"], math.sqrt(2))
        self.assertAlmostEqual(moving["flow_chord_misalignment_deg"], 0)

    def test_paths_are_classified_finite_and_flow_from_inlet_downstream(self):
        paths = flow_paths()
        self.assertEqual(len(paths), 56)
        self.assertEqual({p.category for p in paths}, {"inlet", "core", "bypass"})
        self.assertTrue(all(len(p.points) <= 100 for p in paths))
        self.assertTrue(
            all(b[0] > a[0] for p in paths for a, b in zip(p.points, p.points[1:]))
        )
        inlet = next(p for p in paths if p.category == "inlet")
        self.assertLess(inlet.points[0][0], 0)
        self.assertGreater(inlet.points[-1][0], 0)
        core = next(p for p in paths if p.category == "core")
        bypass = next(p for p in paths if p.category == "bypass")
        self.assertGreater(core.points[-1][0], bypass.points[-1][0])

    def test_particle_uses_arc_length_and_phase_wrap(self):
        p = AirPath("inlet", ((0.0, 0.0, 0.0), (3.0, 0.0, 0.0), (6.0, 4.0, 0.0)))
        for a, b in zip(path_point(p, 0.5), (3.6, 0.8, 0.0)):
            self.assertAlmostEqual(a, b)
        self.assertEqual(path_point(p, 0.5), path_point(p, 1.5))
        self.assertEqual(path_point(p, 0), p.points[0])

    def test_invalid_conditions_and_geometry_refuse(self):
        for kwargs in (
            {"lp_rpm": 61},
            {"hp_rpm": True},
            {"axial_m_s": float("nan")},
            {"swirl_m_s": -6},
        ):
            with self.assertRaises(ValueError):
                FlowInputs(**kwargs)
        with self.assertRaises(ValueError):
            AirPath("pressure", ((0, 0, 0), (1, 0, 0)))
        with self.assertRaises(ValueError):
            AirPath("inlet", ((1, 0, 0), (0, 0, 0)))
        with self.assertRaises(ValueError):
            section_screening({**self.section(), "chord_mm": -1}, FlowInputs())
