# Aircraft assemblies, mass and balance (prompt34)

Status: **PENDING native save/reopen, visual and memory evidence**.
Prerequisite33 PASS is committed804ac8a. Portable independent fixtures pass;
no native34 assembly process has run at this registration checkpoint.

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

Console/API and Terra visual/control checks remain separately UNRUN here.
Native execution requires normal pressure1, one process,120s/1GiB sampled stops,
512MiB reserve, pinned sources/host and fresh process cleanup. Record actual
demo RSS/footprint at creation/save/tessellation and fresh-process reopen;
do not infer large-assembly capacity. Preserve release source files, global
preferences and vendor seal. Query-free percentage does not replace normal1.
