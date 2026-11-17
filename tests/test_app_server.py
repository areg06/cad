"""Recorded synthetic protocol/child checks; not live integration evidence."""

import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.codex.app_server import (
    AppServerClient,
    AppServerError,
    _Connection,
)
from aeroworkbench.adapters.codex.configuration import cad_only_config
from aeroworkbench.adapters.codex.protocol import (
    EventBuffer,
    ProtocolError,
    parse_frame,
)

FIXTURES = Path(__file__).parent / "fixtures/app_server"


class AppServerProtocolTests(unittest.TestCase):
    def test_recorded_synthetic_frames_and_interrupted_completion(self):
        frames = [
            parse_frame(raw)
            for raw in (FIXTURES / "synthetic.jsonl")
            .read_bytes()
            .splitlines(keepends=True)
        ]
        self.assertEqual(
            [kind for kind, _ in frames],
            [
                "response",
                "notification",
                "notification",
                "notification",
                "response",
                "server_request",
            ],
        )
        self.assertEqual(frames[3][1]["params"]["turn"]["status"], "interrupted")
        self.assertEqual(frames[4][1]["error"]["code"], -32601)

    def test_reject_malformed_nonfinite_duplicate_or_oversized_frame(self):
        nested = {}
        for _ in range(65):
            nested = {"child": nested}
        for raw in (
            b"{}",
            b"[]\n",
            b'{"id":true,"result":{}}\n',
            b'{"id":1,"result":NaN}\n',
            b'{"id":1,"id":2,"result":{}}\n',
            b'{"id":1,"result":{},"error":{}}\n',
            b"\xff\n",
            b'{"id":1,"error":"not an error object"}\n',
            b'{"method":"fixture","params":"not an object"}\n',
            (json.dumps({"method": "fixture", "params": nested}) + "\n").encode(),
            b"x" * (1024 * 1024 + 1) + b"\n",
        ):
            with self.subTest(raw=raw[:80]), self.assertRaises(ProtocolError):
                parse_frame(raw)

    def test_event_retention_bounds_and_redacts_named_credentials(self):
        buffer = EventBuffer(max_events=2, max_bytes=1024, event_bytes=512)
        buffer.append(
            {
                "method": "fixture",
                "params": {
                    "access_token": "synthetic-private",
                    "text": "Bearer synthetic-private",
                },
            }
        )
        retained = json.dumps(buffer.since())
        self.assertNotIn("synthetic-private", retained)
        buffer.append({"method": "oversize", "params": {"delta": "x" * 10000}})
        self.assertTrue(buffer.since()[-1][1]["retention_truncated"])
        buffer.append({"method": "last", "params": {}})
        self.assertEqual(buffer.dropped, 1)
        self.assertEqual(len(buffer.since()), 2)
        self.assertLessEqual(buffer.bytes, 1024)
        buffer.append({"method": "transport/disconnected", "params": {}})
        with self.assertRaises(ConnectionError):
            buffer.wait(lambda e: e.get("method") == "missing", timeout=1)

    def test_generated_installed_schema_hashes_unchanged(self):
        directory = Path(__file__).resolve().parents[1] / (
            "integrations/app_server/protocol/codex-0.169.0"
        )
        manifest = json.loads((directory / "manifest.json").read_text())
        for name, sha in manifest["files_sha256"].items():
            self.assertEqual(
                hashlib.sha256((directory / name).read_bytes()).hexdigest(), sha
            )

    def test_new_cli_version_requires_revalidation_before_child_start(self):
        with patch("subprocess.run") as run:
            run.return_value.stdout = "codex-cli 0.170.0"
            client = AppServerClient()
            with self.assertRaises(AppServerError) as raised:
                client.start()
            self.assertEqual(raised.exception.code, "unsupported_version")
            self.assertIsNone(client.connection)

    def test_child_isolation_disables_injected_servers_with_valid_transports(self):
        with patch("subprocess.run") as run:
            run.return_value.stdout = json.dumps(
                [
                    {"name": "other-tool", "transport": {"type": "stdio"}},
                ]
            )
            config = cad_only_config(Path("/synthetic"), Path("/synthetic/endpoint"))
            self.assertFalse(config["mcp_servers.other-tool.enabled"])
            self.assertEqual(config["mcp_servers.other-tool.command"], "/usr/bin/false")
            self.assertTrue(config["mcp_servers.aeroworkbench.enabled"])
            self.assertNotIn(
                "mcp_servers.aeroworkbench.default_tools_approval_mode", config
            )
            run.return_value.stdout = '[{"name":"unsafe.name"}]'
            with self.assertRaises(ValueError):
                cad_only_config(Path("/synthetic"), Path("/synthetic/endpoint"))

    def test_explicit_external_mcp_python_preserves_packaged_server_location(self):
        with patch.dict("os.environ", {"AWB_MCP_PYTHON": sys.executable}):
            with patch("subprocess.run") as run:
                run.return_value.stdout = "[]"
                config = cad_only_config(Path("/installed"), Path("/owned/endpoint"))
        self.assertEqual(config["mcp_servers.aeroworkbench.command"], sys.executable)
        self.assertEqual(
            config["mcp_servers.aeroworkbench.args"][0],
            "/installed/integrations/mcp/server.py",
        )

    def test_invalid_external_mcp_python_refuses_before_any_child(self):
        with patch.dict("os.environ", {"AWB_MCP_PYTHON": "relative/python"}):
            with patch("subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "absolute executable"):
                    cad_only_config(Path("/installed"), Path("/owned/endpoint"))
                run.assert_not_called()


class SyntheticChildTests(unittest.TestCase):
    def setUp(self):
        self.connection = _Connection(
            [sys.executable, str(FIXTURES / "fake_server.py")], None
        )

    def tearDown(self):
        self.connection.close()
        self.assertIsNotNone(self.connection.process.poll())
        self.assertFalse(self.connection.reader.is_alive())

    def test_timeout_no_automatic_replay_and_transport_remains_usable(self):
        with self.assertRaises(AppServerError) as raised:
            self.connection.request("stall", {}, timeout=0.05)
        self.assertEqual(raised.exception.code, "timeout_outcome_unknown")
        self.assertEqual(self.connection.request("echo", {})["stalled_requests"], 1)
        self.assertEqual(len(self.connection.pending), 0)

    def test_invalid_stream_unblocks_pending_request(self):
        with self.assertRaises(AppServerError) as raised:
            self.connection.request("malformed", {}, timeout=2)
        self.assertEqual(raised.exception.code, "disconnected")

    def test_child_exit_unblocks_pending_request(self):
        with self.assertRaises(AppServerError) as raised:
            self.connection.request("exit", {}, timeout=2)
        self.assertEqual(raised.exception.code, "disconnected")

    def test_unhandled_interactive_request_fails_closed(self):
        self.connection.notify("ask")
        _, event = self.connection.events.wait(
            lambda e: e.get("method") == "fixture/response",
            timeout=2,
        )
        self.assertEqual(event["params"]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
