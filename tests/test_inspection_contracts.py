"""Host-free request boundaries and private-data-safe dispatcher failures."""

import json
import unittest

from aeroworkbench.commands.inspection import (
    CommandFailure,
    Dispatcher,
    ErrorCode,
    GetProjectState,
    InspectSelection,
    MeasureObject,
    ValidateGeometry,
)
from aeroworkbench.domain.validation import new_id


class FailingBackend:
    def get_project_state(self, request):
        raise CommandFailure(ErrorCode.STALE_REVISION, "Project revision changed")

    def inspect_selection(self, request):
        raise RuntimeError("PRIVATE DESIGN / credential / prompt")

    measure_object = inspect_selection
    validate_geometry = inspect_selection


class InspectionContractTests(unittest.TestCase):
    def test_malformed_identity_revision_and_intent_are_rejected(self):
        for value in ("", "SampleBlock", 4, None):
            with self.assertRaises(ValueError):
                MeasureObject(value)
        with self.assertRaises(ValueError):
            GetProjectState(expected_revision="0")
        with self.assertRaises(ValueError):
            ValidateGeometry(new_id(), allow_open_surface="yes")
        revision = new_id()
        request = MeasureObject(new_id(), expected_revision=revision)
        self.assertEqual(request.expected_revision, revision)

    def test_structured_errors_and_unexpected_exception_redaction(self):
        dispatcher = Dispatcher(FailingBackend())
        stale = dispatcher.execute(GetProjectState())
        self.assertEqual(stale.error.code, ErrorCode.STALE_REVISION)
        with self.assertLogs("aeroworkbench.commands", level="INFO") as logs:
            failure = dispatcher.execute(InspectSelection())
        self.assertEqual(failure.error.code, ErrorCode.HOST_ERROR)
        self.assertIsNone(failure.data)
        serialized = json.dumps(failure.to_dict())
        self.assertNotIn("PRIVATE", serialized + " ".join(logs.output))
        self.assertIn("command=inspect_selection duration_ms=", logs.output[0])
        self.assertIn("status=error", logs.output[0])

    def test_unknown_request_does_not_reach_backend(self):
        result = Dispatcher(FailingBackend()).execute({"command": "execute_python"})
        self.assertEqual(result.error.code, ErrorCode.INVALID_REQUEST)


if __name__ == "__main__":
    unittest.main()
