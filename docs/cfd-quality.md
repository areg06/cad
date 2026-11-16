# CFD quality checks and 3D comparison (prompt31)

Status: **PASS for prompt31's evidence/tooling gate**. Numerical failures remain
explicit. A later unlocked-session native panel observation also passes; the
original locked-session attempt remains recorded as BLOCKED/UNRUN.
Every reported flow result is `analysis`, with `physical_validation=not_validated`.
See [acceptance evidence](evidence/prompt31-acceptance.json). Next eligible:32.

## Independent decisions

`domain/cfd_quality.py` evaluates steady residuals, final force/moment windows,
controlled refinement and domain sensitivity without importing FreeCAD, Qt or
a solver. Setup validity, execution completion, steady numerical quality and
experimental agreement remain distinct. Exit0 or a regression pass does not
establish steady convergence. Missing, failed or inapplicable checks cannot
produce a green overall scientific summary.

Policies are captured before execution. A steady window needs N+1 consecutive
rows for N differences, finite values, the registered final residual limits,
coefficient mean-step and range limits, and the whole-history divergence screen.
Time/outer-iteration histories cannot be silently interpreted as a steady solve.
The exact normalization floor and all thresholds are retained with each result.

Refinement requires controlled, converged levels, resolved differences and
consistent positive observed orders before extrapolation. Three fitted points
provide only a candidate order. The registered project policy requires at least
four consistent levels, equal h ratios, the formal-order screen and verified
common controls before conditional Richardson/GCI output. This is a conservative
project screen, not a claim that four points certify asymptotic behavior.
Unavailable/excluded results retain their reason and no extrapolated value.
Domain sensitivity separately requires converged cases, unchanged nearfield
geometry/discretization and the captured controls/normalization/limit.

## Supplied 3D example and mesh validity

The selected example is the exact **SU2v8.6.0 TestCases Euler ONERA M6** case,
not the different tutorial grid. Original mesh/configuration and source receipts
are retained in [the benchmark directory](../benchmarks/cfd-wing/). Mach.8395,
alpha3.06deg, beta0, p101325Pa, T288.15K, Euler/JST, CFL1000 and supplied
multigrid/linear-solver controls remain fixed. ITER is prospectively capped at11
or2000; the source density limit-12/start10 remains unchanged. Capture-only CSV
overrides and the nondimensional-to-SI conversions are explicit.

The original mesh has **140244 hybrid cells/38810 points**:104141 tetrahedra,
34201 prisms and1902 pyramids, with original FARFIELD/SYMMETRY/WING labels.
The independent bounded child verifies positive supported mappings, connected
fluid topology, opposite interior-face winding, complete boundary incidence,
labels and volume closure before releasing its graph and starting SU2. This
does not certify absence of arbitrary geometric self-intersections.

The first attempt failed before native CFD because the reader used a standard
wedge reference for SU2's opposite native prism convention. The original failure
is retained. Source review and a complete34201-cell sign scan established the
fixed reference permutation(1,0,2,4,3,5), selected only by explicit `su2_native`.
The separate [ordering erratum](../benchmarks/cfd-wing/mesh-ordering-erratum.json)
was committed before retry. No native mesh bytes, coordinates, cell node sets or
solver orientation were repaired. Subsequent full topology checks pass. The
earlier prompt30 tetrahedral-only import approval remains unchanged.

First-order pyramid positivity uses the collapsed map's bilinear base factor;
all four base-corner factors must be positive. The expected zero reference
Jacobian at the apex is explicit. Sampled shape metrics are not represented as
global Jacobian/shape minima. Geometric offwall-node distances are available;
Euler/slip has no viscous boundary layer, wall shear or y+ assessment.

## Actual 3D results

Both completed native solves use the original pinned O2 runtime and raw mesh.
The independent mesh stage takes about9.2s/355-358MB sampledRSS and exits before
the solver. All nine execution-source hashes remain unchanged during each run.

| Check | Short11-row run | Long2000-row run |
| --- | --- | --- |
| Setup/full hybrid verification | PASS | PASS |
| Native execution | PASS,4.125s | PASS,533.454s |
| Sampled native peakRSS |365608960B |361644032B |
| Memory-pressure dispatch flag |1(normal) |1(normal) |
| Official index10 regression |FAIL,all four targets |FAIL,same original targets |
| Steady numerical assessment |FAIL |FAIL,density-11.87599835 exceeds-12 |
| Final100-difference force/moment windows |Insufficient history |PASS at captured CSV precision |
| Experimental agreement |UNAVAILABLE |UNAVAILABLE |
| Physical validation |not_validated |not_validated |

