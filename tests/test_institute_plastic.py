"""Meaningful all-plastic spacing, boundary and explicit connection contracts."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aeroworkbench.domain.engine_printing import EnginePrintSpec
from aeroworkbench.domain.institute_axial import teaching_definition
from aeroworkbench.domain.institute_plastic import (
    AXIAL_SCALE,
    PlasticEngineSpec,
    definition,
    pin_grip,
    rotor_pin_clearances,
)


class PlasticTrainerTests(unittest.TestCase):
    def test_all_rotor_lock_heads_and_tails_clear_the_next_station(self):
        values = rotor_pin_clearances()
        self.assertEqual(len(values), 19)
        for row in values:
            self.assertGreater(row["tail_clearance_mm"], 0.2, row["row"])
            self.assertGreater(row["head_clearance_mm"], 0.2, row["row"])

    def test_layout_preserves_annuli_but_makes_room_for_locks(self):
        source = teaching_definition()
        actual = definition()
        self.assertAlmostEqual(
            PlasticEngineSpec().length_mm, EnginePrintSpec().length_mm * AXIAL_SCALE
        )
        for a, b in zip(actual["sections"], source["sections"]):
            self.assertEqual(a["annulus_mm2"], b["annulus_mm2"])
            self.assertAlmostEqual(a["x_mm"], b["x_mm"] * AXIAL_SCALE)
        self.assertEqual(actual["flow_analysis"], "NOT_SOLVED")

    def test_pin_length_boundary_rejects_invalid_values(self):
        for bad in (float("nan"), float("inf"), 0, 100, "12", True):
            with self.assertRaises(ValueError):
                pin_grip(bad)

    def test_generic_keeper_follows_its_explicit_connected_spool(self):
        from aeroworkbench.adapters.freecad import engine_motion as m

        part = SimpleNamespace(Name="Keeper", PrintPart="Keeper4", MotionGroup="hp")
        doc = SimpleNamespace(
            Name="Plastic", PrintableEngine=SimpleNamespace(PhysicalParts=[part])
        )
        marker = SimpleNamespace(DefinitionJSON=json.dumps(definition()))
        doc.getObject = (
            lambda name: marker
            if name == "AeroInstituteKit"
            else doc.PrintableEngine
            if name == "PrintableEngine"
            else SimpleNamespace(ManifestJSON="{}")
            if name == "AeroPrintManifest"
            else None
        )
        motion = m.EngineMotion()
        with patch.object(m, "ensure_main_thread"):
            motion.bind(doc)
        self.assertEqual(motion.group(part), "hp")
        self.assertEqual(motion.state.turn("hp", 30).lp, 0)
        part.MotionGroup = "motor"
        motion.signature = None
        with patch.object(m, "ensure_main_thread"), self.assertRaises(ValueError):
            motion.bind(doc)


if __name__ == "__main__":
    unittest.main()


class LargeExplodeTests(unittest.TestCase):
    def test_full_connector_count_has_separated_display_boxes(self):
        from aeroworkbench.adapters.exploded_layout import DisplayPart, exploded_offsets

        parts = [
            DisplayPart(
                f"p{i}",
                (i % 30, (i // 30) % 10, i // 300),
                (i % 30 + 2, (i // 30) % 10 + 2, i // 300 + 2),
            )
            for i in range(780)
        ]
        offsets = exploded_offsets(parts, gap_mm=0.5)
        self.assertEqual(len(offsets), 780)
        placed = []
        for p in parts:
            move = offsets[p.name]
            lo = tuple(a + b for a, b in zip(p.minimum, move))
            hi = tuple(a + b for a, b in zip(p.maximum, move))
            for other_lo, other_hi in placed:
                self.assertTrue(
                    any(
                        a >= d + 0.5 - 1e-6 or c >= b + 0.5 - 1e-6
                        for a, b, c, d in zip(lo, hi, other_lo, other_hi)
                    )
                )
            placed.append((lo, hi))
