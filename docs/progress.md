# AeroWorkbench progress

Record observed evidence, not predicted outcomes. Status meanings:

- `PENDING`: not attempted or not yet verified.
- `PASS`: the task's required completion gate has observed supporting evidence.
- `BLOCKED`: an identified prerequisite prevents required completion.
- `FAIL`: a performed check failed; record the cause and recovery evidence.

Evidence must identify whether a check is a document check, automated core test,
mock integration, live integration, manual observation or physical measurement.
An unrun check remains pending. Preserve earlier results when adding later work.

## Prompt 00 - Establish the project working rules

Date: 2026-11-14 (Asia/Yerevan).

Status: PASS - working rules and project records exist; no later build step
has started.

Authorized scope: prompt 00 only, following the user's confirmation. Reference:
`/Users/aregkhachatryan/Downloads/aviation_cad_codex_prompt_playbook.pdf`, page 5.

### Initial inspection

- The project directory `/Users/aregkhachatryan/Desktop/CAD` was empty,
  including hidden entries, before this task.
- No applicable `AGENTS.md` existed in the project or its ancestor directories.
- `git rev-parse --show-toplevel` found no enclosing Git repository.
- Read the prompt 00 source text before writing these records.

### Changed files

- `AGENTS.md`: project context, working rules, evidence requirements and scope.
- `docs/decisions.md`: accepted working agreement, reported inputs and unknowns.
- `docs/progress.md`: this task's progress and evidence record.

### Completion checks

| Check | Type | Result and evidence |
| --- | --- | --- |
| Required records exist and are readable | Automated document check | PASS: Python `pathlib` read all three files as UTF-8, with headings and final newlines. |
| Working rules cover prompt 00 | Document review and automated coverage check | PASS: compared the records to the extracted page 5 text; assertions confirmed task scope, preservation, documented/versioned APIs, no invented results, units/geometry, GUI-thread mutations, one heavy worker, credentials, evidence labels, failure handling, reporting and restricted external actions. |
| Existing work preserved | Directory inspection | PASS: the initial directory was empty; no existing project files were replaced. |
| No later step started | Automated file inventory | PASS: recursive inventory contained exactly `AGENTS.md`, `docs/decisions.md` and `docs/progress.md`; `.git` was absent. |

The document-check command completed with exit code 0. This is documentation
evidence only; it is not a mock or live application integration test.

### Limitations

This is a documentation gate. Environment versions, live FreeCAD/Codex operation,
application code, GUI behavior, solvers and physical output have not been checked.
No runtime acceptance evidence is claimed.

### Next eligible prompt

01 - Bootstrap scope and repository, when the user instructs that task. Its
full 00-42 progress tracker belongs to prompt 01.

## Sequential build tracker

The user's continuation instruction authorizes each eligible prompt in order.
The prompt 00 entry above is historical; later gates do not change its result.

| Prompt | Task | Status |
| --- | --- | --- |
| 00 | Establish the project working rules | PASS |
| 01 | Bootstrap scope and repository | PASS |
| 02 | Audit and prepare macOS dependencies | PASS |
| 03 | Define units, frames and project schemas | PASS |
| 04 | Create the FreeCAD workbench shell | PASS |
| 05 | Implement read-only inspection commands | PASS |
| 06 | Add transactional editing and undo | PASS |
| 07 | Implement airfoil generation and import | PASS |
| 08 | Build the first parameterized wing | PASS |
| 09 | Connect manual parameter editing | PASS |
| 10 | Make persistence and references durable | PASS |
| 11 | Add recovery and memory instrumentation | PASS |
| 12 | Add mechanical parts and fuselage sections | PASS |
| 13 | Expose the command service through MCP | PASS |
| 14 | Prove direct Codex CLI operation | PASS |
| 15 | Implement the app-server adapter | PASS |
| 16 | Build the assistant panel | PASS |
| 17 | Embed a real terminal | PASS |
| 18 | Test agent edits and concurrency | PASS |
| 19 | Implement verified export | PASS |
| 20 | Split parts and prepare a print trial | PASS |
| 21 | Add realistic rendering | PASS |
| 22 | Verify the CAD, Codex and print release | PASS |
| 23 | Implement the analysis job system | PASS |
| 24 | Integrate isolated airfoil analysis | PASS |
| 25 | Integrate OpenVSP and VSPAERO | PASS |
| 26 | Build comparison and results views | PASS |
| 27 | Create aerodynamic regression benchmarks | PASS |
| 28 | Add a remote-worker option | PASS |
| 29 | Run a reference SU2 case | PASS |
| 30 | Implement the geometry-to-mesh workflow | PASS |
| 31 | Add CFD quality checks and a 3D benchmark | PASS |
| 32 | Integrate structural analysis with a beam | PASS |
| 33 | Add modal and thermal benchmark cases | PASS |
| 34 | Implement assemblies, mass and balance | PASS |
| 35 | Map aerodynamic loads to structures | PASS |
| 36 | Add bounded performance and stability studies | PASS |
| 37 | Build engine display components | PASS |
| 38 | Select and scope the engine physics | PASS |
| 39 | Add bounded parameter sweeps | PASS |
| 40 | Implement constrained design optimization | PASS |
| 41 | Package for macOS and document upgrades | PASS |
| 42 | Audit the integrated application | PASS |

## Prompt 01 - Bootstrap scope and repository

Date: 2026-11-14. Status: PASS.

Changes: local Git repository on `main`, package skeleton, `pyproject.toml`,
Makefile, import boundary test, README, product scope, ADR 0001, continuation
authorization in AGENTS/decisions, and the complete 00-42 tracker.

The package contains no CAD or solver implementation. Host compatibility remains
for prompt 02. Next eligible prompt after this gate: 02.

Prompt 01 evidence:

- PASS (packaging): project-local Python 3.13 virtual environment installed the
  editable pure-Python package and Ruff 0.14.14; no runtime dependencies or solver
  stack were installed.
- PASS (automated core check): `make test PYTHON=.venv/bin/python` ran one
  subprocess import test with site packages disabled and FreeCAD/Qt imports
  forbidden. All package boundaries imported successfully.
- PASS (format/lint): `make lint PYTHON=.venv/bin/python`. An initial import-order
  finding was fixed before the passing rerun.
- PASS (document inventory): all 43 tracker rows, scope, architecture, README and
  separate package boundaries exist.
- Limitation: only Python 3.13 has been exercised; FreeCAD compatibility is
  unverified until prompt 02. Next prompt: 02.

## Prompt 02 - Audit and prepare macOS dependencies

Date: 2026-11-14. Status: PASS - actual host audit and both live smoke checks complete.

- PASS (local environment audit): M2, 8 GiB, macOS 26.5, native arm64 process;
  Python, Git and Codex paths/versions recorded in `docs/environment.md` and
  `docs/evidence/prompt02-host.json`. No Rosetta mismatch in the active tools.
- PASS (live Codex): existing ChatGPT login, CLI 0.169.0, configured model;
  completed ephemeral read-only turn in an isolated temporary directory.
  See `docs/evidence/prompt02-codex-smoke.json`.
- PASS (artifact integrity): official 1.1.4 arm64 image byte count and SHA-256
  match. Final installed app passes deep/strict codesign verification after
  repairing an interrupted copy and preserving its extraneous temporary file
  outside the app bundle. Earlier copy/verification timeouts are resolved.
- PASS (live FreeCAD console): one valid 10 x 20 x 3 mm solid, measured volume
  599.9999999999999 mm3 vs expected 600 mm3, absolute tolerance 1e-8 mm3.
  Embedded Python 3.11.14, Qt/PySide 6.8.3, arm64 and real user app-data path
  captured. Evidence: `docs/evidence/prompt02-freecad-smoke.json`.
- PASS (host compatibility): import boundary test also ran under the bundled
  Python 3.11.14; see `docs/evidence/prompt02-host-core-test.json`.
- UNVERIFIED (GUI): Computer Use access to FreeCAD was not approved. The geometry
  check ran with `GuiUp = false`; it is not a GUI smoke pass.
- No second Qt, solvers, login or paid service installation was performed.

Next eligible prompt after this gate: 03.

## Prompt 03 - Define units, frames and project schemas

Date: 2026-11-14. Status: PASS.

Changed: `domain/validation.py`, `units.py`, `frames.py`, `model.py`, domain package
documentation, `tests/test_domain.py`, README and `docs/units-and-frames.md`.

- PASS (automated pure core): 11 tests total on Python 3.13.0 and the selected
  host Python 3.11.14. Commands: `make test PYTHON=.venv/bin/python` and
  `PYTHONPATH=src ~/Applications/FreeCAD.app/Contents/Resources/bin/python
  -m unittest discover -s tests -v`. Both exited 0.
- Checks cover mm/m and deg/rad known answers, 100 deterministic frame/component
  coordinate round trips, independent 90-degree rotation/sign oracles, exact
  schema/ID/parameter/reference serialization, view independence, stale revision
  references, invalid ranges, NaN/infinities, bad units, unknown/missing fields,
  future schemas, duplicate JSON keys and duplicate component IDs.
- PASS (import boundary): all package modules import with FreeCAD/Qt forbidden.
- PASS (lint/format): `make lint PYTHON=.venv/bin/python`. Initial formatting
  findings were corrected before the passing final check.
- Limitations: no CAD rebuilds, physics/solver adapters, disk persistence or
  transaction/undo allocator yet. Input limits are software bounds, not a verified
  geometry or operating envelope.

Next eligible prompt: 04.

## Prompt 04 - Create the FreeCAD workbench shell

Date: 2026-11-14. Status: BLOCKED on required live GUI observation.

Implemented: `freecad/AeroWorkbench/Init.py`/`InitGui.py`, lazy FreeCAD host,
workbench and dock modules, command icons, developer installation/removal,
worker-thread/installer ownership tests, README and
`docs/acceptance/prompt04-workbench.md`.

- PASS (automated core): 14 tests on developer Python 3.13.0 and host Python
  3.11.14, including GUI-free imports, protected unowned workbenches, reversible
  symlink lifecycle and rejection of worker-thread host operations.
- PASS (static): Ruff lint/format checks across src, tests, scripts and FreeCAD
  entry files. Initial formatting findings were fixed before final checks.
- PASS (live CLI installer): actual host app-data path probed; install, remove
  and reinstall each exited 0. Final developer symlink remains installed.
  Evidence: `docs/evidence/prompt04-installer.json`.
- PASS (live FreeCAD console backend): creates two objects (metadata and a valid
  40 x 20 x 5 mm sample solid), volume 3999.999999999999 mm3 vs 4000 expected,
  revision 0, stable-ID object formatter and version diagnostics. Tolerances:
  1e-8 mm3 volume and 1e-9 mm dimensions. Temporary document closed unsaved.
  Evidence: `docs/evidence/prompt04-console.json`.
- BLOCKED (GUI gate): Computer Use returned "Computer Use was not approved to
  use FreeCAD_1.1.4". Actual workbench load, native selection, panel behavior,
  responsive interactions and absence of duplicate UI elements are unverified.
  No alternate UI automation bypassed that restriction.

The exact clean-session launch, removal/reinstall commands and unverified manual
smoke sequence are in the acceptance report. Native UI observations, either with
approved Computer Use access or recorded manual results, are the remaining
external prerequisite. No prompt 05 work has started.

Next eligible work: finish the prompt 04 GUI gate; prompt 05 follows only after it
passes.

### Prompt 04 continuation - native GUI and utility 44/45

Computer Use access is now available. PASS observations: AeroWorkbench activated;
one command set/menu/dock, expected no-document display and versions; visible
sample creation; real tree selection and stable-ID inspection. The app then
terminated during the selection-clear check. A sanitized macOS crash excerpt
shows SIGSEGV/EXC_BAD_ACCESS in `QMacAccessibilityElement dealloc`. The source of
the remaining blocker is now native host behavior, not permission.

Current status remains BLOCKED. Utilities 44/45 are evaluating the official
weekly-2026.11.11 macOS15-arm64 candidate in isolation, based on matching upstream
reports. See `docs/acceptance/freecad-runtime-upgrade.md` for source links, exact
asset/hash, compatibility checks and rollback. No candidate adoption or prompt 05
implementation is claimed while these checks are pending.

### Prompt 04 final continuation and utility 45 result

Date: 2026-11-14. Status: PASS. This supersedes the earlier permission/native
runtime blockers above; their evidence remains historical.

- PASS (live native GUI, Computer Use): actual activation, no-document status,
  visible sample block, real selected-object UUID inspection, modifier-click
  selection clearing, close/reopen/float/re-dock, ten Part/AeroWorkbench cycles
  with exactly one menu, dock and each command, two create clicks producing
  exactly two documents, clean restarts, absence after uninstall and successful
  reinstall. Generated samples were closed without saving.
- FAIL then PASS (live GUI regression): closing all documents initially left a
  stale project summary. Added one document observer, detached on workbench
  deactivation, with a coalesced single-shot GUI refresh. Repeated the ten cycles
  after this fix; closing the final document now displays No document / Create a
  sample without another command. No recurring timer or background work.
- PASS (utility 45 live compatibility): official weekly-2026.11.11 is FreeCAD
  27.1.0dev, Python 3.13.18, Qt/PySide 6.11.3 arm64. Existing 14 core tests pass;
  600 mm3 box and 4000 mm3 sample checks retain their original tolerances. A
  stable-host FCStd fixture reopens with exact project JSON and stable ID.
- PASS (integrity/install): verified official hash and deep/strict app signature;
  CLI removal/reinstallation uses actual v27-1 app data. Adopted the tested app at
  `~/Applications/FreeCAD-weekly-2026.11.11.app`, retaining stable 1.1.4 and v1-1
  settings. GUI configuration migration copied settings into separate v27-1.
  Python generated 263 added bytecode files inside the candidate while running;
  preserved those outside the signed bundle, then signature verification passed
  again. No vendor resource was changed. Use PYTHONDONTWRITEBYTECODE=1 in CLI checks.
- PASS (static/final core): Ruff lint/format and all 14 tests on candidate Python
  after the panel fix. GUI source API examples and Qt timer docs are recorded in
  the acceptance report.
- Measured snapshot after ten GUI cycles, no documents: RSS 309120 KiB (~302 MiB),
  CPU 1.3%. Disk available 5.9 GiB. This is not a peak/resource envelope benchmark.

Evidence: `docs/evidence/prompt45-candidate-{install,compatibility,core-tests}.json`
and `docs/evidence/prompt04-gui-acceptance.json`. No candidate crash was observed
in this bounded sequence; that does not establish all future GUI stability.
The weekly is a development runtime, not a production packaging selection.

Next eligible prompt: 05 - read-only inspection commands.

## Prompt 05 - Read-only inspection commands

Date: 2026-11-14. Status: PASS.

Changed: typed host-free inspection requests/results/port/dispatcher, read-only
FreeCAD adapter, GUI Inspect selection routed through the dispatcher, contract
tests, live plate-with-holes acceptance macro, evidence and command documentation.

- PASS (core): 17 tests on developer Python 3.13.0 and host Python 3.13.18;
  includes FreeCAD/Qt-free imports, canonical UUID/revision/intent validation,
  structured failures, unexpected exception redaction and minimal log fields.
- PASS (live FreeCAD console): 80 x 40 x 6 mm plate, through holes radii 3 and
  5 mm, world bounds (10,-15,3)..(90,25,9) mm. Independent net-volume oracle and
  measured result both 18559.11509866768 mm3, 1e-8 mm3 tolerance; dimensions
  agree exactly, declared tolerance 1e-9 mm. Unit tags and revision/UUID checked.
- PASS (read-only): before/after uncompressed FCStd payload hashes and touched,
  saved, filename, undo/redo and object states match; zero observed mutation or
  recompute events. Separately dirty document state also remains unchanged.
- PASS (live geometry/errors): real invalid open-shell solid and null shape,
  intentional open surface accepted only when requested, no fictitious surface
  volume/mass, unsupported/unmanaged objects, deleted/missing object, empty
  selection, stale UUID revision and rejected worker-thread call.
- PASS (native GUI): real saved-plate tree selection returns the dispatcher
  result, same stable ID and measurements; empty selection is structured error.
  The native document label is clean before and after; it closes with no save
  dialog. Console-injected selection is recorded separately from this GUI pass.
- PASS (static): Ruff lint/format. Live tests use actual installed host APIs and
  docstrings/source tests; primary runtime commit is recorded in evidence.

Evidence: `docs/evidence/prompt05-console.json`, `prompt05-gui.json`; API contracts,
reproduction and limits: `docs/inspection-commands.md`. No mass, network transport,
manual-edit revision synchronization or physical/engineering acceptance claimed.

Next eligible prompt: 06 - transactional editing and undo.

## Prompt 06 - Transactional editing and undo

Date: 2026-11-14. Status: PASS.

Changed: pure box dimensions and typed create/edit/delete batches, expected UUID
revision, native transaction adapter/shared service composition, GUI sample and
managed undo/redo commands/icons, focused core/live tests and transaction docs.

- PASS (core/static): 20 tests on developer Python 3.13.0 and host Python
  3.13.18, GUI-free imports, strict edit contracts, Ruff lint/format.
- PASS (live console and separate GUI API): creation, dimensional edits, grouped
  undo/redo, deletion undo/redo, stale requests, fresh branch UUID and reentrant
  rejection. Independent box volumes 600, 720, 40, 480 and 1800 mm3 with 1e-8
  mm3 tolerance; dimensions 1e-9 mm tolerance.
- PASS (live rollback): fail after the first action and compare complete native
  payloads, object count, parameters/shapes, metadata revision, touched/GUI
  Modified state and history. Injected failures after actual recompute, invalid
  shape generation and project-record assignment all restore these states.
  Injections are labeled; no disk-full/file-save pass is claimed.
- FAIL then PASS (native redo policy): host abort restores geometry but drops
  pending redo after any new change. Preserved the original failure record.
  New edits now reject pending redo without mutation unless the typed request
  explicitly sets discard_redo=True. Explicit branch attempts permit redo loss
  even if they fail; snapshot geometry/parameters/revision still roll back.
- PASS (native GUI controls): one set of five toolbar commands, transactional
  sample at revision 1, undo visibly removes the solid/restores revision 0,
  redo visibly restores it/revision 1. Screenshot verification resolved stale
  accessibility rows after history operations. Generated sample closed unsaved.

Revision policy: restored snapshot UUIDs/numbers through undo/redo, fresh UUID on
each new edit/branch; display numbers may repeat across branches. Staleness uses
the UUID. No monotonic historical revision allocator is claimed. Native APIs
verified on the installed dev host include transaction methods, application-wide
transaction query, touched-state purge and GUI Modified property.

Evidence: `prompt06-console.json`, `prompt06-gui-api.json`,
`prompt06-gui-controls.json`, `prompt06-native-redo-behavior.json` under
`docs/evidence/`. Contract, reproduction, explicit redo policy and limits are in
`docs/transactional-editing.md`. No automatic on-disk save or arbitrary-shape edit
capability is claimed.

Next eligible prompt: 07 - airfoil generation and import.

## Prompt 07 - Airfoil generation and import

Date: 2026-11-14. Status: PASS.

Changed: pure normalized NACA four-digit generator/importer/provenance records,
main-thread FreeCAD section-wire adapter, original coordinate fixture, focused
core/live checks, documented equation/input format and rendered preview.

- PASS (core/static): 26 tests on developer Python 3.13.0 and host Python
  3.13.18; host-free imports and Ruff lint/format. Exact rational thickness
  oracle .118815 at x=.25, finite-gap oracle .00252, symmetry/camber, normalized
  chord references, cosine spacing, CCW winding, source hashes/points preserved,
  exact duplicate handling, reordered/reversed input and malformed geometry.
- PASS (sampling): sharp 0012 polygon area error against independent continuous
  .081706 integral decreases from 8.3969164795e-5 to 2.0998188561e-5 at 41/81
  points per surface. Sampled maximum thickness uses a declared band rather than
  false exact continuous equality.
- PASS (live FreeCAD shapes): sharp/finite-gap 0012 and imported diamond each
  form a valid closed wire, reproducible BREP, face and single-solid ruled loft.
  Exact diamond expectations: 2400 mm2 face and 560000 mm3 loft; measured loft
  560000.0000000001 mm3. Tolerances 1e-9 mm bounds, 1e-6 mm2 area, 1e-5 mm3 volume.
  This is console geometry evidence, not a native GUI observation.
- PASS (preview): actual polygon coordinates plotted with existing bundled
  matplotlib 3.11.2/Agg; PNG visually inspected for labels/contours and unsmoothed
  import. No document mutation or new dependency installation.

Evidence: `docs/evidence/prompt07-wire.json`; contracts, primary NASA equation
source, supported AWB-AIRFOIL 1 text format, provenance and preview in
`docs/airfoils.md`. Sharp and original finite-gap TE representations are distinct;
neither is claimed printable or flight validated. No aerodynamic results exist.

Next eligible prompt: 08 - first parameterized wing.

## Prompt 08 - First parameterized wing

Date: 2026-11-14. Status: PASS.

Changed: pure wing stations/placement, native recomputable WingProxy/view provider,
typed CreateWing/EditWing and component-record updates, toolbar command,
sample/recipe/generator, focused core/live tests and wing documentation.

- PASS (core/static): 29 tests on Python 3.13.0 and embedded 3.13.18, GUI-free
  imports, independent station/sign/dimension oracles and Ruff checks.
- PASS (live console): 1000 mm full span, root 200/tip 120, one valid solid;
  160000 mm2 projected CAD planform matches independent trapezoid calculation.
  Exact mirrored vertex pairs. Sampled height 23.9953733925 mm; measured volume
  2133055.739160021 mm3.
- PASS (rebuild/history): 1200/240/140 span/root/tip rebuilds with stable parent
  ID/name, matching native/domain parameters and 228000 mm2 planform. Undo/redo,
  save/reopen and forced recompute pass. Zero/negative inputs reject.
- FAIL then PASS (native recovery): real coincident-section loft fails inside
  FeaturePython.execute. Abort left Invalid despite restored BREP. Recovery now
  recomputes restored valid parameters before restoring flags. Full payload,
  parameters/revision/history and GUI Modified-state checks pass.
- PASS (range): 64 live kernel corner cases across the documented moderate
  parameter matrix yield one valid solid. 61.45 s wall time, max RSS 951353344
  bytes (~907 MiB); one workload. No proof of a continuous/wider envelope claimed.
- PASS (native GUI): visible wing, native properties, selection measurements,
  managed undo/redo and delivered sample UUID/reopen. Sample closes without a
  save prompt. Native GUI observations and GUI API runs are separate evidence.

Evidence: prompt08 console, range, GUI API, GUI controls and original rollback
failure JSON under docs/evidence; examples/baseline-wing.FCStd, recipe/manifest;
docs/wing.md. Manual revision synchronization is prompt 09. No flight, solver
or physical manufacturing result is claimed.

Next eligible prompt: 09 - manual parameter editing.

## Prompt 09 - Manual parameter editing

Date: 2026-11-14. Status: BLOCKED at native panel observation; implementation
and focused command/session integration pass. Prompt 08 is complete.

Changed: session-bound WingEditSession and Qt parameter form in the project
dock; shared typed EditWing/ApplyEdits path, grouped Apply, explicit redo branch
checkbox, units/ranges/errors, measured dimensions/revision/timing, read-only
native parameter editors on creation/restoration; native integration macro,
evidence and manual checklist in docs/manual-wing-editing.md. ProjectState now
exposes the component snapshot and native undo/redo counts.

- PASS (core/static): 29 tests on Python 3.13.0 and embedded 3.13.18; lazy host
  imports, Ruff lint/format (38 Python files). No new runtime dependency.
- PASS (live console, injected selection): actual geometry and transactions,
  full document payload/history preserved on invalid 0/-1/NaN, grouped
  1200/240/140 edit, one undo restoring 1000/200/120, redo and explicit branching.
- PASS (live GUI API): real native selection/camera/Modified state, same tests
  plus unchanged camera pose/projection and stable selected UUID. Only native
  automatic clipping distances change. This does not prove panel button wiring
  or visual layout; no Computer Use panel pass is claimed.
- PASS (both native runs): changed object, deleted proxy, revision change,
  active-document switch and close/reopen of the same file reject stale edits
  without document mutation. A newly loaded reopened wing edits successfully.
  Native getEditorMode reports ReadOnly after reopen.
- FAIL then PASS (deleted proxy guard): stale wrappers retained document/UUID
  while Name became None. Check live native lookup/identity and safe Name type;
  the original failure remains in prompt09-stale-selection-initial.json.
- FAIL then PASS (test assertion): exact whole camera text compared automatic
  near/far planes. Diagnostic before/after showed unchanged pose/projection.
  Exclude only those two native clipping properties; preserve original report.
- MEASURED (actual M2 / 8 GiB): baseline forced recompute 502.708 ms console,
  576.311 ms GUI API; complete grouped Apply 583.534 / 658.231 ms. Individual
  observations, not latency guarantees.
- BLOCKED (native visual controls): Computer Use repeatedly returns
  `cgWindowNotFound` selecting the adopted FreeCAD app. Read-only macOS session
  diagnostics explicitly report `CGSSessionScreenIsLocked=Yes`. Resetting the
  Computer Use session does not resolve a locked desktop. No permission change
  or security bypass attempted. Unlock the desktop, then execute the seven-step
  native panel checklist, fix any observed issue and record actual evidence.

Evidence: docs/evidence/prompt09-console.json, prompt09-gui-api.json and retained
initial failure JSON; sanitized UI blocker record. No fresh-process durability,
solver, flight or manufacturing result is claimed. Prompt 10 depends on 09 and
has not started.

Next eligible prompt: finish 09 native panel acceptance, then 10.

### Prompt 09 continuation - unlocked desktop, Terra observations

Status: BLOCKED, with a new native host failure; the locked-screen condition is
resolved. The user requested Terra for Computer Use, now recorded in AGENTS.md.

- PASS (native controls, partial): baseline six fields, units/ranges, NACA 0012,
  revision 1 and measured 200 x 1000 x 23.9954 mm; readable dock and selected wing
  confirmed in a native screenshot after raising the window.
- PASS (native controls, partial): invalid span 0 reports a meaningful bounds
  error with unchanged displayed dimensions/revision. Typing 1200/240/140 does
  not rebuild before Apply. Apply produces revision 2 and measured
  240 x 1200 x 28.7944 mm, preserving visible selection/useful view. Its displayed
  command duration was 4084 ms; this separate observation does not replace the
  earlier API timings or establish a latency distribution.
- FAIL (native host): after an undo click and during another editing attempt,
  processes terminated. Delayed macOS reports confirm EXC_BAD_ACCESS/SIGSEGV in
  Qt 6.11.3's QMacAccessibilityElement accessibilitySelectedChildren, followed
  by native accessibility hierarchy-query frames. No undo/redo panel pass is
  claimed. Transient noWindowsAvailable alone was not treated as crash proof.
- BLOCKED (workaround attempt): closing the Model/property dock through native
  controls did not yield a completed stable test configuration. Native undo,
  redo, stale-context checks and copied-fixture editing remain pending.
- INVESTIGATION: official Qt tracker QTBUG-149612 is Closed/Fixed with fix
  versions 6.8.10, 6.12.1 and 6.13.0 FF. The matching ownership-path defect is a
  candidate explanation, not an independently demonstrated local root cause.
  The current official FreeCAD weekly remains 2026.11.11. Its alternate official
  macOS11-arm64 asset was considered, but the release workflow uses the same
  locked osx-arm64 Qt/PySide 6.11.3 dependencies for both deployment targets.
  Only FreeCAD/QuickLook deployment choices differ. The partial alternate
  download was stopped; no alternate app was installed or executed. This is
  source/build-recipe evidence, not a live probe of that alternate bundle.

Evidence: prompt09-gui-controls.json (partial Terra observations),
prompt09-gui-native-crash.json (sanitized crash frames). Original reports remain
outside the repository. No vendor libraries or security settings were modified.
Prompt 10 remains pending behind the incomplete 09 gate.

Current remaining prerequisite: a viable native UI test environment with the
accessibility defect fixed, followed by the remaining manual checklist and
appropriate host compatibility checks. The official Qt 6.12 schedule currently
targets 6.12.1 for November 17; that schedule is not an available FreeCAD package
or a promised resolution date. The blocked acceptance gate cannot be advanced
solely because the independent console/API checks pass.

### Prompt 09 continuation - startup profile experiment

The user requested continuation. A distinct supported-configuration experiment
is in progress: prevent the host item-view docks from being constructed before
the first native accessibility read. Source review of the exact release's
src/Gui/MainWindow.cpp confirms that Preferences/DockWindows/ComboView,
TreeView and PropertyView Enabled=false skip widget creation. Earlier attempts
closed already-created widgets after accessibility interfaces had been exposed.

The selected host is closed before editing its temporary test preferences.
Original v27-1 user.cfg is backed up byte-for-byte under the ignored
tmp/prompt09/startup-profile directory; state.json records its original hash and
active status. The test also disables the Start page and autoloads AeroWorkbench.
Terra will select wings in the viewport and test the real parameter panel.
No vendor libraries, Qt accessibility implementation or security settings change.
The original preferences must be restored after the host closes, even if the
experiment fails. No new native-control result is claimed yet.

### Prompt 09 completion - supported startup profile

Date: 2026-11-14. Status: PASS for manual editing in the documented native test
profile. The default-layout Qt accessibility defect remains an external host
limitation; the previous failures remain recorded and are not relabeled passed.

- PASS (native controls, Terra): verified no Model/tree/property widgets before
  geometry, selected the actual wing in the viewport, loaded the form, grouped
  1200/240/140 Apply -> revision 2 and measured 240 x 1200 x 28.7944 mm.
- PASS (native history controls): one Undo/reload restores all 1000/200/120
  parameters and revision 1, with unchecked branch checkbox enabled. Redo/reload
  restores the grouped edit/revision 2 and disables that checkbox.
- PASS (native guards): clearing selection then Apply reports Selection changed
  with unchanged displayed revision/dimensions. Switching to a new active
  document disables Apply and requests reload.
- PASS (native copied-file controls): open a disposable baseline FCStd copy,
  viewport-select/load, edit span 1100 -> revision 2 / measured 1100 mm span;
  one Undo/reload restores revision 1 / span 1000. Ordinary native property-editor
  ReadOnly flags remain separately proven by GUI API, not the hidden property
  view in this profile.
- PASS (cleanup/preservation): close all generated documents without saving,
  confirm No document and quit. Restore original user.cfg bytes/mode with its
  verified original hash. Committed FCStd and disposable copy are byte-identical
  to the committed fixture. Profile state is inactive after restoration.
- PASS (file/config and core checks): 32 tests on developer Python 3.13.0 and
  embedded Python 3.13.18, Ruff lint/format (40 Python files). Three new tests
  exercise exact configuration restoration after a simulated host rewrite,
  corrupt-backup refusal, malformed input/reuse and file-mode preservation.
  A live attempt while the GUI was running refused before changing preferences.
- MEASURED (native form): displayed Apply 721 ms in this bounded run. Earlier
  console/GUI API 503-658 ms and default-profile 4084 ms observations remain;
  no benchmark distribution or general latency guarantee is inferred.

Transient capture/rebinding errors occurred and recovered. Native sample of the
still-running process showed the normal event loop; these were distinguished
from the earlier confirmed Qt crashes. File Open succeeded by navigating to the
directory and selecting the file row, rather than treating a disabled Open as
success.

Changed additionally: scripts/freecad_ui_profile.py, tests/test_ui_profile.py,
docs/acceptance/computer-use-profile.md, startup-profile GUI evidence and updated
records. Functional manual edits are now demonstrated reversible, validated and
consistent with regenerated CAD, satisfying prompt 09's gate in this supported
configuration. The host's default item-view accessibility stability is not
claimed. Future Computer Use checks use the documented temporary profile.

Next eligible prompt: 10 - persistence and durable references.

## Prompt 10 - Persistence and durable references

Date: 2026-11-15. Status: PASS. Prerequisite 09 passed in its documented
startup UI profile before this implementation began.

Changed: host-free manifest/semantic-reference schemas and typed SaveProject,
OpenProject/CreateWingDatum contracts; native project/datum proxy persistence,
saved-pair verification, shared service/transaction integration, atomic sidecar
IO with last-good backup, three workbench Save/Save As/Open actions, process
acceptance runner, focused tests, durable FCStd/manifest/round-trip fixture and
docs/persistence.md. Native project data is authoritative; conflicting manifests
are never silently applied to geometry.

- PASS (core/static): 38 tests on developer Python 3.13.0 and embedded 3.13.18;
  GUI-free imports, strict schemas/paths/IDs, semantic known answers and real
  sidecar IO. Ruff lint/format passes 49 Python files and targeted macro checks.
  No third-party runtime dependency added.
- PASS (distinct live native processes): producer PID 3216 saves/exits; PID 3218
  reopens, restores ProjectProxy/WingProxy/DatumProxy, force-recomputes and
  edits/undoes. The entire saved folder moves; PID 3219 repeats successfully.
  Parameters, dimensions, identities, datum/revision links and disk hash match.
  Runner checks exit code and written PASS JSON, one native process at a time.
- PASS (native semantic dependency): left-tip quarter chord changes from
  (-30,500,0) to (-35,600,0) CAD FLU mm when span/root/tip change from
  1000/200/120 to 1200/240/140. Reference and parent IDs persist. Source deletion
  refuses while the point depends on it. Delivered-fixture datum delete/undo
  restores reference, point geometry and revision links.
- PASS (native negative metadata): missing manifest, future manifest/native
  schemas, conflicting project metadata and missing native project content
  refuse while preserving the existing document. A supplemental negative test
  changes persisted semantic definitions to Face12: reopening returns the
  explicit unresolved-reference error instead of using an old face index.
  An illustrative foreign-proxy admission fixture on a real native object also
  refuses without replacing the proxy, changing payload or writing a file.
- PASS (optional results): a deliberately missing project-relative result
  pointer warns but does not block opening/editing. It is labeled metadata only,
  with no solver output or assumed aerodynamic value.
- PASS (fault injection, not hardware): actual native save followed by injected
  sidecar failure retains the old manifest and yields a detected mismatch.
  Explicit native-authoritative repair succeeds. Separate real-file unit tests
  inject replace/fsync failures before replacement and verify retained head and
  valid last-good backup. No power-loss or physical disk-full test is claimed.
- PASS (native GUI controls, Terra): actual Save As creates the pair at
  revision 2; Open restores 1200/240/140. Span 1300 edit/undo/redo works, Save
  preserves revision 3, and Open restores it. Native-file hash matches manifest;
  .bak retains revision 2/span1200. This GUI reopening is same-process; distinct
  process proof is recorded separately above. Temporary profile used, then host
  closed and original preferences restored exactly.
- PASS (focused native regressions): previous editing and manual-session macros
  retain their actual live-console passes after service/validation changes.

Evidence: docs/evidence/prompt10-{create,fresh-reopen,moved-reopen,rejections,
process-roundtrip,reference-rejection,proxy-guard,delivered-fixture,gui-controls,
regressions}.json.
Delivered example: examples/durable-wing/{wing.FCStd,wing.awb.json,round-trip.json}.

Limits: native save and sidecar update are not one cross-file atomic commit;
failure can leave a reported mismatch. Verification is cached per open session,
not a filesystem watcher. Numeric face/edge naming is not solved. Standard host
Save is not the linked-pair workflow. The default-layout Qt accessibility defect
remains; the supported Computer Use profile and Terra are still required.

Next eligible prompt: 11 - recovery and memory instrumentation.

## Prompt 11 - Recovery and memory instrumentation

Date: 2026-11-15. Status: PASS. Prerequisite 10 passed before implementation.

Changed: typed checkpoint/recovery/diagnostic commands; owned native saveCopy
generations and strict recovery records; opt-in GUI autosave/controls with one
reused timer; process-only memory adapter; configurable soft admission and
immutable revision-keyed bounded mesh cache; structured rotating logs;
known-proxy startup registration; interruption recovery helper; native benchmark
runner and focused tests; docs/recovery-diagnostics.md and README/decisions.

- PASS (core/static): 46 tests on developer Python 3.13.0 and host 3.13.18;
  lint/format for 60 Python files plus focused macro lint. Includes real-file
  fault injection, strict settings/schema/hash guards, generation retention,
  admission refusal/error release, LRU byte/count/revision eviction and owned
  log cleanup. File fixtures with fake native bytes are explicitly labelled;
  native recovery evidence is separate below. No third-party runtime dependency.
- PASS (live native, PID 6176): saveCopy preserves complete source payload,
  filename and Undo/Redo counts; an unsaved 1250 mm wing checkpoint recovers to
  a second document. Original remains intact, recovery generation overwrite
  refuses, edit/Undo/Redo/Save As and eight verified reopen/close cycles pass.
  Original delivered fixture bytes remain unchanged.
- PASS (fresh live native, PID 6194): restore the prior process's checkpoint
  with ProjectProxy/WingProxy/DatumProxy, empty FileName, valid closed wing and
  correct 1250 mm parameters. No mock restoration substituted.
- MEASURED (live native benchmark): 24 edits cycling spans 1255–1280 mm,
  root/tip 240/140 mm. Median typed edit 592 ms; detached kernel rebuild 498 ms
  (491–517 ms range). Mesh 39,884 bytes / 796 facets. Edit-loop RSS 598.4–633.4
  MiB; physical footprint 457.0–574.9 MiB. Reopen/close footprint 86.8–92.4 MiB,
  last six 92.27–92.38 MiB. Native Undo reaches 20; three native objects, one
  39,884-byte cache entry and zero active slots after each request. First mesh
  loads MeshPart; immediate repeat is a cache hit. Old revisions release bytes.
  Document closure releases most charged footprint; retained RSS mappings do
  not imply an application object leak. Finite observations, not a global bound.
- PASS (child-process fault injection on a copied real saved pair): exit 71
  after head tempfile fsync and before replace preserves prior valid head.
  A separately corrupted head restores its validated matching .bak. Stale/native
  mismatch and future schemas refuse. Not physical power loss or disk full.
- PASS (Terra native GUI in temporary profile): actual 30 s autosave of span1100
  retains source unsaved star; manual checkpoint span1200; diagnostics before
  and after three Part/Aero cycles show exactly one recovery timer and zero
  active slots. Open recovery creates separate unsaved revision3/span1200;
  Save As creates a new matching native/manifest pair. Host exits; original
  configuration bytes/mode/hash restored and test profile inactive.

Evidence: docs/evidence/prompt11-{benchmark,fresh-recovery,interrupted-sidecar,
runtime-summary,gui-controls,gui-diagnostics}.json. Native reproducible runner:
scripts/check_runtime.py. GUI artifacts remain local under tmp/prompt11 and
the owned app-data recovery directory; no design uploaded or published.

Limits: diagnostics/admission measure only this process; no system-pressure or
precise cross-process/GPU cap. Default job allowance is an estimate. Recovery
retention is per project; incomplete/unknown files are preserved. Snapshot size
is checked after native write, not an OS disk quota. GUI work remains synchronous.
The host default-layout Qt defect remains; supported temporary profile used.

Next eligible prompt: 12 - mechanical parts and fuselage sections.

## Prompt 12 - Mechanical parts and fuselage sections

Date: 2026-11-15. Status: PASS for the stated native geometry/editability gate.
Prerequisite 11 passed. Additional manual dialog checks remain separately
BLOCKED by the locked macOS session; they are not counted as live control passes.

Changed: host-free plate/fuselage/sleeve recipe catalog; project schema 2 with
schema-1 compatibility; CreateRecipe/EditRecipe in shared ApplyEdits; native
constrained sketch and expression graphs using extrusion, revolution, cut,
four-hole pattern, restricted fillet and ruled loft; recipe proxy/view provider,
owned-graph deletion/validation, four workbench commands and bounded edit dialog;
geometry-based bounds for shared inspection; fixtures, tests and recipe docs.

- PASS (core/static): 50 tests on developer Python 3.13.0 and host Python 3.13.18,
  including schema-2 roundtrip/legacy preservation, explicit units/ranges,
  clearance/normal-wall known answers and worker-thread refusal. Ruff lint/format
  for 65 Python files; targeted lint for native macros. Host-free imports forbid
  Sketcher/Part/MeshPart/Qt. No third-party runtime dependency added.
- PASS (distinct native processes): PID 7293 creates all three feature graphs and
  linked pairs; PID 7294 reopens, force-recomputes, edits, Undo/Redo and Save As.
  Graph feature names, expression constraints and stable IDs persist. Recipe
  delete/Undo restores the entire owned graph. Delivered source bytes unchanged.
- MEASURED (plate): 120×80×6 mm, four diameter 6 through holes at 15 mm inset,
  radius 4 vertical corner fillets. OCC volume 56839.0088815692 mm³ agrees with the
  analytic net volume within 1e-5 mm³ / 1e-10 relative test tolerance. Length 140
  gives 66439.0088815692 mm³; existing right-hole constraints drive X 105→125 mm.
- MEASURED (fuselage): explicit (X,radius) stations (0,60),(200,80),(400,60) mm.
  Outer dimensions 400×160×160, inner 400×156×156 mm. At X 100/300, measured radii
  70/68 mm and normal wall 1.99007438042 mm match independent expectations within
  1e-6 mm. Radial wall is 2 mm, not constant normal thickness. Centreline void and
  wall material point tests pass. Wall 3 edit/Undo/Redo remains hollow and valid.
- PASS (revolution supplement): sleeve outer/inner radii 20/15, length 60 mm;
  volume 32986.7228626928 mm³ agrees with pi*(20²-15²)*60; fresh edit to 75 works.
- PASS (native fault injection): missing inner-cut tool produces recompute error,
  not a solid fallback. Native abort restores exact project/parameter document,
  BREP hashes and Undo/Redo counts; regenerated .Map.txt topology metadata differs
  and is explicitly excluded from a byte-identical rollback claim. Restored
  graph, valid hollow geometry and wall measurements rechecked.
- PASS (native GUI API, not manual controls): actual new and reopened delivered
  plate/fuselage render, edit, save a verified new pair, Undo and render again
  (eight states, plus end views). Rendered artifacts visually inspected. Process
  exits 0 through normal main-window closure. Initial missing view provider and
  approximate curved BoundBox failures were fixed. Inspection now excludes
  display triangulation using optimalBoundingBox(False,False); GUI/console pair
  verification agrees within tolerance. An earlier direct QApplication.quit
  harness abort is not counted as a clean pass.
- PASS (focused live regressions): previous native editing and inspection macros;
  persistence producer/fresh reopen/moved reopen/rejections all pass after the
  shared metrology and schema changes.
- BLOCKED (additional Terra manual controls): first plate command reached
  revision 1 but blank viewport before the view-provider fix. macOS then locked;
  Computer Use returned cgWindowNotFound after reset/rebind. No recipe dialog,
  fuselage control or File dialog pass is claimed. Generated test process was
  terminated, original configuration restored exactly, temporary profile
  inactive. Later native GUI API evidence proves the visual/geometry fixes;
  actual manual controls await an unlocked session.

Delivered: examples/recipes/{plate,fuselage,sleeve}.{FCStd,awb.json}, previews and
fixture-checks.json. Evidence: docs/evidence/prompt12-{create,reopen,processes,
gui-api-views,gui-controls,shared-regressions,persistence-regression}.json.
Docs: docs/mechanical-recipes.md; repro runner scripts/check_recipes.py.

Limits: circular ruled stations and fixed topology/count; only declared plate
corner fillets and four-hole pattern. No arbitrary shelling, offset surfaces or
topological naming guarantee. Recipes remain anchored in CAD axes. Digital
geometry checks establish no manufacturing tolerances, strength or airworthiness.
Default-layout Qt accessibility remains unresolved; manual controls use Terra.

Next eligible prompt: 13 - project-owned MCP command service.

## Prompt 13 - Expose the command service through MCP

Date: 2026-11-15. Status: PASS. Prerequisite 12's native geometry/editability gate
passed. Its additional manual dialog tests remain separately blocked by session
lock, without blocking this API-based live workbench gate.

Changed: isolated SDK 2.3.0 stdio server with eight tool schemas/annotations;
protected Unix socket transport, bounded request queue/deadlines/cleanup and
live document-session guards; one GUI-thread host controller and explicit
Start/Stop bridge commands; typed local digital STEP/STL export with measured
provenance; protocol/SDK/live runners, pinned dependencies, Codex config example,
docs/mcp-service.md and integration README. No arbitrary Python/shell/path tool.

- PASS (runtime/source selection): official current MCP SDK 2.3.0 and v2 docs
  checked before choosing external Python 3.13.0. Installed pinned environment
  50 MiB, pip check clean; embedded host reports SDK not importable. SDK is not
  a core/FreeCAD dependency. Installed Codex CLI help and official stdio config
  docs checked; equivalent per-process config parse exits 0. User configuration
  and credentials were neither read nor changed; no model turn claimed yet.
- PASS (core/protocol): 54 tests on developer Python 3.13.0 and host 3.13.18.
  Real private socket IO uses fake handlers and is labelled protocol-only;
  checks permissions, bounded/deep/duplicate/nonfinite frames, queue bounds,
  pending expiry, running-job uncertainty, disconnect and resource cleanup.
  Separate external SDK protocol test checks eight schemas/read-write hints,
  required units/session/revision and structured offline/invalid-input errors.
  Ruff lint/format includes external integration files; native macro checked.
- PASS (live external MCP -> actual GUI workbench, PID 7862): get_project_state,
  create_wing, inspect_selection, set_parameter, measure_object,
  validate_geometry, export_part and undo_transaction all execute through the
  native main thread. New wing span 1000→1100 mm is measured, not mocked;
  stale revision, wrong parameter unit and wrong live document session reject.
  One Undo restores the preceding revision. Closed document reports
  missing_project. Every native response reports actual GUI/main-thread context.
- PASS (live local digital exports): STEP 474852 bytes / STL 39884 bytes; actual
  disk length and SHA256 match results. STEP reimports as a valid closed solid
  with checked bounds/volume. Model mm and STEP-declared/unitless-STL provenance
  explicit; manufacturing_validated=false. Original designs are not uploaded.
- PASS (actual queue with simulated stall): deliberate 600 ms GUI stall lets a
  valid 100 ms queued mutation expire as timeout_not_started; after resuming,
  revision and 1100 mm span are unchanged. A second real queued peer disconnect
  also skips the mutation. Running-job uncertainty is a separate protocol
  state-machine check, not a claimed native preemption test.
- PASS (live lifecycle): repeated Start yields one bridge timer. Stop removes
  discovery, stops socket thread, leaves zero clients/worker references and
  releases native document reference. Generated GUI host closes normally with
  exit 0. Original user preferences untouched; isolated test configuration used.

Evidence: docs/evidence/prompt13-live-mcp.json and prompt13-codex-config.json.
Reproduce: .venv-mcp/bin/python scripts/check_mcp.py with a new work directory.
The first live export attempt found an adapter solid_count field typo; fixed
before the complete accepted run. Earlier failed runs remain under ignored tmp.

Limits: local same-user trust boundary and one active bridge per discovery file;
no public service. Private frame/queue caps do not impose an OS/cross-process
memory cap. No safe preemption of executing CAD work. Large project state can
exceed the explicit response bound and must be reduced; no pagination yet.
set_parameter covers declared wing numbers only. Digital exports establish no
physical print/structural acceptance. Manual Computer Use is not inferred from
the SDK/GUI-API harness. No global Codex configuration or account change.

Next eligible prompt: 14 - integrate the supported Codex client.

### Prompt 12 additional manual controls - unlocked follow-up

Date: 2026-11-15. Status: PASS. The user unlocked the session. Terra verified
visible four-hole/rounded plate, actual recipe defaults and length 120→140 mm,
reopened editor, Undo/Redo and Save As. Fuselage shows an open ring end; actual
station defaults and radial wall 2→3 mm persist in the reopened editor and saved
pair. Independent hashes match both manifests, revision 2. All generated docs
closed, native Quit observed; original preferences restored exactly and profile
inactive. Earlier lock/blank-viewport evidence remains historical and is
superseded by the fixed-source native control pass. Evidence:
docs/evidence/prompt12-unlocked-gui.json. This closes the extra manual gap; prompt
14 remains the next numbered task.

## Prompt 14 - Prove direct Codex CLI operation

Date: 2026-11-15. Status: PASS. Prerequisite 13 passed before the real CLI turn.

Changed: agent-facing docs/cad-tool-guide.md, scoped CLI/evidence runner,
docs/codex-cli.md, parser/privacy checks and sanitized live proof. Extended the
existing generated GUI harness deadline for a model turn; no new CAD transport.

- PASS (scope/flags): installed Codex 0.169.0 and current official docs confirm
  ignore-user-config (auth preserved), ephemeral, per-run -c, JSON events,
  read-only sandbox and skip-git-repo-check. Existing ChatGPT login used without
  credential access. Personal config/auth home/trust/rules remain unchanged;
  no global MCP add/remove. App/plugin/shell/memory sources disabled for the
  one-off test, using one declared CAD server and empty temporary workspace.
- PASS (actual model/CLI/native integration): gpt-6.1-sol through real Codex CLI
  makes 14 actual aeroworkbench MCP calls against live GUI host PID 9953. Captured
  tool events include create_wing, set_parameter, inspect_selection,
  get_project_state, measure_object and undo_transaction. Assistant text is
  not used to establish execution. No other MCP server/tool execution recorded.
- MEASURED (tool-returned geometry): baseline span 1000.0000002 mm and
  volume 2133055.739160021 mm³; span edit 1200.0000002 mm and
  volume 2559666.8869920257 mm³; Undo restores 1000.0000002 mm and
  volume 2133055.739160021 mm³. Kernel bbox tolerance expansion differs from exact
  canonical parameters; independent native state confirms full-span 1000 mm,
  one wing and restored geometry revision 1.
- PASS (real deliberate rejections): unknown UUID returns missing_object;
  total_span_mm with deg returns invalid_request; old geometry UUID returns
  stale_revision. Agent refresh/measurement confirms unchanged 1200 mm after
  rejections, before Undo. These are executed negative calls, not sample text.
- PASS (cleanup/preservation): CLI exit 0 and host exit 0; bridge timer remains1,
  zero clients/worker refs, native document reference released and discovery
  removed. Isolated GUI preferences used; generated document only. No design
  uploaded, exported or published in this task. Only CAD native results/error
  summaries retained, no raw CLI transcript or secrets.
- PASS (focused checks): 56 core/parser/privacy tests on developer 3.13.0 and
  embedded 3.13.18; separate SDK protocol test passes. Ruff lint/format includes
  the CLI runner and external integration; diff checks clean. Parser fixtures
  are explicitly protocol-only, not agent integration proof.

The first local CLI run timed out with zero tool events while the desktop was
unavailable; it is not counted as a pass. The unlocked real startup/auth probe
returned exact READY in 9.4 seconds, then the full live run passed. No auth or
workspace-policy bypass was used. Exact original GUI preferences from Terra's
additional prompt12 controls were also restored; that manual gap is now closed.

Evidence: docs/evidence/prompt14-live-codex.json and prompt14-startup-probe.json.
Reproduce: scripts/check_codex_cli.py with a new work directory. Limitations:
one generated wing/model turn, not a broad agent reliability guarantee; later
embedded UI/cancellation flows remain separate gates. No manufacturing claim.

Next eligible prompt: 15.

## Prompt 15 - Application-owned app-server adapter

Date: 2026-11-15. Status: PASS. Prerequisite14 accepted before implementation.

Changed: host-independent adapters/codex protocol/client/configuration, unchanged
installed0.169.0 generated schemas with hashes, synthetic protocol/pipe fixtures,
separate scripts/check_app_server.py and docs/app-server.md.

- PASS (actual integration): initialized supported stdio app-server with existing
  ChatGPT login, queried five available models and used gpt-6.1-sol. Streamed
  short assistant replies and actual MCP get_project_state/measure_object items
  against live GUI PID12650. Native main-thread measurement is
  200.0000002 ×1000.0000002 ×23.995373592507196 mm, volume
  2133055.739160021 mm³. Independent state confirms inspection made no edit.
- PASS (actual lifecycle): interrupt after first streamed text produces
  interrupted completion; unknown RPC method returns structured error. A new
  child resumes the same persisted thread and recalls synthetic checkword AERO15.
  App-server stops, GUI exits0, one bridge timer, zero workers/clients, released
  document reference and removed endpoint. Isolated preferences, original untouched.
- PASS (synthetic/developer checks):66 tests on developer and embedded Python;
  external SDK protocol test also passes. Parsing malformed/duplicate/nonfinite
  frames, child exit, request timeout/no replay, bounded retention/redaction,
  disabled interactive requests and changed-version refusal are synthetic only.
  Ruff lint/format80 Python files and diff check pass.

Initial attempts found disabled CLI-injected MCP entries need a transport even
when absent from app-server's base config; per-child disabled /usr/bin/false
entries fix this without changing global configuration. A first immediate
interrupt returned no-active-turn: start replies can precede activation; the
accepted check interrupts actual streaming. Failed attempts retained under tmp.
The adapter rejects unsupported CLI versions and unusual/non-stdio inherited
server configuration pending revalidation. Event gaps/truncation are explicit;
no automatic mutation replay, native preemption or OS memory-cap claim. Persistent
toy conversation stays in supported Codex session storage; no credentials copied.
Manual assistant-panel controls remain prompt16's separate gate.

Evidence: docs/evidence/prompt15-live-app-server.json. Reproduce with the separate
live runner and a fresh work directory. Next eligible prompt:16.

## Prompt 16 - Docked asynchronous assistant

Date: 2026-11-15. Status: PASS. Prerequisite15 passed before implementation.

Changed: native assistant dock/workbench command, bounded request worker,
host-independent turn scope/approval decisions, bridge scope enforcement,
installed approval schemas, automated/synthetic/manual harnesses and
docs/assistant-panel.md. Original global preferences restored with exact hash.

- PASS (live GUI-API/model/native): PID13581 panel streams actual CAD calls,
  measures1000.0000002mm, edits span1100mm, then measures1100.0000002mm. Native
  measurements/results appear in the transcript. Own bridge edits advance the
  allowed revision; changing model while running is rejected. Stop after text
  streaming gives interrupted completion while direct native editing succeeds.
- PASS (native context/lifecycle): manual edit invalidates the turn, including
  a deliberately constructed fresh-argument native request; document switch
  rejects access to the new unchanged project. Both interrupt. Actual child
  termination surfaces an error, disables Send and leaves native editing usable.
  Generated final span1160mm reflects explicit harness edits.2861 GUI/1161 panel
  timer ticks observed; maximum1.873s gap includes startup/native rebuilding,
  not a strict real-time latency claim. Automated host exit0.
- PASS (Terra actual native controls): production permission defaults, actual
  measured span1000→1200mm and valid-solid results displayed; manual Load selected
  wing works afterward. An initial stacked-dock clipping bug was observed and
  fixed with native dock tabs. Fresh session confirms all input/Send/Stop controls
  visible; PANEL_READY reply, numbered text streamed through163 then actual Stop
  produces interrupted completion. Close/reopen/reconnect returns Idle with one
  dock/one timer. Normal window close, bridge endpoints removed and exact original
  preferences restored. First no-text Stop is recorded separately, not streaming proof.
- PASS (synthetic checks, separately labelled): actual Qt widgets with fake
  worker require explicit approval/answers, respect available decisions, limit
  grants to request/turn, refuse missing file previews/stale grants, reject malformed
  events and bound a single paragraph to65536 characters. Pure scope/worker tests
  and protocol/version/privacy tests total72; embedded Python and external SDK
  check also pass. Lint/format86 Python files, macro lint and diff checks pass.

Evidence: docs/evidence/prompt16-live-panel.json, prompt16-synthetic-ui.json and
prompt16-manual-ui.json. Initial revision-access and harness session-argument
errors were fixed; failed attempts remain in tmp. CUA initially launched a second
Start-only app; LaunchServices relaunch resolved binding, without personal edits.

Limits: only one assistant turn owns the shared private bridge. Stop prevents
further queued access but cannot preempt an executing native command. The UI
preserves configured sandbox/approval policy; generated automation explicitly
authorizes its fixture. Generic structured MCP forms support Decline only; secret
input/auth collection and persistent grants are not implemented. Event loss or
malformed streams require reconnect and fresh state; no automatic work replay.
Retention bounds are not OS process-memory limits. Next eligible prompt:17.

## Prompt 17 - Real embedded native terminal

Date: 2026-11-15. Status: PASS. Prerequisite16 accepted before the dependency spike.

Changed: native QTermWidget2.5.0 source/C-ABI build, optional local dependency
installer, host terminal dock/command, POSIX owned-session cleanup, native
spike/acceptance/manual harnesses, dependency register, README and docs/terminal.md.
No extra Qt/PySide runtime or WebEngine is installed into the host.

- PASS (dependency/build): precompiled PySide terminal wheel cannot load this
  conda-style Qt layout/ABI; bundled WebEngine stubs also fail actual import for
  missing underlying libraries. These rejected candidates are explicit. Built
  maintained QTermWidget2.5.0 against matching SDK headers and existing host
  Qt6.11.3/moc/uic with one compiler:24.16s, measured peak RSS257163264 bytes.
  Optional ~800KiB output/resources live under ignored .deps; pinned source/SDK
  hashes and loader binary/source guards make the local build reviewable.
- PASS (actual GUI-API/PTY): final host PID18947 allocates a real tty, executes
  shell/Codex0.169 version, edits input with DEL, runs fullscreen vi, resizes
  columns85→105 with actual stty18×105, interrupts foreground sleep, and maintains
  bounded2000-line history. Moving the visible scrollbar changes rendered text.
  Close kills owned shell18949/job18959 while a separate owned test process
  survives. One host QtCore image, GUI normal exit0. Complete before/after RSS
  328957952→358498304 and footprint437617840→452166904 bytes are snapshots, not
  a per-widget physical-memory or leak guarantee.
- PASS (native integration regression): CAD single-key shortcut interception
  caused a reproducible Qt keyboard test failure. A renderer-scoped event filter
  accepts ShortcutOverride and forwards only its keys through public QTermWidget
  sendKeyEvent; unrelated host widgets retain shortcuts. Native regression and
  accepted override now pass. Accessible line entry feeds the same PTY separately.
- PASS (Terra actual controls): correct saved-project cwd with spaces, shell
  Start/End/restart; real interactive Codex TUI replies TUI17_READY and Ctrl-C
  returns to shell. After shortcut fix direct renderer typing gives all three
  expected markers, actual Backspace editing and keyboard Ctrl-C of sleep30 work
  without lost characters. seq1..120 displays79–120; dragging scrollbar shows
  36–78. Final shell ended. Earlier dropped-input/floating-focus observations are
  retained as history; manual width dragging remains unverified, separate from
  measured native resize/stty. One terminal dock observed.
- PASS (checks/preservation):74 focused/core tests on developer and embedded
  Python; separate SDK protocol test passes. Lint/format92 Python files, terminal
  macro checks and diff checks pass. Exact original profiles restored/inactive.
  Deep signature check initially found264 added .pyc files; only those reported
  cache files were preserved outside the app. Original resources unchanged and
  repeated deep/strict codesign exits0. No credential/config/auth copy or design
  upload, external Terminal substitution or manufacturing action.

Evidence: docs/evidence/prompt17-dependency-spike.json, prompt17-live-terminal.json,
prompt17-manual-terminal.json and prompt17-host-preservation.json. The generated
CLI wrapper disables tools/connectors per process and uses existing login; its
normal Codex conversation storage is distinct from app-server state. Failed
loader/keyboard runs remain in ignored tmp. Limitations: exact tested native
Qt/architecture requires rebuild/retest on host upgrade; source/package licensing
and redistribution are later gates. No OS cap on arbitrary shell jobs or promise
for uncontrolled external CAD edits. Next eligible prompt:18.

## Prompt 18 - Agent workflows, transaction identity and concurrency

Date: 2026-11-15. Status: PASS. Prompt17 accepted before implementation.

Changed: typed transaction IDs/results, native checkpoint cancellation and command
execution guard, per-turn bridge correlation/private protocol2, tracked terminal
CLI, assistant/manual summaries, native/live/manual harnesses and tool/failure
documentation. Project/manifest formats and eight MCP tool schemas unchanged.

- PASS (actual model/panel/MCP/native): gpt-6.1-sol makes nine real CAD calls
  against GUI PID20814: inspect, create wing, measure1000.0000002mm, set span1200,
  measure1200.0000002mm, STEP/STL export, Undo, measure1000.0000002mm. Independent
  native state/solid checks confirm one restored wing. STEP474852 bytes and
  STL39884 bytes match actual hashes; fresh native readers confirm1200mm scale.
  STEP volume2559666.886991437mm³ matches the independently restored solid scaled
  by1.2. STL796 facets/bounds are observed; full mesh-quality acceptance is19.
- PASS (actual model conflicts): the manual editor commits1160mm while text
  streams, invalidates the old turn even with fresh arguments, then actual model
  interruption completes. Closing the last document during another real stream
  blocks that actor and interrupts, leaving no document. Transaction UUIDs and
  summaries are asserted in the actual Qt transcript. Direct GUI host exits0.
- PASS (native transactions and real terminal/socket): final PID21410 commits a
  two-action group once; Undo/Redo and native history/source UUID agree. The real
  embedded PTY runs supported cad_cli.py, commits1160mm with matching transaction
  identity/revision, invalidates the agent and permits independent inspection.
  Stale revision, invalid negative span and late prior-turn actor reject without
  an edit. Document closure rejects the bound actor. Host exits0, zero bridge
  worker/client references after shutdown.
- PASS (simulated cancellation inside actual native transactions): cancellation
  after the first of two actions, after metadata write/before commit, and during
  Undo restore exact snapshots of native BREP hashes, objects, canonical metadata
  and Undo/Redo stacks. The real socket's500ms running deadline plus a deliberately
  injected1000ms recompute stall returns timeout_outcome_unknown; independent
  post-idle snapshot proves rollback in this case. These injections are not
  physical races, measured kernel delays or native preemption.
- PASS (Terra native controls): production-default assistant edits/measures1100mm;
  manual Load/Apply1160mm displays actual revision/transaction summary. During
  streamed text, normal document-tab close/Don't Save yields Active document none
  and Idle interrupted. One dock/timer; controls visible. A stale AX index created
  an extra generated plate, discarded normally before the final close check.
  Capture and normal app cleanup completed; original preferences restored exactly.
- PASS (checks/preservation):80 core/protocol tests on developer3.13.0 and embedded
  3.13.18, plus two separate SDK tests. Ruff lint/format97 Python files, four changed
  native macros and diff checks pass. Signature check found146 added bytecode
  caches whose times match the diagnostic debugger run; only signature-reported
  added .pyc files were preserved outside the app. Deep/strict signature then
  exits0. No original vendor resource, credentials or global Codex config changed.

Earlier native runs crashed: first a reentrant harness inspected/closed during a
running callback; the bridge/dispatcher now guard reentry and the harness waits
for idle. Later camera-action teardown failures were resolved in API harnesses by
flushing deferred view deletion after programmatic closure. This is not a vendor
binary fix; Terra separately verified normal native closure. Failed/debug runs
remain under ignored tmp/prompt18 and are excluded from acceptance.

Evidence: docs/evidence/prompt18-live-workflows.json,
prompt18-native-concurrency.json, prompt18-manual-controls.json and
prompt18-host-preservation.json. Reproduce with check_assistant_panel.py --workflows
and check_concurrency.py; see docs/concurrency.md. Limits: cooperative cancellation
cannot preempt OCCT or undo an already committed result; uncertain timeouts require
fresh inspection, never automatic replay. Explicit discard_redo retains the prior
authorized-loss policy even on an aborted new branch. Arbitrary external scripts
cannot acquire tracked-edit guarantees. No publication, design-file upload or
manufacturing action. Next eligible prompt:19.

## Prompt 19 - Verified STEP, STL and 3MF export

Date: 2026-11-15. Status: PASS. Prompt18 accepted and committed before this work.

Changed: host-free export settings and bounded independent format/topology checks,
project-contained atomic publication/metadata, native export adapter/dialog/command,
optional MCP settings/3MF, reproducible native/SDK/manual checks and export guide.

- PASS (actual format/API capability): installed FreeCAD 27.1.0dev build20261110
  writes genuine 3MF through its maintained native Mesh library; a 100 mm fixture
  produces a 1112-byte ZIP/OPC package declaring millimeters. Matching primary
  sources and installed signatures verify STEP units, copied geometry, native
  tessellation and 3MF APIs. No additional library or second Qt installed.
- PASS (actual native GUI API/files): final PID22879 exports a 100×20×10 mm box
  as STEP mm/inch, binary/ASCII STL and 3MF. Fresh temporary-document STEP reimports
  preserve 100 mm scale and 20000 mm³ within documented tolerances; actual context
  unit references match the selected units. Meshes independently parse with zero
  degenerate/duplicate triangles, open/non-manifold or inconsistent edges, one
  outward closed component and correct bounds. Baseline wing STL/3MF also pass.
  File hashes/metadata are checked again outside FreeCAD. Direct host exits0.
- PASS (precision/source preservation): source BREP hashes, project metadata,
  object inventory, active document, Modified flag and native history match the
  pre-export snapshot after all exports/overwrites/dialog checks. STEP stays BREP;
  meshes derive from an independent copy with no copied triangulation. STEP's
  prior output units are observed restored. No hidden verification document leaks.
- PASS (actual publication/boundaries): saved projects write inside their exports
  folder; validated basenames cannot escape it. Unconfirmed/stale-fingerprint
  overwrites reject; a confirmed fingerprint publishes the verified replacement.
  Pure checks cover symlink refusal and exclusive creation. An explicitly injected
  publication failure preserves the old real file and removes staging; this is
  not a disk-full measurement. Immutable metadata is ready before atomic final-file
  publication; no cross-file/power-loss transaction guarantee is claimed.
- MEASURED (modest native fixtures): box files are STEP6863/7535 bytes, binary
  STL684, ASCII STL2504 and 3MF1112; successful initial export times51.63–316.84 ms.
  Wing STL56084/3MF11750 bytes each contain1120 facets, taking138.44/137.54 ms.
  RSS664207360→572506112 and footprint603391584→598886128 bytes are process
  snapshots; lifetime peak RSS763576320 bytes is not an export-only or OS-cap claim.
- PASS (actual external SDK/model): SDK2.3 stdio/private-socket run PID21924 makes
  18 calls, exercising all eight tools and STEP inch/ASCII STL/3MF settings with
  actual files/receipts. Both simulated GUI stalls remain explicitly labelled.
  App-owned gpt-6.1-sol run PID21972 separately repeats live create/edit/export/Undo
  and conflict/interruption checks, restoring 1000→1200→1000 mm. Both hosts exit0;
  bridge clients/workers clear and native references/endpoints release.
- PASS (Terra actual controls): 3MF export and overwrite No/Yes, STEP inches with
  disabled mesh controls, then a fresh fixed session with0.05 mm/8° produces
  24916-byte 3MF and536377-byte ASCII STL. An initial live-selection predicate
  rejected two attempts; its incidental trigger was not established. The dialog
  now binds the named stable part/revision and retains document/object/revision
  guards. A deterministic real-Qt regression deliberately clears selection,
  exports successfully, handles no-selection warning and reopens the dialog.
- PASS (checks/preservation):86 core tests on developer3.13.0 and embedded3.13.18,
  three separate SDK tests, Ruff lint/format103 Python files, three changed native
  macros and diff checks. Both manual hosts close normally; original preferences
  restore with exact hash/mode. Signature verification found145 added startup
  bytecode files; only reported added .pyc files were preserved outside the app.
  Deep/strict signature then exits0; no original vendor resource changed.

Evidence: prompt19-format-probe.json, prompt19-verified-export.json,
prompt19-live-mcp.json, prompt19-live-model.json, prompt19-manual-controls.json and
prompt19-host-preservation.json under docs/evidence. Reproduce with check_exports.py,
check_mcp.py and check_assistant_panel.py --workflows using fresh work directories.
See docs/verified-export.md for settings, API sources and tolerances.

Limits:16 MiB/output and100000 facets; bounded own-export 3MF subset, separate
enclosed cavity shells unsupported pending containment checks, self-intersections
unverified. Mesh bounds tolerance is max(0.001 mm,2×linear deflection); approximation
is distinct from precise master geometry. No physical print/fit, design upload,
publication or manufacturing action. Next eligible prompt:20.

## Prompt 20 - Derived wing sections and digital print trial

Date:2026-11-15. Status:PASS for the digital gate. Prompt19 accepted/committed
before implementation. Physical print and demonstrated fit remain PENDING.

Changed: host-free profile/section/command contracts, native derived closed-solid
splits/pins/sockets/coupons and finite-edge option, immutable new print-set
directories/native assembly preview, labelled3MF, HTML/JSON measurement sheets,
modeless native dialog/command19, isolated local slicer worker, core/native/manual
checks, dependency/environment and print-preparation documentation. The summary
tracker's11–19 rows now match their existing detailed PASS records.

- PASS(actual native GUI API/files): final hostPID25851 exits0. Default baseline
  left50–150mm section split into two closed solids with optional3mm pins,
  3.3mm sockets/0.3mm diametral and0.2mm axial clearance, explicit1mm finite aft
  cap, and separate male/female fit coupons. Native circle radii1.5/1.65mm are
  observed. Print bounds188.196×23.036×54mm and180.354×22.076×50mm; coupons
  10×5×14 and10×5×10mm. All four actual3MF object names match numbered file labels.
- PASS(digital provenance/preservation): each derived part has parent project,
  object/revision and proper determinant+1 print transform. Native assembly file
  freshly reopens with exact manifest/parent identities, closed solids and matching
  dimensions/volumes. Master BREP hashes, canonical metadata, objects, filename,
  Modified flag and native Undo/Redo are unchanged. Preview refuses engineering
  commands and identifies itself as derived. Right-side case also passes.
- PASS(supported checks): default demo rectangular build fit, supported finite-edge
  and pin features, CAD-Z material rays and24-point socket rings pass. Observed
  minimum sampled material1.04546/1.00001mm. These are labelled approximate and
  leave unsampled features/self-intersections unverified. Too-small20mm build
  profile and unchanged sharp trailing edge return WARN, not readiness PASS.
  A labelled simulated cancellation after native checkpoints leaves source and
  output inventory unchanged; it does not demonstrate kernel preemption.
- PASS(actual slicer): official PrusaSlicer2.9.7 universal app only installed in
  user Applications;142446004-byte official DMG hash matches published asset and
  strict deep signature passes. Installed help confirms the flags. Isolated
  `--threads1 --info` imports all four actual3MF parts: one manifold part each,
  positive volume and mm dimensions agree with independent mesh parsers within
  0.002mm/1e-5 relative volume tolerance. User GUI/login/presets stay separate;
  no slicing, G-code, design upload or printer command is issued.
- MEASURED(modest fixture): first four-part preparation3363.15ms; independent
  external slicer check271.53ms.3MF sizes11629/11142/4427/4389 bytes and
  1104/1050/372/372 facets. Host RSS638255104→671776768, footprint593659416→780748624,
  lifetime peak874463232 bytes are snapshots, not combined-child/OS memory caps.
- PASS(actual native Qt regression): modeless dialog returns from the FreeCAD
  command, survives deliberate selection clearing, remains visible/main enabled
  after preview activation, and its actual Check in slicer button passes all four
  imports asynchronously. Source preserved, worker completes, host exits0.
- PASS(Terra actual controls): fresh fixed sessionPID25881 verifies editable demo
  profile/banner, unchecked actual-printer provenance, pins/sockets,2pieces,
  finite1mm edge and coupons; generated result displays PASS_DEMONSTRATION,
  physicalPENDING, dimensions and build/feature/wall checks. Actual Check in
  slicer reports four-part PASS. Colored assembly/coupons visible, partly obscured
  by native Tasks overlay. Close All reaches No document; native Quit and owned
  process exit/LaunchServices wait0 verified. User's Prusa session left open.
- PASS(structural measurement artifacts): actual output HTML has root-to-tip
  assembly order, all target rows and blank actual/notes cells; actual JSON values
  all null and physicalPENDING. Synthetic escaping check also passes. Terra's
  Measurement sheet button opens local HTML, but browser file-URL security policy
  refuses visual inspection. Layout review is UNVERIFIED; no workaround attempted.
- PASS(checks/preservation):92 core tests on developer3.13.0 and embedded3.13.18,
  three external SDK protocol tests, Ruff lint/format110 Python files, new macro
  syntax and diff checks. Exact original preference hash/mode restored/inactive.
  Only245 signature-reported added .pyc caches preserved outside vendor bundle;
  original resources unchanged and strict deep signature exits0 again.

Earlier failures are retained separately: initial slicer parser rejected spaces
around `=` despite valid imports; observed-format regression fixes it. Two owned
manual setup/config mistakes were excluded. Auto-modal startup exposed no window,
then preview activation obscured the modal/kept FreeCAD Processing. Modeless form
and delayed ready fixture resolve the actual native regression and fresh manual
checks. No earlier inaccessible run is labelled a manual pass.

Evidence: docs/evidence/prompt20-print-trial.json, prompt20-slicer.json,
prompt20-manual-controls.json and prompt20-host-preservation.json. Reproduce with
scripts/check_printing.py using a fresh work directory. See
[workflow, API sources and limits](print-preparation.md).

Limits: initial flat/untransformed NACA0012 wing and FDM profile only; individual
rectangular build fit excludes brim/supports/arrangement. Approximate supported
checks do not establish all normal walls/features or physical strength/fit. Actual
printer/material/process and physical coupon/section measurements remain user
inputs; demonstration profile is explicit. No physical printing or manufacturing.
Next eligible prompt:21; its digital render work does not depend on physical fit.

## Prompt 21 - Actual asynchronous Blender CPU rendering

Date:2026-11-15. Status:PASS. Prerequisite20 accepted/committed7fffac3 before work.

Changed: host-free appearance/camera/settings and render command contracts,
standard binary glTF exporter, copied native tessellation/provenance checks,
bounded derived cache, shared owned-process runner, Blender studio worker,
modeless render command20/form/preview, native/worker/manual checks and saved
native/GLB/PNG example. Engineering material properties remain separate.

- PASS(actual dependency): absent Blender diagnosed first; installed official
  arm64 Blender4.5.16 LTS build3f6797307da5 separately in user Applications.
  DMG311568732 bytes matches official SHA256c5cd4097…596d8b0f6. Source/copied and
  final strict deep signatures pass. Installed help/RNA and pinned primary source
  verify background/glTF/render APIs; public API/manual HTTP403 is recorded.
- PASS(actual native source/GLB): host27774 exits0 with three managed asymmetric
  components:1000mm blue main wing, raised/rotated red fin on CAD+Y,+Z, smaller
  rotated green marker on CAD-Y,+Z. Native BREP/project/history/filename/Modified
  snapshot unchanged. All source revision IDs, exact source hashes and original
  canonical transforms retained. Standard glTF nodes, PBR appearances and camera
  use meters/Y-up; conversion(X,Z,-Y)×.001 is a proper rotation. Component rotation
  is already baked into native geometry, not applied twice.
- PASS(actual geometry/units/mirror): independent outward mesh topology,
  native-vs-mesh bounds(maximum observed1.03083e-5mm) and volume comparisons pass
  before publication. Real Blender imported bounds agree within1.8e-8m on final
  fixture; positive signed volumes/determinants, source UUIDs, saved camera eye
  and target direction pass. Approximation limits0.2mm/2% native volume and
  2e-6m/1e-5relative imported volume are explicit; no self-intersection proof.
- PASS(real still): Cycles CPU, one thread,640×480,16samples, seed21, saved camera,
  three studio area lights/floor and AgX. Actual native fixture render6110.22ms,
  Blender lifetime peak277905408 bytes. GUI host RSS749862912→773881856,
  footprint805619272→696682176, lifetime peak786923520 bytes are separate snapshots;
  no combined-process/OS cap is claimed. No GPU/Metal/CUDA selection.
- PASS(actual ownership/cancellation): real background process reaches its
  render-stage marker; trusted cancellation kills only its owned process group,
  confirms PID exit and removes partial PNG/worker-success receipt. No native CAD
  preemption is implied. One shared-admission render worker,64KiB log/180s child,
  16MiB GLB/8MiB PNG/32MiB job and two-recognized-directory/64MiB cache bounds.
  Foreign files/user additions are protected and excluded from automatic deletion.
- PASS(native Qt guards): cleared selection explicitly lists all three managed
  components, modeless form stays visible, actual Render button with absent
  dependency gives a diagnostic and no prepared scene/placeholder image.
- PASS(Terra actual controls): fresh fixed host27951 lists three source names at
  revision1; accepts eye(900,-500,1400), target(-70,0,25)mm. Actual Render remains
  responsive with Stop enabled, displays real blue wing/red raised fin/green
  opposite marker and Source revision still current. Render5837.45ms, lifetime
  peak290881536 bytes. Successful completion re-enables Render/disables Stop.
  Manual Stop is UNRUN; real cancellation is separately automated. Generated
  documents closed/discarded, native Quit, process exit and launch wait0 verified.
- PASS(portable artifact/reproduction): saved native pair's SHA/revision matches
  GLB receipt and docs/assets/prompt21-render.png. Fresh copied example rerenders
  through the final worker in5894.74ms with matching source revision/GLB and exact
  decoded PNG scanlines. PNG byte hashes differ in render metadata; no universal
  pixel identity is promised. Original source native file is unchanged.
- PASS(checks/preservation):96 core tests on developer3.13.0 and embedded3.13.18,
  three separate SDK tests, Ruff121 Python files, new macro syntax and diff checks.
  Known-answer asymmetric tetrahedron proves independent glTF byte decoding,
  axes,100mm scale, volume and camera handedness; invalid/mirrored inputs refuse.
  Cache preserves foreign additions; missing Blender produces no image. Extracted
  shared process helper also passes actual four-part PrusaSlicer regression.
  Exact original preferences restored/inactive. Only143 signature-reported added
  FreeCAD .pyc files preserved outside the vendor app; both host and Blender seals
  pass, no original vendor resource changed. Blender added no signed resources.

Failure history: initial world-coordinate mathutils float32 volume accumulation
failed; local double-precision accumulation plus transform determinant succeeds
on the same GLB at the same tolerance. Initial error magnitude was not retained.
Initial overexposure was corrected only in derived lighting/camera. Strict
selection/Select All guard initially blocked actual controls; explicit managed
scope and metadata filtering pass the fresh native/manual regressions. Earlier
attempts are not accepted as passes; no CAD was changed to conceal a problem.

Evidence: docs/evidence/prompt21-rendering.json, dependency, manual-controls,
reproduction, slicer-regression and host-preservation JSON. See
[format, APIs and limits](rendering.md) and [saved example](../examples/render/README.md).

Limits: initial low-sample preview has grain; single closed outward mesh component
per selected native solid, bounded per-process workloads, untested larger scenes
and GPU choices. Cache directories with foreign additions require manual
management. No publication/upload/manufacturing; physical print fit remains
PENDING from20. Next eligible prompt:22.

## Prompt 22 - First complete digital release audit

Date:2026-11-15. Status:PASS for the tested digital workflow. Physical print/fit
remains PENDING. Prerequisite21 accepted/committedaf18e86 before this audit.

Changed: fresh UI observation/native stress/independent audit harnesses, release
acceptance/open-case report, portable source/export/print/render fixture and image,
reconciled product scope, version0.1.0 source/editable metadata. Local versioned
checkpoint/tag v0.1.0-local only; no publication/distribution/manufacturing.

- PASS(Terra actual fresh workflow): zero-document startup, Create wing through
  toolbar, Load/edit1040mm/revision2, Aero Save As/close/reopen confirmed1040mm.
  Integrated gpt-6.1-sol makes four actual native MCP calls, edits1100mm/revision3
  and measures200×1100×23.9954mm; native closed-solid validation passes. Final
  parameters equal baseline except1100mm span; saved pair matches its SHA.
- PASS(actual terminal/UI exports): real embedded PTY prints RELEASE22_TERMINAL,
  pwd is generated-project, End session observed. Actual STEP474852bytes,
  binary STL57684 and3MF12008 exported at same source UUID/revision3. Independent
  parsers/metadata/units/closed outward meshes and dimensions pass. Fresh STEP
  reader volume2346361.3130754814mm³ agrees with native2346361.313076025 and
  independent polygon-loft formula2346361.3130760263mm³. Native host exits0.
- PASS(actual print/render): same source split to2pieces/pins/sockets/finite1mm
  trailing edge plus coupons; four supported digital checks and real slicer
  imports pass with DEMONSTRATION banner/physicalPENDING/null actuals. Source
  reactivated; actual CPU640×480/16sample render at revision3,5457.53ms,
 209387520byte Blender lifetime peak. Actual thumbnail/current-revision status
  observed, source unchanged. Native pair/GLB/image and portable hashes verified.
- PASS(actual repeated native edits): on a copy of the UI source,12span changes
  and12Undo operations restore revision3, IDs, parameters, objects and file;
  transaction identities match and12Redo entries remain. Volume, area and
 400/720/322 vertex/edge/face counts identical, both Boolean difference volumes0.
  Serialized BREP differs by at most1.0214e-14 among57523coefficients; structure
  identical, scaled8.369e-15 within1e-12. No model/kernel-tolerance change conceals
  this representation difference. Exact BREP byte equality is not promised across
  file restoration/rebuild/Undo; the failed byte check remains in history.
- MEASURED(memory): actual UI startup RSS316686336/footprint382305480bytes;
  lifetime peak635387904. Separate memory-only repetition measures footprint
 439403744 before,963561056 after12edits,1009075832 immediately after12Undo,
 1014105720 after serialization checks, peak RSS882376704. Full Boolean diagnostic
  separately reaches2318568352footprint/2010497024peak RSS; not attributed to
  ordinary editing. Memory-only pass explicitly does not run the Booleans.
  These finite observations establish neither leak-free long sessions nor OS caps.
- PASS(current focused regressions):96 core/protocol/boundary tests on developer
 3.13.0 and embedded3.13.18;3separate SDK tests. Actual format regression covers
  STEPmm/inch, binary/ASCII STL,3MF, overwrite/publication failure and source guards.
  Native transaction/socket/realPTY regression covers identities, Undo/Redo,
  invalid/stale inputs, manual/agent conflicts and labelled injected cancellation/
  stalls. All native hosts exit0. Ruff122Python files, macro syntax and diff pass.
- PASS(ownership/preservation): manual host28897 exits0; observed Codex29120,
  code-mode-host29192, MCP Python29147, slicer30105 and Blender30159 all exit.
  Terminal PID was unrecorded during an initial recorder gap; End UI and current
  native PTY cleanup regression pass separately. Endpoint removed after quit.
  Exact original preferences restored/inactive. Only143 signature-reported added
  FreeCAD .pyc files preserved outside bundle; FreeCAD/Blender/Prusa strict seals
  pass. Startup environment lines removed from owned temporary logs.

Harness failures are explicit: timeout observer initially unconnected; attached
through native console before print/render, with earlier native calls/startup
snapshot retained. No continuous early samples or shell PID fabricated. Stress
harness first read transaction ID from the wrong DTO, then demanded byte equality;
correct request/Undo identities and geometric/scalar equivalence prove the result.
Initial no-build-isolation install lacked setuptools; isolated editable build
succeeds at0.1.0 without runtime dependencies or host-package installation.

Acceptance/reproduction/open requirements: docs/releases/v0.1-acceptance.md.
Evidence: prompt22-workflow, memory, manual-controls, export-regression,
concurrency-regression, final-checks and host-preservation JSON in docs/evidence.
Portable fixture: examples/release-v0.1; actual image docs/assets/prompt22-render.png.

Open limits: actual printer/material/process/physical fit; HTML layout visual review
blocked by browser file-URL policy; default-layout Qt accessibility unverified
(tested safe profile required); occasional native close-save prompt despite saved
geometry has unresolved view/dirty cause. Initial geometry/export/render limits,
turn-start assistant context, soft budgets, distribution/licenses/clean-machine
packaging remain visible. No aerodynamics or structures added. Next eligible:23.

## Prompt 23 - Durable isolated analysis job foundation

Date:2026-11-15. Status:PASS. Prerequisite22 accepted/committed41a4f13 and local
v0.1.0-local tag before implementation. No real solver integration in this task.

Changed: host-independent immutable provenance/spec/state/result contracts,
private durable input/result store, single-worker scheduler, POSIX lease
supervisor, strictly classified SYNTHETIC lifecycle adapter, native revision/quit
integration, reproduction/check runners, tests and documented worker contract1.

- PASS(actual external SYNTHETIC processes): FIFO and exact duplicate handling,
  successful completion, actual adapter os._exit17, controlled partial exit,
  zero exit without result, malformed result, false analysis/physical claims,
  protocol flood/forged completion rejection. Failed output has no accepted result.
  Numerical-failure fixture completes execution while retaining failed checks;
  engineering validity remains not_established and physical status synthetic N/A.
- PASS(actual ownership): running cancellation, timeout, spawned descendant exit,
  unrelated process survives; actual controller os._exit7 closes its lease and
  removes owned supervisor/adapter/grandchild. Restart preserves queued/completed
  jobs and marks former running job interrupted, never replays it or kills a
  persisted PID. Exclusive store ownership passes. Queued cancellation has no PID.
- PASS(actual data/staleness): copied input survives original mutation, changed
  accepted artifact refuses, geometry/revision/unit and case settings changes
  mark results stale, exact restoration returns current, stale queued job never
  launches. Explicit captured geometry/mesh hashes, units/frames, versions,
  conditions, references and material-source requirements pass strict roundtrip.
- PASS(labelled injection): targeted context-storage I/O failure makes freshness
  stale and same-context retry resynchronizes. A deterministic scheduling hook
  cancels after child exit/before result publication and prevents accepted output.
  These injections accompany real workers; neither is a solver or physical test.
- PASS(actual native GUI API integration): host32099 on adopted27.1/Python3.13.18/
  Qt6.11.3 edits a managed wing1000→1200mm while an external synthetic job runs.
  Completed result is stale; actual native Undo restores revision/hash/current;
  settings change/revert works.20Qt timer heartbeats observed. Quitting with a
  second running job cancels it, closes runtime jobs and exits host0; both owned
  PIDs are independently absent. No new/manual analysis UI is claimed.
- PASS(checks):107core tests on developer3.13.0 and embedded3.13.18, including
  11job tests;3separate SDK tests. Ruff format/lint129Python files, Python3.10
  syntax and new native macro syntax, diff checks. Existing host-free import
  prohibition tests cover all new modules. No new runtime dependency.
- PASS(preservation): actual strict deep FreeCAD seal0; no added-bytecode
  relocation required in this run. Original preference SHA43a93944…78e406 and
  mode420 unchanged; global profile not modified. Native host/owned workers exit.

Failure history: initial embedded full-suite run failed because the separate
abrupt-controller test did not inherit the test runner's source import path.
Explicit child PYTHONPATH fixes that harness; final full suites pass. Initial
failure JSON retained under ignored tmp/prompt23. Cancellation publication race
found during review is fixed and covered by its labelled scheduling injection.

Evidence: prompt23-core-developer, core-embedded, sdk, native-jobs, static and
host-preservation JSON in docs/evidence. See [worker contract](analysis-jobs.md).

Limits: only SYNTHETIC adapter registered; no aerodynamic/structural/physical
validation or new analysis UI. Freshness is relative to last declared context,
not a filesystem watcher; consumers must recapture source/settings. Local POSIX
trusted adapters only, no security sandbox, daemonized/new-session descendants
unsupported, no remote endpoint/upload.256MiB estimate/shared1536MiB admission
is soft; one worker by default, bounded polled output/log/store, explicit archival
when full. Native project schema/MCP surface unchanged. Existing22/physical-fit
limitations remain. Next eligible prompt:24.

## Prompt 24 - Real isolated2D XFOIL integration

Date:2026-11-15. Status:PASS for the documented numerical/digital gate;
physical validation not established. Prerequisite23 accepted/committedf9039e9.

Changed: validated sourced atmosphere/Re/Mach/chord and bounded transition/sweep
contracts, pinned XFOIL build/capture/parser adapter, real isolated worker,
reproducible native build/acceptance/Matplotlib scripts, portable boundary tests,
raw successful/failed-point cases and actual PNG/SVG plots with source provenance.

- PASS(actual native dependency): XFOIL/compiler absent; Homebrew has no XFOIL
  formula. Installed arm64 GCC16.2.0 plus isl0.28/mpfr4.2.2/libmpc1.4.1; compiler
  bottle matches published SHAadd0ca06…0c4f4fde. Existing lz41.10.0/X11 reused.
  Author6.996 HTTPS archive673006bytes pinned SHA0feb71b5…dff3f23; page size label
 673003differs, no published author digest found. Reproduced unmodified source/
  double-precision build in14.28s with make-j1 and explicit installed SDK15.2
  syslibroot. No FreeCAD Python/Qt package installation. Local binary stays ignored.
- PASS(actual version/API inspection): inspected shipped6.996 source/docs and
  current author pages. VERSION6.996 printed F5.2 yields banner/polar7.00;
  source/build receipt and executable hash required, no fictitious7.0 release.
  Headless commands, fixed Re/Mach/transition, convergence-gated polar storage,
  quarter-chord moment and pressure output verified against actual source/run.
- PASS(actual reference before project profile): primer Units example NACA4412,
  chord1, Re500000, alpha3, rounded Cl0.80/Cd0.0082. Explicit current Mach0/Ncrit9/
  trips1/1/160nodes/ITER100; historical paragraph doesn't state every default or
  paneling. Predeclared bands0.02Cl/0.0006Cd address historical rounding/version/
  coordinate sampling, not physical accuracy. Direct native NACA command gives
 0.7995/0.00824; final preserved domain finite-TE81samples/side worker gives
 0.8066/0.00820/Cm-0.1002, four0..3deg points converge. Final native0.0691s,
  peak RSS8830976bytes. Both actual representations/results retained; no tuning
  of coefficients/source geometry to force reference equality.
- PASS(actual saved-project section): after reference pass, exact current domain
  sharp0012 root points/0.2m chord bind to named component and canonical saved
  v0.1 revision47cacf34…5ebc/hash979aa774…20d6f1. Seven-2..4deg points converge
  at chosen demonstration Re500000/Mach0, no user atmosphere inferred. At0deg
  Cl0/Cd0.00613/Cm0. Native0.1050s/peak8847360bytes. Native/manifest unchanged.
  Values are isolated2D, with no sweep/span/tip/aircraft performance inference.
- PASS(actual failures/lifecycle): ITER5 run retains failed0/1/2deg with all
  coefficients/pressure null and successful3..6deg. Execution completed while
  numerical checks failed. Real cancellation and0.6s timeout observe owned native
  solver PIDs and exit, no accepted result, partial raw files retained. Exact
  repeat reuses job; geometry/settings changes stale actual result; absent binary
  diagnoses before submission. Negative-alpha converged negative Cl is retained.
- PASS(boundary/representation): reject inconsistent overdetermined conditions,
  nonfinite/missing data, unsupported sequences, wrong profile/component/root
  chord/frames and duplicated metadata disagreements. Cross-check actual solver
  DAT against normalized geometry/source hash, preserving original CRLF. Save
  source coordinates and actual160node spline-panel representation separately.
  Raw upstream transition columns retained without mislabelling their known
  heading/order disagreement; failed CPWR iterates are never parsed as valid Cp.
- PASS(checks/artifacts):115core tests on3.13.0 and embedded3.13.18,3SDK tests,
  Ruff136Python files/Python3.10syntax/diff. Eight new portable tests include
  recorded-real parser fixtures, explicit mocked binary identity/deleted-row
  fixture; separate actual worker evidence supplies live results.97saved files/
  all input/artifact/receipt hashes and160node outputs independently checked.
  Three actual Matplotlib PNGs visually reviewed with source/assumptions/gaps;
  SVG XML checked, direct SVG visual rendering UNRUN.
- PASS(preservation): global preferences unchanged SHA43a93944…78e406/mode420;
  strict deep FreeCAD seal0, no added-bytecode relocation. No FreeCAD GUI launch
  or new/manual native analysis UI in24. All observed actual native solver
  cancellation/timeout cleanup checks pass. No design upload/publication/printing.

Failure history: first native link reports library System not found; explicit
installed SDK syslibroot fixes it. Reproducible build passes. Preliminary and
final accepted case sets retained separately under tmp; final examples/plots use
the stricter source/component/condition cross-checks. Earlier compiler/polar
version expectations are corrected from actual source, not relabelled guesses.

Evidence: prompt24-xfoil, dependency, core-developer, core-embedded, sdk, artifacts
and host-preservation JSON. See [method/API/reproduction/limits](isolated-airfoil-analysis.md)
and [saved cases](../examples/airfoil-analysis/README.md).

Limits: numerical regression against a rounded historical solver example, no
wind-tunnel/flight validation; uncertain near separation/stall/shocks/roughness,
limited panels/sweeps, XFOIL spline representation differs from CAD polygons.
Initial canonical CAD binding supports root section only; no panel/MCP addition,
no full wing coefficients or manufactured fitness. Soft estimates/finite memory
observations are not caps. Existing22/physical-fit open cases remain. Next:25.

## Prompt 25 - Actual single-wing OpenVSP/VSPAERO analysis

Date:2026-11-15. Status:PASS for the requested digital integration/geometry gate.
Physical/experimental accuracy remains unestablished. Prerequisite24 committeda95b006.

Changed: pure wing/reference/sweep contracts, actual native BREP measurement
adapter, pinned OpenVSP case capture/exported-geometry parser, isolated Analysis
Manager worker, virtualenv launch-path fix, reproducible native/solver acceptance
and plotting scripts, recorded fixtures/boundary tests, raw cases and compatibility
note. No new analysis UI/MCP tool in25.

- PASS(actual dependency/ABI): official3.56.0/macOS15/ARM64/Python3.13 ZIP94650803
  bytes, observed SHAed37928d…940b47d0;935entries/229844675unpacked bytes/CRC pass.
  No published author digest found. Native vsp/vspaero/_vsp.so arm64 and strict
  signatures pass. Separate Python3.13.0/NumPy2.5.4 environment loads the shipped
  standalone non-graphics SWIG branch; no host/GUI module imports. Actual solver
  VSPAERO7.2.2, intentional version-query exit1 verified in selected source.
- PASS(actual current API): enumerate registered analyses/input names/docs;
  VSPAEROComputeGeometry then VSPAEROSweep uses thick set none/thin set all,
  full geometry, NRef0, one CPU. Old AnalysisMethod panel/VLM distinction absent.
  Exact binary/API/wrapper/Python/NumPy identities and raw selected inputs stored.
- PASS(actual independent geometry): live FreeCAD console reads original saved
  wing and builds reference/nonzero-sweep/dihedral/twist fixtures. Actual valid
  BREP station vertices compare against separately parsed OpenVSP DegenGeom CSV
  before solver launch. Source b1.1m/Sref0.176m² and six LE/TE stations agree;
  largest asymmetric-fixture difference1.96262e-17m, fixed tolerance1e-8m. Explicit
  proper-rotation/mm→m mapping, full/half span, projected/unprojected section span,
  sweep, quarter-chord twist and nominal area conventions pass. Native console
  exits0, peak786595840bytes; not a GUI/manual observation.
- PASS(actual documented geometry case): adapt selected-release
  TestVSPAeroSharpTrailingEdge: section area25/root=tip3 means full area50/span50/3.
  Explicit SI, sharp domain0012 points,33×6mesh/current thin sets and chosen MKS
  conditions; not experimental equality at unstated conditions. At4deg/Mach0.1
  CLi0.296512800526/CDi0.004937215310; at0deg CLi/CDi0. Actual spanwise output kept.
- PASS(actual saved-project study): source revision47cacf34…5ebc/hash979aa774…20d6f1
  unchanged, selected sharp0012 wing only. Chosen34m/s/ρ1.225/μ1.7894e-5/a340,
  Mach0.1/Re(MAC)380173.987556; not measured user flight conditions. At4deg
  CLi0.333862319472, CLtot0.332570323268, CDi0.005044284620, CDiw0.003312207333,
  CDo0.018476406522. Twenty real spanwise rows/condition. API duration3.9748s;
  worker peak95633408/native child peak67846144bytes, separate lifetime maxima.
- PASS(qualified numerical states): finite mandatory values/array alignment and
  nonzero-angle last-two-CL change checks run. At0deg solver returns one sample;
  stability check not_run, aggregate partial coverage not_run, never fabricated
  pass/failure. Actual4deg change7.16738e-5 passes0.001. No full mesh/wake
  convergence proof. Undefined auxiliary metrics retain null plus field/index;
  missing/nonfinite mandatory data refuse. Native exit code unexposed by this
  Analysis Manager API remains null; actual adapter exit/output verification separate.
- PASS(actual failure/ownership): explicit injected erroneous native reference
  point fails real worker before solver; missing files diagnose without placeholder
  coefficients. Actual cancellation/1.5s timeout observe native child PPID/PGID
  matching live supervisor group; child stops, partial raw files retained, no
  accepted result. Larger bounded test mesh uses512MiB estimate; observed child
  RSS snapshots86.2/82.4MB are not peaks/caps. Exact repeats reuse; geometry/settings
  changes stale actual results. Shared trusted POSIX lease architecture preserved.
- PASS(checks/artifacts):124core tests in developer3.13.0, embedded3.13.18 and
  isolated worker3.13.0;3SDK tests. Eight aerodynamic tests use explicitly
  recorded-real outputs/geometry and labelled malformed/scale/mirror fixtures;
  new actual nested-venv lifecycle test covers symlink-path fix. Focused stronger
  import guard passes all three runtimes. Ruff143Python files/Python3.10syntax,
  new macro syntax/diff pass.158saved files/5628330bytes input/artifact/mesh/receipt
  hashes and parsed values independently checked. Actual PNG visually reviewed;
  SVG XML passes, direct SVG visual render unrun.
- PASS(preservation): original native/manifest unchanged; global prefs same
  SHA43a93944…78e406/mode420, strict deep FreeCAD signature0, no bytecode relocation
  required. No FreeCAD GUI, new manual controls, publication/upload/manufacturing.

Failure history: initial probe used an absent legacy error-manager entry point;
installed ErrorMgrSingleton.getInstance verified and succeeds. Initial mapping
assumed projected VSP sweep span/default airfoil orientation; exact selected
source plus actual coordinates exposes/corrects both. Default rotate-with-dihedral
must be disabled for canonical XZ twist. Initial one-sample zero-lift comparison
was labelled failed; now explicitly not_run with unchanged measured coefficients.
No CAD, kernel tolerance, result values or physical labels changed to conceal issues.

Evidence: prompt25-vspaero, dependency, core-developer/core-embedded/core-worker,
sdk, artifacts and host-preservation JSON. [Compatibility, mappings and limitations](openvsp-vspaero.md),
[actual cases](../examples/vspaero/README.md), docs/assets/prompt25-wing-study.png.

Limits: initial single canonical-origin wing, small mesh/wake observations, no
general poses/assemblies, experimental accuracy or stall. Near-field CDi and
wake-plane CDiw differ visibly on this coarse mesh; both retained, not added.
CDo is documented empirical local turbulent-friction/lift-dependent correction;
no XFOIL coupling or unknown aircraft parasite parts added. No aircraft/flight
validation, new panel or physical print-fit acceptance. Existing22 open cases
remain. Next eligible prompt:26.

## Prompt 26 - Actual aerodynamic results browser and comparison reports

Date:2026-11-15. Status:PASS for the digital results/comparison gate.
Prerequisite25 committedf030dc9. Physical accuracy remains unestablished.

Changed: bounded host-free accepted-study loader/view/conversion contracts,
scientific plots and verified local PDF/JSON/CSV/raw bundles, modeless FreeCAD
browser/menu command, native manual/API macro, independent solver/report script,
eight portable tests, actual two-wing sweeps, workflow and evidence records.

- PASS(actual solver data): fresh baseline and sweep10/dihedral5/tip-twist-3deg
  wing cases both run0/2/4deg in the pinned3.56.0/7.2.2 worker, one at a time.
  All42 coefficients match independently parsed native model.polar exactly.
  At4deg CLtot0.332570323268 versus0.222244250350. Chosen34m/s/fluid properties,
  Re(MAC)380173.987556/Mach0.1 and S0.176m2/MAC0.163333m are retained assumptions.
  The3-point twisted history differs slightly from25's single4deg run; actual
  outputs preserved separately. Baseline0deg limited check remains not_run.
- PASS(recorded actual XFOIL): independent raw polar confirms absent0/1/2deg
  converged rows and four actual3/4/5/6deg rows. Null coefficients, failure reasons
  and plot gaps/explicit nonconverged markers survive, without fitted smoothing.
- PASS(contracts/bounds): read only two selected studies; bounded immediate
  discovery, metadata/data/inventory sizes, no linked raw files, exact captured
  input/artifact/receipt hashes, finite mandatory coefficients/aligned arrays.
  Failed/incomplete/altered studies have no accepted numeric view. Raw retained;
  only plotted distributions are downsampled,240points/series with gap handling.
- PASS(conventions/provenance):2D/3D overlays refuse. Native references default;
  explicit wing area/MAC scaling requires common axes/moment origin, retains raw
  and display values plus formula/factors. Other imports/origins require explicit
  conversion implementations. CDi/CDiw are alternate induced reports; empirical
  CDo is not renamed isolated profile/aircraft parasite drag. Missing components
  say unavailable. No physical validation, flight limits or uncertainty invented.
- PASS(actual native API): managed source edit1100→1200mm marks geometry STALE;
  native Undo restores exact canonical revision/hash and CURRENT GEOMETRY. Qt
  widget API checks prove pending typed names clear old values/disable export,
  explicit Read loads both, index navigation stays synchronized and unknown names
  refuse. Final run lifetime peak RSS820068352bytes; not a cap/system-pressure test.
- PASS(Terra actual manual controls): fresh native full comparison, factor1
  reference conversion, exact values, plots and two-study PDF/raw button export;
  XFOIL failed points/gaps, worker failure, incomplete data, mixed-method refusal;
  manual span Apply→STALE and Undo→CURRENT, close/reopen retains imported studies.
  Final focused pass verifies pending selection clears old results/export is
  disabled, Read and Previous/Next work, INCOMPLETE DATA stays in the header.
  These manual observations are separate from scripted native/offscreen checks.
- PASS(reports): raw/native text vs both scripted and native-button exported
  values independently checked42/42. Missing-output/stale/raw-change fixtures
  are explicitly injected, not solver passes. Existing output folder preserved,
  changed raw source aborts staged export. Final9-page PDF Poppler-rendered and
  visually reviewed; real conditions, separate drag, sampled plots, values and
  original-byte hash provenance fit. Full raw A/B inputs/outputs remain in bundle.
- PASS(checks/preservation):132core checks in developer3.13.0, embedded3.13.18
  and isolated3.13.0 worker;3SDK checks.150Python files Ruff/format/3.10syntax,
  new macro syntax and diff checks pass.110saved files/4746813bytes/hash inventory.
  Original source pair unchanged, global preferences exact original SHA43a93944…
  78e406/mode420 restored, actual Quit/exit0. Strict deep FreeCAD signature0 after
  preserving only signature-reported added __pycache__/*.pyc in three144-file
  archive batches across five launches; no signed original resources edited.

Failure history: first native pass could not operate the noneditable selector
through attempted AX/keyboard actions; replaced by editable names plus Read and
Previous/Next. New pending-selection native tests exposed text-signal ordering
and an unsynchronized typed-alias index; both corrected, offscreen mocked-source
checks labelled separately, final actual native API and Terra guard/navigation
pass. Earlier partial/failed runs remain qualified in evidence, not called passes.
The first staged whitespace check also flagged native padding in captured raw
solver files. Preserve those exact hashed bytes; .gitattributes disables whitespace
diagnostics only for the two raw case folders. Authored changes still check clean.

Evidence: prompt26-results, reports, native-ui, widget-contract, core-developer/
embedded/worker, sdk, artifacts and host-preservation JSON;
[workflow and limitations](results-comparison.md),
[actual studies](../examples/results-comparison/README.md),
docs/assets/prompt26-results-comparison.png. Local deliverable:
output/pdf/aerodynamic-comparison/comparison.pdf with full companion bundle.

Limits: read-only browser, not a solver launch form; only known adapters/native
conventions and explicit same-origin wing reference scaling. A closed source is
UNVERIFIED and an exported settings snapshot is not a live settings pass. Trusted
local receipts/hashes provide integrity, not external authentication. Source/UI
safe-profile requirement and22's existing open physical/accessibility/HTML cases
remain. No experimental/aircraft validation, publication/upload/manufacturing.
Next eligible prompt:27.

## Prompt 27 - Preregistered aerodynamic numerical benchmarks

Date:2026-11-15. Status:PASS for the reproducible numerical-suite/criteria gate.
Prerequisite26 commits52d914c/ad6453a. Independent-code/experimental categories
remain PENDING, physical validation not established.

Changed: preregistered three-case manifest/criteria and upgrade checklist,
host-free comparison/native-text/unit/sign checker, serial real-worker runner,
seven portable boundary/regression tests, actual retained jobs and reports.

- PASS(preregistration): commit3f5a1fd before new27solver execution freezes the
  actual24/25 goldens, all geometry/input/spec/receipt identities, physical and
  reference conditions, versions/settings/discretization and quantity-specific
  tolerances. Suite SHA144df1aa…ccde09ec unchanged after execution. XFOIL printed
  quanta and conservative quantity-scale VSPAERO repeatability budgets are
  justified explicitly; these are not physical/discretization uncertainty.
- PASS(primary scope): symmetric0012 geometry derives from NASA definition with
  explicit sharp-closure variant; lifting4412 from XFOIL primer Units example;
  finite wing from selected OpenVSP sharp-trailing-edge geometry, explicitly
  adapted SI/0012/33x6 case. Source URLs and observed primer/tagged-test hashes
  retained. Upstream finite-wing case is not a published force accuracy target.
- PASS(actual final numerical run): all three compatible cases run serially,
  new job/case UUIDs, unchanged physical inputs/settings/goldens/tolerances.
 47reported coefficients have zero stored-precision difference from frozen
  numerical baselines, and all match independently parsed native polar text.
  Symmetric0deg cl0/cd0.00613/cm0; lifting3deg cl0.8066/cd0.00820/cm-0.1002;
  finite4deg CLtot0.295741007860/CDi0.004937215310/CDo0.011037149333.
- PASS(independent identities):21checks cover nominal DAT chord and mirror
  geometry, physical mm→m chord, full/half span/area/MAC, native Re/1e6/Mach,
  zero lift/moment, opposite-alpha lift/drag reflection, positive lift/drag and
  CDtot=CDi+CDo (alternate CDiw excluded). Numerical coverage matches baseline;
  finite0deg one-sample stability remains not_run, never converted to a pass.
- PASS(qualified historical example): actual lifting4412 differs by+0.0066cl/
  0cd from primer0.80/0.0082, inside24's earlier declared0.02/0.0006 bands.
  Historical defaults/version/sampling are partly unspecified; this stays a
  same-code-family example, not independent-code or experimental evidence.
- PENDING(other evidence): no matching independent second-code pair configured;
  2D/3D cases are not interchangeable. No measured dataset with fully matched
  conditions/transition/uncertainty adopted. NASA candidate fetch returnedHTTP502;
  no experimental point or tolerance invented. These pending categories do not
  count as numerical passes or physical/flight validation.
- PASS(actual resource/execution evidence): XFOIL native0012 0.1066s/8847360byte
  peak and4412 0.0677s/8830976byte peak. Wing API3.9884s, worker peak97009664,
  child peak67600384bytes, distinct lifetime maxima/not caps. Native VSPAERO exit
  remains null because this API does not expose it; adapter completion separate.
- PASS(checks/preservation):139core tests on developer3.13.0, embedded3.13.18 and
  isolated3.13.0worker;3SDK. Seven new tests separate recorded-real fixtures from
  injected coefficient/area/sign/nonfinite/criteria errors; actual missing-worker
  path returns PENDING/exit2 and creates no job manager.153Python files pass Ruff,
  format,3.10syntax; authored diff check clean, raw padding explicitly preserved.
 115saved files/2344467bytes/hash inventory; execution source hashes match final
  source even though execution preceded its commit. Original source pair/prefs
  match26 hashes/mode, strict FreeCAD signature0; no FreeCAD GUI/manual UI in27.

Failure history: initial checker used x bounding-box extent as nominal chord for
cambered normal-offset NACA4412 (1.0004606178), causing an honest invariant FAIL.
Fixed the integration definition to nominal LE/trailing-midpoint chord1.0, same
1e-9criterion. Initial failure/report retained; all solver inputs, goldens and
tolerances unchanged. Final repeat also explicitly checks numerical coverage
against the preregistered baseline; source hashes identify the executed checker.

Evidence: prompt27-benchmarks, first-run, artifacts, core-developer/embedded/
worker, sdk and host-preservation JSON; [criteria/reproduction/upgrade checklist](aerodynamic-benchmarks.md),
[actual jobs](../examples/aerodynamic-benchmarks/README.md).

Limits: fixed current versions/three modest attached-flow numerical cases;
code-to-code and experiment PENDING, no mesh-convergence/physical accuracy/stall
or aircraft/flight claim. Upgrade support requires reviewed API/version binding
and candidate recapture; no automatic baseline/tolerance update. Earlier22/26
physical/accessibility/HTML limitations remain. No publication, uploads, purchases
or physical actions. Next eligible prompt:28.

## Prompt 28 - Verified worker bundles and local remote-protocol fixture

Date:2026-11-15–16. Status:PASS for the bundle/integrity/local-compatibility gate.
Prerequisite27 committedf1e61ca. Actual remote operation UNVERIFIED; no configured
host, upload, network execution or purchased compute.

Changed: resource/cost policy contract, bounded canonical job/result bundles,
resumable local transfer/status/import, headless runner/control acknowledgements,
shared accepted-receipt validation, results UI export/origin labels and retained
site metadata, actual local XFOIL roundtrip, eight portable tests, native API/Terra
manual macro, authentication/operations plan and raw/evidence records.

- PASS(bundle identities/integrity): preserve worker1 spec, job/case IDs,
  geometry revision/hash, units, conditions/reference quantities and exact solver
  versions. Canonical manifest SHA, ready marker, strict input/artifact/receipt
  inventories verified.32MiB/96files/16MiB each/2MB JSON, known paths only,
  streamed bounded tree/copy, no linked/unlisted files or implicit code modules.
  Results must match the original request spec/manifest; raw outer bundles refuse
  direct analysis view until request-bound import. Existing targets preserved.
- PASS(actual local compatibility): documented CLI runs a new real native XFOIL
  case from the fixed0012snapshot through worker1 lease/admission/receipt contract.
  All21coefficients match original and independently read native polar. Original
  geometry/revision/inputs match exactly; physical validation remains not_validated.
  Environment records actual Python/system/architecture/package/runner source hash,
  anonymous worker UUID and resource policy, with no hostname/credentials.
- PASS(transfers/query semantics): deliberately stop input at257bytes and result
  at103bytes, then verify prefixes and resume. No ready marker/worker state is
  invented during incomplete transfers. Repeated actual CLI status queries keep
  content/mtime unchanged and return the same result-manifest SHA. Modified actual
  solver artifact rejected before import; no accepted target created.
- PASS(local lifecycle tests, explicitly SYNTHETIC): actual external workers test
  request→confirmation cancellation, live owned-child cleanup, pre-start stop,
  retry without rerun, idempotent queries, corrupted prefix/artifact, wrong job,
  symlinks and forged origin. An injected persisted running record becomes
  interrupted without replay or stop assertion. Request receipt alone never
  implies process death. Spool lock permits one active fixture; per-job stores
  avoid starting other retained queued cases. No physical/SYNTHETIC confusion.
- PASS(policy/authentication boundary): paid execution always disabled. User-set
  resource/cost/currency required before any future paid path, and no paid path
  implemented even with populated policy. Local fixture default one CPU/512MiB
  estimate/120s policy, no OS memory-cap claim. OpenSSH pinned host-key/public-key
  authentication/SFTP resume plan documented; secrets outside projects. This is
  a plan, not a tested network transport or configured remote host.
- PASS(actual native API/Terra manual UI): compare LOCAL saved receipt against
  REMOTE BUNDLE/LOCAL FIXTURE with real-remote UNVERIFIED; policy banner no configured
  host/no uploads/paid disabled. Matching -2..4deg values, pending-name disables
  both exports, explicit Read restores, Close/reopen preserves choices. Manual
  bundle button produces SHA f2c08647…bfd3917. Independent verification proves
  new job98ce56e0…ddb9c/new case IDs with original source5937eb19…62ecd, identical
  geometry/inputs and export-only authorization. Native peak RSS391299072bytes;
  no CAD document opened or mutated. Scripted checks are separately labelled.
- PASS(reports/checks/preservation): site label/environment/outer receipt retained
  in comparison JSON and raw files;5-page offscreen report Poppler-rendered and all
  pages visually reviewed, no clipping.147core on developer3.13.0/embedded3.13.18/
  isolated3.13.0worker;3SDK;158Python files Ruff/format/3.10syntax, new macro/diff.
 49saved files/256378bytes/hash inventory; executed helper/runner hashes match
  final source. Original source pair/global preferences exact27hashes/mode420,
  actual Quit/exit0. Strict FreeCAD signature0 after archiving only144explicitly
  signature-reported added .pyc files with hash/size manifest; originals untouched.

Preflight import/UI-edit/test-assertion faults were fixed before final acceptance.
The first actual XFOIL bundle roundtrip passed; a final fresh roundtrip confirms
the bounded tree check too. First native manual uses the first actual immutable
fixture copy, retained under tmp; final example is a new UUID run with identical
physical inputs/values. No remote network pass is inferred from either fixture.

Evidence: prompt28-bundles, native-ui, artifacts, core-developer/embedded/worker,
sdk, host-preservation JSON; [contract/runner/authentication plan](remote-worker-bundles.md),
[actual retained bundles](../examples/worker-bundles/README.md).

Limits: local filesystem fixture only, no authenticated network transport/remote
endpoint/billing, actual remote UNVERIFIED. CLI registers SYNTHETIC and verified
XFOIL only; other trusted adapter bundle execution unverified. Fixed small bundle
bounds and compatible binary/profile paths, no arbitrary large CFD/other-platform
promise. Hash integrity is not remote authentication. Existing physical/flight/
accessibility/HTML limitations remain. Next eligible prompt:29.

## Prompt 29 - Supplied-mesh SU2 preparation, live gate blocked

Date:2026-11-16. Status:**BLOCKED** at native build/live CFD acceptance.
Prerequisite28 committed664b175. No SU2 compilation or CFD run has occurred.
The user authorized multi-agent work; independent runtime/reference/parser work
was delegated within29. Dependent prompt30 has not begun. Terra remains the
Computer Use agent; no GUI operation was needed or claimed in29.

Changed: frozen reference inputs/criteria(bbcc305), source-format erratum(30e61be),
host-independent bounded mesh/config/history/surface parsers and SI conversion,
pinned-build case capture, monitored serial child, trusted SU2 worker, actual-run
checker/plot path,19new portable checks, runtime audits and resumption notes.

- PASS(actual source/input inspection): official SU2v8.6.0/7048fd35… source,
  exact supplied5233point/10216triangle mesh9094b51c…aeebeb and release Roe cfg
  2592a85c…50a882 verified. Geometry is exact wall extraction, not regenerated
  NACA/NASA-TMR. Proposal11ce11e8…bc460 committed before CFD and unchanged.
  The original source-tracing error(Point/legacy writer/precision) was corrected
  before any CFD in an immutable erratumd06c5ee8…c356a39. Actual modern writer
  requires PointID/scientific15 and compactNO for primitive fields; numerical
  targets/conditions/physics/convergence criteria unchanged.
- PASS(actual runtime preparation only): official22575435byte ZIP digest/CRC/
  safe paths verified; executable Intel-only/unsigned, unexecuted. Native arm64
  Clang16/SDK15.2/C++17/Meson1.8.2/Ninja1.13.0 minimal serial configuration passes.
  Ninja dry-run shows301CFD-only steps. No native binary, actual help probe,
  SU2 preprocessing run or build receipt exists. These remain PENDING.
- PASS(portable/source contract checks): bind exact mesh/config/wall geometry,
  proposal/erratum/build receipt, solver and reference identities; reject changed
  Mach/area/frame/units/config/input hashes. Keep SI primitives separate from
  native nondimensional values and native CMz positive nose-down. Require exact
  short history length21, printed/history agreement, force-axis agreement,
  complete native PointID coverage, finite residual/force/moment/surface values.
- PASS(SYNTHETIC lifecycle/output tests): real tiny Python children with injected
  pressure/memory prove preflight refusal, live warning/critical/memory/deadline/
  malformed/nonfinite/divergence stop and reaped native-child exit. Invented
  histories/surfaces test schema, units, incomplete/corrupt output and numerical
  assessment. They are not SU2 integration evidence. Native exit0 alone has no
  convergence claim; short regression and long-run convergence stay separate.
- PASS(automated/preservation):166core on developer3.13.0/embedded3.13.18/
  isolatedworker3.13.0,3SDK;168Python files Ruff/format/3.10syntax. Original
  project/native/manifest and global preferences match28 hashes/modes; strict
  FreeCAD signature0. No GUI launch or CAD mutation. Test discovery import fault
  was fixed before final suites. No new solver output is presented as measured.
- BLOCKED(actual resource preflight): all seven30second samples over180seconds
  report macOS dispatch pressure2(WARNING); last watcher sample20:42:12UTC,
  query-free35%, disk1919492096bytes. Later checker again records pressure2,
  returns BLOCKED/exit2, starts no child/job, creates no run/examples directory.
  User says they will close unused apps; actual NORMAL1 has not been observed.
  No heavy compile, no SU2 runtime result, no reference comparison/convergence,
  native cancellation/timeout or real-history plot has been passed.

Remaining: measure normal1/reserve, monitored serial native build and actual
help/architecture/hash receipt, actual dummy-driver field probe, exact21iteration
release comparison, measured-capacity separate1000iteration convergence run,
live solver cleanup and actual plots/visual QA. Preserve frozen targets if any
native result differs; no tolerance tuning. Physical validation remains
not_validated, no experimental uncertainty/mesh convergence/flight claim.

Evidence: prompt29-runtime, memory-watch, preflight, implementation,
core-developer/embedded/worker, sdk, static and host-preservation JSON.
[Scope, source facts and resumption](su2-reference.md).
No publication, uploads, purchases, manufacturing or security bypass.
Next eligible prompt:**29**; do not advance30 before the live gate.

### Prompt29 continuation - native build started, live acceptance PENDING

Date:2026-11-16. The previous resource block was confirmed through Terra's
read-only native Activity Monitor observation20:58:22UTC: yellow/amber graph,
physical8.00GB, used6.96GB, compressed2.82GB, swap5.56GB. System totals only;
no unrelated process inventory or user-app termination.

At21:04:33UTC the actual dispatch flag changed toNORMAL1, query-free47%, disk
1686282240bytes. Runtime agent started the guarded CFD-only301step `-j1` build,
the only heavy job. Build completion/help/native receipt and actual CFD remain
PENDING; startup is not a compatibility or numerical pass. Native criteria and
original proposal/erratum hashes remain unchanged.

Root completed the acceptance runner's native cancel/deadline path before CFD:
fresh job, observe live solver, correct terminal state, observed child/adapter/
supervisor exit and no accepted result. A completed case/reused job cannot pass
a stop check. Deadline policy is recorded in the workflow note before outputs.
Three new checks with actual external SYNTHETIC workers pass, including too-fast
completion and reused-job refusal. Full developer169PASS; focused3new checks
PASS on embedded3.13.18 and isolatedworker3.13.0;169Python static checks PASS.
Earlier full166/SDK3 evidence is retained and is not relabelled as new runs.

Changed: scripts/check_su2.py, tests/test_su2_acceptance_runner.py and workflow
records. Numerical reference/convergence/actual SU2 stop/plots still unrun.
Next eligible prompt remains29.

### Prompt29 final acceptance - reference adapter PASS, convergence FAIL retained

Date:2026-11-16. Status:**PASS for the playbook29 reference-adapter gate**.
Original page34 gate is a real benchmark with traceable configuration, parsed
output and honest comparison. Official numerical regression PASS; separate
1000iteration convergence FAIL; physical validation not_validated. No criterion
or physical setting was loosened to turn that separate failure into a pass.

- PASS(actual native runtime): SU2v8.6.0 arm64 serial, binary2686b806…70291b8,
  receipt1c8595c2…81800fc. Actual help/strict signature pass; system dylibs only.
  All2626 release source files match the pinned archive. Source C++ header lookup
  defect reproduced before/after preprocessing and corrected with one documented
  Meson cpp_args include-search option; vendor sources/numerical flags unchanged.
  Final301step build exits0 in271.53s, sampled complete owned-tree RSS902397952,
  min free disk1645830144, normal pressure throughout, no remaining descendants.
  Intentional pause corrected Ninja-only RSS accounting; that partial scope and
  subsequent failed compiler attempt remain in the final receipt, not discarded.
- PASS(actual official reference): supplied5233point/10216triangle mesh, exact
  source Roe cfg plus frozen iteration/capture overrides. Actual21row history,
 200PointID surface outputs, config/logs/monitor/worker environment and immutable
  receipt retained. All4printed index20 values exactly match original goldens;
  absolute errors0 against1e-5. Native child0.367s/38174720peakRSSbytes. All raw
  history/surface values independently reparsed; force axes agree with alpha1.25.
- FAIL(separate actual convergence assessment, preserved): native exit0 after
 1000rows/13.423s/38305792peakRSSbytes. Final density-4.67375766 fails-10;
  CL/CD/CMz means5.910169557e-4/1.737857e-4/4.412566e-4 fail1e-6. Last101stored
  values form two printed levels each. Completed execution retains numerical
  failed state and four unmet checks; no steady/physical/flight claim. Actual
  failure fixture tests lock this behavior. Original proposal/erratum unchanged.
- PASS(actual native lifecycle): new same-physics jobs observe live native
  children before cancellation and0.7692s host timeout. Correct cancelled/
  timed_out states; fresh child/adapter/supervisor exit confirmed, no accepted
  result for either. Sampled pressure/memory/malformed/nonfinite/divergence stop
  seams remain separately tested with SYNTHETIC real tiny children, without OS
  stress or invented live-memory-pressure events.
- PASS(actual postprocess/plots):10independent polygon Cp-to-CFx/CFy/CMz/CL/CD
  closure checks within native10-significant-digit writer quanta, max difference
  about4.9e-11. Same-data arithmetic, not an independent flow solver/experiment.
  Both actual residual/coefficient/Cp PNGs visually reviewed; titles explicitly
  say short regression PASS/no convergence claim and longer NOT CONVERGED.
  Python3.13.18/Matplotlib3.11.2/NumPy2.5.3.87saved files/~6.91MB plus hash inventory.
- PASS(automated/preservation):172core in developer3.13.0/embedded3.13.18/
  isolatedworker3.13.0,3SDK;171Python Ruff/format/3.10syntax. Final execution-source
  hashes match current files. Source project/native/manifest and global prefs
  match previous hashes/modes; strict FreeCAD signature0. No FreeCAD GUI or CAD
  mutation in29; Terra only inspected Activity Monitor system totals.

Failure history retained: first actual solver exits0 with exact printed targets,
but history parser rejects C++ padding around quoted labels. Correct header-only
normalization is tested against those actual raw files. Second checker aborts
after the separate convergence FAIL before stop/plot checks. Original gate and
proposal separate those scopes, so control flow now completes independent checks
while leaving all scientific failures unchanged. Final acceptance-03 runs4native
jobs; earlier attempts add3more native solves. No failed evidence was overwritten.

Changed: SU2 capture/parser/monitor/worker, reference/lifecycle/pressure-closure
checkers, actual fixtures, saved scientific/interrupted jobs, plots and records.
Evidence: prompt29-reference-adapter, native-runtime, surface-closure, first-native-
failure, initial-convergence-failure, final-core-developer/embedded/worker, final-sdk,
final-preservation and final-artifacts JSON; [workflow](su2-reference.md),
[saved jobs/plots](../examples/su2-reference/README.md).

Limits: fixed supplied-mesh2D inviscid case, source-specific formats/nativeMac
runtime, no grid-convergence/experimental uncertainty/physical validation or
skin-friction/aircraft-performance claim. Dimensional loads use explicit1m
reference-span interpretation. Generic results UI still rejects this SU2 method;
no remote execution/upload/publication/purchase/manufacturing. Next eligible:**30**.

## Prompt30 - Geometry-to-mesh feasibility, preregistered

Date:2026-11-16. Status:PENDING at the unrun native-meshing gate. Prerequisite29
acceptedbbde46d; no converged-flow or physical claim is inherited from it.

Actual Gmsh4.15.2/OCC7.8.1 official arm64 SDK/query/API compatibility/license
checks PASS. Native source capturePASS extracts the exact selected saved wing
from release.FCStd, source/manifest hashes unchanged,339846byte BREP4e81448d…77914e,
322faces/720edges, volume2346361.313076025mm3. First native capturefailed on a
Compound.CenterOfMass API assumption; installed Part tests/current native API
use CenterOfGravity. Initial failure retained; final source03includes explicit
landmarkCFD-metre declarations and unit/metadata consistency checks.

Preregister plan45f4cc9f…01e691 before first mesh: full-wing Euler/slip scope,
CAD-FLUmm→CFDaft/right/upm, explicit farfield, fixed physical fluid1/wall11/
farfield12, coarsechord/8 then finechord/16 size targets, native512MiB/120s/one
thread caps/normal pressure and independent volume/quality/tag/first-node checks.
Y+N/A for actual Euler; separate explicit SYNTHETIC spacing example is not a
selected viscous case. Gmsh3D topological BL exists; arbitrary imported sharp-wing
layer normals/collisions/resolution remain unverified. No tetra-refinement BL claim.

Portable reader9SYNTHETIC tests and meshing-domain9tests PASS, lint/format/syntax
PASS. Tet/prism first-order support, exact prism-Jacobian extrema checks, topology/
label coverage and off-wall NODE diagnostics are implemented, not yet a native
mesh pass. Root geometry/domain/export, independent reader and isolated runtime/
worker subtasks are delegated within30; one heavy mesh will run at a time.

Changed: domain meshing/cfd analysis frame, native source capture, independent
mesh parser/tests, preregistered source/research/runtime/plan and environment.
Next action: coarse/fine native spike and independent SU2 verification, or exact
documented limitation plus supported import route. Next eligible remains30.

## Prompt30 - Captured-wing fluid mesh, final acceptance

Date: 2026-11-16. Status: PASS for the original page 35 gate: one usable labeled
bounded Euler/slip fluid mesh is demonstrated. Initial coarse quality and fine
cell-budget failures remain preserved; no flow or viscous-layer claim follows.

- PASS(actual source/runtime): FreeCAD main-thread console capture of the saved
  selected wing, closed/valid 1 solid/1 shell; 322 faces/720 edges, unchanged source
  project/manifest. Gmsh 4.15.2/OCC 7.8.1 arm64 SDK/API/export and license/source
  compatibility verified. Original unsupported CenterOfMass capture failure is
  retained; final CenterOfGravity capture includes explicit unit/frame landmarks.
- FAIL(actual baseline coarse, retained): 29,782 tets/7,211 nodes; 34 positive cells
  near sharp tip trailing edges below frozen mean-ratio 0.01; minimum 0.000814451.
  Labels/topology/volume/off-wall coverage pass. Completed execution keeps
  numerical failed/engineering not_established/physical not_validated receipt.
- FAIL(actual baseline fine, retained): 119,709 tets/24,436 nodes exceed the original
  80,000-cell cap before export. No SU2 file, worker result or accepted result;
  independent fine quality/tag checks UNRUN. Native 3.017 s/339,853,312 B peak.
- PASS(actual separately preregistered candidate): base plan 45f4cc9f…01e691 was
  committed 6c26960 before any mesh; candidate 04582e30…7588 committed f4015fe before
  its one optimizer run. Only OptimizeNetgen 0→1 changed; original sizes/source/
  model/criteria/caps unchanged. Live-OCC one-pass Netgen yields 27,825 tets/
  7,039 nodes, min mean-ratio 0.0314989 and boundary triangle quality 0.00692245.
  All 9 checks pass: positive connected volume/complete labels/volume closure,
  wall bounds, every farfield triangle on one of six declared planes, quality,
  all 8,544 wall faces with positive off-wall-node candidates. Exact coordinate/
  oriented-triangle/physical-group signature cc2baa52…009c0 unchanged before/
  after optimization. Stable fluid1/wall11/farfield12 mappings retained; SU2
  marker names independently read. Native 3.373 s/329,711,616 B lifetime peak RSS,
  pressure 1 throughout, 1,522,466 B workfiles; no remaining owned processes.
- PASS(read-only import): actual saved coarse remains FAIL and candidate PASS
  under original policy, through both inspector and saved CLI. Metadata is
  caller-declared/hash-bound; no live-CAD observation or per-triangle BREP
  projection. Prism parsing exists but no registered shape/viscous-layer policy
  permits approval. Ambiguous/missing farfield-plane matches are rejected.
- PASS(automated): 214 core tests in developer 3.13.0/embedded 3.13.18/isolated worker
  3.13.0;3 MCP SDK tests. New contract/topology/quality/signature/import tests are
  SYNTHETIC, distinct from actual native mesh evidence. All three retained jobs'
  input hashes and accepted receipt/artifact contracts independently verify.
- PASS(artifacts/static):117 saved files/9,838,165B with self-excluding hash
  inventory;93 original case copies and8 import report/metadata copies match
  source bytes. Both final actual mesh/quality/spacing PNGs visually reviewed,
  with the capped fine case explicitly UNEXPORTED. Embedded Python3.13.18,
  Matplotlib3.11.2/NumPy2.5.3;185Python files Ruff/format and221Python/macro
  files Python3.10 syntax PASS. No further native mesh/CFD runs were added.
- PASS(preservation): source pair/global preferences hashes and modes unchanged;
  strict/deep FreeCAD signature 0 after three console captures, no bytecode move
  needed. All five candidate execution-source hashes still match actual run.

Changed: isolated Gmsh capture/native/parent workers, external SU2 import
inspector, standalone generate/inspect CLI, domain/source/reader support and
tests, actual cases/plots/provenance, workflow/units/environment and decisions.
Evidence: prompt30-source-capture, feasibility, retained-job-verification,
import-cli, core-developer/embedded/worker, sdk, preservation and artifacts JSON;
[workflow](meshing.md), [saved cases](../examples/meshing/README.md).

Limits: Euler geometric mesh only; no 3D CFD run, grid/domain sensitivity,
asymptotic range, experimental comparison, actual y+, viscous layer, global cell
intersection search, arbitrary-aircraft robustness or physical validation.
Fine export is capped, not a successful refinement study. Candidate exact source
bytes are archived; earlier baseline changed implementation bytes were not
separately archived, with observed before/after hashes retained. No publication,
upload, purchase, remote execution or physical manufacture. Next eligible: **31**.

## Prompt31 - CFD quality tooling and documented3D case preparation

Date:2026-11-16. Status:PENDING; no new CFD or full native mesh diagnostic has
run. Prerequisite30 accepted7570566 with bounded labeled Euler mesh; fine study
and physical/viscous limits remain visible.

Selected BEFORE new CFD: exact SU2v8.6 TestCases Euler ONERA M6 case and its own
supplied8,240,939B mesh/current cfg, not the distinct26,636,752B tutorial grid.
Actual streamed source inspection corrected initial all-tetra shorthand:
140,244TOTAL cells =104,141tet+34,201prism+1,902pyramid;38,810points, three
markers WING/FARFIELD/SYMMETRY and periodic/FFD trailer. The supplied cfg remains
Mach0.8395/alpha3.06deg/Euler/JST; no RANS/Reynolds-regime conversion. Larger
tutorial mesh/7-marker cfg is distinct and unrun, exceeding existing per-input
16MiB bound. No generic input/parser limits are being enlarged for this case.

Reader gap: existing bounded verifier lacked pyramids. Implemented analytic
five-node collapsed-pyramid positivity/volume, explicit WING wall-marker support
and tests without changing original caps. Jacobian vanishes at the reference
apex by construction; report this separately from analytic positive bilinear
factor, not as a negative cell or falsely positive global minimum. Original
prompt30 external-import approval remains tetrahedral-only; parsing hybrid
elements alone grants no new shape/viscous-layer adequacy.

Portable steady-history/coefficient-window, conservative refinement/asymptotic
and domain-sensitivity tooling plus independent UI/report states implemented;
11SYNTHETIC quality tests and22reader/import tests PASS. No runtime/physics pass
is inferred. Richardson is refused for unconverged/uncontrolled/oscillatory/
non-asymptotic levels; three points give a candidate order only, not independent
evidence of an asymptotic range. Four consistent controlled levels are required
for a conditional estimate under this implementation's registered screen.

Primary NASA comparison data has two provenance traps: linked EX files use
negative-Cp while TEC carries signedCp, and section6 sayseta0.96 inTEC versus
0.95 in originalfigure/HTML. Plan signedTEC Cp and six unambiguous stations,
retaining original raw data/conflict and excluding section6 quantitative metrics
prospectively. Source-specific automatic reference area, geometry mapping,
output capture and resource plan are still being finalized before native work.

Changed so far: domain/cfd_quality.py, supported surface_coordinates identity,
pyramid/marker parser support and original import policy guard, synthetic tests.
Next action: freeze reviewed source/config/data/resource proposal, isolated mesh
verification, unchanged official regression then bounded longer3D run; small
systematic mesh/domain study feasibility is being inspected independently.
Next eligible remains31.

Prompt31 preflight continuation: source/reference and both execution/study plans
were committedaa5974c before any new CFD/full hybrid diagnostic. M6proposal
0b7253d8…9d3b8/execution6d87377d…a8ef0, Bump2e32daee…5a9a5. Pressure-mapping
controls7dddc961…478a5 are separately frozen from geometry-only observations,
before pressure outputs. Pyramid/marker checks now23reader/import tests; new
isolated M6/Bump profiles and CFD viewer implemented.253core tests PASS in all
three runtimes;199Python Ruff/format PASS. Bump execution-type guard tightened
and its11focused tests rerun PASS. These are portable/source/SYNTHETIC checks,
not newly run CFD evidence.

Native UI check BLOCKED: CUA repeatedly cgWindowNotFound; independent OS flags
confirm Mac session locked. No CAD document created or changed. Owned test host
terminated after fresh process-identity observation, original preferences hash/
mode restored. User unlock question is pending; CLI work continues. The read-only
panel's actual GUI acceptance remains UNRUN. Native CFD/full mesh stage is still
UNRUN at this preflight checkpoint; next action is the serial512MiB monitored
hybrid verifier then exact11iteration pilot. No task31 completion declared.

First actual31 attempt e56b5ca0…d7f6 FAIL before native CFD: independent verifier
rejected the first prism104141 at2.768s/172,507,136B sampledRSS, normal pressure1.
No native SU2 run/history/surface/accepted result. Secondary traceback protocol
error retained separately; worker now records error and exits with valid protocol.
All owned processes exited and all9 execution-source hashes matched. Evidence
remains in tmp/prompt31/m6-regression-01, including exact source/runner copies.

Diagnosis confirms a source convention gap, not a folded-cell finding: pinned
SU2v8.6 CPrism faces/orientation tests use the opposite reference convention to
the standard wedge map. Bounded10.176s scan of ALL34,201 raw prisms finds all
negative standard-reference Jacobians, all positive after fixed(1,0,2,4,3,5)
reference conversion, zero mixed/zero; native tests would leave all raw cells.
No coordinates/cell node sets/native input bytes change. Full topology is still
UNRUN. Source-format erratum7bfb9ec9…588dce freezes the explicit reader profile/
adaptercontractv2 before any CFD, keeping original targets/tolerances/caps.
Legacy reader default remains standard_wedge; no adaptive inversion repair.
24SYNTHETIC reader/import tests PASS, including wrong-profile rejection. Native
retry remains gated on completed source review/tests and committed erratum.

Prompt31 actual3D checkpoint (overall task stillPENDING): contract2/source
erratum committed487a757. Full hybrid verification nowPASS before both native
runs, about9.2s/354.7-357.5MB sampledRSS. Exact original raw mesh, canonical
WING and all9 execution-source hashes preserved. Two native3D CFD runs occurred:

- Short11rows/index10 executionPASS4.125s/365,608,960B sampledRSS, pressure1.
  Official serial regressionFAIL: observed[-4.820125,-4.199875,.277326,.006484]
  differs from original[-4.825509,-4.205271,.277086,.006619] beyond1e-5 for all4.
  Read-only exactharness/config/mesh/source/ARM-eligibility audit finds no definite
  integration mismatch; causeUNRESOLVED, not assigned toarchitecture. No target,
  tolerance, physics or compiler adjustment was made tohide it.
- Long2000rows/index1999 executionPASS533.454s/361,644,032B sampledRSS,
  pressure1; overall543.687s<740s. SteadyassessmentFAIL solely density
  -11.87599835 misses-12. CL/CD/CMy100-difference windows PASS, last101values
  constant at capturedCSVprecision. FinalCL.280799751/CD.008622877011/
  CMy-.06220767527 remain unconverged benchmark diagnostics. NativeautoAref
  .757188m2print and .7571877052m2 from2RefForce agree. No extra iterations,
  restart or threshold relaxation. All owned processes/group exited.

Both actual pressure comparisons RECORDED asUNCONVERGED_DIAGNOSTIC:226/226taps
at six included stations,45section6points retained/excluded. ShortMAE.1048171/
RMSE.1390228/max.4938355,37/226within±.02. LongMAE.06785524/RMSE.10374976/
max.45627573,74/226within±.02. These are metrics, not agreementPASS or physical
validation. Four actual PNGs visually reviewed; rawjobs unchanged by inspection.
[Saved3D evidence](../examples/cfd-wing/README.md) archives original failures,
exact source bytes/runners, diagnostics/audit and qualified comparisons.

Bump protocol corrected prospectively BEFORE any BumpCDF: originalstart100
guarantees101samples but does not guarantee that window excludes startup.
Separate observationerratum2a225143…b6305c registers contract2 with fixed2000
iterations/start2000, exact2000history+screen rows, unchanged originalRho-10/
force screens/caps. Four originalv1source/test files archived and hash-verified;
no Bump data informed this stop-control choice. Separate assessmentplan
80190c9a…525c0 freezes order2±.5, resolvedCp difference>1e-8 and domain-change
limit1e-5 with normalizationfloor.1. These project screens establish no physical
uncertainty. Geometric nested-refinement and exact mapped-domain controls are
verified independently, not inferred from matching counts/labels.

274core tests PASS in all3runtimes,3SDK tests;204Python Ruff/format PASS.
Read-only actual3D viewer model verifies accepted bytes/recomputes comparison,
retains numericalFAIL and refuses a privately tamperedCp metric. GUI observation
stillBLOCKED by locked session, original host preferences restored. Native Bump
runs remainUNRUN at this checkpoint. Next action: commit/reviewed serial4level
and domain study, final checks and precise acceptance review. Nexteligible31.

Prompt31 channel runtime checkpoint: first actual cohort retained in
tmp/prompt31/bump-study-01. The128/512/2048-cell cases completed2000 rows in
1.002/3.600/32.363s; numericalFAIL/FAIL/PASS respectively. The8192-cell case
hit the120s overall deadline after1628 complete rows. Its accepted result,
final monitor/peak memory and final surface are UNAVAILABLE. Extended domain
remainsUNRUN. The native child was freshly observed absent after terminal state.
Neither the two numerical failures nor the partial fine history is promoted.

Separate runtime-budget erratum ce69f720…da7b14 preserves all189 original files
and registers contract3 BEFORE a new cohort: native240s, overall260s, same
512MiB/work8MiB/normal-pressure1/oneCPU/2000 iterations and numerical criteria.
Measured fine/domain forecasts147.42/207.31s are estimates, not run evidence.
The generated solver configuration remains byte-identical to actual v2
c8283992…bef994. Original failed/timed-out cohort, v2 source copies and criteria
remain unchanged.19 focused v3 portable/SYNTHETIC checks PASS before commit;
the fresh cohort and domain result are stillUNRUN at this checkpoint.
Overall task31 remainsPENDING; nexteligible31.

Prompt31 independent runtime audit/preparation: original O2 differs from the
pinned Meson release defaultO3; causal link to3D regression isUNRESOLVED.
Prospective comparison plan f042d0bd…f26f7 freezes a separate minimal serial
O3 build, original source/toolchain/profile controls and unchanged short
regression targets. Six portable/SYNTHETIC preparation checks and static checks
PASS; no new configure/compiler/native run yet. One-heavy-worker rule keeps
this build gated until the channel cohort and all descendants exit. Original
O2 evidence/runtime remain unchanged. Overall task31PENDING; nexteligible31.

Prompt31 channel cohort02 is nowRECORDED: all five cases executed2000 rows;
numericalFAIL/FAIL/PASS/PASS/PASS on128/512/2048/8192/11520cells. Fine baseline
native146.965s/58,753,024B sampledRSS; extended205.376s/76,087,296B; pressure1.
Common controls verified, and8385nearfield points/8192cells match under explicit
index mapping. Domain apexCp normalized change6.4182013e-6<=1e-5 PASS. This
single-QoI/two-domain screen establishes no universal domain independence.
RefinementFAIL/unconverged_level correctly refuses order/extrapolation/GCI.
All189 original-cohort files still match; all new native/adapter/supervisor PIDs
and groups freshly absent after terminal states. Actual final lower-wall Mach
range for the fine case.059109-.127948 distinguishes boundary-driven flow from
source initialization/referenceMach.5. No volume Mach range is claimed.

Read-only quality guide added. PublicCFD runner now accepts an explicitly pinned
alternative runtime and unchanged2D reference action; default remains original
O2. Both paths and both SHA256pins are required; verification precedes launch.
Two focused portable/SYNTHETIC runner tests PASS. These changes introduce no
new native case yet. Isolated O3 configure/monitor proof/105option and307command
comparisons PASS; only registered optimization/path changes observed. Native
compilation is ongoing under original guards, not yet a verified runtime.
Overall31PENDING; nexteligible31.

## Prompt31 - Quality evidence and documented3D comparison, final acceptance

Date:2026-11-16. Status:**PASS for the original page36 evidence/tooling gate**.
This accepts recorded numerical-quality evidence and the documented3D comparison;
it does not turn failed CFD criteria into passes. Prerequisite30's usable fluid
mesh is demonstrated. The older tracker26-30 cells were reconciled to their
already recorded finalPASS entries; no historical scientific failure changed.

- PASS(automated portable):289tests in developer3.13.0(39.402s), embedded3.13.18
  (36.237s) and isolatedworker3.13.0(38.833s), no failures/errors.204Python sources
  Ruff/format/3.10grammar and36macros parse. Earlier unchanged SDK3checks remain
  separately recorded. These include actual saved failed/native-data fixtures,
  purequality signals and SYNTHETIC lifecycle children, not289CFD runs.
- PASS(actual3D setup/execution): exact suppliedv8.6M6Euler conditions/raw
  140244hybrid-cell/38810-point mesh. Full independent topology/mapping/labels/
  volume/near-wall diagnostics pass in a separate child before serialCFD.
  Original reference-convention failure and preregistered prism erratum retained;
  no mesh node/coordinate/native-input repair. Near-wall geometricNODE metrics
  available; viscousBL/shear/y+ NOT_APPLICABLE for Euler/slip.
- FAIL(actual3D numerical checks, preserved): both original O2 solves execute,
  short11-row officialregression misses all4goldens, long2000-row Rho-11.87599835
  misses-12 while CL/CD/CMywindows pass. Actual NASA finite-Re Cp comparison is
  RECORDED/UNCONVERGED_DIAGNOSTIC:226/226included taps, sixstations, conflicting
  section6 excludedprospectively; longMAE.06785524/RMSE.10374976. No agreementPASS,
  converged3Dresult, experimentalforce/physical/flight/stall claim.
- RECORDED(actual4levelchannel study):128/512/2048/8192cells each2000rows,
  numericalFAIL/FAIL/PASS/PASS. RefinementFAIL/unconverged_level refuses observed
  order/Richardson/GCI. Nonuniform terminal spacing/changing wall polylines and
  declaredhproxy are explicit. Alloriginal firstcohort files/timeouthistory remain;
  no accepted partialfine result or missingpeak is invented. Preregistered
  externalbudget-only erratum yields fresh complete cohort with identicalcfg.
- PASS(actualspecificdomain screen): extended11520-cell case numericalPASS,
  205.376s/76,087,296B native sampledRSS. All8385nearfield points/8192cells match
  under explicit mapping. Normalized apexCpchange6.4182013e-6 passes1e-5; this
  oneQoI/two-domain result establishes no universal domain independence.
- PASS(actualisolatedruntime build), FAIL(M6regression preserved): one planned
  upstreamO3-default optimization contrast,267.870s/969,080,832B fullownedtree
  sampledRSS/normal1. Only optimization/path differences across105options and
  307commands;2626release and4442full-source files/originalprefix unchanged.
  Nativearm64/SDK15.2/signature/help/cleanup verified. Unchanged2D shortgoldens
  pass; M6 short stillmissesall4withsameprintedvalues. RawCSVbytes differ, so no
  fullprecision equalityclaim. O2default retained, no extra longrun/flagsearch.
- PASS(readonlyviewmodel/report): setup/execution/steadynumerical/experimental
  states remain distinct; failedcase nevergreen, regressionPASS neverpasses
  steadyquality, privatelytamperedcomparisonmetrics refused. First2DO3legacy
  runnerstatus preserved with read-only scope-correctionaudit; currentrunner
  separatessteady/regression. UItext carries retained failure reasons.
  **BLOCKED/UNRUN(nativeGUI):** Macsessionlocked/CUAcgWindowNotFound. Ownedhost
  closed and prefs restored. No nativepaneloperation is calledpassed. The exact
  written gate requiresrecordedevidence; it doesnotadd an observedGUIsession.
- PASS(actualpostprocess/retention):7realplots visuallyreviewed(4M6,3channel),
  originaldisplay-onlyrender retained. Finalthree archives independentlyhashed:
  M6 230files/77,080,646B; channel468files/81,920,365B; runtimecontrast194files/
  59,511,381B. Both copiedchannelcohorts replay independently of originalpaths.
  Buildproof31files/3,684,252B separatelyretained. No uploads/remoteexecution.
- PASS(preservationafterrecovery): sourceproject/manifest/globalprefshashes and
  modes unchanged. InitialstrictdeepFreeCADsignaturefails on144addedbytecode
  caches only; diagnostics/cachebytes/hashes retained outsidebundle, no sealed
  file/securitypolicy modified, freshstrictdeepcheck0. An intermediatepremature
  PASSstatus was immediatelycorrected and retained in the before/afteraudit.
  AllnativeCFD/build/plot ownedchildren freshlyclosed; oneheavyworker andnormal
  pressure maintained. Measured140244-cell M6 fits the registered512MiB native
  monitor onthisMac; no larger/viscous/aggregate-memory capability is inferred.

Changed: host-independent quality/screens and reports, explicit hybridreader
profiles/pyramidproof, isolated3D/channel adapters/workers, boundedworkspace
registration, public pinned-runtime runner, read-onlyFreeCADpanel/command,
pressurecomparison/plot/archive tools, meaningfultests and retained evidence.
See [quality guide](cfd-quality.md), [gate evidence](evidence/prompt31-acceptance.json),
[M6 archive](../examples/cfd-wing/README.md), [channel archive](../examples/cfd-channel/README.md)
and [runtime comparison](../examples/cfd-runtime-comparison/README.md).

Remaining limitations: M6regression causeunresolved, longdensityscreenFAIL,
coarsechannelFAIL/refinementunavailable, nativeCFDpanelGUIobservationblocked.
These remain visible and do not authorize validated CFD loads or aircraft
qualification. **Next eligible:32 - Integrate structural analysis with a beam.**

## Prompt 32 - Structural adapter and cantilever benchmark preparation

Date: 2026-11-16. Status: PENDING. Prompt 31 accepted in dcdb375. The exact
page 37 prerequisite is prompt 23, and this structural branch is independent
of CFD prompts 28-31; the recorded CFD failures do not authorize validated loads.
The real beam gate requires agreement with an independent Euler-Bernoulli
benchmark and applied/support force and moment equilibrium.

Inspected the current repository, working rules, progress, decisions, environment
and job contracts. No structural implementation or benchmark exists yet. The
page was extracted and visually reviewed. Runtime discovery found an arm64
bundled ccx executable with static version strings 2.23; native version, source,
dependencies and execution are not yet verified. No beam solver run has occurred.
Primary-document/benchmark and runtime discovery are delegated within this
prompt. The primary agent retains domain/adapter implementation; one heavy job
at a time and explicit units/material sources/revisions remain required.

Next action: verify installed CalculiX and element/input/output documentation;
freeze the material, geometry, load/support/mesh family and analytical/equilibrium
tolerances before any solve. Next eligible remains 32.

### Prompt 31 native UI follow-up during structural preparation

The user unlocked the Mac. Terra's actual Computer Use observation now passes:
M6 and2D fixtures show setup/execution PASS, steady numerical FAIL, experimental
agreement UNAVAILABLE and physical validation unestablished. The M6 comparison
shows RECORDED/UNCONVERGED_DIAGNOSTIC. An invalid folder clears old numbers and
shows incomplete/unverified status. No CAD document was created or changed.
The earlier locked-session failure and original acceptance snapshot are retained.

Terra quit the host and restored original preference hash/mode. Launch used
LaunchServices with --env rather than the requested direct owned-process method;
effective environment delivery and a fresh native PID were not captured.
Screenshots were viewed but not saved, so this is recorded manual observation.
Post-session strict seal failed on144 added bytecode caches only. Root freshly
confirmed no native host, preserved all listed additions outside the app, and
observed strict deep signature exit0 afterward. Source native/manifest and
preferences remain unchanged. See evidence/prompt31-gui-02/{observation,closure}.json.
This clears the actual panel-observation limitation; all CFD numerical failures
remain. Prompt32 is still PENDING and no structural solve has run.

### Prompt 32 pre-execution registration

Selected protocol7e242942…6984a4 fixes a1×.02×.02 m homogeneous beam,
E200 GPa/ν.3/density7850 kg/m³ as mathematical verification inputs, Fz−1 N,
full root clamp and consistent quadratic tip traction. C3D20R meshes have
10/80/640 elements and128/621/3665 nodes. Independent EB predicts−.000125 m
tip displacement and support Fz+1 N/My−1 N·m. Fine EB error≤1%, medium/fine
change≤.5%, interior stress region/probe errors≤5%, and normalized force/moment
residuals≤1e−4 were selected before native data. All criteria remain unchanged.

The source-backed native ccx2.23 arm64 metadata probe succeeds with expected
exit201, no job files and fresh cleanup; this is not a beam solve. Pinned runtime
receipt90e4c553…26729f binds seven numerical images/dependency aliases and
SPOOLES evidence. Source build flags are not invented. The current vendor seal
has separately passed after the unlocked GUI recovery.

Implemented host-free beam/material/analytical/rank checks; bounded affine
serendipity mesh/group verification; source-compatible input writing plus an
independent parser; strict native DAT U/RF/S/COORD parsing and equilibrium/stress
screens; immutable capture/provenance, isolated worker and dedicated invalid-
setup diagnostic adapter. Structural frame/primitive and m⁴ quantities extend
the job contracts without changing the CAD frame model.52 focused portable or
SYNTHETIC checks and the separate no-host import check PASS. These are not FE
solutions. Native input F20.0 token-width limits are handled before execution;
decoded input rounding stays within the original1e−12 geometry/load bounds.

The separate negative plan afd742c5…1e3f7 removes only the coarse clamp or
material definitions. Diagnostic assertion success can never publish an accepted
beam result, including native exit0. Native budgets are512 MiB/120 s, parent140 s;
diagnostic30/50 s. Trusted workspace16 MiB is limited to these adapters. The
public runner requires the pinned execution plan1fcc698b…63e723, freezes source/
runner bytes, checks accepted raw data independently and records fresh process
absence. Expansion requires numerical PASS, previous native memory below75%
of the stop, elapsed below90 s and normal pressure1. First coarse pilot, full
study and actual negative fixtures are still UNRUN. Next eligible remains32.

Prompt32 first native pilot (27e383fd…6ce95), registered a4001bd/plan1fcc698b…63e723:
actual ccx exits0 in.01956 s,8,929,280 B child-lifetime peak, normal pressure1;
all owned PIDs/groups freshly absent and source hashes unchanged. Worker FAILS
before accepted publication because real DAT starts with STEP1/INCREMENT1
metadata, not a requested field header. No accepted result exists. The parent
then reports a missing result file; that secondary error is retained separately.

Preserve the entire first attempt. Parser now accepts only the optional ordered
single STEP1/INCREMENT1 prologue, still requiring all four complete tables at
time1 and rejecting unknown/duplicate/wrong-step data. Seven format/parser
checks PASS, including exact retained native DAT/mesh bytes. Runner now reports
the actual failed job/worker cause before checking for an accepted result;
nine qualified runner tests PASS. Physics, input deck and all original numerical
criteria remain unchanged. New source/runner plan b05f83ca…262412 is registered
before a fresh retry. Original plan/job are not rewritten or promoted.

Read-only provisional inspection (not acceptance) gives coarse area-average
tip−.0001234536067 m, EB diagnostic error1.237%, force/moment normalized L2
2.0001e−5/2.0022e−7 and native region Sxx RMS about7.13e−8. Coarse raw nodal
displacements are oscillatory; their field accuracy/stability is not established
by an averaged tip quantity. This is being checked against the documented
reduced-integration caveat; no cause, full-field validity or tolerance change
is inferred. Medium/fine/native negative cases remain UNRUN. Nexteligible32.

Prompt32 original family completed all three levels and two native negatives.
Fine tip−.0001248193708 m gives EB error.1445%; medium/fine change.1450%; fine
force/moment normalized residuals9.8e−6/2.0e−8 and interior stress error1.23e−5
pass the original limits. Largest native95,223,808 B/.318 s, normal1. Both actual
negative jobs fail without accepted results: unconstrained native exits0 but
the worker refuses publication; missing material is detected in native error
output and stopped. Old limited study summary saysPASS and is not rewritten.

Additional source/algebraic audit demonstrates a non-rigid sampling-null mode
in the original10×1×1 square C3D20R grid. It preserves the clamp and has zero
sampled strain/tip work, while matching raw oscillations to about1.5e−8 m.
Therefore the original coarse nodal field is INVALID, regardless of its mean
tip/IP stress agreement. Whole-family final qualification is FAIL; the immutable
old scalar checks are retained separately, not promoted to model validity.

Corrective erratum a90b9ad6…16fdfc is registered before new-family data. Contract2
requires the captured correction, rejects unsupported one-layer sampling, and
uses80/270/640 elements (20×2×2,30×3×3,40×4×4), with621/1720/3665 nodes.
Negative fixtures also use the new coarse80 base; transformations/caps remain
unchanged. Geometry/material/load, element formulation, analytical and numerical
limits remain unchanged. Historical v1 records are read-only with acceptance
UNAVAILABLE, coarse explicitlyUNSAFE. Source audit and original records remain
preserved. Fresh plan ef4b3f5d…dc1a8a pins the corrected source and runner before
execution. Corrected-family actual cases remainUNRUN at this checkpoint.
Next eligible remains32.


### Prompt 32 final acceptance — corrected family

Date: 2026-11-16. Status: **PASS**. Evidence:
[evidence/prompt32-acceptance.json](evidence/prompt32-acceptance.json).
The actual contract2 beam solution agrees with the independently derived
Euler–Bernoulli reference and satisfies applied/support force and moment balance.
Prompt23 prerequisite remains PASS. Earlier failed/unrun checkpoints above are
historical observations and are not rewritten.

| Check | Evidence type | Observed result |
| --- | --- | --- |
| Registered corrected family, unchanged physics/limits | Actual native ccx2.23, three fresh solves | PASS:80/270/640 elements; tip−.12463835/−.12477950/−.12481937mm versus EB−.125mm. Fine error.1445033%≤1%; medium/fine change.0319428%≤.5%. |
| Groups, input units/material, complete finite U/RF/S/COORD | Independent input/raw DAT replay | PASS on all corrected levels; full clamp, consistent traction, complete fields and captured revision/provenance. |
| Force/moment equilibrium | Actual native reactions independently summed | PASS all levels; fine normalized L2 residuals9.8e−6/2.0e−8≤1e−4. |
| Interior stress and fixed physical probes | Actual native Gauss stress; qualified interpolation | PASS: fine relative RMS1.2271e−5≤.05; both probe errors2.6667e−7≤.05. Local peak stress remains diagnostic. |
| Invalid support/material setups | Two actual native diagnostic jobs | PASS negative assertions: underconstraint native0 is refused publication; missing material native error detected/stopped. Both jobs FAILED with no accepted result. |
| Resource and source/process ownership | Actual monitor and fresh cleanup queries | PASS: largest corrected native child96,239,616B/.322269s, normal1; serial; unchanged frozen execution sources and all owned PIDs/groups absent. No larger-model capacity claim. |
| Portable regression matrix | Automated tests with SYNTHETIC process/physics fixtures | PASS:346 tests each in developer3.13.0, embedded3.13.18 and isolated-worker3.13.0; no errors/skips. These tests are separate from native FE solutions. |
| Final static and formatting closure | Automated source checks | PASS:219 Python files,36 macros, Python3.10 grammar, Ruff lint/format. One initial format failure retained; parentheses-only hash literal correction has identical AST and18 focused tests PASS afterward. Full matrix precedes this formatting-only correction. |
| Retention and display | Exact-byte archive replay and manual PNG review | PASS:631 files/17,357,042B, all12 native attempts, frozen sources/plans/runtime and3 reviewed figures. Every archived hash rechecked; original pre-plot manifest retained. No solver runs during packaging/plotting. |
| Source/preference/vendor integrity | Read-only actual file/signature checks | PASS: native/manifest/preferences hashes and modes unchanged; strict deep signature exit0 again after plotting, no recovery required. |

Original first parser failure is retained without an accepted result. Original
v1 scalar PASS remains unchanged but final family qualification is FAIL because
the10×1×1 coarse nodal field admits the demonstrated non-rigid zero-sampled-strain
mode. Corrected acceptance requires the preregistered family erratum and v2;
legacy inspection is UNAVAILABLE for acceptance and coarse explicitly UNSAFE.
No failed result is promoted or hidden by numerical tolerance changes.

Changed files across32: independent structural domain/contracts; verified
CalculiX runtime, affine mesh/input/raw DAT/adapter and isolated worker; bounded
public runner; focused tests/native parser fixture; registered benchmark,
negative and execution plans; source/algebraic defect proof; structural guide,
README/environment/decisions and evidence; examples/structural-beam archive.
Final source edit after92190d8 is formatting only. Detailed file inventory is in
the archived inventory and Git history.

Limitations: homogeneous linear-static mathematical case only, no physical
measurement or printed-strength allowable, arbitrary imported CAD meshing,
structural GUI gate, general stiffness-rank certificate, asymptotic-order/GCI
or universal mesh-independence claim. Local stress peaks are not converged
physical stresses. Next eligible prompt: **33** — modal and thermal benchmarks.

## Prompt33 - Add modal and thermal benchmark cases

Date: 2026-11-16. Status: **PENDING** actual native gates. Prerequisite32 PASS
was recorded/committed acc5229 before this task. Read progress/decisions,
analysis-job contracts/environment and exact playbook page38. Source/API work
uses pinned official CalculiX2.23 archives and a documented university modal
formula. No modal/thermal solver has run at this checkpoint.

Selected separate protocols: modal52ebe7f6…ccba2c, thermalbd3ea83a…bbc762.
The modal1×.02×.01m beam uses E200GPa/ν.3/ρ7850, full clamp, no load/prestress
and six unfiltered modes; analytical firstZ f1=8.153807054677Hz. Fine error≤1%,
medium/fine change≤.5%, all6 positive/real/ordered/complete, normalized clamp
≤1e−10, Z fraction≥.99. Negative and near-zero modes fail explicitly; shape
max-normalization is visualization only. C3D20R meshes80/270/640 cells.

The thermal0.1×.01×.01m constant-k10W/(mK) rod has300/400K ends, insulated
sides and no sources. Full C3D8 meshes4/32/256 cells have known linear T,
gradient1000K/m, qx−10000W/m² and cold/hot external heat−1/+1W. Independent
conductivity units/source do not imply elastic/appearance or temperature-curve
properties. Field, flux, boundary heat, shared-node and native STA/CVG completion
criteria are documented in docs/modal-thermal.md and the selected protocol.

Implemented independent references, separate verified input/output profiles,
versioned adapters/isolated worker and prospective runner with source freeze,
plan pinning, pressure/disk guard, coarse-first expansion and fresh cleanup.
Focused checks currently PASS:13 SYNTHETIC/portable feature tests and3 analytical
unit-boundary tests. Earlier development failures (wrong mesh-reader call and
ineffective malformed test mutation) were fixed before native runs; initial
failure output is retained in ignored tmp/prompt33. Read-only review found
thermal verifier's real-token width gap; fixed and regression-tested against
source F20.0 truncation before registration. Native results remain UNRUN.
Next eligible remains33.


Prompt33 first modal pilot71b60e14…91f57a under e69edba/plan777fea04…dda253:
native exit0,.089643s,19,202,048B lifetime peak, pressure1; worker completed
with six positive modes, first8.173528Hz. Parent study FAILS before expansion
because its strict replay comparison omitted accepted receipt field
authority=adapter_report. All raw fields independently match cached results;
source hashes unchanged and fresh PID/group absence PASS. Preserve the original
failed study and completed native job unchanged; no thermal run yet.

Correct only that receipt comparison. Exact native input/artifact/receipt bytes
are retained as a read-only regression fixture with source/hash proof.14 focused
tests PASS, including real saved DAT/receipt replay without any installed-binary
inspection or native execution. A new prospective source/runner plan is
registered before a fresh complete modal cohort and the thermal cohort.
Physics, materials, grids, numerical criteria and resources remain unchanged.
Next eligible remains33.


Prompt33 fresh native modal study02 and thermal study01 both PASS their
independent numerical gates under ad913fc/plan35547982…9e0777. Modal first
frequencies8.173528/8.164947/8.162667Hz (80/270/640 elements) approach
8.153807054677Hz EB; fine error.1086602%≤1%, medium/fine change.0279320%≤.5%.
All six modes are positive/real/complete with zero printed clamp motion.
Thermal4/32/256-element fields match the analytical linear T at printed precision,
gradient1000K/m, qx−10000W/m², cold/hot heat−1/+1W and zero printed shared-node
change; actual convergedSTA/CVG and independent heat checks pass on all levels.

Largest native child-lifetime peaks108,888,064B modal/10,076,160B thermal;
normal pressure1, serial environment, source/runner unchanged and fresh owned
PID/group absence on every case. All7 attempts are retained, including the
first parent comparison failure. Exact native saved fixtures replay without
launching a solver; rehashed cached green reports cannot override raw fields.

Final364-test matrix PASS in developer3.13.0(41.883s), embedded3.13.18(40.896s)
and isolated-worker3.13.0(40.836s), no errors/skips. Static checks PASS227 Python
files/36 macros, Python3.10 grammar and Ruff lint/format. Source native/manifest/
preferences hashes and modes unchanged, strict deep FreeCAD signature exit0.
A source-facts precision prose error (E14.7 leading0 counted as significant) is
explicitly clarified, preserving original facts/inventory and unchanged selected
2e−6 numerical limits. Two plot previews remain pending; their first preflight
refused pressure2 before starting any child. No benchmark work is rerun for
that display wait. Task33 acceptance remainsPENDING until final review/record.


### Prompt33 final numbered-task acceptance

Status: **PASS** — the exact playbook completion gate is satisfied independently
by both actual reference studies. See evidence/prompt33-acceptance.json.
Earlier PENDING/FAIL checkpoints remain historical; no failed run is rewritten.

Checks: native modal frequency/vector gates PASS, native thermal field/gradient/
heat/convergence gates PASS, source/process ownership PASS, focused15 feature
checks and3 analytical checks PASS, full364 tests PASS in each of three Python
environments, final227-source/36-macro syntax/lint/format PASS, source/preferences
and strict deep vendor seal PASS. Test-process fixtures are SYNTHETIC; saved
real-field replay is read-only; actual CalculiX executions are recorded separately.
No physical check was performed or claimed.

Presentation: actual normalized mode1 CSVs carry VISUALIZATION ONLY / no physical
amplitude labels. Optional PNG previews are PENDING because observed pressure2
refused the renderer before any child/import. No manual PNG review is claimed.
That optional presentation step is distinct from the independently defined modal
and thermal completion checks; it does not hold the numbered sequence. All
prepared source/replay/preflight evidence is retained, and normal1 remains
required for heavy execution. Do not substitute a query-free percentage for
normal pressure or loosen the threshold.

Changed files: independent modal/thermal references and conductivity type, explicit
K/m andW/m² job units; separately verified input/data/adapter and isolated worker;
plan-pinned public runner; focused portable and exact-native fixtures; two selected
protocols/two execution plans/source proofs; guide/README/environment/progress/
decisions/evidence; examples/modal-thermal archive(455 files/12,973,427B) with
all7 native attempts and complete source/hash proof. No critical execution source
changed after the final native cohort; final additions are tests/fixtures/docs.

Limitations: bounded homogeneous benchmarks only, no physical amplitude, printed
allowable, higher-mode analytical verification, general stiffness-rank certificate,
GCI or engine-life/thermal-stress/fatigue/creep/flutter claim. Optional preview
rendering remains PENDING. Next eligible prompt: **34** — assemblies, mass and
balance. Continue independent implementation; no new heavy job at pressure2.


## Prompt34 - Implement assemblies, mass and balance

Status: **PASS** — corrected native04 and actual GUI04 verification complete;
native/API save/reopen and console memory checks PASS. Initial registration: read
progress/decisions/scope/contracts and exact playbook page39 after33 PASS
804ac8a. Optional33 PNG previews remain separately PENDING; no renderer ran.

Implemented independent AircraftAssembly1 beside preserved legacy Project2: typed
editable primitive definitions, separate physical instances/rigid transforms,
shared/independent identities, sourced single-mode mass/density with explicit
instance precedence, missing-input visibility, SI CG and central/origin inertia.
Point/cube two-mass and rotated corner-box fixtures PASS with independent answers.
A proposed CAD-frame demo was physically converted to FRD with corner-origin
shifts/tensor conjugation; original proposal retained. Demo7definitions/10instances
has known subtotal1.55kg and an unresolved sensor; full properties unavailable.

Added assembly requests on the shared serialized dispatcher, native App::Link
adapter/panel, transactional updates, matched native/JSON storage, explicit pair
clearance, lazy prototype mesh cache and source/host-pinned bounded console harness.
Prototype coordinates are numeric localFRD; linkS*R/S*t converts once, without
reusing an existing baked wing. Installed-version Link/matrix/placement and
central geometric inertia source proofs are retained.

All16 focused portable tests PASS: independent mass/CG/inertia/frames, shared
vs independent edits, missing/source/unit checks, strict JSON identity roundtrip,
byte-pair storage (SYNTHETIC native bytes only), and no-CAD thread/pressure refusal.
These are not a live native assembly pass. Native console/macro and Terra visual
checks remain UNRUN. Native plan must be registered/committed before execution;
actual normal1 is required. No physical/flight-ready or larger-capacity claim.
See docs/assemblies.md and benchmarks/assembly/selection.json. Next eligible34.


34 preregistration checks: focused18 portable/SYNTHETIC checks PASS; full382-test
developer suite PASS in42.061s, with no native CAD process. Final syntax covers
all current Python/37macros at Python3.10 grammar; Ruff lint/format pass. A native
common-density compound fixture additionally checks M5kg/CG(.4,1.2,0)m and
ICG diagonal(4.8+1/120,1.2+1/30,6+1/30),Ixy2.4kgm² against independent
kernel integration. Actual native plan/source registration precedes the next
preflight. Native/API and Terra GUI checks remain UNRUN at this checkpoint.


34 native attempt01 (981638d/plan2deeec0b…393eaf) launched actual console
PID76919 at normal1, but the macro guard stopped before any Part/addon import
or CAD geometry: sys.dont_write_bytecode wasFalse. Nativeexit0 does not pass
macro acceptance. Original attempt/log/source are preserved; all owned PID/group
queries show absence, source/prefs unchanged and strict vendor seal exit0.
The old guard wording inferred undelivered env from an unapplied Python flag;
those are distinct, and the next probe will record actual child env separately.

Pinned FreeCAD Interpreter.cpp uses PyConfig_InitIsolatedConfig and does not
enable environment-option processing, so an envflag can be delivered yet ignored.
Source-matched Python site.py offers a launch-only PYTHONUSERBASE user-site hook.
Prepare two possible framework/nonframework site layouts in an owned temporary
base, containing only a fixed .pth line to enable sys.dont_write_bytecode and a
marker before later startup imports. No vendor/default user-site file is edited.
A new bootstrap-only phase must observe the marker/effective flag/actual user-site
before any model work, and strict seal checks remain required. This hook remains
UNTESTED at this checkpoint; macro first-line flag separately protects later
imports. Geometry, mass conditions, expected answers and numerical limits unchanged.
New source/runner/native plan is registered before retry. Next eligible34.


34 native02 bootstrap phase PASS: actual delivered envflag1, scoped tempUSER_SITE,
startup marker and initial/effective no-bytecodeTrue observed before macro imports.
Create phase then returns valid native two-box/rigid-link model but the independent
macro FAILS on an unavailable Compound.CenterOfMass property. It does not reach
a full fixture gate. Preserve both native phases and all source/logs. Source/
prefs unchanged, all owned PID/groups absent and strict vendor seal remains0.

Pinned binding/source proof distinguishes Solid.CenterOfMass/MatrixOfInertia from
Compound.Volume and inherited CenterOfGravity. The latter is volume weighted and
physical only for equal density, as the registered1000kg/m3 fixture specifies.
Compound has no direct aggregate tensor getter. Register mandatory API erratum
before retry: native aggregate volume/CG, actual per-Solid world central tensors
plus independent macro parallel-axis assembly, checked against unchanged hand
answers and domain result. Original selection bytes preserved; no geometry, mass,
pose, tolerances or budgets changed. Native bootstrap03 plan follows; next34.


34 native03 console/API acceptance PASS under dc3dece/plana20497e3…730924.
Three fresh owned processes: bootstrap77515/.796s, create77518/2.523s and
reopen77521/.568s. All sampled pressure flags1, source unchanged, fresh PID/group
absence, original preferences hash/mode unchanged and strict vendor seal exit0.
Actual launch env1 and initial/effective no-bytecodeTrue/ownedUSER_SITE marker
are observed, separate from the earlier ignored-envflag failure.

Native compound volume/CenterOfGravity and independently assembled per-Solid
kernel tensors match unchanged common-density2/3kg expected mass/CG/inertia;
rotated box matches independent worldCG/tensor. Actual cube gaps10/0/−10mm
produce distance10/0/0mm and overlap0/0/100000mm3. Source-supported APIs and
capability erratum are honored, with no claimed Compound tensor getter.

The7-definition/10-instance illustrative demo has18 native objects and visible
missing sensor in the API report. Native console RSS115,408,896B before demo
creation and116,146,176B after creation/save; baseline follows earlier fixtures,
so delta is not an isolated model allocation. First requested prototype mesh is
684B/12facets/8points, cache miss; second wing reuses it, cache hit, total1build.
RSS after firstmesh119,914,496B; viewport/GUI memory remains separate and UNRUN.

Fresh-process reopen preserves all IDs/poses/editable submodels and zero fresh
explicit mesh cache. Missing sensor assignment yields M1.565kg and expectedCG;
shared engine update yields1.585kg, independent right-engine update1.605kg with
independent expected CG changes. Edited SaveAs/close/reopen matches full model/
mass report; source baseline native/JSON pair byte-identical. See
evidence/prompt34-native-summary.json. Original native01/02 failures retained.

Terra prepared a verified copied GUI pair and scoped startup, but fresh prelaunch
pressure changed1→2. No GUI launched, no manual control/display pass claimed.
User asked asynchronously to close unused memory-heavy apps; remaining portable/
artifact checks continue. Task34 remainsPENDING until actual GUI review and
final evidence closure. Next eligible remains34.


34 final portable matrix PASS: all382 tests pass with zero failures/errors/skips
in developer3.13.0(41.108s), embedded3.13.18(40.756s) and worker3.13.0(42.147s).
Static syntax at Python3.10 grammar covers236Python files/37macros; Ruff lint
and format PASS. These portable/SYNTHETIC checks are separate from the actual
native03 acceptance above. No product source changed after native03.

Pressure subsequently returned to normal1. Terra launched an owned GUI host
with the isolated test profile and observed the scoped startup hook effective:
initial no-bytecodeTrue, marker assembly_launch_v1 and delivered env1. The Mac
session remains locked on a fresh check; CUA could not capture the window.
The macro opened no document; full document inventory was not queried. Idle
GUI baseline is not demonstration-project/viewport memory. Do not claim a
visual control pass or infer post-quit preservation while this host is alive.
See evidence/prompt34-gui-01/initial-observation.json and lock-followup.json.

Current task result **BLOCKED**: independent numerical/native save/reopen gates
PASS, but required visual assembly/control verification and actual GUI demo
memory remain unrun. Post-quit exact preferences/vendor-signature checks are
PENDING. The owned host is retained ready for an unlocked desktop. No native
retry, lock bypass, source modification, renderer or prompt35 work was launched.
Original failed attempts, all native03 evidence, model pairs and frozen source
are retained in examples/aircraft-assembly; private configuration contents are
excluded. Changed files cover the assembly domain/commands, native adapter/panel,
storage/demo, focused tests/harness, registered protocols, guide and evidence.
Limitations: illustrative supported primitives/uniform mass assumptions only;
no physical/flight validation or larger-model capacity claim. Next eligible
prompt: **34**, finish the listed GUI and preservation checks after unlock.

34 retention checkpoint PASS: examples/aircraft-assembly now contains145files/
1,293,826B, current inventory SHA256
af02a4dc5738b0dfacf6938708a5ae5a85ab7784b8a849135605ad52b32f5c8c.
All129 original pre-GUI listed files are retained byte/mode exact (original
README and manifest are preserved under history/pre-gui). Current acceptance,
three final portable matrices, static/native summaries, guide snapshot and
separate locked-GUI observations are included. All24 native execution-source
hashes still match native03. This is bounded file/recorded-evidence replay, with
zero new tests/native jobs/process queries/signals; private preferences remain
excluded. See evidence/prompt34-acceptance.json and
evidence/prompt34-artifacts-current.json. Overall34 remains **BLOCKED**;
next eligible34.

Checkpoint6e5b117 is committed with a clean working tree. Whitespace review
passes for source/docs/evidence excluding six retained raw native `.log` files;
the unfiltered check flags their original trailing blank line at EOF. Those
logs remain byte-identical to execution evidence and are deliberately not
normalized. This is an archive-format observation, not a native/test failure.


34 unlocked continuation: fresh16:17:19UTC observation shows desktop unlocked,
but actual memory pressure2; it remains2 after the user closes unused apps.
No assembly open/create/edit/tessellation or new planned GUI workload ran.
CUA instead bound an extra default Start window with unsafe item views, then
Terra issued Quit before independent ownership validation. Save was disabled,
no save prompt appeared, and full document inventory was not queried. Preserve
this ownership-check failure and do not call it an assembly UI observation.

The actual owned raw host78558 has no bundleID and no CUA inventory surface.
After fresh identity validation, NSRunningApplication normal termination
returns true; process absent, owned command-session exit0, no matching weekly
host remains. Strict closure initially FAILS on244 added bytecode files and
global preferences change to3cf73674…983. Full named failure output is retained.

Recovery PASS: every codesign-listed addition is a regular __pycache__/*.pyc;
all244files/5,113,951B preserved byte/mode exact in ignored quarantine outside
the bundle. No sealed resource/signature/security setting changed. Changed
private prefs retained ignored; original native03 backup verified against
recorded43a93944…e406/mode420, restored atomically after all hosts closed. Exact
preferences now match and strict deep vendor seal exit0. See
evidence/prompt34-gui-01/baseline-recovery.json. The initial FAIL remains intact.

Prepared but UNRUN: registered LaunchServices GUI02 command, exact hook, isolated
minimal profile, startup-only macro and verified native03 working pair. Plan
SHA256 e4253102016bb3d48d04d0c14bc4ec1702c7d8e6c21a8729369900482a1e28d2
at evidence/prompt34-gui-02/launch-plan.json. Installed open-h verifies arguments;
help exit1 is documentation output, not a launch/test result. Actual registered
startup/hook/CUA binding remain unverified. No host launch until fresh normal1,
zero matching processes, original preferences and vendor seal0. No model opened
by the new plan. Existing382-test three-environment and native03 results remain
valid with unchanged product source; no numerical suites rerun.

Current **BLOCKED** reason is memory pressure2, replacing the resolved desktop
lock. First-host closure/preservation is complete after recorded repair. Visual
assembly controls, panel SaveAs/reopen and actual demo GUI memory remain UNRUN.
Changed files this continuation: GUI observations/recovery manifest/named seal
failure and pass, prospective registered launch/macro, guide/environment/profile/
README/decisions/progress/current acceptance records. Next eligible **34**.

34 final preparation snapshot now observes normal1. The previously blocking
warning2 has cleared. Register/commit GUI02's prepared plan, then require fresh
normal1/zero-host/preferences/seal preflight immediately before actual launch.
Current task state returns **PENDING** while the registered GUI retry proceeds;
no assembly GUI pass is claimed. Macro Python3.10 syntax-only parse PASS and
all24 native execution source hashes still match native03. Next eligible34.


34 registered GUI02 actual launch PASS at normal1, launcher84712/GUI84713,
real bundleID org.freecad.FreeCAD, effective scoped hook and zero startup docs.
CUA sees the intended app and isolated safe profile. Public panel opens copy,
shows ILLUSTRATIVE/not flight-ready, shared wing2, missing sensor/known1.55kg.
Actual sensor.015kg Apply yields1.565kg and expectedCG(.01629392971246007,0,
−.007412140575079861)m, revision1. Panel SaveAs/reopen preserves those values.
Actual GUI RSS startup/opened/edited237904/305568/260688KiB (point snapshots).

Visual **FAIL**: blank viewport persists after panel Fit/native isometric/FitAll.
Read-only native console finds all10link viewVisibilityFalse, all7definitions
hidden, nonzero link/definition shapes and correct targets. Saved native03
Document.xml has allApp.Visibilitytrue/noGuiDocument.xml; GUI02edited has
AppLink.Visibilitytrue but savedGUI.Visibilityfalse. Default-false explanation
is rejected: source proves App.Visibility defaultsTRUE. No mass result changes.

Pinned source identifies Restore calling startRestoring (hidesVP), generic
finishRestoring resyncing App.Visibility for files without GUI XML, but Link's
override omits that basecall. Register view-restore erratum and actual XML proof.
Fix only headless-file opening: after native restore apply App.Visibility to
physical link views; leave explicit saved GUI visibility untouched. Initialize
new GUI-created Part::FeaturePython default view provider via supported Proxy0;
actual GUI02restoredprototypeProxy1 means that was not its observed cause.

GUI02normal Quit/launcherexit0, exact global prefs and unchanged sourceworking
pair PASS. Strict vendor seal initially FAILS on one added ascii bytecode cache;
creating process unknown, thumbnail extension remained. Preserve only that
individually listed regular addition outside the bundle; strict seal nowPASS0,
prefs still exact. Do not claim no pre-site cache writes or blame the extension
without attribution. All original FAIL output retained separately.

Current34 **FAIL** in-scope visual gate, correction implemented/native+GUI retry
PENDING. Focused20portable checks PASS including SYNTHETIC ZIP state/invalid
metadata boundaries. Register/commit source-pinned native04 plan before replay;
physics/expected values/tolerances unchanged, add headless visible/hidden-state
persistence and mass-inclusion assertions. Next eligible34.

Native04 prospective planSHA
432641afe876eb20b1966e3f3ccde575800405464b2a7bbd96a94990cd708fd7
pins28 source/proof files and unchanged resource/physics limits. Focused20tests,
Python3.10 scoped source/macro syntax and Ruff lint/format PASS before execution;
native04 and GUI03 remainUNRUN at registration. Native03 remains historicalPASS,
not a source-current pass for this newly corrected adapter. Preserve full382
prior matrices separately; final current-source regression is pending.

34 native04 current-source replay **PASS** undere2967b6/registered432641af…708fd7:
bootstrap85295/.863s, create85298/1.682s, reopen85301/.544s, allownedclosed,
28sourcefence unchanged, preferences exact and strict seal0. Original numerical
fixtures/clearances/mass/CG/inertia/save/reopen/cache PASS; added headless visible
baseline and hidden-instance display persistence/mass inclusion PASS. Console
has no GUI view providers, so this is not the visual fix acceptance. See
evidence/prompt34-native04-summary.json. Current full regression stillpending.

Registered GUI03 uses verified native04 working copies; prospective planSHA
53cfd1e7e25698087b9ed30594f83a87c5e9639d8a16087fa6911410f786bfae
adds actual headless-visible display, newGUIprototype rendering and savedGUI
hidden-instance preservation to the prior publicpanel/memory/closure checks.
Initial GUI02visualFAIL remains the current observed visual result until this
fresh attempt runs. Require fresh normal1/zerohost/preferences/seal beforelaunch.
Next eligible34.

34 GUI03 startup verified at normal1 but postlaunch pressure immediately became2;
no model opened. Known empty host closed normally, preferences exact. Single
added ASCII bytecode cache again retained outside bundle and strict seal0 after
recovery; creating process unknown. This attempt is BLOCKED on resources, not
a visual rerun or a failed numerical fixture. User reports freeing more memory.
Prepare GUI04 with the same source/native04 copies, final planSHA
da97089814bda64e6c058f27814f74dbdd6fb02af932a1ca8e2bdb0db60cc1d0.
If startup pressure changes2, retain the known-empty host idle, do no model work,
and wait for actualnormal1 rather than repeat startup allocations. Freshnormal1
remains required before launch and model work. Native source remains unchanged;
current full portable regression deferred until GUI closure. Next eligible34.


34 final acceptance **PASS**. Current-source native04 independent transform/
mass/CG/inertia, clearance, save/reopen/update/cache and hidden physical-mass
checks PASS. Actual registered GUI04 atnormal1 renders the headless example and
fresh GUI-created aircraft. Native GUI readback10visiblelinks/7hiddendefinitions
matches visual inspection. Sensor.015kg panelApply gives1.565kg/expectedCG;
public SaveAs/reopen preserves revision1. Explicitly hidden physical link stays
hidden after savedGUI reopen (9visible/1hidden) with totalmass1.565kg unchanged.
Screenshots were inspected through CUA; no image file was saved.

Measured GUI RSS startup/opened/edited314416/280080/306928KiB are point samples,
not peak/allocation/whole-application capacity claims. GUI04 closes normally,
launcherexit0 and fresh GUI absence; exact original preferences/source working
pair PASS. Single added ASCII bytecode file retained outside bundle; creator
UNKNOWN. Final strict deep seal0 and release native/JSON hashes/modes PASS after
all checks. All original startup/API/ownership/visual/resource/closure failures
and recoveries remain separate retained evidence.

Current full regression **384tests PASS in each** developer3.13.0(41.221s),
embedded3.13.18(40.203s), worker3.13.0(40.917s), zero failures/errors/skips.
Scoped236Python/37macro Python3.10 grammar and Ruff lint/format PASS on same
source; all28 native04 source hashes still match after tests. See
evidence/prompt34-acceptance.json and prompt34-final-preservation.json.

Changed files: independent assembly model/commands/demo/storage; FreeCAD link,
view-restore/panel/service integration; native harness and focused portable/
live fixtures; source/API/coordinate/visibility protocols; guide/environment/
profile/decisions/evidence and retained example pairs. Limitations: editable
box/X-cylinder primitives, assumed uniform illustrative mass, legacy wing/MCP
scope unchanged, no physical/flight or larger-capacity claim. Next eligible
prompt: **35**. Artifact final inventory follows before advancing.

34 archive closure PASS:265files/2,365,320B, inventorySHA256
3e5f87260659517588c83f2bed6acdeee3e6728461f6bec55915729f9928207f.
All224 preceding files retained byte/mode exact, with previous topREADME/manifest
under history/pre-final. Complete native04/source/proofs, all prior native and
GUI failures, GUI03resource stop, GUI04observations/edited+hidden native/JSON
pairs, three384-test matrices, guide and final preservation included. Private
configuration contents and bytecode caches excluded; exact90B startup hooks
retained. Packaging itself launches no app/job/test/process query/signal. Scoped
whitespace checks exclude byte-exact historical raw `.log` outputs. Task34PASS;
next eligible **35**.


## Prompt35 - Map aerodynamic loads to structures

Status: **PENDING** implementation/native acceptance. Prerequisite34 PASS is
committed28691ca. Read current progress/decisions/scope/environment and exact
playbook page40; rendered page inspected. No35solver or GUI workload has run.

Selected initial scope is an explicit mathematical prismatic wing, not imported
CAD/CFD: chord.2m, semispan1m, thickness.04m, FRD coordinates. Top receiver is
an affine rectangular Q4 grid associated with native fully integrated C3D8 solid
nodes. Transfer known absolute/reference pressure patches and piecewise linear
sectional forces through common-refinement integration (2×2/1D2-point Gauss).
No nearest-neighbor redistribution or posthoc resultant fitting. Geometry UUID,
revision/hash, sourcecase, frames, units and moment origin remain explicit;
stale/mismatched/unsupported interfaces are refused.

Before native data, register80-cell right-wing pressure and asymmetric-section
cases, then160-cell explicit mirrored full-wing case. Mapping component/L2
force and moment residual limits1e−10; native corrected-support component/L2
limits1e−4, with max(sourceL2,1N)/max(sourceMomentL2,1Nm) scales. Closed-form
pressureF=(0,0,−7.4),M=(−3.7,.74,0); sectionF=(−2,0,−5),M=(−3,.29,7/6);
mirroredsectionF=(−4,0,−10),M=(0,.58,0), SI aboutorigin. Source/target meshes
differ; sourcecuts and explicit single-owner rule handle sectional grid edges.

CalculiX RF includes applied CLOAD on fixed nodes. Recover physical support
R=RFprinted−actual decoded CLOAD_FIXED; keep rawRF and root applied loads,
never drop clamped loads from transfer. Record mapping/serialization/solver
error separately. Primary method/manual/source facts and independent derivations
are retained in ignoredtmp/prompt35/reference before any solve. Source-execution
plan must be committed before native work. One heavy worker, normal1, existing
512MiB/120s native/140s parent bounds and modest pilot remain required.

Provide source/mapped load visuals. Label one-way static coupling, illustrative
geometry/material, full-integration bending stiffness limitations, no contact/
composites/free couples/deformation feedback/actualCFD/flight/flutter claim.
Current gate UNRUN; next eligible35.

35 implementation checkpoint: independent typed analytic source/receiver models,
common-refinement mapper, explicit pressure reference/normal and mirror/rotation,
stale-geometry guards; separate C3D8 mesh/deck semantic verifier and two-table
U/RF parser; immutable capture/worker/accepted raw replay, conservative root-load
reaction bookkeeping; guarded pilot/study runner and lazy load figures. Added
N/m to explicit quantity units. Native and figure gates remain UNRUN.

Current focused26 checks PASS:11 independent analytic mapping fixtures,5 native-
format/SYNTHETIC reaction checks,10 capture/runner provenance/refusal checks.
Runtime installation admission is mocked in portable capture tests; no native
solve is implied. Prior full407 developer tests PASS before three additional
runner hardening tests; final current410-test matrix remains pending. Static
246Python/37macro Python3.10 syntax and Ruff lint/format PASS.

Read-only independent method/input/reaction review finds no blocking physics
defect. A separate orchestration review identifies/fixes pilot/study binding to
actual accepted monitor/source/frozen bytes and guards cleanup-query failures so
the original failure/finalrecord survive. New SYNTHETIC tests verify these cases;
no prior35native output exists. Selected protocolSHA
566b90d3a86e7ab90f9fc3ed2855ed079e3530cb1a184533ce0b8fdf4244df44.
Prospective native planSHA
47c2ec5066e36c25b4761e3f7ef61cc75359da987b39ce0800172743f5b48a01
pins17implementation files, runner/shared harness,6reference JSON records and
unchanged resource controls. Commit registration before pressure_right pilot;
review actual PASS/resources/cleanup before expansion. Next eligible35.

35 acceptance: **PASS**. Three actual first-pass native CalculiX2.23 cases run
under committed78f63eb/plan47c2ec5066e36c25b4761e3f7ef61cc75359da987b39ce0800172743f5b48a01.
Pressure pilot passes before asymmetric right/full mirrored expansion. All exit0,
normal1, source17+runner/shared harness exact, fresh owned PID/group absence.
No35native failure or repeated solve. Mapping normalized force/moment L2 maxima
1.20e−16/6.97e−17 meet1e−10; native corrected-support maxima1.51e−6/9.27e−7
meet1e−4, with all component and serialized-input gates separately PASS.
Physical support is rawRF minus actual fixed-node CLOAD; retained sectional
rootforces are(−4/75,0,−.11)N and twice that for the full wing.

Native observed time.07727/.01926/.02243s; child-lifetime peakRSS9,109,504/
9,158,656/10,207,232B. These modest reference runs do not establish capacity.
Three final source/transferred-load PNGs pass direct and independent manual
artifact review. Header/tick-overlap layout failures and all exact producer
snapshots remain retained. Presentation-only fixes do not alter numerical
execution sources or criteria. No native GUI host or actual CFD is used in35.

Current full regression **412tests PASS in each** developer3.13.0(42.001s),
embedded3.13.18(40.608s), worker3.13.0(41.843s), zero failures/errors/skips.
Portable/SYNTHETIC lifecycle checks and saved-native raw replay are labelled
separately from actual solves. Scoped247Python/37macros Python3.10 syntax,
Ruff lint/format PASS. Release pair/preferences byte/mode exact; strict deep
vendor signature exit0. See evidence/prompt35-acceptance.json.

Changed files: independent source/receiver/mapping model and units; C3D8 mesh,
deck verifier, DAT parser, reaction assessment; immutable capture/worker/runner,
load plotter and focused portable/raw-data regression tests; registered method,
source/hand derivations, guide/environment/decisions/evidence and retained cases.
Limits: prescribed analytic loads on affine prismatic mathematical geometry,
one-way static equilibrium only. No stress/deflection accuracy, imported CAD or
CFD, contact/composites/free couples, aeroelasticity/flutter or physical/flight
validation. Final archive closure follows; next eligible prompt **36**.

35 archive closure PASS:294files/7,078,553B, self-excluding inventorySHA256
f83116b23f31e033171f6a754545d958e33e6efe7479a087a93fcb3f6065e159.
All234 initial files retain exact bytes/modes, with original topREADME/inventory
and receipt under history/pre-final. All five figure iterations, exact producer
snapshots, failed/final manual reviews, current guide and16evidence JSON records
are retained. Final figure URLs resolve. Current receipt is
evidence/prompt35-artifacts-current.json; initial receipt remains unchanged.
Packaging launches no tests/apps/native/render/process queries or signals.
Corrected tracker34's stale PENDING to match its prior committed acceptance.
Task35 PASS complete; next eligible **36**.


## Prompt36 - Add bounded performance and stability studies

Status: **PENDING** implementation/acceptance. Prerequisite35 PASS is committed
558a66f. Read scope/environment/progress/decisions and exact rendered playbook
page41. Existing VSPAERO/XFOIL/SU2 adapters expose no verified dedicated stability
derivatives; the VSPAERO last-two-wake CL check is not static stability. Separate
native engine source capabilities remain uncaptured/unverified by these adapters.

Selected bounded subset: wing loading; steady wings-level lift/drag/shaft-power
feasibility using explicit linear lift/parabolic aircraft drag and piecewise-
linear propulsion data; local fixed-control longitudinal CG sensitivity from
explicit CZ_alpha/Cm_alpha. Force/power feasibility is not pitch trim. Require
provenance, geometry revision/configuration, SI/radians, declared aerodynamic/
propulsion intervals and atmosphere. Missing blocks stay missing; no automatic
wing/airfoil result→aircraft polar/CLmax. Stall speed requires separately justified
complete-aircraft CLmax with its own flow envelope. No extrapolated predictions.

Verify an independently worked mathematical force/power case and a documented
MIT B747 local derivative case. The latter uses equilibrium STABILITY axes,
not an unstated fuselage-FRD conversion. Origin is the source referenceCG with
unknown absolute MAC-LE location; +h means aft along source stabilityX/cbar.
Only derivative/reference translation is assessed, not re-trim or dynamic/control
response. Record saved immutable inputs/results and per-study invalidation.
No native36 solver, GUI or physical action is proposed. Gate UNRUN; next36.

36 implementation checkpoint: bounded immutable input model, explicit complete-
aircraft coefficient/CLmax scope and source/geometry digest; pure algebra with
missing/out-of-range refusal; saved source/input/result records and replay;
public evaluate/inspect CLI. Focused17 arithmetic/reference/refusal/persistence
checks PASS. Independent math and provenance reviews report no remaining blocker
after fixing source capture order and narrowing freshness to declared current
inputs. Live CAD remains unobserved. Geometry-digest changes invalidate every
study even if IDs/scalars stay unchanged. Native integrations are not exercised.
Final public saved cases and current429-test three-runtime matrix remain UNRUN.

36 acceptance: **PASS** for the registered bounded analytic subset. Actual public
CLI creates/replays two saved cases under2682827;12independent comparisons match
predeclared1e−12 absolute/relative arithmetic gates. Mathematical W100N/S2m²
case gives50N/m² wing loading and, at20m/s,11N drag/220W propulsive/275Wshaft
required power with20Wpropulsive surplus. A separate documented MIT B747 case
matches CZalpha−4.920186986557391/Cmalpha−1.023106312290922perrad and derived
relative neutral-reference shift.2079405345947594chord/1.730897009966777m.
Source stability axes/originalCG origin and unknown absolute MAC-LE/fuselage
incidence remain explicit. No re-trim/new native derivative result is claimed.

Public changed-weight inspection marks loading/power/stall stale; absent current
context gives unknown_stale for all. Missing and out-of-envelope data have no
numerical prediction. CLmax is absent in both saved cases, so no aircraft stall
speed is generated. Dedicated adapter stability derivatives remain unavailable.

Full current **429tests PASS in each** developer3.13.0(41.706s), embedded3.13.18
(40.707s),worker3.13.0(41.491s), zero failures/errors/skips;17focused formula/
reference/refusal/persistence checks included. Scoped251Python/37macros syntax
and Ruff lint/format PASS. Post-matrix source/case replay, original release and
preferences byte/mode exact, strict deep vendor signature exit0. Independent
math/provenance reviews find no remaining blocker. See evidence/prompt36-acceptance.json.

Changed files: independent preliminary model, source/geometry/unit bounds and
dependency fingerprints; immutable saved-study adapter and public CLI;17focused
tests; primary-source/independent numeric/capability registrations; method guide,
environment/README/decisions/evidence and saved example cases. Limits: declared
reference geometry/current inputs, no liveCAD observation; conditional force/
power feasibility is not pitch trim; static local derivatives are not dynamic,
control, aeroelastic or flutter analysis. No solver/GUI/physical actions run36;
physical/flight validity unestablished. Archive closure follows; next eligible37.

36 archive closure PASS:43files/429,139B, self-excluding inventorySHA256
8e6409e7f907ce7d962be1030a46a659a12aa59adb95879a3d1ec4cdc4ec0cf1.
All14original case/source/input/result files and28staged files remain exact
bytes/modes. Retained12small reference records,10final evidence JSONs and final
guide snapshot; full third-party publications/configs/caches excluded. Packaging
adds no tests/calculations/replay/native/UI/process queries or signals. See
evidence/prompt36-artifacts.json. Task36 PASS complete; next eligible **37**.


## Prompt37 - Build engine display components

Status: **PENDING** implementation/acceptance. Prerequisite36 PASS committed
c9f6ab6. Read current progress/decisions/scope/environment and exact rendered
playbook page42. Actual engine family remains **UNRESOLVED**; no operating RPM,
thermal/pressure/material-allowable/fatigue or operational rotor claims.

Plan a bounded illustrative display assembly using existing common assembly
commands/instances, mechanical sleeve sketch/revolution recipes for hollow casing
and hub, cylinder shaft and patterned box display vanes. Extend the existing
submodel with a sleeve and independent analytic volume/CG/inertia; preserve
legacy shape/schema behavior. Build native dependencies outside Proxy.execute.
Dimensions/count/axial placement get a typed command/panel; stable indexed pattern
identities survive edits. Keep missing masses explicit and test complete sourced
mathematical density separately. Validate solids/transforms and actual clearances.

Add a derived exploded inspection without changing source placements/mass. Reuse
verified mesh export/publication and print-profile checks for a small static
display component. Check parameter/count edits, stale rejection, save/reopen,
pattern identities, independent native geometry/mass and actual exported mesh.
Native/UI work is UNRUN, requires normal pressure1/oneheavyworker/registered
source fence/scoped launch hook and preservation. Terra handles actual UI.
Next eligible37.

37 implementation checkpoint: typed display parameters/generation and commands,
existing sleeve graph extended with an explicit X orientation, annular assembly
volume/CG/inertia and owned-child graph validation; shared links/ordinal IDs,
transactional preset edits, mass/pose editor, derived exploded inspection and
existing verified-mesh/static-profile export path. New named display panel/menu.
DefaultZ recipe behavior is explicitly included in prospective native checks.

15focused portable checks PASS (11domain/child-error and4SYNTHETIC orchestration).
Full current444 developer tests PASS42.514s; scoped258Python/38macros grammar and
Ruff lint/format PASS. Native37 and actualGUI remain UNRUN. Read-only review
identified/fixed child dependency Invalid/Error rejection to prevent stale cached
geometry admission. Shared harness now retains PID/native-launch state immediately,
guards absence/final source/pressure/monitor-write errors, preserves the primary
failure and independently attempts vendor preservation; synthetic negatives pass.

Prospective selection fixes initial and edited volume/CG formulas, seven canonical
native clearance pairs/tolerances, count/pose/stale/save/reopen/negative graph/
3MF checks and512MiB/120s/normal1 resource guards before any native output.
Register source fence/plan and commit before launch. Next eligible37.

37 native01 **FAIL** retained under tmp/prompt37/native-01. Registered45sources
in5f33e8d remain exact. Bootstrap PASS, create phase passes legacyZ recipe/edit
then create_engine_display returns the production-sanitized host_error. No new
display accepted and no reopen phase. Both owned processes/groups freshly absent,
pressure normal1, sampledRSS≤113,115,136B, prefs exact and vendor seal0 before/
after. Preserve native01; fixture-only transparent handler observation now records
the underlying exception without repeating a command inside an attempt. No
geometry target/tolerance/resource policy changes. Register02 before diagnostic
retry; overall37 remains PENDING acceptance.

37 diagnostic native02 **FAIL** retained, same preserved source/preferences/seal0
and fresh owned absence. Exact handler traceback identifies an API mistake in
_validate_sleeve: installed Part::Revolution.Angle is float, not a Quantity with
.Value. Correct direct degree comparison; add actual type/value observation to
the next fixture and retain factual angle-api-observation.json. No geometry,
numeric tolerance or resource limit changes. Register03 before another native
attempt. Overall37 acceptance remains PENDING.

37 native03 **BLOCKED by resource admission**, raw harness FAIL retained. No
FreeCAD process launched: pressure was1 at driver preflight, then2 immediately
before bootstrap. Empty samples/no PID/no signals in bootstrap-monitor.json;
source46-file fence remains exact. The angle correction is not yet exercised by
native03. Keep the registered512MiB/normal1 policy; continue independent records/
portable checks and use a fresh directory under the same unchanged plan only
when actual pressure returns1. No GUI launch is authorized by this resource stop.

37 initial failure-history archive PASS (preservation only):177files/1,520,331B,
self-excluding inventorySHA256
739996547f94fd729c79643852c3659ad07e4ebd1cdd4d594e00ab3093dc7b5a.
Native01/02failures, native03no-launch resource stop,45/45/46 frozen execution
files,3plans and exact startup hooks retained.12configuration files excluded;
only their size/hash/mode metadata retained, no private contents. Packaging adds
no native/test/replay/process activity. See evidence/prompt37-artifacts-initial.json.
Current task37 status **BLOCKED** on actual normal-pressure admission and later
native/UI verification; implementation is distinct from acceptance. The user was
asked to free remaining unused apps/windows while independent checks continue.

After the user freed memory again, actual pressure returns1 and the full current
444-test matrix passes in developer/embedded/worker. Native04 (same registered03
source/policy) passes startup and legacyZ, then fails a sketch-expression binding
comparison after the corrected direct angle check. Owned processes/groups absent,
source46 exact, prefs exact, strict seal0. Preserve04. Add fixture-only structured
actual/expected binding observation to the validation exception, still masked by
production dispatch, to inspect host canonical syntax before changing validation.
No geometry/tolerance/policy changes; register another diagnostic plan before
launch.37 remains unaccepted; former resource block is resolved at this observation.

37 diagnostic05 again has **no host launch**: actual1→2 between driver and phase
admission, exact source/prefs preserved. The binding form remains unobserved.
Keep this raw record; avoid another immediate resource retry. Add a bounded idle
admission deferral (driver and phase, maximum30s each) that repeatedly reads the
actual flag and can start only at1; elapsed time never authorizes work at2.
Native512MiB/120s/serial/disk limits and all numerical targets stay unchanged;
phase wait consumes phase elapsed/deadline. Warning/no-start classifiesBLOCKED.
New SYNTHETIC tests prove2→2→1 precedes Popen and elapsed expiry at2 never launches.
17focused portable tests PASS. Primary constraint API facts recorded, but do not
change binding validation until the actual host representation is captured.

Native06 reaches actual model creation at normal1 and **FAILS** the same strict
binding comparison, now with exact observed data: native target keys are
.Constraints.StartX/.Length/.Width, while the setter accepts the unprefixed
spelling. Parameter expression values already match exactly. Angle is now
observed float360degrees. Source48/prefs/seal0/fresh owned absence PASS; no
accepted display from06. Retain actual expression-api-observation.json and fix
only the expected leading-dot canonical target keys, additionally reject extra/
duplicate rows by exact count. No expression-value relaxation, geometry/clearance
target or native cap changes.17focused portable checks PASS; register49-source
plan before07. Overall37 FAIL/fix in progress, next eligible37.

Native07 refuses before host launch because the caller supplied an incorrect
registered-plan SHA; raw failure preserved. No source/geometry action occurs.
Native08 with the actual registered SHA **PASS** all3fresh phases: legacyZ/X
recipes, actual seven-pair clearances, cached-invalid child negative+abort recovery,
parameter/count/mass/pose/stale tests, derived inspection, save/reopen exact pattern
and actual static3MF topology/scale. All49sources unchanged, owned groups absent,
prefs exact and strict seal0. Getter Angle observedfloat360; exact named target
paths now match. Expected negative request errors are retained, not new failures.

Before final visual testing, static review restores the existing export-root
symlink check on the base exports directory before making its new display child.
Add portable and owned-native negative boundary checks; no user external path.
Focused05 records one test assertion FAIL from macOS /var→/private/var alias;
correct expected successful path to its canonical resolved form. Focused06 then
18checks PASS. No geometry/tolerance/resource target change; register50-source
plan and rerun the small native cohort before Terra actualUI. Overall37 pending
final native/UI acceptance; next eligible37.

Native09 **PASS** on final50-file source fence/codeba8eb77, registered plan07 SHA
081a2672392805960b826e379703c27352fcd0b849eb9f92ff65ffd7bf67c27c.
All3fresh processes pass, including actual exports symlink refusal with unchanged
owned target followed by valid3MF export and fresh-process reopen/export. Existing
geometry/clearance/identity/mass/negative-dependency/source-copy gates remain PASS.
Normal1 throughout, sampledRSS max157,663,232B; phases.759/1.480/.651s. These
samples are not whole-system capacity or lifetime peaks. Source50/prefs exact,
strict seal0 before/after, fresh owned PID/group absence. See native-summary.json.

Preserve historical444-test matrices under prompt37-444-* names. Current final
447-test matrix is running on the final source after18focused checks PASS; no
source edits planned. Terra read-only preflight observes unlocked session,
normal1/no weeklyGUI and prepares disposable GUI01pair/startup/profile plan,
not launched. Root reviewed its plan/startup/ownership/zero-doc gate; actualUI
waits for the portable matrix. Overall37 **PENDING actualGUI acceptance**, not
blocked by prior corrected failures. Next eligible37.

Final447 tests PASS in all3runtimes (developer41.755s, embedded40.719s,
worker41.924s), zero errors/failures/skips; scoped258Python/38macros staticPASS,
source50 exact. GUI01 starts registeredPID96605 with verifiedhook/zero docs/normal1.
ActualCUA observes headless sample transparentcasing/shaft/hub/pattern and changes
count10/L44/rotor20 to8/L42/rotor19, revision7. FreshSaveAs/close/publicOpen
preserves these values. Exploded click has no observed derived document; later
read-only App.listDocuments shows onlygui_edited, completion UNVERIFIED. Pressure2
blocks furthermodel/create/export actions. Hostresponsive/idle and closesnormally,
launcher0/PIDabsent, prefs/sourcepair exact. No freshGUIcreation/exportUI pass yet.

GUI01 closure strictseal **FAIL** on one added encodings/ascii.cpython-313.pyc,
creatorunknown. Preserve rawfailure and exact2780B/SHA
5c53dcc31625a85273641de6bea940e23803bb4206e419a6575a7b09c09fcc16 outsidebundle
after provingunlistedinCodeResources/copyexact; removeonlythataddition. Manifest
bytes unchanged, strictdeepseal0 afterwards. This is not a no-write/pre-site
guarantee. See gui01-observation/vendor-restoration records. Normalpressure1
returnsafterownedhostclosure. Terra retriesremainingGUI02usingreviewedtemplate,
one model/view, freshcreation/staticexport first, optionalexplodedlast. No source
edits or otherheavyjobs; overall37 stillPENDINGactualGUIacceptance.

37 final acceptance **PASS**,2026-11-17 local. After the user frees more memory,
GUI02 fresh public Create visibly renders the default8-vane display with family
UNRESOLVED and massUNAVAILABLE. At pressure2 no new model/export actions run;
actualnormal1 later permits public SaveAs/static3MF export and exploded inspection.
The export is6794B,576facets,64×64×40mm, SHA256
500b1d7844d3b22ac224e2951f2421dc9ef9801380153815a3753ba952dcfc63,
matching the panel receipt. Separate derived document visibly separates casing,
shaft and rotor with source tab retained. These are actual manual observations;
CUA screenshots were inspected but not saved. GUI01's earlier unverified click
and resource stop remain historical, not retroactively passed.

GUI02 closes its owned documents/host normally, launcher0/PIDabsent. Its strict
seal initially FAILS on the same one unlisted2780B ASCII cache; creator unknown.
After fresh owned-host absence and manifest-membership checks, preserve exact
bytes/mode outside the bundle and remove only this reported addition. Manifest
SHA remains b3663e32842063661592b4838321a2c112fb66af4aff58df31e9e3112188e817;
strict deep seal0 is restored. No pre-site/no-write guarantee is inferred.

Final read-only preservation PASS: all50 implementation/reference files exact,
original preferences/release pair bytes/modes exact, native09 and GUI01 model
pairs unchanged, final strict vendor seal0. Native09 actual console/API gates,
447tests in each of3runtimes and258Python/38macros static checks PASS. Independent
read-only acceptance review finds the prompt37 gate supported. See
evidence/prompt37-acceptance.json, native-summary, matrix-summary, gui01/gui02
observations/restorations and final-preservation. Earlier failures/no-launch
blocks remain retained; physical printing/fit, operating behavior and materials
are unvalidated. Changed implementation is registered through ba8eb77; final
changes are guide/environment/assembly/README, evidence and bounded archive.
Next eligible prompt38: required engine family and intended use remain unresolved.

37 bounded archive closure PASS:573regularfiles/6,092,805B under
examples/engine-display, self-excluding inventory SHA256
b8446aa44d460c3b6e04b5225993d9ee90333588220657af2fd6a92a4efcbbf2.
All earlier attempts/metadata remain exact in place/history;42private configs and
2quarantined cache payloads are excluded with metadata only. Root independently
verifies every final inventory size/mode/hash, no links/config/cache payloads,
and all12 acceptance evidence hashes. Packaging adds no tests/native actions.
Current receipt: evidence/prompt37-artifacts-current.json. Next eligible38.

## Prompt 38 - Engine-analysis requirements gate

Date:2026-11-17 local. Status: **BLOCKED on required user inputs**; independent
requirements/interface work PASS. Prerequisite37 PASS, acceptance commit4c78883.
Read current progress/decisions/scope/environment and the actual PDF page43.
Engine family and intended use remain absent. The focused questions were asked;
no answer, preselected UI option or elapsed time constitutes a selection. This
is a missing-data gate, not a repeated permission request.

Changed files: domain/engine_requirements.py supplies immutable typed family/use/
selection-provenance and report contracts; scripts/check_engine_requirements.py
inspects strict bounded JSON without host/solver launches or file writes.
benchmarks/engine-analysis retains all-null actual selection, exact playbook text
and file-hashed accepted-capability audit. docs/engine-analysis-requirements.md
records the blocker, future adapter boundary and separate discipline/data gates;
README/environment/decisions and evidence records document the limited work.

Observed checks:

- 8focused portable tests PASS in developer3.13.0, embedded3.13.18 and worker3.13.0,
  zero errors/failures/skips. Actual child processes here are bounded requirements
  CLI probes, not physics workers; partial/evidenced choices never imply a model.
- 1all-package import-boundary check PASS with host/GUI/scientific modules forbidden.
- 3newPython files pass Python3.10 grammar and Ruff lint/format. Existing prompt37's
  full447-test matrix is historical; it is not a new full-suite run for38.
- Actual public CLI returns expected exit2 and a BLOCKED report with both choices
  missing, first_analysis/null and numerical_prediction/null. Malformed, duplicate,
  nonfinite, oversized and invalid-encoding input is refused in focused checks.
- Read-only preservation PASS: original preferences/release/saved pairs exact,
  prompt37 source50 exact, strict vendor seal0. No CAD/solver/UI job or install38.

See evidence/prompt38-independent-checks.json, selection-{developer,embedded,worker},
import-boundaries, selection-report and independent-preservation JSONs. Independent
read-only review finds no false readiness or silent selection. No engine numerical
result, operational limit, selected-module simulation or physical validation exists.
Family-specific primary references, first validated analysis, numerical contracts,
data/expert prerequisites, resource budget and ordered backlog depend on the actual
answer and remain unselected. No component map/material/operating value is invented.

Next eligible prompt remains38. Continue its dependent scoping after the user
provides electric propulsion/piston/gas turbine and intended use. Do not advance39
or implement engine physics while this required selection gate remains incomplete.

### 38 continuation - Gas turbine selected; intended use remains required

2026-11-17. The user's actual reply is **gas turbine**. Record gas_turbine in
benchmarks/engine-analysis/selection.json with the message reference; retain null
intended_use. Preserve the exact previous all-null selection and requirement-status
bytes in history. Prompt37 artifacts/reports retain their historical unresolved
family; no saved CAD model or display geometry is reinterpreted as an engine.

Status: **BLOCKED on intended use**. A focused question offers learning/reference,
aircraft propulsion sizing, or an existing engine; no option has been answered.
Continue only independent documentation/interface work while waiting. Correct the
selection-report reason to name only missing fields, so the recorded gas-turbine
choice is not requested again. Partial-choice checks verify that behavior.

Independent requirements research captures three primary MIT/NASA sources with
retrieval hashes. docs/gas-turbine-requirements.md and gas-turbine-proposal-01.json
propose one ideal constant-specific-heat Brayton power-cycle reference, its typed
input/output boundary, constructed exact arithmetic fixture and prospective serial
pilot budget. These are **proposals, not selected/executed engine analysis**.
The fixture's numerical inputs/expected values are deliberately constructed from
documented equations, not experimental data, hardware ratings or user operating
conditions. No numerical module is implemented while intended use is missing.

The ordered branch backlog separates system design/off-design performance,
component flow, thermal loading, structural life and rotor dynamics, with actual
data and acceptance evidence required for each. Missing maps/material data block
only models that depend on them. No installed upstream solver feature is promoted
to an accepted engine adapter. Specific engine architecture remains unknown.

Focused checks PASS:8tests in each developer3.13.0/embedded3.13.18/worker3.13.0,
one host-forbidden import-boundary check,3-file Python3.10 grammar/Ruff checks.
Actual public CLI returns expected2, family gas_turbine, missing_selection only
intended_use, and no numerical prediction. Original preferences/release/saved
pairs and prompt37 source50 remain exact; strict vendor seal0. No CAD GUI, solver,
engine-model calculation, installation or physical check occurs in this continuation.
See evidence/prompt38-gas-turbine-01-checks.json and its linked focused reports.

Changed files: selection/history, primary-source receipts/reference proposal,
gas-turbine requirements guide, field-specific report reason/tests, current scope/
README/display-guide/environment/progress/decisions and current status evidence.
Limitations: proposed numerical contract and reference have not been executed;
there is no real-engine performance, operating limit or physical validation.
Next eligible prompt remains38, pending intended use and final first-method scope.

### 38 final - Delegated scope and implemented ideal-cycle contracts

2026-11-17. User: **"choose this things yourself"**. This authorizes the remaining
routine scope decisions. Select educational/reference ideal constant-cp Brayton
power-cycle analysis; preserve the actual gas-turbine choice and prior missing-use
snapshots. Record that the assistant chose this use under delegation, not that the
user supplied an engine operating point. No further preference question is needed.

Prompt38 **PASS** for its requirements/contract gate. Typed immutable input,
ordered state/result contracts and mathematical validation are implemented in
domain/gas_turbine.py, exposed through scripts/check_gas_turbine.py. Constructed
MIT-equation fixture verifies temperatures600K/600K, net work300000J/kg and ideal
efficiency0.5, plus independent heat/work balances. This is actual ideal algebra,
not a stub or a measured/operating engine. Source/units/selection/assumptions,
nonfinite/invalid-cycle and inconsistent-result refusals are checked.

10focused tests PASS per selected runtime (developer/embedded/worker), one host-
forbidden import check PASS;264Python/38macros grammar and Ruff checks PASS.
An initial lint-only pass found long lines and was corrected before tests; the
initial10-test pass and final strengthened output-state checks remain separate.
No new full-suite run is claimed here. Original preferences/release/saved pairs
remain exact and strict vendor seal0. See evidence/prompt38-acceptance.json and
benchmarks/engine-analysis/selected-scope.json for source/ref hashes and evidence.

The separately proposed monitored pilot remains UNRUN at actual warning2; no heavy
engine worker is started, and no capacity measurement is inferred from lightweight
unit/CLI math checks. Prompt38 requires explicit scope/contracts/reference/budget,
not live real-engine implementation. Component-map, operating-condition, thermal/
material/life and rotor-dynamics data gates remain explicit BLOCKED optional
branches. Physical/operational validation is unestablished.

Changed files: typed ideal-cycle domain, CLI and tests, selected fixture/scope and
delegation/history records, AGENTS/scope/README/requirements guides, evidence,
environment/progress/decisions. Next eligible39. Correction: page44 explicitly
makes39 independent of unresolved38; the prior blanket instruction to hold39 was
too restrictive. Its prerequisite is36, already PASS. Preserve the old record as
history and apply the actual playbook dependency going forward.

## Prompt39 - Bounded preliminary span sweeps

Status PENDING acceptance. Prerequisite36 PASS; this task is independent of the
optional advanced engine data branch. Choose the existing validated release wing
as source and the existing36 analytic force/power calculator, with an explicit
assigned-coefficient assumption across listed span candidates. No new polar or
physical vehicle data is claimed. Default study uses25N chosen weight,20m/s,
spans900/1100/1300mm plus a visible duplicate,4attempt/10s budgets and explicit
lift/power/wing-loading constraints. Preserve the source CAD pair/active design.

Implemented immutable span-study/candidate contracts, actual private project/job/
input/result snapshots, serial owned mathematical children, cumulative budgets,
cancel/resume, exact cache binding/replay, failure retention, stale-source refusal,
ownership/link guards and a measured-cost prerequisite before larger studies.
The CLI prints estimates/counts/budgets/metrics and exposes candidate inspection.
New native candidate BREP rebuilding is unrun; geometry is domain-validated only.

Initial focused01 FAILS before any candidate child: manifest object dimensions
serialize as tuple in Python versus list in JSON. Compare their strict canonical
JSON digests rather than unequal Python container types; no numerical tolerance
is relaxed. Focused02 then11PASS; stronger job/result-tamper checks bring focused03
to13PASS. These raw reports remain distinct. Final developer full regression is
running after the last summary/settings test; actual public cohorts remain unrun
at this entry. Protocol: benchmarks/span-sweep/selection.json (16source hashes).
Next eligible prompt remains39 until acceptance evidence is complete.

Final39 source has14focused sweep checks, including changed-setting and tampered
job/output refusals. Full developer479tests PASS42.837s, zero failures/errors/skips;
268Python/38macros static/source16 fence PASS. The other runtime matrices and
registered public cohorts are still pending at this implementation checkpoint.

39 final **PASS**. Source16/commit1cd40fc remains exact. Full479tests PASS in all
3runtimes (42.837/42.176/42.517s), zero failures/errors/skips; static268Python/
38macros PASS. Actual public cancellation after observing an owned mathematical
child, normal reaping and explicit resume complete3unique spans plus a duplicate
in4attempts and0.192642s cumulative active time. Cached repeat changes no case
bytes and adds no evaluations. Actual zero-span failure/job metadata is retained.

Independent saved input/project/job/result reads verify all3points:900/1100/1300mm
require39.7013888889/39.7556818182/41.0240384615W under the assigned model, each
with25N lift. Revision/input/hash/ranking checks agree; owned children are freshly
absent. Original preferences/source release bytes/modes remain exact; vendor
seal0. See evidence/prompt39-acceptance.json and examples/span-sweep (74files).
The wrapper's final tool output was lost by undefined session-id storage after
completion; saved assertion-complete PASS/raw outputs were read independently
without rerunning/replacing the cohort. No native CAD/CFD or physical test is
claimed. Limits remain assigned coefficients/domain-only candidate geometry and
method-dependent ranking, with no global optimum, trim/stall or safety claim.
Changed: domain/controller/CLI/tests, protocol/guide, actual mathematical case
archive, source/cache/job checks and evidence/records. Next eligible40.

## Prompt40 - Constrained preliminary design optimization

PENDING acceptance. Read current progress/decisions and page45;39 PASS. Choose a
small standard-library discrete optimizer, with no actual multidisciplinary
coupling that warrants OpenMDAO. First prove the constrained quadratic known
answer; then use the39 controller around36's benchmarked preliminary model.
Grid spans800..1300mm at50mm increments, fixed25N lift/20m/s, objective minimum
shaft power, constraints100W/170N/m² plus propulsion/envelope checks. No gradient
method is used; the result can claim only best feasible evaluated grid candidate.

Implemented typed variable/constraint units, failure retention, bounded scalar
selection,3case measured pilot/11point grid/1fresh independent re-evaluation,
50digit Decimal power comparison and19-file source fence. All7focused optimizer
checks pass in the3selected runtimes; full486-test developer matrix is running.
Static272Python lint/format PASS. No actual public design cohort accepted yet.
Source: benchmarks/optimization/selection.json, docs/optimization.md. Source CAD
remains untouched; assigned coefficients/domain-only new geometry and physical
limitations are unchanged from39. Next eligible remains40 until public acceptance.

40 final **PASS**, registered19sources/commit24dff12 unchanged. Independent
constrained-quadratic proof selects x=.5 before actual design work. Public design
run evaluates3pilot+11grid+1fresh independent case within16case/30s budgets;
selected span1000mm requires39.53125W at25N lift and satisfies170N/m²/100W limits.
Three lower-span infeasible points remain. Fresh public study and independent
50digit Decimal power calculation agree at1e−12. Best evaluated grid point only;
no gradient/continuous convergence/global-aircraft or physical claim.

Full486developer tests PASS43.579s;7focused optimizer checks PASS per runtime;
272Python/38macros static PASS.14supervised child PIDs are freshly absent; the
independent subprocess completed/reaped with no PID retained. Original preferences/
release exact, strict seal0. All source/candidate/job/result records and actual
timings are in evidence/prompt40-acceptance.json and examples/optimization.
Changed: optimizer contracts/driver/CLI/tests, protocol/guide, public candidate and
independent-evaluation archive, evidence and records. The39 assigned-coefficient/
domain-only geometry limits remain explicit. Next eligible41.

## Prompt41 - Local macOS package and recovery

Status **PENDING native acceptance**. Prerequisite40 PASS. Implemented local0.2.0
deterministic ZIP, official FreeCAD metadata/layout, explicit payload inventory,
exclusive install/inspection/owned-only removal, runtime/dependency diagnostics,
copy-only snapshot migration, native migration fixture and installation/user guides.
Source/dev symlink and flat package layouts coexist. Optional dependencies remain
lazy/external. No project redistribution license/contact was supplied; preserve
UNLICENSED local evaluation and explicitly unresolved future redistribution terms.
No app signing, certificate purchase, registration, upload or publication occurred.

Public package is releases/0.2.0/AeroWorkbench-0.2.0-local.zip (599185B,
187files including self-excluded inventory; SHA256
76267dab261fb39bd9d1a6f269a6aeb3729893a0a3bfbb350c0ff7ad051b7a8f).
Second actual build is byte-identical. Actual fresh install/inspect/remove preserves
another addon. Installed CLI runs outside checkout under isolated Python. Modified,
unlisted, linked/traversal/duplicate entries and newer schemas refuse. Schema1
snapshot copy preserves IDs/geometry. No third-party runtime/data/preferences/logs
are bundled. See evidence/prompt41-package-io.json and payload-inventory.json.

Final495 portable tests PASS in developer44.097s, embedded43.712s, worker43.729s;
277Python/39macro static PASS. Initial focused01 path assertion failed because
macOS resolves /var as /private/var; expected path now resolves identically without
weakening isolation. Raw failure retained. Focused9package checks pass per runtime;
final developer9 and app-server10 pass after central-directory preflight and
client version metadata corrections. Portable process tests combine synthetic
lifecycle/injected failures with actual mathematical children, not live physics.

Registered native-plan-01 prospectively tests actual package discovery in an owned
clean user-data/profile, actual native create/edit/save/reopen, schema1 native
upgrade to2 with originals unchanged, future-domain-schema refusal, baseline-open
memory and rebuild timing. All phases require normal pressure1/one heavy worker
and pinned host/source/archive hashes. Native and manual GUI remain UNRUN at this
checkpoint; read-only Terra preflight found locked desktop. Unlock request pending;
no GUI launch or model mutation was attempted. A second clean Mac is UNRUN.
Next eligible remains41 until its actual feasible acceptance checks finish.

Native01 bootstrap PASS: actual installed module/version/user-data/hook and
FreeCAD metadata discovery confirmed. Create was stopped at the deliberately
conservative512MiB sampled stop (RSS574603264B, footprint515228704B, pressure1).
Its owned process/group exited on SIGTERM; source/preferences exact and strict
seal0. This is a retained resource-stop FAIL, not a geometry or migration pass.
Use the shared native harness's existing1GiB ceiling in a fresh registered plan02,
retaining normal-pressure1,120s and one-heavy gates. Prior baseline wing history
already records ordinary edits near1GiB; do not infer engine-display512MiB sizing
fits the native wing. Archive01 remains intact; no package payload change.

41 final **PASS**. Registered native02/commit1d581d8 bootstrap/create/reopen all
PASS in three distinct installed-package processes, pressure1 throughout. Actual
flat-addon discovery/metadata and module path verified inside FreeCAD. Native
wing create/edit/save/fresh reopen and schema1 legacy open/common recipe upgrade2/
fresh SaveAs/reopen PASS; original legacy pair unchanged. Newer schemas refuse.
Owned groups freshly absent; source38 hashes/preferences/original release exact;
strict vendor seal0. No native fixture is counted as a manual GUI observation.

Console bootstrap total0.735s, create0.828s, edit/rebuild0.655s. Actual open-wing
RSS609697792B, footprint387499112B, lifetime peak610484224B at that point. These
are console observations on M2/8GiB, not GUI startup or a total-machine cap.
Full495 tests PASS per runtime; reproducible package/instructions/license inventory
gate satisfied. Local archive examples/local-package retains both native attempts,
logs/monitors/results and generated pairs, excluding private configs/user homes.
Evidence: evidence/prompt41-acceptance.json. Clean second-Mac installation and
signing/notarization UNRUN; project redistribution remains unresolved/UNLICENSED.
Latest Terra preflight was locked; user now reports Unlocked and42 receives actual
GUI follow-up. Changed files: package/startup/version metadata, diagnostics/
migration, helpers/tests/fixture, localZIP/inventory/notices/guides, prospective
plans and actual acceptance records. Next eligible42.

## Prompt42 - Integrated release audit

Status **PENDING**. Read actual page47, scope, current progress/decisions and41
acceptance; inspect production code/fixtures rather than relying on summaries.
Audit found in-scope installed-addon defects: terminal required checkout-local
native library/shim, assistant required checkout-local MCP interpreter/server/
tool guide, and MCP version metadata stayed0.1. Correct explicit external native
directory/MCP interpreter selection and include project adapter/build sources and
tool guide, without bundling external libraries/SDKs. Preserve accepted0.2.0 and
create local0.2.1 for the fixes. External runtimes stay optional at startup.

Correct the portable runner's obsolete blanket SYNTHETIC-only classification:
current suites also run actual preliminary mathematical children. Old reports
remain unchanged and qualified by their acceptance records. Add invalid external
interpreter refusal and packaged-path tests, plus payload assertions for runtime
entrypoints. New full regression is running; final native/GUI/workflow evidence
is not yet accepted. User reports Unlocked; Terra freshly confirms actual unlock,
pressure1 and weekly-host absence. Prepare a fresh installed-addon observer and
prospective plan before any launch; freeze source while actual UI runs.

Candidate0.2.1/commitd4ef014:497 tests PASS all3runtimes,3actual MCP SDK tests
PASS; reproducible193file ZIP. Actual Terra GUI01 loaded the installed addon,
zero docs, created a wing, edited1040mm, Undo/Redo, SaveAs and public reopen at
revision2. Export/render/terminal/assistant remained UNRUN when CUA lost window
binding and actual pressure rose2. Owned host stayed alive with no recent crash
report; normal NSRunningApplication terminate completed, launcher0 and fresh
PID/group absence. Original preferences/source334 unchanged. Preserve partial
manual-controls evidence; do not call this a complete release workflow.

Postclosure strict seal identified only the known2780B ASCII cache addition.
After closed-host/absence/CodeResources-unlisted/hash/mode proof, preserve bytes
outside bundle and remove only that addition; strict seal0 and manifest unchanged.
Creator UNKNOWN. First nonverbose proof assertion stopped before mutation; fresh
verbose exact filename proof supplied the required evidence. See gui01-vendor-
restoration.json. Actual pressure returned1 after host closure.

Additional actual code review found completed render poll stopped its timer, so
a later edit could leave a false current label. Correct ongoing500ms lightweight
canonical-revision freshness updates, with image loaded once and no CAD rebuild
or mutation from the poll. Live postcompletion stale verification remains UNRUN.
Preserve0.2.1 and prepare0.2.2; fresh final matrix and a registered GUI continuation
will test exports/real rendering/stale/cancel/terminal/assistant. New independent
native checker will read actual UI pair/STEP and exercise rollback/history/
checkpoint/recovery/fresh reopen without overwriting UI originals.

42 final **PASS for the bounded local digital/research release gate**. Terra's
actual installed0.2.2 GUI continuation completed open/fresh SaveAs, STEP/mm,
binarySTL/3MF exports, visible CPU renders, real terminal marker/cwd/End and
Codex model-list connection/close without a prompt/design upload. A completed
preview stayed open across1080mm/revision3 edit and displayed the earlier-revision
warning; Undo/save restored1040. The redo_pending refusal was an expected guard.

Fresh installed native01 bootstrap/create/reopen PASS: partial-batch rollback,
Undo/Redo, checkpoint/recovery, fresh SaveAs and subsequent-process reopen;
independent native and STEP volumes/dimensions agree, UI originals unchanged.
Actual worker/API renderer cancellation PASS with live owned PID observation,
fresh absence/no partial accepted result and successful source render unchanged.
GUI Stop timing attempt remains UNVERIFIED. First cancellation preflight launched
nothing because normal cache retention had pruned the first render; two retained
successes are archived. Native plan/hash existed prospectively; a syntax error
prevented its prelaunch commit, so unchanged plan was committed after execution.
No source/criteria changed. Raw failures/partial statuses remain preserved.

Final497 tests PASS each runtime44.688/43.902/44.598s;278Python/41macros static
PASS.3SDK in-process/injected tests and separate actual installed stdio discovery/
offline errors PASS. Installed ideal-cycle/performance/optimization CLI pilots
PASS normal1 at0.062/0.055/1.150s; saved replay exact,15analysis optimizer repeats
1000mm/39.53125000000001W. Ideal-reference pilot clears only that earlier unrun
check, not a production engine worker. CFD numerical failures remain FAIL.

Original preferences/release, installed193file inventory/source336 exact;
14recorded owned PIDs freshly absent, strict vendor seal0 after exact unsealed
single-cache preservation/restoration. Creator UNKNOWN. GUI edit0.726s, retained
render5.036s; console bootstrap1.137s, cold GUI launch latency unmeasured. Actual
resource definitions/limits and full evidence are in final acceptance.

Changed: installed runtime paths/source inventory/version metadata, render
freshness, test classification/contracts, observer/native tooling, local0.2.2
package/guides, actual tests/manual/native/math/cancel records,338file generated
archive and final acceptance/scope records. See docs/releases/final-acceptance.md
and evidence/prompt42-acceptance.json. Advanced engine/aircraft/material/physical
print data, second-Mac and public licensing/signing remain unresolved. No
publication/purchase/design upload/manufacturing. Local checkpoint v0.2.2-local.
**Next eligible number: none;42 is the final playbook prompt.**

## Post-playbook model01 - CFM56-7B reference CAD

User authorized choosing any jet engine and starting actual modeling. Choose the
commercial CFM56-7B family: public EASA E.004issue07 envelope/stage topology,
DGCA nominal fan diameter and public CFM/FAA fan count. Read actual p13 table/
architecture visually; record primary source URLs/hash where download succeeded.
Direct DGCA/FAA downloads were non-PDF/403 respectively; web-parsed official PDF
facts are verified without inventing local PDF hashes. Full references not bundled.

Status **PENDING native build/acceptance**. Implement standalone project under
projects/cfm56-7b, preserving accepted0.2.2 product/package. Native constrained
profiles/revolutions/lofted blade prototypes/links and parameter expressions need
no custom persisted proxy. Cutaway sections,24fan blades,3LPC rows,9HPC rings,
annular combustor,1HPT/4LPT rows and concentric schematic shafts are planned.
Published anchors stay distinct from all estimated internal geometry, sparse
downstream repeats, walls/gaps and material colors. No operating or manufacturing
qualification, material data or numerical engine results are inferred.

Four independent portable geometry/arithmetic checks PASS; native create/export/
parameter-edit/Undo/Abort and fresh reopen are still unrun. Prepare prospective
one-heavy normal1/1GiB/120s-per-phase plan before native launch. Terra read-only
preflight observed unlocked desktop/pressure1/no weekly host; no app mutation.
Next eligible work is model01's actual CAD and visual checks, not a numbered43.

Model01 **PASS for first native model and delivered viewport preview**. Actual
native create/export/fresh native+STEP reopen PASS,158individual closed positive
component solids,26independent revolution-volume checks; shell360/Undo and length
edit/Abort PASS. Build0.678s, sampledmax RSS199245824B, pressure1 and source exact;
initial native preferences/strict vendor seal0. Four focused arithmetic/layout
checks PASS; application release source/packages were not changed.

GUI01 actual failure: native Link view provider has no ShapeColor. After normal
closure and exact known single-cache preservation/restoration, strict seal0;
fixed styling applies to native prototypes and links inherit appearance. GUI02
successfully opened/validated all158parts, saved standalone native cutaway and
1400x900actual viewport PNG. Root visually inspected and showed that PNG to the
user. Further CUA screenshot/orbit stopped on user-app-change indication; model
session left open for the user's viewing, no finalclosed-host/seal cleanup claimed.
Front-quarter/manual interactive check UNRUN. No source original was overwritten.

Changed: standalone projects/cfm56-7b layout/native generator, primary source
receipts, focused tests, build/view macros, model/STEP/preview, actual evidence;
scripts/model_reference_jet.py and project records. Evidence/model-first-pass.json
within that project records exact artifacts/limits. Internal stations/profiles/
wall/gap/downstream repeats remain schematic, no production or operating physics.
Next eligible work is refinement of this model on request; no numbered prompt.


## Post-playbook UI01 - Complete workspace redesign

User authorized replacing the whole interface and removing unused UI. Status
**PENDING native/visual acceptance**. Replace the flat24-command toolbar and raw
host/JSON diagnostics panel with a light native workspace: compact header,
component navigator/search/visibility, measured selection inspector, context
parameter forms, command palette and on-demand assistant/terminal. Move research,
recovery and diagnostics out of the primary flow into Advanced. Preserve working
backend commands, all projects and historical0.2.2 release artifacts. Source
version0.3.0; package acceptance is still pending.

Host-free/domain boundaries and new reference dimension validation/grouping are
covered by **502 portable checks PASS** on developer Python3.13.0; source Ruff
PASS. These do not establish native UI acceptance. GUI01 admitted at normal1,
then pressure2 at3.608s with sampled RSS328253440B. No UI check or screenshot
completed. Owned PID10650 was normally requested to close; after >30s with no
response Terra verified ownership and sent SIGTERM. Fresh PID absence, exact
profile restoration and source fence PASS; pressure returned1. Preserve raw
monitor/logs under tmp/ui-redesign/gui-01. Strict seal identified only the known
added ASCII bytecode cache; creator UNKNOWN, no inference of compromised code.

Defer chrome replacement until the FreeCAD activation callback returns; retain
macOS native menu ownership. Add bootstrap breadcrumbs and a prospectively bounded
30s startup idle window; all model operations still require observed normal1.
A warning after model work starts or critical pressure stops the attempt. New
source-frozen native/UI attempt and Terra CUA review remain required. Desktop
unlock request is pending; independent implementation/documentation continues.
No numbered43 exists; next work is UI01 acceptance.


UI01 continuation: GUI02 exposed an isolated-profile import failure (no addon
module); GUI03 records actual FREECAD_USER_DATA as the supplied directory itself,
without an appended version directory. Install the private profile's source link
in its actual Mod directory and explicitly bootstrap the pinned source for the
regression. GUI03 native browser/search/selection/bounds/isolation PASS; its exact
float baseline assertion failed. GUI05 records the actual cause: native saved
1549.3999999999999mm versus displayed/reapplied1549.4mm. Use an explicit1e-7mm/deg
absolute comparison for restoration; stale-edit identity remains exact.

GUI05 actual native groups PASS: component browsing; reference Apply/stale/Undo/
Redo/branch guard/section; native SaveAs/fresh reopen/158-solid STEP independent
reimport and exclusive-publication refusal. Wing create/edit/Undo succeeded, then
SaveAs correctly refused changing the native manifest link with redo pending;
retain that guard and test explicit Redo before saving. GUI05 visual inspection
by Terra and root found legible light fields but native Tasks overlay proxies and
MDI document tabs still covering/duplicating the workspace. Fix using the exact
installed e140bd89c primary source: OverlayLeft/Right/Top/Bottom and their Proxy
containers require reversible size/visibility handling; mdiAreaTabBar is the
actual tab identifier. These corrections require fresh visual acceptance.

GUI01/02/03 needed verified owned SIGTERM after a broken test-only AppDocument.
Modified assignment prevented close polling. Correct to the previously verified
GuiDocument.Modified property; subsequent request-close runs end normally.
GUI04/06: startup warning2 persisted30s with model gate held; no model checks or
screenshot, BLOCKED resource. Profiles restored exactly, source fences exact,
owned PIDs absent. Known single cache preserved/restored only after verified
closure; raw failures remain. The candidate0.3.0 archive builds/installs with all
new resources and guide, five UI-boundary and nine distribution tests PASS.

For the next prospective attempt, allow up to90s idle startup at warning2 so the
OS can reclaim startup memory. Critical pressure,1GiB sampledRSS and600s session
bounds remain; model work still waits for observed normal1. Keep only one owned
CAD model open at a time in this8GB regression. No unrelated project runner was
found, no user apps were terminated. Native suite completion, final clean viewport
capture and the real user launcher remain PENDING; Mac unlock is still pending.


### UI01 restart checkpoint - requested by user

The user needs to restart the Mac. Stop new native launches and preserve the
current implementation. **UI01 remains PENDING final native/visual acceptance**;
this checkpoint does not mark the redesign fully accepted.

GUI07 observed all six native groups PASS (browser; reference edits/history;
reference save/reopen/STEP; managed wing edit/history/save; palette and optional
panels; workbench lifecycle), then final preview setup failed on stale cached
component names after switching documents. Fix binds row actions to document
identity and reads current components for bulk visibility. GUI08 was BLOCKED at
its90s normal-memory gate with no model checks. After resetting only our CUA REPL
and restoring the exact known cache, independent GUI09 preview PASS for current
navigator interaction and stale-document rejection/bulk visibility. Its actual
viewport was light/clean, with neither Tasks proxies nor duplicate document tabs.
Terra and root keep visual acceptance incomplete: reference spin fields painted
blank, and long component names clipped. Desktop was locked; manual CUA UNRUN.
GUI09 closed normally, preferences restored exactly and source fence exact.

Latest source replaces the three reference spin boxes with plain numeric line
edits, explicit unit labels and domain validation; adds nonfinite/range/text
rejection checks without geometry/history mutation. Component buttons now elide
long labels and retain full accessible names/tooltips. **Ruff PASS; fresh native
regression/preview for these latest changes UNRUN.** Earlier502 portable tests
PASS, plus five workspace and nine distribution checks separately PASS. The old
candidate ZIP under tmp is provisional/outdated; no0.3 release acceptance/tag.
The accepted0.2.2 archive/tag and original engine files remain preserved.

Restart continuation: read this entry and decisions, confirm actual normal1 and
an unlocked desktop, prepare a NEW source-pinned plan with
scripts/check_workspace_ui.py. Run --mode regression and --mode preview in fresh
work directories, sequentially, using the plan/hash. Preserve each result; the
regression closes automatically and preview closes by request-close after QA.
Before launches require strict vendor seal0; after closed-host checks preserve
and remove ONLY the exact known added ASCII cache using the recorded routine,
with manifest/hash verification. Latest cleanup receipt is
 tmp/ui-redesign/vendor-after-gui09/result.json. No vendor cache may be touched
while a host is live. User-facing launcher is AeroWorkbench.command; its own
startup still needs verification after the native suite. It has no test timeout
or automatic close. Finish final image/package/evidence/docs after real QA.
No numbered prompt remains after42; next eligible work is UI01 completion.

### UI01 post-restart continuation - 2026-11-17

Status **BLOCKED on native resource admission**. Resumed from source5619ac1,
read the current progress/decisions and inspected the latest workspace, launcher,
native fixture and guard. Preserve the pre-existing untracked model01
gui02-observation.json. No implementation change or native launch in this attempt.

- **PASS (automated portable):** all502 tests on developer Python3.13.0/arm64
  in42.985s, zero failures/errors/skips. Initial sandbox run recorded12 errors
  from denied process inspection/private Unix sockets; the unrestricted rerun
  passes. Preserve both reports; injected fixture FAIL/BLOCKED messages are not
  live solver results.
- **PASS (static):** Ruff check and format across src/tests/scripts/freecad;
  288files formatted. Five focused workspace checks also pass.
- **PASS (actual package/filesystem):** two fresh0.3.0 ZIP builds are byte
  identical, SHA25683e89e5dcbc4144bf7103c83b8de2513e569645e586e050e2147530d3b012704,
  632069B/201files including inventory. Fresh private installation and full owned
  inventory verification pass. The archive in tmp/ui-redesign/resume-01 remains
  provisional; no0.3release/tag or final native package acceptance is claimed.
- **PASS (actual preservation):** pinned source fence exact; selected native
  hosts freshly absent; original preferences and release pair retain original
  bytes/mode/hash; strict deep vendor signature0. No vendor-cache cleanup or
  preferences substitution was needed/performed. Original engine source exact.
- **BLOCKED (actual admission):** repeated native pressure readings remain2,
  including the final observation; required normal1 has not been observed. No
  host launch, model operation, native regression, preview or launcher run.
- **UNRUN (manual visual):** Terra's read-only CUA inventory lists no FreeCAD;
  it does not establish an unlocked desktop. No app was selected or launched.
  Latest numeric-field and label corrections still need actual visual evidence.

User explicitly chose **"Keep my current applications open"** after the resource
finding. Respect that choice and retain the existing normal1 gate. Evidence:
docs/evidence/ui01-resume01/checks.json plus both test reports and the prospective
source-pinned plan in that directory. Changed files: these records and this
progress/decisions continuation; product source and accepted0.2.2 remain unchanged.

Next eligible work: UI01 native regression, separate preview/Terra QA and persistent
launcher startup once actual pressure1 and unlocked desktop are established;
then finish the final image/package/evidence. No numbered prompt follows42.

### UI01 manual workspace startup - 2026-11-18

User reported no UI change after the plain FreeCAD app was opened on its Start
page. That launch did not select the redesigned workbench. Terra's fresh inventory
finds the app closed. Correct the user-facing launcher with an explicit --empty
mode and verify the actual dedicated AeroWorkbench startup. This manual empty UI
launch permits observed1/2, refuses critical/unknown and loads no model; existing
model-launch and automated regression gates still require normal1.

**PASS (actual manual launcher and Terra visual observation):**
./AeroWorkbench.command --empty opens the persistent dedicated profile, zero
documents, active workspace and all three chrome widgets visible. Terra raises
the window titled AeroWorkbench — Untitled workspace and visually observes the
light header, left component navigator and right inspector. CUA screenshot was
viewed, not retained locally. Leave PID7166 open for the user; do not run a
regression or claim numeric-field/model-context acceptance from an empty UI.

**PASS (focused implementation checks):** project Ruff and format288files,
launcher macro Ruff/Python3.10 syntax, CLI help and explicit --empty/model-path
conflict refusal(exit2). Actual empty launch supplies the native integration
check. The earlier502-test portable pass remains historical; no broad rerun was
needed for this launcher-only correction. Previous0.3candidate predates these
launcher/docs changes and remains provisional.

Prelaunch strict seal reports244 added generated .pyc files after the plain-app
session, creator UNKNOWN. With selected host freshly absent, preserve each
codesign-listed regular cache byte/mode/hash outside the bundle, require its
source .py and absence from both manifest maps, and move only those exact244
additions. Manifest unchanged; strict seal0 before dedicated launch. Preserve
the user's current global preferences(a9513448...) without restoring historical
settings; they remain unchanged by dedicated startup. No vendor cleanup or
postclosure seal claim while the handed-off host is live.

Changed: scripts/open_workspace.py, freecad/launch_workspace.FCMacro,
docs/modern-workspace.md, progress/decisions and
docs/evidence/ui01-manual-open01. Dedicated empty workspace startup is observed
PASS; **full UI01 acceptance remains PENDING**, with model/regression gates
awaiting normal1. No numbered prompt follows42.

### UI01 live assistant walkthrough and A320 request - 2026-11-18

User asked to see the A320 turbine cloned, then clarified the immediate request:
show opening the app, entering a prompt in its assistant and seeing the actual
result through Computer Use. Keep that visible interface demonstration separate
from standalone model preparation and actual engine-generation capability.

**PASS (actual Terra Computer Use / live assistant turn):** fresh inspection
first found the empty dedicated workspace and user-opened assistant. By the next
inspection the user had created an unsaved managed wing and connected the
assistant; prompt was blank and connection idle. Preserve that user document.
Terra enters/submits the authorized CFM56-5B A320ceo schematic/cutaway/repeated-
blade request. Actual get_project_state succeeds at revision1. The streamed reply
states current modeling tools create/adjust wings and cannot create the requested
engine geometry, cutaway, blade instances or labels. It reports no changes and
explicitly says the engine reference remains uncreated. Send re-enables/Stop
disables on completion; wing and conversation remain visible. No mutation tool
was observed. This is a real completed prompt/response, **not a turbine pass**.
Evidence: docs/evidence/ui01-assistant-demo01/observation.json.

Independent preparation before the clarification chooses CFM56-5B (A320ceo), not
the existing7B (737NG). Current manufacturer application page, EASA E.003issue06
p11, public GKN36fan-blade sheet and CFM-authored brochure on Ceros are read.
Original CFM PDF URL returns404; do not claim a downloaded digest. New isolated
projects/cfm56-5b source/layout/builder derives4LPC/9HPC/1HPT/4LPT, nominal68.3in
fan and maps the2599.7mm **flange separation**, not overall length. Estimated
2921.011mm master span and all production-unavailable geometry stay labeled.
Original7B project/model bytes are not edited.

**PASS (portable math/static only):** five geometry-arithmetic/input/topology/
datum checks; Ruff and format3files. Expected183solids is a prospective count,
not a measured native result. **BLOCKED (native):** observed pressure2 remains
through final check; no new engine build, saved clone or native acceptance.
**PENDING (capability):** expose a validated engine-creation command through the
actual assistant service, then observe a real accepted engine tool call/result.
The prepared Python builder is not an assistant tool or a working UI clone.

Changed: isolated5B preparation/sources/tests/evidence, live walkthrough evidence
and progress/decisions. Continue engine command/native/clone verification only
with its actual prerequisites; preserve the user's open apps/unsaved wing.
No numbered prompt follows42; full UI01 acceptance is still incomplete.

### UI01 visible wing assistant operation - 2026-11-18

User again asked to see how it works. Demonstrate an explicitly labeled,
supported operation on their already-open wing: increase total span100mm,
measure, then undo only that edit. Do not present a wing as an A320 turbine.

Overall **FAIL to complete the promised reversible demonstration**; individual
live results and the remaining unknown are preserved below.

- **PASS (actual UI prompt/model/CAD):** Terra submits the bounded request in
  the existing assistant after one CUA user-input interruption and a requested
  idle interval. Actual get_project_state revision1; measure_object
  200×1000×23.9954mm; set_parameter succeeds at revision2, transaction
  9078bfbf-4a1c-4eff-9b13-f64f53a104f6; measure_object
  200×1100×23.9954mm; fresh state revision2. Inspector independently displays
  Y1100mm. Reply completes, reporting other parameters unchanged and a valid
  closed solid. Hold the visible result10s. This is a real wing edit.
- **BLOCKED (actual assistant Undo):** next prompt confirms revision2/1100 and
  requests that exact transaction's Undo. Real mcpServer/elicitation/request
  shows Allow once disabled/Decline enabled. The source intentionally cannot
  accept structured MCP forms. Decline and finish the turn; assistant reports
  rejection/no Undo. No approval policy or request guard was bypassed.
- **UNVERIFIED (restoration):** before any manual Undo, workspace shows0
  components and an empty viewport. Windows menu still lists the unsaved
  AeroWorkbenchWing document. Current span/native object count cannot be
  established; historical assistant revision2 is not accepted as current
  evidence. No manual Undo is attempted across the changed context. Further
  read-only native inspection via the View menu is interrupted by actual live
  user input; no console query runs. Cause of the changed view/state UNKNOWN.
  **Do not claim the wing restored to1000mm.**

This is a user-directed operation through the unchanged supported wing tool
contract, without a new engine build or guard bypass. Pressure2 and host footprint
530–543MB were observed; later read-only snapshot is normal1. This establishes
no normal1 monitored model/regression-suite pass. Existing app/document stays
open; no agent Save/Export/create/close/history erasure. No further autonomous
UI action while the active user is changing the window.

Changed: docs/evidence/ui01-wing-assistant-demo01/observation.json,
assistant guide and progress/decisions. Remaining: establish the current native
document/history before any restoration; implement and verify bounded MCP
elicitation support before claiming assistant Undo works under this policy.
A320 creation remains unsupported by the assistant;5B preparation stays native-
unrun. No numbered prompt follows42; full UI01 acceptance remains incomplete.

### UI01.1 - Implement the requested engine assistant capability (in progress)

User says "it should be", then "i dont have any work work freely". Implement
engine creation/cloning/editing and the Undo permission flow. Unsaved generated
FreeCAD documents may now be discarded/restarted for testing; preserve source,
historical model/release files and other applications. This supersedes the prior
need to preserve the unknown unsaved wing state. Do not infer manufacturing,
publication, purchase or external design-upload authorization.

Current source0.3.1 adds a host-free CFM56-5B recipe to the existing schema2
catalog, native editable183-part graph/compound and independently rebuilt clones.
Common ApplyEdits/Undo/Redo/persistence/validation remain the only mutation path;
normal1 engine admission, native GUI thread, stable IDs, revision/turn/redo and
cancellation guards stay active. The MCP surface gains create_engine_schematic
and clone_engine_schematic, with typed engine set_parameter fields. Launcher
starts an empty managed project ready for a prompt. Bounded flat MCP permission
forms now have explicit controls/responses; unsupported forms still decline.

**PASS (portable):**513tests in43.132s; eleven new engine/form boundary/math
checks included. Four actual MCP SDK in-process protocol tests PASS (injected
bridge only, not native evidence). Ruff/format296Python files PASS. Later view-
only integration changes require their own native GUI proof.

**PASS (actual native03):** common bridge creates each engine as183closed valid
solids; source bounds2921.011235955056×1838.9092×1838.9092mm and assembly-sum
volume610428990.2277768mm³ (not physical net engine volume). Clone has disjoint
owned graphs/controls, changes its fan independently to1700mm while source stays
1734.82mm; exact transaction Undo/Redo PASS. Injected metadata-writer failure
rolls back a real third graph. Native+manifest save, fresh-process reopen and
independent STEP183solids/volume PASS. Bootstrap/create/reopen.863/40.353/13.625s;
maximum sampled native RSS386564096B, normal1 throughout, source fences exact,
owned PIDs/groups absent, preferences preserved, strict vendor seal0. Raw
tmp/engine-assistant/native-03 and native-plan-04. Native01 first fixture omitted
its PID although bootstrap itself passed; retain driver FAIL. Native02 waited at
pressure2 and launched nothing; retain BLOCKED. No criteria were relaxed.

**PARTIAL (actual GUI01/live assistant):** new blank project opens at revision0;
Terra connects gpt-6.1-sol. Startup pressure2 falls to1 at about66s before model
admission. Actual prompt executes create_engine_schematic at revision1,
transaction5bc836fd-3f19-491d-ab14-25722e933c03, stable object
ec309ba4-5b45-40bb-bc61-324fb8725725. Native measure and validate report183solids
and the expected measured bounds. Navigator/inspector update, but the observed
viewport is blank. Fit is unverified. The monitor later stops ownedPID10008 on
actual pressure2 at220.248s (peak sampled RSS436469760B, footprint573376120B),
before clone/Undo/save. The resulting CG-window errors were due to this owned
termination, **not proof of a crash or user interference**. A fallback Activate
attempt spawns10211; verify and normally terminate that task app too. Preserve
tmp/engine-assistant/gui-01/closure.json and the prospective source plan.

**PENDING:** isolate rendering with a short native GUI/API probe, then rerun the
actual prompt→visible engine→clone→parameter edit→one-time approved Undo workflow.
The first UI run is not accepted. Source now ensures Fit runs independently of
camera-orientation errors and schedules one bounded delayed Fit after scene
update; this change has not yet passed native visual verification. Do not
substitute a macro-based renderer probe for the final live assistant proof.
No numbered prompt follows42; implementation remains distinct from acceptance.


**PASS (renderer API probe, view-01):** actual native GUI bridge creates the
183-solid engine; Terra visually inspects its saved view image and confirms
visible geometry. Both original view provider and temporary native-proxy
comparison have nonempty object/scene bounds. The delayed Fit resolves the blank
view in this probe. Preserve the normal provider. Camera data reveals the
immediate rotation read a stale top orientation; remove that extra rotation
and use standard axonometric plus bounded delayed Fit for the live rerun. This
is rendering evidence, not live prompt/clone/Undo acceptance. Probe host closes.
Strict seal before probe0; afterward only the known unsealed ASCII bytecode
addition is found, preserved with exact membership/hash/mode checks before
gui-02; unchanged signed manifest and strict seal0 observed.

**PENDING (gui-02):** freeze172source inputs, launch new blank managed project
and connect the assistant. Exact weekly host11577, dedicated profile and ready
workspace observed; other applications remain open. Normal1 is still required
before model admission. New source baseline0.3.1; accepted0.2.2 is unchanged.


**BLOCKED (gui-02, before model):** exact weekly11577 opens empty connected
workspace, no mutation submitted. Warning2 persists at90.470s; owned monitor
SIGTERM. Generic CUA app-name binding also launches stock1.1.4 PID11592; Terra
only observes it, then closes that task-created instance via Cmd-Q. No user
application is closed. This extra process was absent before the test; bind the
exact weekly app path subsequently. Portable final rerun513tests/44.115s PASS;
actual SDK4tests/.083s PASS; project math5PASS after fixing compatibility helper
re-exports; Ruff297files PASS.

**PARTIAL (gui-03, actual assistant):** normal1 admitted, exact weekly11910.
Visible prompt creates source58d191eb-2c86-4b42-be32-ea7d1ae2de43, transaction
a2ae99dc-9507-4f9f-8de5-597016475b61, and independent clone
3aaaadc3-103f-49a3-aef5-49d7afd16abb, transaction
29f06c76-2aa1-4d4e-bc4c-70f21a110262. Both measured/validated183solids,
expected bounds andvolume. Terra observes actual detailed axonometric cutaway,
hides source so clone is visible. Native macOS File→Save As writes
projects/cfm56-5b/model/A320-CFM56-5B-demo.FCStd; file ZIP and ProjectJSON
with both stableIDs/revision2 independently inspected. This save has no manifest.
All-interval monitor then SIGTERMs on warning2 at128.655s, before edit/Undo;
posttermination CUA inactivity is not a crash. Resume this saved model under the
prospective manual-demo policy, use header managedSaveAs, then verify exactedit
and one-time approvedUndo. Do not relabel the stopped run an uninterrupted pass.


**BLOCKED (gui-04 actual continuation, desktop lock):** reopen the generated
GUI03 native file at normal1 in exact weeklyPID12244. Ready reports the saved
document and active workspace/header/navigator/inspector. CUA exact-path binding
fails cgWindowNotFound even after fresh inventory/runtime reset; Dock times out.
Independent read-only IORegistry reports IOConsoleLocked=true and
CGSSessionScreenIsLocked=true. This is an observed locked desktop, not proof of
a product/window defect. Do not change startup behavior or use alternate UI
automation/unlock methods. No managedSaveAs, edit orUndo is attempted. Request
physical unlock, keep saved model/host open and all other apps unchanged.

Source172-input fence exact; current global preferences SHA
a951344871f8716ea26fb2e81ab7104ffc696dcf66a98ea848e17aa44569dd2e unchanged.
Prelaunch strictseal0 verified after exact knowncache preservation. Postclosure
vendor audit PENDING while the host is intentionally open; no live cache cleanup.
Selected nonsecret evidence archived in docs/evidence/ui01-engine-assistant01.
New managedengine/forms source0.3.1 implemented; real assistant create/clone
visually established. Remaining realform/edit/Undo acceptance remains BLOCKED.
Historical project preparation evidence is retained; evidence/current.json
qualifies the new results. No numbered prompt follows42.

Manual monitor hands off cleanly after313samples (maximum sampledRSS477626368B)
with ownedPID12244 still alive and exactcommand verified. No future test timer
will close that user window. Physical unlock remains required; no further UI
actions or source changes to work around the lock.


### UI01.1 continuation after physical unlock (2026-11-18)

**FAIL (gui-05 managed SaveAs, actual UI):** desktop is now unlocked and
normal1; Terra rebinds existing ownedPID12244, sees the two-engine model and
rendered clone. Header File click does not expose a menu; the observed workspace
command palette's Save model as action opens the correct managed save dialog.
It refuses the fresh target with `Managed engine compound differs from its
native parts`. No native/manifest pair, edit orUndo is claimed. Preserve
tmp/engine-assistant/gui-05/observation.json. Quit generated unchanged document
through CUA; monitor reportsCLOSED and no native host remains.

Diagnose strict root/result shape comparison after visible rendering rather
than weaken the geometry gate. Prepare a pinned-source native/API reopen probe,
comparing raw vs triangulation-free BRep representations before/after the event
loop. Normal1/oneheavy/1GiB/180s limits apply; the original generated native file
SHA79cb93345a7193a975e910c454014fcb2859799f2798e0cec3e82e04b30ecf47 is immutable.
The known-singlecache restoration helper refuses before mutation when244unsealed
additions are found. The new probe driver has the previously bounded244-path
manifest-membership/hash/mode preservation path; strictseal0 still required
before launching. No geometry/file corruption or render-cache cause is assumed
until the probe establishes it.


**PASS (reopen-01 diagnosis, GUI/API only):** source matches raw native result;
clone has a differing third topology-state flag0101000/0111000 before rendering
and afterward, with183validsolids and equal volumes. Mesh-free and cleaned
copies do not remove it. Reject the initial render-cache hypothesis. Installed
OCCT libraries are8.0.1. Primary8.0.1 ShapeSet source identifies this as the
nongeometric Checked flag; FreeCAD's pinned TopoShape.cpp exports V1 BRep.

**PARTIAL (reopen-02 focused regression):** the new OCCT V1 re-read comparison
passes actual source+clone validation before/after rendering, and rejects a
0.1mm translated root inside a native transaction. The test then incorrectly
requires byte-identical BRep after transaction abort; that assertion fails and
prevents its save/reopen steps. Do not claim those steps passed. Geometry must
be compared independently of the very checked-state flag under diagnosis.

**FAIL (native-04 fixture setup):** the new restored-cache/displaced-negative
fixture passes, but its aborted test transaction leaves the document touched.
The next parameter command correctly refuses `unrecomputed_document`; it does
not mutate. Add the fixture's missing recompute after abort and rerun native-05
under fresh source plan06. Production revision/recompute guards are unchanged.

Source also replaces blocking cursor-position QMenu.exec with retained,
nonblocking popups anchored to the File/Create/document/overflow buttons. This
addresses the actual header interaction failure; native visual proof is still
required. Ruff294source/test/script files PASS, focused engine5 and presenter5
portable checks PASS. Native and GUI evidence remain separate.


**PASS (native-05, current cache fix):** fresh plan06 SHA
bc2ba69a70aaf83338fdb8804bcb97166350949f2dc4cbdfb77caa83876e90c0.
Bootstrap/create/fresh-reopen .788/41.125/13.449s. New restored-cache positive
and actual0.1mm-displaced-cache rejection pass; full source+independent clone,
fan edit, exactUndo/Redo, injected write-failure rollback, managed save/reopen
and independent STEP validation pass. Maximum sampled nativeRSS385744896B;
observed pressure values[1], exact source fences, unchanged current
preferences and strictseal0after. Fixture recompute correction does not change
production guards. Selected nonsecret evidence archived with native05 prefix.

GUI06 now prospectively opens the immutable demo under the corrected source;
source plan frozen and manual monitor active. Desktop has relocked before CUA
binding; user is asked to unlock again. Keep window open, model operations
unattempted until actual unlock/normal1. Header menu and live edit/permission
Undo remain pending, separately from the completed native acceptance.

GUI06 continuation is **BLOCKED before CUA** by current desktop lock at60.515s;
normal1 and ownedPID16843 remain observed. Native05 acceptance is complete; no
additional code checks are needed before resuming the UI steps. Hand off the
monitor, keep the app/model open, and await physical unlock. No new model edit,
managed demo SaveAs or real form acceptance is claimed in this run.


### UI01.2 - Expose individual parts beneath each managed engine (in progress)

User reports the component list shows one big component. Terra confirms two
engine roots with no child disclosure and overlapping geometry, despite183real
physical solids per root. Implement parent/part navigation entries, nested
role groups/search, engine disclosure and separate component/part counts.
Selecting a part displays the existing native features for accurate picking;
checkbox and isolate operations affect their view providers only. Preserve
compound geometry/managed root identities and existing command/history contracts.
Engine view providers claim physical children for the native tree and preserve
physical-part visibility on restore/update. Inspector uses optimal native bounds.

**PASS (portable/static):**7workspace presenter/unit-boundary tests, including
two new ownership/search/count checks; Ruff294files PASS. Source plan and manual
monitor frozen in tmp/engine-assistant/parts-ui-01. Strict vendor seal0 before
launch; known unsealed cache preserved only while host absent. Previous GUI
session successfully saves the managed native+manifest pair through the palette,
and its checksum is independently verified before reopening.

**PARTIAL (actual Terra/CUA parts UI):** exact weeklyPID17660. Navigator now
shows2components and366parts,183under each engine, with section-group disclosure.
Hide source, expand clone Fan&spinner38, select actual Fan blade001. Inspector
shows144.9×600.2×75.8mm and its owning engine; actual blade highlighted cyan.
Checkbox toggles1→0→1; Isolate selection visibly leaves only that blade. Restore
whole clone by parent off/on; source remains hidden. Brief cgWindowNotFound is
followed by fresh successful capture; independently host alive, unlocked and
normal1, so do not call this a crash or a lock. Save/reopen and prior actual
prompt edit/formUndo remain pending. Geometry-only native05 acceptance remains
separate from these new view controls.


**PASS (UI01.1 live assistant completion, parts-ui-02):** source-fenced new
weeklyPID17828 reopens the managed parts model. Clone-only fan edit succeeds
at revision3, transaction3bcfcad7-13a7-45fa-8823-36cc5128a85b. Clone1700mm,
original1734.82mm; both actual geometry validations183solids. The first10s
attempt10bb19ab-a2c1-4c6f-8fed-5fe584bb9513 returns timeout_outcome_unknown;
assistant first obtains serialized fresh state revision2 and unchanged native
measurement, then retries with a longer supported timeout. Do not classify the
first timeout as a mutation. Current generic parameter/Undo defaults are now
30s, within the unchanged bridge30s ceiling, to fit measured engine work.

The actual aeroworkbench MCP Undo form shows Allow once/Decline; Terra explicitly
chooses Allow once. Native Undo transaction52808779-286c-4690-9606-2fcc0274e5a3
returns source_transaction_id exactly3bcfcad7-13a7-45fa-8823-36cc5128a85b,
restores revision2 and clonefan1734.82mm, original unchanged. Both measured
bounds2921.01×1838.91×1838.91mm and validation183solids pass. Palette Save
succeeds; native/manifest checksum and full ProjectJSON equality to the preedit
managed baseline independently verified. Actual form acceptance is now proven,
separate from previous unsupported-form failures and protocol-only fixtures.

**PASS (UI01.2 parts):** actual view hierarchy/search/selection/hide/isolate and
fresh-process parts visibility retention pass. Both183-part engines remain
independent managed roots; no geometry split or duplicate graph was needed.
Leave clone visible, Fan group expanded and a physical blade highlighted.
Maximum sampled nativeRSS648216576B in second run; source fence exact, monitor
HANDED_OFF. Evidence docs/evidence/ui01-engine-parts01. Header File and native
Close controls remain inconclusive through CUA; command palette Save and actual
process restart provide verified paths. No numbered task follows42.

### UI01.3 - Exploded/reassembled display button (in progress)

User requests this after parts work. Implement a header Exploded view toggle
that becomes Reassemble, with automatic framing. Deterministic offsets separate
the existing native part bounding boxes; apply transient Pivy SoTranslation
nodes to view-provider roots. CAD Placement/recipe/geometry history stay outside
this view operation. The layout is bounded to512parts on the8GB target; current
visible engine183. Pivy0.6.11 SoGroup/SoTranslation/SoBase APIs are verified from
the installed binding source. Root-node references are held until cleanup.

**PASS (portable/static):**518core tests42.722s;4actualSDK/offlinebridge tests
.063s. Three new independent layout tests verify separation, deterministic input
ordering, translation invariance and invalid bounds/count/spacing refusal.
Ruff PASS. These do not establish a native render or changed engineering state.

**PARTIAL (actual CUA exploded-ui-01):** new source plan176inputs, strictseal0
before launch, existing managed model. Button toggles to Reassemble and actual
rotors/casings/shaft visibly spread apart; no blank view. Some projected blade
overlap remains in this3D angle. Actual blade selection/highlight works and
inspector remains144.9×600.2×75.8mm. Reassemble click changes button back, but
macOS locks before a confirming screenshot. Host18471 is independently alive,
normal1/RSSabout521MB; both IOConsoleLocked and CGSSessionScreenIsLocked=true.
Request physical unlock; do not mislabel the capture failure a crash. Visual
reassembly/repeat and active-mode save-placement comparison remain PENDING.

Exploded-ui-01 remains blocked by the observed locked desktop at234.423s.
Source176-input fence exact, input native file unchanged, maximum sampled
RSS671268864B. Hand off the monitor with ownedPID18471 alive
and exactcommand verified; no future test timer will close it. Selected
evidence is in docs/evidence/ui01-exploded-view01. Do not claim the final visual
reassembly/save check passed. No additional implementation check is needed
before actual physical unlock and those remaining UI actions.


**PASS (UI01.3 actual continuation, exploded-ui-02):** user says cannotseeit.
Desktop now unlocked; same exact weekly18471. Terra observes the actual control
visible and unclipped at top-right immediately left of Render. Prior assembled
view confirms the previously interrupted return succeeded. Clicks again: parts
visibly separate, labelReassemble. Repeat off/on visibly passes. Save existing
managed model while exploded reportsSaved; leave explodedON for the user.
Colored window traffic lights and interaction suggest activation; CUA exposes
no independent frontmost-window query, so do not claim stronger OS focus proof.

Independent file verification after active-mode Save: native/manifest checksum
PASS, ProjectJSON exactly unchanged, all506native Placement records exactly
unchanged. Root identities/types/bounds and volumes match the already-declared
persistence criteria (1e-6mm bounds, volume rel1e-10/abs1e-5). An initial exact
float equality assertion is retained as too strict: clone volume changes by
2.384185791015625e-7mm³ (twoULP); no acceptance tolerance is altered. Source176
input fence exact; manual monitor HANDED_OFF, app remains open with Reassemble
button and separated parts. Evidence continued-* in
docs/evidence/ui01-exploded-view01. All requested parts/explode/live-prompt checks
now have observed evidence. Historical failed/blocked runs remain preserved.
No numbered prompt follows42; no publication/release promotion is claimed.


### PRINT01 - Redesign for a separately printed mechanical engine assembly

User rejects illustrative blades without attachments and requests part-by-part
printing/assembly. They explicitly choose bounded modular FDM defaults and a
slow geared powered display with maximum rotor60RPM; drive arrangement delegated.
Keep original0.3.1 schematic/accepted release/model bytes. Create a separate
original display kit with blade roots, matching rotor slots, retainers, removable
spinner, keyed shafts, split casings and a numbered individual-part print set.
Physical printing/motor operation is not launched; actual fit, balance and speed
remain unmeasured. Fan blades mount in the rotor disk; spinner is a separate cap.

Current defaults are explicit demonstration inputs:240mm fan/~404.101mm length,
220×220×250mm FDM,0.4nozzle/0.2layers, PETG assumption,1.6mm nominal web/wall,
0.4mm total mating-width clearance and0.2mm axial/floor allowance. Current
original fan interface has36axial dovetails, slotted disk and separate front/rear
retainers. Smooth six-station NACA-inspired B-spline lofts replace the six-sided
schematic profile in the new prototype only. Internal repeat counts remain
print-adapted estimates; do not claim exact CFM geometry or a powered rating.

Reference drive: Pololu99:1 LP12V/encoder family (4mm Dshaft),57RPM nominal
with manufacturer's typical±20%;68.4/2=34.2RPM calculation under nominal2:1belt
reduction is a design input, not a measured or guaranteed limit. No purchase is
authorized or made. Actual motor/controller, belt slip, balancing and load
validation remain PENDING. User's≤60RPM rotor constraint stays explicit.

**PASS (portable):**4new interface/profile/architecture/input-boundary tests.
**PENDING (native):** source-frozen plan01 SHA
600fd116742ffa80294fac9ef47929e54cb5f27ae5e3b469842d623852b82cd7; bootstrap,
fan interface solids/interference/individual3MF and fresh-reopen. Native01 now
started after knowncache preservation and strictseal0, no existing native host.
One heavy lease/normal1/1GiB/120s-per-phase gates remain. The daemon restart
interrupted only plan preparation: the vendor preservation completed, no native
model run had started; resume from the observed state, not a repeated cleanup.
Full engine assembly/drive/export/UI work is still pending this interface gate.

**PASS (actual native PRINT01 fan prototype, native-01):** bootstrap0.648s,
create9.136s, fresh reopen0.433s;36rooted blades, slotted disk and two removable
retainers. Native hub/blade and neighbour/blade common volumes both0mm³;
nominal fan root web1.717416724mm. Seven unique individual3MF files (including
four fit coupons) pass closed/manifold/outward mesh and assumed-bed checks.
Native unique-part and39-solid assembly files reopen. Continuous normal1,
peak sampledRSS329269248B, source hashes exact, strict vendor seal0 before/after,
actual captured preferences preserved. These results apply to the fan prototype;
full kit and physical checks remain separate.

**FAIL (native-03, in-scope and being repaired):** all19rotor blade/disk/adjacent
interfaces built, then first stator did not fuse into one solid: vane tip merely
touched its outer ring. Extend vane into thin outer rim with positive overlap;
run a fresh pinned plan. Native-02 refused before launch because an incomplete
plan hash was supplied; preserved as a preflight failure, no geometry run.

**PASS (actual native PRINT01 full-kit, native-11):** pinned plan10 SHA
0728e56266ca27288698762fc584362b4e3f3aabeaf9376565f2e8a72f39d9b2.
101unique solids (including4fit coupons),433assembled physical parts. All19
root/slot interfaces, adjacent blades, two-pitch repeat envelopes and both
retainer/blade joints pass native common/cut checks. Static assembly broad phase
finds2444candidate pairs:864exact commons,504conservative radial-clearance
proofs and950validated rotor-repeat pairs; remaining pairs reuse rigid-rotation
common results. No collision above1e-5mm³. This is static CAD evidence, not a
continuous motion or powered physical test.

Individual3MF files all pass independent closed/manifold/outward/component/bounds
checks, one solid/file, and the declared220×220×250mm bed. Largest supplied print
dimension202.153226838mm. Mesh self-intersection testing is explicitly not
implemented; supports/slicer/material/coupon fit remain physical preparation.
All101unique native solids and433assembled parts reopen in a fresh process;
manifest retained. Phase times0.568/69.612/19.485s; sampled peakRSS466255872B,
continuous normal1, strict vendor seal0 before/after, source fence exact, actual
captured global preference bytes/mode preserved. New artifacts and selected
receipts are in projects/cfm56-5b/print-kit; no original model was replaced.

**PASS (portable/static):**523core tests43.087s, including5engine-printing domain
checks; targeted Ruff PASS. The full-core log contains expected mocked refusal
messages; its final unittest result is523/OK. Native runs03–10retain their actual
failures: stator sector orientation/join, wrong manifest object type, full brute
force timeout120s (owned host stopped), stator taper interference, pulley tangent
artifact and saddle/collar interference. Corrected in scope; summary receipts
are in print-kit/evidence/attempts.json. Do not relabel those attempts passed.

**PENDING (actual CUA):** source-frozen GUI01 launching the new print-kit file
through the dedicated standard workspace. Verify first-open cutaway/native parts,
blade root, Exploded view/Reassemble; keep app open for the user. Physical coupon
printing/fit, thread engagement, balance, material strength, continuous rotation
and actual≤60RPM control remain PENDING. No physical manufacturing, purchases,
publication or upload launched. No numbered task follows42.

**BLOCKED (actual CUA PRINT01 GUI01):** dedicated weekly host21752 reports the
engine_assembly document open with workspace/header/navigator/inspector active.
Terra getApp returnscgWindowNotFound; independent read-only OS flags both report
locked desktop (IOConsoleLocked=true, CGSSessionScreenIsLocked=true). No actual
visual/root/selection/explode test ran. This is not a native CAD failure. User
was asked to physically unlock via async input; no response after>60s. Do not
bypass lock, close their applications or claim the model was visually inspected.
All independent digital work is saved; actual visual acceptance remains blocked.

Hand off exact-command-verified ownedPID21752 alive, normal1, to remain open for
user unlock; no future monitor timer will close it. Source176-input fence exact,
new native model bytes unchanged. Selected GUI plan/lock/blocked/handoff receipts
are in print-kit/evidence/gui-01. New portable code, native assembly,101individual
print files, guide and hardware assumptions are reviewable locally. Physical
checks remain PENDING. Next eligible action is the actual CUA demonstration after
physical unlock; the numbered playbook ends at42 with no next numbered prompt.

### MOTION01 - Linked animation and selected-part rotation

User requests animation and manually turning a part to see connected effects.
Implement explicit LP/HP/motor kinematics for the original modular kit. LP links
fan/LPC/LPT, spinner, shaft halves, tail sleeve and driven pulley; HP links
HPC/HPT, hollow shaft and rear collar. Motor pulley uses the nominal2:1belt
ratio with its actual offset axis. Stationary rows/casings/stands remain fixed.
Single-part inspection releases connections and offers X/Y/Z rotation about that
part's own centre. This is a kinematic preview, not a force/contact simulation.

Use transient shared Pivy SoTransform nodes, three group updates per frame,
GUI-thread33ms QTimer and elapsed wall time with0.1s catch-up cap. Preview speed
0.5–60RPM; normal-pressure check once/second pauses playback on warning/unknown.
Start/Pause, angle slider/spinbox, Move connected parts, axis and Reset pose are
visible controls; selection follows the chosen part's real shaft group. Reset,
document/workbench changes and native geometry edits remove transforms. Starting
motion reassembles an exploded display; exploding first resets motion. Native
Placements, geometry, manifests and print files stay outside this display state.

**PASS (portable/static):**528core tests46.814s, including5new independent
connection/reverse-drive/phase-wrap/clock/boundary tests. Targeted Ruff PASS.
Actual Coin/Qt/timer/save/reopen acceptance is PENDING under pinned plan01 SHA
68f0e9474c2f3cc0127cef73baca295f083b39bc9b82ce57e1d7a825ce8461b2.
Terra runs native GUI integration and later separate CUA, primary writes code.

Old task host21752 could not complete CUA SaveAs feedback; backup
`tmp/engine-motion/qa-01/before-motion.FCStd` exists57MB and passes ZIP integrity,
while visual completion remains unobserved. The OS console was independently
unlocked; the dialog loss must not be called a confirmed lock. Original print
assembly SHA remains a1769732097744a8317a4cacb34649c8e981e7315456fdef069b20a2f2b8a34a.
Terra rechecked the exact owned command, stopped only21752 for source refresh,
and verified absence. Other user apps remain open. Known-cache preservation
followed with strict vendor seal0. User now explicitly confirms unlocked desktop.

**FAIL (actual native motion01):** full GUI load crossed both warning pressure2
and1GiB RSS (last sample1121959936B); supervisor stopped only owned test host.
Headless reopen did not run. Preserve failure evidence; do not relax limits or
close user apps. The GUI created only the known unsealed ASCII cache; preserved
outside the bundle with the host absent, exact bytes/hash/mode/manifest checks,
then strict seal0. Hide the aggregate before restoring/styling native parts so
it does not request a second full drawing of the same433solids.

**PASS (actual native motion02, plan03 SHA
43e3b04e2f46aa8d10674e3dfdfd0d77850a281e32eada0da9fd95d8c80e8d43):**
164LP,152HP,1motor and116fixed parts. Three shared Coin transforms attach to317
moving view roots; actual matrix actions verify LP rotation and the offset motor
pivot. Connected manual turning, reverse motor drive, independent HP, fixed-case
lock, single-part Y/Z axes, Qt timer advancement/Pause, Reset/ref cleanup and
exploded/motion interlock pass. Save while preview-active preserves all434native
Placement matrices exactly and ManifestJSON; fresh headless reopen433parts,
434matrices, largest matrix delta0.0. GUI40.695s, peakRSS910802944B; reopen2.745s.
Continuous normal1, source fence exact, global preference bytes/mode unchanged.
Strict vendor seal0 before/after bounded preservation of only the known2780B
ASCII cache. This establishes native API behavior; actual CUA appearance remains
separate. Selected evidence docs/evidence/motion01.

**PASS (portable/static final):**528core tests43.745s after the restore fix;
focused Ruff PASS. Original printable assembly file remains unchanged. Final
standard workspace25476 is open with Motion preview and433part model for actual
CUA. Terra sees header/panel controls. Live AX Start→Pause advances angle14.5to
139.7degrees and returns the button toStart. The capture image remains stale at
older0°/collapsed-tree state despite AX updates; visual movement/manual selection
are not yet verified. Continue native CUA within existing control bound, without
inventing a lock condition or calling a stale capture a visual pass.

**PASS (actual CUA manual rotation/reset), PARTIAL (playback visualization):**
Terra regained a fresh selection/capture through Components search. Fan-blade01
selected, connected angle17° entered; then Move connected parts unchecked,
Yaxis chosen,45° entered. Actual image showed the selected cyan blade turned
individually; Reset returned0°. Start/Pause had previously advanced the live AX
angle14.5→139.7° and returned toStart. A final timed-frame comparison could not
run: CUA returnednoWindowsAvailable while OS IOConsoleLocked=false and owned
host remained alive/idle at normal1. Do not call this confirmed screen locking,
render failure, or a passed visual playback comparison. Native GUI API timer,
linked transforms, HP/casing behavior, persistence and reset are separate PASS.

Final CUA confirms connected mode checked,0°, paused, Start animation available.
Hand off exact-command-verified ownedPID25476 open for user interaction; no
monitor timer will close it. Sampled peakRSS966934528B, source fence exact,
original print model file unchanged. Observation/monitor/source/final receipt in
docs/evidence/motion01/gui-01. HP/casing/exploded manual visual checks remain
unrun; continuous playback frame comparison remains blocked by CUA window access.
Implementation and native integration are complete for this kinematic preview;
physical force/contact/rotation qualification is outside this feature. Next
eligible work is visual playback confirmation when window capture recovers or
from the user's direct observation. No numbered prompt follows42.

### AIRFLOW01 - Intake diagram and measured-part aerodynamic screening

User requests visible intake flow and aerodynamics for aerodynamic engine parts;
explicit follow-up selects the slow display model, not aircraft-engine operating
conditions. Add inlet/bypass/core paths and native selected-section screening.
Keep all original models/print meshes. No engine CFD, measured intake velocity,
induced mass flow or validated lift/drag is available from shaft RPM alone.

Implemented host-independent prescribed path/velocity/Re contracts; transient
unpickable Coin lines/arrows/112markers on56paths; categorical blue/cyan/orange
legend explicitly not pressure/temperature; virtual ghost materials on32casing
quarters. No CAD objects or transparency properties are changed. Motion and
Aerodynamics tabs share the inspector. Native planar BRep cuts show actual blade
or vane profiles and meridional spinner/duct surfaces; structural parts clear the
plot. Curve sampling81points/edge and199chord thickness stations are declared.
Radius/chord/stagger/count use the design frame/reference; native TE and thickness
are measured. Assumed signedLP=-30RPM, HP0, local axial/swirl0m/s, dry air15C and
101325Pa. Calculate W,Re,Mach,solidity and geometric flow/chord misalignment.
No Cl/Cd/efficiency/mass flow or aerodynamic-quality score is manufactured.

**PASS (portable/static):**533core tests44.312s, including5new independent
unit/direction/zero-flow/path/phase/boundary checks. Focused Ruff PASS.
**FAIL (native01):** all19blade cuts and representative surfaces passed, then a
probe expected >90°misalignment with0.2m/s imposed axial velocity still active.
At the selected inner section this expectation was wrong. Correct only the test
setup tozero axial velocity before that reverse-flow check; no equation/tolerance
changed. Retain the failed observation and its actual calculated values.

**PASS (native02, plan02 SHA
7ff9fc01c7b37853fa7fe3b00997886bf15fcbe299b98e828ada99f86b4e5087):**
19actual blade cuts plus3stator families,5spinner/duct/liner cuts and mechanical
selection; actual measured TE0.8mm and bounded thickness. Header/tab, input,
span, native section plot render, ghost on/off,20Hz marker timer/Pause, motion/
exploded interlocks and overlay cleanup pass.56paths/112markers, no new CAD
objects, transparency properties unchanged. Save while overlay active retains
all434Placement matrices,435objects and ManifestJSON. Fresh reopen433parts,
maximum matrix delta0.0. GUI82.222s, sampled peakRSS915062784B, reopen2.754s,
continuous normal1, source fence exact, global prefs preserved, strict seal0
before/after exact known unsealed ASCII preservation. Evidence airflow01.

Default outer fan cut has chord13.68mm, radius101.828mm, W0.319902097m/s,
Re299.613264, Mach0.00094008, geometric misalignment36.230769°, solidity0.7697355.
These are input-dependent kinematic calculations; the local velocity assumption
is not a solved static-fan inflow. Existing XFOIL's adapter rejects Re<1000 and
its isolated2D method is not validated for this rotating row. No solver run was
launched. Primary references read: NASA turbofan/Re/Wind-US viscosity pages and
Drela/Youngren primer; exact links/formulas/assumptions in docs/engine-airflow.md.

**BLOCKED (CUA GUI01):** owned27234 reports workspace ready; CUA exact-path binding
returns an old prior Quit dialog and app-name binding is invalid. Only the owned
workspace plus thumbnail extension appear, not a second GUI host. No stale-dialog
action taken and no visual airflow pass claimed. Native API/plot render remain
separate PASS. Add a standard --airflow launcher mode to open the requested view
directly, with labelled native Qt/viewport render artifacts for inspection.
The algorithms verified above are unchanged; CLI/bootstrap validation follows.

**PASS (normal --airflow startup/native render, GUI02):** owned27662 reports
workspace/header/navigator/inspector active, airflow_active=true and
Aerodynamics tab active. Startup selectsFan-blade01 and opens the prescribed
paths with virtual ghosted casings. Terra reviews the actual native Qt workspace
render: assembled engine, distinct blue/cyan/orange routes, readable illustrative
legend, selected native section and measured0.80mm TE. Lower input/results fields
require the available inspector scroll. This is a native rendering artifact,
not a live CUA screenshot. The ordinary solid-viewport saveImage export omits the
transient overlay; retain it labelled as such, use the workspace render to review
paths. Native render/ready/capture receipts in airflow01/gui-02.

Observed after the render:27662 exited (monitorCLOSED, normal1, no resource-stop
signal) and engine-assembly.FCStd checksum changed froma176…34a to8ca6…6b2.
Save/exit authorship is unverified; Terra sent no CUA input after this launch.
Do not claim the app remains open or restore over the new save. Preserve it
byte-for-byte in place and in the ignored observed-later-save backup. Also retain
the original tested a176…34a assembly as engine-assembly-print-source.FCStd.
Read-only ZIP comparison:435objects, manifest/part roles unchanged;434placement
records differ at most4.996003610813204e-16 in serialized quaternion values,
within the existing persistence criterion. Shape BRep blob bytes differ, so full
kernel equality of that later save is not claimed. Print meshes were not
regenerated. Save history is explicit; no user work was overwritten.

The user was asked whether to reopen or leave FreeCAD closed after this external
state change. Until answered, preserve closed state; completed code, native API
acceptance, rendered intake preview and report/usage documentation are available.
Direct live CUA verification remains blocked by the stale window binding. Next
eligible action is the requested reopen choice or live UI verification when the
binding recovers. No numbered playbook prompt follows42. No CFD/physical airflow
validation, manufacturing, purchases, uploads or publication was performed.


## 2026-11-18 — MECHANISM01: Variant1 coursework animation → printable 3D assembly

**PASS (digital scope complete):** User requests the animated scheme in
Desktop/UNI/kursayin ashxatanq/bacatrutyun as a printable, assembleable3D model,
then explicitly selects Variant1. Inspect both generated pages and original
model.py; preserve all original UNI files. Capture HTML/model hashes, actual JS
constants and24 reference poses in projects/coursework-variant1/source-reference.json.
Source HTML hash is unchanged at delivery. This new request authorizes opening
its model, superseding the earlier engine-only closed-state/reopen question;
engine files and their saved-version history are preserved.

Implement independent domain/coursework_mechanism.py and host adapters
freecad/coursework_mechanism.py plus coursework_motion.py. Retain source circle
branch0, clockwise input, EF slider branch and50deg CDE angle; convert drawing
mm via MU*1000*0.35. Choose35% real-size hand-operated FDM model (not the source's
210RPM/load case): AB14.722058, BC89.210083, CD66.15, ED73.5, EF70mm;
A=(122.5,-52.5), D=(0,0). Slider stroke24.499990mm (sampled0.5deg).
Base201.5x176.293487x9.8mm fits the chosen220x220x250mm bed. Declared defaults:
PETG,0.4mm nozzle/0.2mm layers,4walls/5top-bottom/25%infill, solid sleeves/spacers.
These are assumptions, not a validated printer profile.

Create a separate crank wheel, BC link, rigid CDE bell crank, EF link, captive
slider, base/guide, removable end cap, six bearing sleeves and four spacers:
17printed assembly pieces,25metal pieces,42physical assembly objects.12unique
3MF/STEP pairs include two fit coupons. M4 button-head screws and9wide washers
are explicit nominal envelopes; no real threads/drive recesses are modelled.
F intentionally omits a lower washer, whose original envelope fouled the guide.
The end cap is removable vertically; no tall fixed entrance bosses obstruct
endwise slider installation. M3 captive nuts and blind screw-tip relief preserve
flat base support. Hardware sources and actual-size limits are in the guide.
No motor, structural/load qualification or original coursework force rating.

**PASS (native05 console/API):** source-pinned bootstrap/create/fresh-reopen on
selected FreeCAD27.1.0dev/Python3.13.18/Qt6.11.3, normal pressure1 throughout;
strict vendor seal0 before/after and global preferences unchanged. Build7.767s,
peak sampled RSS114671616B; reopen0.890s/RSS150274048B. Every print solid is one
valid closed positive-volume solid; posed assembly objects match intended native
solids (centre/volume/common comparison). Exact571BRep commons across rigid
internal pairs and72poses at5deg detect zero overlap>1e-5mm3. This is sampled,
not continuous swept-volume proof. Slider + its installed hardware passes101
insertion poses0.5mm apart with cap removed.12freshly reopened independent3MF
meshes pass bed/bounds/closure/manifold/orientation/component checks; exporter
self-intersection checking remains false. STEP files retain native solids.
Evidence docs/evidence/mechanism01/native05; full working receipts in ignoredtmp.

Earlier attempts remain explicit: native01 finds the lower F washer collision;
native02 passes motion but the subsequent assembly-path review finds fixed
entrance bosses unsuitable for insertion; native03 detects M3 tip penetration;
native04 has no collision but a check incorrectly asks Compound.CenterOfMass,
fixed to the already-validated single Solid API; final native05 passes all gates.
No earlier intermediate kit is delivered. docs/evidence/mechanism01/earlier-attempts.json.

**PASS (portable/static):**537tests in43.696s, including four new closure/reference/
rigid-pose/input tests; recorded core.json. Ruff passes seven new Python files;
three macros compile and parse under Python3.10 grammar. No source changes to
existing engine/workspace integrations are needed for this separate model.

**PASS (native GUI02 API/reopen):** GUI01 is stopped by its resource guard at
pressure2/5s before the macro produces a result; user applications stay open.
After normal pressure returns, GUI02 passes real Qt Start/Pause timer,90deg and
180deg angle/slider controls, solved Coin rigid transforms, Explode/Reassemble,
Reset and unchanged saved CAD placements. GUI11.274s, peak sampled RSS432111616B;
fresh reopen0.441s,42parts, maximum placement matrix delta0. Preserve the original
native geometry file under projects/coursework-variant1/evidence; promote the
verified GUI-styled save as the user-facing assembly. Source shapes/3MF are not
regenerated by view animation. Known pre-site ASCII cache is preserved outside
the absent host under exact hash/manifest checks; strict vendor seal0 restored.
Global preferences remain43a93944…78e406/mode420.

**PASS (Terra artifact review):** actual native Qt workspace/exploded renders show
readable controls and the complete colored mechanism. Small fasteners cluster
in the exploded projection; this is an inspection view, not the assembly order.
The guide supplies the actual numbered assembly sequence. These PNGs are native
render artifacts, never labelled CUA screenshots.

**PASS (Terra live CUA):** fresh application binding recovers. Start visibly
advances angle0→8.8deg; Pause observed at82.3deg with14.62mm slider travel.
Explode visibly separates components, then Reassemble/Reset restore0deg and
0.00mm. Direct90/180entry is NOT verified in CUA (AX setValue did not change it);
it is independently verified by the native API test. Live screenshot appears in
tool output but is not archived. Actual observation in live-cua.json. Leave owned
PID29069 open, assembled and paused0; startupready42parts/controls and normal1
observed again by primary. Current preference hash remains unchanged. Prelaunch
strict seal0; do not claim post-exit cache cleanup while this live host is open.

**PASS (delivery):**33files copied with checksum equality into
Desktop/UNI/kursayin ashxatanq/Variant1/3D-print-kit, including native assembly,
individual print library,12separate3MF/STEP pairs, Armenian/English assembly
instructions, reference SVG, native preview PNGs, manifest and Open-3D.FCMacro.
Sibling Variant1-3D-print-kit.zip is checksummed; receipt in
projects/coursework-variant1/delivery-receipt.json. Dedicated local launcher
scripts/open_coursework_mechanism.py and macro add native controls without
changing the existing workspace/engine profile. No commit/push, publication,
purchase, upload or physical manufacturing occurs.

**PENDING (physical):** print/coupon measurements, real fastener dimensions,
assembly fit, wear and loaded operation. The next eligible check is the small
fit coupons if the user chooses to print; no numbered prompt follows42. The
requested digital conversion is complete; independent earlier engine records
retain their own physical/CFD limitations.


## 2026-11-19 — MECHANISM02: correct rigid V lever and clarify fixed D

**PASS (requested digital correction):** The user points out the triangular
part and hard connection at D. Re-read the source's link table: link2 is BC;
link3 is a rigid two-arm CD/DE angle at50deg, swinging about the stationary D
pivot. The earlier CAD had an unnecessary C-E physical brace; the dashed source
construction line did not specify that brace. Remove it rather than changing
centre distances or the source kinematics. The old source-fidelity claim applied
to positions but missed this physical shape discrepancy; preserve that history.

An optional clarification asks whether D means rigid CD/DE with a fixed pivot
or a whole lever locked to ground. No answer arrives during this work. Follow
the explicit source/standing goal of an animated mechanism: D is fixed in
position, CD and DE are rigidly joined and rotate together about D. Do not claim
a welded-to-ground lever or a general native assembly constraint solver.

Preserve the running user view before restart: Terra pauses at271.2deg and uses
Save As to tmp/mechanism02/current-ui-backup.FCStd; ZIP integrity passes,
94509B, SHA256f03ecedcdca84df35e4d432ccfac7764c1ee029e717df57ecd73de0f5151c044.
Only owned PID29069 is closed; other applications remain open. Snapshot prior
CAD artifacts and verify all33 external delivery files still match their old
receipt. Both earlier print kits remain intact; revision2 is a separate folder.

Change freecad/coursework_mechanism.py to create a single V-shaped solid without
C-E material. Add explicit revision/D-pivot properties and original scheme link
numbers to the native components. Serialize native document construction on the
host main thread under a supported native transaction. Clarify the Qt panel's
BC2/CDE3 labels and rigid-arm/fixed-pivot relationship. Opening an earlier file
shows a superseded-brace notice. The launcher defaults to print-kit-v2.

**PASS (native01):** Source-pinned bootstrap/create/fresh-reopen, normal1,
strict vendor seal0 before/after and global preferences unchanged. Build7.659s,
peak sampled RSS115982336B; reopen0.847s/RSS148488192B. Added material probes verify
both arms lie in one valid solid and the middle C-E span is empty. CDE volume
6954.784204→5876.284376mm3. All other11 print designs retain their native volumes;
all eleven actual3MF model XML payloads are byte-identical to revision1, verified
separately in mesh-change-comparison.json.42assembly pieces/17printed pieces/
12unique mesh/STEP designs are unchanged in count.571exact commons at72sampled
5deg poses show zero overlap>1e-5mm3;101slider-insertion samples still pass.
Meshes/fresh native reopen pass existing checks; continuous sweep, mesh
self-intersection and physical fit remain unperformed as already documented.

**PASS (GUI API/reopen):** GUI01 passes the revised native scene and controls.
Strengthen the D-specific regression, then GUI02 precisely maps native Coin
transforms of saved D/C/E to the solved positions: D stays fixed and both V arms
move together. D's sleeve/nut nodes retain identity transforms. Start/Pause,
angle/slider, Explode/Reassemble and Reset pass; saving/reopening restores all42
placements with maximum matrix delta0. GUI02=9.961s, peak sampled RSS443416576B;
reopen0.460s. The known pre-site cache is preserved by exact hash/manifest checks
only with the selected host absent, restoring strict vendor seal0 after tests.

**PASS (portable/static):**538tests in43.132s, including the new full-turn
D-fixed/rigid-arm regression. Ruff on the seven relevant Python files passes;
three macros compile and parse under Python3.10 grammar.

**PASS (Terra artifact/live observation):** Native render review sees an open V,
no C-E bar and legible link/D explanation. Fresh live CUA observes revision2 at
0deg and88.5deg, open V arms moving together while D appears stationary; this
visual observation is approximate, distinct from the precise native mapping.
Start/Pause advances0→8.8→88.5deg, slider15.95mm; Reset returns0deg/0.00mm,
assembled/paused. The tree is unavailable in inspected AX; the panel clearly
shows2BC and3CDE. Live receipt in mechanism02/live-cua.json. Leave owned PID31002
open with the corrected model, without saving over the generated source file.

**PASS (delivery):**33checksummed revision2 files in
Desktop/UNI/kursayin ashxatanq/Variant1/3D-print-kit-v2 and sibling
Variant1-3D-print-kit-v2.zip. Updated Armenian/English guides explain the open V,
D fixed pivot and source numbering. Only04-bell-crank-CDE needs replacement if
the earlier kit was printed; all other print meshes are unchanged. Native save,
previews, separate3MF/STEP and manifest are current. Receipt:
projects/coursework-variant1/delivery-receipt-v2.json. Original UNI HTML/model
inputs and previous kit are preserved. No printing, purchases, uploads,
publication or commit/push performed. Physical fit remains PENDING; next eligible
check is the existing fit coupons if the user chooses to print. No numbered
playbook prompt follows42.


## 2026-11-19 — MECHANISM_UI03: retain the modern AeroWorkbench interface

**PASS:** The user identifies that the mechanism was opened in the old UI.
Cause: coursework_motion.show explicitly activated PartWorkbench and created
its own QDockWidget; the separate launcher used another profile instead of the
normal AeroWorkbench startup. This was an implementation choice, not a user
request. Remove that route and integrate the existing motion controls into the
modern workspace's Inspector.

Preserve the current native document first via Terra Save As:
tmp/mechanism-ui03/current-ui-backup.FCStd, ZIP valid,92879B,
SHA256e57c2ece2392cb921f90dbcb3f13f524b687120fe2cbfd61fc90a7e4637f48ce.
Close only owned PID31002; no unrelated application closed.

coursework_motion.show now registers/activates AeroWorkbench, opens through the
existing workspace document adapter and returns an embedded QWidget controller.
Workspace recognises mechanism documents, enumerates all42grouped physical parts,
embeds controls in the existing Inspector and routes header Animate/Exploded view
to the mechanism. Selection/refresh keeps the same controller; document switch
or workbench exit releases its timer/scene transforms and restores/rebinds on
return. No independent classic dock is created. Component group expands on open.

scripts/open_coursework_mechanism.py delegates to scripts/open_workspace.py and
its established profile. The standard startup explicitly retains AeroWorkbench
after opening a saved native document and captures mechanism readiness/render.
The delivered Open-3D macro uses the same corrected show function. Physical
geometry, native assembly and all STEP/3MF files are unchanged.

**PASS (native GUI01/API/fresh reopen):** modern header/navigator/Inspector are
visible; embedded controller is inside the Inspector rather than a QDockWidget;
all42parts are enumerated in Components. Header Animate Start/Pause, crank angle,
slider, fixed D/rigid V transforms, header Exploded/Reassemble, Reset and automatic
document-switch cleanup/rebind pass.42placements remain unchanged; fresh saved
reopen maximum matrix delta0. GUI8.125s, peak sampled RSS492584960B; reopen0.348s.
Source hashes remain unchanged, normal pressure1, global prefs identical and
strict vendor seal0 before/after known-cache preservation with the host absent.
Receipts in docs/evidence/mechanism-ui03/gui01.

**PASS (portable/static):**538tests in43.771s; Ruff on changed Python files,
macro Python3.10 grammar/compilation and scoped diff whitespace checks pass.

**PASS (Terra native-artifact/live review):** renders show the modern header,
42Components and embedded Inspector with no classic toolbars/separate mechanism
dock. Primary controls legible; long part names are ellipsized and the slider
track is faint at0, noted as minor layout limitations. Live CUA confirms the
normal launcher opens the modern UI: header Animate→Pause→Animate, paused65.5deg/
slider10.71mm; header Exploded→Reassemble separates then returns parts. Inspector
Reset pose returns0deg/0.00mm, assembled/paused. Owned PID33019 remains open with
no save. Current normal-startup.json reports workspace/header/navigator/Inspector
active and mechanism_parts42. The archived PNG is labelled native Qt rendering;
live observations are separately recorded in live-cua.json.

Update the existing revision2 Armenian/English guides and preview images in the
project and UNI delivery; checksum-guard old files/archive and retain their
previous versions in ignored tmp before updating the ZIP/receipt. All model,
STEP and3MF hashes remain unchanged. No publication, upload, purchase, printing
or commit/push. Next eligible action is user work in the modern interface; no
numbered prompt follows42. Prior physical-fit limitations remain unchanged.


## 2026-11-19 — TERMINAL_EDIT01: move edit conversation into the app terminal

**PASS (existing session/context handoff):** User asks to discuss edits in the
application terminal rather than desktop chat. Inspect actual installed
Codex0.169.0 CLI help and existing PTY/terminal implementation. Existing login
status returns0; do not read credentials or alter config/auth/trust/approval
policy. The app already owns shell33121 with foreground Codex33175; preserve
that conversation instead of launching a duplicate. Its active-project/session
directory is the current print-kit-v2. A separate existing app-server child is
also left untouched.

The observed terminal is only3rows x180columns, making the conversation appear
blank. Native UI splitter/float attempts do not enlarge it sufficiently. Add
260px renderer minimum and440px default bottom-dock target to the terminal/
workspace adapters. Implement a native main-thread sizing macro and execute
through Terra's actual Macro dialog. It redocks/enlarges the SAME panel without
restarting jobs. Actual native receipt:16rows x146columns, shell33121 unchanged.

User's existing terminal question about fewer metal parts becomes visible.
Codex's F2 warning is a deprecated multi-agent configuration notice, not a
connection/auth/trust failure; do not change the global settings. Provide
projects/coursework-variant1/TERMINAL_HANDOFF.md with the actual model paths,
source, fixed-D/V-lever decisions, modern UI and evidence, plus explicit limits
of managed-project MCP editing for this native mechanism. It does not pretend
the desktop transcript or unsupported native tools were inherited.

Terra submits ONE normal context message to the EXISTING Codex conversation,
continuing the user's question there. Actual Return is required after Send line:
LF inserts a draft newline. Observe Working and a real git status invocation;
context-read completion and final model reply are not observed before lock.
Record live observations in docs/evidence/terminal-edit01/live-cua.json. No
geometry edit is requested/performed by this setup task; the terminal agent may
continue the user's separately submitted edit request.

**PASS (implementation/static):** scripts/talk_edits.py provides a repeatable
new-session helper using verified --cd/--no-daemon/--no-alt-screen flags and the
existing user config/auth. It is dry-run inspected and Ruff passes; the existing
session is kept, so no second-session launch is claimed. Macro compiles/parses
under Python3.10 grammar. docs/terminal.md records the workflow and bounds.

**BLOCKED (last live input hotfix):** Source now sends CR (actual Return), not LF.
The native in-place macro also rebinds only the panel's own two submission
signals, with no shell input/restart. Before that second macro execution CUA
returns cgWindowNotFound and IOConsoleLocked=Yes; owned host33019 remains alive.
Do not bypass the lock. Ask the user to unlock; existing Codex work remains
running. Live reapplication and read-only /help submission proof remain pending
unlock; do not mark this live CR-button test passed. Actual keyboard Return
already submitted the context successfully.

No app restart, unrelated process termination, CAD mutation, new physical
manufacturing, purchase, publication or design upload performed by this setup.
Next eligible action: finish the in-place Send line binding when unlocked, then
continue the edit conversation in the terminal. No numbered prompt follows42.


## 2026-11-19 — TERMINAL_LAYOUT02: larger right-side terminal

**PASS:** User explicitly requests a larger terminal on the right. Preserve the
existing live conversation; do not restart, close or send input to it. Terra
confirms desktop unlocked and host33019/shell33121/Codex33175 still alive. The
terminal agent is already working on the user's separate model-edit request;
this layout task performs no CAD/model action and leaves its Python Console alone.

Change terminal_panel.show_terminal to right-dock at preferred680px width,
minimum560px, sharing right-side tabs with Inspector. Allow that shared pane to
widen beyond the Inspector's earlier420px cap. Remove the workspace terminal
button's competing bottom-dock override. Keep the renderer's260px minimum height.
Update the in-place native macro for the same layout, refusing to replace a
missing session; it does not reload modules or end/restart jobs. Apply the
previously pending CR submission-signal binding while preserving the live turn.

**PASS (native API/live Terra):** Execute the macro through the native Macro UI.
Receipt native-right-layout.json: right_docked=true, floating=false,680x925px,
39rows x80columns, shell33121 unchanged and foreground33175 unchanged. CUA sees
a large readable Terminal on the right with the model visible at left; existing
Codex remains Working. No terminal message, interruption, model/pose change or
console closure performed by this task. CR binding is installed; an end-to-end
new Send line submission is deliberately not attempted during the active turn.
The preceding locked-desktop obstacle is resolved by the now-unlocked session.

**PASS (static):** focused Ruff and macro Python3.10 grammar/compilation checks.
No new unit tests for this reversible UI layout change. docs/terminal.md updated
with the user's preferred right-side layout. Leave Terminal selected/focused and
the same conversation running. Next eligible action is continuing edits in that
terminal; no numbered playbook prompt follows42.


## 2026-11-19 — MECHANISM03: reduced metal and visible printed bearings

**PASS (requested digital change):** User approves the proposed reduction from25
to12metal pieces and asks for visible bearings. A displayed optional choice
distinguishes printed collars from added metal ball bearings; no selection is
received. After displaying the choice again on request and allowing time to
reply, proceed with the stated printed-collar default, consistent with fewer
metal parts. These are actual printed plain-bearing sleeves/thrust collars,
never represented as rolling-element bearings.

Terra binds the actual weekly app by bundle path (the stable app shares its
bundle ID). Native saveCopy preserves the live v2 document before changing the
view: evidence/live-before.FCStd, ZIP valid; original path/Modified=true retained.
Exact BRep comparison of all42live components with v2 source passes, so no
unrecorded native geometry edits are discarded. Original document stays open.
No host/terminal restart, extra heavy host, global preference change or other
application termination is performed.

Revision3 is saved separately under
projects/coursework-variant1/print-kit-v2/low-metal-v3. All original revision2
top-level files remain intact. It contains38assembly pieces:26printed and12metal
(six M4 screws, six regular M4 nuts). Replace nine metal washers with three
printed lower washers plus six13.6mm-OD stepped teal bearing collars. The1mm nut
seat, original sleeves/clearances and screw engagement remain unchanged. Replace
the four M3 end-stop pieces with a single printed dovetail sliding stop with
two side-release hooks. Keep fixed D, rigid50deg open V and source kinematics.
The two latch arms share the inverted print bed face; a dedicated small track/
catch coupon permits fit/retention checks without a full base print.

**PASS (actual native GUI-thread geometry/export):** Final prepare11.451s;
host cumulative sampled peak RSS474890240B (not isolated task peak). All print
solids valid/closed/single/positive-volume.72poses at5deg,561exact BRep overlap
checks find none>1e-5mm3.101slider insertion samples,53pressed-stop slide samples
and21launch-pocket top-drop samples pass. Rigid lifting/withdrawal intersect the
retention features as intended. Linear1.2mm pressed-arm envelope is geometric,
not an elastic/force/fatigue analysis. All15independent3MF designs pass actual
file parse/closed/manifold/orientation/bed checks;15STEP counterparts export.
Both native documents close/reopen in the SAME running host with unchanged
geometry/placements. Fresh-process reopening is explicitly UNRUN to preserve
the FreeCAD-owned PTY; mesh self-intersection and continuous sweep remain unrun.

**PASS (native modern UI/API):**38components; six actual2.4mm-high teal printed
collars. Linked0/90/180/270angles, slider, fixedD/rigidV transform mapping,
Explode/Reassemble, Reset and unchanged saved placements pass. UI4.879s, host
cumulative peak RSS488718336B. Terra visually observes modern UI,38components,
six raised teal collars and two latch arms. Latch engagement is not measured by
the visual observation. Native viewport PNGs are labelled renders, not CUA
screenshots. Source updates are limited to the versioned generator, bearing/
explode presentation and normal coursework launch target. Existing v2 generator
calls remain reproducible through low_metal=False; v3 is an explicit opt-in.

**PASS (portable/static):**5domain tests and7workspace tests. Ruff and Python3.10
grammar checks pass for changed/staged code. The previous538-test suite is not
claimed rerun. English/Armenian v3 guides,15mesh/STEP pairs, native assembly/
print library, previews, manifest and adjacent Open-3D macro are provided.
Evidence is kept with the kit and indexed in docs/evidence/mechanism03.

**PENDING (physical):** printing, measured fits, actual fastener envelopes,
collar/washer creep or wear, latch elastic response, release/retention force,
fatigue and loaded operation. Digital clearance is not physical validation.
No purchase, printing, upload, publication, commit or push. Earlier external UNI
v2 delivery is intentionally unchanged. No numbered prompt follows42; next
eligible check is the fit coupons if the user chooses to print.


**PASS (MECHANISM03 installed-source follow-up):** Native canonical source hashes and production controller rebind pass in1.490s; original unsaved v2 remains intact. Focused12tests rerun after installation pass; Ruff/grammar and delivery checksums pass. Terra sees Animate→Pause→Animate and actual mechanism movement. The user appears to resume animation; stop CUA on app-change rejection and preserve that user state. Exact live angle and live Reset remain unverified, distinct from passed native API reset. No additional host/terminal action.


## 2026-11-19 — WORKSPACE_CLEANUP01: examine, organize and remove unused files

**PASS (requested filesystem cleanup):** Inspected working rules, product scope,
environment, current progress/decisions, existing Git changes, the full directory
inventory, executable path references, retained artifacts, installed replacements,
open files and mounted images. Existing code and project changes were preserved.
The user explicitly requested examination, organization and deletion of unused
workspace files.

Removed **11,259 files and 144 obsolete SDK symlinks**, totaling **2,212,405,438
logical bytes (2.21 GB / 2.06 GiB)** across 43 explicitly selected groups. This
counts deleted file lengths; APFS physical space reclamation was not measured.
Deleted items are installed application/dependency download archives, completed
terminal compiler output/build-only Qt SDK, the superseded terminal wheel spike,
project bytecode, Ruff/font caches and local Finder metadata. Original upstream
source payloads, including their packaged metadata, remain intact.

Only ignored paths were selected. None were tracked or open, and no selected
installer was mounted. File hashes, modes and modification times were checked
again immediately before deletion. A compressed per-file SHA-256/symlink-target
ledger was written before removing bytes; group receipts identify the retained
installed replacements. The terminal library remains in .deps and resolves Qt
from the installed host, with no runtime dependency on the deleted SDK.

**PASS (organization/document checks):** Add docs/workspace.md, projects/README.md
and projects/coursework-variant1/README.md, linked from the main README. These
identify application code/checks, project models, current low-metal-v3 coursework,
older revisions, example results, releases and local runtime/history directories.
Existing paths remain stable for launchers, manifests and evidence readers.
All 95 checked local links resolve. The normal coursework launcher still targets
v3; the retained terminal library matches its installation manifest. Both native
files and all three exports required by check_final_release remain present.

**PASS (preservation):** The initial comparison of 34,862 retained file/symlink
records against the pre-cleanup snapshot passed exactly, using content hashes/
targets, modes and modification times. A later comparison finds a concurrent
terminal_panel.py edit (mtime10:50:31UTC); leave the current source intact and
record both hashes rather than overwriting it or claiming exact equality.
All 34,862 files remain present; the other 34,861 records are unchanged.
Deliberate documentation edits, .git, active .aeroworkbench state and managed
Python environments are outside that snapshot; none of those runtime/environment
directories was a deletion target. All CAD
models/revisions, unique generated reports, numerical results, failed acceptance
runs, backups and quarantined vendor caches remain. tmp/prompt42 is retained
because current acceptance code still consumes it. Unique output/ deliverables
and all installed .deps runtimes/source are retained too.

**PASS (portable checks after sandbox retry):** The initial sandboxed run executed
538 tests but reported 12 permission errors for process enumeration/private socket
operations. Preserve that failed-attempt receipt. The approved outside-sandbox
rerun passes all **538 tests in 44.514s**, exit 0. This includes synthetic process/
protocol integrations and saved-fixture replay, not live native CAD acceptance.
This cleanup changed no application implementation. Focused diff whitespace and documentation
navigation checks pass.

During verification, 188 regenerable cache files reappeared. Their process of
origin is not inferred; clear them again with a separate hash ledger, deleting
another2,535,333bytes. Keep the intermediate failed snapshot check as history;
the final receipt separates the retained concurrent edit from missing files.

**PASS (read-only running-session observation):** lsof still finds the original
FreeCAD PID33019 mapping the retained terminal library and Codex PID33175 in the
same print-kit-v2 working directory. No app restart, terminal input, CAD mutation,
solver job, external file move, commit/push, purchase, upload or manufacturing.
No new native UI or physical-validation claim follows.

Changed files: main README navigation; the three new workspace/project indexes;
this progress entry and the decisions entry; and cleanup, preservation, navigation
and test receipts plus deletion ledger under docs/evidence/workspace-cleanup01.
All pre-existing changes remain. See that folder's README for the evidence index.
No numbered prompt follows42; next eligible work is the user's next task.


## 2026-11-19 — PROJECT_TERMINALS01: separate project terminals and Codex chats

**PASS (implementation and in-place installation):** User requests a terminal with
Codex chat for each project. Add a FreeCAD adapter manager keyed by open document
identity, lazy terminal/Codex startup and automatic routing when the active model
changes. Duplicate document labels stay independent; Save As/rename updates context
without moving the running shell or replacing its chat. Panels retain the preferred
large right-side layout. Background terminals and workbench switches preserve jobs,
scrollback and drafts. Close/End affects only the corresponding PTY; app exit ends
the application's owned sessions. Private context files identify the model/path/
units and explicitly require live binding/revision checks before CAD edits.

Adopt the existing terminal in process; preserve its widget, shell and foreground
Codex conversation. The Codex chat button focuses a running session without sending
input to it. A new session uses ordinary CLI authentication/configuration/policy,
the project directory and a context prompt; startup waits for normal memory pressure.
No app restart, other-application closure, CAD mutation or policy bypass occurs.
Automatic cross-restart/reopened-document chat resumption is outside this bounded
change; ordinary Codex history remains available.

**PASS (actual native GUI-thread/PTY check):** A separate synthetic project context
starts a real shell PID 39202, produces its marker, and routes back to the original
panel automatically. Original shell 33121/foreground 33175 remain unchanged. Only
the fixture is stopped. Terra observes the project-labelled terminal, Codex chat
button and existing conversation/reply. A second live Codex model turn is **UNRUN**;
the fixture is a shell and does not establish a second model conversation. A later
read-only process check still finds original host 33019, shell 33121 and Codex 33175.

**PASS (portable/static):** All **541 tests pass in 46.140 s**, including three new
document identity, Save As and shell quoting tests. These include synthetic and
replayed process/solver checks, not new physical/native solver acceptance. Focused
Ruff and format checks pass; all five task code/macro files parse as Python 3.10.
Installed `codex-cli 0.170.0 --help` confirms `--cd`, `--no-daemon` and
`--no-alt-screen`. Native execution verifies the already-installed Qt/PySide 6.11.3
signals/dock/timer/PTY methods; no extra Qt runtime or app-server API is introduced.

Changed files: new project_terminals.py adapter, terminal_panel.py routing/lifecycle,
workspace.py Terminal entry point, enable_project_terminals.FCMacro, three focused
tests, docs/terminal.md and these records. Evidence:
[PROJECT_TERMINALS01](evidence/project-terminals01/README.md). Existing unrelated
changes and the user's conversation are preserved. No numbered prompt follows 42;
next eligible work is the user's next task.


## 2026-11-19 — PRINT_COMPANY01: package Variant1 for a printing company

**PASS (local supplier handoff):** User intends to obtain printed parts and assemble
them personally. Package the latest low-metal revision 3, preserving all source CAD,
earlier revisions and UNI deliveries. Supply 15 individual designs in STL/3MF/STEP
alternatives, a CSV order list, separate metal-hardware list, blank measurement
sheet, quote-request message, English/Armenian assembly references and a three-page
print/assembly PDF. No CAD worker, geometry edit or host restart is needed.

One kit uses **26 printed assembly pieces and 12 metal items** (six M4 screws and
six nuts), plus three fit coupons. Stage A contains nine pieces: three coupons and
six actual assembly samples. Stage B adds the remaining 20 only after customer fit
approval; accepted samples are reused. Final shipment is 29 printed pieces, not a
second full set. The quote request specifies unassembled labelled bags, PETG FDM,
millimetres/100% scale, supplied bed orientations, separately quoted hardware and
shipping, and no printing until the customer accepts the quote. Physical fits,
latch performance, creep/wear and loaded operation remain **PENDING**.

**PASS (actual file/mesh checks):** All 15 source 3MF and 15 STEP hashes match the v3
manifest; STEP units are millimetres. Binary STL preserves source triangles. All 15
STLs independently parse as closed/manifold/oriented single components with equal
facet counts, maximum bound difference <1e-4 mm and volume agreement rel_tol 1e-5.
Mesh self-intersection analysis is **UNRUN**. Quantities, all 45 delivered format
hashes and relative guide links pass. The 57-file ZIP passes CRC, safe member paths
and byte/hash comparison against every packaged file. Scripts/macros, native CAD
documents/backups and private home paths are excluded from the supplier handoff.

**PASS (PDF and delivery checks):** ReportLab 5.1.0 creates three A4 pages in an
isolated task venv. pypdf 7.1.1 checks page/text content; Poppler renders all pages,
and all three are visually inspected: legible tables/assembly image, no observed
clipping. PDF content covers quantities/stages, process/nominal fit checks, metal
BOM, assembly order, F's omitted lower washer and the 26 mm squeeze-release latch.
Primary material/process sources are linked beside their limited guidance.

ZIP: projects/coursework-variant1/Variant1-PRINT-COMPANY-v3.zip, **457,428 bytes**,
SHA256 **6b952d1a87902bf2c4c0f995f9fd6f4697074e10b84a7684f3416820fe98a2cd**.
A byte-identical copy is on Desktop. SHA256SUMS.txt indexes the 56 payload files; the archive also contains the checksum list.
The PDF is also at output/pdf/Variant1-Print-and-Assembly-Brief.pdf.

Changed files: scripts/build_print_company_package.py; local print-company-v3
folder/ZIP/delivery receipt and PDF; project README; this progress/decisions record;
[PRINT_COMPANY01 evidence](evidence/print-company01/README.md). Focused Ruff/format
and Python 3.10 grammar checks pass. Prior native geometry evidence is retained,
not rerun or promoted to a physical pass. No recipient/destination is specified:
**nothing is uploaded/sent, purchased or ordered**. No numbered prompt follows 42;
next eligible physical check is the staged fit samples after a quote is accepted.


## 2026-11-19 — DESK_ENGINE01: printable electric desk engine, intake and wiring

**Status: BLOCKED for live CAD construction/new addon exports; design preview and
portable software checks PASS.** The user requests an engine to print in separate
parts,assemble and display on a desk,with visible intake,lights and electrical
connections. Reuse the existing240mm-fan/404.101mm-body modular engine as the
bounded starting design. Preserve its original native/3MF files and every other
open project's work. No numbered playbook prompt follows42.

**PASS (actual read-only native API and live Terra observation):** FreeCAD
27.1.0dev/e140bd89,the exact document AeroWorkbenchProject and terminal
UUIDa484548b-c0d7-4a9e-9f14-538cd35f808a are confirmed. The document is unsaved
and contains only AeroProject metadata. Installed mergeProject/saveCopy
signatures were captured before implementing their use. The local command
bridge discovery file is absent; no supported bridge CAD mutation was claimed.

**Implemented,acceptance PENDING:** a GUI-thread/serialized/transactional
installer restricted to that exact empty target and source SHA256. It preserves
an empty native copy before importing the unchanged kit,and is intended to keep
the same document/chat through Save As. It adds four stationary twin-LED towers,
a blank-lid electronics box,purchased motor/controller/board envelopes and
illustrative cable routes. Three new print designs/six pieces have builder/export
code; **no addon geometry or3MF has actually been produced**. Model/mesh/native
reopen,clearance and installed-control checks remain UNRUN. This is a product
development installer,not an added general MCP geometry capability.

**PASS (design/artifact checks):**12V reference architecture,independent main/
motor/light switches,Cytron manual speed/run harnesses,eight separately resistor-
limited LEDs,full electrical netlist,primary component references,stationary light
layout,part-by-part guide and SVG diagrams. Use four blue inlet/four yellow core
LEDs,each1.5kohm/0.25W. Independent worst-case Ohm's-law checks give8.842mA/branch
and0.1115W/resistor at12.6V/5%low resistance. These are calculations,not measured
illumination or thermal/electrical-system performance. Pololu3255and the existing
2:1belt give a nominal28.5RPM assumption;the HP spool remains unpowered. Actual
speed/air intake have not been measured;the60RPM constraint is not a verified
shutdown function.

**PASS (actual native Qt preview + separate Terra UI observation):** user sees a
small two-tab design viewer over the same project: Intake and lighting,and
Electrical connections. Both SVG diagrams rendered;label crossings and initial
scroll position were corrected and visually rechecked. A stale,already-deleted
QDialog caused one failed reopen;the failure is preserved and the corrected
reopen passes. Leave the preview on Intake and lighting. This is explicitly an
illustration,not a live CAD render,CFD result or hardware control. No geometry,
terminal input,document switch,host restart or additional conversation was used.
Temporary native CUA outages recovered;they are no longer the blocker.

**PASS (focused portable/static):**13tests:3electrical boundary/netlist tests,
2wrong-project/changed-document guard and kind tests,7workspace tests and1import
boundary test. Ruff lint/format and Python3.10grammar checks pass. SVG XML,
netlist/module consistency and local guide links pass. Source hashes and full
results are in projects/desk-engine/evidence/software-checks.json. The earlier
538-test suite and original native engine acceptance are not claimed rerun.

**BLOCKED (actual resource admission):** the initial sandbox cannot read macOS
pressure;preserve that failure. The approved outside-sandbox check then refuses
native work. Later explicit readings,including the final check,report pressure2
(warning);the existing gate requires1(normal). It stops before importing FreeCAD
or constructing any addon. Keep the1GiB/120s/one-heavy-worker policy. Do not
weaken the gate or close the user's applications. Physical printing,actual
printer/LED/switch/fastener fits,shaft retention/guarding,balance,electrical
assembly/temperature/stall/transients,RPM and airflow remain PENDING.

Changed by this task: projects/desk-engine guide/netlist/SVGs/evidence;projects
index;new domain engine_electrical,FreeCAD desk_engine/electrical_panel modules;
small workspace/document-kind integration;addon checker;twofocused test modules;
and these progress/decision entries. Task macros and attempts remain under
tmp/desk-engine01. All pre-existing and concurrent project changes are preserved.
No purchase,upload,publication,printer start,commit or push.

Next eligible work:resume DESK_ENGINE01native acceptance after observed pressure1;
first validate addon geometry/exports,then install only if the exact original
empty target still matches. If the user changed it,reinspect without redirecting
the chat to another document. No new numbered prompt is eligible after42.


### DESK_ENGINE01 retry — 2026-11-19

User asks to try again. **BLOCKED (actual resource admission):** the approved
outside-sandbox native-addon retry again reports macOS pressure2(warning),
requiring1(normal). It stops before importing FreeCAD or creating geometry.
Preserve the previous native attempt with a timestamped copy and record this
retry in projects/desk-engine/evidence/retry-01.json. No geometry or new native/
3MF output was generated. No gate was weakened and no application was closed.

**PASS (separate live Terra observation):** after the user changes app and the
preview is already closed, refreshed native state shows AeroWorkbenchProject,
0components,and Terminal · AeroWorkbenchProject selected. A rejected preview
close click is not claimed as an executed close. No installer,terminal input,
project switch or host restart. The earlier13portable test results remain
historical;code was unchanged and those checks were not repeated.

Changed files: retry/attempt receipts,desk-engine guide/evidence index and these
records. No new design decision;all previous choices and restrictions stand.
Next eligible work is this same task's native acceptance at observed normal
pressure1,after rechecking the exact project binding. No numbered prompt follows42.


## 2026-11-20/21 — PRIVATE_JET01: separate-part private jet turbofan teaching kit

**PASS (digital kit and local supplier delivery); BLOCKED (live loading); physical
fit PENDING.** The user requests a private jet rotor engine for student assembly,
separate details rather than a fused engine, and a sendable exact-quantity print
file. Work is restricted to AeroWorkbenchProject1 / terminal
262586b5-cca1-45ac-83e8-d21ad9dbdf25. Actual native read-only API inspection confirms
that unsaved document, its original project/revision IDs and sole AeroProject
metadata object. Separate Terra UI observation confirms its zero components and
running project terminal. Other open designs and prior changes are preserved.

Choose an original hand-turned FJ44-1A-inspired business-jet architecture: one fan,
one axial booster, one centrifugal impeller, folded annular combustor, one HPT
and two LPT rows, with concentric independent spools. Nominal length330mm,
fan160mm and maximum case-lug span208mm. EASA IM.E.016 issue13 section III.2 is
the stage source; Smithsonian documents integrated production fan/compressor
construction. Detachable fan/booster blades are explicitly teaching adaptations,
not production architecture claims. All profiles/counts/fittings/dimensions are
original kit choices. No operational engine or powered/fuel/air/thermal system.

**PASS (actual isolated native console, native-10):** installed FreeCAD27.1.0dev/
Python3.13.18/Qt6.11.3 arm64 builds **44 unique valid closed positive-volume solids**
and **128 separate assembly objects**. These include64 individual axial blades,
5discs,10retainers, a separate integral centrifugal impeller, three shaft pieces,
collars, spinner, eight casing halves, removable stationary/bearing half-rings,
combustor halves, a slinger teaching ring and two cradles. Five additional fit
coupons yield **133 printed pieces**. The root compound is only a display owner;
the physical parts and print files remain distinct, unfused components.

All **44STL +44 3MF** files independently parse as one outward, consistently
oriented, closed manifold component, with no duplicate/degenerate facets. Native
bed envelopes fit the assumed220x220x250mm machine. Bounds difference is checked
against.16mm; mesh/native volume against1% (actual maximum.590801%). The installed
six-significant-digit3MF writer collapsed numerical seam edges; canonicalizing
mesh vertices on a.001mm grid and removing only collapsed facets passes the same
strict topology checks in both formats. General mesh self-intersection analysis
is UNRUN. Millimetres/100% scale and one-piece-per-file quantities are explicit.

Five exact prototype interface proofs report zero hub/blade, adjacent blade,
retainer/blade and outside-two-pitch-sector volumes. Rotational repeats use these
proofs, with bolt holes below the blade-root region. AABB and construction-derived
radial bounds exclude separated material; **97 remaining exact CSG common checks**
find zero printed-part solid intersections. This is nominal assembly evidence,
not a continuous motion, screw/head clearance, strength or physical fit test.
Both44-part and128-part native models save/reopen with valid component solids
**in the same isolated console process**. Fresh-process reopen tooling exists but
is UNRUN at the later warning pressure; it is not promoted to PASS.

Actual native-10 outer monitor/native phase33.632/33.380s, maximum sampled
RSS421,904,384B, pressure1 throughout; owned worker and group freshly absent.
Use the existing private config/bytecode bootstrap and sampled1GiB/120s monitor,
plus the single-heavy-worker lease. No resource criterion is relaxed. Prior
failures are retained: native-01 admission warning2; direct bundled-Python exit139
without native receipt (corrected to initialized freecadcmd, with a final direct-
import guard); native-03/04 optional STEP volume difference.002938mm3/1.769ppm;
native-05/06 seam degeneracy; native-07/08 timeout with owned cleanup; native-09
finds two18.410mm3 stator/case-lug intersections. Recutting seating grooves after
lug fusion removes those collisions in native-10. STEP is excluded from delivery,
with its failed accuracy check intact; no STEP tolerance was weakened.

**PASS (local delivery/PDF):** Private-Jet-Trainer-PRINT-KIT-v1.zip contains96files:
88individual STL/3MF alternatives, exact full/A/B quantity lists, seven-page PDF,
assembly/hardware/measurement instructions, manifest and checksums. StageA has
7pieces: five coupons plus actual LP-front/HP shaft samples; StageB has126remaining
pieces and reuses accepted shafts. Final printed assembly128 + tests5. Purchase
separately **57screws +57 M3 nuts =114 metal items**, with exact lengths/counts.
Supplier ships labelled separate parts without glue or preassembly. PETG/.4nozzle/
.2layer/220x220x250mm are explicit unmeasured starting assumptions. Full production
follows sample-fit approval. Archive CRC/safe paths and all byte/hash comparisons
pass. No app code, native backups or private home paths are in the supplier pack.

ZIP2,273,366B, SHA256
417b1cc239e63f836fceffb49499afc5c58703af30681e6c7a6311b810278ed9.
The PDF is output/pdf/Private-Jet-Trainer-Print-and-Assembly.pdf; all seven final
Poppler page PNGs are visually inspected with no observed clipping/overlap.
pypdf7.1.1 verifies page/text/44part IDs; ReportLab5.1.0 generated it. Earlier
DESIGN-DRAFT and failed attempts remain historical, clearly superseded. Accepted
assembly and unique-parts FCStd copies are under projects/private-jet-trainer/model.

**BLOCKED (actual exact-target GUI installation):** Terra runs the reviewed
installer macro once in the existing host. It checks the exact terminal/document/
empty revision, then refuses at _reference_budget with “Free memory before
rebuilding the engine model” (observed warning2). It stops before backup/merge,
so no geometry is installed into the user's live document. Terra separately
observes the same empty project, running terminal and conversation afterward.
Preservation/merge/SaveAs/GUI controls and native viewport acceptance are PENDING.
No app restart, project switch, terminal input or another target is used.

**PASS (focused portable/static):**19tests:7new definition/binding/kind tests
(including explicitly synthetic guards),5existing geometry-domain tests and
7workspace tests. Ruff lint/format passes for8Python files;10Python/macro files
parse as Python3.10. Existing unrelated changes remain. Current source receipts
and actual native acceptance hashes are recorded separately; later launch-guard/
formatting edits do not change the accepted native artifact. The full historical
541-test suite is not claimed rerun.

Changed files: new domain/FreeCAD private_jet_kit modules; three build/guide/delivery
scripts and monitored launcher; small workspace document-kind predicate; focused
tests and console macro; project models/print-company-v1/PDF/ZIP/evidence/index;
and these project records. Evidence starts at
projects/private-jet-trainer/README.txt and evidence/software-checks.json,
native-10/{result,create-monitor}.json, delivery.json and install-result.json.

Physical printing, measured dovetail/shaft/nut/screw fits, assembly, independent
hand rotation, retention, wear and structural strength remain PENDING. No upload,
supplier message, purchase, publication, printer start, commit or push. No numbered
prompt follows42. Next eligible work is this same project's live installation and
optional fresh-process reopen at observed normal1, followed by staged physical
fit samples after the user's manufacturing arrangements.


### PRIVATE_JET01 final live-loading attempts — 2026-11-21

Digital delivery above remains PASS. A second actual GUI installer attempt again
stops at the unchanged resource gate before backup/merge; receipt is preserved as
install-attempt-02.json alongside01. To avoid the delay between an external normal
reading and GUI macro execution, Terra runs a bounded GUI-thread QTimer admission
macro. It samples actual pressure every500ms for at most30s, rechecks the exact
blank target, and would call the unchanged installer only at normal1. All61actual
samples across30.287s report warning2, so it stops **BLOCKED without calling the
installer**. It never treats elapsed time as admission. See deferred-install.json.

Separate final Terra observation confirms AeroWorkbenchProject1 is still unsaved,
empty/0components with its running named terminal and conversation. No geometry,
SaveAs or document switch occurred in that live host. The accepted native CAD and
96-file supplier ZIP remain saved and unchanged. The deferred macro also passes
Python3.10 grammar parsing. No more resource retries occur in this task. No prompt
follows42; next eligible work is the same target's live loading/fresh-process check
at normal1, and separately the seven physical fit samples. No supplier contact,
upload, purchase or manufacturing command was made.


### PRIVATE_JET01 screenshot follow-up — 2026-11-21

User shares the terminal completion screenshot. **PASS (read-only artifact check):**
the accepted assembly and saved native copy remain byte-identical, SHA256
f2165fb8fd4e1ad3dd0ce06072fd1471467c760c585ac1f7fb6a7ed1dfd3f49a.
The supplier ZIP still matches delivery.json SHA256
417b1cc239e63f836fceffb49499afc5c58703af30681e6c7a6311b810278ed9.
Native CAD and supplier ZIP CRC checks pass. The order explicitly distinguishes
five additional coupons from seven first-stage pieces: the latter also include
two actual shafts, reused in the final 128-piece assembly.

**BLOCKED (new actual same-project GUI admission retry):** one external sysctl
reading reports normal1, then warning2 before native execution. Terra confirms
the exact weekly host has AeroWorkbenchProject1 selected, unsaved, 0 components,
with its running terminal and prior conversation. A fresh bounded GUI-thread
retry pins the accepted artifact hash, retains the existing identity/resource
guards, and would verify original document/metadata/PTY preservation if admitted.
All 60 GUI samples through 30.100s report warning2. The installer is never called;
no backup, merge, Save As, geometry mutation or project switch occurs. The two
prospective installer output paths are still absent. Existing refusal evidence
is preserved rather than overwritten. No further retry is made in this follow-up.

**PASS (separate native UI observation/static):** Terra executes the retry macro
exactly once and observes the same empty project/chat afterward. The macro parses
as Python3.10. No application implementation changes or new solver tests; earlier
19-test/geometry results remain historical. Changed files are the retry macro,
evidence/resume-from-screenshot.json, preserved refusal, screenshot-followup.json,
README status addendum and these records. Saved CAD, supplier package and PDF are
unchanged. No application closure/restart, terminal input, gate change, upload,
purchase or manufacturing. Physical fit remains PENDING. No prompt follows42;
next eligible action is the same project's live installation at actual normal1.


### PRIVATE_JET01 assembled project and animation — 2026-11-21

**PASS (actual same-project GUI installation):** user explicitly requests the
assembled engine, built from separate details, inside its project file. A fresh
guarded retry samples normal1 and calls the unchanged installer. Blank saveCopy,
transactional merge and SaveAs succeed in the original AeroWorkbenchProject1,
terminal262586b5-cca1-45ac-83e8-d21ad9dbdf25. Save to
projects/private-jet-trainer/model/Private-Jet-Trainer-assembly.FCStd. All128 parts
are separate native objects and navigator leaves. Original project JSON,
document identity, shell48769 and Codex48823 are preserved. Host sampled RSS
242647040→895991808B, lifetime sampled peak914358272B; physical footprint
732202808→1353025816B; pressure1 before/after. The console worker's1GiB monitor is
not misrepresented as a GUI physical-footprint cap. No extra host or geometry
builder is launched.

**PASS (native controls/CUA):** separate closed positive-volume single solids,
selection/isolation,128 transient explode nodes, Reassemble and unchanged physical
shapes/placements/visibility pass. Terra observes the assembled cutaway,128 parts,
expanded Fan/individual blades and preserved chat. Saved-file ZIP/XML inspection
finds128 Part::Feature objects and128 PhysicalParts links; original blank backup
has only AeroProject. Initial inspection incorrectly counted XML dependency
descriptors as objects; corrected typed-Object parsing passes, with no CAD defect.

Initial workspace refresh wrongly assumed every PrintableEngine had the older
belt-kit manifest. Fix capability binding without creating fake metadata, then
implement the explicitly requested private-kit animation. New host-independent
private_jet_motion defines74 LP,22 HP and32 stationary parts from exact registered
IDs. LP drives fan/booster/LPT1/LPT2; HP drives impeller/slinger/HPT. No motor or
belt ratio is applied. Airflow controls remain unavailable for this geometry.
Update only existing live class methods, preserving widgets, proxy identity and
the terminal. No restart is needed.

**PASS (actual native animation/API):** two shared Coin transforms/96 moving
attachments, exact transform matrices, independent LP/HP turns, fixed-case
handling and detached single-part X/Y/Z rotation pass. Actual Qt timer advances
LP21.812deg in0.714s at pressure1. Pause, Reset, Explode/Reassemble interlock and
save-during-preview preserve CAD shapes/placements and the original metadata/PTY.
Terra separately sees6RPM movement with changing angle, Pause and Reset to0deg.
Leave the model assembled with Motion controls ready. Animation is visual
kinematics; no force, gas dynamics or collision-sweep simulation is implied.

**PASS (focused portable/static):**8 private-kit,3 new private-motion,5 existing
engine-motion,7 workspace and3 exploded-layout checks (26 total). Host-independent
motion import, Ruff lint/format and Python3.10 grammar pass. These tests include
synthetic bindings and do not replace native evidence. The full suite is not
claimed rerun. Accepted native source and supplier ZIP hashes remain unchanged.
Fresh-process reopening and physical fit remain UNRUN/PENDING respectively.

Changed files: new domain/private_jet_motion.py; engine_motion/motion_panel/
airflow_panel adapters; focused tests; three task macros; populated model/blank
backup and evidence/{assemble-in-project,assembled-project-ui,assembled-project-
files,animation-native}.json; project guide/index and these records. Earlier
failed/blocked receipts remain. No app closure, terminal input, upload, purchase,
printer command, commit or push. No numbered prompt follows42.

### INSTITUTE_AXIAL02 — 2026-11-21, authorized next revision

**PENDING (new design/native acceptance):** user finds revision1 too basic for an
aviation institute and requests realistic engine contours, narrowing compression
and expanding turbine passages. User explicitly selects “Multi-stage axial
teaching engine (recommended)” over the existing FJ44-style centrifugal core.
Preserve the working revision1 and its print package. Build an original labelled
axial teaching revision; do not call its new stage architecture an FJ44 replica.
Retain printable individual components, same-project presentation, independent
spool/single-part animation, and visible qualified gas-path teaching cues. Primary
FAA/NASA/UK propulsion references are being checked. No new geometry, print
acceptance or flow-solver result is claimed yet.

### INSTITUTE_AXIAL02 — digital model and project installation, 2026-11-21

**PASS (native geometry/fresh-process reopening):** build the user-selected axial
teaching revision with434 physical pieces,252 individual rotor blades and99
unique printable designs including4 coupons. One fan,4 LPC,9 HPC,1 HPT and4 LPT
rows form a contracting compressor annulus and expanding turbine annulus. Add4
CoreNozzle quarters to form the final converging outer tailpipe beyond the exhaust
cone spokes. Reuse430 immutable CFM56-5B part shapes and original rigid placements;
exclude the3 motor-only parts. Rename the former driven pulley as an LP handwheel
without changing its PrintPart identity or geometry. This original CFM56-style
architecture is not represented as FJ44/OEM production geometry.

Native-06 construction passes, including16 exact added-nozzle interface common
checks (no volume above1e-5mm3). Native-07 independently reopens the saved file in
a fresh process:434 single valid closed positive-volume solids,430 reused shapes
matching original volumes/world vertices/bounds,4 valid new nozzle pieces. Largest
source vertex delta1.769e-13mm, bound delta1.137e-13mm. Accepted native SHA256:
936ee4809aabbc111c4ee74f3312833852f755cd4626317bf50b5ff0705c1a4d.
Both the original accepted source and public model copy retain this hash.
Native create/reopen run one worker at a time at actual normal1, with unchanged
120s/1GiB sampled-memory policy; outer elapsed8.532s/13.045s and peak sampled RSS
318078976B/519454720B. Owned processes/groups are absent afterward. FreeCAD27.1.0,
Python3.13.18,Qt6.11.3,arm64 observed. Native-01 has a wrapper FAIL for missing pid
metadata despite its inner reconstruction PASS; corrected later. Native-02..05
are superseded430-part iterations, retained as historical evidence.

Use an InstituteEngineProxy organizer without an aggregate Shape;434 real leaves
remain selectable while avoiding duplicate whole-engine tessellation. This is a
FreeCAD adapter optimization, not a change to independent domain/command contracts.
Exact annulus areas exclude blade blockage. Compressor exit/inlet0.338 and turbine
exit/inlet1.883 are geometric area ratios, not pressure ratios. FAA/AP3456/NASA
primary references inform qualified teaching labels. No CFD or pressure, massflow,
force, performance or physical-operation result is invented.

**PASS (actual same-project installation/native UI):** after the user unlocks the
Mac, install the pinned accepted source at actual native normal1, preserving the
existing original document/project JSON, terminal UUID and shell48769/Codex48823.
Create model/Private-Jet-v1-before-institute.FCStd with saveCopy, then transactionally
replace only owned revision1 engine objects and SaveAs model/Axial-Institute-
assembly.FCStd. Existing v1 files/package and other projects/apps are preserved.
Native receipt confirms434 leaves and19 anatomy rows. GUI sampled RSS270778368→
815644672B, physical footprint915998664→1406847208B,pressure1 before/after. The
console worker's1GiB sampled-memory cap is not a GUI footprint claim. Terra sees
actual axial cutaway,1 assembly ·434parts, fan leaves and new anatomy plot/table.
Fix initially poor dark-appearance table contrast with explicit table/header/
selection colours; Terra separately confirms legibility. No restart/chat input.

**PASS (portable/synthetic/static):**35 focused tests across institute anatomy,
private kit/motion, engine motion, workspace, exploded layout and airflow. Ruff
lint on changed institute/motion/flow/workspace sources and formatting on7 new
institute scripts/sources/tests pass. Python3.10 grammar passes for17 source/macro
files. These are portable/synthetic checks, distinct from the native receipts;
the full suite is not claimed rerun.

**PASS (local delivery):**99 independently checked STL/3MF design pairs,434assembly
pieces plus4coupons =438shipped. StageA24pieces includes20 reusable production
samples and4coupons; StageB414 after actual sample acceptance. CSV quantities,
mesh topology/bounds/volume agreement and all archived bytes pass. Supplier ZIP
has206files, SHA2569e11c01242ec2c8b1ff2847db2416e6ffcf3f58764110171a770768f5032d6c5,
with verified identical Desktop copy Axial-Institute-PRINT-KIT-v2.zip. Hardware is
a provisional fit plan; real screw/head/nut envelopes, tapping and retention are
not qualified. The four-page teaching/assembly PDF is rendered and visually
reviewed on every page; initial diagram-caption overlap corrected. Source PDF and
package PDF hashes match. Isolated task venv uses ReportLab5.1.0/pypdf7.1.1; core
project dependencies are unchanged. Native-08 actual tessellation and offline
Matplotlib3.11.2/Numpy2.5.5 preview are labelled geometry renders, not CUA captures
or manufacturing meshes. All heavy workers completed before GUI testing.

**BLOCKED (actual timer acceptance):** manual native Coin rotations show164LP,
152HP and118fixed parts with2shared nodes/316attachments and independent axes.
Pressure then changes to warning2 before the Qt timer starts. Preserve initial
refusal. One bounded GUI retry records60warning2samples over30.067s and never
calls verification again; guards remain unchanged. Further manual-control/flow
checks are separate and their final result follows below. Mac locks again during
the final manual check; user explicitly unlocks again and authorizes temporary
idle-sleep prevention during the demonstration. No permanent power setting is
changed. Do not call revision2 actual timer playback passed from v1 evidence.

Changed files: new domain/institute_axial; FreeCAD institute_axial/institute_panel;
engine_motion/motion_panel/airflow_view/airflow_panel/workspace/workspace_document
adapters; build_institute_axial/run_institute_axial_native/build_institute_delivery
scripts; institute unit/native tests; task UI macros; axial-institute-v2 models,
package/guide/evidence; project READMEs/index and these records. Physical fit,
strength, wear, clearances with real hardware and student assembly remain PENDING;
general mesh self-intersection and continuous motion collision sweep are UNRUN.
No upload, supplier message, purchase, print command, commit or push. No numbered
prompt follows42. Remaining acceptance is guarded v2 playback and physical samples.

**PASS (final actual manual controls/air-path view):** after the second explicit
unlock, the previously issued static macro finishes and writes its receipt. The
initial missing receipt is not called a failure or a passed check before it exists.
Read-only diagnostic subsequently finds the original document, no modal and no
recent task traceback. No blind static rerun occurs. Manual-controls-airflow-native
confirms selection/isolation, detached X/Y/Z single-part rotation,434transient
explode nodes/Reassemble,19stage selection, complete/cutaway casing,104qualitative
paths/208markers, actual manual Coin phase movement, complete overlay cleanup,
unchanged shapes/placements/visibility, saving and original project/chat/PIDs.
Final pressure2; no animation timer starts. Leave assembled with the paused
illustrative overlay and anatomy tab. Terra observes blue intake/cyan bypass/
orange core paths and compression/combustor/expansion labels in the live viewport.
The offscreen native saveImage omits those transient path nodes; it is not used as
evidence that the live paths were absent. Keep CUA observation distinct from that
native image and the offline tessellation render.

**PASS (independent saved-file cross-check):** current project ZIP/XML contains434
typed Part::Feature objects and exact PrintPart quantities match PRINT_ORDER.csv;
preservation backup contains128parts. CSV independently sums24StageA+414StageB=
438pieces. Current saved project SHA256b084bea6e150776b7f331469afeb325d1ce79b8569969ec591eb40ac96fd4de1.
This is not mislabelled a fresh native reopen of the mutable project; accepted
source fresh reopening has its separate native-07 receipt. Actual revision2 Qt
playback remains BLOCKED by the preserved pressure admission evidence. Remaining
physical acceptance is PENDING; no numbered prompt follows42.

**PASS (final CUA layout observation):** larger single-line COMPRESSION,
COMBUSTOR and EXPANSION labels are separated vertically at the observed camera
angle after correcting the combustor anchor for the axonometric projection.
Terra observes small but readable captions, the paused104-path overlay and the
readable anatomy table; native-ui-observation.json records actual CUA facts.
Earlier two-line/anchor observations are retained, not relabelled passed. Final
source/macro Python3.10 grammar and Ruff lint/format pass. Local ZIP/all206archived
files, matching Desktop copy and reviewed PDF hashes are rechecked unchanged.
No further geometry build or timer retry. Leave the user's model visible and the
original terminal/applications open. Automatic playback remains the exact external
memory-pressure blocker; next eligible action is v2 guarded playback at normal1.
No numbered prompt follows42.

### INSTITUTE_PLASTIC03 — 2026-11-21, all-plastic revision authorized

**PENDING (new acceptance):** user accepts converting the axial institute model to
all-printed connectors. Preserve v2 CAD/package and same-project terminal. No
purchased nylon fastener is silently substituted. Use headed4mm/6mm printed pins
with separate tapered keeper keys, wider case lugs/flanges, split positively
captured HP collar, integral LP handwheel/sleeve, four LP and two HP D-coupled
shaft sections, and printed closed support cradles. No metal screws/nuts/grub
screws, inserts, glue, board hardware or motor in this prototype bill of materials.
Keep hand-turned educational scope and physically unmeasured fit/retention explicit.

Actual axial envelopes show v2 had as little as0.3mm behind a rotor, insufficient
for robust printed locks. Choose axial scale1.8 for stage/case stations, retaining
original airfoils, blade roots, fan diameter,19rotor rows and annulus ratios. Rebuild
hub sleeves/cases and relocate rings without stretching their mating thicknesses.
New nominal rotor connector axial margins exceed1.0mm before the fixed rows.
Shaft sections and split135degree support straps target220x220x250mm printer beds.
Full assembled envelope must be measured from final CAD, not assumed from a scale.
All clearances and PETG process parameters remain prototype assumptions.

**PASS (actual initial native construction):** native-03 and native-04 build774
separate parts/133designs with168pin+keeper joints, LP220/HP218/fixed336. These are
superseded candidates, not accepted supplier kits. Native-01 interface check FAIL
finds0.00014538mm3keeper interference; trim nominal taper width. Native-02 actual
pin/keeper solids then PASS. Audit narrows its API list: Matrix/Rotation/Placement
were first exercised in native-03, not interface-only native-02. Initial collision
batch finds a stand keeper touching FanCase. Tangential keeper orientation and
relieved lap ears fix that observed pair; native-04 batch0 passes254exact common
checks. Batch1 stops under actual warning2; no result means no check PASS. Stop
coordinator; preserve refusal. Reduce later collision workload to32sequential
bounded batches, retaining unchanged120s/1GiB/normal1/one-worker gates.

Split each270degree cradle strap into two135degree pieces plus a printed top lap
lock to fit the assumed bed. Native-05 candidate is under test: expected780assembly
parts,170pin+keeper joints and135designs including18coupons. Do not call these
acceptance counts until actual creation/export/reopen/collision receipts exist.
Continue portable implementation, guides and manifests independently at resource
refusals. Terra read-only observation sees user changed v2 to Exploded/Motion while
this work runs; original434part project and terminal tab remain open, no UI changes
were made by that observation. No application closure/restart, uploads or printing.

### INSTITUTE_PLASTIC03 — final digital acceptance, 2026-11-21

**PASS (actual final native model/fresh reopening):**780 self-contained App::Link
physical instances and138 internal print definitions, including252 individual
blades and170 pin+keeper joints (340connector pieces). LP220,HP218,fixed342. All
are valid closed positive-volume single solids, with manifest volumes and actual
world bounds matching their Link placements. The complete native envelope is
725.506x278.400x284.200mm; all138 unique bed-oriented meshes fit220x220x250mm.
No metal screws/nuts/grub screws, inserts, glue, board hardware or motor are in the
prototype assembly BOM. Four LP/two HP shaft sections, grooved split HP collar,
integral LP handwheel/sleeve and two-piece cradle straps implement the connections.
Final native SHA256bd42290481c99c288ce6216a3e11272e59b3701d6443ac10c2f5b491d66e948b.

Native-05 is BLOCKED during the large Part::Feature assembly save (335380480B
sampled RSS); only its4.1MB unique library completes. Native-06 is refused before
launch at warning2. Preserve both. Switch to built-in separately selectable
App::Link instances with internal masters: native-07 passes, reducing the assembled
file to4.4MB rather than duplicating780 shape payloads. This changes representation,
not quantities or individual part geometry. Root remains an empty organizer.
Versioned display bounds permit1024 pieces for this revision; native memory/time/
pressure gates stay unchanged. A bounded30s admission window waits for actual1.

Retain and fix observed rigid contacts at the unchanged1e-5mm3 tolerance:
large keeper grip vs LPC case0.0009677mm3 (native-08 trims tab8→6.4mm); spinner pin
head vs inner spoke0.24757mm3 and rear strap vs tapered case4.02459mm3 (native-09
adds a small head pocket and conical0.5mm cradle clearance); exhaust seam keeper
vs steep cone3.4331/0.3634mm3 (native-10 reverses16 exhaust/nozzle keeper instances
for tail-side insertion). Native revision receipts prove material-removal subsets
for relieved masters and preservation of untouched masters/placements. A diagnostic
first assumes CenterOfMass on a compound and fails; use its actual bounds instead.
No failed/partial collision receipt is promoted to acceptance.

**PASS (final complete nominal collision coverage):** all32 fresh native-10 batches
pass3,863 exact common checks.204 same-row blade-repeat pairs inherit the immutable
source's accepted unchanged geometry/relative layout; all other broad-phase
candidates are checked exactly. No reported intersection above1e-5mm3. Fresh reopen,
6mesh phases and32collision phases are separate normal1 monitored runs. The final
40 collected phases (including revision/save) keep one worker,120s and1GiB limits;
maximum sampled RSS312852480B/footprint249398160B and owned workers/groups absent.
FreeCAD27.1.0/Python3.13.18/Qt6.11.3 arm64 observed. This is nominal static geometry,
not a continuous rotation/insertion sweep, friction/strength solver or physical fit.

**PASS (local supplier delivery/PDF):**138 STL/3MF alternatives,780assembly pieces
plus21coupons=801shipped. First73pieces contain52 reusable production samples and
21coupons;728remaining only after actual acceptance. Three additional retention
coupons cover the HP groove, LP spinner cross-hole and spinner boss. Independent
mesh readers verify all formats, volume agreement against native records, bounds,
closed/manifold one-component topology and preserved units. Initial writer call
uses the existing helper's wrong signature; preserve its partial directory and fix
the call/header before delivery. Final ZIP284entries byte/CRC verified with matching
Desktop copy, SHA2564e04e84a6f2776ec28da453bd718407cbc668d8bdac1b6a44d5be0dd360ebb65.
No private host paths in package text or nested3MF XML. Four-page assembly guide
rendered and reviewed on every page; correct taper/arrow and add measured envelope;
final package renders are pixel-identical to reviewed pages. PDF marker executes
once for this creation operation. No new workbook is authored: CSVs are machine
CAD quantity/joint/fit manifests. No source/native files or old supplier packages
are overwritten.

**PASS (portable/synthetic):**40 focused tests, including5new all-plastic tests for
connector axial margins, preserved annuli, invalid dimensional inputs, explicit
spool ownership of shared keeper geometry and nonoverlapping780-piece exploded
layout. These remain separate from actual native geometry. Final static checks
and pending GUI evidence are recorded separately; no full-suite claim.

**BLOCKED (live installation/controls, current observation):** Terra reads original
v2 project still open with434parts, user-selected Exploded/Motion and terminal tab;
no GUI mutation during worker runs. Later CUA cgWindowNotFound is independently
confirmed as IOConsoleLocked=Yes. User unlock request is pending. A guarded installer
and native Link/controls/timer macro are prepared, requiring this final digital
acceptance, original project/chat identity and actual normal1. Move live patching
inside exact-target/evidence/budget gates after Terra review, so refusals do not
clear the user's transient view. The installer has NOT run; do not claim v3 is in
the current live project. Native v2 and its saved package remain preserved. Finish
independent artifacts while awaiting unlock. Temporary idle-sleep prevention only.

Changed files: domain/institute_plastic; native institute_plastic/institute_panel,
engine_motion and airflow_view; exploded_layout;4all-plastic build/run/collect/
delivery scripts; unit/native tests and task UI macros; all-plastic-v3 CAD,138design
exports,801-piece supplier package, guide and evidence. Remaining physical fit,
keeper retention, shaft endfloat/runout, wear, cradle stability and repeated
assembly are PENDING; general mesh self-intersection and continuous motion sweep
UNRUN. No upload, order, purchase, manufacturing, app closure/restart or PTY input.
No numbered prompt follows42. Next eligible action: same-project native install
and control/timer checks after unlock at actual normal memory, then physical samples.

### INSTITUTE_FASTENERS04 — 2026-11-21, missing fasteners in exploded view

**PASS (diagnosis; actual Terra CUA observation):** the accessible desktop still
shows the434-part axial-v2 project, in assembled cutaway with Motion selected.
V2 lists purchased screws separately; its CAD assembly does not model them. The
accepted780-piece all-plastic V3 contains340 individual printed pins/keepers.
Separately, code inspection finds exploded preview preserves cutaway-hidden
stationary connectors, which would omit them from a V3 exploded view.

**PASS (implementation and portable fake-host checks):** exploded preview now
snapshots owner/part visibility, reveals all physical pieces, hides any aggregate
owner, and restores the previous visibility on Reassemble/cleanup, including a
failed native node insertion. Casing controls clear the preview before changing
visibility. V3 display masters colour connectors magenta. Three new lifecycle/
failure tests and three existing layout tests pass; CAD placement invariance is
checked in the fake host. Ruff passes4changed source/test files and Python3.10
grammar passes6source/macro files. These are not native display observations.
Prepared live hotpatch includes ExplodedView; native QA now explicitly checks
all780pieces/340fasteners visible from cutaway and original visibility restored.

**BLOCKED (actual live installation):** Terra executes the guarded installer once.
All60GUI-thread samples report memory pressure2 over30.027s. No installation,
hotpatch, backup, target file or CAD mutation occurs. An independent sysctl and
portable monitor also read2afterward. Preserve receipt as
`all-plastic-v3/evidence/install-blocked-memory-01.json`; native Link controls and
timers remain PENDING and the QA macro was not executed. No gate weakening,
app closure/restart or terminal/Codex input. Earlier desktop-lock blocker is now
cleared; normal memory1is the current prerequisite.

Accepted V3 source, V3 supplier ZIP, V2 accepted source and V2 ZIP hashes remain
unchanged. `fastener-visibility.json` separates portable PASS from live BLOCKED.
Changed files: exploded_view, institute_panel, institute_plastic, lifecycle tests,
installer/QA macros and workspace/project evidence records. Physical fit/keeper
retention remain PENDING. Next eligible action is same-project installation and
native visibility/control/timer verification at normal1. No numbered prompt
follows42.

### INSTITUTE_FASTENERS04 — resumed installation and native acceptance

**PASS (actual same-project installation, 2026-11-21):** following the user's
“do it”, Terra resumes native UI work. Memory initially reads2; it returns to1
naturally, without closing applications. The optional garbage-collection macro
is not executed. Native UI stale-state refusals delay menu delivery; no rejected
action is counted as run. The guarded installer then observes1at22.120s and
installs780App::Link instances/138internal definitions in AeroWorkbenchProject1.
Original project JSON, terminal UUID and shell48769/Codex48823 remain unchanged.
SaveAs creates `all-plastic-v3/model/All-Plastic-assembly.FCStd`; saveCopy preserves
the434-part working V2 beside it. Normal1afterward. GUI point samples show RSS
307232768→685178880B and physical footprint1324534040→1570474336B; these are not
worker samples or a whole-system memory-cap claim. Existing gates stay unchanged.

**FAIL then PASS (actual native controls):** first QA finds Complete casing leaves
220stationary connectors and4strap pieces hidden. Diagnostic confirms the panel
retains an older class object than its module export: direct V3 helper works,
but the live slot still uses quarter-only dispatch. Refresh methods on both the
module class and `type(actual_controller)`, preserving widget/terminal instances;
native receipt `live-controls-refresh.json` confirms correct active methods.
The next QA stops at stage selection because its table row5was already current:
Qt emits no currentCellChanged for the same cell. Correct the QA trigger to clear
the current cell before selecting row5. Preserve both failure receipts; no
geometry change or acceptance assertion is weakened.

**PASS (final native static/manual controls):** `manual-controls-native.json`
confirms all780pieces and all340magenta printed fasteners visible in exploded
view from cutaway, with220previously hidden connectors and all original visibility
restored on Reassemble.780transient nodes; no aggregate duplicate. Actual Coin
matrices prove independent LP/HP instance motion even when keeper instances share
a master,438moving attachments/two spool transforms, fixed-part handling and
single-link X/Y/Z inspection. Isolation,19-stage table/HPC1selection, complete/
cutaway casing,104scaled qualitative paths and208moving markers pass. Native
placements, targets, prototype Shape identity, hidden masters, original metadata
and terminal/PIDs remain unchanged. Saved in reassembled coordinates.

**PASS (actual Qt timers):** `timer-native.json` records6RPM motion advancing
19.514degrees over0.650s and air-path phase advancing0.07236over0.652s, both with
working Pause and unchanged CAD/chat. Actual pressure remains1. These are viewport
kinematics/qualitative markers, not measured mechanical rotation or CFD.

**PASS (separate actual Terra CUA observation):** final foreground exploded V3
shows many distinct bright magenta pins/keepers across the model, Reassemble,
780-part navigator and original terminal tab. Leave this view open. Receipt:
`native-ui-observation.json`. No app closure/restart, user PTY input or supplier
action. Earlier memory/lock refusals are historical, not current blockers.

**PASS (independent saved-file/artifact checks):** saved XML has780self-contained
links,138definitions,340fasteners and LP220/HP218/fixed342; V2 backup has434pieces
and byte-identical project JSON. All link targets, roles and part identifiers
match accepted source. Translation/quaternion differences after native merge/save
are at most1.11e-16, below1e-10comparison tolerance. Raw serialized placement/BRep
bytes are unsuitable as a geometry-equivalence assertion after native rewriting;
do not infer a changed solid from serialization flags. Native in-session Shape
identity is checked separately above. Five immutable source/package/Desktop
hashes remain exact. `saved-project-checks.json` records this narrower evidence.

Changed files: existing live CAD and V2 preservation copy; installer/QA/controller
refresh macros, visibility diagnostic, saved-file verifier and project/evidence
records. Earlier6portable tests/Ruff remain PASS; corrected macros pass Python3.10
grammar and actual native execution. No further source/test change or full-suite
rerun. The user's bearing question adds no purchased hardware: current hand-turned
V3 includes printed plain-bearing supports. Physical fit, friction, wear, keeper
retention, runout and stability remain PENDING; powered operation is unvalidated.
Next eligible action is physical sample qualification when separately instructed;
no numbered playbook prompt follows42.

### Printer ZIP Desktop recovery — 2026-11-22

**PASS (file/archive check):** user reports accidental deletion of the Desktop
ZIP. Project's preserved supplier ZIP is present with the accepted SHA256
f053a24ca7b64adc6457a04ad2666cbbf82f6368370b982dcbbc76522654a4f7.
Restore that exact archive to Desktop using exclusive creation. Recheck copied
hash,284archive entries/CRC and all283checksummed members. No CAD, mesh or PDF
regeneration; prior physical-fit limitations remain. Evidence:
`all-plastic-v3/supplier-release-v3/desktop-restore-2026-11-22.json`.
No numbered prompt follows42; physical sample qualification remains separate.

### FreeCAD project reopening — 2026-11-22

**BLOCKED (actual Terra CUA/resource observation):** additional user request is
to open the saved V3 project. Fresh CUA inventory shows FreeCAD not running.
Five actual system-pressure readings over the bounded admission window all
report2; independent root sysctl also reads2. Existing model startup requires1,
so no launch/load is attempted and no app is closed. The native780-part project
file is present. Evidence: `supplier-release-v3/freecad-open-2026-11-22.json`.
Desktop ZIP recovery above is independently PASS. Next action is launching the
existing modern workspace with saved V3 at actual normal1; no numbered prompt
follows42.

### Institute size clarification — 2026-11-21

**PASS (record inspection):** the accepted V3 assembled envelope measures
725.506mm overall length, including the rear handwheel. User briefly requests
500mm, then cancels with “no no” / “its ok”. Only source/evidence inspection was
performed; no resizing, worker, CAD/UI mutation or print-package regeneration
was started. Keep the current accepted size and780-piece project. Physical
qualification remains the next eligible action when separately instructed;
no numbered prompt follows42.

### INSTITUTE_PRINT05 — complete illustrated printer delivery, 2026-11-21

**PASS (local artifacts):** user requests a sendable ZIP and PDF showing every
quantity and assembly instructions. Keep the accepted725.506mm V3 geometry;
do not resume the cancelled500mm resizing. Build
`Aviation-Institute-PRINT-PACK-v3.zip` and the separate23-page
`output/pdf/Aviation-Institute-Print-and-Assembly-v3.pdf`, with byte-identical
copies on the Desktop. The ZIP also contains that exact PDF. Preserve the prior
four-page guide, prior ZIP, CAD and live project/terminal unchanged.

The new booklet has seven print/assembly pages, nine illustrated catalogue pages
covering all138designs, and seven connector-register pages covering170joints.
Show actual orthographic mesh previews (not a common scale), bed envelopes,
model/coupon quantities and StageA/B quantities for every P-number. Include
19rotor recipes,11numbered assembly steps, shaft-section/printed-lock diagrams,
printed-bearing scope and all16tail-side keeper directions. Counts remain
780assembly pieces+21coupons=801; first73=52reusable production pieces+21coupons,
then728after actual fit approval. All IDs match the supplied file and bag names.

**PASS (independent document/content checks):** parse the original verified CSVs
and require every pin/keeper quantity to equal its170-joint usage count. Recheck
all276STL/3MF hashes against accepted mesh receipts; no geometry is regenerated.
Independent pdfplumber extraction checks all552printed quantity cells, all138
catalogue names/IDs and every170pin/keeper/spool/target assignment against CSV.
Printed column sums are780/21/73/728.16explicit tail-side notes; no private paths,
unintended500mm instruction or black-square glyph. Nonwhite text stays within
page margins. This is artifact validation, not a new native CAD/physical test.

**PASS (visual PDF review):** render all23pages at100dpi with Poppler; inspect each
full-page PNG. Refine cover/release wording, colour guidance and tail-side notes;
rerender. Inspect all five changed pages; the other18renders are byte/pixel
identical to the reviewed pages. No clipped/overlapping text, broken tables or
unreadable glyphs observed. PDF skill operation marker executes successfully once
for this creation operation. ReportLab4.4.9, pypdf6.21.1, pdfplumber0.11.10,
NumPy2.2.3 and Pillow12.3.0 are observed in existing Python3.13; no installation.

**PASS (archive/delivery):** one PDF,138STL and138alternative3MF files;284entries
byte/CRC verified and fresh SHA256SUMS written. Desktop copies match. Current ZIP
SHA256f053a24ca7b64adc6457a04ad2666cbbf82f6368370b982dcbbc76522654a4f7;
PDF SHA256bf401d571d864f558958348398d8f5dd84e9ca9378a8421346319911687bfecf.
Accepted CAD SHA and earlier ZIP4e04e84a... remain exact. Evidence is under
`all-plastic-v3/supplier-release-v3/`, including preview provenance, visual/content
review and delivery checks. Ruff lint/format and Python3.10 source grammar pass
for the new builder. No full test suite, native worker, solver or GUI action.

Changed files: `scripts/build_institute_supplier_booklet.py`, new PDF/ZIP/staged
supplier folder, preview/render/evidence files and project/progress/decision
records. Source print meshes, native models, app state and terminal remain intact.
Physical fit, friction, retention, wear, strength and stability remain PENDING.
No supplier contact, upload, purchase or printing. Next eligible action: the user
may send the ZIP for quotation, with physical StageAqualification before StageB;
no numbered playbook prompt follows42.

### FreeCAD reopening retry — 2026-11-22

**PASS (actual guarded launch and separate Terra CUA):** user asks to try again.
Initial root pressure reads2; Terra's fresh reading is1. The existing workspace
launcher opens saved `all-plastic-v3/model/All-Plastic-assembly.FCStd` normally.
Fresh ready.json reports OPENED,PID4563,document All_Plastic_assembly and active
modern workspace/header/navigator/inspector. Actual CUA shows the assembled
cutaway engine in foreground,1assembly/780parts and Terminal available. This is
a new session; no prior running PTY/PID preservation is claimed after the user
had closed FreeCAD. No model edits, app closure or geometry regeneration.
The earlier warning2refusal remains historical. Evidence:
`supplier-release-v3/freecad-open-retry-2026-11-22.json`. Desktop ZIP restoration
remains PASS; physical checks remain PENDING. No numbered prompt follows42.

### FreeCAD reopening — 2026-11-23

**BLOCKED (actual retry):** user requests opening the same project again. Initial
root pressure is1but it rises to2before launch. Terra confirms FreeCAD is not
running and seven fresh readings across the bounded admission window remain2;
independent root recheck also reads2. The unchanged AeroWorkbench startup check
requires normal1for model loading, so no app/model launch is attempted. Saved
V3 is intact; no other app is closed, no geometry/package change. Evidence:
`supplier-release-v3/freecad-open-2026-11-23.json`. Next eligible action is model
opening at normal1; no numbered prompt follows42.

### FreeCAD reopening retry — 2026-11-23

**PASS (guarded startup and actual Terra CUA):** the user's next retry begins at
actual normal1. Invoke the existing workspace launcher immediately; it returns0
without changing any guard. Fresh ready.json reports OPENED,PID24177 and document
All_Plastic_assembly with modern workspace/header/navigator/inspector active.
Terra independently observes the assembled cutaway engine,780-part navigator,
correct filename and Terminal button. No model edits, regeneration or closure
of other applications. Evidence: `supplier-release-v3/freecad-open-retry-2026-11-23.json`.
Previous warning2attempt is preserved as history. No numbered prompt follows42;
physical qualification remains separate.

### SPARKX i7 / CFS Nano compatibility inquiry — 2026-11-23

**PASS (dimensional check and current manufacturer documentation):** distinguish
the CFS Nano filament-feed accessory from the actual SPARKX i7 printer. Creality
official product/support specifications show260x260x255mm build volume,0.4mm
standard nozzle and PETG support. All138accepted design mesh envelopes fit in
their supplied orientations; maximum single-axis extent is200.371mm. This is
space/material capability, not a real slicer trial or physical fit pass. Actual
listing contents are unknown beyond the user's title. No printer is selected,
purchased or ordered; no model/package/slicer-profile change. Evidence and source
URLs: `supplier-release-v3/sparkx-i7-compatibility-2026-11-23.json`. Physical73-piece
first-batch qualification remains PENDING. No numbered prompt follows42.

### Two-stage coaxial gearbox review — 2026-11-26

**PASS (actual native geometry and separate analytic checks):** user supplies a
gearbox sketch/specification, independent of the completed numbered playbook.
Create `projects/two-stage-gearbox/model/Two-stage-gearbox.FCStd` with17named
physical components, four native involute gear solids, three separate native
360-degree shaft revolutions, six simplified catalogue bearing components and
four preliminary housing/carrier components. Native18 is the accepted geometry;
SHA256 a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae.
Actual runtime27.1.0devR20261110/Python3.13.18/Qt6.11.3. Preserve prior projects
and existing source changes; only new files and appended project records.

Native20 passes valid/closed shapes, Z82/212gear planes, 200mm centre distances,
5mm shaft-end gap, six bearing envelopes/seat alignment, stationary interference
and housing clearance. Distinguish exact cylindrical/cavity containment proofs
from actual BRep common checks. Nominal tip clearance5.5mm preserves the required
minimum5mm. Native21 passes12sequential fresh-process gear-contact cases: input
0/1.25/3.5/7/90/360degrees for each pair, with actual rigid-mount matrices and
exact signed expression ratios. These are sampled digital checks, not exhaustive
contact/load/physical qualification. Three independent analytic tests, scoped
Ruff and Python3.10grammar checks pass. Full regression suite is not rerun.

Initial attempts and failures are retained. Fix the gear-profile compound/face
type, installed Float property access and explicit native feature placement.
Replace full-wheel collision booleans after resource stops with actual BRep
clipping to the shared AABB, which contains every possible common point. A
reconstructed-sector diagnostic was unsuitable and is superseded. A1000mm
construction-guide radius removes measured angular fitting error from the
helical sweep; gear dimensions/profile shift/backlash stay as specified.

**PASS (review artifacts, separate from native UI):** produce and inspect front
X-Z, isometric cutaway and17-item exploded PNGs by depth-buffer rendering actual
CAD tessellation. Bundle the saved model, exact feature-source copies, opening
macro, parameters, lecturer assumptions and accepted check summaries in
`Two-stage-gearbox-REVIEW-DRAFT.zip`;18members pass CRC/byte/hash checks. Native
viewport screenshots are not claimed.

**BLOCKED (overall delivery):** first STEP export traverses generic Source links
and includes hidden definitions/meridians, duplicating95physical solids to190.
Native23 rejects it. Preserve it only as
`evidence/rejected-step-with-construction-definitions.step`; exclude it from
delivery. Correct the exporter to create a clean17-leaf temporary assembly. Its
actual execution/fresh STEP roundtrip are blocked by repeated unchanged30-second
normal-memory admission windows at2(native25/26/27); native24 also stops on
pressure2. No guard change or closure of the user's apps. Independent Terra
inventory finds no FreeCAD surface and also measures2. No GUI host is launched.
The standalone bundled-source edit/recompute proof and native UI review remain
PENDING/BLOCKED, not inferred from cached geometry or the sampled motion cases.
Native logs also retain scope/touched-property warnings for review during that
remaining edit/recompute acceptance. Initial seal diagnostics identify a pre-existing unlisted ASCII cache. Final
verification also exits1with a generic signature failure; its precise cause is
not established by that final output. Vendor files are not repaired.

Changed files: new domain/FreeCAD gearbox modules, native macro/runner, review
renderer/opener/delivery builder, analytic tests and project artifacts/records.
Evidence: project `CHECKS.json`, `DELIVERY_STATUS.txt`, `evidence/native20`,
`native21`, `native23`–`native27`, `final-state.json` and `delivery.json`.
Next eligible action: at actual normal1, run corrected export, fresh STEP
roundtrip, standalone feature edit/recompute and separate Terra viewport review;
then replace the draft delivery. No numbered prompt follows42. No publication,
upload, purchase, solver rating or physical manufacturing.

### Gearbox opening request — 2026-11-26

**BLOCKED (actual bounded startup admission):** user requests opening the saved
gearbox in FreeCAD. Root30-second admission samples all remain2; independent
Terra samples also remain2and fresh inventory has no FreeCAD surface. Existing
normal1model admission therefore starts no host. The5MBaccepted native model
remains intact. Prepare an open-only safe-profile path, without save/recompute/
render/export, using a fresh evidence directory and actual source-hash receipt
when it can run. Two-file Ruff/Python3.10grammar pass; actual GUI remains unrun.
Evidence: `projects/two-stage-gearbox/evidence/open-request-2026-11-26.json`.
No other app is closed, no resource guard is changed, no model/package mutation.
Next action is the open-only launcher at actual normal1; no numbered prompt
follows42. Prior STEP/edit/UI acceptance limitations remain.

### Gearbox incremental viewing, modern UI and animation — 2026-11-26

**PASS (actual cached-part/native UI session):** user requests part-by-part
opening after full-model pressure refusals. A separate bounded viewer extracts
17byte-identical cached BReps from the accepted FCStd; displays one at a time
without opening its parametric graph. Source SHA remains a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae.
The explicit incremental strategy uses pressure1/2, <=8MiB per part and768MiB
sampled GUI memory stop; heavy/full-graph normal1policies remain unchanged.
Native PID62730 opens Shaft1 (11917bytes); Terra independently verifies Shaft1,
Shaft2 and input helical gear plus part controls. Session records later include
all17part loads. Automatic sequence ends in17-component cached-mesh overview.
Retain initial ScreenCaptureKit stale-frame limitations: AX/API overview was
current while screenshots briefly showed an older part. No crash is inferred.

The prior host is subsequently absent, cause unassigned. The user's new-UI
instruction starts fresh registered PID66290 with the same safe isolated
profile and complete lightweight mechanism. Actual pressure is1through startup.
Native receipt reports modern header/navigator/inspector visible and17components;
Terra obtains a fresh screenshot of the whole gearbox in the modern workspace.
Native Qt/viewport renders are separately labelled. Add generic native Mesh
components/bounds to the navigator; retain the BRep optimal-bound path.10focused
workspace tests pass, including3mesh boundary tests. No source assembly save.

**PASS (animation):** user requests motion. Add modern inspector speed/Start/
Pause/Reset controls and integrate the header Animate/Pause action. Three shared
Coin rotations drive7parts at -37/156and-33/127;10bearing/housing components
stay fixed. Default12RPM is display speed, not the sketch's operating speed or
a rating. Four transient coloured dots show direction. No CAD placement or
source file changes.17exploded translation nodes are also transient.
Actual timer advances from14to77frames and input32.528to186.510degrees in the
recorded capture interval. Three actual Coin matrices preserve their shaft axes
and match analytic rotated test points; all17CAD placements and source hash
remain exact. Two native viewport frame hashes differ. Source/domain3tests and
workspace10tests pass; scoped Ruff/Python3.10grammar pass. Native snapshots
observe roughly551MB maximum physical footprint at pressure1. Terra verifies
advancing angles/markers, Pause state, Reset0andResume; leaves animation running.
Independent timed Pause-freeze observation was not run and is not claimed.

Evidence: `projects/two-stage-gearbox/evidence/gui-parts01/` and
`gui-modern01/new-ui.json`, `animation.json`, native render images and
`native-animation-observation.json`. Changed: part/overview launch macros,
`open_gearbox_parts.py`, `gearbox_motion.py`, narrow mesh/navigation and motion
dispatch additions in existing workspace modules, and `test_workspace_mesh.py`.
Preserve earlier uncommitted work, original model and draft ZIP. Full editable
graph GUI/edit verification and clean STEP export remain separate pending gates;
the cached view does not clear them. No numbered prompt follows42.

**PASS (user size question):** current actual tessellation envelope is
551.908x353.316x402.000mm including shaft ends (Z-56..346). Housing envelope is
551.908x353.316x290.000mm. Xwidth/Ydepth/Zheight; nominal manufacturing fits and
external undetailed covers are not added to these model measurements.

### Full-size printed gearbox kit — 2026-11-26

User explicitly selects full size with parts split for a 220 mm printer, then
printed bushings and connectors. Create an independent plastic hand-turn
derivative; preserve the accepted Steel 45 assembly and earlier review archive.

**PASS (individual print artifacts and native structure):** 110 distinct native
single-solid designs; 110 STL and 110 millimetre 3MF files, already bed oriented.
The BOM contains 590 assembly pieces and 18 fit coupons. The first batch has 36
pieces / 30 designs; the remaining 572 pieces are explicitly on HOLD. Split
156-tooth wheel into 39/39/39/39 teeth with helical seams; split 127 into
32/32/32/31. Add square hubs, butterfly keys, keyed shaft coupling, 6 flanged
plain bushings, modular housing, demountable carrier, pins/keepers and feet.
Maintain 200 mm axes and nominal 5 mm coaxial shaft-end gap. Preserve gear
pitch/addendum/root dimensions while thinning each gear by 0.10 mm normal tooth
thickness (0.20 mm pair normal backlash), a print-only assumption.

Every prototype passes actual native valid/closed/one-positive-solid checks.
Both exported formats pass exact-coordinate topology checks: one outward,
consistently oriented closed manifold component. A fresh independent Python
parse rechecks all 220 files and bed bounds with 88,326,144-byte max RSS.
Largest extent 190 mm; largest round part 188 mm; maximum height 206 mm. Each
fits 220 x 220 with an 8 mm brim per side and the assumed 250 mm height. Native
FCStd XML independently contains 590 PrintPart and ParametersJSON records.
Six native gear-contact samples (two stages at input 0/3.5/90 degrees) have
zero measured common volume. This is not continuous motion or loaded contact.

**Actual development failures fixed:** preserve initial mesh facet-limit
rejection; use 0.10 mm linear / 15 degree angular tessellation for subsequent
exports without increasing the 100,000-facet limit (earlier shaft exports are
finer). Preserve rejected interference receipts and superseded part caches.
Fix gear-lock/spacer conflicts with aligned clearance notches, recess the three
output inner retaining heads, orient retainer holes away from the rear arms,
relieve the carrier bridge around the cap, provide foot pin insertion channels,
and orient the rear-arm keepers to clear its stem. The heavy lease rejects an
early overlapping runner attempt before starting another native host.

**BLOCKED (complete native assembly interference):** the final geometry passes
40 of 992 conservative overlapping-bounds candidate pairs; 952 remain unrun.
`interference04-001` stops on runtime pressure 2; `interference05-001` and
`interference06-001` each admit no host during their actual 30-second flag-2
windows. Normal-1 admission, 1 GiB sampled memory, one-heavy-worker and 120 s
limits stay unchanged. Accepted print-job samples reach max RSS 892,878,848
and footprint 691,291,312 bytes; accepted owned processes/groups are absent.
Do not infer a whole-kit pass from individual solids, the earlier superseded
geometry, six gear samples or rendering. Portable selected-part regeneration in
a fresh GUI remains PENDING; manufacturing/fit/wear/strength are NOT RUN.

**PASS (supplier preparation, explicitly preliminary):** create a separate
36-piece FIRST-FIT-BATCH ZIP (30 STL + 30 alternative 3MF meshes), quantities,
fit checks and an 11-page print/assembly guide. Create the 477-member full
PRELIMINARY kit with native assembly, source, BReps, all meshes, joint register,
BOM, checks and hashes. Both ZIP CRCs pass; every full-kit member and every
fit-batch manifest hash is independently checked. Latest guide renders for all
11 pages are visually inspected, every part ID is present, and the incomplete
scan is prominent on the cover/page 5. 16 focused unit tests, scoped Ruff and
Python 3.10 grammar checks PASS. No slicer/G-code, printer trial, upload, order,
purchase, powered operation or physical manufacturing is performed.

Changed: new domain/FreeCAD print modules, native macro, build/finalize scripts,
print-layout tests, optional text parameters in the existing gearbox renderer,
and `projects/two-stage-gearbox/print-kit-v1/` plus two delivery ZIPs. Evidence:
`print-kit-v1/evidence/delivery.json`, `final-audit.json`,
`independent-mesh-check.json`, `pdf-qa.json`, `assembly04`, `contact01`, and
`interference04`–`interference06`; `VALIDATION.json` preserves exact limits.
Original FCStd SHA remains a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae.

Next eligible action: at actual normal 1, resume
`scripts/build_gearbox_print_kit.py checkall interference07 --ids 40`; resolve
any remaining actual clashes, then regenerate the guide/CSV/package without
preliminary status only after complete checks. Physical fit batch acceptance
still precedes the remaining production. No numbered prompt follows 42.

### Gearbox continuation — 2026-11-26

**PASS (resolved print-kit collision blocker):** resume at actual normal memory
pressure 1. `interference07` reaches the remaining carrier hardware and reports
two genuine 0.48 mm3 keeper-tab/stem overlaps; `interference08` checks the rest
of the unchanged assembly. Move the two rear carrier fastening axes from X
+/-25 to +/-26 mm, rebuild the arm and two affected rear tiles, and regenerate
the native assembly/bounds (`build09`, `assembly05`). Preserve the previous
files in `print-kit-v1/evidence/superseded-fit05/` and the delivered draft ZIPs.

`interference09` reruns the complete revised assembly: all 992 candidate pairs
PASS, maximum measured common volume 0 mm3. Each native report binds its exact
layout and BRep input hashes, which packaging verifies. The broad phase accounts
for all 173,755 possible part pairs; it also considers thin broad overlaps by
volume bound rather than relying only on overlap thickness. The maximum AABB
volume upper bound of any skipped pair is 0.000941665 mm3, below the 0.001 mm3
collision tolerance. This strengthens the screening proof without adding
candidates or repeating the accepted native cases. Evidence: `candidates03`,
`checks/broad-phase-proof.json`, all 25 `interference09-*` cases/monitors.

**PASS (actual native alignment/editing):** `alignment01` inspects cylindrical
surface axes/radii in the saved print assembly for shafts, gear bores, six
bushings and bearing seats; verifies all six support centres, 200 mm gear axis
distances, nominal 5 mm shaft-end gap and 0.5 mm carrier/output-hub axial gap.
`portable01` opens the 590-part native print assembly using the separately named
bundled source, changes a bushing bore 30.6->30.8 mm, preserves its mounted pose,
and exercises actual native undo/redo. Invalid oversized bore input is rejected
without changing the part; the saved model is untouched. The GUI selection
macro uses this same transactional regeneration function. Its GUI execution is
NOT RUN and remains labelled; the actual console proof is not called a GUI pass.

**PASS (completed engineering STEP/source gates):** `native28` exports clean
17-leaf STEP; `native35` freshly imports its exact file hash as 95 valid closed
physical solids, matching native count. Maximum bounds difference is
8.2935e-11 mm. Preserve `native29`/`native32` failures at the earlier ad hoc
1e-8 relative volume threshold: measured difference 0.917256 mm3 over
18,794,959.43 mm3 is 4.88033e-8 relative. Use the established `exporting._step`
criteria (1e-7 relative / 0.001 mm3 absolute) and tighten bounds from 0.01 to
0.0001 mm; report actual measurements/tolerances. `native31` retains a runtime
pressure-2 stop, not a pass. `native30` exposes cached repository imports in the
standalone-source probe; isolate only the fresh console process's CAD namespace
and repository search path. `native34` then proves delivered source provenance,
actual spur-width 55->56->55 recompute and input-angle expressions, with the
engineering FCStd hash unchanged. Full parametric-graph GUI editing remains
NOT RUN. Prior cached native preview/animation observations stay distinct.

**PASS (updated deliveries):** rebuild full print ZIP with 530 members, including
native/source, 220 checked alternative mesh files, CSVs, geometry checks and
11-page illustrated guide. Exclude historical FCBak files from supplier output;
preserve them locally. The first-fit ZIP has 65 members, 30 designs / 36 pieces;
remaining 572 pieces now wait only for physical fit approval. Build separate
19-member ENGINEERING-REVIEW ZIP with accepted STEP, native model, bundled source,
three views and lecturer assumptions. ZIP CRCs/member hashes and clean delivery
copies are verified. All 11 latest PDF pages are visually inspected; every part
ID is present. 16 focused unit tests, scoped Ruff and Python 3.10 grammar pass.

Changed: print domain/carrier geometry, common regeneration function, native
macros/build/packaging checks, engineering delivery builder and current project
README/status/checks. Evidence: print `VALIDATION.json`, `evidence/delivery.json`,
`pdf-qa.json`, `independent-mesh-check.json`, `finder-delivery.json`; engineering
`evidence/native28`–`native35`, `CHECKS.json`, delivery receipt. The original
Steel 45 FCStd remains a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae.
No resource guard is relaxed, no other app is closed and no design is uploaded
or physically manufactured.

**PASS (user filesystem preference/native Finder observation):** the user asks
for clickable output files to open in the filesystem. Put current files in
`projects/two-stage-gearbox/DELIVERY-PRINT-KIT/`, use a local folder link and have
Terra open/verify that directory in Finder. Terra's native AX observation reports
all eight expected entries and leaves the folder visible; no ZIP is extracted,
no print is launched and FreeCAD is untouched. This does not change the chat
application's global link handling or macOS file associations.

Next eligible action: inspect physical samples from the 36-piece fit batch when
the user arranges printing; no purchase/upload/printing is implied. No numbered
prompt follows 42. Digital delivery is complete; physical fit, strength, wear,
retention and continuous motion remain untested.

### Production STL files only — 2026-11-26

**PASS:** user requests only files needed to print the complete reductor. Create
`projects/two-stage-gearbox/PRINT-ONLY-REDUCTOR/` containing 590 STL files, one
per physical assembly piece, covering the 92 production designs and all required
repeated pins/keepers. The instruction is one print of each file, full-size mm.
Exclude the 18 optional TEST coupon designs, alternate 3MF copies, CAD, PDFs,
CSVs and other non-print files from this folder and its matching STL-only ZIP.
All file bytes match the previously validated prototype meshes; the required
counts equal the complete assembly layout's quantities. Every folder-copy hash,
ZIP CRC/member hash and 590-file inventory pass. Evidence and per-file mapping
remain outside the print folder in `print-kit-v1/evidence/production-only.json`.

Terra opens this exact folder in Finder, reports 590 items and visible STL
filenames, and leaves it frontmost. No STL is launched, no print is started and
FreeCAD is untouched. Earlier delivery files and the user's extracted fit-batch
folder are preserved; its 64 declared files also match the updated fit archive.
No CAD geometry changes or repeated geometry tests are needed for these byte
copies. Physical fit remains untested; no numbered prompt follows 42.

### Correct the gearbox prototype part count — 2026-11-26

User questions the brackets and states the overall model should have around
20 parts. Explain that 32 L brackets were an added connector system for the
tiled housing, acknowledge overcomplication, and explicitly withdraw the
590-file print instruction for the current goal. Preserve all earlier geometry
and files; mark the production-only receipt superseded and place a status note
beside the old folder.

**PENDING (new geometry, required constraint clarification):** ask which setup
to use: full-size enclosed with a roughly 400 mm printer, half-size enclosed
on the 220 mm printer, or full-size open frame on the 220 mm printer. The user's
prior full-size/220 mm choices remain in force until they choose; do not silently
scale the model or remove its enclosure. Independent envelope-only planning
allocates 20 closed-housing pieces as four gears with integral hubs, three
shafts, six bushes, one internal carrier and six housing/cover halves. This is
not native geometry/fit acceptance. Evidence: `evidence/20-part-redesign/concept.json`.
New solids, integral connections, retention and interference checks remain
unrun. No purchase/upload/printing or numbered playbook advance is implied.

### Half-size gearbox: twenty physical parts and all STEP files — 2026-11-28

**PASS (authorized redesign and digital delivery):** user explicitly selects
“Half size (~28 cm), enclosed housing, 220 mm printer,” replacing the former
full-size print choice, then requests “continue and give me all step files.”
Build `projects/two-stage-gearbox/print-kit-v2-20parts/` with exactly 20 physical
pieces: 3 shafts, 4 whole involute gears with integral hubs, 6 plain flanged
bushes, 1 internal carrier and 6 housing/front/top halves. Integral collars,
D flats, tongues, dovetails and catches remove the added loose bracket/pin system.
No additional stand or handwheel is included. Overall envelope is approximately
275.954 x 180.658 x 201 mm. Original Steel 45 engineering master and all earlier
print history are preserved; engineering FCStd SHA remains
`a699be1aa6283b82f79bd9da6cf3555562e14da6e2aeafaeee6a50181bd138ae`.

**PASS (native geometry, not physical acceptance):** all 20 parts are valid,
closed, positive-volume single solids. All 20 STL files pass independent mesh
closure/manifold/outward-orientation/component checks and fit 220 x 220 x 250 mm
with 8 mm brim allowance each side. Largest bed span is 180.658 mm; largest
height 177.158 mm. 190 initial-position part pairs are covered: 126 conservative
native-box exclusions and 64 native candidates, checked in 34 small serialized
children. Maximum actual common volume is zero; excluded volume bound is zero.
The earlier monolithic validate01/02 attempts are BLOCKED by warning pressure
and retained. No memory guard is relaxed and no unrelated app is closed.

**PASS (native alignment/motion and source edit):** fresh saved-model import
measures both gear centre distances at 100 mm, six coaxial journal/bush pairs,
all specified housing/carrier seats and the 2.5 mm scaled shaft-end gap. Native
expressions give theta2=-theta1*37/156 and theta3=-theta2*33/127, with all seven
rotors linked to their corresponding shaft driver. Both gear pairs have zero
common volume at input-angle samples 0, 3.5 and 90 degrees. A fresh isolated
console loads the delivered Python sources, edits an actual bush bore, recomputes
and verifies undo/redo and motion. Original saved model hash remains unchanged.
Fresh GUI editing and a continuous physical motion test are unrun.

**PASS (20 individual STEP files and separate assembly):** `STEP-PARTS/` contains
exactly 20 STEP files, one per physical piece in assembly coordinates and mm;
`model/Half-size-20-part-gearbox.step` has 20 physical closed solids, without
hidden dependency duplication. All files reopen valid/closed with bounds within
0.0001 mm. Nineteen meet the existing general-exporter volume tolerance. G1 has
a measured 0.205953 mm3 / 5.38770e-6 relative volume discrepancy after STEP surface
conversion. Retain the failed stricter tests and qualify this print prototype
separately: relative volume <=1e-5 plus 10,758 bidirectional face-boundary samples
within 0.0001 mm (observed max 2.47009e-11 mm). This is sampled geometry evidence,
not a full Hausdorff proof. Do not modify the general exporter. Combined STEP
bounds error is 4.17515e-11 mm; volume differs 1.69962e-8 relative to accepted
individual STEP volumes. Historical exportcheck01 failure remains visible.

**PASS (files, review and Finder):** `PRINT-20-PARTS/` has exactly 20 STL files;
STEP/STL ZIPs each contain exactly 20 matching files, verified CRCs and SHA-256.
Instructions/assumptions/sources/checks stay outside both part folders. Three
actual-mesh review images (front, isometric cutaway, numbered exploded view) are
rendered and visually inspected. Terra opens STEP-PARTS in Finder, observes all
20 numbered STEP filenames and “20 items,” and leaves it frontmost. No STEP is
opened, no association changed, and no print/upload/purchase is initiated.

Changed: new `domain/gearbox_twenty.py`, FreeCAD adapter, bounded build/packaging/
rendering scripts, native macro, focused tests, project README and v2 delivery.
Checks: 7 gearbox/domain unit tests and scoped Ruff pass. Native host is the
installed FreeCAD weekly 27.1.0devR20261110, using its bundled PartDesign fcgear.
Primary API reference consulted: https://freecad.github.io/API/db/d71/classPart_1_1TopoShapePy.html.
Evidence: v2 `VALIDATION.json`, `checks/`, `evidence/fit01*`, `assembly02`,
`alignment01`, `portable01`, `contact01`, `step03*`, `exportcheck02`, delivery and
Finder receipts. Physical snap force, tolerances, stiffness, wear and load/speed
ratings remain untested. Next eligible playbook prompt: none after 42; the next
prototype check is an actual printer fit trial when the user arranges it.
