"""Configuration-file checks, not native UI acceptance."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "freecad_ui_profile", Path(__file__).parents[1] / "scripts/freecad_ui_profile.py"
)
profile = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(profile)

ORIGINAL = b"""<?xml version="1.0"?>
<!-- Preserve exact formatting and unrelated settings on restoration. -->
<FCParameters><FCParamGroup Name="Root"><FCParamGroup Name="Unrelated">
<FCText Name="Example">user value &amp; whitespace</FCText>
</FCParamGroup></FCParamGroup></FCParameters>\n"""


class UIProfileFilesTests(unittest.TestCase):
    def test_restore_original_bytes_even_after_host_rewrites_test_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, state, host = (
                root / "user.cfg",
                root / "state",
                root / "absent-host",
            )
            config.write_bytes(ORIGINAL)
            config.chmod(0o640)
            self.assertTrue(profile.prepare(config, state, host)["active"])
            self.assertIn(b"user value &amp; whitespace", config.read_bytes())
            config.write_bytes(b"host saved temporary preferences")
            self.assertTrue(
                profile.restore(config, state, host)["restored_original_hash_verified"]
            )
            self.assertEqual(config.read_bytes(), ORIGINAL)
            self.assertEqual(config.stat().st_mode & 0o777, 0o640)
            self.assertTrue(profile.restore(config, state, host)["already_restored"])

    def test_corrupt_backup_never_overwrites_current_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, state, host = (
                root / "user.cfg",
                root / "state",
                root / "absent-host",
            )
            config.write_bytes(ORIGINAL)
            profile.prepare(config, state, host)
            before = config.read_bytes()
            (state / "original-user.cfg").write_bytes(b"corrupt backup")
            with self.assertRaisesRegex(ValueError, "checksum"):
                profile.restore(config, state, host)
            self.assertEqual(config.read_bytes(), before)

    def test_invalid_input_and_reused_state_preserve_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, state, host = (
                root / "user.cfg",
                root / "state",
                root / "absent-host",
            )
            config.write_bytes(b"not XML")
            with self.assertRaises(profile.ET.ParseError):
                profile.prepare(config, state, host)
            self.assertEqual(config.read_bytes(), b"not XML")
            self.assertFalse(state.exists())
            config.write_bytes(ORIGINAL)
            profile.prepare(config, state, host)
            backup = (state / "original-user.cfg").read_bytes()
            with self.assertRaisesRegex(ValueError, "already used"):
                profile.prepare(config, state, host)
            self.assertEqual((state / "original-user.cfg").read_bytes(), backup)


if __name__ == "__main__":
    unittest.main()
