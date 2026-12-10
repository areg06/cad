import math
import unittest

from aeroworkbench.domain.engine_electrical import (
    desk_electrical_plan,
    lighting_budget,
)


class DeskElectricalTests(unittest.TestCase):
    def test_independent_ohms_law_worst_case(self):
        budget = lighting_budget()
        self.assertAlmostEqual(budget["branch_current_upper_a"], 0.008842105263157895)
        self.assertAlmostEqual(budget["resistor_power_upper_w"], 0.11141052631578947)
        self.assertLess(budget["resistor_power_upper_w"], 0.25 / 2)
        self.assertLess(budget["total_current_upper_a"], 0.071)

    def test_each_led_has_its_own_resistor_and_motor_outputs_are_isolated(self):
        plan = desk_electrical_plan()
        terminals = [pin for pins in plan["nets"].values() for pin in pins]
        self.assertEqual(len(terminals), len(set(terminals)))
        for i in range(1, 9):
            self.assertEqual(plan["nets"][f"LED_{i}_ANODE"], [f"R{i}.2", f"LED{i}.A"])
            self.assertIn(f"R{i}.1", plan["nets"]["LIGHTS_PLUS"])
            self.assertIn(f"LED{i}.K", plan["nets"]["GND"])
        self.assertEqual(set(plan["nets"]["MOTOR_A"]), {"U1.MOTOR_A", "M1.A", "C2.1"})
        self.assertEqual(set(plan["nets"]["MOTOR_B"]), {"U1.MOTOR_B", "M1.B", "C2.2"})

    def test_nonfinite_and_out_of_design_envelope_reject(self):
        for kwargs in (
            {"supply_max_v": math.nan},
            {"supply_max_v": 24},
            {"resistance_ohm": 100},
            {"tolerance": -0.1},
        ):
            with self.assertRaises(ValueError):
                lighting_budget(**kwargs)
