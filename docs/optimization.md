# Constrained discrete preliminary design optimization

Prompt40 uses a small standard-library constrained enumeration around the
benchmarked prompt36 calculator and prompt39's supervised span study. No actual
multidisciplinary coupling justifies adding OpenMDAO. The method is
stdlib.constrained_discrete_enumeration/1, compatible with Python3.10+ and checked
in the installed3.13.0/3.13.18 runtimes. It uses no gradients; gradient validation
is not applicable. The selected algebra is deterministic. Enumerating a modest
explicit grid also retains failed/infeasible points without assuming smoothness.

First, the independent known-answer problem minimizes (x−0.3)² with x≥0.5 over
0..1 and grid0,.25,.5,.75,1. Its constrained minimum is x=.5. That proof is saved
before any actual wing design calculations.

The actual design example varies the source release wing's full span from800 to
1300mm at50mm intervals. It minimizes required shaft powerW with fixed25N required
lift at20m/s, maximum shaft power100W and maximum wing loading170N/m², plus the
provided propulsion/flow envelope. Force balance solves CL for the same weight at
each point, so lift cannot collapse to improve the objective. All aerodynamic
coefficients/atmosphere/weight remain explicit assigned analytic inputs, not
measured vehicle data or recomputed aerodynamic coefficients. New native BREP
rebuilding is not part of this profile.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_optimization.py \
  --manifest examples/release-v0.1/project/release.awb.json \
  --template benchmarks/performance/analytic-aircraft.json \
  --case-budget 16 --time-budget-s 30 --directory <fresh-design-study>
```

One3case measured pilot precedes the11case grid; one additional fresh calculation
re-evaluates the selected point. The15actual analysis attempts fit a16case/30s
budget. The scalar known-answer benchmark and subsequent selection over saved
results are separately bounded read-only/math operations. Every actual evaluation
retains prompt39's candidate revision/job/input/results/source snapshots. Failure
or unavailable prediction excludes that point; invalid callbacks/units/margins
are retained as failures. No source design is automatically replaced.

The winner undergoes a new public preliminary calculation in independent-study.
A separate50-digit Decimal calculation uses D/W=CD/CL and independently reproduces
propulsion interpolation, comparing required power at1e−12 relative/absolute.
An analytic continuous-area optimum is reported only as a mathematical comparison.
The design result claims the best feasible **evaluated grid point**, not continuous
convergence, a global aircraft optimum, physical feasibility or flight safety.
No real-engine optimization, trim/stall, structural or fatigue claim follows.
