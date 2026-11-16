"""The selection gate fails closed without silently choosing or running physics."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from aeroworkbench.domain.engine_requirements import (
    EngineFamily,
    EngineSelection,
    EngineSelectionReport,
)

ROOT = Path(__file__).resolve().parents[1]


class EngineRequirementsTests(unittest.TestCase):
    def unresolved(self):
        return {
            "schema_version": 1,
            "family": None,
            "intended_use": None,
            "selection_reference": None,
        }

    def test_no_family_is_inferred_from_static_display(self):
        selection = EngineSelection.from_dict(self.unresolved())
        result = EngineSelectionReport(selection).to_dict()
        self.assertEqual(result["missing_selection"], ["family", "intended_use"])
        self.assertEqual(result["advanced_physics_status"], "BLOCKED")
        self.assertIsNone(result["first_analysis"])
        self.assertIsNone(result["numerical_prediction"])

    def test_partial_user_answers_only_clear_their_own_missing_requirement(self):
        for field, value, remaining in (
            ("family", "gas_turbine", "intended_use"),
            ("intended_use", "Learning with a documented reference", "family"),
        ):
            data = self.unresolved()
            data.update({field: value, "selection_reference": "SYNTHETIC test answer"})
            selection = EngineSelection.from_dict(data)
            self.assertEqual(
                EngineSelectionReport(selection).missing_selection, (remaining,)
            )
            reason = EngineSelectionReport(selection).to_dict()["reason"]
            if remaining == "intended_use":
                self.assertIn("intended use", reason)
                self.assertNotIn("engine family", reason)
            else:
                self.assertIn("engine family", reason)
                self.assertNotIn("intended use", reason)

    def test_all_three_choices_remain_blocked_pending_actual_analysis_scope(self):
        for family in EngineFamily:
            selection = EngineSelection(family, "Reference learning", "SYNTHETIC")
            result = EngineSelectionReport(selection).to_dict()
            self.assertEqual(result["selection_status"], "SELECTED")
            self.assertEqual(result["advanced_physics_status"], "BLOCKED")
            self.assertIsNone(result["numerical_prediction"])
            self.assertEqual(result["physical_validation"], "not_validated")

    def test_no_unsupported_family_schema_extra_fields_or_blank_choice(self):
        base = self.unresolved()
        for key, value in (
            ("schema_version", True),
            ("schema_version", 2),
            ("family", "turbofan"),
            ("family", False),
            ("intended_use", " "),
            ("selection_reference", ""),
            ("operating_rpm", 1000),
        ):
            with self.subTest(key=key, value=value):
                data = copy.deepcopy(base)
                data[key] = value
                with self.assertRaises(ValueError):
                    EngineSelection.from_dict(data)

    def test_choices_require_evidence_and_direct_constructor_validates(self):
        with self.assertRaises(ValueError):
            EngineSelection(EngineFamily.PISTON, None, None)
        with self.assertRaises(ValueError):
            EngineSelection(None, "Aircraft sizing", None)
        with self.assertRaises(ValueError):
            EngineSelection("gas_turbine", None, "SYNTHETIC")
        with self.assertRaises(TypeError):
            EngineSelectionReport(self.unresolved())

    def test_roundtrip_immutable_and_returned_dict_cannot_change_choice(self):
        selection = EngineSelection(EngineFamily.ELECTRIC, None, "SYNTHETIC")
        self.assertEqual(EngineSelection.from_dict(selection.to_dict()), selection)
        data = selection.to_dict()
        data["family"] = "piston_engine"
        self.assertEqual(selection.family, EngineFamily.ELECTRIC)
        with self.assertRaises(FrozenInstanceError):
            selection.family = EngineFamily.PISTON

    def cli(self, source):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "selection.json"
            path.write_bytes(source)
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts/check_engine_requirements.py"),
                    "--selection",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=5,
            )

    def test_actual_cli_returns_blocked_code_and_no_prediction(self):
        result = self.cli(json.dumps(self.unresolved()).encode())
        self.assertEqual(result.returncode, 2, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["selection_status"], "INCOMPLETE")
        self.assertIsNone(data["numerical_prediction"])

    def test_actual_cli_refuses_duplicate_nonfinite_large_and_invalid_encoding(self):
        for source in (
            b'{"schema_version":1,"schema_version":1}',
            b'{"family":NaN}',
            b" " * 16385,
            b"\xff",
        ):
            with self.subTest(source=source[:40]):
                result = self.cli(source)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Engine requirements refused:", result.stderr)
