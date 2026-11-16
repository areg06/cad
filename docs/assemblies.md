# Aircraft assemblies, mass and balance (prompt34)

Status: **PASS** — independent native fixtures and actual GUI checks complete.
Prerequisite33 PASS is committed804ac8a. Native independent fixtures, native
save/reopen and console demo memory checks pass. All384 portable tests pass in
three environments. Actual visual controls, GUI demo memory and post-quit
verification pass, with recorded bytecode repair before the final vendor check.
Next eligible prompt is35. Earlier failures below remain historical evidence.

## Model, identities and frames

`AircraftAssembly` schema1 is separate from unchanged legacy `Project` schema2.
Definitions initially contain editable box/cylinder parameters; physical instances have
their own UUIDs, roles and rigid poses and reference a definition UUID. Editing
a shared definition affects its instances. Making independent creates a new
definition while preserving the instance identity/pose. Both persist in native
metadata and the `.awb-assembly.json` pair. Existing wing/MCP tools retain
their legacy model scope; new assembly requests use the shared dispatcher/panel.
This initial profile supports primitives, not arbitrary imported or baked wings.
Prompt37 adds an X-axis sleeve backed by the existing mechanical sketch/revolution
recipe, with annular volume/CG/inertia and explicit owned-feature validation.
The generic editor shows length/outer radius/inner radius for this kind. The
[static display branch](engine-display.md) adds its separate native checks;
prompt34's original acceptance does not imply it tested this later extension.

Domain coordinates are aircraft FRD (Xforward/Yright/Zdown), mm and degrees;
active pose is Rz(yaw)Ry(pitch)Rx(roll). Boxes occupy0..L/0..W/0..H;
cylinders run along local+X0..L with Y/Z centered. Native prototypes use numeric
localFRD coordinates and identity placement. Each link applies
`pCAD=S*(R*qLocal+t)`, S=diag(1,−1,−1), exactly once: rotationS·R, translationS·t.
S is not first baked into these prototypes. Scale/ScaleVector remain1/(1,1,1),
LinkTransform false. Existing project-placed wing BREP is never double-placed.

## Mass and independent checks

Each mass input contains one mode: sourced explicitkg, sourced densitykg/m³,
or missing. An explicit instance override wins over its definition. Appearance
cannot supply mass/density. Explicit mass assumes uniform supported-solid
distribution; it does not establish measured CG/inertia. Missing values list
affected instances and leave full mass/CG/inertia **UNAVAILABLE**, with a labeled
known subtotal. Hidden instances remain physical; unregistered native solids
are refused rather than silently assigned zero or discarded.

Calculations use SI: c=R·cLocal+t, IWorld,CG=R·ILocal,CG·Rᵀ,
M=Σm, C=Σm·c/M, ICG=Σ[IWorld,CG+m((d·d)Id−d·dᵀ)], d=c−C.
Off-diagonal terms are negative raw product integrals. Central and origin
tensors are distinct, inkg·m². Symmetry/PSD second moments are checked.
Sources, hand derivations, expected values and tolerances are in the
[registered bundle](../benchmarks/assembly/README.md).

The two-point fixture2kg@(1,0,0)m,3kg@(0,2,0)m gives M5kg, CG(.4,1.2,0)m,
ICG=[[4.8,2.4,0],[2.4,1.2,0],[0,0,6]]kg·m². Two0.1m uniform cubes add
(1/120)Id. A20×40×60mm corner box at density250 with non-right-angle yaw
checks nonzero local CG, rotation, translation and both tensor origins.
Native verification uses kernel volume/CenterOfGravity of a common-density
two-box compound. Its tensor uses measured per-Solid central tensors and an
independent parallel-axis sum; Compound exposes no aggregate tensor getter.
Geometric unit-mass audits never supply a missing physical component mass.

## Native operation, persistence and resource scope

