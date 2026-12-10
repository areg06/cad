"""Independent connection, phase and time-step contracts for motion preview."""

import unittest

from aeroworkbench.domain.engine_motion import (
    FIXED,
    HP,
    LP,
    MOTOR,
    MotionState,
    motion_group,
    rotation_step,
)


class EngineMotionTests(unittest.TestCase):
    def test_drive_is_reversible_and_hp_is_independent(self):
        state = MotionState(hp=37).turn(MOTOR, 90)
        self.assertEqual((state.lp, state.motor, state.hp), (45, 90, 37))
        state = state.turn(LP, -45)
        self.assertEqual((state.lp, state.motor, state.hp), (0, 0, 37))
        self.assertEqual(state.turn(HP, 180), MotionState(hp=217))

    def test_wrap_keeps_belt_phase_even_with_non_integer_ratio(self):
        state = MotionState(reduction=2.5).turn(LP, 180).turn(LP, 180)
        self.assertEqual((state.lp, state.motor), (0, 180))
        state = state.turn(MOTOR, 360)
        self.assertEqual((state.lp, state.motor), (144, 180))
        state = state.turn(MOTOR, -360)
        self.assertEqual((state.lp, state.motor), (0, 180))

    def test_stationary_rows_and_structure_do_not_follow_rotor_name_prefix(self):
        for name in (
            "FanCase-quarter",
            "LPC1-stator-quarter",
            "HPC9-stator-quarter",
            "HP-rear-bearing-quarter",
            "LP-tail-bearing-quarter",
            "Motor-clamp-cap",
        ):
            self.assertEqual(motion_group(name), FIXED)
        for name in (
            "Fan-blade",
            "LPC4-disk",
            "LPT3-retainer",
            "LP-tail-drive-sleeve",
            "Spinner-removable",
        ):
            self.assertEqual(motion_group(name), LP)
        for name in (
            "HPC9-blade",
            "HPT1-disk",
            "HP-hollow-shaft",
            "HP-rear-locking-collar",
        ):
            self.assertEqual(motion_group(name), HP)
        self.assertEqual(motion_group("Motor-pulley-4mm-D"), MOTOR)

    def test_wall_clock_steps_match_one_revolution_and_bound_stalls(self):
        angle = sum(rotation_step(10, 1 / 30) for _ in range(180))
        self.assertAlmostEqual(angle, 360)
        self.assertEqual(rotation_step(60, 5), 36)
        for rpm, dt in (
            (True, 0.1),
            (float("nan"), 0.1),
            (61, 0.1),
            (6, -1),
            (6, float("inf")),
        ):
            with self.assertRaises(ValueError):
                rotation_step(rpm, dt)

    def test_invalid_motion_never_changes_an_existing_state(self):
        state = MotionState(lp=20, hp=40, motor=40)
        for driver, angle in (
            (FIXED, 10),
            (LP, True),
            (HP, float("nan")),
            (MOTOR, 3601),
        ):
            with self.assertRaises(ValueError):
                state.turn(driver, angle)
            self.assertEqual(state, MotionState(lp=20, hp=40, motor=40))
        with self.assertRaises(ValueError):
            MotionState(reduction=0)
