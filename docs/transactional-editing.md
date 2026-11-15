# Transactional editing and native history

Prompt18 extends these contracts with transaction UUIDs in native history labels,
source transaction IDs for Undo/Redo, serialized native reads and cancellation at
safe checkpoints. Legacy exact-name history entries remain accepted. The existing
explicit-discard Redo policy still applies. See [concurrency](concurrency.md).

Prompt 06, 2026-11-14: PASS. Prompt 05 passed before this implementation began.

The host-free `BoxDimensions` record validates finite positive mm dimensions in
the software range 0.001..100000. Typed `CreateBox`, `EditBox` and `DeleteObject`
actions form an `ApplyEdits` batch (1..100 actions), requiring an exact project
revision UUID. `Undo` and `Redo` also require an expected revision. The adapter's
`create_dispatcher` composes reads and edits into one command path. GUI Create
sample, Inspect selection, Undo geometry and Redo geometry use that path.

New managed documents initialize metadata/undo support at revision 0. The GUI
sample is now a native parametric `Part::Box` created by one edit batch, revision
1. The original prompt 04 sample builder remains a console/test fixture for
historical compatibility checks; it is no longer the GUI mutation path.

## Native transaction lifecycle

Only the FreeCAD main thread may execute host work. One process-wide lock rejects
reentrant mutations. Reads reject an active document transaction instead of
observing partial changes. Existing application/document transactions, disabled
undo, stale revision or pending recompute reject a mutation before editing.

A batch opens one native transaction, applies its typed actions, recomputes,
checks native object state and valid closed-solid topology, writes the new
project JSON, recomputes/checks again, verifies the stored JSON, then commits.
Box edits assign native Length/Width/Height parameters; no shape-internal edits
are used. Deletion rejects unsupported objects and objects with dependents.
No automatic disk save is performed. Native file persistence is prompt 10;
the persistence step here is the project record stored in the FCStd document.

Any action/recompute/validation/project-record failure aborts the native
transaction. The installed host leaves restored objects Touched after abort:
because admission required a fully recomputed document, purge that introduced
touched state and restore the captured GUI document `Modified` flag. Recovery
errors return `recovery_failed` and must stop further editing of that document.
The acceptance macro compares all uncompressed document payloads and states,
not just the visible shape. Native API docs/probes verified `purgeTouched` and
the writable GUI `Modified` property; these are not invented dirty-state APIs.

## Revision and redo policy

Revision IDs identify **restored snapshots**, not a monotonic event log. Every
successful new edit gets a fresh UUID and number `previous + 1`. Undo/redo restore
the exact previous/next UUID, number, parameters and geometry through the host's
transaction history. Editing after undo creates a fresh UUID even if the display
number matches an abandoned branch. Compare UUIDs, never display numbers, for
staleness. A result for a restored identical snapshot is current again; a result
for a different/abandoned snapshot remains stale. No monotonic history is claimed.

Native FreeCAD discards redo on the first new transaction change, even if that
transaction later aborts. The initial acceptance test caught this behavior;
[original failure evidence](evidence/prompt06-native-redo-behavior.json) is retained.
Ordinary `ApplyEdits` therefore returns `redo_pending` without any mutation when
redo exists. The caller must explicitly use `discard_redo=True` to start a branch.
That flag authorizes losing redo as soon as a native change occurs, including if
the attempted branch later fails; geometry/parameters/revision/dirty-state still
roll back. No redo preservation is promised after explicit discard. Successful
branching and rejection without that flag are both tested. Undo/redo operate only
on the next native entry named `AeroWorkbench: Edit geometry`; arbitrary external
history is not consumed by the service.

## Observed checks

- 20 pure core tests pass on developer Python 3.13.0 and host Python 3.13.18;
  Ruff lint/format pass. New boundaries reject bad units/numeric dimensions,
  unvalidated parameter dictionaries, host names in place of UUIDs, malformed
  revisions and invalid batches. FreeCAD/Qt-free imports still pass.
- [Live console](evidence/prompt06-console.json) and
  [live GUI API](evidence/prompt06-gui-api.json) each run actual native transactions:
  10x20x3 box = 600 mm^3; edit to 12x20x3 = 720 mm^3; grouped second box 2x4x5 =
  40 mm^3. Undo/redo independently verify those dimensions/volumes and object
  count. Delete undo/redo, branch UUID/stale rejection and nested busy rejection
  pass. Tolerances remain 1e-9 mm and 1e-8 mm^3.
- Deliberate missing-object failure after the first dimensional action restores
  full document payload, parameters, geometry, object count, revision, touched
  state and native history. In GUI mode the initially clean Modified flag is
  also preserved. Later dirty-document failures preserve their original flag.
- Injected failures after real recompute, actual null-shape validation, and after
  real project-record assignment all restore the full state. These are explicitly
  adapter fault injections inside a live host transaction, not measured disk-full
  events or mocked CAD passes. A staged disk-save failure is not claimed.
- [Native GUI observation](evidence/prompt06-gui-controls.json): actual toolbar
  Create sample displays the solid/revision 1. Undo geometry removes the solid
  and restores revision 0; Redo geometry visibly restores the solid/revision 1.
  Screenshots were used because the accessibility tree omitted recreated tree
  rows after undo/redo. Generated document was discarded and the app closed.

Reproduce `tests/freecad/editing.FCMacro` with the same isolated config/environment
pattern as [inspection acceptance](inspection-commands.md), setting a separate
AWB_FIXTURE_DIR and AWB_EVIDENCE_FILE. Run `freecadcmd` for console acceptance or
the GUI binary with that macro for the distinct GUI API run. Inspect the written
JSON status; an interpreter exit code alone is insufficient. Native GUI control
observation is separate from a macro/API run.

APIs were checked against installed FreeCAD 27.1.0dev commit
`e140bd89c38a1822d5584348355489cb5515e33a`, primary `Mod/Test/Document.py`
transaction/history examples and live runtime docstrings. `getActiveTransaction`
is application-wide; native `recompute` returns a count, not a success boolean.
No new package or external dependency was introduced.

Limits: current edits target simple boxes/independent managed solids. Profiles,
wings, manual property edits, durable reference recovery, automatic disk saves
and crash recovery are later prompts. A native commit/rollback or undo engine
failure can still require user recovery; the service reports it rather than
claiming success. Project JSON's component schema remains wing-specific; box
parameters live on their typed native objects. Next eligible prompt: 07.
