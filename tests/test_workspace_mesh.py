"""Native mesh navigator/dimension boundary; host-free fixtures, not GUI evidence."""

import math
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from aeroworkbench.adapters.freecad.workspace_document import (
    components,
    selection_dimensions,
)


class NativeMeshWorkspaceTests(unittest.TestCase):
    def test_nonempty_unparented_mesh_joins_native_parts(self):
        mesh = NS(
            Name="Gear",
            Label="Input gear",
            InList=[],
            Mesh=NS(CountFacets=100),
            ViewObject=NS(Visibility=True),
        )
        empty = NS(Name="Empty", InList=[], Mesh=NS(CountFacets=0))
        nested = NS(Name="Nested", InList=[object()], Mesh=NS(CountFacets=10))
        doc = NS(Objects=[mesh, empty, nested], getObject=lambda name: None)
        with (
            patch(
                "aeroworkbench.adapters.freecad.workspace_document.ensure_main_thread"
            ),
            patch(
                "aeroworkbench.adapters.freecad.workspace_document.engine_parts",
                return_value=(),
            ),
        ):
            items = components(doc)
        self.assertEqual(
            [(item.name, item.label, item.visible) for item in items],
            [("Gear", "Input gear", True)],
        )

    def test_mesh_measures_actual_bounds_and_rejects_nonfinite(self):
        box = NS(XLength=80.68, YLength=80.68, ZLength=85)
        mesh = NS(Mesh=NS(CountFacets=100, BoundBox=box))
        self.assertEqual(selection_dimensions([mesh]), (80.68, 80.68, 85))
        box.ZLength = math.nan
        self.assertIsNone(selection_dimensions([mesh]))
        self.assertIsNone(selection_dimensions([]))

    def test_brep_keeps_optimal_bounds_path(self):
        calls = []
        shape = NS(
            isNull=lambda: False,
            optimalBoundingBox=lambda *args: (
                calls.append(args) or NS(XLength=25, YLength=25, ZLength=48)
            ),
        )
        self.assertEqual(selection_dimensions([NS(Shape=shape)]), (25, 25, 48))
        self.assertEqual(calls, [(False, False)])


if __name__ == "__main__":
    unittest.main()
