import shlex
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.freecad.project_terminals import (
    ProjectTerminals,
    codex_command,
    context_for,
)


class ProjectTerminalTests(unittest.TestCase):
    def test_different_documents_do_not_share_chat_even_with_the_same_label(self):
        manager = ProjectTerminals.__new__(ProjectTerminals)
        manager.documents = []
        a = types.SimpleNamespace(Label="Model", Name="A", FileName="")
        b = types.SimpleNamespace(Label="Model", Name="B", FileName="")
        app = types.SimpleNamespace(ActiveDocument=a)
        with patch.dict(sys.modules, {"FreeCAD": app}):
            first = manager.context()
            app.ActiveDocument = b
            second = manager.context()
            app.ActiveDocument = a
            self.assertEqual(manager.context().key, first.key)
            self.assertNotEqual(first.key, second.key)

    def test_save_as_keeps_chat_and_updates_model_directory(self):
        manager = ProjectTerminals.__new__(ProjectTerminals)
        manager.documents = []
        doc = types.SimpleNamespace(Label="Draft", Name="A", FileName="")
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(
                sys.modules, {"FreeCAD": types.SimpleNamespace(ActiveDocument=doc)}
            ):
                first = manager.context()
                doc.FileName = str(Path(folder) / "saved model.FCStd")
                saved = manager.context()
                self.assertEqual(first.key, saved.key)
                self.assertEqual(saved.directory, Path(folder).resolve())
                self.assertEqual(saved.model_file, str(Path(doc.FileName).resolve()))

    def test_shell_command_roundtrips_project_paths_without_evaluating_them(self):
        with tempfile.TemporaryDirectory(prefix="project ' ") as folder:
            context = context_for(
                "project", "Label", "Doc", str(Path(folder) / "a.FCStd")
            )
            args = codex_command(
                context, Path(folder) / "context $(literal).json", "/opt/codex"
            )
            self.assertEqual(shlex.split(shlex.join(args)), args)
            self.assertEqual(args[args.index("--cd") + 1], str(Path(folder).resolve()))
            self.assertIn("$(literal)", args[-1])


if __name__ == "__main__":
    unittest.main()
