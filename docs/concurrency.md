# Assistant workflows and concurrent editing

Manual editing, assistant tools and supported terminal edits share the typed
command/validation path. All native dispatcher calls run on the GUI thread under
a nonblocking execution guard. Reads and mutations serialize; a reentrant call
receives `busy` rather than inspecting an intermediate document. The bridge pump
also refuses recursive entry during native progress events. Independent read-only
tools remain available when the host is idle, including after an agent conflict.

Every geometry edit, Undo and Redo request has a canonical `transaction_id` UUID.
For bridge geometry mutations it equals `request_id`. A committed native edit's
Undo label includes that UUID; Undo/Redo results identify the original entry as
`source_transaction_id`. Undo gets its own request UUID while restoring the prior
geometry revision UUID/number. These identities serve different purposes. The
assistant transcript and manual wing editor show the transaction UUID and result
summary. An error/timeout UUID identifies an attempt and does not prove a commit.

## Turn correlation and manual edits

The app-owned assistant binds a private client UUID to each user turn. Its
external MCP adapter captures this value from an owner-only routing file before
dispatch. It is not a model-supplied tool argument or an authentication secret.
The bridge checks this client, active document session and canonical revision.
Only successful edits from that turn advance its binding. Manual or supported
terminal edits invalidate it. An old client cannot enter a newly bound turn even
with refreshed revision arguments. Stop, completion, document closure/switch and
assistant errors also invalidate further turn access. Send a new user turn with
fresh context to continue.

Independent manual/terminal requests carry no assistant client UUID. They retain
session/revision guards and can edit without granting an old agent access. The
private socket protocol is now **2**; there are still eight MCP tools. Prompt19's
optional export settings/3MF are documented in [verified export](verified-export.md).
Restart the host bridge and external MCP process together
on upgrade. Clients reject version 1. The host can replace a validated version 1
discovery record only after its owner PID dies; unknown versions and live owners
remain preserved. Project/manifest formats and the official MCP SDK are unchanged.

## Cancellation and uncertain outcomes

Cancellation is cooperative. Trusted adapter context checks before work, between
grouped actions, after recompute and before commit. Cancellation observed before
commit aborts the whole transaction and restores metadata/geometry/history.
As in the existing branching policy, explicit `discard_redo` authorizes loss of
Redo when native changes start, even if that new branch is later cancelled.
Cancelled Undo/Redo reverses itself and verifies recovery. If recovery fails,
`recovery_failed` requires stopping edits to that document. No callback/code is
accepted in a tool request.

Stop invalidates the turn immediately and requests actual model interruption.
A running kernel call cannot be preempted; the GUI handles clicks only when the
host returns to event processing. Deadline/disconnect also requests cancellation
at the next checkpoint. A mutation might already have committed.
`timeout_not_started` means skipped work; `timeout_outcome_unknown` means inspect
fresh state/measurements once the bridge is idle. Never automatically retry or
assume rollback from a caller timeout. No OCCT execution-time cap or OS memory
limit is implied.

## Supported terminal operations

Start the command bridge, then use the project interpreter and CLI:

```sh
.venv/bin/python scripts/cad_cli.py --endpoint /path/to/endpoint.json state
.venv/bin/python scripts/cad_cli.py --endpoint /path/to/endpoint.json set \
  --session SESSION_UUID --revision REVISION_UUID --object WING_UUID \
  --parameter total_span_mm --value 1160 --unit mm
```

Use actual IDs from `state`; placeholders are not executable values. `measure`
and `undo` require the same session/revision, plus an object UUID for measurement.
`set --discard-redo` explicitly starts a new branch. Output is JSON; errors exit
1. These operations traverse the same bridge, validation and native history as
the UI.

The real terminal is a shell. Uncontrolled scripts/files or separate CAD processes
cannot acquire in-process revision/transaction guarantees by parsing shell output.
Managed reads validate native properties against canonical metadata and reject
detected divergence. Use the supported CLI for tracked edits; recovery/reload may
be necessary after raw changes. There is no arbitrary external-script guarantee.

## Evidence and reproduction

The native harness uses generated geometry. Cancellation callbacks and a 1000 ms
recompute delay are deliberate simulations; host transactions, rollback, PTY,
private socket and deadline are real. Exact snapshots compare native BREP hashes,
object names, metadata and Undo/Redo stacks. The separate actual-model harness
drives create → measure → edit → measure → STEP/STL → Undo → measure, independently
hashing files and reimporting with native readers. It edits manually and closes
the last document while actual model text streams.

Native API harnesses flush deferred view deletion after programmatic closure.
Without this flush the installed host's camera-action timer can access a closing
view and terminate; crashed runs are not accepted. This harness lifecycle detail
does not modify vendor binaries or claim a FreeCAD-internal fix. Manual native
control observations remain separate.

Verified against installed FreeCAD 27.1.0dev build 20261110 and Qt 6.11.3;
primary [camera/view source](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Gui/View3DInventor.cpp)
and [camera command checks](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Gui/CommandView.cpp)
were consulted while diagnosing the observed teardown stack. Qt's documented
[deferred deletion API](https://doc.qt.io/qt-6/qcoreapplication.html#sendPostedEvents)
is exercised in the accepted native harness. No new dependency was introduced.

```sh
.venv/bin/python scripts/check_concurrency.py \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt18/new-native --evidence tmp/prompt18/native.json
.venv/bin/python scripts/check_assistant_panel.py --workflows \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt18/new-model --evidence tmp/prompt18/model.json
```

Use fresh work directories and one native/model job at a time. Acceptance status
and actual evidence are in `docs/progress.md`. Digital export provenance remains
separate from printable-mesh and physical gates.
