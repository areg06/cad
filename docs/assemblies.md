# Aircraft assemblies, mass and balance (prompt34)

Status: **BLOCKED on manual GUI verification while macOS is locked**.
Prerequisite33 PASS is committed804ac8a. Native independent fixtures, native
save/reopen and console demo memory checks pass. All382 portable tests pass in
three environments. The visual controls, GUI demo memory and post-quit
preservation checks remain pending; next eligible prompt is34.

## Model, identities and frames

`AircraftAssembly` schema1 is separate from unchanged legacy `Project` schema2.
Definitions contain editable box/cylinder parameters; physical instances have
their own UUIDs, roles and rigid poses and reference a definition UUID. Editing
a shared definition affects its instances. Making independent creates a new
definition while preserving the instance identity/pose. Both persist in native
metadata and the `.awb-assembly.json` pair. Existing wing/MCP tools retain
their legacy model scope; new assembly requests use the shared dispatcher/panel.
This initial profile supports primitives, not arbitrary imported or baked wings.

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
