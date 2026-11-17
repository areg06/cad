# Bounded preliminary span sweeps

Prompt39 uses the existing validated wing parameter model and prompt36's saved
linear-lift/parabolic-drag force/power calculator. Each candidate receives an
actual new domain geometry revision and its own saved calculation. This initial
profile assigns the same explicitly chosen analytic coefficients to each listed
configuration; it does not recompute aerodynamics or establish a real vehicle's
coefficient invariance. Ranking is conditional on that assumption.

The source is the existing release wing/native pair. Only its copied domain
parameters change; source files and the active CAD document are never replaced.
New candidate native BREP rebuilds are not performed by this runner. Inspect a
candidate-project.json and its metrics before separately choosing to apply it.
The runner exposes no automatic active-design replacement or remote execution.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_span_sweep.py create \
  --manifest examples/release-v0.1/project/release.awb.json \
  --template benchmarks/performance/analytic-aircraft.json \
  --spans-mm 900 1100 1300 1100 --weight-N 25 --speed-m-s 20 \
  --case-budget 4 --time-budget-s 10 --directory <fresh-study>
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_span_sweep.py run \
  --directory <study>
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_span_sweep.py cancel \
  --directory <study>
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_span_sweep.py run \
  --directory <study> --resume
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_span_sweep.py inspect \
  --directory <study>
```

The CLI shows the full candidate list, unique count, case/time budgets, work
estimate, constraints, measured active time and ranked metrics. Duplicate spans
stay visible but use one fingerprint. Source manifest/native digests, operating
conditions, assigned model, constraints and16 implementation files bind the
context. Geometry revisions depend on the exact proposed parameters; jobs bind
revision and input hashes. Changed source files or implementation/settings refuse
reuse. Cached results undergo existing saved-study hash checks and algebra replay,
and geometry/job/input records must match the reconstructed candidate.

One lightweight standard-library child executes at a time. This profile launches
no native/heavy aerodynamic solver or FreeCAD. Case budget counts attempts,
including cancelled or invalid points; resume does not reset it or cumulative
active time. The child stops on cancellation/deadline/log bounds and is reaped;
bounded process cleanup/final validation can add bookkeeping time beyond the
evaluation deadline. Each attempt retains its job/log/execution/failure data.
Orderly cancellation resumes with an explicit --resume. An unclean controller
death with unknown outcome fails closed for inspection instead of killing a
persisted PID or inferring success. A process lock prevents concurrent owners.

Initial studies allow at most4unique cases/attempts. Larger lists/budgets, up to16,
require --prior-cost pointing to a compatible study with at least2verified
completed points and observed active time. The initial2s/case estimate is labelled
unmeasured. Workspace is limited to32MiB/1600entries; input JSON/log bounds and
strict schemas apply. Links inside an owned study are refused.

The example weight25N and atmosphere/coefficients are chosen preliminary inputs,
not measured aircraft data. Each point solves CL for the fixed required lift;
minimum required shaft power is ranked only when that lift, power and wing-loading
constraints hold and the declared alpha/Re/Mach/speed/propulsion bounds permit
the point. Missing/out-of-envelope predictions remain unavailable. CLmax, pitch
trim, physical stall, structure and flight safety remain unassessed.

Domain-invalid spans are preserved as failed points rather than omitted; a study
can finish with failures. Inspect failed_unique and point status, not only the
study's complete flag. Synthetic test seams are distinct from actual mathematical
child calculations and actual public cancellation/resume observations.
