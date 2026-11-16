# One-way analytic load-transfer native archive

All three registered cases pass mathematical mapping, serialized-load and native
corrected-support equilibrium checks. Physical validation is **not established**.
These are prescribed analytic loads on a rectangular solid reference wing;
no actual CFD or imported aircraft CAD is associated with this cohort.

`native-01/` preserves all three first-pass native attempts, including captures,
inputs, accepted receipts/artifacts, complete work outputs and logs, queue
contexts, recorded cleanup and 17 frozen implementation files plus the exact
runner/shared harness per case. No prompt35 native failure preceded these runs.
Frozen `.py.txt` files are exact historical execution bytes, not current modules.

`reference/` retains the registered method, independent analytic answers, small
source excerpts and primary-source provenance. `execution-plan/` preserves the
prospective plan committed before the pressure-case pilot (registration78f63eb).
Protocol SHA256:566b90d3a86e7ab90f9fc3ed2855ed079e3530cb1a184533ce0b8fdf4244df44.
Plan SHA256:47c2ec5066e36c25b4761e3f7ef61cc75359da987b39ce0800172743f5b48a01.

Cases are pressure_right (80 C3D8), asymmetric sectional_right (80 C3D8), and
explicitly mirrored sectional_mirror_full (160 C3D8). Source and receiver grids
differ. Mapping component/L2 tolerance is1e-10 and native corrected reaction
tolerance is1e-4, with separately declared1N/1N*m floors. Native RF on a clamped
loaded node includes its CLOAD: physical support=printed RF minus the CLOAD
decoded from the actual native deck. Raw RF and root-applied contributions are
retained separately; root loads are not removed from transfer.

The source case/revision/geometry hashes, SI units, FRD/solver proper rotation,
normal/reference pressure, moment origin and runtime identity remain explicit.
Each process exited0, observed pressure flags were[1], and the owned runner
recorded fresh PID/group absence. Those historical cleanup queries are retained;
packaging did not query or signal any process. Native memory values are sampled
RSS/footprint plus a worker child-lifetime maximum, not an OS hard cap or a
capacity claim. Each run stayed within the registered512MiB/120s native policy;
pressure pilot expansion also passed the75% memory/<90s resource gates.

`provenance/replay-proof.json` records independent read-only raw replay of both
original and copied accepted jobs and matching plan/source/runtime cohorts.
`provenance/copy-proof.json` records before/after source byte hashes and modes,
all copy checks and the three omitted released `owner.lock` files.
`inventory.json` lists every other archive file with bytes, mode and SHA256;
it excludes itself. Initial packaging adds zero solver/app/render/test actions.

This is one-way static equilibrium verification only. It does not establish
displacement/stress accuracy, convergence, strength allowables, contact,
composites, aeroelastic deformation feedback, flutter or flight validity.
Full-integration C3D8 can be overly stiff in bending. Figures, final test matrix
and the current user guide will be added separately by the primary agent;
in-progress plot attempts are outside this initial native archive.
