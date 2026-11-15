# Units, frames and project schemas

## External boundary and internal units

Project JSON must declare `units: {length: "mm", angle: "deg"}` and the two frame
identifiers. Missing declarations, unknown fields, wrong dimensions, unsupported
schema versions, duplicate JSON keys, NaN and infinities are rejected. All
geometry/component translations are in millimeters; public angles are degrees.
Bare internal dataclass constructors follow their unit-suffixed field names;
external transports must pass through validated, unit-declared contracts.

`convert(value, source, target)` supports mm/m and deg/rad explicitly. Physics
adapters must convert length to meters and angles to radians and declare SI
inputs/outputs. Solver axes and reference quantities are specified separately
by each adapter; no solver-frame transform is assumed before its conventions
are selected.

## Right-handed coordinate frames

Aircraft (`aircraft_frd`): X forward, Y right, Z down. CAD (`cad_flu`): X forward,
Y left, Z up. Both have the same origin. The matrix aircraft-to-CAD is
`diag(1, -1, -1)`, a proper rotation with determinant +1; its inverse is itself.
This matrix applies to positions, displacements, forces and moments about that
common origin. It does not change units. A moment about a different origin must
include the lever-arm cross force term in a future load adapter.

Positive active aircraft rotations follow the right-hand rule: roll about X
moves the right wing down; pitch about Y moves the nose up; yaw about Z moves
the nose right. `Transform` maps component-local to aircraft-project coordinates
using column vectors: `p_project = Rz(yaw) Ry(pitch) Rx(roll) p_local + translation`.
Inverse application subtracts translation and multiplies by the transpose.
Translations are expressed in project aircraft axes. Convert to CAD after this
component placement. Positive CAD rotations also follow its own right-hand axes;
do not reuse aircraft pitch/yaw signs without the frame rotation.

Positive aircraft forces point forward/right/down; positive moments have the
roll/pitch/yaw senses above. Use newtons and newton-meters in physics adapters.
For aligned forward motion, upward lift has negative Fz and rearward drag has
negative Fx. These are sign conventions, not an aerodynamic model.

## Identity, revisions and serialization

Frozen dataclasses represent projects, wing components, wing parameters,
component transforms, geometry revisions, view settings and analysis references.
Stable identifiers are canonical UUID strings, preserved through JSON round trips
and independent of display names. Geometry has its own UUID and nonnegative
integer revision number. View changes do not change geometry identity/number.
Analysis references record source project/revision IDs, a method label and an
opaque result URI; they do not assert results exist. A revision-ID mismatch makes
the reference stale. Cross-project references and duplicate component/reference
IDs are rejected. Prompt 06 implements the restored-snapshot revision policy in
[transactional editing](transactional-editing.md). Prompt 07 defines normalized
airfoil aft/up coordinates `(u,v)` separately from dimensions; at chord c the
section adapter maps these to CAD `(-c*u,0,c*v)`. Nominal chord references and
small cambered-section normal-offset overshoots are documented in [airfoils](airfoils.md).

Schemas 1 and 2 require every defined field and reject unknown fields. JSON
serialization is deterministic, uses no pickle, and preserves the complete
snapshot. Prompt 10 implements linked persistence. Prompt 12 introduces schema 2
for explicit mechanical recipe variants; existing schema-1 wing projects retain
their version until adding a recipe. Future versions reject. Recipe coordinates,
dimensional limits and supported transformations are documented in
[mechanical recipes](mechanical-recipes.md).

## Supported numeric ranges and tolerances

- Wing span and each chord: 1 to 100,000 mm; span means full left-to-right span.
- Sweep: -60 to +60 degrees; dihedral: -45 to +45; tip twist: -30 to +30.
- Initial wing airfoil identifier: NACA 0012 only. Normalized profile generation
  and import are implemented in prompt 07.
- Component Euler angles: -360 to +360 degrees. Translation: any finite value.
- View zoom: 1e-6 to 1e6. Revision numbers: integers from 0 through 2^63-1.

These are initial software input limits, not a validated geometry envelope or
operational aircraft limits. Future loft checks can reject geometry within them.
Round-trip coordinate tests use 1e-9 mm absolute error for samples up to 100,000 mm;
this is above double-precision arithmetic noise and far below CAD/model fidelity.
Known-answer unit/angle conversions use 1e-12 m/rad absolute tolerance, and
round trips use 1e-9 in the original units. These are arithmetic test tolerances;
kernel, mesh, solver and physical validation need their own declared tolerances.

## Prompt30 CFD mesh boundary

`cfd_aft_right_up` is an explicit right-handed analysis-job frame: X aft, Y right,
Z up. It is separate from the two-frame domain placement API. Captured raw BREP
is CAD-FLU/mm; `p_cfd=(-x_cad,-y_cad,z_cad)*0.001`. Combined with aircraft-to-CAD,
canonical aircraft/mm becomes `(-x_aircraft,y_aircraft,-z_aircraft)*0.001`.
Both rotations have determinant+1. Areas/volumes scale1e-6/1e-9, and the source
sidecar's measured landmarks separately declare that they are already CFD/m.

Native SU2 mesh text encodes neither units nor canonical geometry identity.
Require source/mesh hashes, component/revision and frame/unit metadata at capture
or import. Geometric mesh quality and off-wall node diagnostics establish no
actual flowy+ or viscous-layer resolution. See [meshing workflow](meshing.md).
