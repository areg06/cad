# Prompt 13 implementation notes

Status: implemented; live SDK/GUI acceptance passed. See mcp-service.md for actual contracts, evidence and limitations.
Prerequisite 12's editability/geometry gate and subsequent unlocked manual
dialogs passed; the original locked-session limitation is historical.
Prompt18 extends the private wire to version2 and adds client correlation,
transaction summaries and checkpoint cancellation; see concurrency.md.

Verified 2026-11-15: official Python MCP SDK stable 2.3.0 (PyPI, official repo
and v2 docs). Selected external developer Python 3.13.0 in `.venv-mcp`; actual
installation succeeded and is 50 MiB. requirements.lock records all installed
dependencies. No SDK or dependency installed into FreeCAD or the core .venv.
Docs say Python3.11+, wheel metadata >=3.10; chosen3.13 satisfies both. Current
v2 API is MCPServer from mcp.server, not v1 FastMCP. ToolAnnotations field names
and structured output use snake_case. SDK/Client signatures inspected locally.

Primary documentation:

- [Official MCP SDK](https://py.sdk.modelcontextprotocol.io/)
- [Tools/annotations](https://py.sdk.modelcontextprotocol.io/servers/tools/)
- [Structured output](https://py.sdk.modelcontextprotocol.io/servers/structured-output/)
- [Client transports](https://py.sdk.modelcontextprotocol.io/client/transports/)
- [SDK release](https://pypi.org/project/mcp/2.3.0/)
- [Current Codex MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

Installed Codex 0.169.0 CLI help confirms stdio command/args, config -c overrides,
codex mcp add/list/get. Official docs confirm mcp_servers TOML command, args,
cwd, env, startup_timeout_sec and tool_timeout_sec, project config for trusted
projects and shared local client configuration. No user/global configuration
or credentials were read or changed; implementation will deliver a project
example and test using per-process overrides/SDK client first.

Original implementation outline (completed behavior documented in mcp-service.md):

- Eight tools: get_project_state, inspect_selection, create_wing, set_parameter,
  measure_object, validate_geometry, export_part, undo_transaction. Explicit
  units mm/deg; mutations require geometry revision plus live document-session
  UUID. Numeric wing fields only for set_parameter. No arbitrary Python tool.
- External SDK server speaks stdio. Host/core remain standard-library + native
  Qt only. Bridge messages go through a protected Unix socket in a short private
  /tmp directory (macOS socket path limit), with owner-only directory/socket and
  private discovery file under owned app data. No public TCP listener.
- Bounded UTF8 JSON frames with strict fields/method list, duplicate/nonfinite
  rejection, canonical request IDs, request deadlines, small bounded queues,
  bounded concurrent clients and dedup history. Socket workers parse pure data
  only. One owned Qt timer drains the queue on the real host GUI thread; all
  native reads and writes occur there through the common dispatcher.
- Cancellation state has pending/running/done. A deadline/disconnect before
  start cancels and skips CAD; running native work cannot safely be preempted.
  Report timeout outcome unknown and require refreshed state in that case;
  never claim cancellation prevented an already-running mutation.
- Stop closes sockets, cancels queued work, releases worker refs, stops timer
  and removes only owned endpoint files. Explicit bridge enable/disable command;
  no automatic service, solver or SDK loading at workbench startup.
- Typed digital export supports bounded local STEP/STL files under the owned
  output root; exact formats/units, byte/hash provenance and no manufacturing
  claim. Host GUI thread uses source-verified native APIs and soft resource
  admission. Arbitrary output paths are excluded from the MCP surface.
- Protocol-only tests labelled separately. Live harness uses actual GUI host
  and real external SDK Client for inspect, mutation/Undo, rejected stale/unit
  request, closed document, bounded-frame errors, disconnect and simulated GUI
  stall/deadline. Include actual host GUI-thread evidence and exact process exit.

The outstanding manual Computer Use task is optional to the API-based geometry
gate already accepted for12. Resume Terra controls when the user unlocks; do
not infer manual passes from native macros. Keep original preference bytes
preserved/restored as in the prior tasks.
