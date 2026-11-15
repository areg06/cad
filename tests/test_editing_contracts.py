"""Pure edit boundaries; live transaction evidence is in tests/freecad."""

import math
import unittest
from types import SimpleNamespace

from aeroworkbench.commands.editing import ApplyEdits, CreateBox, EditBox, Undo
from aeroworkbench.commands.inspection import CommandFailure, Dispatcher, ErrorCode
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

    def test_transaction_identity_and_cancelled_summary_are_request_scoped(self):
        request = ApplyEdits(
            (CreateBox(BoxDimensions(10, 2, 3)),), expected_revision=new_id()
        )
        other = Undo(expected_revision=request.expected_revision)
        self.assertNotEqual(request.transaction_id, other.transaction_id)
        with self.assertRaises(ValueError):
            Undo(expected_revision=new_id(), transaction_id="not-a-uuid")
        dispatcher = Dispatcher(
            SimpleNamespace(
                get_project_state=None,
                inspect_selection=None,
                measure_object=None,
                validate_geometry=None,
            )
        )

        def cancelled(value):
            raise CommandFailure(ErrorCode.CANCELLED, "Cancelled at safe checkpoint")

        dispatcher.register(ApplyEdits, "apply_edits", cancelled)
        result = dispatcher.execute(request)
        self.assertEqual(result.transaction_id, request.transaction_id)
        self.assertEqual(result.summary, "cancelled")
        self.assertEqual(result.error.code, ErrorCode.CANCELLED)


if __name__ == "__main__":
    unittest.main()
