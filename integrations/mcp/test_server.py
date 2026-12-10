"""SDK protocol-only tests with an offline bridge, not native CAD evidence."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp import Client

source = Path(__file__).with_name("server.py")
spec = importlib.util.spec_from_file_location("aeroworkbench_mcp_external", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SDKProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_engine_inputs_defaults_family_and_unknown_fields_are_bounded(self):
        from aeroworkbench.domain.validation import new_id

        async with Client(module.build_server(Path("/offline"))) as client:
            args = {
                "document_session_id": new_id(),
                "expected_revision": new_id(),
                "parameters": {},
                "length_unit": "mm",
                "angle_unit": "deg",
            }
            with patch.object(module, "call_local") as bridge:
                bridge.return_value = {"status": "ok", "data": {"fixture": True}}
                accepted = await client.call_tool("create_engine_schematic", args)
                self.assertFalse(accepted.is_error)
                sent = bridge.call_args.args[2]
                self.assertEqual(sent["engine_family"], "CFM56-5B")
                self.assertAlmostEqual(sent["parameters"]["fan_diameter_mm"], 1734.82)
                self.assertEqual(sent["parameters"]["shell_sweep_deg"], 270)
                for changed in (
                    {"engine_family": "CFM56-7B"},
                    {"parameters": {"fan_diameter_mm": True}},
                    {"parameters": {"python": "not executable"}},
                    {"length_unit": "m"},
                    {"parameters": {"shell_sweep_deg": 1}},
                ):
                    bridge.reset_mock()
                    rejected = await client.call_tool(
                        "create_engine_schematic", {**args, **changed}
                    )
                    self.assertTrue(rejected.is_error)
                    bridge.assert_not_called()

    async def test_export_formats_settings_are_typed_and_do_not_expose_output_paths(
        self,
    ):
        from aeroworkbench.domain.validation import new_id

        async with Client(module.build_server(Path("/offline"))) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            schema = tools["export_part"].input_schema
            self.assertIn("3mf", schema["properties"]["format"]["enum"])
            self.assertIn("settings", schema["properties"])
            self.assertNotIn("filename", schema["properties"])
            args = {
                "document_session_id": new_id(),
                "expected_revision": new_id(),
                "object_id": new_id(),
                "format": "3mf",
                "length_unit": "mm",
                "settings": {
                    "linear_deflection_mm": 0.05,
                    "angular_deflection_deg": 8.0,
                },
            }
            with patch.object(module, "call_local") as bridge:
                bridge.return_value = {"status": "ok", "data": {"fixture": True}}
                accepted = await client.call_tool("export_part", args)
                self.assertFalse(accepted.is_error)
                settings = bridge.call_args.args[2]["settings"]
                self.assertEqual(settings["linear_deflection_mm"], 0.05)
                self.assertEqual(settings["step_file_unit"], "mm")
                bridge.reset_mock()
                args["settings"] = {"linear_deflection_mm": -1}
                rejected = await client.call_tool("export_part", args)
                self.assertTrue(rejected.is_error)
                bridge.assert_not_called()

    async def test_turn_file_refuses_inactive_and_passes_private_actor(self):
        from aeroworkbench.adapters.turn_context import write_turn_context
        from aeroworkbench.domain.validation import new_id

        with tempfile.TemporaryDirectory() as directory:
            turn = Path(directory) / "turn.json"
            write_turn_context(turn, None)
            async with Client(
                module.build_server(Path(directory) / "offline", turn)
            ) as client:
                with patch.object(module, "call_local") as bridge:
                    inactive = await client.call_tool("get_project_state", {})
                    self.assertEqual(
                        inactive.structured_content["error"]["code"], "turn_inactive"
                    )
                    bridge.assert_not_called()
                    actor = new_id()
                    write_turn_context(turn, actor)
                    bridge.return_value = {"status": "ok", "data": {"fixture": True}}
                    result = await client.call_tool("get_project_state", {})
                    self.assertFalse(result.is_error)
                    self.assertEqual(bridge.call_args.kwargs["client_id"], actor)

    async def test_tools_schemas_annotations_and_structured_offline_error(self):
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
                        "create_engine_schematic",
                        "clone_engine_schematic",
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
                    "create_engine_schematic",
                    "clone_engine_schematic",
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
