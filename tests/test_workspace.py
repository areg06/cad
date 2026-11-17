"""Host-free boundaries; actual native behavior is tested separately in FreeCAD."""

import math
import unittest

from aeroworkbench.adapters.workspace_presenter import (
    ComponentItem,
    grouped_components,
    readable_feedback,
)
from aeroworkbench.domain.reference_editor import ReferenceDimensions


class ReferenceDimensionTests(unittest.TestCase):
    def test_mm_and_degrees_accept_baseline_and_bounded_edges(self):
        self.assertEqual(ReferenceDimensions(2508, 1549.4, 270).length_mm, 2508.0)
        for values in ((2000, 1300, 180), (3000, 1800, 360)):
            self.assertEqual(
                tuple(ReferenceDimensions(*values).__dict__.values()), values
            )

    def test_invalid_numeric_boundary_never_constructs_an_edit(self):
        for axis, invalid in (
            (0, 1999),
            (0, 3001),
            (1, 1299),
            (1, 1801),
            (2, 179),
            (2, 361),
            (0, math.nan),
            (1, math.inf),
            (2, True),
            (0, "2508"),
            (1, 10**400),
        ):
            values = [2508, 1549.4, 270]
            values[axis] = invalid
            with self.subTest(axis=axis, invalid=str(invalid)[:20]):
                with self.assertRaises(ValueError):
                    ReferenceDimensions(*values)


class WorkspacePresenterTests(unittest.TestCase):
    def setUp(self):
        self.items = (
            ComponentItem("HPT01", "Turbine rotor", "hpt", True),
            ComponentItem("FanBlade01", "Fan blade 01", "fan", True),
            ComponentItem("Shaft", "Main shaft", "shaft", False),
            ComponentItem("Other", "Custom bracket", "future-role", True),
        )

    def test_groups_follow_engine_flow_and_preserve_visibility(self):
        groups = grouped_components(self.items)
        self.assertEqual([g[0] for g in groups], ["fan", "hpt", "shaft", "parts"])
        self.assertIs(groups[2][2][0].visible, False)

    def test_search_matches_label_internal_name_or_human_group_case_insensitively(self):
        for query, names in (
            (" FANBLADE01 ", ["FanBlade01"]),
            ("rotor", ["HPT01"]),
            ("high-pressure turbine", ["HPT01"]),
            ("missing", []),
        ):
            with self.subTest(query=query):
                self.assertEqual(
                    [
                        item.name
                        for _, _, items in grouped_components(self.items, query)
                        for item in items
                    ],
                    names,
                )

    def test_errors_stay_actionable_without_raw_result_json(self):
        self.assertEqual(
            readable_feedback(
                '{"status":"error","error":{"message":"Reload dimensions"}}'
            ),
            "Reload dimensions",
        )
        self.assertEqual(readable_feedback("Saved engine.FCStd"), "Saved engine.FCStd")
        self.assertEqual(readable_feedback("x" * 500), "x" * 220)
        self.assertEqual(readable_feedback(""), "Ready")


if __name__ == "__main__":
    unittest.main()
