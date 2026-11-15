# Aerodynamic regression benchmarks

Prompt27 suite v1 is preregistered in `benchmarks/aerodynamics/suite.json` before
running any new27 solver results. Its original SHA256 is
`144df1aa4ef12a539c1e2c355d84f68a37ff9ef4ac375942139ce959ccde09ec`.
Registration status is PENDING and remains immutable; execution evidence is a
separate report. Expected numerical values come from the already accepted24/25
snapshots, not newly observed27 outputs. They are regression goldens, not truth.

## Cases and categories

| Case | Primary documented basis | Local regression model |
| --- | --- | --- |
| Symmetric0012 | [NASA TM X-3284](https://ntrs.nasa.gov/api/citations/19760003945/downloads/19760003945.pdf), four-digit profile definition | Saved project's sharp0012 root,0.2m physical chord, normalized DAT chord1, Re500000/Mach0, alpha-2..4deg. Sharp closure is an explicit variant. |
| Lifting4412 | [Drela/Youngren XFOIL primer, Units](https://web.mit.edu/drela/Public/web/xfoil/xfoil_doc.txt) | Finite-TE4412, chord1, Re500000/Mach0, alpha0/1/2/3deg; current Ncrit9/trips1/1,160panels/ITER100 declared. Historical defaults not all stated. |
| Finite wing | [OpenVSP3.56.0 TestVSPAeroSharpTrailingEdge](https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/examples/scripts/TestAnalysisVSPAERO.vspscript) | Documented section area25/root=tip3 gives full area50/span50/3. Adapted explicit SI, domain sharp0012,33x6mesh,8wake nodes/5iterations, alpha0/4/Mach0.1. |

The finite-wing source test uses finer69/16 tessellation and does not publish a
coefficient accuracy target. The local adapted case and its actual25 outputs are
identified explicitly. No equality to an unstated published force is claimed.

Each frozen specification preserves geometry/revision/input hashes, operating
conditions and their provenance, solver/build identities, discretization,
transition/wake settings and reference quantities. Original job directories are
versioned in examples; receipt/spec hashes in the suite refuse unnoticed changes.
Copies in a new benchmark run get new job/case UUIDs, preserving the physical
inputs/settings. Native output and strict accepted receipts are retained anew.

Evidence categories stay independent:

- Numerical regression: the three actual local reruns, differences against fixed
  goldens, raw-text agreement and unit/sign invariants. A historical same-code
  example is qualified separately inside this category.
- Code-to-code: PENDING. No same-scope independent second-code pair is configured.
  XFOIL2D versus VSPAERO3D is not an interchangeable comparison.
- Experiment: PENDING. No matched measured dataset with full transition/flow
  conditions and attributable uncertainty has been adopted. The NASA0012
  candidate resource returned HTTP502 during this task's web fetch; no measured
  value or tolerance is invented. This does not block the requested small local
  numerical regression suite, but it prevents a physical validation claim.

## Criteria fixed before new results

For each stored coefficient, accept `abs(new-reference) <= absolute + relative *
abs(reference)`. Missing, extra, nonfinite or misclassified quantities fail the
regression. Report signed and absolute differences, allowance, and relative error
(unavailable when the reference is zero).

| Quantity | Absolute floor | Relative term | Engineering basis |
| --- | --- | --- | --- |
| XFOIL cl, cm(c/4) |0.0001 |0 | One native printed polar quantum. |
| XFOIL cd |0.00001 |0 | One native printed drag quantum. |
| VSPAERO CLi/CLtot |5e-10 |1e-8 | Conservative repeatability budget for order0.1 coefficients, above12decimal print rounding. |
| VSPAERO CDi/CDiw/CDo/CDtot |5e-12 |1e-8 | Same relative budget with a smaller drag-scale absolute floor. |
| VSPAERO CMytot |5e-11 |1e-8 | Moment-scale floor with the same relative repeatability budget. |

These are integration repeatability budgets under fixed versions, single CPU,
geometry, mesh and sweep history. They are not discretization-error estimates,
experimental uncertainty or aerodynamic accuracy promises. Never widen them to
make a new result pass. An actual failure must remain visible until its cause is
understood; a changed physical/reference model requires a separately reviewed
new suite version.

Independent invariants fixed in the manifest:

- Nominal normalized DAT chord1 (1e-9), from the shared leading point to the
  trailing-edge midpoint; symmetric profile mirror coordinates1e-10.
  The physical0.2m chord stays separate; there is no solver SCAL to0.2.
- At alpha0, symmetric cl/cm magnitudes <=1e-4. Opposite-alpha cl sum <=2e-4,
  cd difference <=2e-5: two printed quanta. Positive/negative alpha lift signs
  and positive profile drag must agree independently of golden magnitudes.
- Wing geometry/reference span, area and chord independently derive from the
  captured parameters, with1e-10 SI unit tolerances. Native geometry is already
  independently measured in25 and its captured byte/hash is retained.
- Re=rho*V*MAC/mu and Mach=V/a; check native Re/1e6 after conversion within1e-6
  and Mach within1e-12. These are formatting/unit budgets.
- At alpha0, finite-wing lift/induced drag/moment vanish within their absolute
  floors. At4deg, lift and induced drag are positive. CDtot equals CDi+CDo within
  3e-12, conservatively covering the three12decimal roundoff terms. CDiw is an
  alternate report, not added. No cross-method moment-sign equivalence inferred.

The older primer's rounded Cl0.80/Cd0.0082 at3deg keeps24's already declared
absolute0.02/0.0006 bands for historical version, coordinate/panel/default
differences. It is a qualified same-code-family example, not an experiment or
independent-code accuracy gate. Its difference is reported separately; never
replace the exact local golden with that rounded value.

## Reproduction and version upgrades

The runner and final evidence are added after this preregistration checkpoint.
It must require the suite SHA, verify dependencies, execute the three cases
serially in their existing isolated workers, independently read native polar
text and retain actual statuses/differences. Missing binaries are PENDING, not
passed. Case changes/refused hashes are failures, not automatic baseline updates.

For a version upgrade:

1. Preserve this suite, its Git commit/SHA, old source/build receipts, all raw
   jobs and result differences. Install a candidate in a separate local prefix.
2. Verify the candidate's primary APIs, architecture, source/build hashes and
   supported physics; rerun the native geometry/unit/sign checks first. Update
   the adapter only for actual required integration changes.
3. Prepare a new candidate suite version with unchanged geometry, sampling,
   physical conditions, transition, mesh, references and sweep history. Retain
   old expected numerical values and these criteria for the first comparison;
   record changed solver identities explicitly before seeing candidate results.
   The v1 runner deliberately rejects any changed frozen spec; candidate support
   requires a reviewed version-binding/capture change alongside the adapter.
   Do not bypass that guard or describe an unimplemented candidate runtime as
   compatible. Keep the old expected values/criteria when adding that support.
4. Run all three small cases serially with the same benchmark command and the
   candidate suite's explicit SHA. Save a new output/evidence directory. Report
   every old/new value/difference, statuses and resource observations.
5. Investigate sign/unit/parser/execution failures. Do not tune physics settings
   or tolerance to fit old coefficients. If the solver intentionally changes the
   numerical/reference model, document the cause, primary release/source evidence
   and changed predictions; preserve the failed old-baseline comparison.
6. Only after review, version new expected values as a new numerical baseline.
   Repeat categories remain separate. An upgrade does not turn PENDING
   independent-code/experimental checks into passes or establish flight validity.

The complete raw27 run is still PENDING at this preregistration commit.

## Observed execution after preregistration

Numerical suite: PASS. All three cases executed serially with actual compatible
local binaries.47reported coefficients match the frozen numerical goldens
exactly at their recorded precision, and independent native-text values agree
with accepted result values.21independent geometry/unit/sign/identity checks
pass. Numerical-check coverage matches the captured baseline; finite-wing0deg
still has one history sample and aggregate `not_run`, not a fabricated pass.

| Selected point | Actual reported values | Maximum golden difference in its complete sweep |
| --- | --- | --- |
| Symmetric0012,0deg | cl0; cd0.00613; cm(c/4)0 |0 across21coefficients |
| Lifting4412,3deg | cl0.8066; cd0.00820; cm(c/4)-0.1002 |0 across12coefficients |
| Finite wing,4deg | CLtot0.295741007860; CDi0.004937215310; CDo0.011037149333; CDtot0.015974364643; CMytot0.009270822408 |0 across14coefficients |

The separate historical primer example differs by+0.0066cl and0cd and satisfies
the pre-existing qualified bands. That is a same-code-family comparison at
partly unspecified historical defaults; independent-code and experimental
categories remain PENDING. No physical validation is established.

The first run exposed a checker integration error: using x-coordinate extent as
the nominal chord for a normal-offset cambered NACA contour gives1.0004606178.
Correcting the geometry definition to leading-point/trailing-midpoint gives1.0.
The original first-run failure is retained in prompt27-first-run evidence.
No solver, airfoil, sampling, physical setting, golden value or tolerance changed;
the preregistered suite SHA remains identical. A focused recorded-real test
guards against reintroducing that incorrect bounding-box interpretation.

Final native solve durations:0012 0.1066s/peak8847360bytes;4412 0.0677s/
peak8830976bytes. Finite-wing Analysis Manager3.9884s, worker peak97009664bytes,
native child peak67600384bytes, separately observed maxima, not a summed cap.
The API does not expose native solver exit code; the retained field is null,
distinct from successful adapter execution and verified outputs.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_aero_benchmarks.py \
  --suite-sha256 144df1aa4ef12a539c1e2c355d84f68a37ff9ef4ac375942139ce959ccde09ec \
  --worker-python "$PWD/.venv-vsp/bin/python" \
  --work-dir tmp/aero-benchmark-repeat --examples tmp/aero-benchmark-repeat-cases \
  --evidence tmp/aero-benchmark-repeat.json
```

Use new output directories. The runner refuses changed criteria before launching
any solver. Unavailable compatible workers/binaries are PENDING (exit2), never
passed; invalid changed cases/integration failures are FAIL (exit1). All results
and diagnostics remain available. It records source-file hashes and working-tree
state as well as the Git commit, so an uncommitted execution is not attributed
solely to that commit.

See [actual jobs](../examples/aerodynamic-benchmarks/README.md),
docs/evidence/prompt27-benchmarks.json and the27progress/decision records.
