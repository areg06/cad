# Official release ONERA M6 Euler evidence

These are byte-for-byte archives of three actual local attempts, including the
first failure. **Two native CFD runs were executed.** The first attempt stopped
in the independent mesh verifier before SU2 started. No new CFD was performed
while packaging or plotting this evidence.

| Attempt | Mesh/setup | Native execution | Numerical outcome |
| --- | --- | --- | --- |
| `attempts/m6-regression-01` | FAIL: prism reference-convention mismatch; full topology not completed | UNRUN | No accepted result or CFD output |
| `attempts/m6-regression-02` | Full hybrid verification PASS with explicit SU2 profile | Exit 0, 11 iterations | Official regression FAIL; density FAIL; coefficient window unavailable |
| `attempts/m6-convergence-01` | Full hybrid verification PASS with explicit SU2 profile | Exit 0, 2000 iterations | Steady assessment FAIL: density criterion unmet; CL/CD/CMy stability PASS |

**Official regression remains FAIL, with unresolved cause.** A read-only audit
found no definite configuration, iteration, source-mesh or output-field mismatch.
ARM64 is explicitly eligible in the official harness; architecture has not been
established as the cause. Targets, tolerances, physics and compiler flags were
not adjusted after observing the difference.

The original index 10 printed targets are
`[-4.825509,-4.205271,0.277086,0.006619]`, for density RMS,energy RMS,CL,CD.
Both native runs produced `[-4.820125,-4.199875,0.277326,0.006484]` at that index.
All four differences exceed the unchanged absolute tolerance 1e-5. This short
release regression is separate from steady convergence and experiment.

## Long-run result and limits

The registered run reached index 1999, the original 2000-iteration cap. Final
density log10 RMS was **−11.87599835**, above the fixed **−12** limit, so the
steady result remains **FAIL**. CL/CD/CMy passed the prospectively registered
100-difference step/range checks. Their last 101 values are constant at the
captured CSV precision; this does not override the failed density check.

Final dimensionless values are CL 0.280799751, CD 0.008622877011 and
CMy −0.06220767527. CMy is the native +Y pitch coefficient, positive nose-up.
Native automatic reference area was printed as 0.757188 m²; the independent
history relation Aref=2×RefForce gives 0.7571877052 m². SI load conversion uses
the supplied SI freestream and this half-wing area, with no implicit doubling.
These are unconverged benchmark diagnostics, not validated aircraft loads.

The exact supplied case is SU2 v8.6.0 TestCases ONERA M6 Euler/slip, JST,
Mach 0.8395, alpha 3.06°, beta 0, with the original freestream, boundaries and
numerical scheme. It is not reproduction of the larger tutorial grid or a
viscous/RANS case. No actual y+, viscous-layer adequacy, 3D grid-convergence or
domain-sensitivity claim follows from this single supplied grid.

The raw mesh SHA256 is
`059f0cb979e2426cc64f8bbc320129e16cd49fb291744499b0545bbd4f68bcf4`.
It contains 38,810 points and 140,244 cells: 104,141 tetrahedra, 34,201 prisms and
1,902 pyramids. Complete oriented incidence, connected fluid, positive supported
cell mappings, markers and volume closure passed before both native runs.
Pyramid reference-apex Jacobian collapse is expected and reported separately.
The original periodic/FFD suffix and raw node coordinates were retained in the
unchanged native input. No deformation or mesh replacement was performed.

## Source-convention correction

The first failed attempt and all its source bytes remain in the archive.
All 34,201 source prisms follow SU2's native reference ordering, opposite to the
standard wedge reference used by the original verifier. A bounded sign scan
found no mixed/zero prism Jacobians. The explicitly selected `su2_native`
verification profile applies the fixed permutation `(1,0,2,4,3,5)` to reference
connectivity, preserving point coordinates, cell node sets, WING surface and raw
native mesh bytes. This is a convention conversion, not adaptive inversion repair.
Native SU2's own orientation tests leave the raw cells unchanged.

