"""Private routing metadata; no native host or real assistant execution."""

import tempfile
import unittest
from pathlib import Path

from aeroworkbench.adapters.turn_context import read_turn_context, write_turn_context
from aeroworkbench.domain.validation import new_id


class TurnContextTests(unittest.TestCase):
    def test_atomic_turn_replacement_inactive_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "turn.json"
            actor = new_id()
            write_turn_context(path, actor)
            self.assertEqual(read_turn_context(path), actor)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            write_turn_context(path, None)
            with self.assertRaises(ValueError):
                read_turn_context(path)
            replacement = new_id()
            write_turn_context(path, replacement)
            self.assertEqual(read_turn_context(path), replacement)

    def test_untrusted_files_and_noncanonical_actors_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "turn.json"
            write_turn_context(path, new_id())
            link = Path(directory) / "link.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                read_turn_context(link)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                read_turn_context(path)
            path.chmod(0o600)
            for payload in (
                '{"client_id":"invalid"}',
                '{"client_id":null,"extra":1}',
                '{"client_id":null,"client_id":null}',
                "x" * 1025,
            ):
                path.write_text(payload)
                with self.assertRaises(ValueError):
                    read_turn_context(path)
            with self.assertRaises(ValueError):
                write_turn_context(path, "not-a-uuid")
