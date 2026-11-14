# Durable native projects and semantic datums

Prompt 10, 2026-11-15: PASS. Use **Save project**, **Save project as…** and
**Open project…** in AeroWorkbench. The commands call typed SaveProject and
OpenProject through the shared dispatcher. Saving a project writes its native
FCStd and a sibling `<stem>.awb.json`, linked by the native AeroProject's
read-only ManifestFile property. Save As refuses an unrelated existing target.

The [durable fixture](../examples/durable-wing/wing.FCStd), its
[manifest](../examples/durable-wing/wing.awb.json) and
[round-trip record](../examples/durable-wing/round-trip.json) demonstrate the
format. Its optional result pointer deliberately names a missing file; it
contains no solver result.

## Saved data and authority

Manifest schema 1 contains the native filename/SHA256, the full project schema
1 snapshot (parameters, transforms, frames, units, stable component IDs and
geometry revision UUID/number), native solid identities/types/measured dimensions
in mm and volume in mm3, and semantic datum definitions. Native ProjectJSON,
ManifestFile and ReferencesJSON are editor-read-only. Stateless ProjectProxy,
WingProxy and DatumProxy persistence is tested on the installed host.

The **native document is authoritative**, including its project intent and
actual native parameters/geometry, which must agree. The manifest is a derived
saved-snapshot check, never an instruction to overwrite native geometry. Open
rejects disagreement, missing required metadata, unavailable custom proxies,
future schemas and mismatched hashes. It closes only its newly opened document
on failure and preserves a previously open document.
An unknown existing native project proxy is refused rather than replaced during
save or datum setup. A [native admission fixture](evidence/prompt10-proxy-guard.json)
checks this with an illustrative foreign proxy on a real host object.

There is no silent choice between disagreeing sources. From a valid native
snapshot, use Save As to create a new pair while retaining the old files. The
typed SaveProject request also has an explicit repair_manifest=True option for
a missing/stale manifest of the same project. Normal Save does not silently
repair it. Malformed/future manifests and another project's identity are not
overwritten; use a new path. Invalid native parameters/project data still refuse
saving, including during a repair.

Keep both files together when moving a project folder. The native link and
manifest filename are relative basenames; there is no persisted absolute
project directory. Filesystem renaming of the native document is not a supported
pair migration; use Save As. Local optional result pointers use normalized
project-relative paths; traversal, escaping symlinks and absolute paths reject.
Absent optional files yield warnings without preventing CAD editing. Other URI
references are retained without fetching them. No missing result is synthesized.

New/legacy native-only documents remain readable and editable for compatibility;
Save project upgrades them to a linked pair. Strict Open project requires the
manifest. Standard FreeCAD Save/Open do not replace the AeroWorkbench pair
workflow: a native-only save can leave a detectable stale manifest. Linked
documents opened by the native host are verified on first command access.
Successful verification is cached for that open session so unsaved in-memory
edits do not falsely disagree with the saved snapshot. This is not a filesystem
watcher; reopen or explicit Save rechecks the saved pair.

## Atomic sidecar writes and limits

The sidecar writer validates data, writes a temporary file in the same directory,
flushes/fsyncs it, atomically replaces the target and fsyncs the directory. Before
replacing an existing valid manifest, it preserves its exact previous bytes as
`<stem>.awb.json.bak` using the same method. Reads are bounded at 2 MB. Unknown
future data is rejected before attempting interpretation or migration.

Native save occurs **before** the manifest update. The two files are not one
atomic transaction. A failure between them can leave the new native document
and old manifest; that mismatch is reported rather than treated as a successful
save. The last-good manifest is retained, but is not by itself a full native
project backup. A reported failure after replacement/fsync may require inspecting
which whole version is present. No power-loss or physical disk-full trial is
claimed. Recovery/checkpoint instrumentation belongs to prompt 11.

Save operations require the main thread, the same serialization lock, a current
revision, enabled native undo and clean recomputed valid geometry. Changing a
manifest link while redo exists refuses before mutation. Saving does not create
a geometry revision; existing restored-snapshot UUID semantics still apply.

## Semantic dependent geometry

