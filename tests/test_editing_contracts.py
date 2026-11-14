"""Pure edit boundaries; live transaction evidence is in tests/freecad."""

import math
import unittest

from aeroworkbench.commands.editing import ApplyEdits, CreateBox, EditBox, Undo
from aeroworkbench.domain.primitives import BoxDimensions
from aeroworkbench.domain.validation import new_id


class EditingContractTests(unittest.TestCase):
    def test_box_dimensions_are_finite_positive_and_bounded_mm(self):
        for value in (0, -1, True, math.inf, math.nan, 100001, "10"):
            with self.assertRaises(ValueError):
                BoxDimensions(value, 2, 3)
        self.assertEqual(BoxDimensions(10, 2, 3).length_mm, 10.0)

    def test_edit_batch_requires_revision_and_typed_bounded_actions(self):
        create = CreateBox(BoxDimensions(10, 2, 3))
        revision = new_id()
        self.assertEqual(
            ApplyEdits((create,), expected_revision=revision).actions[0].object_id,
            create.object_id,
        )
        for actions in ([], (), ("python",), tuple(create for _ in range(101))):
            with self.assertRaises(ValueError):
                ApplyEdits(actions, expected_revision=revision)
        with self.assertRaises(TypeError):
            ApplyEdits((create,))
        with self.assertRaises(ValueError):
            Undo(expected_revision="1")

    def test_edit_never_accepts_unvalidated_parameters_or_host_names(self):
        with self.assertRaises(ValueError):
            EditBox(new_id(), {"length_mm": 10})
        with self.assertRaises(ValueError):
            EditBox("AeroBox", BoxDimensions(10, 2, 3))


if __name__ == "__main__":
    unittest.main()
