# Prospective SU2 release ONERA M6 benchmark

This is the exact **SU2 v8.6.0 TestCases Euler ONERA M6** configuration and
8,240,939-byte supplied mesh, not the larger tutorial grid. Its140,244 hybrid
cells comprise104,141 tetrahedra,34,201 prisms and1,902 pyramids;38,810 points.
Source/mesh identities, LGPL source attribution and original numerical/physical
conditions are retained. The native solver receives the complete unmodified
mesh, including periodic/FFD data; no deformation or optimization is selected.

`reference/proposal.json` freezes the primary-source comparison scope and
scientific criteria before new CFD. `execution-plan.json` separately freezes
local stage ordering, iteration/deadline/resource/capture policy. The11-iteration
official serial regression is distinct from the bounded longer steady-flow
assessment. Both are distinct from the NASA finite-Re pressure comparison.
At this registration checkpoint no new CFD or full hybrid parser has run.

The isolated independent verifier must exit before native SU2 starts. Existing
16MiB input/50,000-point/150,000-cell limits are retained. This case's16MiB work
budget explicitly includes a byte-identical8.24MB mesh copy. No OS hard-memory
cap is claimed. Native automatic reference area must be observed; native
RefForce uses nondimensionalq=.5, so Aref=2*RefForce before SI load conversion.

Five-node pyramid interpolation/order was checked against pinned VTK and SU2
sources. `pyramid-verifier.json` records the derived analytic positivity/volume
screen and folded-cell counterexample. Expected reference-apex collapse is
reported explicitly. Hybrid parsing supplies no viscous-layer approval.

`reference/` retains numerical fact tables, licensed source/configuration,
licenses and source receipts. Original research pages/report scans remain in
the ignored local research workspace; URLs/digests/observations are recorded.
Signed NASA TEC Cp is used; linked EX tables store its negative. Section6 has
conflicting span-station metadata and is prospectively excluded from numerical
metrics while retaining the raw values. Six unambiguous stations have226 taps.
The finite-Re experiment does not make this Euler case a viscous calculation.
