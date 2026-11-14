"""SDK protocol-only tests with an offline bridge, not native CAD evidence."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from mcp import Client

source = Path(__file__).with_name("server.py")
spec = importlib.util.spec_from_file_location("aeroworkbench_mcp_external", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SDKProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_eight_tools_schemas_annotations_and_structured_offline_error(self):
        with tempfile.TemporaryDirectory() as directory:
            async with Client(
                module.build_server(Path(directory) / "missing.json")
            ) as client:
                result = await client.list_tools()
                tools = {t.name: t for t in result.tools}
                self.assertEqual(
                    set(tools),
                    {
                        "get_project_state",
                        "inspect_selection",
                        "create_wing",
                        "set_parameter",
                        "measure_object",
                        "validate_geometry",
                        "export_part",
                        "undo_transaction",
                    },
                )
                self.assertTrue(tools["get_project_state"].annotations.read_only_hint)
                self.assertFalse(tools["create_wing"].annotations.read_only_hint)
                self.assertTrue(tools["undo_transaction"].annotations.destructive_hint)
                for name in (
                    "create_wing",
                    "set_parameter",
                    "export_part",
                    "undo_transaction",
                ):
                    schema = tools[name].input_schema
                    self.assertIn("expected_revision", schema["required"])
                    self.assertIn("document_session_id", schema["required"])
                self.assertIn(
                    "length_unit", tools["create_wing"].input_schema["required"]
                )
                self.assertIn(
                    "angle_unit", tools["create_wing"].input_schema["required"]
                )
                offline = await client.call_tool("get_project_state", {})
                self.assertTrue(offline.is_error)
                self.assertEqual(
                    offline.structured_content["error"]["code"], "bridge_offline"
                )
                invalid = await client.call_tool(
                    "get_project_state", {"expected_revision": "not-a-uuid"}
                )
                self.assertTrue(invalid.is_error)
                invalid = await client.call_tool(
                    "get_project_state", {"timeout_ms": "100"}
                )
                self.assertTrue(invalid.is_error)


if __name__ == "__main__":
    unittest.main()
