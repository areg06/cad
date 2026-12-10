"""Print layout boundary checks, distinct from native/physical acceptance."""

import math
import unittest
from collections import Counter

from aeroworkbench.domain.gearbox_printing import cross, layout, point


class GearboxPrintingTests(unittest.TestCase):
    def test_every_instance_has_proper_frame_and_bill_quantity(self):
        p = layout()
        count = Counter(i["part"] for i in p["instances"])
        for inst in p["instances"]:
            a, b, c = inst["frame"]
            self.assertLess(math.dist(cross(a, b), c), 1e-12)
            for v in (a, b, c):
                self.assertAlmostEqual(sum(x * x for x in v), 1)
        for d in p["designs"]:
            self.assertEqual(d["quantity"], 1 if d.get("coupon") else count[d["id"]])
            self.assertLessEqual(d["first_batch"], d["quantity"])

    def test_whole_teeth_splits_and_exact_axes(self):
        p = layout()
        for number, expected in ((1, [39, 39, 39, 39]), (3, [32, 32, 32, 31])):
            q = [
                d
                for d in p["designs"]
                if d["kind"] == "gear_quarter" and d["gear"] == number
            ]
            self.assertEqual([d["teeth"] for d in q], expected)
            self.assertEqual(
                [d["start"] for d in q], [sum(expected[:i]) for i in range(4)]
            )
        inst = {i["id"]: i for i in p["instances"]}
        self.assertEqual(
            point(inst["S1"]["origin"], inst["S1"]["frame"], (0, 0, 150)), (0, 0, 150)
        )
        self.assertEqual(
            point(inst["S3"]["origin"], inst["S3"]["frame"], (0, 0, 155)), (0, 0, 155)
        )
        self.assertEqual(inst["G2-Q1"]["origin"], (-200, 0, 0))

    def test_joint_pin_and_keeper_frames_share_slot_axis(self):
        p = layout()
        inst = {i["id"]: i for i in p["instances"]}
        for j in p["joints"]:
            pin, keeper = inst[j["id"] + "-pin"], inst[j["id"] + "-keeper"]
            self.assertEqual(pin["frame"], keeper["frame"])
            self.assertLess(math.dist(pin["frame"][0], j["axis"]), 1e-12)
            offset = tuple(keeper["origin"][i] - pin["origin"][i] for i in range(3))
            expected = j["grip"] + 0.2 + (0.6 if j["pin"].startswith("PIN-S4") else 1)
            self.assertAlmostEqual(
                sum(x * y for x, y in zip(offset, j["axis"])), expected
            )


if __name__ == "__main__":
    unittest.main()
