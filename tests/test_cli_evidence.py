"""Evidence parser/privacy boundaries; protocol fixtures, not a live agent pass."""

import importlib.util
import unittest
from pathlib import Path

source = Path(__file__).resolve().parents[1] / "scripts/check_codex_cli.py"
spec = importlib.util.spec_from_file_location("awb_cli_evidence", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CLIEvidenceTests(unittest.TestCase):
    def test_native_frames_extract_from_actual_mcp_result_shapes(self):
        frame = {
            "command": "measure_object",
            "status": "ok",
            "data": {"dimensions": [200, 1200, 24]},
            "error": None,
            "document_session_id": "fixture",
        }
        self.assertIs(module.native_frame({"structuredContent": frame}), frame)
        import json

        self.assertEqual(
            module.native_frame({"content": [{"text": json.dumps(frame)}]}), frame
        )
        self.assertIsNone(
            module.native_frame({"message": "I changed the wing to1200 mm"})
        )

    def test_retained_error_text_redacts_common_credentials(self):
        safe = module.safe_message(
            "Bearer PRIVATE_TOKEN email=a@example.org sk-abcdefghijklmnop"
        )
        self.assertNotIn("PRIVATE_TOKEN", safe)
        self.assertNotIn("a@example.org", safe)
        self.assertNotIn("sk-abcdefgh", safe)
        self.assertLessEqual(len(module.safe_message("x" * 4000)), 3000)


if __name__ == "__main__":
    unittest.main()