The separate preregistered erratum and adapter contract 2 are preserved in
`plans/mesh-ordering-erratum.json` and both later jobs' captured inputs.
`provenance/prism-first-01`, `prism-scan-01` and `prism-source-facts.json`
retain exact source hashes, line excerpts, corner/quadratic Jacobians and scan
resource/cleanup evidence. `provenance/regression-audit-01` retains the later
read-only official-harness audit, including its disposable generated config.

## Pressure comparisons and plots

Both `comparisons/short-11` and `comparisons/long-2000` are
**UNCONVERGED_DIAGNOSTIC**, with physical validation **not_validated**.
The accepted numerical reports retain the separate official regression FAIL.
The long-run history plot visibly shows the density plateau above the dashed
−12 criterion, while the force and pitch histories flatten.

![Long native histories](comparisons/long-2000/wing-native-history.png)

The signed NASA Test 2308 TEC pressure data is a finite-Reynolds experiment,
compared here with Euler/slip. Six unambiguous stations cover 226/226 selected
taps without extrapolation. Section 6 is excluded because primary sources give
eta 0.95 versus 0.96; the raw records remain retained. EX tables use negative-Cp,
and their labels alone do not select the geometric pressure branch. The frozen
comparison plan and full TEC coordinates govern mapping.

| Saved diagnostic | MAE Cp | RMSE Cp | Maximum absolute Cp error | Fraction within reported ±0.02 |
| --- | ---: | ---: | ---: | ---: |
| Short 11 iterations | 0.10481713 | 0.13902278 | 0.49383550 | 0.16371681 |
| Long 2000 iterations | 0.06785524 | 0.10374976 | 0.45627573 | 0.32743363 |

These metrics are recorded comparisons, not experimental agreement PASS or
physical validation. ±0.02 is the source's reported measurement accuracy; no
confidence level is invented. Euler excludes boundary-layer/shock interaction
and skin friction, and the long density criterion remains unmet.

![Long pressure comparison](comparisons/long-2000/wing-cp-comparison.png)

The unmodified `scripts/plot_cfd_wing.py` generated the long figures from accepted
saved CSV files using embedded Python 3.13.18 and Matplotlib 3.11.2. The plot child
exited and was reaped. All source-job file hashes, sizes, modes and modification
times were checked unchanged before/after plotting. The existing script supports
`--job`, `--output-dir` (a fresh directory), `--reference-dir` and `--plan` for
read-only reproduction. Exact plotting/pressure-reader source copies and hashes
are retained under `provenance/tools` and each plot's provenance JSON.

## Resources and archive contents

| Observed stage | Elapsed seconds | Peak sampled RSS,decimal MB |
| --- | ---: | ---: |
| Original failed verifier | 2.768 | 172.5 |
| Short full verifier | 9.182 | 354.7 |
| Short native CFD | 4.125 | 365.6 |
| Long full verifier | 9.297 | 357.5 |
| Long native CFD | 533.454 | 361.6 |

Parser and native stages ran serially with 512 MiB sampled stop thresholds and
normal macOS pressure 1 throughout. Native short/long deadlines were 120/600 s;
overall deadlines 260/740 s. All owned process groups were absent in fresh cleanup
observations. Sampled thresholds are not OS hard caps. Plot elapsed time was
13.230s; plot memory peak was not measured. Per-job work totals remained below
the registered 16 MiB bound and individual result artifacts below 8 MiB.

Each attempt retains `run.json`, capture, job spec/inputs/work, logs, failures or
accepted result/artifacts, and its own exact nine execution-source files plus
executed runner. Historical Python copies use `.py.txt`; they are provenance,
not active modules. Different attempts' source versions are not interchangeable.
Historical PIDs are inert evidence. Three released `owner.lock` files were
omitted as transients. Five extracted AGARD report-page text copies were removed
from this archive; the original text, pages and scans remain in ignored `tmp`,
with source URLs/digests retained. Numerical Cp data and licensed source/config
files remain included. Source-file bytes were verified during copying.

`outcomes.json` keeps the scientific states explicit. `archive-provenance.json`
maps original paths to archived bytes. `inventory.json` hashes every archived
file except itself. The original inputs and accepted receipts remain unchanged.
The `reference` directory preserves existing local numerical/source snapshots
and license/attribution records; see its retention note for the original report's
distribution uncertainty. No publication or external upload was performed.