The original index10 targets are[-4.825509,-4.205271,.277086,.006619], each with
absolute tolerance1e-5. Actual values[-4.820125,-4.199875,.277326,.006484] miss
all four. A read-only exact harness/configuration/mesh/ARM-eligibility audit finds
no definite integration mismatch; cause remains unresolved. A separate isolated
[release-optimization comparison plan](../benchmarks/cfd-wing/runtime-build-comparison-plan.json)
preserves these failures and changes no target/tolerance. No architecture-based
excuse or causal attribution is inferred.

The separately registered O3-default build and both short comparisons have now
completed. Build267.870s/969080832B sampled full-tree peakRSS, normal1, unchanged
2626 release files/full4442-file source inventory/original O2 prefix, verified
arm64/SDK/dependencies/signature/help/cleanup. The2D21-row comparison still
matches all four targets exactly. The3D11-row comparison still misses all four
targets with the exact same printed values/errors as O2. This registered
optimization change does not resolve the mismatch. Raw surface files differ
between builds, and M6 history files differ too; equality of four printed fields
does not imply equality at all captured precision. No new O3 long run, extra
compiler-flag search or default-runtime replacement follows.

The [runtime comparison archive](../examples/cfd-runtime-comparison/README.md)
retains all four accepted short jobs, original reports, exact runners and the
read-only correction of the first2D runner's legacy-regression status scope.

The long run ends at index1999 with CL.280799751, CD.008622877011,
CMy-.06220767527. Its force windows cannot override the failed density screen.
No restart, extra iterations or relaxed criterion is used. Native automatic
half-wing Aref.7571877052m2 is recovered as2*NDRefForce, not by dividing that
nondimensional quantity by SI dynamic pressure. Frame is x-aft/y-right/z-up;
positive CMy is nose-up. No doubling or validated aircraft load is claimed.

## Documented pressure comparison

NASA/AGARD Test2308 has M.8395/alpha3.06 and finite Re11.72e6. The Euler case
has no Reynolds number or viscous model. Original signed TEC Cp is used; linked
EX tables contain negative-Cp. Section6 is quantitatively excluded because the
original sources disagree on eta.95/.96. These choices were frozen before CFD,
retaining all raw conflicting data. Six unambiguous sections contribute226 taps.

Exact span-plane mesh intersections, topology-based upper/lower branches and
edge-linear pressure interpolation cover226/226 included taps. No nearest-span
substitution, extrapolation, coordinate fitting to pressure results or invented
uncertainty is used. Nominal semispan1.1963m, rather than rounded-tip ymax,
defines eta. The published Cp accuracy±.02 is not interpreted as1-sigma.

| Actual diagnostic | Short | Long |
| --- | --- | --- |
| Mean absolute Cp error |.1048171271 |.06785524 |
| RMS Cp error |.1390227762 |.10374976 |
| Maximum absolute Cp error |.4938355031 |.45627573 |
| Taps within published±.02 |37/226 |74/226 |

Both reports are **RECORDED / UNCONVERGED_DIAGNOSTIC**. Metrics do not establish
agreementPASS or experimental validation. Four real pressure/history plots were
visually checked and preserve the numerical failures. Exact inputs, native raw
outputs, failed first attempt, source copies, audits and qualified comparisons
are in [saved 3D evidence](../examples/cfd-wing/README.md).

## Independent channel refinement and domain study

This small2D Euler circular-bump channel is a separate study, with the original
SU2 tutorial boundary conditions and source geometry. It is not an M6 mesh or
domain study. The source initial/reference Mach.5 is used for initialization and
Cp normalization. Total inlet T288.6K/p102010Pa and static outlet p101300Pa
drive the eventual flow; the fine final lower-wall nodal Mach range is
.059109-.127948. No whole-domain/volume Mach range was captured.

Endpoint-preserving source-node subsets produce four baseline meshes. The
nominal h=sqrt(3m2/Ncells) has ratio2 by definition; the meshes are not pointwise
uniform/homothetic because endpoint gaps and piecewise-linear wall errors
change. Native apex Cp is read at the exact retained source point128, with the
per-mesh PointID recorded. All cases use the same final2000-row observation,
Rho<=-10 and registered100-difference CL/CD/CMz mean-step/range screens.

