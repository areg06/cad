"""Verify that host availability is never a prerequisite for core imports."""

import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path


class ImportBoundaryTests(unittest.TestCase):
    def test_all_packages_import_when_host_modules_are_forbidden(self):
        source = textwrap.dedent(
            """
            import importlib.abc
            import pkgutil
            import sys

            blocked = {'FreeCAD', 'FreeCADGui', 'Part', 'Sketcher', 'Mesh',
                       'MeshPart', 'PySide', 'PySide2', 'PySide6', 'PyQt5',
                       'PyQt6', 'pivy', 'openvsp', 'vsp', '_vsp',
                       'numpy', 'scipy'}

            class RejectHost(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname.split('.')[0] in blocked:
                        raise AssertionError('Host import attempted: ' + fullname)

            sys.meta_path.insert(0, RejectHost())
            import aeroworkbench
            for item in pkgutil.walk_packages(
                aeroworkbench.__path__, aeroworkbench.__name__ + '.'
            ):
                __import__(item.name)
            assert not blocked.intersection(sys.modules)
            print('all package imports succeeded without host or GUI libraries')
            """
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        completed = subprocess.run(
            [sys.executable, "-S", "-c", source],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("all package imports succeeded", completed.stdout)


if __name__ == "__main__":
    unittest.main()
