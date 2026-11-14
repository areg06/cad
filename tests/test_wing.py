"""Independent station, sign and frame oracles for the wing schema."""

import math
import unittest

from aeroworkbench.commands.editing import CreateWing, EditWing
from aeroworkbench.domain.model import WingComponent, WingParameters
from aeroworkbench.domain.wing import station_point, wing_stations


class WingStationTests(unittest.TestCase):
    def test_full_span_semispan_and_taper_stations(self):
        p = WingParameters()
        right, left = wing_stations(p, "right"), wing_stations(p, "left")
        self.assertEqual(tuple(s.aircraft_span_mm for s in right), (0, 250, 500))
        self.assertEqual(tuple(s.aircraft_span_mm for s in left), (0, -250, -500))
        self.assertEqual(tuple(s.chord_mm for s in right), (200, 160, 120))
        component = WingComponent(parameters=p)
        for right_station, left_station in zip(right, left):
            for u, v in ((0, 0), (0.25, 0), (0.3, 0.06), (1, 0)):
                a, b = (
                    station_point(component, right_station, u, v),
                    station_point(component, left_station, u, v),
                )
                self.assertEqual(a, (b[0], -b[1], b[2]))
        self.assertEqual(station_point(component, right[-1], 1, 0), (-120, -500, 0))

    def test_leading_edge_sweep_dihedral_and_quarter_chord_pitch(self):
        component = WingComponent(
            parameters=WingParameters(
                tip_chord_mm=100, sweep_deg=45, dihedral_deg=0, twist_deg=30
            )
        )
        tip = wing_stations(component.parameters, "right")[-1]
        quarter = station_point(component, tip, 0.25, 0)
        self.assertAlmostEqual(quarter[0], -525, delta=1e-9)
        self.assertEqual(quarter[1:], (-500, 0))
        le = station_point(component, tip, 0, 0)
        te = station_point(component, tip, 1, 0)
        self.assertAlmostEqual(le[0], -525 + 25 * math.sqrt(3) / 2, delta=1e-9)
        self.assertAlmostEqual(le[2], 12.5, delta=1e-9)
        self.assertAlmostEqual(te[2], -37.5, delta=1e-9)
        p = WingParameters(dihedral_deg=45)
        point = station_point(
            WingComponent(parameters=p), wing_stations(p, "left")[-1], 0, 0
        )
        self.assertAlmostEqual(point[2], 500, delta=1e-9)

    def test_invalid_dimensions_and_unvalidated_commands_are_rejected(self):
        for key in ("total_span_mm", "root_chord_mm", "tip_chord_mm"):
            for value in (0, -1):
                with self.assertRaises(ValueError):
                    WingParameters(**{key: value})
        with self.assertRaises(ValueError):
            CreateWing({"parameters": {}})
        component = WingComponent()
        self.assertEqual(EditWing(component).object_id, component.id)


if __name__ == "__main__":
    unittest.main()
