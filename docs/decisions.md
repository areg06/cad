# AeroWorkbench decision log

Record the date, source, rationale and consequences of material decisions here.
Preserve previous decisions; supersede them explicitly when the user changes
direction. Unresolved inputs remain unresolved until evidence or the user
provides them.

## 2026-11-14 - Prompt 00: working agreement

Status: accepted by the user's instruction to begin prompt 00.

- Use AeroWorkbench as the working name.
- Start with a custom FreeCAD workbench and independent domain/command layer,
  an embedded Codex assistant and a real terminal. This records the playbook's
  initial direction; implementation and detailed architecture are later tasks.
- Work one authorized numbered task at a time and maintain evidence in
  `docs/progress.md`. No later build prompt is included in prompt 00.
- Use the rules in `AGENTS.md` for preservation, API verification, units and
  geometry validation, GUI-thread mutations, resource use and credentials.
- Default to one heavy worker at a time for the reported M2/8 GB target.
- Require a user instruction before publishing, purchasing services, uploading
  designs or launching physical manufacturing.

Source: supplied playbook, prompt 00 (page 5), and the user's confirmation to
start that prompt. Local source:
`/Users/aregkhachatryan/Downloads/aviation_cad_codex_prompt_playbook.pdf`.

Reason: establish continuity and verifiable completion before building code.

Consequence: prompt 00 creates only project rules and records. Git initialization,
the Python skeleton, detailed scope and architecture belong to prompt 01.

## Known inputs and unresolved items

| Item | State | Resolution point |
| --- | --- | --- |
| Target hardware | Reported Apple M2, 8 GB unified memory; not audited | Prompt 02 |
| User experience | Experienced programmer, as stated in the playbook | Project input |
| Installed FreeCAD, Python, Qt and Codex versions | Not inspected or selected | Prompt 02 |
| Printer dimensions and material | Unresolved | Relevant print-preparation task |
| Engine family and intended use | Unresolved | Engine requirements gate, prompt 38 |
| Detailed architecture and package/runtime compatibility | Deferred | Prompts 01-02 |

No live CAD, Codex, solver, rendering or manufacturing capability has been
established by this documentation task.

## 2026-11-14 - Sequential continuation and prompt 01

The user's instruction "do one after another without asking" supersedes the
original per-prompt confirmation requirement. Advance after evidence supports
each gate, preserving the restrictions on publication, purchases, design uploads
and physical manufacturing. A genuine missing prerequisite blocks its dependent
work, not unrelated diagnosis.

Prompt 01 uses the boundaries and provisional Python floor in
[ADR 0001](adr/0001-host-boundaries.md). The first release scope is recorded in
[product scope](product-scope.md). Runtime compatibility remains for prompt 02.

## 2026-11-14 - Prompt 02 runtime selection

Use the official stable FreeCAD 1.1.4 arm64 app, installed in the user's
Applications folder. The installed host supplies Python 3.11.14 and Qt/PySide6
6.8.3. Reuse the existing native Codex CLI 0.169.0 with its configured model and
existing login; a real turn completed. Keep development Python 3.13 separate from
FreeCAD's native modules. The core import check passed on both interpreters.

These observations supersede the unresolved runtime/hardware entries above; see
[environment](environment.md) and [dependency register](dependencies.md) for
evidence and sources. Printer/material, engine family and source licensing are
still unresolved. GUI observation remains unavailable because Computer Use access
to FreeCAD was not approved; console passes do not satisfy later GUI gates.

## 2026-11-14 - Prompt 03 domain contracts

Adopt schema version 1, explicit mm/deg public declarations, UUID identities,
separate immutable geometry/view records, and aircraft FRD to CAD FLU rotation
`diag(1,-1,-1)`. Component placement uses active Rz(yaw) Ry(pitch) Rx(roll).
[Units and frames](units-and-frames.md) specifies signs, ranges and tolerances.
Solver transforms remain adapter-specific future requirements; no solver or
physics result is implemented. Revision allocation and undo policy are prompt 06.

## 2026-11-14 - Prompt 04 developer workbench and GUI gate

The developer install probes the selected FreeCAD runtime for its real app-data
directory and owns only a symlink to this checkout. Removal/reinstallation was
verified; it does not replace unrelated workbenches. Host imports remain lazy,
GUI work stays within the FreeCAD adapter, and the project dock uses a single
main-window-owned instance with no timers or application-created signal hooks.

The shell is implemented and installed, but console checks do not satisfy GUI
acceptance. Computer Use did not approve FreeCAD access. Preserve prompt 04 as
BLOCKED until the [manual/live GUI checks](acceptance/prompt04-workbench.md) are
observed. Do not advance to prompt 05 or invent an observation.

## 2026-11-14 - Native accessibility failure and isolated host candidate

The permission blocker resolved, but the stable GUI encountered a native Qt
accessibility crash after successful sample/selection checks. Investigate under
utilities 44/45 on `fix/freecad-macos-accessibility`, preserving the original
1.1.4 app. Evaluate official weekly-2026.11.11 in project tmp with unchanged
geometry/test criteria. Adopt only after actual host/core and GUI checks pass.
[Evaluation and rollback](acceptance/freecad-runtime-upgrade.md) records the
matching upstream reports and remaining checks. The GUI gate is still open.

## 2026-11-14 - Prompt 04 gate complete; developer runtime superseded

Adopt official weekly-2026.11.11 (27.1.0dev / Python 3.13.18 / Qt 6.11.3 arm64)
for subsequent development after the compatibility and actual GUI sequence
passed. This supersedes stable 1.1.4 as the active developer host, not as a
production release decision. Preserve 1.1.4 at its original path for rollback.
The tested candidate now resides in `~/Applications/FreeCAD-weekly-2026.11.11.app`.
Separate v27-1 settings were copied by FreeCAD's own migration dialog; v1-1 and
the stable developer symlink remain intact. Geometry/project schemas and numeric
tolerances did not change. Full third-party distribution notices remain prompt 41.

The earlier observer-free panel decision is superseded by a live GUI defect:
document closure left stale status. Use one document observer while active and
one coalesced, single-shot Qt timer owned by the dock to refresh after document
events settle. Stop pending refreshes and remove the observer on deactivation;
never reopen a user-hidden panel during refresh. No recurring polling is needed.
Ten activation cycles and close-all regression passed after this change.

## 2026-11-14 - Prompt 05 inspection boundary

Use typed requests/results and a host-free dispatcher/port with the FreeCAD
adapter executing synchronously on the host main thread. Reject worker calls;
future transports must schedule through the adapter. The GUI selection command
uses this dispatcher. Public revisions are stored UUIDs plus human-readable
numbers; reads may require an exact UUID. Do not derive IDs from host object names
or mutate unmanaged objects during inspection. Inventory unsupported objects
explicitly and reject invalid/duplicate stored identities.

Report CAD-frame mm bounds/dimensions and mm^3 volume only for valid closed-solid
topology. Surface intent is explicit, kernel validity and acceptance are separate,
and no mass is assumed. Minimal command/duration/status logging excludes request
and result contents. The [inspection contract](inspection-commands.md) and live
evidence distinguish console-injected selection from actual native GUI selection
and prove that reads preserve clean and dirty document state.

## 2026-11-14 - Prompt 06 transactions and revision policy

Use one typed edit batch per native FreeCAD transaction, main-thread execution
and one process-wide nonblocking mutation lock. UI sample creation/managed
undo/redo and future transport calls share service composition. Require enabled
undo, a recomputed document and no external application/document transaction.
Reads reject an active transaction. Bound edit batches to 100 actions.

Use restored snapshot revision UUIDs through native undo/redo, with a fresh UUID
for each new edit/branch. Human revision numbers may repeat across branches;
stale comparisons must use UUIDs. Project-record assignment is transactional;
on-disk saving remains prompt 10. Simple box parameters are independent typed
inputs and native Part::Box dimensions; no wing schema change is needed yet.

Native abort leaves touched flags, so restore those flags and the captured GUI
Modified state after native rollback. Separate console and GUI API acceptance
checks compare full payloads and states. Native new changes clear redo before
commit and abort does not restore it. Reject edits with pending redo unless
discard_redo=True explicitly permits branch-history loss, even on a failed branch
attempt. This makes the observed host behavior part of the command contract,
rather than silently losing redo. See [transaction policy/evidence](transactional-editing.md).

## 2026-11-14 - Prompt 07 profiles and section representation

Keep normalized airfoil contours/provenance independent of chord and wing
placement. Use cosine samples and explicit polygon edges, default 41 samples per
surface (80 sharp-profile edges). Avoid implicit spline fitting or smoothing of
imported geometry. Support one strict documented AWB-AIRFOIL 1 format first;
reject other formats rather than guessing. Retain exact provided text/hash and
original coordinates, reporting only duplicate/order normalization.

Default NACA trailing edge is the sharp zero-sum coefficient variant -.1036;
offer the original -.1015 finite-gap convention separately. Neither establishes
a manufacturing edge minimum. Require CCW, nonintersecting contours with positive
piecewise-linear thickness and explicit nominal chord references. Source and
sampling/host tolerances are in [airfoil contracts](airfoils.md).

Map profile aft/up coordinates to CAD (-X,+Z) at chord scale, with span placement
left to prompt 08. Live wires, exact import-area/loft answers and reproducible
BREP pass without creating a document. The preview uses existing host matplotlib
only; it is not a new core dependency or an aerodynamic simulation.

## 2026-11-14 - Prompt 08 wing representation

Use one stable native Wing parent, root/mid/tip polygon stations per semispan,
ruled solid half-lofts and a center fuse. Keep deterministic station definitions,
no fillets or hidden smoothing. Sweep references the untwisted leading edge;
twist uses aircraft +Y at quarter chord, positive dihedral tips up. Apply the
component transform then aircraft-to-CAD rotation. See [wing contract](wing.md).

Typed CreateWing/EditWing updates native properties and the component snapshot in
one transaction. Preserve parent UUID/name. Stateless proxy persistence passes
save/reopen/rebuild; manual property/revision synchronization remains prompt 09.
The sample recipe fixes component ID but new generations get fresh project and
revision UUIDs and timestamps.

A real impossible loft exposed Invalid surviving abort. Recompute restored valid
parameters when necessary, verify recovery, then restore flags. Reject initially
invalid documents before mutation. Read validation reports host invalid/pending
state alongside kernel validity. Preserve original failure and recovery evidence.

## 2026-11-14 - Prompt 09 manual editor and current visual blocker

Use explicit grouped Apply through the shared typed command service; no
per-keystroke geometry work. Bind each loaded form to the actual native document
session, project/wing/revision UUIDs and live selection. Require reload after
context changes, including reopening the same file. Present stored parameters
separately from measured CAD dimensions. Preserve float round-trip precision.
Offer only supported NACA 0012, and the existing explicit discard-redo policy
as an unchecked branch checkbox enabled when redo exists.

Make ordinary native wing parameter editors read-only on creation/restoration
to keep supported manual changes on the command/revision path. This is an editor
policy, not a sandbox against Python API changes. Load rejects component/native
parameter disagreement. Keep camera pose/projection and selection; allow native
automatic clipping planes to adjust. A diagnostic test caught an overly broad
whole-camera comparison; the corrected comparison excludes only near/far planes.

Native console and GUI API session checks pass. Actual panel control/layout
observation is pending because Computer Use returns cgWindowNotFound and the
macOS session explicitly reports a locked screen. Do not call this a permission
failure or change security settings. Keep prompt 09 BLOCKED until the desktop is
unlocked and the documented native checklist passes. Prompt 10 remains pending.
See [manual editor evidence and checklist](manual-wing-editing.md).

## 2026-11-14 - Terra for Computer Use

The user requested Terra for Computer Use. Route native UI actions and visual
acceptance checks to a Terra agent; keep implementation in the primary agent.
This model routing does not change acceptance requirements or authorize extra
external actions. The desktop is now unlocked; prompt 09 visual verification
has resumed on Terra.

## 2026-11-14 - Prompt 09 Qt accessibility crash after partial native pass

The unlocked desktop removed the initial blocker. Terra observed the parameter
panel and successful validation/grouped Apply, but native processes later
terminated with signal 11. Delayed crash reports resolve the fault to Qt Cocoa
accessibilitySelectedChildren during AX hierarchy queries. Retain partial passes
and sanitized failures separately; do not infer a CAD undo defect or claim an
undo control pass from the existing API result.

