# Supplied-mesh SU2 reference (prompt29)

Status on2026-11-16: **PASS for prompt29's reference-adapter gate**.
The official21iteration comparison passes with zero printed differences. The
separate1000iteration convergence assessment **FAILS**, and physical validation
remains **not_validated**. Actual native cancel/timeout cleanup and real plots
are verified. See [retained cases](../examples/su2-reference/README.md).
Earlier memory-pressure warning2 cleared to normal1 before heavy execution;
no resource thresholds or numerical criteria were relaxed. Next eligible prompt:30.

## Fixed case and source identity

Use SU2 **v8.6.0 Harrier**, release2026-10-30, commit
`7048fd35f56d4bf52e586429d6746a36a10255f8`. The exact supplied QuickStart mesh
has5233points/10216triangles/200wall edges, SHA
`9094b51c2628d3bb4c865d774b2308dbb59a213ad19c007cfcd7d57e7aaeebeb`.
Select the same release's **Roe serial regression configuration**, SHA
`2592a85c04e0039f95b9c282401281efb82b2ca8a8bd5cca8a7f86b35d50a882`.
Do not mix its numerical targets with QuickStart's different JST configuration.

The case is steady2D Euler, Mach0.8, alpha1.25deg, p101325Pa, T288.15K,
STANDARD_AIR(gamma1.4,R287.058J/(kg*K)), Roe/MUSCL/Venkat and supplied farfield.
There is no turbulence model, viscosity or Reynolds number in this inviscid case.
It is **not** the NASA-TMR NACA0012 case. No matched measured target or physical
uncertainty is supplied; no experimental/flight validation is claimed.

Inputs and criteria were committed before any local CFD inbbcc305. Original
proposal SHA remains
`11ce11e817de3d5fe01e1700a1d4994b385393dd02a9d3aced48cbe01d7bc460`.
Source review found the modern surface writer uses `PointID`, scientific precision15
(16significant digits), and default compact restart selection strips primitive
surface fields. The [source-format erratum](../benchmarks/su2-reference/surface-format-erratum.json)
was committed in30e61be before CFD, SHA
`d06c5ee851ec0bb6b7c3edb2ded5ef706f3f2447c95dcb4b829dabf86c356a39`.
It adds capture-only `WRT_RESTART_COMPACT=NO`; physics/targets/criteria unchanged.

## Runtime preparation actually observed

Official macOS ZIP:22575435bytes, SHA
`8f3c0abb25de7d11107920935a258475746500808f22949b6c234d1f27833e8a`,
matching the release digest. CRC/safe paths pass. It contains an unsigned
Intel x86_64 executable; no runtime probe was executed. Existing Rosetta receipt
does not establish runtime usability. No security checks were disabled.

Native arm64 source archive:19081491bytes, SHA
`75c06a9542a1b9c621acea9a60e1c37bead9ac84a19c9a3b3f4d899a958445c1`.
Isolated Meson1.8.2/Ninja1.13.0 configuration passes with AppleClang16,
SDK15.2/C++17/O2/noLTO. MPI/OpenMP/AD/wrappers/CGNS/TECIO/other optional libraries
are disabled. Pinned MEL/Eigen receipts and full options are retained in the
[runtime audit](evidence/prompt29-runtime.json).
The CFD-only `-j1` build has301steps, inspected with Ninja dry-run only.
That initial audit preceded compilation. The later native build, actual help,
source integrity, include-search correction and failed/paused history are retained
in the final native build receipt. A Ninja dry-run was not an SU2 preprocessing run.

Seven actual system samples over180seconds all report WARNING2. Final sample
20:42:12UTC has35%query-free memory and1919492096bytes disk free. Query-free
percentage does not override the actual warning. Build watcher stops on nonnormal
pressure,512MiB disk reserve,1.5GiB sampled own-group RSS,1800s or16MiB log.
That first watch never started compilation. No existing files/apps were removed
to make space. Later actual normal pressure allowed the guarded build.

## Adapter boundaries and actual native integration

`adapters/su2.py` captures exact original mesh/config/proposal/erratum, raw build
receipt and canonical wall extraction, with separate geometry/mesh UUID/hash
stamps. It preserves SI conditions, reference area1m2/chord1m/moment(.25,0,0)m,
solver/build identity and frame. Only the frozen21/1000iteration modes and
capture overrides are allowed. Changed inputs/conventions fail before execution.
The local receipt is an integrity record, not cryptographic build attestation.

The trusted `workers/su2.py` adapter stays outside CAD/Qt, launches one serial
child in the existing supervisor lease group, parses bounded named histories
and the complete200-node wall by original PointID, and retains raw config/logs/
CSV/monitor/parsed values. JobManager cancellation/owner death uses the established
owned-group cleanup. Actual live SU2 cancel and timeout both confirm process exit
and no accepted result publication in the final acceptance record.

The acceptance runner now includes fresh cancellation/deadline jobs using the
same1000iteration configuration after the scientific cases are parsed. It must observe
a live solver child, reach the requested cancelled/timed_out terminal state,
confirm child/adapter/supervisor exit and prove no accepted result exists.
Completion before a child is observed cannot pass a stop check. Cancel has a30s
job deadline; timeout uses the pre-CFD policy
`max(.2,1.5*observed_startup_s+min(.5,.2*observed_long_solver_s))`.
If the case finishes too quickly to confirm stop, report that failure honestly.
No iteration cap/physics/benchmark tolerance changes are used for this check.
Three new portable tests exercise this logic with explicitly SYNTHETIC workers,
including rejection of a reused job and a quick completion without a child.
Those portable tests are separate from the final actual SU2 cleanup observations.

