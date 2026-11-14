# Manual wing parameter editing

Prompt 09, 2026-11-14: PASS for functional manual editing in the documented
[startup UI profile](acceptance/computer-use-profile.md). Actual Apply, one-step
undo/redo, context guards and copied-file edit/undo pass. The default-layout Qt
accessibility crash remains unresolved; the profile prevents host item-view
construction before traversal. See [completed Terra observations](evidence/prompt09-startup-profile-gui.json),
[earlier partial observations](evidence/prompt09-gui-controls.json) and
[sanitized crash frames](evidence/prompt09-gui-native-crash.json).

Select one managed wing, open the AeroWorkbench project dock, and choose
**Load selected wing**. Edit the fields, then choose **Apply**. Typing does not
recompute geometry. One successful Apply submits one typed EditWing action to
the same dispatcher, validations and native transaction used by other callers.
Use **Undo geometry** or **Redo geometry** for that transaction.

| Field | Unit | Software admission bounds |
| --- | --- | --- |
| Full span, root chord, tip chord | mm | 1..100000 |
| Untwisted leading-edge sweep | degrees | -60..60 |
| Dihedral | degrees | -45..45 |
| Tip twist about aircraft +Y at quarter chord | degrees | -30..30 |
| Airfoil | NACA designation | 0012 only |

These bounds are validation limits, not a claim that every combination forms a
valid solid. Every rebuild must pass native geometry checks. See
[wing conventions and sampled coverage](wing.md). The panel displays the stored
parameters, actual CAD X/Y/Z dimensions in mm, geometry revision number and last
Apply command duration. Field values retain round-trip float precision; measured
dimensions are display-rounded. Errors leave the draft available for correction.

Native wing parameter properties are read-only in the ordinary property editor
to keep supported manual edits on the transactional path. Creation and
onDocumentRestored both apply these editor flags. They do not restrict the
FreeCAD Python API. Load refuses parameters that already disagree with the
stored component record; undo unsupported raw property edits before loading.

## Session and history rules

Load binds to the actual open document session, project UUID, wing UUID and
geometry revision UUID. Apply verifies that the same live wing remains selected
in that session. Selection changes, deletion, another document, external edits
or closing/reopening the same file require a new Load. Matching persisted IDs
alone do not authorize a stale editor to modify a reopened file. Document events
also disable Apply when a bound context becomes stale; Apply always checks the
current selection even if no document event occurred.

After undo, reload the selected wing. To start a branch, explicitly check
**Discard redo to start a new branch**; it is enabled only when redo exists.
Otherwise the service rejects the edit without changing history. The native
host can discard redo even on a failed explicitly authorized branch attempt.
See [the transaction policy](transactional-editing.md).

Apply does not fit the view, clear selection or replace the stable parent object.
The live GUI API check found identical camera pose/projection and selected UUIDs
after editing. FreeCAD automatically adjusted only near/far clipping distances;
the check allows that native behavior. No general camera clipping freeze is
claimed.

## Observed evidence

- [Console integration](evidence/prompt09-console.json): actual FreeCAD geometry
  and history with an injected selection provider. Invalid 0/-1/NaN dimensions
  preserve full document payload/history. Grouped 1200/240/140 edits use one undo
  step; undo restores 1000/200/120. Redo and explicit branch behavior pass.
- [GUI API integration](evidence/prompt09-gui-api.json): actual native selection,
  camera, Modified state, transactions, save/reopen/edit and read-only property
  restoration. This is a macro/API run, not observation of panel button clicks.
- Both reject a different selected object, changed revision, switched document,
  reopened session and deleted proxy while preserving full payload/history.
- Initial deleted-proxy testing exposed Name becoming None while the stale
  Python wrapper retained other attributes. The live-object identity guard now
  checks the native document lookup safely. The
  [original failure](evidence/prompt09-stale-selection-initial.json) is retained.