Official [QTBUG-149612](https://qt-project.atlassian.net/browse/QTBUG-149612)
describes the same accessibility path and lists fixes in 6.8.10, 6.12.1 and
6.13.0 FF. A related
[Computer Use report](https://github.com/openai/codex/issues/41374) identifies
the signature in other Qt applications. These support investigation, not proof
of an identical local ownership history. A reversible Model-dock closure attempt
did not complete reliably. Evaluate an official alternative host asset before
concluding that no available supported runtime can complete the visual gate.
Preserve current/stable installations. Do not replace Qt within a signed bundle,
change system accessibility permissions or publish diagnostics as a workaround.

The alternate current macOS11-arm64 build was ruled out as a distinct Qt
candidate by the official release sources, before installation: both ARM matrix
entries use the same locked pixi environment, with Qt/PySide 6.11.3. Deployment
target controls FreeCAD/QuickLook packaging. The partially downloaded image was
not run and no claim is made about its observed runtime. Preserve the existing
hosts and block dependent prompt 10 until native prompt 09 acceptance can finish
on a viable environment. A Qt release schedule is not an available fixed
FreeCAD package. See the sanitized runtime-investigation evidence for sources.

## 2026-11-14 - Test the supported startup dock-creation controls

The current release's MainWindow.cpp provides Enabled preferences that prevent
ComboView/TreeView/PropertyView creation. Test those before the first Computer
Use accessibility read, rather than closing already-exposed item-view widgets.
This is a new bounded native test configuration, not a Qt patch or a claim that
the default layout is fixed. Use viewport selection and the actual parameter
form. Back up the selected host's original user.cfg and restore its exact bytes
after the GUI exits. A successful bounded run must state this configuration and
retain the earlier default-layout failures.

The bounded startup-profile run completed actual grouped Apply, one-step Undo,
Redo, selection/document guards and edit/undo after opening a copied existing
wing. Restore original configuration bytes/mode after quitting; both native
fixture files remain unchanged. Accept prompt 09's functional gate on this
supported configuration and keep the default-layout Qt accessibility failure
as an explicit host limitation. This does not assert that Qt was fixed or that
the existing default layout is safe for Computer Use. Future native Computer
Use checks use the temporary profile helper and Terra, with restoration after
each session. See [profile procedure](acceptance/computer-use-profile.md).

## 2026-11-15 - Durable pair authority, atomicity and references

Keep native ProjectJSON/parameters/geometry authoritative and mutually checked;
the schema-1 manifest is a derived saved snapshot linked by a relative native
ManifestFile basename and SHA256. Reject mismatches, unknown future schemas and
missing required metadata, preserving previously open documents. Save As creates
a new pair; explicit repair_manifest is available for a missing/stale manifest
of the same project. Do not silently repair, read unknown future data or replace
another project's manifest. Legacy native-only files remain readable for
compatibility and are upgraded by explicit Save; strict Open requires a pair.

Save native first, then atomically write/fsync/replace the sidecar and preserve
the previous valid manifest bytes in .bak. This is not cross-file atomicity or
a complete project backup. Failures between files are detected as mismatches;
power-loss/disk-full behavior has not been physically tested. Cache successful
pair verification per open native session so expected unsaved edits can proceed;
reopen/Save rechecks, without adding a file watcher in this task.

Represent dependent wing points by source UUID, explicit side/station and chord
fraction, with actual native source/project links and source-revision provenance.
Do not persist face indices as durable references. Unknown/ambiguous references
produce unresolved_reference. This supports declared chord datums, not arbitrary
topological naming. Datums have reference IDs and are validated separately from
closed-solid IDs/volume. Manifest and native point definitions must agree.

Distinct-process reopen/recompute/edit, whole-folder move, negative schema/data,
last-good sidecar handling and actual GUI Save/Open controls pass. Accept prompt
10, retaining the documented native UI-profile restriction. See
[persistence contracts and evidence](persistence.md).

## 2026-11-15 - Recovery copies and measured process resources

Use native saveCopy to create versioned owned recovery generations, not to save
over the active file. Publish a pointer only after the native copy and strict
measured/hash-linked record are complete. Keep three complete owned generations
per project with current/previous protection; preserve unknown files and
interrupted unpublished generations. Recover into a separate unsaved document,
verify parameters/geometry/references, clear its saved-path link and require
Save As outside the checkpoint generation. Do not claim cross-file atomicity
or physical crash/disk-full proof. Child-process pre-replace exit and matching
backup restoration are simulated file-level evidence.

Recovery autosave and diagnostic reports are opt-in. Keep one parent-owned timer
and one structured bounded log handler, reuse them across workbench activation,
stop/close on deactivation, and release obsolete revision cache payloads. Store
only immutable bounded STL bytes, never native meshes or host documents. Load
MeshPart only when explicitly requested. Register only our known lightweight
persisted proxy modules at FreeCAD initialization to support secure restoration;
no arbitrary module/security bypass is introduced.

Measure the current PID through the installed Apple SDK's RUSAGE_INFO_V0 ABI:
RSS and physical footprint are distinct kernel process metrics, not system
pressure. Darwin ru_maxrss records lifetime high-water resident bytes, not a job
peak. Report wall-clock rebuilds and real exported file lengths. The default
256 MiB job estimate / 1.5 GiB process budget and one-heavy-job admission are
soft process-local checks, not OS allocation limits or a cross-process cap.
Ordinary native CAD edits retain the common serialized transaction lock.

The bounded wing benchmark (24 edits, eight reopens) and fresh-process recovery
pass, with measured distributions and retained native Undo separated from cache
bytes. No concrete application reference leak was found in that finite fixture;
this is not proof for arbitrary assemblies. Actual Terra controls confirm timed
autosave, checkpoint, recovery, Save As and one timer after three workbench
cycles. Original UI preferences were restored exactly. Proceed to prompt 12.
See [recovery contracts, limits and measurements](recovery-diagnostics.md).

## 2026-11-15 - Native recipe graphs, schema 2 and curved measurements

Implement a bounded catalog with real native sketches, constraints, expression
dependencies, extrusions, revolution, cut, ruled lofts and a restricted corner
fillet. Keep recipe parameter/command contracts host-free. A lightweight managed
result preserves its stable ID and references the native graph; updating a
dimension changes existing dependencies in one transaction. Retain host tools
without recreating their full UI. Source properties remain managed; arbitrary
feature graph rewiring is not silently imported as a recipe.

Introduce project schema 2 for explicit recipe component variants. Continue to
read and preserve schema-1 wing projects, upgrading only when a recipe is added.
Reject future versions and recipe data mislabeled schema 1. Keep independently
versioned manifest/recovery wrappers unchanged. Original delivered wing files
remain untouched.

Use outer-minus-inner solid ruled lofts for hollow circular-station fuselages,
with declared radial offset rather than a claimed uniform normal wall. Measure
normal thickness independently on the supported tapered fixture. Restrict
station count/topology and slopes; do not silently substitute a solid if the
inner cut fails. Native failure injection rejects and restores parameters, BREP
geometry and history, but FreeCAD regenerates its internal topology-map bytes.
Do not infer durable arbitrary face attachments from that rollback.

Actual GUI rendering exposed two failures absent in console: a missing result
view provider and triangulation-dependent curved bounds. Add the standard
FeaturePython view provider, restore visibility, and use the source-verified
optimalBoundingBox(False, False) for inspection/recipe validation. Console and
GUI saved dimensions now agree within declared kernel tolerances. Native GUI
create/reopen/edit/save/Undo renders pass after fixes. Use normal main-window
closure in the GUI test harness; direct QApplication.quit caused a shutdown
mutex abort after one earlier render run, and is not counted as a clean pass.

Accept prompt 12's stated geometry/editability gate from distinct native
processes plus live GUI-API edits/rendering. Keep Computer Use manual dialog
checks separately BLOCKED by the observed locked macOS session; they are not
claimed passed and do not replace the gate evidence. The initial blank viewport
is retained and superseded by the rendered fix. The generated-only UI process
was terminated after controls became inaccessible; exact original preferences
were restored. No personal document was open in that test. Continue to 13;
resume Terra manual checks when the session unlocks.
See [recipes, measurements and limits](mechanical-recipes.md).

## 2026-11-15 - External MCP SDK and bounded native queue

Select official MCP Python SDK 2.3.0, verified as current stable before runtime
selection. Use external developer Python 3.13.0 in a pinned .venv-mcp environment
(50 MiB observed), with no SDK in embedded FreeCAD. v2 API/annotations/structured
results were checked against official docs and installed signatures. Keep core
and host code free of SDK dependencies. Confirm current Codex stdio TOML and CLI
syntax, delivering a merge example and verifying per-process configuration
without changing existing user configuration or credentials.

Use an explicitly enabled private Unix socket, short random owner-only directory,
owner-only discovery/socket files and no TCP listener. Bound private JSON frames,
depth, clients, queue and recent IDs; validate finite values and exact envelopes.
One owned Qt timer executes every CAD read/write through the common dispatcher
on the GUI thread. Bind operations to a live document-session UUID as well as
the restored-snapshot geometry revision. Expose eight declared tools, explicit
mm/deg and narrow numeric wing parameters; no arbitrary code/path interface.

Cancel expired/disconnected pending requests before start. A running native
operation cannot safely be preempted; report unknown outcome on such a timeout
and require state refresh, with no automatic mutation retry. Treat Python
deadlines as admission/scheduling behavior, not a precise kernel execution cap.
Stop removes only owned endpoints and releases timers, socket workers and the
single native document reference. All CAD remains serialized.

Digital STEP/STL exports use a trusted owned destination, bounded post-write file
size, measured bytes/hash and explicit unit provenance. STEP reimport checks
native dimensions/volume. STL coordinates are mm but its format is unitless.
Successful exports remain local; manufacturing_validated stays false.

Actual external stdio SDK calls against GUI host PID 7862 pass all eight tools,
native mutation/Undo and structured rejection, deadline/disconnect/closed-doc
checks. Test GUI stalls are simulated but the socket/client/queue/CAD are real.
One timer and zero worker/client/document references after shutdown are observed;
host exits 0. Protocol-only socket/SDK tests remain labelled separately. Accept 13
and proceed to actual Codex integration 14. See [MCP contracts/evidence](mcp-service.md).

## 2026-11-15 - Unlocked recipe control follow-up

The user unlocked macOS. Terra's actual plate and hollow-fuselage recipe dialogs,
edits, reopened values and Save As now pass; plate Undo/Redo also observed. Root
verified hashes and revision 2 in both generated pairs, host exit and exact original
preference restoration. Close the extra prompt12 manual gap; retain the earlier
blocked/blank observation as superseded history. See
[unlocked native controls](evidence/prompt12-unlocked-gui.json).

## 2026-11-15 - Scoped direct Codex CLI proof

Use installed Codex 0.169.0's official exec --ignore-user-config plus ephemeral
mode and per-process overrides. An empty mcp_servers override merges inherited
entries and does not isolate the server list. Skip personal configuration for
this generated-fixture turn while preserving the existing authentication store;
do not change HOME/CODEX_HOME, persistent config/trust/rules or login state.
Disable app/plugin/shell/memory sources for the one-off test and work in a new
empty temporary directory. Retain only allowed CAD tool events/native results
and bounded sanitized errors, not raw CLI streams or auth material.

The tool guide requires explicit mm/deg, live session/revision guards, stable and
semantic references, real measurements after edits/Undo and no blind retry of
unknown timeout outcomes. CLI text alone is never CAD evidence. Use current
official flag documentation and installed help before selecting these options.

After one no-tool local timeout during the unavailable desktop period, the
unlocked startup/auth probe passed and the full real turn passed: 14 native MCP
calls against host PID 9953 create/measure 1000, edit/measure 1200, reject missing
object/wrong unit/stale revision, Undo/measure 1000. The independent final state
matches the baseline snapshot with one wing. No mock or model-only claim is
accepted. Both processes exit 0 with endpoint/worker cleanup. Accept 14 and
continue 15; no global configuration or account change was needed.
See [CLI procedure/evidence](codex-cli.md).

## 2026-11-15 - App-owned stdio connection and explicit resume

Pin installed Codex0.169.0 and its unchanged generated stable schemas. Speak the
documented application protocol, not terminal display or MCP messages. Keep the
adapter host-independent; blocking requests run on a worker, with bounded event
retention and correlated pending responses. A different version requires schema
review and renewed live acceptance. Use existing supported login, never copy auth.

App-server lacks exec's ignore-user-config flag. Disable discovered other stdio
MCP entries with valid nonexecuting per-child transports; injected CLI entries
may be absent from the app-server base. Preserve global files, auth home and
trust/policy. Fail closed for unvalidated names/transports. The inspection child
uses read-only sandbox/never approval; future UI handles requests explicitly.

Treat turn/start response as acceptance, not proof the worker is active. The
accepted live interruption occurs after first actual text delta. Native commands
already executing cannot be preempted or automatically replayed. Reconnect is
explicit and resumes persistent threads without hydrating full history; ephemeral
threads do not support this cross-child guarantee.

Real PID12650 integration streams model replies and native MCP inspection,
interrupts, propagates an RPC error and resumes/recalls the synthetic conversation
in a new child. Both child and GUI stop cleanly; independent CAD state unchanged.
Accept15 and continue16. See [protocol/lifecycle/evidence](app-server.md).

## 2026-11-15 - Native assistant turn binding and visible dock controls

Use the installed Qt bindings and a bounded host-independent request worker;
readers retain bounded app-server events, one GUI timer updates widgets. Keep all
CAD state capture/mutations on the host main thread. Explicit context includes
current document/session/revision and selected stable IDs. Latch scope in the
bridge: only its own successful operations advance the allowed revision. Manual
edits/document switches invalidate access even if a tool refreshes its arguments.
Stop invalidates access immediately and interrupts asynchronously; never claim
native preemption/rollback or automatically retry uncertain CAD/model work.

Preserve inherited production approval/sandbox policy. Installed-schema requests
require explicit UI responses, one-time or turn-scoped grants only; no automatic
acceptance or persistent policy amendments. Guard context again at Allow. Keep
unsupported structured forms/auth input closed rather than inventing protocols.
Only generated automation opts into its explicit fixture approval override.

Terra found vertical dock stacking clipped Send/Stop. Tabify the assistant with
the project dock; switching tabs must not stop a conversation. Explicit dock Close
or workbench deactivation asynchronously closes its child. Revised visible
controls, actual streamed Stop, Close/reopen and reconnect pass. One dock/timer,
endpoint cleanup and exact original preference restoration observed. A direct
executable launch was not correctly bound by CUA; LaunchServices launch resolved
the native verification session. No personal document/config/auth changes.

Native GUI-API tests also pass live1000→1100mm editing, context invalidation and
actual disconnect with usable native editing. Synthetic approval/malformed/bounds
checks remain labelled separately. Accept16 and continue17's terminal dependency
spike. See [assistant behavior/evidence](assistant-panel.md).

## 2026-11-15 - Maintained native terminal through a small C boundary

Choose QTermWidget2.5.0's maintained Konsole-derived parser/widget/PTY. Its PySide
wheel requires incompatible framework/abi3 names; this host's WebEngine Python
stubs lack native WebEngine libraries. Source-build the widget with matching
6.11.3 SDK headers but link the already loaded FreeCAD Qt/moc/uic, exposing only
a narrow project-owned C ABI and wrapping the native QWidget with host shiboken.
This avoids another Qt/PySide stack and keeps all host integration in its adapter.
The serial build/resource observations fit a modest local workflow; neither RSS
samples nor bounded scrollback impose OS limits on user commands.

Use structured cwd/argument APIs, default to the selected saved project directory,
and show session start/active-project directories separately. A running terminal
does not silently follow document switches. Explicit End/Close targets only its
live owned POSIX shell session; unrelated-process survival is measured. Terminal
state and normal Codex CLI storage remain separate from assistant app-server state.

The host's single-key shortcut handling required a renderer-scoped key guard;
failing Qt-keyboard runs and the corrected native/Computer Use checks establish
the fix. Enable the native scrollbar explicitly. Add an accessible line input
that sends to the same PTY; do not substitute it for the genuine emulator. Actual
Terra Codex TUI/reply, corrected direct editing/Ctrl-C and scrollbar checks pass;
manual width dragging stays distinct from measured GUI-API resize/stty evidence.

Keep optional binaries/SDK/build data outside tracked source, pin archives and
verify loaded binary/source/host versions. Preserve vendor files:264 added Python
cache files found by deep signature verification moved to owned recovery storage,
and the original seal verifies again. All temporary preference profiles restored
exactly. Distribution/source-license decisions remain unresolved for the later
packaging gate. Accept17 and continue18. See [terminal build/evidence](terminal.md).

## 2026-11-15 - Correlate assistant turns and cancel native batches coherently

Give each user turn a private client UUID captured by the external MCP adapter
before dispatch, outside model tool arguments. The bridge checks that client,
document session and revision. Independent manual/terminal clients retain normal
guards and invalidate an overlapping agent turn; an old client cannot rebind by
refreshing its arguments or enter a subsequent turn. The routing UUID is not an
authentication secret or a boundary against arbitrary same-user scripts.

Advance private wire protocol to2 and restart bridge/server together; do not
change project/manifest schemas or the eight MCP tools. Refuse old clients;
replace a validated old discovery record only after its owner PID dies. Preserve
unknown versions/live owners. Use the common native dispatcher for supported
terminal CLI edits; do not parse shell output as revision evidence.

Serialize all supported native reads/writes even during Qt progress reentry.
Native cancellation checks safe checkpoints between actions and before commit,
aborting a group coherently when observed. It cannot preempt OCCT or reverse a
commit already completed. Keep timeout_outcome_unknown conservative and never
replay automatically. Explicit discard_redo still authorizes its documented loss
on an attempted new branch. Transaction UUIDs identify attempts/history entries,
separately from restored revision UUIDs; show IDs/summaries in both editing UIs.

Accept18 from nine actual model/CAD calls with independent geometry/hash/reimport
checks, real PTY edits and conflicts, labelled simulated native cancellation/
stall checks, and Terra's actual transaction summaries/last-document close.
Earlier failed API runs expose reentry and deferred camera-view teardown; guards
and explicit deferred deletion in harnesses resolve those runs. Do not claim a
vendor-internal fix. Native/model hosts exit0; manual normal closure passes.
Preserve146 debugger-era added caches outside the signed host; strict seal and
exact original preferences verify. Continue19's format-specific verified export.
See [contracts, limits and evidence](concurrency.md).

## 2026-11-15 - Native verified formats and atomic export publication

Use the installed maintained FreeCAD Mesh library's real 3MF writer; actual
ZIP/XML/units checks prove compatibility without installing another runtime.
Keep STEP precise and record its observed native AP214 schema. Expose mm/inch
STEP storage units, binary/ASCII STL and bounded absolute mesh deflections;
model units remain mm. Reject nondefault settings for inapplicable formats.

Validate derived meshes with host-free parsers/topology checks, distinct from the
native writer and reader. Require the intended closed components and outward
winding. Do not claim self-intersection, full 3MF extension conformance or physical
print fit. Separate enclosed cavity shells need containment classification and
currently refuse mesh export. Retain explicit memory/file/facet bounds and one
heavy-job admission; these are not OS resource caps.

Restrict output to the selected project's export root. Stage native output, verify
it, save an immutable hash/revision receipt, then publish the final file atomically.
Keep the limitation explicit: receipt and data are not one filesystem transaction,
and fingerprint review is not OS compare-and-swap against arbitrary external
writers. Application overwrite requires visible confirmation; MCP chooses fresh
names and gains no output-path or overwrite authority. Private wire stays2 and
the MCP surface remains eight tools with additive export settings/3MF.

Bind the export dialog to its named stable object/revision, not incidental live
selection equality. The initial manual rejection and fresh fixed controls are
separate evidence; exact selection-loss cause is unresolved. Native Qt regression
covers deliberate clearing plus warning/reopen lifecycle. Document/object/revision
changes still refuse. Accept19 from real scale/geometry/files, SDK/model and Terra
controls. Preserve145 added startup caches outside the sealed host and restore
original preferences exactly. Continue20's derived print-preparation workflow;
printer/material inputs and actual physical fit remain unresolved.
See [verified export contracts and evidence](verified-export.md).

## 2026-11-15 - Derived print assets and separate physical acceptance

Accept20's digital gate using an explicit configurable demonstration profile while
actual equipment/material/process and physical fit remain unresolved. A visible
slicer preset/sign-in is not evidence of the user's printer. Support flat identity
baseline NACA0012 wings/FDM initially; refuse unsupported geometry/process rather
than approximate it silently. Fit clearance is diametral, axial separately.

Derive short closed-solid segments, optional pins/blind sockets and fit coupons
without changing the engineering master. Explicit finite trailing-edge trim acts
only on the derived section. Preserve source revision/geometry/history/Modified
state and publish a complete new UUID directory. Native preview is a separate
provenance-bearing document, not an editable canonical engineering project.
Proper print rotations have determinant+1, with mm scale retained.

Keep readiness labels narrow: rectangular per-piece build fit, supported features,
sampled CAD-Z material rays/socket rings and independent mesh topology. No complete
normal-wall/self-intersection, support/layout or physical-strength guarantee.
Measurement HTML/JSON contain targets and blank/null actuals; physical status stays
PENDING for the user to complete after printing. No printer commands are authorized.

Use official installed PrusaSlicer2.9.7 and verified installed help APIs for local
one-thread --info imports, owned bounded cancellable processes and temporary data
dirs. Preserve the user's separate signed-in GUI/presets. No slicing/G-code,
design upload, driver install or second host Qt. First parser spacing failure is
covered by its observed-output test; real imported dimensions/topology then pass.

Native preview activation exposed a modal-command/wait/focus defect. Use a modeless
bound form and restore its focus after generation; exact source/revision guards
remain. Actual Qt regression and fresh Terra controls pass. Earlier modal and
setup failures remain history. HTML button opens the sheet, but browser file-URL
policy blocks visual review; retain that limitation instead of bypassing it.

Accept20 from actual split solids/native reopen, unchanged master, independent
labelled files and real slicer checks, alongside92 core/3SDK tests and manual
controls. Physical fit is still PENDING. Original preferences restored exactly;
245 added bytecode caches preserved outside vendor app and strict seal verifies.
Continue21 rendering. See [print workflow/evidence](print-preparation.md).

## 2026-11-15 - Standard glTF and a separate owned Blender CPU worker

Accept21 from actual asymmetric native/GLB/Blender still and Terra native controls.
Use standard glTF2 GLB for copied tessellation, rebased component node translations,
canonical transform provenance, appearance-only PBR factors and saved camera.
Map CADmm→glTFmeters by(X,Z,-Y)×.001, determinant+1; the maintained importer returns
CAD orientation in Blender's Z-up frame. Do not apply baked native rotations twice
or infer engineering materials from appearance. Check native bounds/volume, mesh
topology and actual imported placement/volume/handedness/revision/camera before
rendering. Original geometry/history/Modified state remain unchanged.

Install verified official arm64 Blender4.5.16 LTS, preserving FreeCAD/stable apps
and their runtime. Pin actual help/RNA and upstream source; docs host HTTP403 is
not filled with invented APIs. Use factory background startup, disable autoexec,
one CPU thread/worker,640×480/16samples/seed21 and versioned studio lighting.
Actual6.11s/277905408byte Blender peak supports this modest default; larger quality,
Metal/Apple GPU and CUDA remain untested/unselected. Saved scene/script/image hashes
and camera/settings allow reproduction; a second saved-fixture render matches
decoded pixels, while PNG render-metadata bytes differ.

Use a host-free bounded owned-process runner shared with the slicer. One child
group is cancelled/awaited, partial images/success receipts removed, logs/deadline
bounded. Real cancellation at its render-stage marker passes. Keep derived cache
retention separate from authoritative source; recognize only owned UUID/manifests/
generated filenames and preserve foreign additions. Explicit absent-dependency
diagnostics cannot create a success placeholder.

Make the native render form modeless and bind source IDs/revision. Empty selection
explicitly lists all managed solids; metadata from Select All is ignored, unmanaged
shapes refuse. This fixes an observed guard rejection. Earlier world-float32 volume
failure is resolved by local-double validation, without changing source/tolerance.
Only derived lighting/camera changed after exposure review. Native/API/manual and
96core/3SDK checks pass; original preferences restored and143 added caches preserved
outside FreeCAD, strict seals valid. Continue22; physical print fit stays pending.
See [render contract/evidence](rendering.md).

## 2026-11-15 - Local v0.1 digital checkpoint with open physical requirements

Accept22's first digital workflow from a genuinely UI-created fresh project,
manual1040mm save/reopen, actual integrated assistant1100mm edit/measurement,
real embedded terminal, three export formats, print split/slicer and CPU render
at the same saved revision3. Keep physical measurements pending; no services,
design uploads, publication or manufacturing. Version source/editable metadata
at0.1.0 and prepare the local v0.1.0-local Git checkpoint, not a distribution.

Independent native/mesh/file checks match saved geometry/revisions/hashes. Repeated
12edits/12Undo restore canonical metadata/IDs/geometry, with12Redo entries retained.
Do not interpret BREP serialization byte equality as exact geometric identity
across file reopen/rebuild. This run has identical topology/volume/area and zero
Boolean differences; same57523numeric coefficient structure varies only1.0214e-14.
Record that difference explicitly and validate at1e-12 scaled coefficient tolerance,
without changing CAD or kernel tolerances. Existing export hashes identify their
observed representations; revision UUIDs identify canonical engineering states.

Separate resource observations by operation. Ordinary repeated-edit memory pass
finishes about967MiB footprint; the full native Boolean equivalence diagnostic
reaches about2.16GiB footprint. Keep modest one-worker defaults; neither the soft
admission policy nor these finite tests impose OS caps or prove long-session leaks
absent. Larger quality/geometry and GPU choices stay untested.

The observer attachment gap, initial transaction DTO mistake and strict BREP test
failure are audit history, not hidden product passes. Actual UI evidence and
native calls remain retained; no missing shell PID/continuous samples invented.
Current native transaction/PTY and export regressions plus96core/3SDK checks pass.
Only143 added caches preserved outside FreeCAD and exact original preferences
restored; all three app signatures valid. Source/fixture/reproduction/open cases
are recorded in [v0.1 acceptance](releases/v0.1-acceptance.md).

Keep unresolved native close-save prompts, safe-profile-only accessibility,
unverified HTML visual layout, physical printer/fit and later packaging/license
work visible. The saved native data survives reopen; do not infer that all UI
dirty-state behavior is resolved. Continue23's host-independent analysis-job work
only after this checkpoint; no solver results are fabricated by the release audit.

## 2026-11-15 - Immutable jobs, live ownership and separate validity

Accept23 from actual external SYNTHETIC lifecycle tests, native managed edit/Undo
and quit integration,107core tests in both Python runtimes and3SDK tests. Keep
domain specifications/worker protocols host-free; capture canonical native-domain
geometry on the GUI thread, explicitly mm/FRD/degrees. Require matching captured
geometry/mesh hashes and retain solver/adapter versions, source units/frames,
conditions, references, material sources and input inventories. Do not equate
OCCT serialization bytes with canonical engineering identity.

Use private durable schema1 job directories and one FIFO worker under shared soft
admission. Inputs/results are integrity-checked snapshots. Exact duplicates reuse
terminal records; uncertain running jobs become interrupted after restart, never
automatic replay. Reject new work at bounded capacity instead of deleting
scientific output. Trusted versioned adapter registration is required.

Use an external Python POSIX session supervisor with stdin liveness lease and
independent deadline. It kills its own live group after cancellation, completion
or abrupt parent death; never target persisted PIDs. Supervisor cleanup SIGKILL
is distinct from the actual adapter exit. Daemonized/new-session descendants,
remote transport and OS resource/security sandboxing remain unsupported.

Separate execution completion, adapter-reported numerical checks and physical
validation. Zero exit alone is insufficient. Reject synthetic reclassification,
forged supervisor completion and worker physical-pass claims; synthetic values,
files and views retain mandatory labels. No physics was computed in23.

Compute freshness against last declared project/case contexts, including geometry
units/frames/settings/input/version changes; native open/edit/Undo/Redo declare
source changes. Context I/O failure fails freshness closed without misreporting
an already committed CAD edit. Consumers must recapture source/settings because
this is not a file watcher. No solver UI or project analysis-reference mutation
is introduced yet. Preserve partial raw outputs without accepting them.

Fix cancellation between process exit and publication through a persisted request
and publication lock; its scheduling hook and context-I/O test are labelled
injections. Fix the embedded crash-test controller's missing source path; retain
the initial harness failure separately. Host exits0, original preferences and
vendor seal remain unchanged. Continue24's actual documented XFOIL case only
after this acceptance. See [contract and limits](analysis-jobs.md).

## 2026-11-15 - Real pinned XFOIL with explicit gaps and 2D scope

Accept24's digital/numerical gate from actual native XFOIL reference, current
saved-project root section, genuine failed points and native cancellation/timeout.
Use author's6.996 source and GCC16.2.0 native arm64 double-precision build with
explicit installed SDK syslibroot. Preserve source archive digest/build commands/
binary hash. Published page byte label differs; observed HTTPS bytes are pinned,
not misrepresented as a published author checksum. Printed7.00 is source6.996
rounded with F5.2, so banner alone cannot establish version identity.

Separate physical chord/atmosphere from normalized source coordinates. Derive
Re/Mach only from explicit sourced dimensional inputs, reject inconsistent extra
constraints and never infer a real atmosphere or force from a nondimensional
case. Require typed explicit transition, fixed Re/Mach and small gradual sweeps.
Capture source bytes/geometry/hash and check solver DAT/conditions/references/
fluid provenance before execution. Canonical CAD binding currently supports a
named matching root profile/chord; other section bindings refuse.

Use the existing local job lease/queue with the real native solver in its owned
group. Retain raw input/output and separate actual PANE spline nodes from CAD's
polygon. Parse only convergence-gated polar rows; retain null failed points and
raw failed iterates without interpolation. Keep upstream nine-column transition
data raw because its headings disagree with order. Separate execution, adapter
numerical checks and physical validation; all physical status remains not_validated.

The author's rounded primer reference is a numerical regression with declared
historical/version/sampling bands, not experimental accuracy. All explicitly
specified reference conditions match; other current defaults are recorded as
assumptions. Direct-native0.7995/0.00824 and final domain-profile0.8066/0.00820
remain distinct actual outputs. Only after reference pass run the saved wing's
isolated root under chosen Re500000/Mach0, with no 3D/aircraft inference.

Persist successful and under-iterated raw examples, snapshot plots with gaps and
source revision/hash, exact-case cache and stale semantics.115core tests on both
runtimes/3SDK, final raw/artifact hashes and PNG visual checks pass; SVG visual
rendering is unrun. Existing preferences/native files/vendor seal preserved.
Continue25's separate full-wing representation/VSPAERO study after this gate.
See [isolated analysis and limits](isolated-airfoil-analysis.md).

## 2026-11-15 - Current OpenVSP thin-surface workflow and independent CAD checks

Accept25 from actual OpenVSP3.56.0/VSPAERO7.2.2 native cases and independent
FreeCAD BREP/exported CSV geometry comparisons. Use official ARM64/Python3.13
distribution in an ignored local prefix, separate Python3.13.0/NumPy2.5.4 runtime,
the shipped standalone non-graphics SWIG branch and explicit solver path. Pin
download bytes and binary/API/wrapper identities. No published author checksum
found; actual CRC/native signatures/ABI pass. Preserve a venv invocation path;
do not resolve its executable symlink and silently choose the base environment.

Use current Analysis Manager thin/thick sets instead of absent legacy AnalysisMethod
choices. Generate only a selected wing's root/mid/tip/0012 geometry, with origin/
orientation guard; detailed mechanical CAD and other components are excluded.
Map mm and axes by a proper rotation. VSP section span is unprojected, sweep uses
that span, and rotate-with-dihedral is initially on. Correct all three explicitly
to match canonical projected-span/LE-sweep/common-Y quarter-chord twist. Keep
nominal reference area distinct from the all-tessellation chord integral. Actual
geometry comparison precedes solver launch and retains tight fixed tolerances.

Use source-documented sharp-wing geometry as an adapted SI/current-workflow
numerical case, with its full/half area interpreted explicitly. Run saved source
and nonzero sweep/dihedral/twist cases under clearly chosen fluid conditions.
Retain actual coefficients/spanwise arrays/raw databases and mesh hash. Keep CDi,
CDiw, empirical CDo and solver total distinct; do not add alternate induced reports
or unknown aircraft drag. No XFOIL coupling, experimental or stall validation.

Native C++ output uses a separate bounded file-descriptor log. Source and actual
PPID/PGID cancellation/timeout checks establish inherited owned-group cleanup.
Do not invent native exit status unexposed by this API. Numerical status reflects
finite/alignment and limited last-two-CL checks; one-sample zero lift makes that
comparison not_run while preserving its actual output. Auxiliary undefined fields
stay null with explicit indices, mandatory invalid data refuse. No mesh/wake
convergence or physical accuracy is inferred from completion/geometry agreement.

Actual124core tests in three runtimes,3SDK, native source preservation and all
saved hashes pass. PNG visually reviewed; direct SVG render unrun. Preserve
original preferences/vendor signatures; continue26's results interface only after
this checkpoint. See [compatibility and evidence](openvsp-vspaero.md).

## 2026-11-15 - Verified study snapshots and explicit comparison conventions

Accept26 after actual two-wing0/2/4deg sweeps,42independent native-text coefficient
comparisons, recorded XFOIL failed/converged rows, native CAD stale/Undo checks,
Terra manual full matrix and final pending-selector/navigation checks. Preserve
execution, limited numerical checks and unvalidated physical/engineering status
as separate facts. Do not smooth failed points or turn preliminary data into limits.

Use a read-only bounded accepted-job browser, with host-free loading/conversion/
plot/export modules and host-only Qt adapter. Verify all captured input/artifact/
receipt bytes, retain originals and downsample only visualization. Native3D and
isolated2D coefficients cannot overlay. Keep alternate induced reports and
empirical/isolated/unknown drag categories explicit. Optional common S/MAC scaling
is an explicit view operation with preserved raw values and factors; mismatched
origins/axes and external conventions require implemented explicit conversion.

Only live native source validation can label a source CURRENT GEOMETRY; exact
Undo may restore it. Closed/conflicting/unreadable sources remain UNVERIFIED.
Last-declared live settings and saved settings snapshots have distinct labels.
Editing a selector is a pending request: clear the old view/disable export until
Read resolves and synchronizes its model index. Keep editable names and direct
Previous/Next after actual AX/keyboard popup operation failed. Native signal-order
and typed-alias regressions were caught and fixed before acceptance.

Export new local staged bundles with PDF, full values/conversions/state JSON/CSV,
verified original raw files and a hash inventory. No overwrite or invented
uncertainty. Use installed Matplotlib3.11.2 Agg/PdfPages lazily, with Qt/PySide6.11.3
GUI-thread timer/modeless lifecycle and actual installed API checks. Core imports
still need no CAD, Qt, NumPy, solver or plotting dependency. Reference sources are
linked in [the workflow note](results-comparison.md).

132core checks in three runtimes/3SDK and150file lint/format/syntax gates pass.
All9PDF pages render and fit; real source pair/prefs/vendor originals preserved.
Startup-added bytecode is archived only when explicitly identified by strict
signature diagnostics, with original-byte manifests; final strict seal passes.
No physical accuracy/fit, external publication, uploads or manufacturing implied.
Continue27 after committing this checkpoint.

## 2026-11-15 - Preregistered numerical regression, separate validation categories

Accept27's benchmark-suite gate from a manifest committed before new results
(3f5a1fd, SHA144df1aa…ccde09ec), serial actual three-case runs,47unchanged reported
coefficients and21independent unit/sign/geometry checks. Use old24/25 goldens as
numerical baselines, never experimental truth. Preserve original source/model,
conditions, versions, discretization, references, raw data and exact source hashes.

Keep symmetric0012, lifting4412 and adapted documented finite wing in their
method scopes. Use printed-quanta/quantity-scale repeatability criteria chosen
before new runs, not tolerance adjusted to observed drift. Native-text parsers
independently verify accepted values. Correct nominal cambered NACA chord geometry
instead of changing solver physics/tolerance; preserve the initial checker FAIL.

Numerical PASS is independent of code-to-code/experiment PENDING and physical
not_validated. Missing compatible execution is PENDING/exit2, changed criteria
refuse before launch, actual integration/quantity/unit failures are FAIL. Preserve
limited-check not_run coverage and null unavailable native exit status. No
uncertainty/force/flight validation is inferred from deterministic repeats.

Version changes require a separate candidate prefix, verified primary APIs and
capture/version-binding work, the same case physics and old criteria first, and
preserved old/new differences. A reviewed new baseline must explain intentional
model/version changes. Never silently regenerate goldens or widen tolerances.
139core in three runtimes/3SDK,153file static gates and original host/source
preservation pass. Continue28 after this numerical checkpoint; other validation
categories remain explicit open inputs. See [benchmark record](aerodynamic-benchmarks.md).

## 2026-11-16 - Export-only bundles and explicit remote uncertainty

Accept28's bundle/local-compatibility gate while real remote operation stays
UNVERIFIED. No host was configured or credentials inferred; no designs uploaded,
network execution or compute purchases. Preserve worker1 rather than invent a
second physics contract. Bind every request/result to exact UUIDs, geometry/
revision, conditions, native versions and expected manifest/file hashes.

Use canonical private directory bundles, fixed byte/file/path bounds, verified
prefix resume and a final ready marker. Do not treat transfer completion as worker
completion. Status queries read only; request cancellation is distinct from live
worker acknowledgement after owned cleanup. Interrupted recovery never replays
or claims stop from persisted PIDs. Keep an exclusive fixture spool and per-job
stores. Test process semantics with clearly SYNTHETIC workers, solver compatibility
with actual XFOIL and21independently read values, and tamper rejection explicitly.

Only trusted worker-side adapter registrations may execute; manifests cannot load
code. Actual environment/version/source metadata stays alongside original bytes,
without credentials/hostname. UI distinguishes local saved receipts from bundle
LOCAL FIXTURE/remote UNVERIFIED. Export creates new job/case IDs, preserves original
geometry/inputs and authorizes export only. Pending selector edits disable both
exports. Report/raw copies retain site metadata and original bundle receipt.

Document an OpenSSH authenticated/host-key-pinned SFTP plan separately from its
unimplemented transport. Require user-set resource/cost policy before any future
paid route; paid execution remains unavailable even if the data contract is filled.
Keep credentials out of projects and require explicit upload/host instructions.
Current one-CPU/512MiB-estimate local fixture does not establish remote capacity
or OS enforcement. New target OS/binaries require a captured compatible profile.

147core checks in three runtimes/3SDK, actual native API/Terra controls,5-page
report/site provenance and158file static gates pass. Original preferences/source
and vendor resources preserved; final strict signature passes after archiving
only explicitly reported startup-added bytecode. Continue29 after committing
this checkpoint. See [remote boundary and evidence](remote-worker-bundles.md).

## 2026-11-16 - Supplied SU2 benchmark and a genuine resource hold

Keep29 BLOCKED until its real reference gate is observed. User-authorized agents
prepare independent runtime/reference/parser work within the active prompt;
numbered prompt acceptance stays sequential, and only one heavy build/solver runs.
Terra remains responsible for Computer Use. No30 work is inferred from a parser
or native build-configuration pass.

Select exact release8.6.0 supplied QuickStart mesh with release-matched Roe serial
regression configuration/targets. Do not substitute generic analytical NACA,
QuickStart JST targets, NASA-TMR conditions or an unprovided experimental target.
Preserve original proposal11ce11e8…bc460 committed inbbcc305; record pre-CFD source
format corrections separately in30e61be/d06c5ee8…c356a39. Use modern PointID,
scientific15 and capture-only WRT_RESTART_COMPACT=NO; unchanged physics/criteria.
Bind proposal, erratum, exact mesh/wall/config and actual build receipt in every
immutable JobSpec. Report derived SI scales and native CMz nose-down convention.

Prefer native arm64 minimal serial source build over claiming the verified
Intel-only ZIP is an AppleSilicon runtime pass. Source configuration/dry-run
does not establish executable compatibility. Record actual --help and binary
hash only after successful build; --version is not a registered source option.
Keep pending native receipt/results absent instead of fabricating them.

Honor observed macOS pressure warning2, including after the user said they would
close applications. The queried sysctl exports dispatch flags1/2/4, not the
internal enum. Require actual normal1 for heavy build/CFD,512MiB build disk reserve
and measured short-run capacity before the longer run. Do not purge memory,
change pressure thresholds, delete unrelated files or infer clearance from a
query-free percentage or elapsed time. Existing app/source/preferences preserved.

Keep serial worker lease/group cleanup, sampled pressure/RSS/footprint/log/time
guards and finite/schema checks. Sampled thresholds are not OS caps. Portable
tests with invented CSV and injected pressure are explicitly SYNTHETIC, even when
a real tiny child is stopped. No SU2 native integration/convergence/physical
validation follows from166portable/3SDK passes. Next action is finish29's actual
native build and reference runs once the resource prerequisite changes; see
[remaining gate](su2-reference.md). Actual targets/uncertainty remain unavailable
for physical validation; do not invent this missing evidence.

## 2026-11-16 - Native cleanup acceptance before CFD

Complete the runner's actual cancel/timeout checks before the first CFD output.
Use fresh same-physics1000iteration jobs only after the scientific cases pass.
Require an observed live child, requested terminal state, child/adapter/supervisor
exit and absent accepted result. A quick completion cannot stand in for stop.
Keep portable SYNTHETIC fixture checks separate from pending SU2 observations.
Timeout policy is max(.2,1.5*measured_startup+min(.5,.2*measured_long_solver_s));
do not change physics/iterations/benchmark tolerances to manufacture a stop.

Terra's current yellow Activity Monitor observation independently confirmed the
resource hold. A subsequent actual dispatchNORMAL1 at21:04:33UTC cleared that
snapshot; start only the original guarded serial build. No later stage follows
from startup alone. Complete runtime verification and the frozen numerical gate
before advancing30, with one heavy job at a time.

## 2026-11-16 - Preserve the separate failed convergence assessment

Actual native reference comparison now matches all four original printed targets
exactly. A separate original1000iteration run exits0 but reaches density-4.67375766
and fails all four frozen residual/coefficient-stability checks. Keep that FAIL,
its immutable accepted worker receipt/numerical failed state and exact raw fixture.
No physics, iteration cap, expected number or criterion is changed.

The initial checker stopped at this separate failure, so stop/plot checks were
not attempted. Complete those independent checks. Original playbook29 page34
defines its gate as one real benchmark with traceable configuration, parsed
output and honest comparison; it does not require a convergence pass. Original
proposal also scopes the longer run as a separate assessment. Correct the
checker's control flow and label its top-level status as that reference-adapter
gate. Keep each scientific outcome independent and visible: official regression
PASS; longer-run convergence FAIL; physical not_validated. Never reinterpret
the longer result as converged or overwrite its numerical receipt. This follows
the original task scope rather than adding a post-data convergence requirement.

## 2026-11-16 - Accept29's original reference-adapter completion gate

Accept29 after actual native source build/runtime, unchanged official21iteration
comparison, complete named outputs, verified references/units/signs, actual stop
checks and honest real plots. Preserve separate1000iteration convergence FAIL
with four original unmet criteria and immutable numerical failed receipt. No
physical-validation or converged steady-result claim follows from adapter PASS.
Do not use the longer values as a converged design/aircraft-performance target.

Record the verified Meson include-search correction, original compiler failure
and interrupted monitor correction, complete2626file source identity and final
native binary/receipt hashes. Resource use is measured/sampled rather than an OS
cap; initial Ninja-only sample is explicitly limited and replaced for the final
attempt by full descendant-tree accounting. Require fresh ownership observations
before stopping/testing processes; saved PIDs remain inert provenance.

Keep source-specific CSV padding handling narrow, PointID/precision/SI fields
explicit and raw bytes preserved. Actual fixture tests now cover the previously
failed header integration and native exit0/nonconverged data. Independent polygon
pressure integration closes forces/moment/angle transform within writer precision;
this is same-data arithmetic, not another CFD code or experimental agreement.

172core in three runtimes/3SDK,171Python static gates, actual solver stop/plots
and host/source preservation pass. UI supports no new SU2 result tab yet. Continue
30 from this documented reference-adapter checkpoint, retaining the failed
convergence/physical-validation limits in subsequent work.

## 2026-11-16 - Preregister30's bounded wing mesh and wall-model scope

Use the saved selected Wing outer solid, not mechanical/assembly internals or a
substituted analytical airfoil. Preserve source/revision/component/hash and actual
BREP measurements. SourceCAD-FLUmm→CFDaft/right/upm uses Rz(pi)*.001; landmark
metadata is separately explicit CFDm. Core aircraft/CAD Frame enum remains two
frames; portable JobSpec supports the new explicit analysis-frame identifier.

Use native pinned Gmsh4.15.2/OCC7.8.1 in an isolated external worker. Assign stable
semantic physical fluid/wall/farfield groups after Boolean classification and
independently read exported SU2 cells/tags/volumes. Fixed tiny coarse/fine plan
45f4cc9f…01e691 precedes any mesh. Actual Euler/slip geometric node-size targets
are distinct from physical y+/boundary-layer requirements. Do not add viscosity/
flow/model inputs that were not selected. Record the separate SYNTHETIC friction
estimate only as planning, including SU2's vertex-based first-node convention.

EvaluateGmsh3D BL capabilities honestly:2D BoundaryLayer field alone is inadequate;
3D geo.extrudeBoundaryLayer exists, but its rounded example proves no automatic
robustness for this sharp322face wing. If actual requirements cannot be met,
record exact limits and use the bounded nativeSU2 external/import validator.
Do not loosen criteria after viewing a mesh or promise arbitrary-aircraft CFD.

## 2026-11-16 - Accept30's bounded Euler mesh, retain refinement failures

Accept the original usable-labeled-mesh gate after the single separately
registered live-OCC Netgen candidate passes all original criteria. Preserve the
baseline coarse mean-ratio failure and fine 80,000-cell-cap failure, with their
different execution/numerical outcomes. Never describe fine quality/tags as
checked after export was prevented. Do not infer grid convergence from a single
accepted mesh or from the optimizer comparison.

Keep source geometry/size/quality/resource criteria unchanged. Preregister
OptimizeNetgen 0→1 independently after the original failures, before seeing an
optimized result. Require exact boundary coordinates/oriented triangles and
physical group identities before/after one automatic Netgen pass on live OCC.
The source review excludes fully discrete Netgen because its transfer path can
append duplicate cells; niter/dimTags do not supply the implied controls in this
installed release. Stable semantic labels are assigned after Boolean operations;
raw OCC entity IDs are local provenance. SU2 retains names while the sidecar
retains numeric physical IDs and entity mappings.

Require every farfield triangle on exactly one of the six declared planes;
global bounds alone cannot validate farfield geometry. Keep raw marker winding
diagnostics separate from cell-derived outward-normal/volume checks. Diagnostic
off-wall nodes are geometric measurements, not actual SU2 nearest-neighbor wall
distance/y+ or a factor-two centroid inference. Retain Euler/slip scope with
no selected viscous model; the synthetic Cf/y+ planning example is not an actual
flow condition or boundary-layer-resolution result.

Provide a read-only external/native-SU2 inspection route with strict metadata,
original shape/volume/cap policy and explicit source-association limits. Declared
hashes plus bounds/volume do not prove per-triangle BREP conformity. First-order
prism parsing/positivity does not authorize viscous-layer adequacy: without a
registered prism shape-quality policy, approval fails. Keep model/setup,
execution, numerical and physical claims distinct. No meshing GUI acceptance
or 3D SU2 solve is implied by this console/external-worker gate.

214 core tests in three actual Python runtimes and 3 SDK tests pass. Candidate
execution sources match their run hashes and exact byte copies; original
baseline source hashes are retained but its three changed implementation files
were not archived before editing. Source CAD/global preferences and strict host
signature are preserved. Continue 31 with documented numerical/physical limits.

## 2026-11-16 - Select31's exact release case before CFD

Select the official SU2v8.6 TestCases Euler ONERA M6 grid/cfg as the documented
3D case. Identify its hybrid140,244cells and38,810points explicitly. The larger
tutorial grid is a different case identity, requires a different marker/config
contract and exceeds existing input bounds. Never mix the two or label the
release run as reproduction of that larger tutorial grid. Keep supplied Mach,
alpha, Euler/JST and boundary conditions unchanged. Capture-only non-CGNS output
and prospective bounded iteration/resource overrides must be frozen before any
new solver output. NASA finite-Re data remains a qualified Euler comparison.

Implement missing first-order pyramid topology/analytic positivity rather than
mislabeling the source mesh or silently rejecting its cells. Preserve original
parser/input caps and prompt30 tetrahedral-only import approval. Expected
reference-apex Jacobian collapse is distinct from invalid inverted mapping.
Run full independent mesh verification as a separate guarded child that exits
before native CFD; do not retain its large Python face graph during the solve.

Keep setup, execution, numerical and experimental-comparison states independent
in reports/UI. Missing or failed quality cannot generate a green success summary.
Require explicit prospective residual/coefficient thresholds and controlled
domain/refinement metadata. Three fitted points alone cannot independently
verify asymptotic behavior; condition any extrapolation on the conservative
registered order/consistency screen and retain unsupported/stagnating cases.

Use original signed NASA TEC pressure coefficients. Preserve linked negative-Cp
EX tables and their sign finding; do not silently reinterpret them. Exclude the
section6 span-station conflict from quantitative metrics before CFD, preserving
both primary-source values. Automatic reference-area and rounded-tip geometry
mapping still need final source review/actual confirmation. The standing
sequential instruction authorizes the planned local runs after the prospective
setup is frozen. A code-only pass establishes no runtime/physical result and
does not authorize remote execution, uploads or purchases.

## 2026-11-16 - Correct31's explicit native-prism reference convention

Preserve failed first parser attempt and its exact source bytes. It found a
reference-order mismatch before any CFD, not a resource stop or established
folded cell. Installed SU2 CPrism connectivity/orientation plus the full bounded
34,201-cell sign scan prove native-correct raw ordering is opposite the verifier's
standard wedge reference. Apply fixed(1,0,2,4,3,5) only when the explicit
su2_native profile is selected. Keep legacy standard_wedge default and reject
wrong profiles/mixed or zero Jacobians; never adaptively flip cells to hide a
fold. Preserve point coordinates, cell node sets, WING faces and complete raw
native input/trailer. Full topology must still pass before SU2 starts.

Pin a separate source-format erratum and increment the M6 adapter contract to2
for its required input/profile. Original scientific/resource plans, regression
targets, steady policy and raw mesh remain unchanged. Fix the independent parent
worker's traceback-on-JSON-channel error with structured retained diagnostic,
valid log event and exit1; preserve the original protocol failure evidence too.

## 2026-11-16 - Keep31's observed CFD failures separate from execution

Retain actual short official-regressionFAIL and long density-screenFAIL under
unchanged source inputs/targets/criteria. Execution and mesh validation pass;
neither overrides those numerical failures. Source/harness audit finds no
definite integration mismatch, so do not assign the short mismatch to ARM64 or
claim it resolved. Long force-window stability at CSV precision does not satisfy
the separate density-12 criterion. Do not extend its2000/600s run or relax the
criterion after observing the plateau. Native autoAref comes from NDRefForce
(.5*Aref), then SIq converts loads; no whole-wing doubling or validated load claim.

Record NASA finite-Re pressure metrics as unconvergedEuler diagnostics, without
agreement pass/fail or physical validation. Recompute separately supplied
comparison reports against accepted raw inputs and frozen reference data before
displaying their metrics. Keep comparison availability distinct from experimental
agreement. A corrupted metric cannot inherit trust solely from source hashes.

Before any Bump native run, replace its initial101-sample availability guard
with a separately registered common2000-iteration observation budget. Native
start2000 prevents early stop withinITER2000; numerical update equations,
source physical conditions, postprocessedRho-10/force criteria and resource
caps remain unchanged. Require every expected history/screen row, retain the
normal fixed-budget max-iteration banner and judge numerical quality separately.
Archive originalv1implementation and keep proposal2e32daee… unchanged.

The independent channel study uses a declared nominal-area cell-count h proxy,
measured changing wall polylines and nonuniform terminal gaps, not an asserted
homothetic mesh family. Freeze its extrapolation/order/difference and domain
thresholds before Bump outputs. Audit nearfield coordinates/connectivity under
the known26-column index translation for the domain variant. Never extrapolate
unconverged/unresolved/oscillatory or inconsistent-order data into an accuracy claim.

## 2026-11-16 - Preserve31's channel timeout and extend only measured time budgets

The first8192-cell channel solve cannot finish its fixed2000-row observation
within the originally registered120s parent deadline. Preserve all189 files and
the timeout, including unavailable final monitor/peak/surface and unrun domain
case. Preserve both completed coarse numerical failures without tuning them.
Register a separate runtime-budget erratum and adaptercontract3 before any new
solve:240s native deadline plus20s parent margin, same original binary, source
configuration, iteration budget, numerical criteria and memory/work/pressure
controls. The forecast is based on measured runtime and cell counts; it gives no
guarantee of execution or convergence. Keep run.cfg byte-identical to v2 and
start a fresh common-code cohort rather than combining partial/revised runs.

## 2026-11-16 - Compare one isolated upstream release-optimization build

Read-only source/build audit establishes a profile difference: the original
minimal serial SU2 build explicitly used O2; pinned Meson1.8.2 maps SU2's
upstream release default to O3. This is not an established cause of the3D
regression mismatch. Register one isolated O3-default build comparison, retaining
all source, toolchain, optional-feature and numerical controls. Preserve the
original O2 runtime/receipt and every historical failure; do not switch defaults.
See the [SU2 build guide](https://su2code.github.io/docs_v7/Build-SU2-Linux-MacOS/)
and [Meson buildtype mapping](https://mesonbuild.com/Builtin-options.html#details-for-buildtype).

Wait for all channel children to exit before using the sole heavy-worker slot.
Keep the original1536MiB sampled full descendant-tree build stop, normal
pressure1, j1 and a shared900s configure/compile deadline. Require1GiB additional
disk budget plus512MiB reserve; prove fresh owned-child monitoring before
compile. Audit all2626 release files and complete source/original-prefix
inventories, exact build-option/compiler-command differences, arm64, SDK15.2,
dependencies, signature, help and cleanup before accepting a separate receipt.
The prepared tooling starts no CFD. Only the unchanged2D21-row and3D11-row
regressions are planned after runtime review; any longer run requires a separate
capacity/result review. No compiler-flag search or tolerance change is planned.

## 2026-11-16 - Close the registered optimization contrast without tuning

The separately guarded O3 build verifies and its2D short comparison passes all
four original goldens. Its M6 short comparison still fails all four original
goldens with the same printed fields/errors as O2. Thus this registered profile
change does not resolve the observed regression mismatch. Retain original and
candidate binaries/receipts/raw cases; keep O2 as the default. Raw surface bytes
and M6 history bytes differ, so do not claim complete numerical/bitwise equality
or infer a general floating-point cause from printed-field agreement. Do not
start a new long run or search more compiler flags to chase the target.

The legacy2D accepted receipt's numerical pass refers to its short regression,
while its separate steady assessment fails. Preserve the original O3 run.json
and receipt, adding a read-only interpretation audit. Update the public runner
to report steady quality and official regression independently; test the actual
retained passing-regression/failed-steady fixture so it cannot yield a passing
steady summary. Surface the retained failure reasons in the panel text too.

## 2026-11-16 - Apply31's written evidence gate with separate unavailable UI check

Page36's completion gate is numerical-quality evidence and a documented3D
comparison recorded without overstating scope. It does not require all solver
criteria to pass or an observed native GUI session. Assess that gate against the
actual source-case executions, independent pressure comparison, controlled
channel study and failure-safe tools; preserve every failed criterion. The body
requires distinct states in UI/reports, supported by actual retained-data view-
model checks. Keep the locked-session native panel observation explicitly
BLOCKED/UNRUN; portable checks are not a native UI pass. This scoped gate
interpretation does not change the earlier GUI blocker or numerical failures.

## 2026-11-16 - Preserve generated vendor-cache additions and correct status

Final31 strict deep FreeCAD verification initially exits1, listing144 added
CPython313 __pycache__ files and no modified/missing sealed resources. Preserve
the original diagnostic, file hashes/modes/timestamps and exact cache bytes in
ignored quarantine; move only those listed additions while no native host is
running. Do not re-sign or disable security checks. Fresh strict deep check
exits0 afterward. Source project/manifest and global preference hashes/modes
remain unchanged. Cache birthtimes are02:31:35-37UTC; a specific producing
process is not established by that observation alone.

An uncommitted orchestration record briefly wrote PASS before checking the
actual signature exit code. Correct it immediately to the observed failure and
retain that correction inside the final before/after evidence. Future status
writes must be conditional on the observed exit code. Require the no-bytecode
environment directly on owned native launches as well as bundled Python; a
LaunchServices shell-variable assumption is insufficient evidence.

## 2026-11-16 - Start the independent structural branch with a homogeneous beam

Use prompt 32's explicit prerequisite 23 and original cantilever completion gate.
Keep the structural domain, mesh/input generation and worker outside the CAD
host; do not use failed CFD output as a beam load. Inspect the existing bundled
arm64 CalculiX before installing or building anything. Version strings alone
are not a verified native runtime. Research compatible documented elements and
actual displacement/stress/reaction formats before choosing APIs or parsers.

Register a small homogeneous material benchmark, analytical assumptions,
systematic mesh levels, explicit load/support groups and tolerances before any
solver data. Material values are verification inputs with units/source, not
printed-part strength allowables. Final element/geometry/load/tolerance choices
remain unresolved at this preparation checkpoint.

## 2026-11-16 - Register32's beam, numerical criteria and diagnostic profiles

Approve protocol7e242942…6984a4 and preserve its exact bytes before any FE data:
SI1×.02×.02 m solid, E200 GPa/ν.3/ρ7850 chosen homogeneous material, downward1 N,
full translation clamp, three C3D20R meshes10/80/640 elements. Use the consistent
quadratic end-face traction and its work-conjugate tip area average. Require
force and moment equilibrium, fine EB displacement error≤1%, medium/fine
change≤.5% and interior/fixed-probe stress error≤5%. No allowable strength or
physical validation follows. Preserve local clamp/load stress peaks as mesh
diagnostics; never substitute their maximum for converged physical stress.

Use actual U/RF/S/COORD tables from documented2.23; COORD is original geometry.
Cross-check Gauss locations before stress mapping and preserve the distinct
Gauss/corner order. Input real tokens are limited by F20.0; serialize within that
width and verify decoded rounding, rather than truncate a generic17-digit form.
Native C3D20R continuation is15+5 node IDs; NSET has at most16 entries per line.
The separate negative plan allows only coarse boundary/material block removal,
with dedicated diagnostic registration and unconditional publication refusal.
An expected-failure assertion is not a passing structural solution.

The verified bundled native executable avoids a new install/build. Apply all
serial thread controls directly in the isolated worker and retain runtime image
hashes, source-backed API evidence and version-probe exit201 separately from
normal physical exit0. Keep native512 MiB/120 s and parent140 s, diagnostic30/50 s,
workspace16 MiB. Review the coarse pilot and then medium under a predeclared
75% memory/90 s/normal-pressure expansion screen. No native run occurred when
these choices, source hashes and execution plan were registered.

## 2026-11-16 - Preserve32's first native parser failure and retry unchanged physics

The first coarse solve runs successfully but the worker rejects the observed
STEP1/INCREMENT1 DAT prologue before publication. Add only a strict optional
single-step prologue parser, test exact native raw bytes and reject unknown,
duplicate or wrong-step headers. Preserve the failed job/source/plan and never
promote its output into an accepted result. Fix the separate runner error that
looked for result.json after a failed job, retaining the actual worker cause.
Register the changed source/runner hashes in a fresh plan before retry.

Keep all selected geometry/material/load/mesh/quality criteria unchanged. The
coarse area average is not a full-field stability certificate: large oscillatory
raw nodal displacements are retained for diagnosis despite small interior stress
error. Investigate the documented reduced-integration limitation without assigning
an unproven cause or silently changing the mesh family or acceptance limits.

## 2026-11-16 - Reject32's demonstrated coarse sampling-null mode

The complete original scalar study passes its registered metrics, but the
coarse nodal field contains a source-supported non-rigid sampling-null mode.
Do not accept an unqualified beam solution from those averages. Preserve every
old result and its original PASS while adding a separate failed discretization
qualification. Source/algebraic audit identifies a null mode of the sampled
bilinear form; it does not measure a stiffness condition number or prove how
SPOOLES chose its amplitudes.

Before further solves, register contract2/erratum a90b9ad6…16fdfc. Restrict normal
admission to the corrected80/270/640-element tensor family with at least two
elements in each direction. This is a bounded supported-profile restriction,
not a general stiffness-rank certificate. Keep physical conditions, C3D20R,
resources and all selected tolerances unchanged. Diagnostic base changes to80
elements under the same explicit correction. v1 inspection remains available,
but no legacy scalar PASS can satisfy corrected acceptance. The270-element
case is new; prior80/640 results informed the correction and are disclosed.

## 2026-11-16 - Accept32's corrected bounded verification and preserve failures

Accept the freshly executed contract2 family under plan ef4b3f5d…dc1a8a:
80/270/640 elements, fine tip−.0001248193708m versus EB−.000125m, relative
error.1445033%, medium/fine change.0319428%, force/moment residuals9.8e−6/
2.0e−8 and fine interior Sxx relative RMS1.2271e−5. All original numerical
limits pass without adjustment. Both actual invalid-setup assertions pass
without accepted results. This is numerical verification of the specified
homogeneous case; physical validation, printed-material allowables and general
stiffness-rank/mesh-independence claims remain unavailable.

Retain every original attempt, including parser failure and invalid original
coarse field, separately from final corrected acceptance. Keep the original
limited scalar PASS and explicit failed family qualification together. Archive
all12 native jobs with frozen sources, raw fields, plans and source/hash proof.
Store the three reviewed plots as postprocessing artifacts with exact script/
parser/loader copies and resource observations; do not add a new plotting API.

The final formatter-only source change removes parentheses around one unchanged
mesh-family hash. Compare ASTs excluding locations and rerun focused checks;
do not rewrite historical execution plans/source snapshots or run redundant
physical solves for identical semantics. The full346-test three-environment
matrix precedes that formatting change;18 focused checks follow it. This timing
is recorded explicitly. Continue to prompt33 after the32 acceptance record.

## 2026-11-16 - Register33 as two separate reference features before native data

Use the verified bundled CalculiX2.23 runtime for modal and steady-thermal
features with separate adapter identities, protocols and gates. Keep both
host-independent and serial. Modal uses a rectangular slender beam to separate
its first bending directions; density/supports are mandatory, all six requested
eigenvalues/vectors retained, and near-zero/negative modes explicitly fail.
Do not set a lower-frequency filter. Mode shape scaling is a tagged visual
choice, with no amplitude or independent mass-normalization verification claim.

Select modal52ebe7f6…ccba2c and thermalbd3ea83a…bbc762 before any solver data.
The modal fine EB error1% and medium/fine change.5% are independent of source
ARPACK's internal1e−2 control. Use source-proven DAT frequency/vector fields,
not guessed FRD APIs. Reuse the supported minimum-two-cell C3D20R profile from32
as a bounded admission rule, not a general stiffness-rank certificate.

Thermal uses full C3D8 nested4/32/256-element spaces; the structural reduced-
integration one-layer restriction does not apply. Center the section to reuse
the existing SI primitive, preserving the same translated-independent analytic
temperature/flux. Require independent k/source, inputDOF11, both heat reactions,
native IP flux and actual interior gradient. Require converged STA/finite CVG
evidence plus physical-equation checks. The representable linear field is a
patch test, with no invented asymptotic order. Do not require steady density/cp
or supply unsourced temperature-dependent properties. No hot-engine life,
thermal stress, fatigue, creep or flutter follows. Keep512MiB/120s native,
140s parent and8MiB default work bound; review each coarse pilot before expansion.


## 2026-11-16 - Preserve33's receipt-comparison failure and retry unchanged physics

The first modal native job completes with six positive modes and valid fields;
the parent rejects its accepted receipt because the comparison omitted the
contract's authority=adapter_report field. Fix only the strict comparison,
retain the original failed study and add exact native read-only fixture replay
to focused regression tests. Do not rewrite its status or treat a single pilot
as the full modal gate. Register the new runner plan before a fresh full cohort;
all original modal/thermal physics, limits and resource policy remain unchanged.


## 2026-11-16 - Keep33's successful references separate from physical claims

Both actual reference studies pass their unchanged selected gates. Retain
modal first-frequency error.1086602% and medium/fine change.0279320%, plus
all six signed native eigenpairs/vectors; qualify normalized shape display
without amplitude or independent consistent-mass-norm claims. Thermal printed
linear temperatures,1000K/m gradient and−1/+1W heat reactions pass with actual
STA/CVG completion. Zero printed patch-test differences do not establish exact
internal arithmetic, asymptotic order or universal mesh independence.

Preserve the initial parent comparison failure and all7 native jobs, raw output,
source snapshots, both plans and exact read-only regression fixtures. Clarify
the original E14.7 significant-digit prose separately, without rewriting old
facts or numerical criteria. Full364-test matrix passes in all three runtimes.
When plot preflight observes pressure2, refuse before launching and wait for
normal1; do not reinterpret warning as normal or rerun completed solver cases.


## 2026-11-16 - Close33's defined gates and retain optional preview status

Accept33 from the two separately registered actual numerical references, their
independent raw replay, explicit mode visualization normalization, regression
fixtures and364-test three-environment matrix. Both exact playbook completion
checks PASS. The additional PNG previews remain PENDING at warning pressure2,
with no child/import/manual review claimed. Preserve prepared sources and
preflight proof. Treat those optional previews separately from numbered-task
acceptance; do not manufacture a new sequential blocker or loosen the normal1
heavy-worker guard. Continue34's independent implementation with no heavy
process while pressure is warning.


## 2026-11-16 - Implement34 beside preserved legacy schemas

Use AircraftAssembly1 native/record documents without modifying legacy Project2
or silently importing baked wings. Start with editable box/X-cylinder submodels,
rigid App::Links and independent stable definition/instance UUIDs. Making
independent changes the definition reference while preserving instance identity.
Typed assembly requests share the existing serialized dispatcher; mutations stay
on the GUI/main thread in native transactions. Legacy wing/MCP tools keep scope.

Use aircraftFRD/mm model coordinates and SI mass/tensors. Native prototype BREP
contains numeric localFRD points at identity placement; linkS*R/S*t applies the
aircraft-to-CAD rotation once. Do not combine this with first bakingS into geometry
or reapply an existing wing transform. Preserve the CAD demo proposal and explicit
physical FRD conversion with corner-origin shifts and Ixz sign change.

One input is missing, sourced explicitkg or sourced densitykg/m3; explicit instance
override wins. Uniform solid distribution is an assumption, not measurement.
Missing inputs make full M/CG/I unavailable. Refuse unregistered native solids
rather than display an apparently complete total excluding them. Unit-mass kernel
geometry validation is separate from physical mass and never fills missing data.

Keep requested-prototype tessellation lazy,8entries/8MiB, shared across instances
and mass/pose changes; viewport still triangulates. Bound clearance to explicit
pairs, noting internal kernel threads. Register independent fixtures/tolerances
and normal1/one-process/120s/1GiB sampled stops/512MiB reserve before native data.
Measure the10-instance demo, verify fresh-process save/reopen, and use Terra for
actual visual controls. No flight-ready or hypothetical large-capacity claim.


## 2026-11-16 - Distinguish FreeCAD flag application from environment delivery

The first34 native macro stops before geometry on a false no-bytecode flag.
Do not conclude environment delivery failed from that flag alone. Pinned source
uses isolated Python initialization without enabling environment-option parsing.
Preserve the attempt; record actual env/flag/site/marker in a controlled probe.
Use an owned per-launch PYTHONUSERBASE/.pth hook, never global user-site or bundle
edits; establish actual framework path and vendor integrity rather than assume
zero earlier writes. A macro first-line flag protects its later imports. New
bootstrap registration precedes any native geometry retry; physics/limits unchanged.


## 2026-11-16 - Correct the34 compound audit to exposed APIs

Do not generalize Solid properties to Compound. Actual native02 proves
Compound.CenterOfMass unavailable. Use source-supported Volume and
CenterOfGravity, with equal-density restriction for physicalCG. No direct
aggregate tensor getter is exposed. Use measured valid world Solid central
tensors plus an independently implemented parallel-axis sum checked against
unchanged closed-form answers. Register an explicit capability erratum, preserve
original selection/failed attempt, and never fake disconnected geometry as Solid.
The launch-scoped no-bytecode hook is now observed effective in actual console
processes with delivered env measured separately; GUI bootstrap remains unverified.


## 2026-11-16 - Keep34 native console evidence separate from GUI observations

Native03 actual fixtures/save/reopen/mass/CG/cache/memory checks PASS with
normal1, fresh ownership cleanup, unchanged sources/preferences and vendor seal0.
Record console RSS snapshots with their prior-fixture baseline qualification;
never infer GUI/viewport memory or large-assembly capacity. The scoped startup
hook is actually observed effective in console processes, not yet GUI. Keep
Terra's visible assembly/control review pending when pressure2 blocks launch,
while completing independent regression/artifact work. Do not reopen physics
criteria or promote an unrun GUI check.


## 2026-11-16 - Retain34's GUI session at the locked-desktop boundary

Pressure returned to normal1 and the owned GUI startup actually observed the
launch-scoped no-bytecode marker/flag. This establishes the GUI startup hook,
not visual assembly acceptance. Fresh macOS lock indicators still prevent
window capture. Preserve the completed native03 and382-test matrix, mark34
BLOCKED, and retain the host ready for unlock. Do not start35, bypass the lock,
force-kill a persisted PID, or infer unknown document state. The macro opened
no document; no complete document inventory was queried. Empty-host baseline
memory does not satisfy GUI demo memory. Final preferences/vendor integrity
remain pending until safe closure of the actual owned session.


## 2026-11-16 - Recover34's first GUI attempt and prepare a registered launch

Desktop unlock resolves the old external lock blocker; actual warning pressure2
still blocks opening the assembly or a new GUI workload, including after the
user reports closing unused apps. Preserve the original numerical PASS results.
The raw owned process has no bundleID/CUA surface. CUA instead bound a second
default Start window; Quit occurred before independent ownership verification.
Record the mistake and observed disabled Save/no prompt, without asserting a
complete document inventory or successful assembly UI check. Avoid further
possibly launching getApp calls on an absent surface.

The owned host subsequently exits normally after fresh identity validation.
Retain its closure FAIL observations: changed global preferences and244 added
bytecode caches. Preserve changed private prefs in ignored storage, restore only
from the byte/mode-verified original native03 backup after all hosts are closed,
and move only individually codesign-listed regular added caches outside the
bundle. Final exact preferences and strict seal PASS after this repair; never
rewrite the initial FAIL as a clean first closure.

Prepare a fresh isolated LaunchServices launch using installed documented open
flags and scoped hook. Treat actual registration and effective startup as unrun.
open-W ownership is the launcher, not a GUI Popen process group; no persisted-PID
kills. Require normal1, zero hosts, exact prefs and seal0 before launching; then
verify actualPID/bundle/config/macro/startup marker and CUA surface before binding.
Prompt34 stays BLOCKED, nexteligible34. No pressure threshold is loosened.

The subsequent final preparation snapshot observes normal1; the warning blocker
has cleared. Proceed with registered GUI02 only after another actual normal1
launch preflight. Mark current34 PENDING during that retry, preserving earlier
BLOCKED/failure/recovery observations. No observed future startup is assumed.


## 2026-11-16 - Repair headless App::Link GUI restoration without resetting users

Actual registered GUI02 proves panel mass/edit/reopen but fails visible geometry.
All links haveApp.Visibilitytrue yet GUIVisibilityfalse; original console file
has noGUI XML, while its GUI-edited copy persists the false views. Reject the
tentative default-false hypothesis: pinned DocumentObject source defaultsTRUE.
Pinned Link.finishRestoring omits the base visibility resync for missingGUI XML.
Use source-supported conditional adapter repair only for headless native files,
copying per-link App visibility after restore, keeping prototype definitions
hidden. Preserve normal saved GUI visibility and user-hidden physical instances;
hidden display never removes physical mass. Bound metadata inventory and do not
decompress GUI/geometry XML in the production detection helper.

New GUI FeaturePython prototypes independently need Proxy nonNone to initialize
the default view provider; setProxy0 at creation. Restored GUI02Proxy1 shows this
is not its blank-view cause. Register proof/erratum before new native and actual
GUI checks, preserving original GUI02FAIL. No numerical expected values change.
One new ASCII bytecode addition after GUI02 is retained outside bundle, with
strict seal0 and prefs exact after recovery. Creating process is unknown;
effective late-startup hook does not prove protection before site imports.


## 2026-11-16 - Accept34 from corrected native replay and actual visible controls

Native04 passes unchanged independent numerical gates plus hidden-instance
persistence/mass inclusion. GUI04 atnormal1 renders the headless sample and fresh
GUI creation; actual panel mass/save/reopen and explicit saved-GUI hidden view
preservation pass. Keep numeric fixtures, manual CUA observations, GUI API
readbacks, portable/SYNTHETIC checks and physicalnot_validated distinct. Full384
three-runtime matrix passes on unchanged28-file native source fence.

Accept final preservation only after normal host closure, exact prefs/release
hash/mode checks and strict seal0. Retain the single ASCII addition outside
bundle and keep its original failure/unknown attribution. No no-write or
pre-site suppression claim follows. Earlier GUI02visualFAIL, GUI03resource stop
and GUI01binding ownership failure remain intact. Task34 PASS permits35 after
final archive closure, without a new confirmation.


## 2026-11-16 - Define35's conservative analytic-to-wing reference before solves

Start with an explicit prismatic mathematical wing/planar top interface, not a
claim to map arbitrary aircraft CAD or actual CFD. Use common-refinement overlap
integration of receiver Q4 shape functions, exact two-point Gauss for the chosen
constant patches/linear sections. Partition unity and affine coordinate
reproduction provide force/moment conservation without posthoc force fitting.
Reject unsupported normal/reference/frame/unit/geometry/revision inputs.

FRD→solver R maps(x,y,z)→(y,x,−z), a proper rotation for points/forces/moments.
MirrorY is a separate improper reflection: forces/normals are polar, resultant
moments axial, and source geometry must reflect with a known outward normal.
Use a deterministic single-owner chord cell for a sectional line on a grid edge.
No independent free couples or solid-node rotational CLOAD DOFs are supported.

Predeclare independent pressure/asymmetric/mirrored force+moment answers and
1e−10 mapping/1e−4 native normalized component+L2 gates, with separate1N/1Nm
floors. Native C3D8 fully integrated fixture assesses equilibrium only; no
deflection/stress accuracy follows. Preserve reaction semantics: RFprinted
includes root CLOAD, so physical support is RF−decoded root CLOAD, not rawRF.
Never remove root nodal loads to make an apparent balance pass. Keep mapping,
serialized input and native solver errors separate. Pin runtime/sources/protocol
and review modest pressure-case pilot before other cases; no35data exist yet.


## 2026-11-16 - Bind35 expansion and aggregation to actual accepted provenance

Do not let cached orchestration resource values alone authorize expansion.
Replayed accepted case/spec ID/fingerprint/native monitor/source hashes must
match the run summary and frozen source/runner bytes. Pilot expansion additionally
requires the current registered cohort and pressure-case identity; three-case
aggregation requires one matching historical plan/source/runtime/policy cohort.
Preserve primary errors when final source/pressure/disk/cleanup/monitor queries
fail; force failure and retain the final record rather than mask the cause.
These fixes and targeted SYNTHETIC tests precede all35native data. Independent
method/RF review reports no remaining physics blocker. Register chosen sources
and criteria before the native pilot, with no numerical target adjustment.


## 2026-11-16 - Accept35's separate mapping and native equilibrium evidence

Accept the three first-pass native cases under the committed source fence and
unchanged protocol. Source→mapped and serialized input conservation pass before
native corrected-support equilibrium; none substitutes for another. Keep rawRF,
root-applied CLOAD and corrected support separate, including nonzero clamped
loads. Pressure-pilot resource/cleanup admission precedes expansion. Preserve all
captures/raw fields/process evidence and historical source bytes.

Final figure QA passes after presentation-only header/tick spacing fixes. Retain
the failed layouts and their producers; no numerical rerun or relaxed criterion
is warranted by those style changes. Static PNG inspection is a manual artifact
check, not native GUI acceptance. The complete412-test three-runtime matrix
passes, with actual-data replay distinct from SYNTHETIC execution fixtures.

This acceptance establishes one-way equilibrium on the affine rectangular-wing
reference. It does not establish actual CFD/CAD coupling, structural accuracy,
material allowables, aeroelasticity, flutter or physical validity. Full C3D8
bending stiffness limitations remain explicit. Exact release/preferences and
strict vendor seal pass. Continue36 after the bounded archive is finalized.


## 2026-11-16 - Bound36 to explicit algebra and local source-axis derivatives

Existing captured adapters produce no dedicated verified stability derivatives.
Do not promote a wake-iteration CL comparison, isolated airfoil moment or a
source-level untested solver flag into aircraft static/dynamic stability.
Use sourced coefficient inputs and a host-independent bounded calculator.

Support wing loading, steady level force/power feasibility and local fixed-
control longitudinal CG sensitivity; do not call force balance pitch trim.
Require all actual method dependencies and show missing inputs without guessed
values. Aircraft CLmax requires explicit justification and a separate flow
envelope; never infer it from unconverged/isolated airfoil data. Refuse numerical
extrapolation and invalid units/frames/provenance. Persist canonical inputs and
replayable outputs; dependency-specific fingerprints invalidate affected studies.

Use MIT's documented B747 numerical derivatives only in its equilibrium stability
axes, with sourceCG as declared coordinate origin. Absolute MAC-LE CG and
fuselage-to-stability incidence are absent and remain unknown. Use body/stability
CZ derivative rather than silently replacing it with negative CL_alpha. A pure
aft reference shift obeys Cm_alpha,new=Cm_alpha,ref−delta_h*CZ_alpha. Do not
re-trim or claim flight/dynamic/control/flutter validity from this relation.

Capture source bytes before calculation and compare again before publishing the
completion record. Interrupted/drifting writes have no accepted record. Require
declared geometry snapshot digests and label input freshness narrowly as
current_declared_inputs; this calculator has no live CAD observer or implied
native geometry validation. Preserve missing/out-of-envelope states in saved
output. An optional explicit CLmax also invalidates/bounds level power results.


## 2026-11-16 - Accept36's reproducible bounded subset

Accept actual saved/replayed mathematical force/power and documented MIT local
static-reference cases after independent1e−12 arithmetic comparisons,17focused
checks and the429-test three-runtime matrix pass. Preserve missing CLmax and
unrelated B747 performance data as missing, with out-of-envelope predictions
withheld. Actual current-input inspection demonstrates selective invalidation;
an unchanged missing study never becomes available because its fingerprint is
current. Fixed-source derivative translations do not update with unrelated
performance atmosphere changes.

Keep arithmetic/source review, actual public local calculation, portable tests,
native integrations and physical checks separate. No native solver or GUI gate
is implied by this task. Source/release/preferences and strict vendor seal pass.
Finalize bounded archive, then proceed37 without selecting an engine family
or inventing operational parameters.


## 2026-11-16 - Keep37 a recipe-based static display branch

The user has not selected an engine family; record UNRESOLVED. Use deliberately
illustrative casing/shaft/hub/patterned vanes, no operating or material-performance
inputs. Extend the existing assembly sleeve submodel and reuse the mechanical
sketch/revolution graph; no independent geometry engine. Pattern identity derives
from stable assembly/ordinal IDs, not native object names or list offsets.

Missing mass inputs remain unavailable; test numerical mass only with explicitly
chosen verification density. Derived inspection copies are separate from source
engineering placements/mass. Reuse verified mesh validation/publication plus
explicit demonstration print-profile checks. Native acceptance precedes actual
Terra UI checks; keep those and physical/operational validation distinct.

Use the explicit proper half-turn profile orientation for X sleeves while leaving
the old defaultZ recipe unchanged. Register and validate every owned parameter,
sketch and revolution dependency; reject each dependency's Invalid/Error state,
not just a prototype's cached Shape. Guard shared-harness final queries and record
native PID/launch immediately so metadata errors cannot erase a real launch or
skip the vendor audit. These fixes and portable negative fixtures precede37native
data. Normal pressure1 and source-frozen plan remain required before launch.


## 2026-11-17 - Correct37's observed revolution-angle API representation

Retain both failed native attempts. The production dispatcher correctly masks
arbitrary exceptions; the authorized disposable fixture now retains exact handler
causes without rerunning a command inside an attempt. Actual native02 proves
Revolution.Angle returns float, so compare its degree value directly rather than
assuming Length-style Quantity.Value. Keep all preregistered geometry/clearance
targets and limits. Observe the successful type/value explicitly on the retry;
do not claim the failed display was accepted or manufacture an unobserved value.

For observed preflight1→phase2 fluctuations, permit only bounded idle deferral:
up to30s at driver/phase admission, read actual flags throughout, launch only on
observed1 and refuse unknown/critical/nonrecovering flags. Keep native time/memory
and numerical limits; phase wait counts in phase elapsed. Never infer normality
from a delay. Preserve original rawFAIL/no-launch records and classify subsequent
resource blocks explicitly. No user confirmation substitutes for the actual flag.

Actual native06 resolves the binding mismatch: the installed getter returns
leading-dot local paths, while source setters use unprefixed paths. Expect those
exact observed named targets and exact existing parameter expressions; require
exactly three rows so duplicate/extra rows cannot be silently discarded. Do not
add speculative indexed-path normalization. Preserve the failed observation and
the independently verified source API facts. Geometry/tolerance gates are unchanged.


## 2026-11-17 - Accept37 as a static display and digital export

Accept the editable recipe-based display after final native09, all447 tests in
three runtimes, static checks and actual Terra UI creation/edit/save/reopen/export/
exploded observations pass. Preserve the earlier failed attempts and GUI01's
unverified exploded click. Manual screenshots were inspected but not retained;
do not present them as saved-image evidence. The final fresh GUI export receipt
matches its actual3MF SHA and has576facets/64×64×40mm bounds.

Pause model actions at actualpressure2; the user's memory cleanup is not itself
admission, and work resumes only after observed1. Each closed GUI session reports
one unlisted ASCII cache addition. Preserve exact bytes/mode outside the bundle,
remove only the reported addition after membership/host-absence checks, and verify
unchanged manifest plus strict seal0. Creator is unknown; observed startup flag
does not establish general/pre-site cache suppression. Preferences/release/source
preservation are separate checks and pass.

Engine family remains UNRESOLVED and default mass remains unavailable. This
acceptance establishes no operating RPM, ratings, material allowables, fatigue
life, physical fit or manufacturing validity. Prompt38 must obtain the user's
family/intended use; only independent requirements/interface work may proceed
while that dependent branch is blocked. No family is selected implicitly.


## 2026-11-17 - Keep38 blocked on the actual engine choice

Prompt38/page43 explicitly requires asking for the missing family and intended
use. Ask those focused questions once and preserve the unresolved selection while
waiting. This does not reopen authorization for the sequential work. Do not infer
a gas turbine from the display, choose a family from installed solvers or treat
the question UI's default option as an answer.

Implement only the independent strict selection/report boundary and requirements
documentation. Both nullable choices and their provenance are explicit; even a
complete selection remains blocked pending a narrow method/reference/data gate.
No engine adapter is registered and no numerical prediction can be produced by
this interface. Existing accepted aero/structural adapters and supplied-power
arithmetic are not accepted engine simulation. Review units and actual dependencies
only for the selected method, without promoting upstream source capabilities.

The family-specific analysis, sources, typed numerical contract, validation case,
resource budget and backlog are unresolved inputs, not decisions made here.
Eight focused checks pass in all3runtimes, the import-boundary check and3-file
static checks pass, and original preferences/release/source preservation plus
strict seal0 pass. These independent checks do not complete prompt38's selection
gate. Keep38 BLOCKED and39 pending until required inputs arrive.


## 2026-11-17 - Record the actual gas-turbine family without choosing its use

The user explicitly selects gas turbine. Preserve that choice/provenance and the
earlier unresolved snapshots; clear only the family selection blocker. Intended
use remains missing and is asked separately. Do not infer aircraft engine type,
design point, reference/learning use or existing-engine identity from the family.

Prepare independent primary-source requirements research and one conditional
ideal Brayton power-cycle reference proposal. Its constructed mathematical
constants/expected arithmetic are not published measurements, operating conditions
or material/engine limits. Separate power-cycle expansion from an aircraft nozzle
and shaft-turbine balance. Keep the proposed method/numerical contract/pilot
unselected and unrun until intended use establishes the applicable first question.
No engine worker/model is implemented or installed by this continuation.

Keep later map-based performance, component flow, thermal loading, structural life
and rotor dynamics separate with method-specific data/reference gates. Do not
require those advanced inputs for unrelated ideal algebra, or invent them to
enable a real-engine model. Current accepted adapters remain outside engine
physics validation. Update present project summaries, leaving historical display
acceptance/models/archives exact. Prompt38 remains BLOCKED only on its remaining
required selection and subsequent scope;39 remains pending.


## 2026-11-17 - Use delegated choices for the educational gas-turbine scope

The user explicitly says "choose this things yourself". Choose learning/reference
use and an ideal constant-cp Brayton power cycle under that delegation, preserving
the original gas-turbine answer and earlier incomplete snapshots. This supplies
the missing scope choice without inventing engine operating data or user words.

Accept38's requirements/contract gate after typed mathematical input/output
validation and the constructed exact-reference/public CLI checks pass. The model
implements ideal algebra only. Its states are not aircraft engine stations and its
synthetic constants are not material/hardware limits. Keep the resource pilot
prospective/unrun at warning2, and advanced data-dependent engine branches BLOCKED.
No real-engine worker or operating/physical qualification is established.

Page44 explicitly makes39 independent of38, with36 as prerequisite. Earlier
blanket wording holding39 was an overly restrictive interpretation; correct the
current dependency without rewriting historical observations. Continue39 after
this bounded gate, and resolve future routine choices autonomously within scope.


## 2026-11-17 - Scope39 to actual conditional preliminary calculations

Use existing release-wing parameters and the benchmarked36 algebra for a modest
span-only study. Explicitly assign the same analytic coefficient model per
configuration; do not imply it predicts aerodynamic coefficient changes or that
the illustrative weight/atmosphere are measured aircraft data. New native BREP
rebuilds, pitch trim, CLmax/physical stall and flight validity remain outside this
profile. Every actual mathematical output binds a distinct candidate geometry
revision and complete fixed-input/source context.

Use serial lightweight standard-library child processes with retained manifests,
outputs and independent saved-case replay. Count invalid/cancelled attempts and
cumulative active time against user-set budgets; resume cannot reset them. Bound
cleanup separately and retain failed/unavailable points. Larger studies need
compatible observed cost first, with a hard16case ceiling. No remote policy or
automatic active-design replacement exists. Cache only exact compatible inputs
and implementation; refuse stale sources and tampered output/geometry/job records.

Accept39 after actual public cancellation/resume, exact duplicate cache reuse,
invalid-point retention and independent saved-output checks pass with the479-test
three-runtime matrix and preservation/seal checks. Active time includes cancelled
attempts, not whole-system/native solver capacity. Continue40 with direct discrete
optimization; no actual multidisciplinary coupling justifies another dependency.


## 2026-11-17 - Use bounded discrete optimization for40

The selected benchmark is deterministic declared preliminary algebra with one
span variable, not a coupled multidisciplinary model. Choose standard-library
constrained enumeration and no new optimization dependency. Save the independent
active-constraint quadratic proof before actual design calculations. Preserve
every pilot/grid point, explicitly fix required lift and enforce power/wing-loading
and propulsion margins. No gradient/convergence assertion is needed for a small
explicit grid. Re-evaluate the winner in a fresh study and compare a separate
50digit Decimal formula; report only best feasible evaluated grid candidate.

Accept40 after the known-answer proof precedes the actual wing example and its
1000mm grid winner passes a fresh calculation plus independent Decimal comparison.
Keep all infeasible points and all15analysis attempts; no source geometry is
replaced. The continuous analytic comparison is not a new selected CAD design or
evidence of a global aircraft optimum. Continue41 with optional advanced engine
physics omitted from the release's operating capability claims.

## 2026-11-17 - Package0.2 locally with explicit ownership and limits

Choose a deterministic, allowlisted workbench ZIP with companion stdlib CLIs and
generated examples; keep the native FreeCAD host and optional workers external.
Support the existing development symlink and standalone addon layout. Version
metadata comes from the project package rather than a stale assistant-client
constant. Installation refuses existing targets, and removal verifies every owned
file before deletion. No dependency starts merely because the addon imports.

No project license or public contact is established. Use documented UNLICENSED
metadata and official no-maintainer placeholder, explicitly identified as such;
this private local artifact grants no external redistribution permission. Record
the actual payload/notices and unresolved external terms rather than inventing a
blanket license clearance. No app/installer signing or notarization is performed.

Use an existing, versioned owned FREECAD_USER_DATA plus separate HOME, config and
launch-only Python userbase for native package checks; verify actual imported
module and data paths inside the host. The clean profile is not a clean second
machine. Native older-project migration uses common commands and fresh Save As;
the standalone JSON migration never edits an FCStd sidecar alone. Preserve all
original fixture bytes and unsupported-newer-schema refusal. Measure baseline
memory while its native document is open. Manual GUI and physical validation stay
separate from native console/API and portable tests.

The41 first native wing attempt exceeds the selected512MiB engine-sized stop
while actual system pressure remains1. Retain that failed resource attempt and
prospectively restore the shared native harness's1GiB limit for a fresh run,
consistent with previous ordinary-wing measurements. This changes a measurement
budget, not geometry, physical acceptance, normal-pressure admission or package
bytes; larger workloads remain unsupported and monitored termination remains.

Accept41's specified local package/instructions/inventory gate after actual
isolated installed-host checks pass. The first stopped attempt remains FAIL and
the1GiB prospective retry is distinct. Neither a second Mac nor manual GUI is
inferred from console tests. Carry the locked-then-user-unlocked desktop to42's
actual visual follow-up; retain unresolved public redistribution/signing and
physical qualification as explicit limits rather than inventing permission/data.

## 2026-11-17 - Fix installed runtime entrypoints during42 audit

The41 core package gate did not prove its optional panels could locate external
native/MCP runtimes. Actual code review identifies absent checkout-relative
entrypoints; treat them as in-scope defects. Ship project-owned terminal build/shim
and MCP server/guide sources, and accept explicit absolute AWB_TERMINAL_DIRECTORY
and AWB_MCP_PYTHON settings. Preserve hash/Qt/architecture checks and use the
installed server/code, not a source-checkout replacement. No external runtime or
SDK is redistributed or silently built. Bump local patch version0.2.1 while
retaining accepted0.2.0 bytes and historical records. Verify with actual installed
panels under Terra after portable checks and source freeze.

Retain the0.2.1 partial manual workflow as observed PASS for its individual steps,
with unrun later steps and real resource/binding interruption visible. It is not
evidence of a CAD crash. After verified closure, fix the code-proven completed-
render freshness defect and version0.2.2. Continue observing canonical revision
metadata after completion, without repeated tessellation/image loading or CAD
mutations. A fresh GUI continuation must prove the actual completed-preview label
changes after an edit; historical mocked freshness checks cannot supply that pass.

## 2026-11-17 - Accept bounded final local0.2.2 checkpoint

Accept42 after actual installed workflow, independently read native/export
outputs, rollback/history/recovery/reopen, real terminal/model-list connection,
completed render stale warning and separate actual renderer cancellation pass.
Preserve the manual Stop timing attempt, pruned-cache preflight, native-plan
commit timing note and both GUI raw statuses. Local release is not publication.

The fresh monitored educational CLI clears38's formerly unrun modest reference
pilot only. Advanced real-engine physics stays data-blocked; actual3D CFD steady/
golden failures remain FAIL. Numerical references/assigned-coefficient sweeps and
structural patch tests establish no physical qualification. Explicitly defer
printer/material/fit, flight/engine qualification, public licensing/signing and
second-Mac testing. No further numbered playbook prompt exists.

## 2026-11-17 - Start CFM56-7B reference model under new user authorization

Choose a commercial turbofan reference with public nominal envelope and stage
architecture, using remaining-choice delegation. Build an original schematic
cutaway as a standalone native project, rather than inventing inaccessible
production blade geometry or changing accepted release artifacts. Keep profiles/
stations/walls/twist/clearances and non-fan repeat counts explicitly estimated.
Use native persisted features/expressions with no custom proxy needed to reopen.
This authorizes CAD creation/inspection/export only, with no physical manufacture,
engine operating analysis, public upload or new qualification claim.

Native model01 construction/reopen/export and first actual viewport artifact
complete. Retain the initial GUI appearance API failure and its correction;
do not promote a tool-interrupted camera/manual check. Respect the user's possible
live interaction by leaving the displayed model open and ending app automation.
Do not restore/delete vendor-generated cache files while any host is live; no
final closed-host integrity claim is made for the handed-off viewing session.


## 2026-11-17 - Replace the primary AeroWorkbench interface

The user's complete UI redesign request authorizes changing the default workbench
layout and removing old presentation code. Choose a light white/slate workspace
with a blue action accent, compact top bar, grouped components left and inspector
right. Keep creation, edit, history, save/open and export direct; assistant and
terminal open on demand. Research/recovery tools remain available under Advanced.
Remove debug/version/raw-command-result content from the default panel, retaining
backend APIs and historical evidence. Native component navigation uses regular
widgets, not the host item-view classes affected by the recorded accessibility
issue. Keep host lifecycle, transactions and typed wing sessions intact.

Add bounded native editing and independently reimported STEP export for the
standalone CFM56 schematic reference. The assistant remains limited to managed
AeroWorkbench projects, with that context limit visible; no invented engine
assistant tool. No qualification or production-geometry claim is added. Use0.3.0
for this interface revision and preserve accepted0.2.2 artifacts/tag unchanged.

GUI01's startup resource stop is observed, not a UI pass. For continuation, delay
workspace chrome replacement until host activation returns and leave native
macOS menu ownership unchanged. Permit up to30s idle startup at warning2 only,
with no model work until a fresh normal1 measurement. Retain one-heavy/1GiB sampled
RSS/600s session bounds and stop non-normal pressure during model work. This is a
new prospective UI-run policy, not a retrospective change to old acceptance.


UI continuation uses exact installed e140bd89c source for viewer background/camera,
overlay proxies and mdiAreaTabBar. Apply the light viewport locally and restore
preference-derived native backgrounds on workbench exit without persisting new
view preferences. Restore native palettes, chrome visibility, overlay bounds,
shortcuts and layout too. Native model geometry is unaffected by these choices.
A dedicated persistent checkout launcher opens the modern workspace without test
polling/timeouts, global preference replacement or automatic project saves.

Retain the existing managed SaveAs/redo metadata guard and explain its recovery
in the UI; do not erase history to make a test pass. The reference restoration
check uses measured1e-7mm/deg absolute tolerance after the observed2e-13mm native
quantity round trip. It does not relax stale-input equality or geometric checks.
GUI04/06 could not leave warning2 within30s; prospectively allow90s idle startup
at warning2 only, bounded by the same1GiB/600s limits. Fresh normal1 remains
required before any model work. This does not relabel earlier blocked runs.


## 2026-11-17 - Preserve UI01 for user restart

The user is restarting the Mac, so stop native launches and save a source
checkpoint. Keep UI01 acceptance pending. GUI09 proved the clean viewport and
new navigator context guards, while actual images still exposed blank spin
fields and clipped names. Use plain line edits with explicit units/shared strict
domain validation and elided component labels with full tooltips/accessibility
names. These latest presentation corrections require fresh native verification;
never promote them from implementation/Ruff to an observed visual pass. Preserve
all intermediate failures/resource blocks and the accepted0.2.2 release.