| Cells | Final log10RMS density | Numerical | Apex Cp | Native time |
| --- | --- | --- | --- | --- |
|128 |-5.550837209 |FAIL |-.02016023498 |.987s |
|512 |-8.361289260 |FAIL |-.02453316068 |3.586s |
|2048 |-12.67096106 |PASS |-.02584245149 |32.325s |
|8192 |-14.50971201 |PASS |-.02609675946 |146.965s |

The two coarse cases also fail force/moment stability. The refinement assessment
is **FAIL / unconverged_level**: no observed order, Richardson value or GCI is
reported. Asymptotic behavior is not established. Positive quad mappings,
boundary coverage and geometric offwall-node diagnostics are recorded for each
mesh, without assigning a viscous y+ meaning.

The independent fine-domain comparison extends each channel end by.5m using26
strips, producing11520 cells. An explicit index translation verifies all8385
nearfield points and8192 nearfield cells unchanged. The extended case completes
2000 rows in205.376s, numericalPASS, density-14.58525511 and apexCp-.02609740128.
The Cp difference is6.4182013e-7; with the registered normalization floor.1,
normalized change6.4182013e-6 passes the1e-5 project screen. This single QoI/two-
domain observation does not establish universal domain independence.

The original120s cohort is retained: three completed cases hadFAIL/FAIL/PASS
quality, then the fine solve timed out after1628 complete rows. No accepted
fine result, final monitor/peak memory or final surface is invented; its domain
case wasUNRUN. A separate preregistered runtime erratum changed only wall-clock
budgets to240s native/260s overall. All solver configuration bytes and numerical
criteria remain unchanged in the fresh common-code cohort above. All189 old
files were rehashed unchanged after the second cohort; all five new solver/
adapter/supervisor PIDs and groups were freshly absent after terminal states.

The [saved channel study](../examples/cfd-channel/README.md) retains both cohorts,
raw CSV/configuration/monitor/source files, references, independent replay and
three visually checked plots. The original timeout remains a timeout.

## Observed local capacity

The actual M2/8GiB Mac completes the supplied140244-cell/38810-point hybrid M6
case serially under a512MiB sampled native-process stop. Independent mesh
verification fits under the same separate-child stop. The largest channel case
uses11520 quads/11765 points and76087296B sampled native peakRSS. All completed
new CFD runs report normal dispatch flag1. These observations support these
specific serial workloads and registered deadlines; they are not an aggregate
application memory cap or a promise for larger/viscous meshes. Keep one heavy
worker, release the mesh graph before CFD, measure pressure/disk and refuse
unsupported inputs rather than scaling the budget from cell count alone.

## Reproduction and read-only interface

`scripts/check_cfd.py` runs a fresh2D/wing case or the five-case serial channel
study under JobManager. It freezes source/runner bytes and plans, refuses a
nonempty destination, measures pressure/disk, checks source hashes after exit,
and validates accepted raw bytes before using values. No automatic retry or
physics/tolerance search follows a numerical failure.

Its default runtime remains the original O2 build. An alternative runtime needs
`--binary`, `--binary-sha256`, `--receipt` and `--receipt-sha256` together; the
native serial source/build identity and both hashes must verify before launch.
Runtime selection changes no source case, quality policy or target. Each job
captures its exact binary/build-receipt identity and execution-source copies.

The FreeCAD command `Aero_ShowCFDQuality` opens the read-only CFD panel. The
loader verifies the accepted receipt and every captured input/artifact before
display. Optional pressure metrics are recomputed from accepted raw data and
the frozen reference; matching hashes alone do not authenticate supplied metrics.
A real retained failed case cannot show a green scientific summary, and privately
altered CSV, symlinks and comparison metrics are rejected. These portable/view-
model checks are distinct from native UI observation. After the user unlocked
the Mac, Terra observed the M6 and2D numerical failures separately from successful
setup/execution, with experimental agreement unavailable. An invalid path cleared
old values and showed incomplete/unverified status. No CAD document was changed.
Original preferences were restored. The session generated144 added bytecode
caches; only those additions were preserved outside the app, and the strict
vendor signature passed afterward. LaunchServices environment delivery was not
verified, and no native PID or persistent screenshots were captured; these
limits remain explicit in the [follow-up observation](evidence/prompt31-gui-02/observation.json)
and [closure audit](evidence/prompt31-gui-02/closure.json). The earlier acceptance
record is a historical snapshot and has not been rewritten.

No stall, all-aircraft, structural, flight or manufacturing validation follows
from these benchmarks. Remote execution/design uploads have not been used.