- The first camera assertion compared automatic clipping planes as well as
  pose. [Original diagnostics](evidence/prompt09-camera-initial.json) show the
  unchanged position/orientation/projection and changed near/far planes. The
  corrected check excludes only those two automatic clipping properties.
- On the actual Apple M2 / 8 GiB machine, one forced baseline recompute took
  **502.708 ms** in the console, **576.311 ms** in the GUI API run. Grouped Apply
  took **583.534 ms** and **658.231 ms** respectively, including command checks
  and metadata update. These are individual observations, not a benchmark
  distribution or a general latency guarantee.
- 32 core/config tests pass on developer Python 3.13.0 and host Python 3.13.18; Ruff
  lint/format passes. Host imports remain lazy. No dependency was added.
- Native panel observations on Terra confirm readable controls/layout, baseline
  values/dimensions, the span-0 error and grouped 1200/240/140 Apply. The displayed
  Apply duration was 4084 ms in the initial interactive run, before native
  process failures in Qt Cocoa accessibilitySelectedChildren. Closing the Model
  dock did not produce a completed reliable workaround. Preventing its creation
  at startup then allowed the remaining controls to pass; displayed Apply was
  721 ms. Exact original configuration bytes/mode were restored after quitting.
  The committed FCStd and disposable copy remain byte-identical to the sample.

Runtime: official FreeCAD weekly-2026.11.11, 27.1.0dev commit
e140bd89c38a1822d5584348355489cb5515e33a, Python 3.13.18, Qt/PySide 6.11.3 arm64.
Primary API references reviewed: installed PartDesign/InvoluteGearFeature.py
(onDocumentRestored), Show/SceneDetails/Camera.py (getCamera/setCamera), native
getEditorMode returning ReadOnly, and official Qt
[QFormLayout](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QFormLayout.html) /
[QLineEdit](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QLineEdit.html).

## Required native panel checklist

Status: completed with the supported startup-profile qualification. Ordinary
property-editor ReadOnly flags are covered by the native GUI API check; that
property table is intentionally absent from the Computer Use profile. Use generated
documents and a copy of the committed sample under tmp; discard test edits.
Record actual observations separately from the API runs.

1. Select AeroWorkbench, create a wing and select its tree row. Load selected
   wing. Confirm six numeric fields, units/ranges, NACA 0012 choice, revision 1
   and measured 200 x 1000 x approximately 23.9954 mm are readable and usable.
2. Change full span to 0 and Apply. Confirm a meaningful error, unchanged shape,
   dimensions/revision and no undo entry. Correct the value.
3. Type 1200/240/140 for full span/root/tip without applying. Confirm revision
   and geometry remain unchanged. Apply once. Confirm revision advances once,
   measured X/Y dimensions are 240/1200 mm, wing stays selected and view pose
   remains useful. Confirm the duration display is populated.
4. Undo geometry once. Confirm all three parameters and the old revision are
   restored. Reload, confirm the branch checkbox is enabled. Redo and reload;
   confirm new values return and the checkbox is disabled.
5. Load the wing, clear/change selection, then try Apply. Confirm no wrong
   object changes and a reload/selection error is shown. Repeat after changing
   the active document. Reload intentionally to resume editing.
6. Open a copy of examples/baseline-wing.FCStd after closing its document.
   Select and Load its wing; Apply a valid edit and undo it. Confirm ordinary
   native wing parameter properties are read-only and the panel remains usable.
7. Inspect the dock at the actual display size for clipped controls. Close only
   generated documents, discard their edits and retain the committed fixture.

## Reproduce integration checks

Run tests/freecad/manual.FCMacro with the adopted freecadcmd, empty stdin,
PYTHONDONTWRITEBYTECODE=1, AWB_SOURCE_ROOT, AWB_FIXTURE_DIR and AWB_EVIDENCE_FILE.
Use the GUI binary for the separately labeled GUI API run. Check JSON status;
process exit alone is insufficient. Fresh-process durability belongs to prompt
10 and is not established by this task's same-process close/reopen test.

Next eligible prompt: 10.
