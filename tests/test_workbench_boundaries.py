"""Core safety checks, not a substitute for the live workbench GUI gate."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from aeroworkbench.adapters.freecad.dev_install import install_link, remove_link
from aeroworkbench.adapters.freecad.host import ensure_main_thread
from aeroworkbench.adapters.freecad.recipes import RecipeProxy


class WorkbenchBoundaryTests(unittest.TestCase):
    def test_install_remove_reinstall_only_owns_its_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            source, mod = directory / "source", directory / "Mod"
            source.mkdir()
            (source / "InitGui.py").write_text("# fixture\n")
            target = install_link(source, mod)
            self.assertTrue(target.is_symlink())
            self.assertEqual(install_link(source, mod), target)
            self.assertTrue(remove_link(source, mod))
            self.assertFalse(remove_link(source, mod))
            self.assertTrue(install_link(source, mod).is_symlink())
            self.assertTrue((source / "InitGui.py").exists())

    def test_installer_preserves_unowned_workbench(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            source, mod = directory / "source", directory / "Mod"
            source.mkdir()
            (source / "InitGui.py").write_text("# fixture\n")
            existing = mod / "AeroWorkbench"
            existing.mkdir(parents=True)
            sentinel = existing / "user-content.txt"
            sentinel.write_text("preserve")
            with self.assertRaises(FileExistsError):
                install_link(source, mod)
            with self.assertRaises(FileExistsError):
                remove_link(source, mod)
            self.assertEqual(sentinel.read_text(), "preserve")

    def test_worker_cannot_reach_host_operations(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(RuntimeError, "main thread"):
                pool.submit(ensure_main_thread).result(timeout=5)
            with self.assertRaisesRegex(RuntimeError, "main thread"):
                pool.submit(RecipeProxy().execute, None).result(timeout=5)


if __name__ == "__main__":
    unittest.main()
