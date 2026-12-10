# Docked Codex assistant

Open **AeroWorkbench → Codex assistant**, then Connect. The native Qt dock shows
the active document/revision, available signed-in models, prompt input, streamed
reply text, CAD tool activity, concise native results and measured dimensions.
Ctrl+Enter sends; Escape requests Stop when focus is in the assistant. The model
selector and Send are disabled during a turn. A programmatic model change during
work is also rejected. Fields/buttons have accessible names and an explicit tab
order. The assistant and project panel share native dock tabs so both fit the Mac
screen. Switching tabs keeps the conversation usable; explicitly closing the
assistant or deactivating the workbench stops its owned connection asynchronously.
Reopening reuses one dock/timer. Reconnect never replays an old request.

In the redesigned workspace, the default launcher opens an empty managed
project. Open Assistant, choose Connect, type a request and choose Send. Example:

> Create a CFM56-5B cutaway schematic for an A320ceo, then make an independent
> clone. Measure and validate both.

Version0.3.1 exposes actual engine creation/cloning and typed parameter tools.
The 2026-11-18 live gui-03 run created and validated both183-solid engines, with
visible axonometric geometry. Native automated checks also passed independent
clone editing and exact Undo/Redo. A subsequent parts-ui-02 run edited only the clone1734.82→1700mm, explicitly
accepted the real one-time MCP Undo form, verified the exact source transaction
and restored both native dimensions/parameters. See
[evidence](evidence/ui01-engine-assistant01/README.md) and the progress record.

An earlier wing-only demonstration changed1000→1100mm, then hit the old
decline-only MCP form branch; its restoration remains unverified. The new
bounded form implementation is separately tested with protocol fixtures. Do not
retrospectively call the earlier Undo successful or treat a fixture as real
permission-dialog acceptance.

The panel uses installed **FreeCAD27.1.0dev / Python3.13.18 / Qt/PySide6.11.3**
and Codex **0.169.0**, with the prompt15 schema-pinned app-server adapter.
Integration sources are the installed bindings/generated schemas, the
[official app-server protocol](https://learn.chatgpt.com/docs/app-server) and
[Qt's thread/GUI rules](https://doc.qt.io/qtforpython-6/overviews/qtdoc-threads-qobject.html).
All widgets/timers and CAD access remain on the host GUI thread. A bounded
Python worker runs CLI startup, initialization, model/thread/turn requests and
responses to server requests. Reader threads retain protocol events; one owned
50ms GUI timer consumes events/results. The viewport does not wait for model
network calls. Native CAD rebuilds still occupy their required GUI thread.

## Document and revision binding

Send captures the actual document label/name, ephemeral bridge session UUID,
project UUID, geometry revision UUID/number, selected stable object UUIDs and
explicit mm/deg units. These are included in the turn's explicit context and
available in the context label's tooltip. No face-index guesses or implicit
document selection are used. Context capture uses the common dispatcher.

The private bridge latches a turn scope with a per-turn client UUID captured by
the external adapter, absent from model tool arguments. Each CAD request rechecks
this client, active session and canonical revision on the GUI thread. Only a
successful operation from that turn advances its allowed revision. Switching away and back or
manually changing a revision invalidates the entire scope; even freshly obtained
arguments cannot rebind it. Subsequent requests return `turn_context_changed`.
The panel detects changed context and requests interruption. A new user turn
must capture a fresh binding. Outside an assistant connection, existing bridge
contracts continue unchanged. Independent manual/terminal callers remain usable;
their edits invalidate an old assistant turn. Old clients cannot join a newly
bound turn. Simultaneous independent agent turns are not supported.

Stop immediately invalidates further CAD access and sends `turn/interrupt`
asynchronously. The installed start-response/activation race is handled by a
bounded-rate retry of the interruption control, never a replay of CAD/model work.
The UI waits for actual interrupted completion. Native edits check cancellation
between actions and before commit, rolling back a group cancelled at a checkpoint.
A running kernel call cannot be preempted and may have committed before
cancellation is observed. Disconnect/error prevents new
sends, invalidates the binding and stops only the owned child. Native editing
remains available. A new connection starts a fresh ephemeral conversation.

The transcript shows geometry mutation transaction UUIDs and concise summaries.
Undo identifies its original transaction separately. See
[concurrency and failure handling](concurrency.md) for terminal commands, unknown
timeout outcomes and separately labelled simulated/native/live-model evidence.

## Permissions and authentication

Production panel configuration preserves inherited approval/sandbox policy and
does not force the generated-fixture runner's tool-approval mode. The optional
CAD channel remains private and explicitly enabled by Connect. Other discovered
stdio MCP servers/apps/plugins/shell/web/memory sources are disabled per child;
unvalidated configuration shapes fail closed. Global config, trust, login and
auth home are not changed. Authentication remains Codex's supported existing
login; missing auth/policy access is surfaced as an error, not bypassed.

Installed protocol server requests appear inline. Command/file approvals offer
one-time Allow or Decline, respect `availableDecisions`, and never add persistent
session/rule grants. A file change needs its full bounded item preview to enable
Allow. Permission requests show the requested scope and can grant only that
subset for the current turn. User-input questions require explicit typed answers,
with at most8 nonsecret questions. Context is rechecked when Allow is clicked.
Stale requests are declined; unsupported interactive requests return a structured
error. Bounded flat MCP elicitation forms display explicit typed controls. Supported
fields are strings, finite numbers, integers, booleans and bounded choices;
required answers must be supplied before Allow once succeeds. Session/rule
grants are excluded. URL, nested, oversized and unknown form constraints remain
decline-only; custom auth/token collection is not implemented. Pure protocol checks and the actual parts-ui-02 engine edit/one-time Undo form
both pass; their separately labelled evidence is in the progress record.
Oversize previews/events cannot be approved. These limits preserve policy rather
than manufacturing a successful approval.

## Retention and validation

Prompt15 bounds apply: protocol frames1MiB, retained event buffer256/512KiB,
64KiB per retained event, pending protocol requests16. Frames also reject nesting
over64 levels. The assistant worker has8 queued jobs/16 results; overflow closes
the connection. The visible transcript is capped at1000 blocks and65536
characters, including a single unbroken streamed paragraph. It keeps at most32
recent native result frames,4 permission requests and16 bounded file previews.
Dropped/truncated events produce an explicit error requiring reconnect/state
refresh. These are application-retention bounds, not an OS child-memory limit.
No raw protocol/auth stream is written to disk. The dock's transcript is local
and the model conversation is ephemeral for this connection.

Automated native reproduction:

```sh
.venv/bin/python scripts/check_assistant_panel.py \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt16/new-unused-run \
  --evidence docs/evidence/prompt16-live-panel.json
```

The live GUI-API test uses generated geometry and explicit fixture authorization,
measures1000→1100mm, tests Stop while native editing remains possible, rejects a
manual revision change and a document switch, kills the actual app-server child
and verifies CAD editing still works. GUI timer counters are observations, not a
hard real-time promise; the maximum reported gap includes native startup/rebuild.
It does not claim manual mouse/keyboard verification.

The separate `--synthetic-ui` run drives installed-schema permission/malformed
fixtures through actual Qt widgets with a fake worker. It asserts decision
payloads, no automatic answer, stale-grant rejection and transcript limits. It
does not call a real model or approve any real operation. Pure scope/worker tests
run in both developer and embedded Python. Manual Terra observations and exact
acceptance status are recorded separately in `docs/progress.md` and evidence.
