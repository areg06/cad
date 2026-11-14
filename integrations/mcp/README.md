# AeroWorkbench MCP stdio server

Uses official MCP Python SDK 2.3.0 in external Python 3.13.0. Keep it outside
FreeCAD's interpreter; its dependency set is separate from the core and Qt.
The pinned installation measured 50 MiB locally.

```sh
python3 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install -r integrations/mcp/requirements.lock
```

Start FreeCAD and AeroWorkbench, then choose **Start command bridge**. Copy the
private discovery path shown in the project panel. On this installed host it is
`~/Library/Application Support/FreeCAD/v27-1/AeroWorkbench/bridge/endpoint.json`.
Start the server with the external interpreter:

```sh
.venv-mcp/bin/python integrations/mcp/server.py \
  --endpoint "$HOME/Library/Application Support/FreeCAD/v27-1/AeroWorkbench/bridge/endpoint.json"
```

This command speaks MCP over stdin/stdout. Use it as a configured MCP server,
not an interactive terminal. It creates no public HTTP listener. The example
`codex.config.example.toml` shows current Codex command/args/cwd/timeouts. Replace
paths and merge deliberately; do not replace existing user configuration. The
acceptance check parsed equivalent per-process Codex overrides, without writing
global/project settings or invoking a model. Actual Codex agent integration is
the next numbered task.

Call get_project_state first; use the returned document_session_id and geometry
revision UUID for further calls. A changed document/session/revision requires
refresh. Lengths are mm, public angles deg. Do not retry a mutation blindly after
timeout_outcome_unknown: a native operation can have completed. Stop command
bridge or switch away from the workbench to disconnect clients and release the
owned timer/socket. No background service starts automatically.

Reproduce the full live check (GUI host, separate MCP SDK process, SDK client):

```sh
.venv-mcp/bin/python scripts/check_mcp.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecad" \
  --work-dir tmp/mcp-new-run --evidence docs/evidence/prompt13-live-mcp.json
```

Use a new work directory. This test creates and closes its own document using
the native GUI API and isolated configuration; it does not press UI controls or
claim a manual Computer Use pass. Separate protocol-only checks:

```sh
.venv/bin/python -m unittest discover -s tests -q
.venv-mcp/bin/python -m unittest discover -s integrations/mcp -p 'test_*.py' -q
```

See [contracts, limits and live evidence](../../docs/mcp-service.md).