Typed CreateWingDatum participates in ApplyEdits transactions. A WingDatum uses
a stable reference UUID, source wing UUID, an explicit station name
`left_root/mid/tip` or `right_root/mid/tip`, and chord fraction 0..1. It resolves a
point on the nominal chord line in CAD FLU mm, after twist and component transform.
The native point links to its actual source wing and project record and stores
the current source geometry revision UUID. Native dependency recompute updates
it when wing parameters or project revision change.

For the fixture's left tip quarter chord, the independent baseline expectation
is (-30, 500, 0) mm at 1000/200/120. Editing to 1200/240/140 produces
(-35, 600, 0) mm with the same reference/source identities. Deleting a source
wing with a dependent point refuses; deleting and undoing the point restores
its definition, geometry and revision links.

An unknown/ambiguous station, missing/wrong source, foreign-document link,
unrestored proxy or stale/incorrect point geometry raises unresolved_reference.
For example, Face12 is not reinterpreted as a station or reused as an old face
index after an edit. This solves only the declared semantic datum case. It does
not solve arbitrary topological naming or face-signature matching. Datums have
ReferenceId rather than a solid StableId; they are checked as references, not
misreported as closed solids with volume.

## Evidence and reproduction

- 38 core/config/sidecar tests on developer Python 3.13.0 and embedded Python
  3.13.18; GUI-free imports and Ruff checks. Real sidecar file IO tests inject
  replace/fsync failures before replacement, verifying retained head/backup.
- [Sequential native processes](evidence/prompt10-process-roundtrip.json):
  producer exits, fresh process opens/recomputes/edits/undoes, whole project
  folder moves, another fresh process repeats the round trip. Parameters,
  dimensions, identities, proxy types, datum and revision links match the saved
  record. Distinct PIDs and exit codes are recorded.
- [Native rejection cases](evidence/prompt10-rejections.json): missing manifest,
  future manifest schema, conflicting project data, future native project schema
  and removed native metadata refuse while preserving the existing document.
  A [supplemental persisted-reference test](evidence/prompt10-reference-rejection.json)
  also refuses Face12 with unresolved_reference on reopen.
- [Native create/fault checks](evidence/prompt10-create.json): semantic point
  follows parameters, numeric-face fallback refuses without payload/history
  mutation, source deletion is protected, last-good backup is preserved. A
  trusted adapter injection fails the sidecar write after a real native save;
  mismatch detection and explicit native-authoritative repair pass. This is
  labeled fault injection, not a hardware event.
- [Delivered fixture](evidence/prompt10-delivered-fixture.json): fresh native
  validation and datum delete/undo preserve the expected snapshot and disk hash.
- [Native GUI controls, Terra](evidence/prompt10-gui-controls.json): actual
  Save As/Open, edit/undo/redo/Save/reopen, correct current and backup snapshots.
  This GUI reopening was in one process; distinct-process evidence is above.
  The supported temporary UI profile was used, then original preferences were
  restored exactly. The host's default-layout Qt accessibility issue remains.
- Focused native editing and manual-session regressions pass, separately from
  the core tests. No solver, flight or manufacturing validation is claimed.

Run the process sequence in a fresh work directory:

```sh
.venv/bin/python scripts/check_persistence.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd" \
  --work-dir tmp/persistence-reproduction \
  --evidence-dir tmp/persistence-reproduction-evidence
```

The script runs one native process at a time with isolated config files and
checks both exit status and JSON PASS. The native macro is
tests/freecad/persistence.FCMacro; its fixture phase separately checks the
delivered example. Use the [UI profile procedure](acceptance/computer-use-profile.md)
for native Computer Use.

Runtime: FreeCAD 27.1.0dev build 20261110, commit
e140bd89c38a1822d5584348355489cb5515e33a; Python 3.13.18, Qt/PySide 6.11.3 arm64.
The installed native saveAs/openDocument/property-link and FeaturePython
persistence patterns were exercised directly. File dialogs follow official
[QFileDialog](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QFileDialog.html).
Atomic replacement/synchronization follows Python 3.13
[os.replace/fsync](https://docs.python.org/3.13/library/os.html).

Next eligible prompt: 11.
