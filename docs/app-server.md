# Application-owned Codex connection

The host-independent `adapters/codex` package owns a local Codex child and speaks
its newline-delimited stdio application protocol. This is separate from both the
CLI terminal UI and the external CAD MCP SDK server. A tool call still travels
through MCP and the private bridge to the serialized FreeCAD GUI thread.

Supported and schema-pinned CLI: **0.169.0**. Consulted the current
[official app-server documentation](https://learn.chatgpt.com/docs/app-server),
installed `codex app-server --help`, and stable generated JSON schemas. Selected
unchanged schemas and SHA256 manifest are in
`integrations/app_server/protocol/codex-0.169.0`. Regenerate with
`codex app-server generate-json-schema --out <temporary-directory>`. The adapter
refuses a different version before starting its child; update the schema pin and
rerun synthetic and live acceptance before accepting an upgrade. Experimental
protocol capability is off. The CLI labels the app-server command experimental.

## Connection and lifecycle

`AppServerClient.start()` checks the version, spawns
`codex app-server --listen stdio://`, sends `initialize`, then `initialized`.
It retains platform/user-agent metadata, not the returned authentication-home
path. `models()` queries the actual signed-in account's list. The live check
selects gpt-6.1-sol only if present. Threads use a read-only sandbox and `never`
approval policy for the bounded inspection check; unsupported interactive server
requests receive a structured error by default. An interactive application may
explicitly enable server-request forwarding and answer using `respond()`.

Start a thread and turn, poll `events.since(sequence)` for assistant deltas/tool
items, and consume `turn/completed` status. Blocking requests belong on an
application worker, never on the FreeCAD GUI thread. Reader/writer locks and
correlated IDs let the event stream continue while requests await replies.
RPC errors retain their numeric code. Malformed streams or child exit fail
pending requests and emit a disconnect event. Transport timeouts have unknown
outcomes; there is no automatic turn or CAD mutation replay.

`turn/start` can reply before the worker is active. In the observed installed
version, interruption immediately after that reply returned “no active turn”.
The live check interrupts after the first actual assistant delta and requires
`turn/completed` with `interrupted`. Interruption is a Codex conversation control;
it cannot preempt an already executing native CAD command or establish rollback.
Refresh native state after any uncertain mutation outcome.

`reconnect(thread_id)` closes the owned child, initializes a new child and sends
`thread/resume` with `excludeTurns=true`. Persistent threads use Codex's supported
session store; the generated check conversation is consequently retained there.
Ephemeral threads must not be offered as resumable across child restarts. Resume
errors, including model-provider mismatch, propagate rather than silently
switching providers or replaying work. Stop closes stdin, waits, then signals only
the process group created for this child if necessary. Host shutdown is separate.

## Scope, authentication and bounds

Use the existing supported ChatGPT login. No auth token is read from its store,
copied to the project, or put in a protocol fixture. No HOME/CODEX_HOME override,
login/logout, persistent config/trust/rule change or policy bypass is performed.

Unlike `exec`, installed app-server has no `--ignore-user-config`. The acceptance
configuration enumerates only MCP server names/types, disables each other server
with per-child overrides and enables the project CAD server. CLI-injected server
entries can be absent from app-server's base configuration; a disabled stdio
entry still needs a valid transport, supplied as the nonexecuting
`/usr/bin/false` command. An empty root map does not clear inherited entries.
The installed `-c` parser splits dotted paths literally; quoted key segments
produce different keys. Unsupported server names or non-stdio inherited
transports fail closed pending revalidation. Apps/plugins/shell/web/memory and
agent spawning are disabled for the acceptance child. No global entries change.

Protocol frames are limited to1 MiB, pending requests to16, retained notifications
to256 /512 KiB, each retained event to64 KiB, stderr to32 chunks of at most4096
characters, and user turn text to65536 UTF-8 bytes. Old events are evicted without
blocking the reader; sequence numbers, dropped count and truncation markers make
loss observable. Consumers must refresh native state after an event gap. This is
bounded retention, not an OS child-memory limit. Named credential fields and
common bearer/key/JWT patterns are redacted before event retention. The default
adapter does not write raw protocol streams to disk.

## Checks and evidence

`tests/fixtures/app_server/synthetic.jsonl` and `fake_server.py` are explicitly
synthetic. Their tests cover frame parsing, malformed/duplicate/nonfinite JSON,
bounded redaction/eviction, actual pipe disconnect and timeout behavior, closed
interactive requests, configuration isolation and a changed-version refusal.
They establish no live account/model/CAD execution.

Run the separate real check against the installed GUI host:

```sh
.venv/bin/python scripts/check_app_server.py \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt15/new-unused-run \
  --evidence docs/evidence/prompt15-live-app-server.json
```

It uses a new generated wing/project, isolated FreeCAD preferences and an empty
temporary Codex working directory. It verifies streamed short conversation,
native CAD inspection/measurement, interruption, structured errors, child restart
and persistent-thread recall. It saves only generated response/tool evidence,
not raw authentication/history streams. Native values, not assistant claims,
establish the geometry check. Prompt15 live acceptance status is recorded in
`docs/progress.md`. The docked application UI is prompt16's separate gate.