The panel and typed command service create/inspect/edit assemblies, make an
instance independent, save/open, check one pair and request one prototype mesh.
Main-thread mutations use native transactions and revision fences. UUIDs/link
targets, parameters, rigid poses, valid solids and analytic geometry properties
are checked. A native `.FCStd` and its JSON record are SHA256 paired; mismatched,
foreign or future records are preserved/refused. SaveAs preserves the source pair.

Clearance reports actual kernel distance/common volume and tolerance for one
explicit pair, not an automatic large scan.100mm cubes at X110/100/90mm give
distance10/0/0mm and intersection0/0/100000mm³. The kernel may use internal
threads; one process is not a single-thread claim. Explicit MeshPart builds are
lazy per prototype with an8-entry/8MiB immutable cache, shared across instances
and mass/pose changes. Native viewport triangulation is separate and still occurs.

The illustrative demo has7 definitions/10 instances: named wings, tails,
fuselage, engines and payloads, shared definitions, an independent clone and a
missing sensor mass. Known subtotal1.55kg is not a complete aircraft mass.
The original CAD proposal and explicit physical FRD origin/tensor conversion
are retained. All dimensions/masses are assumptions, not flight qualification.

Console/API checks have now run; Terra visual/control checks remain unrun.
Native execution requires normal pressure1, one process,120s/1GiB sampled stops,
512MiB reserve, pinned sources/host and fresh process cleanup. Record actual
demo RSS/footprint at creation/save/tessellation and fresh-process reopen;
do not infer large-assembly capacity. Preserve release source files, global
preferences and vendor seal. Query-free percentage does not replace normal1.


## Observed native console results

Native03 bootstrap/create/fresh-reopen checks PASS. Independent mass/CG/inertia
fixtures, rotated placement and three clearance states pass using the corrected
exposed APIs. Source/owned-process cleanup, preferences and strict vendor seal
pass. All earlier failures remain retained; no numerical tolerance changed.

The illustrative demo's console RSS rises from115,408,896B to116,146,176B at
creation/save, then119,914,496B after the first explicit mesh. This process had
run earlier small fixtures; the delta is not isolated model allocation. The
requested prototype is684B/12facets/8points; the other wing shares its cache,
with no second mesh build. GUI/viewport memory remains unmeasured here.

Fresh-process native reopen preserves IDs, transforms and editable definitions.
Actual sensor/shared-engine/independent-engine mass edits give1.565/1.585/1.605kg
and independently expected CG changes. Edited SaveAs/reopen agrees, while the
source pair remains unchanged. See [actual native summary](evidence/prompt34-native-summary.json).
After the initial pressure2 launch refusal, pressure returned to normal1 and
Terra launched an owned GUI host with the temporary accessibility profile.
The scoped startup hook was observed effective in the GUI too. macOS remained
locked, so Terra could not inspect the native window. The startup macro opened
no document; the full document inventory was not queried. The empty-host
baseline is not demo/viewport memory. See the separate
[GUI observations](evidence/prompt34-gui-01/initial-observation.json) and
[fresh lock check](evidence/prompt34-gui-01/lock-followup.json).

Unlock the desktop to finish visual assembly inspection, the missing-mass and
mass-edit controls, SaveAs/reopen through the panel, actual GUI demo memory,
and safe owned-host closure with final preference/vendor checks. The retained
native03 baseline pair is copied under `tmp/prompt34/gui-01`; edit only that
working copy. Never signal a host solely from its recorded PID or discard
unknown user documents. The original native attempts and matched model files
are retained in the [example archive](../examples/aircraft-assembly/README.md).

## Unlocked continuation and recovery

The desktop subsequently unlocked, but fresh pressure measurements remain2,
including after the user closed unused apps. No assembly workload was started.
The raw owned host is a regular macOS application with no bundle identifier;
CUA inventory exposes no corresponding application/window. CUA `getApp` bound a
second default Start window with Model/property views instead of the isolated
profile. Terra issued Quit before independently establishing that binding's
ownership. Save was disabled and no save prompt appeared; complete document
inventory was not queried. This is an ownership-check failure, not assembly GUI
acceptance. Do not repeat an auto-launching binding call on an absent surface.

