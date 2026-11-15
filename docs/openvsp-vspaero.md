# OpenVSP/VSPAERO compatibility and first wing study

Prompt25 runs actual single-wing studies through OpenVSP's Analysis Manager in
an independent process. Geometry agreement with native CAD is checked before
solver launch. Outputs retain their solver definitions and numerical limitations;
physical/flight validation is not established. There is no new native panel in25.

## Verified distribution and Python boundary

Official [download page](https://openvsp.org/download.php) currently links
OpenVSP3.56.0/macOS15/ARM64/Python3.13. Downloaded ZIP94650803bytes, observed SHA256
`ed37928d306a7a1d4a916ad66d0ba02ec95c569f84a7ea0fe55a9e72940b47d0`.
All935ZIP entries pass CRC,229844675uncompressed bytes. No published author digest
was found; this records author HTTPS bytes rather than claiming a published hash.
Local root: `.deps/OpenVSP-3.56.0-MacOS`. Native vsp, vspaero and _vsp.so are arm64
and pass actual strict signature verification. No distribution is published here.

Separate `.venv-vsp/bin/python` is Python3.13.0 with NumPy2.5.4, pinned under
integrations/openvsp/requirements.txt. The shipped SWIG vsp.py supports its
standalone import branch and loads the non-graphics _vsp.so with NumPy. We use
that branch and explicit SetVSPAEROPath; optional convenience/helper packages are
outside this integration. FreeCAD remains Python3.13.18/Qt6.11.3 and receives no
solver, NumPy or second-Qt installation. Actual ABI probe and worker imports pass.

Preserve a virtualenv executable's invocation path when launching: resolving its
symlink chooses the base interpreter and loses its packages. The job manager now
retains the absolute configured path. A real nested-venv synthetic lifecycle
test verifies the supervisor and adapter both retain the selected Python prefix.
Core package imports explicitly forbid VSP, NumPy/SciPy and host/GUI modules.

Actual solver reports **VSPAERO7.2.2**. Its -version query intentionally exits1,
as verified in the selected release source. Executable/API/wrapper hashes and
Python/NumPy versions are immutable case inputs. Missing/changed binaries refuse.

Primary documentation inspected2026-11-15:
[3.56 release](https://openvsp.org/blogs/announcements/2026/11/05/openvsp-3-56-0-released),
[Python API](https://openvsp.org/pyapi_docs/latest/), installed vsp.py docstrings,
[selected-tag API test](https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/examples/scripts/TestAnalysisVSPAERO.vspscript),
[WingGeom.cpp](https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/src/geom_core/WingGeom.cpp),
[ProcessUtil.cpp](https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/src/util/ProcessUtil.cpp),
[vspaero.C](https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/src/vsp_aero/Solver/vspaero.C)
and [VSP_Solver.C](https://github.com/OpenVSP/OpenVSP/blob/OpenVSP_3.56.0/src/vsp_aero/Solver/VSP_Solver.C).
Source-file hashes and actual registered analyses/input docs are retained.

## Geometry and references

Initial scope: one selected WingComponent at the canonical origin/default
orientation, symmetric root/mid/tip sections and the existing domain NACA0012
points. Other component transforms refuse. Mechanical details are excluded from
the aerodynamic representation; other source components remain in provenance.
No assembly/body/propeller/stall study is implied.

| Convention | Explicit mapping |
| --- | --- |
| Aircraft FRD mm → OpenVSP m | (-x,y,-z)×0.001, determinant+1 |
| CAD FLU mm → OpenVSP m | (-x,-y,z)×0.001, determinant+1 |
| OpenVSP axes | x aft, y right, z up |
| Full span b | Domain's projected Y span; both geometric symmetry copies included |
| Each of two half-wing section spans | b/(4cosγ), whereγ is dihedral |
| Native sweep setting | atan(tanΛcosγ), with domain projected-span LE sweepΛ |
| Twist | Same signed quarter-chord twist after forcing twist in XZ planes |
| Nominal Sref | b(Croot+Ctip)/2, before twist |
| cref | Trapezoidal MAC=2Croot(1+τ+τ²)/(3(1+τ)) |
| Moment reference | Root quarter-chord; API Xcg/Ycg/Zcg are used as reference coordinates, not inferred mass CG |

The default RotateAirfoilMatchDideralFlag rotates sections with dihedral. Disable
it, set TwistAllInXZPlaneFlag, and set the section flags explicitly. This matches
the CAD model's twist about the common Y axis with dihedral applied as station
height. Sweep uses the unprojected section span internally. Initial probes exposed
both differences; the corrected mapping agrees without altering CAD or tolerance.

Each root/mid/tip receives the exact source normalized points as a file airfoil.
OpenVSP fits its own curve and derives thin camber surfaces; this is a simplified
aerodynamic representation, not detailed mechanical BREP. The source polygon and
OpenVSP curve are not claimed identical everywhere between supplied points.

Independent live console FreeCAD checks read the saved native source and build
two test solids. They measure actual BREP LE/TE station vertices, full projected
span and a nominal planform area derived from those measured chord lengths.
Exported OpenVSP DegenGeom CSV stick coordinates are parsed outside the native
library and compared to those measurements before VSPAEROComputeGeometry/Sweep.
Tolerance1e-8m; largest final observed station difference1.96262e-17m on the
10deg sweep/5deg dihedral/-3deg twist fixture. Saved source span1.1m and nominal
area0.176m² match. The fixture's all-tessellation chord integral0.17599048m² is
separately reported; it differs from the declared pre-twist nominal reference.

## Current Analysis Manager and owned execution

Enumerate the installed analyses/inputs rather than reuse old examples blindly.
This version removed the old panel/VLM AnalysisMethod distinction. We call
DegenGeom, VSPAEROComputeGeometry, then VSPAEROSweep, with thick GeomSet=SET_NONE,
ThinGeomSet=SET_ALL, full geometry/no flow-symmetry shortcut, NRef0 and NCPU1.
Default tested mesh:33circumference nodes,6span nodes per section,8wake nodes,
5requested free-wake iterations, relaxation1. StallModel0; no stall claim.
Input bounds permit small evenly spaced1–5point ±10deg sequences, three decimal
places,17–49odd circumference nodes,3–12span nodes,8–32wake nodes and3–15iterations.
Larger quality/accuracy is unestablished;256/512MiB admission values are estimates.

Use explicit sourced speed/density/viscosity/sound speed at MAC and the24 condition
consistency rules. Demonstration studies choose34m/s,ρ1.225kg/m³,μ1.7894e-5Pa*s,
a340m/s → Mach0.1. No actual user atmosphere is inferred. References and raw input
settings remain visible with each result.

The worker redirects native C++ file descriptors to api.log and native solver
output to solver.log, keeping NDJSON progress separate. The selected ProcessUtil
uses fork/exec argument arrays and inherits its owned group. Actual live solver
PPID/PGID observations plus cancel/timeout prove the lease supervisor cleans the
native child. Raw partial files remain; no accepted output on those outcomes.
Workspace/log/store/queue bounds from23 still apply, one heavy worker at a time.

Mesh identity is the generated model.vspgeom digest in results; mesh-generation
settings and source/input hashes are captured before launch. Raw model, degen CSV,
setup, binary database, polar/history/load files and parsed API/point data are
retained and hash-verified. Native exit code is **unexposed by this API** and stays
null; adapter exit0 and verified complete expected outputs are separate facts.

Mandatory coefficient/load values must be finite and aligned. Undefined auxiliary
metrics are null with their original field/index identified; raw files remain.
The limited numerical check compares the last two recorded CL values to0.001.
At symmetric zero lift the solver returns one history sample, so this comparison
is **not_run**, not a failed result or a fabricated pass. Finite-output checks
still run. Aggregate status stays not_run when coverage is partial and no check
fails. Neither this check nor five requested wake iterations proves mesh/wake
convergence or engineering validity.

## Actual cases and drag interpretation

The documented TestVSpaeroSharpTrailingEdge geometry sets section area25 and
root=tip3. That is half-wing area: full span50/3 and area50. This integration
interprets units as SI, uses explicit domain sharp0012 points/current thin sets,
a smaller33×6mesh and sourced demonstration conditions. It is an adapted
documented numerical case, not an experiment reproduced at unstated conditions.
At4deg actual CLi0.296512800526, CDi0.004937215310; at0deg CLi/CDi0.

Saved project at4deg: **CLi0.333862319472, CLtot0.332570323268,
CDi0.005044284620, CDiw0.003312207333, CDo0.018476406522**. Twenty actual spanwise
rows are retained. Analysis Manager duration3.9748s; worker lifetime peak95633408
bytes, native child peak67846144bytes, separate measurements not summed caps.
Native CAD console measurement peak is separately recorded. The nonzero-angle
last-step CL change7.16738e-5 passes the limited0.001check.

CDi is the reported near-field induced component; CDiw is the reported wake-plane
component. Their difference on this coarse initial mesh is visible and further
accuracy study remains necessary. **Do not add them together.** CDo is the solver's
empirical local turbulent-friction/lift-dependent correction (verified in the
selected source), not XFOIL transition/profile data or measured aircraft drag.
CDtot is only the solver-reported total. No unknown body, junction, gear, propeller,
surface-roughness or other aircraft parasite components are added. No XFOIL coupling
or trustworthy stall/flight/complete-aircraft performance is claimed.

All three real cases (reference, saved project, nonzero geometry fixture) complete.
The fixture also passes its independent native station/area checks. Exact repeats
reuse accepted jobs; geometry/settings invalidate applicability. An explicitly
injected erroneous native reference point fails before solver launch. Missing
binaries diagnose without placeholder coefficients. Real native cancellation/
1.5s timeout pass with observed owned child groups and no accepted result.

![Actual saved-wing study](assets/prompt25-wing-study.png)

Evidence: docs/evidence/prompt25-vspaero.json, dependency/core/SDK/artifact/preservation
records. [Raw saved cases](../examples/vspaero/README.md) include original receipts.
The PNG is visually inspected and SVG receives XML structure checks; direct SVG
visual rendering is unrun. Static pictures do not track future source changes.

## Reproduction

```sh
python3.13 -m venv .venv-vsp
.venv-vsp/bin/python -m pip install -r integrations/openvsp/requirements.txt
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_vspaero.py --distribution .deps/OpenVSP-3.56.0-MacOS --worker-python .venv-vsp/bin/python --freecadcmd /path/to/freecadcmd --work-dir tmp/fresh-vspaero-check --example-dir tmp/fresh-vspaero-cases --evidence tmp/fresh-vspaero.json
PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=tmp/matplotlib /path/to/matplotlib/python scripts/plot_vspaero.py --job-dir tmp/fresh-vspaero-cases/project --output tmp/wing-study.png
```

No publication, upload, driver installation or manufacturing. Later results UI,
broader component placement, other geometry, mesh/wake convergence and independent
experimental validation remain distinct tasks.
