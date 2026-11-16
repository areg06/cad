# Modal and steady-thermal verification (prompt33)

Status: **PASS — both independently defined native reference gates**.
Prerequisite32 PASS is recorded at acc5229. These are separate host-independent
CalculiX2.23 features. The protocols and criteria below were registered before
any modal/thermal output; actual observations are recorded separately below.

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

## Actual native observations

| Modal elements | First frequency (Hz) | EB relative error | Native time (s) |
| --- | ---: | ---: | ---: |
|80 |8.173528 |.241862% |.0888 |
|270 |8.164947 |.136623% |.2659 |
|640 |8.162667 |.108660% |.6868 |

All six requested modes are positive, real, ordered and complete on every grid;
clamped translations are zero at output precision and the first mode passes the
weak-axis direction screen. Fine frequency error.108660%≤1% and medium/fine
change.027932%≤.5%. This verifies the bounded benchmark within its assumptions;
only the first frequency has an analytical error gate. No independent consistent
mass-matrix norm or accuracy claim for higher modes is inferred.

| Thermal elements | Interior gradient (K/m) | Mean native qx (W/m²) | Cold/hot external heat (W) | Native time (s) |
| --- | ---: | ---: | ---: | ---: |
|4 |1000 |−10000 |−1/+1 |.0211 |
|32 |1000 |−10000 |−1/+1 |.0212 |
|256 |1000 |−10000 |−1/+1 |.0308 |

All nodal temperatures match the analytical linear field at the native printed
precision. Shared-node changes are0K at that precision, not a claim of exact
internal solver arithmetic. Actual thermal convergence is recorded in STA/CVG
and the solver log at all three levels. All flux components, end reactions,
interior reactions, heat balance and volume-flux/boundary checks pass.

Largest native child-lifetime peak is108,888,064B for modal and10,076,160B for
thermal. All runs remained serial with normal pressure1, unchanged frozen source/
runner hashes and fresh owned PID/group absence. These are case observations,
not a whole-application memory limit or larger-model capacity estimate.

The first modal pilot completes natively, but its original parent study FAILS
because the runner comparison omitted the accepted receipt's authority field.
That complete attempt remains unchanged. The corrected runner is separately
registered before the fresh three-case modal cohort and thermal cohort. Exact
saved native modal/thermal cases are read-only regression fixtures; tests launch
no solver when replaying them. Rehashed cached green reports cannot override
independently reparsed raw fields. Physics and all selected limits are unchanged.

One source-facts prose error is explicitly clarified: unscaled Fortran E14.7
prints seven significant digits (for example0.8173528E+01), since its leading0
is not significant. The original facts record and prior inventory remain
retained with [the clarification](../benchmarks/modal-beam/output-precision-clarification.json).
The preregistered2e−6 unit-consistency screen was unchanged.

Primary references: [official2.23 manual](https://www.dhondt.de/ccx_2.23.pdf),
[official2.23 source](https://www.dhondt.de/ccx_2.23.src.tar.bz2),
[TU Graz cantilever vibration equation](https://lampz.tugraz.at/~hadley/memm/mechanics/cbeam.php).
Exact source hashes, short licensed excerpts, formula provenance and selected
protocols are retained in the separate benchmark bundles.

## Acceptance and presentation status

The [acceptance record](evidence/prompt33-acceptance.json) binds the actual
studies, focused native regression fixtures,364-test three-environment matrix,
final static checks and preservation observations. The
[archive](../examples/modal-thermal/README.md) retains all7 native attempts,
sources, plans, raw fields, qualified normalized mode exports and exact-byte
replay evidence. The first parent FAIL is preserved alongside its completed
native pilot; it is not relabeled a full-study pass.

The normalized CSVs are explicitly visualization only, with no physical
amplitude. Optional PNG previews remain **PENDING**: warning pressure2 refused
the renderer before any child or Matplotlib import. No manual PNG review is
claimed. The two independent numerical completion gates are satisfied without
those additional previews. Their exact prepared postprocessing source and
preflight observations are retained. The pressure threshold remains unchanged.
Next eligible prompt:34 — assemblies, mass and balance.
