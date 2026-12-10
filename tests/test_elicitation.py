"""Protocol/form boundary fixtures; live approval checks are separate."""

import unittest

from aeroworkbench.adapters.codex.approvals import approval_response
from aeroworkbench.adapters.codex.elicitation import form_content, form_fields


def request(properties=None, required=None):
    return {
        "serverName": "aeroworkbench",
        "mode": "form",
        "message": "Undo the last CAD edit?",
        "requestedSchema": {
            "type": "object",
            "properties": properties or {},
            "required": required or [],
        },
    }


class ElicitationTests(unittest.TestCase):
    def test_empty_confirmation_requires_explicit_accept_and_decline_has_no_content(
        self,
    ):
        self.assertEqual(
            approval_response("mcpServer/elicitation/request", request(), True),
            {"action": "accept", "content": {}},
        )
        self.assertEqual(
            approval_response("mcpServer/elicitation/request", request(), False),
            {"action": "decline", "content": None},
        )

    def test_required_boolean_cannot_be_preselected_or_mistaken_for_number(self):
        params = request({"confirm": {"type": "boolean", "default": True}}, ["confirm"])
        self.assertTrue(form_fields(params)[0].required)
        for value in ({}, {"confirm": None}, {"confirm": 1}, {"confirm": "true"}):
            with self.assertRaises(ValueError):
                form_content(params, value)
        for value in (True, False):
            self.assertEqual(
                form_content(params, {"confirm": value}), {"confirm": value}
            )

    def test_choices_preserve_wire_values_and_limit_consent_to_once(self):
        params = request(
            {
                "choice": {
                    "type": "string",
                    "enum": ["accept", "acceptForSession", "decline"],
                    "enumNames": ["Allow once", "Always allow", "No"],
                }
            },
            ["choice"],
        )
        self.assertEqual(
            form_fields(params)[0].choices,
            (("accept", "Allow once"), ("decline", "No")),
        )
        self.assertEqual(
            form_content(params, {"choice": "accept"}), {"choice": "accept"}
        )
        with self.assertRaises(ValueError):
            form_content(params, {"choice": "acceptForSession"})

    def test_titled_choices_and_legacy_form_modes_match_pinned_schema(self):
        for mode in ("form", "openai/form", "openaiForm"):
            params = request(
                {
                    "decision": {
                        "type": "string",
                        "oneOf": [
                            {"const": "ok", "title": "Allow once"},
                            {"const": "no", "title": "Decline"},
                        ],
                    }
                },
                ["decision"],
            )
            params["mode"] = mode
            self.assertEqual(
                form_content(params, {"decision": "ok"}), {"decision": "ok"}
            )

    def test_typed_numbers_and_text_keep_declared_bounds(self):
        params = request(
            {
                "count": {"type": "integer", "minimum": 1, "maximum": 3},
                "value": {"type": "number", "minimum": 0, "maximum": 10},
                "name": {"type": "string", "minLength": 2, "maxLength": 8},
            },
            ["count", "value", "name"],
        )
        self.assertEqual(
            form_content(params, {"count": "2", "value": "1.5", "name": "CAD"}),
            {"count": 2, "value": 1.5, "name": "CAD"},
        )
        for changes in (
            {"count": "2.5"},
            {"count": True},
            {"value": "nan"},
            {"value": 11},
            {"name": "x"},
            {"name": "x" * 9},
            {"extra": "x"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                form_content(
                    params, {"count": 2, "value": 1.5, "name": "CAD", **changes}
                )

    def test_unsupported_or_oversized_forms_never_gain_consent(self):
        for entry in (
            {"type": "object"},
            {"type": "array"},
            {"$ref": "https://example.invalid/schema"},
            {"type": "boolean", "minLength": 5},
            {"type": "string", "format": "uri"},
            {"type": "string", "enum": []},
        ):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                form_fields(request({"input": entry}))
        params = request()
        params["mode"] = "url"
        with self.assertRaises(ValueError):
            form_fields(params)
        params = request()
        params["message"] = "x" * 3501
        with self.assertRaises(ValueError):
            form_fields(params)
        params = request({str(i): {"type": "boolean"} for i in range(9)})
        with self.assertRaises(ValueError):
            form_fields(params)


if __name__ == "__main__":
    unittest.main()
