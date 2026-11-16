# Modal and steady thermal verification archive

**Modal reference: PASS. Steady thermal reference: PASS.** These are separately
checked mathematical benchmarks, with no physical validation or material
allowable established. The first modal study's parent FAIL is preserved alongside
its completed, accepted native worker result; it is not rewritten as a full study.

## Modal reference

The final three-level [modal study](studies/modal-study-02/study.json) compares
the first weak-axis natural frequency with the Euler–Bernoulli cantilever value
**8.153807054677 Hz**. The registered beam is 1×0.02×0.01 m, E=200 GPa,
Poisson ratio=0.3 and density=7850 kg/m³, with a full translation clamp, no
load or prestress. C3D20R meshes contain 80, 270 and 640 elements.

| Level | First frequency (Hz) | Relative analytical error |
|---|---:|---:|
| coarse | 8.173528 | 0.241862% |
| medium | 8.164947 | 0.136623% |
| fine | 8.162667 | 0.108660% |

Fine error is **0.108660%**, below the 1% limit. Medium/fine relative change is
**0.0002793204721 (0.0279320%)**, below 0.5%. All six requested modes at each
level are retained, positive, real, ordered and complete; normalized clamp motion
is zero and first-mode Z participation exceeds 0.99. Near-zero or negative modes
are refused rather than removed by a lower-frequency filter. Independent physical
mass-normalization verification is not claimed.

Mode vectors and `mode1-visualization.csv` are retained. Display normalization
divides by a maximum nodal norm solely for visualization. **No physical vibration
amplitude is defined**, and an exaggerated mode shape is not an actual displacement
prediction. The analytical model omits shear, rotary inertia, attached mass and
prestress. This benchmark establishes no flutter or fatigue capability.

## Steady thermal reference

The independently checked [thermal study](studies/thermal-study-01/study.json)
uses a 0.1×0.01×0.01 m rod, conductivity 10 W/(m·K), 300 K at x=0 and 400 K at
x=0.1 m, insulated sides and no heat sources. Full-integration C3D8 meshes contain
4, 32 and 256 elements. Conductivity is an independent thermal property, with
explicit units/provenance; structural stiffness and appearance cannot supply it.
No unsourced temperature dependence, density or heat-capacity input is invented
for this steady case.

| Level | Interior gradient (K/m) | Mean qx (W/m²) | Cold external heat (W) | Hot external heat (W) |
|---|---:|---:|---:|---:|
| coarse | 1000 | -10000 | -1 | 1 |
| medium | 1000 | -10000 | -1 | 1 |
| fine | 1000 | -10000 | -1 | 1 |

Printed nodal temperatures match the linear analytical field. Both shared-node
refinement changes are **0 K at retained print precision**. Flux/reaction signs,
all integration-point fields, prescribed temperatures, interior residuals and
global heat balance pass their separate fixed criteria. Positive RFL is heat
supplied to the body: hot +1 W, cold −1 W. All three native STA/CVG records show
completed step1/increment1, procedural times1 and two iterations. Solver residual
percentages are retained as diagnostics, not substituted for the independent
equation/field checks. This representable linear field is a patch test; there is
no inferred asymptotic order, Richardson extrapolation or GCI.

## Original failure and retention

[modal-study-01-parent-failed](studies/modal-study-01-parent-failed/study.json)
contains the first pilot only. Its native solver exited0 and the worker published
a valid accepted result; the parent then FAILed because its strict comparison
omitted the accepted receipt's `authority=adapter_report`. Its original run/study
FAIL, raw output, accepted receipt and frozen code remain unchanged. The
[read-only replay](verification.json) verifies that exact accepted job after the
comparison fix. The [focused correction evidence](qualification/receipt-fix-regression.json)
is retained separately. A fresh execution plan preceded the full modal and
thermal cohorts; numerical conditions and criteria were not tuned.

All **seven actual native attempts** are retained, including the failed parent
pilot. Every case includes capture/inputs/spec/work, native raw DAT and auxiliary
files, logs/progress/monitors/process markers, accepted artifacts/receipts,
run reports and exact frozen execution-source/runner/shared-harness copies.
Historical Python copies keep `.py.txt` suffixes so formatters do not edit them.
Only seven released `owner.lock` files are excluded.

The largest retained native modal child used **108,888,064 B** (108.89 MB decimal)
and 0.686757 s; the thermal maximum was **10,076,160 B** and 0.030774 s. All native
pressure observations were normal1, and source guards/fresh owned PID/group
absence passed. Limits remain 512 MiB sampled child memory, 120 s native/140 s
parent and 8 MiB work. Sampled memory is not a hard OS cap; no larger-model
capacity is inferred. Packaging launched no solver, test, plot or GUI process;
the root's separately recorded test matrix could run concurrently.

## Provenance and independent inspection

[Registration](registration/) contains both selected protocols and both execution
plans. [Runtime proof](runtime-proof/runtime-receipt.json) retains the pinned native
CalculiX 2.23 arm64 identity, numerical library closure, version-only probe and
separate whole-app admission. Executables/libraries are not duplicated here.
Full third-party manuals, analytical papers/pages and source archives remain in
ignored research storage; factual source receipts/excerpts and GPL license text
are retained with each protocol.

`scripts/check_structural_references.py load_accepted(job)` is the read-only
Python function used for archive replay. It verifies every captured input and
accepted artifact hash, reparses raw DAT and recomputes the corresponding feature
assessment without launching or inspecting the installed solver. The public
runner's `inspect` command can be used according to its `--help`; native actions
require their explicit pinned plan and are separate from replay.

[verification.json](verification.json) records all seven independent replays and
their original parent states. [copy-proof.json](copy-proof.json) proves original
source bytes/modes did not change before/after copying and replay.
[inventory.json](inventory.json) hashes every retained file except itself.
Plots will be added separately after the test matrix; no in-progress plot folder
was read or changed in this initial snapshot.

No hot-engine life, thermal stress, creep, fatigue, flutter, printed-part strength
allowable, general rank certificate or physical validation follows from these
two bounded homogeneous benchmarks.

## Final factual clarification and snapshot history

The [modal precision clarification](registration/modal-beam/output-precision-clarification.json)
corrects the original fact note: observed unscaled Fortran E14.7 rows such as
`0.8173528E+01` carry **seven significant digits**, not eight. The original
`modal-facts.json`, protocol, tolerance and numerical output are unchanged;
the pre-clarification benchmark inventory is retained beside the correction.
The [full native summary](qualification/native-summary.json) records the final
cohorts separately from the failed first parent study.

The initial 428-file archive manifest, copy proof, README and artifact evidence
are preserved under [history](history/). This update adds factual documentation
and the observed summary only; all seven case/job/raw/source trees retain their
original bytes. Current inventory includes that snapshot history.

## Presentation status

Actual normalized `mode1-visualization.csv` exports are delivered with explicit
VISUALIZATION ONLY / no physical vibration amplitude labels. Optional PNG
previews are **PENDING**, because macOS pressure2 refused the renderer before
any child or Matplotlib import. No manual PNG review is claimed. See
[presentation/status.json](presentation/status.json), exact source/replay proof
and preserved preflight observations. Both independently defined native
reference completion gates PASS; optional preview generation is separate.
