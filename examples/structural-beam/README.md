# Structural beam verification archive

**Corrected contract2 numerical gate: PASS. Original contract1 mesh-family
qualification: FAIL. Physical validation and strength allowables are not established.**

The corrected80/270/640-element C3D20R family verifies this homogeneous,
linear-static mathematical cantilever against Euler–Bernoulli displacement,
support force/moment balance and prescribed interior stress checks. The original
10×1×1 coarse grid has a demonstrated non-rigid zero-sampled-strain mode: its
nodal displacement field is **UNSAFE**, despite its original limited scalar PASS.
All original job, DAT, source and receipt bytes are preserved.

| Corrected level | Elements | Tip area-average Uz (m) | EB relative error | Force residual/P | Moment residual/(PL) |
|---|---:|---:|---:|---:|---:|
| coarse | 80 | -0.00012463835 | 0.289320% | 1e-05 | 7.6e-08 |
| medium | 270 | -0.0001247795 | 0.176400% | 3.409e-06 | 4e-08 |
| fine | 640 | -0.000124819370833 | 0.144503% | 9.8e-06 | 2e-08 |

Fine EB error is **0.144503%** (limit1%); medium/fine tip change is **0.0319428%**
(limit0.5%). Fine interior native Sxx relative RMS is1.227126e-5 and both fixed
physical-probe relative errors are2.666667e-7 (each limit5%). All clamp
translations, load/group integrity and force/moment checks pass. The resource
maximum in the corrected positive family is96,239,616B (**96.24MB decimal**,
91.78MiB) and0.322269s native elapsed; pressure stayed normal1. These observations
do not establish capacity for larger models. Native monitor thresholds remain
512MiB/120s, parent140s; diagnostics30/50s and work16MiB. Memory guards are sampled,
not hard OS memory limits.

The verification inputs are a1×0.02×0.02m beam, E200GPa, Poisson ratio0.3,
density7850kg/m³, full root translation clamp and a downward1N consistent
quadratic end-face traction. Material values are explicit homogeneous verification
inputs, **not printed-part strength allowables**. There is no gravity, plasticity,
contact, damage or experimental validation. Euler–Bernoulli neglects shear and3D
end effects. Three mesh levels support only this bounded check: **no asymptotic
order, Richardson extrapolation, GCI or universal mesh-independence claim** is made.
Native stress peaks near clamps/load edges remain local mesh diagnostics.

## Attempts and qualifications

- [First coarse pilot](attempts/coarse-01-parser-failed/run.json): native exit0,
  worker parser FAIL on the previously unhandled STEP1/INCREMENT1 DAT prologue;
  no accepted result. Its original secondary missing-result runner error is also
  preserved. [Current read-only summary](verification.json) exposes the primary
  parser cause without changing that historical run.
- [Coarse retry](attempts/coarse-02-legacy-unsafe/run.json): original accepted v1
  scalar checks PASS; current inspection UNAVAILABLE and coarse field UNSAFE.
- [Original family study](studies/original-v1/study.json): its limited original
  summary remains PASS, while the [separate discretization qualification](qualification/prompt32-original-family-qualification.json)
  is FAIL. All v1 accepted cases are ineligible for corrected acceptance.
- [Corrected family study](studies/corrected-v2/study.json): fresh contract2
  positives and both negative assertions PASS under the frozen correction.
  The change was informed by observed original-family failure and prior80/640
  data; the new270-element level and full corrected cohort were separately run.

Both actual negative fixtures are failed jobs with **no accepted result**.
The unconstrained native child exits0 and the diagnostic worker refuses
publication; missing material produces native error output and is stopped.
Negative assertion PASS means invalid setup did not yield accepted engineering
output; it is never a passing physical solution. All12 native attempts are
retained: first pilot, retry, five original-family and five corrected-family jobs.
Packaging launches no native solver or plot process.

## Provenance and replay

Each case retains capture/spec/inputs/work, raw output/progress/monitor/error
files, accepted receipts/artifacts where present, run reports, exact frozen nine
execution-source files and exact executed runner copies. Historical Python uses
`.py.txt` suffixes so formatting tools cannot rewrite it. Only released
`owner.lock` files are excluded; accepted numerical/raw data are never edited.
Original absolute paths/Git heads/PIDs remain historical observations.

[Registration](registration/) retains all three execution plans, original
positive/negative proposals and the [required family correction](registration/positive/mesh-family-erratum.json).
[Runtime proof](runtime-proof/runtime-receipt.json) pins ccx2.23 arm64 and seven
image/dependency hashes. The version-only exit201 probe is distinct from native
solve exit0. Executables/libraries are not duplicated here; reproducing native
execution requires the matching admitted local runtime. Whole-app seal admission
is separate, retained in runtime-proof/admission.json and project evidence.

The [sampling-null audit](qualification/coarse-sampling-nullmode/audit.json),
[source excerpts](qualification/coarse-sampling-nullmode/source-proofs.json) and
[projection diagnostic](qualification/coarse-sampling-nullmode/projection.json)
explain the legacy failure. A null mode of the sampled bilinear form is shown;
no stiffness condition number or solver amplitude-selection mechanism is claimed.
Projected residuals are not substituted for original solver fields.

[verification.json](verification.json) rechecks all seven copied accepted cases:
three corrected cases PASS eligible, four legacy cases UNAVAILABLE/ineligible.
It separately rechecks both corrected native negative assertions and the first
parser failure. The current public runner's `load_accepted(job)` reparses DAT
and verifies every accepted input/artifact hash without requiring current source
hash equality. [copy-proof.json](copy-proof.json) binds every copy to before/after
source hashes; [inventory.json](inventory.json) hashes every archived file except
itself. No source/raw bytes changed during packaging.

Full third-party papers, full manuals and source archives remain in ignored
research storage. Only factual receipts, short GPL source excerpts and the
[source license](registration/positive/ccx-source-license.txt) are retained here.
[Reviewed plots](plots/) show the corrected displacement refinement, fine nodal
displacement/stress probes and explicitly invalid legacy field. Their exact
postprocessing source, raw-data hashes, source inventories and render monitor
are retained alongside the PNGs. No solver ran during plotting. The original
pre-plot inventory and artifact summary are preserved in provenance/.
