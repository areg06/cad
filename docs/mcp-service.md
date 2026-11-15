# Local MCP command service

Prompt 13 exposes eight tools through the official external Python MCP SDK
2.3.0. A private Unix socket connects it to the actual workbench; no SDK or
second Qt is imported into FreeCAD. All native reads and writes execute in one
host-owned GUI-thread queue and share the existing typed dispatcher, stale
revision guards, validation and transaction/Undo infrastructure.

## Tools and contract

| Tool | Behavior | Annotation |
| --- | --- | --- |
| get_project_state | Actual active project, canonical components, measured objects, mm/deg units, revision and live document-session ID | read-only |
| inspect_selection | Actual native GUI selection in that session/revision | read-only |
| create_wing | Validated NACA0012 wing; explicit mm and deg; full span | write, non-idempotent |
| set_parameter | One supported numeric wing parameter with matching mm/deg unit | write, non-idempotent |
| measure_object | Native geometric bounds/solid count/volume in mm and mm³ | read-only |
| validate_geometry | Native validity/topology; closed solids by default | read-only |
| export_part | Verified local STEP/STL/3MF file with typed format settings | filesystem write, non-idempotent |
| undo_transaction | One most-recent managed native geometry transaction | write, destructive hint |

All tool annotations set openWorldHint false. Source type hints and strict
Pydantic fields generate the published input schemas. Wing parameters reject
extra fields and nonfinite values. Session/revision/object identifiers use
canonical UUID patterns; native contracts validate again. There is no arbitrary
Python, shell, arbitrary parameter name or caller-controlled output-path tool.
set_parameter currently supports total_span_mm, root_chord_mm, tip_chord_mm,
sweep_deg, dihedral_deg and twist_deg on managed wings. Mechanical recipes
remain available through their typed/native UI workflows, not guessed MCP fields.

Inspect first without a session ID. Further tools require document_session_id
plus expected_revision; guarded subsequent reads use both. The session changes
when the active native Document instance changes, including close/reopen, even
if a saved project/revision UUID repeats. A document switch cannot silently
redirect an already-bound mutation. Source parameters use the project's aircraft
wing conventions; measured geometry is in declared CAD FLU coordinates.

Results contain version, request_id, document_session_id, command, status, data
and error, plus native transaction_id/summary when applicable. Private wire
version is 2 since prompt18; this is independent of the official MCP/SDK version.
Native responses include observed host_main_thread/host_gui_up fields.
SDK CallToolResult contains the same structured_content and text, with is_error
set for command errors. No mock values substitute for absent geometry. Tool
schemas and actual results are captured in the live evidence file.

## Local channel and lifecycle

The bridge is off initially. **Start command bridge** creates a short random
`/tmp/awb-<uid>-.../cad.sock` with directory 0700/socket 0600, avoiding macOS Unix
socket path limits. A mode 0600 discovery file in the owned mode 0700 app-data
bridge directory identifies its protocol, server UUID, PID and socket. An active
existing owner refuses replacement. Unknown/future/unowned discovery records
refuse, not silently overwrite. Clients check owner, permissions, regular-file/
socket types and protected socket parent. Native peer UID is checked when the
platform exposes getpeereid; filesystem permissions define the local same-user
trust boundary. There is no TCP listener or design upload.

Bridge requests are finite strict UTF-8 JSON, one newline frame per connection,
maximum 65,536 bytes and nesting depth 32. Responses are <=262,144 bytes. Duplicate
keys, malformed UTF-8, NaN/infinite values (including1e999), unknown methods and
envelope fields refuse. Request IDs are canonical UUIDs. The queue holds at most
16 requests, four socket clients and 128 recent IDs for duplicate rejection.
Large state responses fail explicitly rather than return truncated geometry.
These are private bridge bounds; the external stdio protocol is handled by the
pinned SDK and intended for the configured local Codex client. They are not an
OS or cross-process memory cap.

Socket threads handle pure data only. One QTimer polls the bounded queue every
20 ms on the real GUI thread. Even read-only native APIs go through that queue.
CAD calls serialize under the native dispatcher execution guard and shared
mutation lock; reentrant calls return busy. Starting
twice reuses one controller/timer. Stopping, workbench deactivation and application
shutdown stop the timer, cancel pending work, close sockets, join bounded worker
threads, release the native document reference and remove only the owned endpoint.
Unknown files in the private directory are not removed recursively.

timeout_ms defaults to 10000 and is restricted to 100–30000. Expired pending calls
are marked cancelled and skipped before native access; an observed disconnected
queued peer is also skipped, with a final nonblocking liveness check before start.
Running edits check cancellation at safe checkpoints and abort before commit
when observed. Kernel work cannot safely be preempted. timeout_outcome_unknown
means it may have committed: refresh project state before deciding the next
action. No automatic mutation retry occurs. Deadlines and Python scheduling do
not impose a precise kernel execution-time cap.

