"""Independent visual-spool contracts; native rendering is checked separately."""

import unittest
from collections import Counter

from aeroworkbench.domain.engine_motion import FIXED, HP, LP, MOTOR
from aeroworkbench.domain.private_jet_kit import catalogue
from aeroworkbench.domain.private_jet_motion import PrivateJetMotionState, spool_group


class PrivateJetMotionTests(unittest.TestCase):
    def test_all_actual_parts_follow_the_student_assembly_connections(self):
        counts = Counter()
        groups = {}
        for part in catalogue():
            group = spool_group(part.stem)
            groups[part.name] = group
            if not part.coupon:
                counts[group] += part.quantity
        self.assertEqual(counts, {LP: 74, HP: 22, FIXED: 32})
        for name in ("Fan-blade", "Booster-disc", "LPT2-retainer", "LP-shaft-rear"):
            self.assertEqual(groups[name], LP)
        for name in ("Centrifugal-impeller", "HPT-disc", "Fuel-slinger-demonstrator"):
            self.assertEqual(groups[name], HP)
        for name in (
            "Front-LP-bearing-half",
            "HPT-nozzle-guide-half",
            "Display-cradle",
        ):
            self.assertEqual(groups[name], FIXED)
        self.assertNotIn(MOTOR, groups.values())

    def test_spools_are_independent_reversible_and_wrap_without_a_drive_ratio(self):
        state = PrivateJetMotionState(lp=350, hp=27)
        self.assertEqual(state.turn(LP, 30), PrivateJetMotionState(lp=20, hp=27))
        self.assertEqual(state.turn(HP, -40), PrivateJetMotionState(lp=350, hp=347))
        self.assertEqual(state.turn(LP, 360), state)
        self.assertFalse(hasattr(state, "motor"))
        self.assertFalse(hasattr(state, "reduction"))

    def test_invalid_turns_and_unknown_parts_do_not_change_state(self):
        state = PrivateJetMotionState(lp=20, hp=40)
        for driver, angle in (
            (MOTOR, 10),
            (FIXED, 10),
            (LP, True),
            (HP, float("nan")),
            (LP, 3601),
        ):
            with self.assertRaises(ValueError):
                state.turn(driver, angle)
            self.assertEqual(state, PrivateJetMotionState(lp=20, hp=40))
        for value in ("Fan-blade", "P01-Fan-blade__QTY-99", "", None):
            with self.assertRaises(ValueError):
                spool_group(value)
        with self.assertRaises(ValueError):
            state.angle(FIXED)


if __name__ == "__main__":
    unittest.main()