The original owned host then exited normally on a revalidated
NSRunningApplication terminate request; its command session returned0 and fresh
queries found no matching host. Strict closure initially failed on244 added
bytecode caches and the global preferences hash changed. Both observations are
preserved. Only the individually listed regular `__pycache__/*.pyc` additions
were retained outside the bundle; no sealed resource/signature/security setting
was edited. Exact verified original preferences were restored after preserving
the changed private configuration in an ignored directory. Strict deep seal now
passes and preference hash/mode match the original. See
[recovery evidence](evidence/prompt34-gui-01/baseline-recovery.json).

A fresh [registered GUI launch plan](evidence/prompt34-gui-02/launch-plan.json)
and verified working pair are prepared, **not launched**. Installed `open -h`
documents `-W/-n/--env/-a/--args`; the new plan supplies the scoped hook and
isolated profile through LaunchServices. Actual bundle registration, effective
startup flag and CUA binding must be verified before opening any model. `open -W`
owns the launcher lifetime, not the LaunchServices GUI child/process group.
Normal pressure1 and zero matching hosts are required before launch. Visual
controls, panel SaveAs/reopen and demo GUI memory remain unrun; no repeat of the
already passing numerical suites is needed unless source changes.

The final preparation check subsequently observes normal pressure1. The next
registered attempt is eligible after its fresh launch preflight; it remains
unrun at this checkpoint. A prior warning measurement or this normal snapshot
must not substitute for the actual prelaunch check.

Registered GUI02 successfully verified panel editing and SaveAs/reopen, but its
viewport remained blank: link App.Visibility was true while GUI visibility was
false. Pinned source identifies the link restore path skipping the generic
visibility resync when no `GuiDocument.xml` exists. The adapter now distinguishes
that case and restores each physical link view from its saved app visibility.
Normal GUI saves retain their explicit view state; hidden instances still carry
mass. New GUI-created FeaturePython prototypes also initialize the supported
default view provider. Original GUI02 failure and its XML evidence remain intact.
See the [registered erratum](../benchmarks/assembly/native-view-restore-erratum.json).
Native04 and a new actual visual check must pass before task34 advances.

## Final accepted observation

Native04 repeats all unchanged numerical fixtures and adds headless visibility
and hidden-instance persistence/mass-inclusion checks. Actual registered GUI04
now displays the aircraft when opening the headless sample; fresh GUI creation
also renders the colored wing, tail, fuselage and twin engines. Read-only GUI
inspection finds ten visible physical links and seven hidden definitions.

The panel initially reports missing sensor mass and known1.55kg. Entering a
sourced illustrative0.015kg gives1.565kg and CG_FRD
(16.29392971246007,0,−7.412140575079861)mm. SaveAs/reopen retains the inputs,
identities and revision1. Explicitly hiding one link, saving and reopening a
GUI document preserves nine visible/one hidden while physical mass stays1.565kg.
Both saved pairs are retained in the
[completion archive](../examples/aircraft-assembly/completion/README.md).

Actual GUI RSS startup/opened/edited is314416/280080/306928KiB. These are point
snapshots, not an isolated allocation delta, measured peak or aggregate memory
budget; pressure was normal1 during accepted work. CUA screenshots were inspected
manually; no image file was saved. Tests are separate:384 portable checks in each
of developer3.13.0, embedded3.13.18 and worker3.13.0, plus scoped Python3.10/Ruff
checks, all PASS. No product source changed after native04.

The host closed normally. A single added ASCII bytecode file was preserved
outside the bundle; its creating process remains unknown. Exact original
preferences/release pair and strict deep vendor seal0 pass after all checks.
This preserves the actual earlier failures instead of claiming a no-write run.
See [final acceptance](evidence/prompt34-acceptance.json). The design and uniform
mass distributions remain illustrative, physically unvalidated and bounded to
supported primitives; these observations establish no larger-assembly capacity.
