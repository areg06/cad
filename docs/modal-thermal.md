# Modal and steady-thermal verification (prompt33)

Status: **PENDING actual native execution and acceptance**. Prerequisite32 PASS
is recorded at acc5229. These are separate host-independent CalculiX2.23
features; no modal or thermal result has been observed at this registration.

## Modal beam

The [selected protocol](../benchmarks/modal-beam/proposal.json) fixes a1m
cantilever with0.02×0.01m rectangular section, E200GPa, Poisson ratio0.3 and
density7850kg/m³. These are sourced mathematical inputs, not a measured alloy
or printed material. Density is mandatory. All root translations are fixed;
the actual deck is independently checked for rigid-body constraint rank6.
No static load, preload, attached mass or damping is applied.

Euler–Bernoulli theory gives cos(β)cosh(β)+1=0, β1=1.875104068711961,
ω1=β1²/L²·sqrt(E·Iy/(ρ·A)) and f1=ω1/(2π)=8.153807054677Hz. The
[analytical proof](../benchmarks/modal-beam/analytical-proof.json) binds the
documented university source. Slenderness L/h100 supports a first bending
reference; shear/rotary inertia and local clamp corrections are omitted. The
rectangular section separates firstZ and firstY bending, avoiding a requirement
on arbitrary vectors inside a degenerate square-section pair.

The corrected C3D20R family uses80/270/640 cells and621/1720/3665 nodes.
The2.23 source supports `*FREQUENCY,SOLVER=SPOOLES` with a count-only data row6.
No lower-frequency filter is set: negative/near-zero values must remain visible.
Source ARPACK controls are tolerance1e−2, ncv5·nev and mxiter1000; those are
internal solver controls, not the independent benchmark error criterion.

DAT contains six λ=ω², realω(rad/s), realf(Hz), imaginaryω rows; native
participation/effective-mass diagnostics; and six complete nodal XYZ mode-vector
tables. The table's time1 is procedural time, not an eigenfrequency. The strict
reader checks fields, IDs, finite coverage, ordering and unit conversions.
Negative eigenvalues are classified as instability; frequencies≤1e−4·fEB are
classified near-zero rigid/mechanism modes and fail this clamped benchmark.
No absolute-value repair or silent mode removal is allowed.

All six modes must be real, positive and nonzero, with relative clamp motion
≤1e−10. First-mode Z share of transverse squared components must be≥.99.
Fine f1 error versus theory≤1%; medium/fine relative change≤.5%. These are
prospective project verification screens. Native generalized eigenvectors are
mass normalized by the solver; an independent consistent-mass norm is not
claimed. The exported shape divides by the maximum nodal vector norm for
**visualization only**. No physical vibration amplitude is defined.

## Steady conduction rod

The [separate protocol](../benchmarks/thermal-rod/proposal.json) fixes a0.1m rod
with0.01×0.01m section, centered Y/Z±.005m, constant isotropic k10W/(m·K),
Tleft300K and Tright400K. Remaining faces are naturally insulated; there are
no heat sources, convection or radiation. Conductivity has its own typed units
and source, separate from mechanical stiffness and visual appearance. No
temperature curve is supplied. Density/capacity are unused for this steady
case; this does not establish a transient feature.

The full-integration C3D8 family uses4/32/256 cells and20/81/425 nodes, nested
4×1×1,8×2×2,16×4×4 grids. The documented pure thermal procedure is
`*HEAT TRANSFER,STEADY STATE,SOLVER=SPOOLES,DIRECT`, with1,1 procedural step
data. Temperature input uses DOF11; internal solver DOF0 is not the input
interface. Initial300K is a starting guess, not a transient experiment.

From d/dx(kA·dT/dx)=0 and Fourier's law, T=300+1000xK, ∇T=(1000,0,0)K/m,
q=(−10000,0,0)W/m². The cold nodal heat reaction sums to−1W (removed), hot
to+1W (supplied), total0. RFL's native “heat generation” header denotes nodal
W, not volumetric power. All nodal NT/RFL and eight-point HFL/COORD values are
parsed, with source coordinates verified before comparisons.

Every level requires maxT error≤.001K, endT error≤1e−6K, actual interior
least-squares gradient and native heat-flux relative errors≤1e−5, each end
heat error/balance/interior reaction≤1e−5W, and volume-average flux×area
agreement with boundary heat≤1e−5W. Shared-node temperatures between nested
grids must differ by≤.001K. The exact linear field belongs to each affine
element space; report the patch-test errors without inferring asymptotic order.

Native exit0 is insufficient. Require a completed STA step1/increment1/time1
without an unconverged U row, complete finite CVG iteration rows matching its
last iteration, and the native convergence message. Retain CVG percentages,
including finite zero-denominator sentinels; no universal percentage gate is
invented. Independent field and heat-balance checks remain separate.

## Execution and limits

Reuse the pinned signed arm64 runtime and seven-image receipt from32. Each
feature has its own adapter identity and acceptance. Common immutable jobs
capture geometry/revision, material, mesh/groups, input deck, selected protocol,
runtime, units and execution-source hashes. One native process runs at a time,
outside the CAD GUI, with direct serial numerical environment. Native limits
are512MiB sampled/120s, parent140s, work8MiB and normal pressure1. Review each
feature's coarse pilot before expansion. Source snapshots/runner bytes and a
prospective execution plan are retained before solves.

Focused format, invalid-property, support, rigid-mode, flux-sign, provenance,
source/policy and pressure-refusal tests use **SYNTHETIC** fields. They do not
establish native physics. Exact native fixtures and observed results will be
added after execution. No thermal stress, hot-engine life, fatigue, creep,
flutter, physical validation, strength allowable or physical vibration amplitude
is established by these benchmarks.