`adapters/simulation_process.py` samples Darwin pressure/owned-child RSS/physical
footprint every50ms, refuses unavailable/unknown monitoring and stops at warning,
critical,512MiB sampled child memory, deadline, bounded/rejected output or native
failure. This is sampled process supervision, not an OS memory cap. Synthetic
live children verify pressure/memory/deadline/malformed/divergence cleanup; no OS
memory stress or fabricated solver run was used. Native exit0 alone is explicitly
`executed_not_yet_numerically_validated`.

Primitive surface fields under FREESTREAM_PRESS_EQ_ONE are nondimensional.
Explicit SI conversions preserve original values: p_ref101325Pa, T_ref288.15K,
rho_ref1.2249781262066513kg/m3, V_ref287.60348172440473m/s. Derived q_inf45393.6Pa
is calculated from the declared ideal-gas inputs, not measured atmosphere.
Cp/pressure and coordinate checks use writer precision. Force-axis transforms
are checked against native CFx/CFy; positive native CMz is counterclockwise/
**nose-down** in x-aft/y-up. Euler CD excludes skin friction.

The frozen official short comparison requires21rows and displayed iteration20:
`[-4.031446,-3.524530,0.273056,0.009703]`, each absolute error<=1e-5.
No ARM-specific tolerance or expected CMz is invented. Printed six-decimal fields
must also match the higher-precision history. A short regression pass makes no
convergence claim. The separate1000iteration cap requires density log10RMS<=-10
after iteration10 and the preregistered last100 adjacent CL/CD/CMz difference
means `abs(delta)/max(abs(current),.1) < 1e-6`, at least101rows.
Failures retain exact unmet criteria; no automatic tuning or baseline replacement.

## Continuation on2026-11-16

Terra observed Activity Monitor's memory-pressure graph yellow/amber at
20:58:22UTC: physical8.00GB, used6.96GB, compressed2.82GB, swap5.56GB. The
sanitized observation records system totals only. At21:04:33UTC the runtime
agent then measured normal dispatch flag1, query-free47% and1686282240bytes
disk free. The guarded CFD-only serial native build started. This clears that
preflight snapshot's resource hold; no completed build or CFD pass follows from
startup. The later final evidence completes the reference-adapter gate.

Native build subsequently completed301steps with full owned-tree monitoring.
All2626 original release files remain unchanged. A verified Meson include-search
option resolves a release header's incorrect relative lookup; original failed
and intentionally paused builds remain in the bounded native receipt. Actual
arm64 binary/help/strict signature pass. The initial native integration completed
21iterations but failed on padded quoted history labels. The parser now accepts
the observed header padding; original failed job/raw fixture retained.

Fresh native reference comparison matches all four frozen printed targets
exactly. The separate1000iteration assessment exits0 but **FAILS convergence**:
last density-4.67375766, CL/CD/CMz stability means about5.91e-4/1.74e-4/4.41e-4,
each above the original1e-6 bound. These criteria/results remain unchanged.
The checker now finishes independent stop/plot checks even after that failure.
Its top-level status concerns the original playbook reference-adapter gate;
individual numerical outcomes and physical not_validated remain separate.

## Reproduction and interpretation

1. Measure normal pressure1 and sufficient disk reserve, then complete only the
   native CFD target with the prepared monitored `-j1` build. Capture actual
   architecture/hash/compiler/options/resources and successful `--help` in a
   build receipt. Source registers no `--version` option.
2. Use actual `SU2_CFD run.cfg -d -t1` to verify preprocessing and field support.
   This initializes a dummy driver and is not a no-work version query.
3. Execute the exact21iteration reference through JobManager and compare frozen
   printed targets; independently reparse real histories/surface files. Measure
   native resource use before considering the longer case.
4. Only with measured short-run peak below75%of512MiB, run up to1000iterations.
   Its deadline is predeclared as `min(900,max(120,ceil(short_seconds*1000/21*4)))`.
   Keep convergence, regression and physical validation separate.
5. Verify actual SU2 cancel/timeout cleanup, plot actual histories/Cp, visually
   inspect plots, retain input/raw/receipt inventories and assess the completion
   gate honestly. The final saved plots use actual data and visibly retain the
   longer run's failed convergence assessment.

`scripts/check_su2.py` supports explicit binary/build-receipt/worker/plot Python,
reference/work/examples/evidence paths and requires the frozen proposal SHA.
Earlier warning preflight returned BLOCKED/exit2; normal pressure with an absent
binary returned PENDING/exit2. Both created no run/examples directory. Final
acceptance-03 returns PASS/exit0 for the original reference-adapter gate while
its separate convergence status remains fail. Plots use actual retained data.
The general results UI deliberately continues to reject unsupported SU2 studies;
this task has not added or claimed a new interactive CFD interface.

Primary sources: [release](https://github.com/su2code/SU2/releases/tag/v8.6.0),
[build guide](https://su2code.github.io/docs_v7/Build-SU2-Linux-MacOS/),
[QuickStart scope](https://su2code.github.io/docs_v7/Quick-Start/),
[pinned source and exact receipts](../benchmarks/su2-reference/source-receipts.json),
[verified modern writer/scale sources](../benchmarks/su2-reference/surface-format-erratum.json).
Apple's [sysctl handler](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_memorystatus_notify.c)
converts its internal enum to dispatch flags1/2/4 for this sysctl. The internal
VM enum is not the exported flag mapping used by the monitor.
