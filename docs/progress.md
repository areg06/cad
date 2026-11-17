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
