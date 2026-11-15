# Isolated airfoil analysis

Prompt24 adds a real local XFOIL adapter to the [job system](analysis-jobs.md).
Results are explicitly isolated2D section coefficients, not wing or aircraft
performance. There is no new native analysis panel/MCP tool; the later viewer task
will consume these records. No physical validation is established.

## Installed build and primary sources

The author currently supplies
[XFOIL6.996](https://web.mit.edu/drela/Public/web/xfoil/). Its source archive was
downloaded over author HTTPS,673006bytes, SHA256
`0feb71b58070d8514d830fcb0b609a10a11399d362493d7b9bbfb7343dff3f23`.
This pins the inspected bytes; no published author digest was found. The page's
673003byte label differs from the actual673006bytes and is not used as a checksum.
The author distributes XFOIL under GPL; no solver binary is committed or published.

No executable/compiler was initially installed and Homebrew has no XFOIL formula.
Installed native Homebrew GCC16.2.0, isl0.28, mpfr4.2.2, libmpc1.4.1. GCC bottle
SHA matches the published Homebrew manifest. Existing lz41.10.0 and Homebrew X11
libraries are preserved/reused. FreeCAD's Qt/Python and Prusa/Blender are untouched.

`scripts/build_xfoil.py` builds one target at a time, double precision, with
`-O2 -std=legacy -fallow-argument-mismatch -fdefault-real-8`; no fast-math. It uses
the upstream gfortranDP plot target, explicit X11 include/link paths and upstream
frplot0 stub (TS-frequency plotting disabled; boundary-layer/e^n solve retained).
No Fortran source is modified. Initial link lacked libSystem; explicitly setting
the installed Xcode SDK syslibroot resolves it. Actual SDK version is15.2, despite
the host's newer macOS. The reproduced build takes14.28s and yields Mach-O arm64.

Runtime executable: `.deps/xfoil-6.996-arm64/bin/xfoil`, with adjacent build.json
under its prefix. Source `VERSION=6.996` is formatted as Fortran F5.2, displaying
**7.00** in banner and polar headers. Inspection requires the pinned source/build
receipt and executable digest as well as that banner; it does not invent a7.0
release. The exact binary hash participates in adapter identity and case cache.

Primary docs checked2026-11-15: author's
[primer](https://web.mit.edu/drela/Public/web/xfoil/xfoil_doc.txt),
[sample sessions](https://web.mit.edu/drela/Public/web/xfoil/sessions.txt),
[version notes](https://web.mit.edu/drela/Public/web/xfoil/version_notes.txt), plus
downloaded6.996 README, Makefiles, src/xfoil.f, xoper.f, iopol.f and CPDUMP.
The exact shipped source verifies defaults, convergence-gated polar writes,
headless PLOP G, PPAR/PANE/PSAV, fixed TYPE1, VISC/MACH/ITER/VPAR/N/XTR,
ALFA/PACC/CPWR and quarter-chord moment reference. The old primer is cross-checked
against this installed source rather than treated as current API documentation.

## Input and geometry contracts

`AirfoilConditions` requires physical chord in meters and either explicit chord
Re/Mach, or speed plus sourced density, dynamic viscosity and sound speed.
`Re=ρVc/μ` and `Mach=V/a` derive dimensional cases. Extra Re/Mach must agree to
1e-6relative/1e-10absolute or the overdetermined case refuses. No ISA, temperature,
viscosity, density or dimensional force is invented. Explicit Re/Mach mode with
Mach0 is an incompressible case, not an inferred zero-speed atmosphere. See NASA
[Reynolds](https://www.grc.nasa.gov/www/k-12/airplane/reynolds.html) and
[Mach definitions](https://www.grc.nasa.gov/www/k-12/airplane/mach.html).

Initial software bounds: chord0.001–100m, Re1000–1e8, Mach0–0.5,1–25monotonic
angles within±30deg, adjacent steps≤2deg, three decimal places,100–240panel nodes,
ITER1–200, Ncrit1–14 and upper/lower trip x/c0–1. These are bounded input limits,
not a validated operating envelope. Every transition setting is explicit.

`capture_case` takes a validated `AirfoilProfile`, preserving normalized points,
trailing-edge convention, original source bytes/hash/name and normalization
operations. Solver input uses normalized x aft/y up and implied unit chord;
physical chord is used in conditions, never a SCAL of the coordinates. A sharp
profile repeats its first endpoint only to serialize the open coordinate list.
XFOIL PANE fits its own spline/panel representation, saved as paneled.dat. The
native CAD polygon and canonical geometry are unchanged; their representations
are not claimed identical to the solver's fitted curve.

Standalone source identity is the normalized profile snapshot. Optional canonical
CAD root binding requires a named WingComponent, matching revision/hash/mm/FRD/deg,
exact domain NACA points/TE and root chord. Other CAD section bindings refuse in
this initial adapter. Source profile/geometry, solver DAT and duplicated condition/
reference/fluid-source fields are cross-checked again in the worker. Original
CRLF source bytes survive. Profile names cannot become commands: filenames and
solver labels are fixed, and numerical commands use validated finite values.

## Execution, gaps and storage

Register `binary.adapter` with a `JobManager` using a verified `XfoilBinary` from
`inspect_binary`. The worker checks the executable hash and starts the native
solver in its existing owned lease group, with graphics off, fixed Re/Mach and
one-thread environment. It feeds a saved argument-free command file, preserving
raw stdout/stderr separately from NDJSON progress. No second Python/Qt inside
FreeCAD is installed and no shell command is interpolated.

The requested gradual sequence warm-starts following points using XFOIL's current
boundary-layer state, including after a failed point. Ordering is part of exact
case identity. There is no automatic retry, guessed polar or interpolation over
gaps. PACC writes only converged viscous points in this source. The parser matches
those rows to requested angles, checks header Re/Mach/trips/Ncrit, finite values
and nonnegative drag, and parses available Cl/Cd/pressure drag/Cm plus160(or
requested count) pressure samples. Missing requested rows become nonconverged
with null coefficients/pressure. Missing/corrupt files or unsupported formats fail
execution instead of fabricating numerical failure data.

The nine-column upstream polar's transition heading disagrees with its data
ordering. Those columns are preserved raw and are not given misleading parsed
labels. Cp output contains normalized input x and Cp, not y/arclength or a proof
of pressure-force integration. Raw CPWR files after failed iterations can contain
unconverged iterates; only converged points expose parsed pressure.

Raw command input, original and solver coordinates, repaneled nodes, polar,
pressure files and log are retained beside immutable accepted receipts and
airfoil-results.json. Native log≤2MiB; parent work≤8MiB, existing store/protocol/
deadline limits apply. Actual cancellation/timeout remove the owned native solver
and retain partial raw files without an accepted result. A negative converged Cl
is a valid numerical output, not a timeout/failure.

Execution/numerical/physical states stay separate. An intentionally under-iterated
sweep may finish execution with numerical_checks=failed, preserving successful
points and null failures. Physical status remains not_validated. Freshness follows
last-declared geometry/settings; exact repeats of the same stable case/revision/
inputs/settings/binary reuse existing output only. New case IDs are independent,
and no approximate or cross-version cache reuse occurs.

## Reference and observed results

Before running the saved project's profile, reproduce the primer's Units example:
NACA4412, chord1, Re500000, alpha3. Current explicit settings are Mach0, Ncrit9,
trips1/1,160panels, ITER100; the historical paragraph does not separately state
all those defaults or paneling. Its rounded Cl0.80/Cd0.0082 is a solver regression
reference, not an experiment. Predeclared absolute bands0.02Cl/0.0006Cd account
for its rounding, historical version and coordinate/panel sampling; they are not
accuracy bounds on real flow.

Direct native NACA command gives0.7995/0.00824. The final immutable normalized
81samples/side finite-TE domain-profile run gives **Cl0.8066, Cd0.00820,
Cm(c/4)-0.1002**. Both satisfy the declared rounded reference; the source/sampling
difference is retained rather than forcing coefficients. Final native solve
0.0691s, peak RSS8830976bytes. Full outer-worker overhead is recorded separately.

Only then analyze the saved v0.1 project's NACA0012 sharp root,0.2m chord at
**chosen demonstration** Re500000/Mach0, Ncrit9/trips1/1. Seven actual points
-2..4deg converge; at0deg Cl0, Cd0.00613, Cm0. Source revision
47cacf34-c6b9-4f0b-8ac9-029fb03b5ebc and native/manifest hashes remain unchanged.
This uses no measured user flight conditions and includes no span/tip/3D effects.
Native solve0.1050s, peak RSS8847360bytes; not an OS cap or large-case benchmark.

The real ITER5 NACA4412 sweep has failed0/1/2deg with null data and converged
3/4/5/6deg. A negative-alpha converged Cl is separately retained in the project
section. Real native-solver cancellation and0.6s job timeout pass, as do exact
repeat cache/stale-context/missing-binary checks. Portable fixtures test malformed
and inconsistent inputs; mocked binary identity and deleted-row fixtures are
explicitly not live solver evidence.115core tests pass in both interpreters.

Matplotlib plots use verified accepted artifacts, show assumptions/revision/hash,
and break curves at null points. PNG layout is visually inspected; SVG exports
receive structural checks.
They are static snapshots, not live applicability indicators.

![Documented reference](assets/prompt24-reference.png)
![Retained failures](assets/prompt24-failed-points.png)

Evidence: docs/evidence/prompt24-xfoil.json, dependency/core/SDK/static/preservation
records. [Saved raw cases](../examples/airfoil-analysis/README.md) contain complete
input/output and receipt snapshots. Reproduce build and acceptance:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/build_xfoil.py --archive tmp/prompt24/xfoil6.996.tgz --build-dir tmp/fresh-xfoil-build --prefix .deps/fresh-xfoil
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_xfoil.py --binary .deps/fresh-xfoil/bin/xfoil --work-dir tmp/fresh-xfoil-check --example-dir tmp/fresh-xfoil-cases --evidence tmp/fresh-xfoil-check.json
PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=tmp/matplotlib /path/to/matplotlib/python scripts/plot_airfoil_analysis.py --job-dir tmp/fresh-xfoil-cases/project-0012-root --output tmp/section.png
```

The build utility uses the audited Python3.13/macOS arm64 toolchain. Plotting uses
existing host Matplotlib3.11.2 in its separate interpreter, not a core dependency.
No distribution, upload, physical manufacturing or aerodynamic certification.
Near separation/stall, transition bubbles, roughness, compressibility and source
paneling require further study; numerical convergence alone establishes no such
accuracy. Full-wing aerodynamics is the next prompt25, behind this recorded gate.