Prompt18 adds private per-turn client correlation for the app-owned assistant.
Independent manual/terminal clients retain normal revision guards and invalidate
an old turn when editing. Restart bridge/server together for private protocol2.
A validated version1 discovery record can be replaced only after its owner PID
dies; clients still reject version1. See [concurrency and CLI](concurrency.md).

## Digital exports

Since prompt19, saved projects export only under their sibling exports directory;
unsaved projects use a project-specific runtime exports directory. The tool
chooses fresh UUID names and exposes no arbitrary path or overwrite argument.
The application dialog separately confirms overwrites by fingerprint. Files are
limited to16MiB, checked after native writing, not an OS disk quota. Verified
temporary files publish atomically, with immutable hash/revision-linked metadata
ready first. Successful exports/receipts remain under user retention control.

STEP is reimported through the native reader and compared for closed-solid
validity, solid count, dimensions (1e-4 mm) and volume (1e-7 relative/1e-3 mm³).
STEP file units are verified mm/inch while model geometry stays mm. STL is unitless
with coordinates in mm; real3MF declares millimeters. Mesh defaults are0.1mm /
10degrees, configurable with typed bounded settings. Separate parsers check finite
coordinates, degenerate/duplicate triangles, open/non-manifold edges, winding,
closed components and bounds. Meshes remain derived. Self-intersection/physical
fit are unverified; manufacturing_validated is false. See
[settings, atomic publication and limitations](verified-export.md).

## Observed evidence

[Live MCP acceptance](evidence/prompt13-live-mcp.json) used the actual GUI host
PID 7862, FreeCAD 27.1.0dev/Python 3.13.18/Qt 6.11.3, external SDK stdio subprocess
and real SDK Client. It called every tool, created the native wing, changed full
span 1000→1100 mm, measured the result, read actual GUI selection and validated
geometry. Stale revision, wrong unit and wrong live session refused. STEP 474,852
bytes and STL 39,884 bytes match their returned hashes; STEP reimport passes.
One Undo restores the prior revision. Closing the generated document returns a
structured missing_project error.

Two deliberate 600 ms GUI stalls are test controls, not measured CAD timeouts.
During the first, a valid mutation with 100 ms deadline returned
timeout_not_started and never changed the wing/revision. During the second, a
queued raw local caller disconnected; the wing/revision again remained unchanged.
The socket/queue/client are real; only the GUI stall is simulated. Running-job
uncertainty is additionally a protocol state-machine test, not a claimed live
preemption test.

The live host reports one bridge timer after repeated start, no SDK importable
inside embedded FreeCAD, and zero clients/worker references after shutdown.
The socket thread stops, native document reference is released, discovery file
is removed and host exits 0. This uses isolated GUI configuration and native API
test controls, not manual Computer Use. Prompt12's separate Terra control checks
subsequently passed after the user unlocked; see prompt12-unlocked-gui.json.

Host-free tests separately exercise real local socket permissions/cleanup with
fake handlers, duplicate/bounded/deep/nonfinite requests, pending cancellation
and running-job uncertainty. These are protocol-only. The external SDK test
checks all eight schemas/annotations and structured offline/invalid input errors
with no native host. See [installation and reproducible runs](../integrations/mcp/README.md).

## Runtime and Codex verification

SDK dependencies are pinned in integrations/mcp/requirements.lock and installed
only in `.venv-mcp` under developer Python 3.13.0. Official docs and installed
signatures establish MCPServer/tool, ToolAnnotations, CallToolResult, Client and
StdioServerParameters. v2 uses snake_case fields internally and publishes the
protocol's camelCase keys. Old v1 FastMCP snippets were not copied into v2.

Installed Codex 0.169.0 `mcp --help` / `mcp add --help` and official configuration
docs confirm stdio command/args/cwd, environment and startup/tool timeouts.
[Per-process config parse](evidence/prompt13-codex-config.json) exits 0 with the
expected launcher and 40-second tool timeout. No global/project configuration,
credentials or login state was changed, and no model turn is claimed for 13.
Actual agent integration is 14. The example TOML is a reviewable merge snippet.

Primary sources checked before runtime selection:

- [Official Python SDK docs](https://py.sdk.modelcontextprotocol.io/),
  [2.3.0 release](https://pypi.org/project/mcp/2.3.0/) and
  [source](https://github.com/modelcontextprotocol/python-sdk).
- [Tools/annotations](https://py.sdk.modelcontextprotocol.io/servers/tools/),
  [structured output](https://py.sdk.modelcontextprotocol.io/servers/structured-output/)
  and [client transports](https://py.sdk.modelcontextprotocol.io/client/transports/).
- [Official Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).
- Native export/read/optimalBoundingBox APIs verified in installed FreeCAD and
  its [TopoShapePyImp.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/TopoShapePyImp.cpp);
  tessellation API sources are recorded in recovery-diagnostics.md.
