# Actual isolated2D XFOIL cases

These three saved local jobs contain actual native XFOIL6.996 output, not synthetic
predictions. Source6.996 prints banner7.00; the exact build digest is in each spec.
See [method, reference and limits](../../docs/isolated-airfoil-analysis.md).

- `reference-4412`: documented rounded primer regression, Re500000/Mach0,
  finite-TE NACA4412, alpha0..3, Ncrit9/trips1/1,160nodes/ITER100.
- `project-0012-root`: saved v0.1 wing's sharp NACA0012 root at0.2m chord,
  chosen demonstration Re500000/Mach0, alpha-2..4, same transition/paneling.
  Source component/revision/hash are captured; no actual flight atmosphere assumed.
- `underiterated-4412`: real ITER5 run with failed0/1/2deg and successful3..6deg.
  Failed coefficients/pressure stay null, while raw unconverged iterates remain.

Each directory preserves spec/record/accepted-result hashes, copied source/solver
inputs, raw worker directory and accepted artifacts. Read `artifacts/airfoil-results.json`
for point status; raw-cp files alone do not establish convergence. Execution may
complete while numerical checks fail. Physical validation is not established.

The original machine's absolute executable path is provenance. Reproduction on
another setup requires a newly verified build/case; do not edit/replay immutable
saved specs to claim the same result. Static plots:
[reference](../../docs/assets/prompt24-reference.png),
[project section](../../docs/assets/prompt24-project-section.png),
[failed points](../../docs/assets/prompt24-failed-points.png); SVG counterparts exist.

These are isolated section coefficients with XFOIL spline/panel representation,
not full-wing/aircraft forces, stall certification or physical validation.
