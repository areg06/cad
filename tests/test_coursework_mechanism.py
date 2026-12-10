import math
import unittest

from aeroworkbench.domain.coursework_mechanism import (
    MechanismSpec,
    envelope,
    intersections,
    poses,
    position,
    rotate,
)


class CourseworkMechanismTests(unittest.TestCase):
    def test_closure_and_branch_over_full_turn(self):
        spec = MechanismSpec()
        last = None
        for i in range(721):
            p = position(i / 2, spec)
            for name in ("AB", "BC", "CD", "ED", "EF"):
                self.assertAlmostEqual(
                    math.dist(p[name[0]], p[name[1]]), spec.length(name), places=9
                )
            self.assertEqual(p["F"][0], 0)
            c, e = p["C"], p["E"]
            cosine = sum(a * b for a, b in zip(c, e)) / (
                math.hypot(*c) * math.hypot(*e)
            )
            self.assertAlmostEqual(math.degrees(math.acos(cosine)), 50, places=9)
            if last:
                self.assertLess(max(math.dist(p[k], last[k]) for k in p), 1)
            last = p

    def test_captured_animation_reference_positions(self):
        # Original HTML positions converted from drawing mm with MU*1000*0.35.
        samples = {
            0: (
                (107.857462, -54.033075),
                (19.133175, -63.322872),
                (-40.232399, -61.510542),
                (0, -118.793498),
            ),
            180: (
                (137.142538, -50.966925),
                (48.105740, -45.405372),
                (-4.290, -73.375),
                (0, -143.243),
            ),
        }
        # The exact source extraction is separately compared by the native macro;
        # rounded reference values here catch units/direction/branch regressions.
        for deg, expected in samples.items():
            p = position(deg)
            for key, want in zip(("B", "C", "E", "F"), expected):
                self.assertLess(math.dist(p[key], want), 0.003, (deg, key, p[key]))

    def test_rigid_local_poses_reach_the_same_joints(self):
        spec = MechanismSpec()
        for phi in (0, 45, 101, 180, 291):
            p, transforms = position(phi), poses(phi)
            for group, a, b in (
                ("crank", "A", "B"),
                ("coupler", "B", "C"),
                ("bell", "D", "C"),
                ("rod", "E", "F"),
            ):
                x, y, deg = transforms[group]
                tip = rotate((spec.length(a + b), 0), deg)
                self.assertLess(math.dist((x + tip[0], y + tip[1]), p[b]), 1e-8)

    def test_scale_stroke_and_invalid_geometry(self):
        self.assertAlmostEqual(MechanismSpec().a[0], 122.5)
        self.assertAlmostEqual(envelope()["slider_stroke_mm"], 24.5, places=3)
        for value in (0, -1, float("nan"), 0.9):
            with self.assertRaises(ValueError):
                MechanismSpec(scale=value)
        with self.assertRaises(ValueError):
            position(float("inf"))
        with self.assertRaises(ValueError):
            intersections((0, 0), 1, (9, 0), 1)

    def test_d_is_grounded_while_both_v_arms_move_rigidly_together(self):
        spec = MechanismSpec()
        local_e = rotate((spec.length("ED"), 0), -50)
        angles = []
        for phi in range(0, 360, 5):
            p = position(phi, spec)
            self.assertEqual(p["D"], (0, 0))
            x, y, angle = poses(phi, spec)["bell"]
            self.assertEqual((x, y), p["D"])
            self.assertLess(math.dist(rotate(local_e, angle), p["E"]), 1e-8)
            self.assertLess(
                math.dist(rotate((spec.length("CD"), 0), angle), p["C"]), 1e-8
            )
            angles.append(angle)
        self.assertGreater(max(angles) - min(angles), 20)


if __name__ == "__main__":
    unittest.main()
