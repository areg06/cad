"""Independent airfoil oracles, contour invariants and malformed-file checks."""

import hashlib
import unittest
from pathlib import Path

from aeroworkbench.domain.airfoil import import_airfoil, naca4, naca4_ordinates

FIXTURE = Path(__file__).with_name("fixtures") / "diamond.awbfoil"


class AirfoilTests(unittest.TestCase):
    def test_0012_analytical_known_answers_and_trailing_edge(self):
        upper, lower = naca4_ordinates("0012", 0.25)
        # sqrt(1/4)=1/2 makes this an independent rational polynomial answer.
        self.assertAlmostEqual(upper[1] - lower[1], 0.118815, delta=1e-14)
        self.assertEqual(naca4_ordinates("0012", 0), ((0.0, 0.0), (0.0, 0.0)))
        self.assertEqual(naca4_ordinates("0012", 1), ((1.0, 0.0), (1.0, 0.0)))
        upper, lower = naca4_ordinates("0012", 1, "original_finite_gap")
        self.assertAlmostEqual(upper[1] - lower[1], 0.00252, delta=1e-14)

    def test_cosine_profile_symmetry_chord_order_winding_and_reproducibility(self):
        profile = naca4()
        self.assertEqual(profile, naca4())
        self.assertEqual(len(profile.points), 80)
        self.assertEqual(profile.points[0], (1, 0))
        self.assertEqual(min(p[0] for p in profile.points), 0)
        self.assertEqual(max(p[0] for p in profile.points), 1)
        for x, z in profile.points:
            self.assertIn((x, -z), profile.points)
        self.assertGreater(profile.area, 0)
        xs = sorted({x for x, z in profile.points})
        self.assertLess(xs[1] - xs[0], xs[20] - xs[19])
        sampled_thickness = 2 * max(z for x, z in profile.points)
        self.assertTrue(0.1198 < sampled_thickness < 0.1202)

    def test_sampled_area_converges_to_independent_continuous_integral(self):
        # Exact polynomial integral for the closed-edge t/c=.12 convention.
        exact_area = 0.081706
        e41 = abs(naca4(samples_per_side=41).area - exact_area)
        e81 = abs(naca4(samples_per_side=81).area - exact_area)
        self.assertLess(e41, 1e-4)
        self.assertTrue(3.5 < e41 / e81 < 4.5)
        self.assertGreater(e81, 0)  # Polygon area is not the continuous area.

    def test_cambered_four_digit_formula_and_generated_contour(self):
        upper, lower = naca4_ordinates("2412", 0.4)
        self.assertEqual(upper[0], lower[0])
        self.assertAlmostEqual((upper[1] + lower[1]) / 2, 0.02, delta=1e-14)
        self.assertGreater(naca4("2412").area, 0)
        self.assertGreater(naca4("2412", trailing_edge="original_finite_gap").area, 0)

    def test_import_preserves_source_and_only_changes_order_exact_duplicates(self):
        source = FIXTURE.read_bytes().decode("utf-8")
        profile = import_airfoil(source, FIXTURE.name)
        self.assertEqual(
            profile.points, ((1.0, 0.0), (0.3, 0.06), (0.0, 0.0), (0.3, -0.06))
        )
        self.assertEqual(profile.source.original_text, source)
        self.assertEqual(
            profile.source.sha256, hashlib.sha256(source.encode()).hexdigest()
        )
        self.assertEqual(len(profile.source.original_points), 6)
        self.assertAlmostEqual(profile.area, 0.06, delta=1e-15)
        self.assertTrue(any("2 exact" in s for s in profile.normalization))
        header = (
            "AWB-AIRFOIL 1\nNAME Reversed\n"
            "COORDINATES NORMALIZED\nTRAILING_EDGE sharp\n"
        )
        cycled = profile.points[2:] + profile.points[:2]
        reversed_text = header + "\n".join(f"{x} {z}" for x, z in reversed(cycled))
        normalized = import_airfoil(reversed_text, "reversed.awbfoil")
        self.assertEqual(normalized.points, profile.points)
        self.assertTrue(any("clockwise" in s for s in normalized.normalization))

    def test_malformed_formats_values_and_crossing_contours_are_rejected(self):
        source = FIXTURE.read_text()
        malformed = (
            "NACA 0012\n1 0\n0 0\n1 0\n",  # unsupported Selig-style header
            source.replace("NORMALIZED", "mm"),
            source.replace("0.3 0.06", "nan 0.06"),
            source.replace("0.3 0.06", "0.3 inf"),
            source.replace("0.3 0.06", "0.3, 0.06"),
            source.replace("0.3 0.06", "0.3 0.06 1"),
            source.replace("0.0 0.0", "0.1 0.0"),
            source.replace("1.0 0.0", "2.0 0.0"),
            source.replace("0.3 -0.06\n0.3 -0.06", "0.5 0.06\n0.3 -0.06"),
        )
        for bad in malformed:
            with self.subTest(source=bad):
                with self.assertRaises(ValueError):
                    import_airfoil(bad, "bad.awbfoil")
        for code in ("0000", "1012", "0412", "00-2", "00１２", "00120"):
            with self.assertRaises(ValueError):
                naca4(code)
        with self.assertRaises(ValueError):
            naca4(samples_per_side=202)


if __name__ == "__main__":
    unittest.main()
