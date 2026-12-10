"""Half-size prototype requirements; native and physical checks are separate."""

import math
import unittest
from collections import Counter

from aeroworkbench.domain.gearbox import GEARS
from aeroworkbench.domain.gearbox_twenty import (
    GEARS_HALF,
    JOURNALS,
    SHAFT_STATIONS,
    layout,
    offset_convex,
)


class TwentyPartGearboxTests(unittest.TestCase):
    def test_twenty_physical_parts_no_loose_hardware(self):
        p = layout()
        self.assertEqual(len(p["parts"]), 20)
        self.assertEqual(
            Counter(x["kind"] for x in p["parts"]),
            dict(shaft=3, gear=4, bush=6, carrier=1, main=2, front=2, top=2),
        )
        self.assertEqual(len({x["id"] for x in p["parts"]}), 20)

    def test_scaled_gears_keep_counts_hands_and_reduction(self):
        for old, new in zip(GEARS, GEARS_HALF):
            self.assertEqual(old.teeth, new.teeth)
            self.assertEqual(old.hand, new.hand)
            self.assertAlmostEqual(new.pitch, old.pitch / 2)
        for i in (0, 2):
            self.assertAlmostEqual(
                (GEARS_HALF[i].pitch + GEARS_HALF[i + 1].pitch) / 2, 100
            )
        self.assertEqual([GEARS_HALF[0].center_z, GEARS_HALF[2].center_z], [41, 106])
        self.assertAlmostEqual(layout()["reduction"], 16.226044226044227)

    def test_bearing_journals_and_shaft_end_gap(self):
        for bore, _, width, z, _, shaft, center in JOURNALS:
            self.assertAlmostEqual(z + width / 2, center)
            self.assertTrue(
                any(
                    a <= z and z + width <= b and d == bore
                    for a, b, d in SHAFT_STATIONS[shaft]
                )
            )
        self.assertEqual(SHAFT_STATIONS[3][0][0] - SHAFT_STATIONS[1][-1][1], 2.5)

    def test_connector_polygon_offset_has_normal_clearance(self):
        rectangle = [(0, 0), (10, 0), (10, 4), (0, 4)]
        expected = [(-0.3, -0.3), (10.3, -0.3), (10.3, 4.3), (-0.3, 4.3)]
        for a, b in zip(offset_convex(rectangle, 0.3), expected):
            self.assertLess(math.dist(a, b), 1e-12)


if __name__ == "__main__":
    unittest.main()
