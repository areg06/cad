# Read-only command service

Prompt 05, 2026-11-14: PASS. Prerequisite prompt 04 passed before this work began.

`commands/inspection.py` contains host-free frozen request/result records, an
inspection port protocol and a transport-independent dispatcher. The FreeCAD
adapter implements the port using the installed host's main thread. The GUI
Inspect selection button now calls the same dispatcher; network/MCP transport is
deferred to prompt 13. No arbitrary Python execution is exposed.

| Request | Result |
| --- | --- |
| `GetProjectState(expected_revision=...)` | Project ID/name, revision ID/number, measured managed objects and explicit unsupported inventory |
| `InspectSelection(expected_revision=...)` | Whole-object measurements for the actual GUI selection; empty/foreign selections are errors |
| `MeasureObject(object_id, expected_revision=...)` | Stored object UUID, host name/type, project/revision, CAD-frame bounds, dimensions, solid count, volume if meaningful, kernel validity and findings |
| `ValidateGeometry(object_id, allow_open_surface=False, expected_revision=...)` | Inspection plus `accepted` and the requested geometric intent |

Revisions are UUIDs, not formatted numbers. Omitting the expected revision reads
the current stored snapshot. A different UUID yields `stale_revision`. Reads
never assign identities to unmanaged objects; inventory reports those explicitly.
Malformed/duplicate stored UUIDs reject the project. A deleted UUID yields
`missing_object`. Unsupported objects yield `unsupported_object_type`.
Other structured errors include `missing_project`, `invalid_project`,
`invalid_selection`, `wrong_thread`, `invalid_request` and sanitized `host_error`.

Dimensions/bounds use mm, volumes use mm^3, bounds use the project's `cad_flu`
frame and include the object's placement. Invalid/null shapes have validity
findings and no volume; a null shape also has no bounds/dimensions. Closed solid
compounds are accepted conservatively only if all faces/edges belong to their
closed solids. Mixed topology, wires and closed shells do not receive a solid
volume. A valid open surface is accepted only with explicit open-surface intent.
Host-invalid and pending-recompute findings prevent validation acceptance even
when an older retained BREP is kernel-valid.
`status=ok` means inspection completed; geometry acceptance is the separate
`accepted` field. No mass or assumed density is reported.

No recompute, transaction, shape change or property assignment occurs in reads.
Worker calls are rejected before reaching native host APIs. The dispatcher logs
only command type, duration in milliseconds and command status through Python
logger `aeroworkbench.commands`; no private prompt/result/name/credential is
logged. Unexpected exception strings are excluded from public errors and logs.

## Evidence and reproduction

- `tests/test_inspection_contracts.py`: host-free validation, structured failure,
  exception redaction/log fields and unsupported-request checks. These use a
  failing port double and are not live geometry evidence.
- [Live console evidence](evidence/prompt05-console.json): actual FreeCAD
  27.1.0dev commit `e140bd89c38a1822d5584348355489cb5515e33a`, Python 3.13.18,
  Qt 6.11.3 arm64. The fixture is 80 x 40 x 6 mm with radius 3/5 mm through holes,
  translated to bounds (10,-15,3)..(90,25,9) mm. Independent oracle:
  `80*40*6 - pi*(3^2+5^2)*6 = 18559.11509866768 mm^3`; measured value matches
  within 1e-8 mm^3. Dimensions/bounds matched the independent values exactly
  (declared dimensional tolerance 1e-9 mm).
- Before/after uncompressed FCStd payload hashes, touched/saved/file state,
  undo/redo counts and object states match. An attached observer recorded zero
  mutation/recompute events during all four reads and error cases. A separately
  dirty document also remained unchanged. Actual invalid open-shell solid,
  null shape, intentional open surface, unsupported/unmanaged object, deleted
  object, empty selection, stale revision and worker-thread rejection pass.
  Console selection is injected; it is not a native GUI selection claim.
- [Live GUI evidence](evidence/prompt05-gui.json): opened the saved fixture,
  selected its real tree row, invoked Inspect selection, observed the measured
  result/UUID and structured empty-selection error. Native Windows menu label
  remained `2 inspection-plate : 1` with no dirty asterisk before/after; Close All
  closed it without a save prompt. No geometry was changed or saved by the GUI.
- All 17 core tests pass on developer Python 3.13.0 and host Python 3.13.18;
  Ruff lint/format pass. The package import boundary still forbids FreeCAD/Qt.

Reproduce the live fixture check from the repository:

```sh
mkdir -p tmp/prompt05
PYTHONDONTWRITEBYTECODE=1 AWB_SOURCE_ROOT="$PWD" \
  AWB_FIXTURE_DIR="$PWD/tmp/prompt05" \
  AWB_EVIDENCE_FILE="$PWD/tmp/prompt05/results.json" \
  "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd" \
  --user-cfg tmp/prompt05/user.cfg --system-cfg tmp/prompt05/system.cfg \
  tests/freecad/inspection.FCMacro < /dev/null
```

The macro's result JSON must say PASS; freecadcmd alone may return exit 0 after a
macro failure. The generated plate is saved only under ignored tmp for GUI QA.

API verification used the installed runtime's own docstrings and primary source
tests: `Part/parttests/TopoShapeTest.py` (shell/solid construction),
`Test/Document.py` (observer callbacks, document dumpContent) and the live probes
for `isNull`, `isValid`, `isClosed`, `Solids`, `Faces`, `Edges`, `BoundBox`,
`Volume`, `isTouched` and `isSaved`. Source/version identity is captured in the
console evidence. No unavailable API was inferred from an online example.

Limitations: kernel validity is not manufacturing or flight validation. This
stage has no mass model, manual-edit revision synchronization (prompt 09), durable
reference recovery or solver results. Revision allocation/undo are prompt 06.
Next eligible prompt: 06.
