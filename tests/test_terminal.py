"""Directory boundaries and real POSIX ownership; not native UI evidence."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.freecad.terminal_native import checked_directory
from aeroworkbench.adapters.terminal_processes import hangup_terminal_session


class TerminalBoundaryTests(unittest.TestCase):
    def test_directory_spaces_resolved_without_shell_interpolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "project with spaces and ' quote"
            path.mkdir()
            self.assertEqual(checked_directory(path), path.resolve())
            with self.assertRaises(ValueError):
                checked_directory(path / "missing")
            with self.assertRaises(ValueError):
                checked_directory("invalid\0path")

    @unittest.skipUnless(os.name == "posix", "POSIX session ownership")
    def test_close_signals_owned_session_and_preserves_unrelated_process(self):
        owned = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            start_new_session=True,
        )
        unrelated = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            start_new_session=True,
        )
        try:
            groups = hangup_terminal_session(owned.pid)
            self.assertIn(owned.pid, groups)
            self.assertNotEqual(owned.wait(timeout=3), 0)
            self.assertIsNone(unrelated.poll())
            self.assertEqual(hangup_terminal_session(os.getsid(0)), ())
        finally:
            for process in (owned, unrelated):
                if process.poll() is None:
                    process.terminate()
                process.wait(timeout=3)


if __name__ == "__main__":
    unittest.main()
