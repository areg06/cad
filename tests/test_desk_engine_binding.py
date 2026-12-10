import sys
import types
import unittest
from unittest.mock import patch

from aeroworkbench.adapters.freecad import desk_engine
from aeroworkbench.adapters.freecad.workspace_document import document_kind


class DeskEngineBindingTests(unittest.TestCase):
    def document(self, **changes):
        values = {
            "Name": "AeroWorkbenchProject",
            "FileName": "",
            "Objects": [types.SimpleNamespace(Name="AeroProject")],
        }
        return types.SimpleNamespace(**(values | changes))

    def bind(self, doc, key=desk_engine.TARGET_KEY):
        manager = types.SimpleNamespace(context=lambda: types.SimpleNamespace(key=key))
        app = types.SimpleNamespace(ActiveDocument=doc)
        from aeroworkbench.adapters.freecad import project_terminals

        with (
            patch.dict(sys.modules, {"FreeCAD": app}),
            patch.object(project_terminals, "_manager", manager),
            patch.object(desk_engine, "ensure_main_thread"),
        ):
            return desk_engine.bound_empty_document()

    def test_exact_empty_document_is_required(self):
        doc = self.document()
        self.assertIs(self.bind(doc)[0], doc)
        for invalid in (
            self.document(Name="AnotherDocument"),
            self.document(FileName="/tmp/user-model.FCStd"),
            self.document(Objects=[types.SimpleNamespace(Name="NewUserGeometry")]),
        ):
            with self.assertRaises(ValueError):
                self.bind(invalid)
        with self.assertRaises(ValueError):
            self.bind(doc, key="another-project-terminal")

    def test_snapshot_marker_takes_precedence_and_normal_projects_keep_their_kind(self):
        for present, expected in (
            ({"AeroDeskEngine", "AeroProject"}, "printkit"),
            ({"AeroProject"}, "project"),
        ):
            doc = types.SimpleNamespace(getObject=lambda name: name in present)
            # The actual API returns None for missing objects.
            doc.getObject = lambda name: object() if name in present else None
            self.assertEqual(document_kind(doc), expected)
