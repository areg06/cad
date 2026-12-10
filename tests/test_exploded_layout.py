"""Independent spacing/invariance checks; native Coin rendering is separate."""

import math
import unittest

from aeroworkbench.adapters.exploded_layout import DisplayPart, exploded_offsets


class ExplodedLayoutTests(unittest.TestCase):
    def test_coincident_and_concentric_parts_are_separated_deterministically(self):
        parts = tuple(
            DisplayPart(str(i), (-10 - i, -20, -30), (10 + i, 20, 30))
            for i in range(24)
        )
        before = tuple(parts)
        offsets = exploded_offsets(parts, 3)
        self.assertEqual(offsets, exploded_offsets(tuple(reversed(parts)), 3))
        self.assertEqual(parts, before)
        boxes = [
            (
                tuple(a + d for a, d in zip(p.minimum, offsets[p.name])),
                tuple(b + d for b, d in zip(p.maximum, offsets[p.name])),
            )
            for p in parts
        ]
        for i, (a, b) in enumerate(boxes):
            for c, d in boxes[i + 1 :]:
                self.assertTrue(
                    any(
                        b[k] + 3 <= c[k] + 1e-8 or d[k] + 3 <= a[k] + 1e-8
                        for k in range(3)
                    )
                )
        self.assertTrue(all(math.isfinite(v) for o in offsets.values() for v in o))

    def test_global_translation_does_not_change_relative_display_offsets(self):
        parts = (
            DisplayPart("a", (0, 0, 0), (20, 30, 40)),
            DisplayPart("b", (10, 20, 15), (60, 25, 45)),
            DisplayPart("c", (-40, -60, -20), (5, -10, 15)),
        )
        translated = tuple(
            DisplayPart(
                p.name,
                tuple(v + d for v, d in zip(p.minimum, (500, -300, 200))),
                tuple(v + d for v, d in zip(p.maximum, (500, -300, 200))),
            )
            for p in parts
        )
        a, b = exploded_offsets(parts), exploded_offsets(translated)
        for name in a:
            for x, y in zip(a[name], b[name]):
                self.assertAlmostEqual(x, y, places=8)

    def test_invalid_bounds_spacing_duplicate_names_and_unbounded_counts_refuse(self):
        for lower, upper in (
            ((0, 0, 0), (0, 1, 1)),
            ((math.nan, 0, 0), (1, 1, 1)),
            ((False, 0, 0), (1, 1, 1)),
        ):
            with self.assertRaises(ValueError):
                DisplayPart("bad", lower, upper)
        p = DisplayPart("a", (0, 0, 0), (1, 1, 1))
        for parts, gap in (
            ((), 1),
            ((p, p), 1),
            ((p,), -1),
            ((p,), math.inf),
            ((p,) * 513, 1),
        ):
            with self.assertRaises(ValueError):
                exploded_offsets(parts, gap)
