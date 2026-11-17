# macOS environment

Audit date: 2026-11-14, Asia/Yerevan. This is the user's local Mac, not a
cloud/Linux workspace. No serial numbers or unrelated personal data were collected.

## Observed host

| Item | Observation |
| --- | --- |
| macOS | 26.5, build 25F71 |
| CPU / process | Apple M2 / arm64 |
| Physical memory | 8,589,934,592 bytes (8 GiB) |
| Available memory snapshot | `memory_pressure -Q`: 40% system-wide free at audit time; variable, not a workload budget |
| Rosetta | `sysctl.proc_translated = 0` for the audit process |
| Python | 3.13.0; `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13`; universal executable running arm64 |
| Git | 2.39.5 (Apple Git-154), `/usr/bin/git`; universal x86_64/arm64e executable |
| Codex | 0.169.0; `~/.local/bin/codex` resolves to the native arm64 standalone package |
| Project environment | `.venv`, created from Python 3.13.0; core editable install and Ruff 0.14.14 |

Evidence: [host audit](evidence/prompt02-host.json). Python and Git installations
were reused. Their locations identify the Python.org framework and Apple Command
Line Tools; their original installer receipts were not audited.

## Codex live check

`codex login status` reports an existing ChatGPT login. No login was performed by
this task. A read-only, ephemeral `codex exec --json` turn in an isolated temporary
directory completed with exit 0 and `turn.completed`, returning exactly
`AEROWORKBENCH_CODEX_OK`. No project/design files were supplied to the turn.

The existing configured model, `gpt-6.1-sol`, was used without a model flag. This
single successful turn establishes its availability at audit time; it does not
establish unlimited access or any particular plan entitlement. Credentials were
not read or copied to the repository.

Evidence: [live CLI check](evidence/prompt02-codex-smoke.json).

Official documentation consulted:

- [Codex CLI](https://learn.chatgpt.com/docs/codex/cli)
- [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)

The installed CLI's `exec --help` was also checked before the smoke invocation.

## FreeCAD preparation

FreeCAD was absent from PATH and the standard system/user application folders.
Selected stable release: **1.1.4**, official Apple Silicon arm64/Python 3.11 image.
The GitHub release API identifies it as a non-prerelease from 2026-09-28.

- [Official release](https://github.com/FreeCAD/FreeCAD/releases/tag/1.1.4)
- Asset: `FreeCAD_1.1.4-macOS-arm64-py311.dmg`, 649,760,538 bytes.
- Published SHA-256:
  `071343b4abb70492b75c973f41eaf1d2528f9b9c7ea018d22a4f46ae14d27ac0`.
- Installed at `/Users/aregkhachatryan/Applications/FreeCAD.app` after the image's
  byte count and SHA-256 matched the published asset.
- `codesign --verify --deep --strict` passed on the installed app.
- Live embedded runtime: Python **3.11.14**, Qt **6.8.3**, exposed through the
  FreeCAD `PySide` compatibility alias; bundled PySide6 metadata reports 6.8.3.
- Runtime architecture: arm64. Actual app-data directory:
  `/Users/aregkhachatryan/Library/Application Support/FreeCAD/v1-1/`.
- Live console smoke created/recomputed a 10 x 20 x 3 mm box: one valid solid,
  volume 599.9999999999999 mm3 against independent 600 mm3 expectation, within
  1e-8 mm3 absolute tolerance. The temporary document was removed.
- The core import boundary test also passed under the host's Python 3.11.14.

Evidence: [download](evidence/prompt02-freecad-download.json),
[signature](evidence/prompt02-freecad-signature.json),
[live geometry/runtime](evidence/prompt02-freecad-smoke.json),
[host core test](evidence/prompt02-host-core-test.json).

The initial app copy timed out and a later copy was interrupted by the execution
service restart. Repair restored source files; an extraneous temporary file left
by the interrupted copy was moved outside the bundle. The final signature check
passed. No signature or operating-system security checks were disabled.

Source-verified smoke APIs: `FreeCAD.Version`, `getUserAppDataDir`,
`newDocument` and `Part.makeBox` were checked against release 1.1.4 source
(`src/App/ApplicationPy.cpp`, `src/Mod/Part/App/AppPartPy.cpp`). The live check
also exercised the installed implementation.

The Python 3.13 developer interpreter must not be used to import FreeCAD's
Python 3.11 native modules. The workbench will use the host interpreter and its
Qt bindings; no second Qt or solver stack has been installed.

## Prompt 02 historical gate

Prompt 02: PASS for the environment audit and the two separate live smoke checks.
The FreeCAD operation ran in console mode (`GuiUp = false`); no GUI observation
is claimed. Computer Use returned "Computer Use was not approved to use
FreeCAD_1.1.4". GUI acceptance checks remain unavailable through that tool; see
[access evidence](evidence/prompt02-gui-access.json).

Reproduce the runtime smoke by running the persisted macro as a Python script
with `Contents/Resources/bin/freecadcmd`, isolated `--user-cfg`/`--system-cfg`
files and `AWB_EVIDENCE_DIR` set to a result directory. Pass an empty stdin so the
console exits after the script. Native GUI checks are separate.

## Current developer host after prompt 04

The initial permission limitation resolved. Stable 1.1.4 subsequently crashed in
Qt's macOS accessibility cleanup during native GUI testing. The official weekly
2026.11.11 candidate passed the bounded compatibility and GUI acceptance sequence
and is adopted for development at
`/Users/aregkhachatryan/Applications/FreeCAD-weekly-2026.11.11.app`.
Actual runtime: FreeCAD 27.1.0dev build 20261110, Python 3.13.18, Qt/PySide 6.11.3,
arm64. App data is `~/Library/Application Support/FreeCAD/v27-1/` after FreeCAD's
configuration-copy migration. The stable app/v1-1 settings are preserved.

All 14 existing core tests, unchanged 600/4000 mm3 checks, baseline FCStd reopen,
and real GUI lifecycle checks passed. See [runtime evaluation](acceptance/freecad-runtime-upgrade.md)
and [prompt 04 acceptance](acceptance/prompt04-workbench.md). A post-cycle idle
snapshot was 309120 KiB RSS (~302 MiB), CPU 1.3%; no peak claim. Disk available
was 5.9 GiB. Continue with one modest workload at a time.

For reproducible CLI checks set `PYTHONDONTWRITEBYTECODE=1`: the application can
otherwise generate extra bytecode inside its signed bundle. Added generated
bytecode was preserved outside the bundle and deep/strict signature verification
passed again after relocation. No vendor resource or Qt installation was changed.

Prompt 09 later exposed a native Qt 6.11.3 accessibility crash during Computer
Use after partial wing-panel checks. The earlier bounded prompt 04 pass remains
historical evidence, not a claim of general Qt accessibility stability. Native
console/GUI API checks still pass; the manual-control gate remains incomplete.
See [current progress](progress.md) and
[sanitized crash reports](evidence/prompt09-gui-native-crash.json).

Prompt 09 functional UI acceptance subsequently passed with supported startup
preferences preventing Model/tree/property item-view creation before Computer
Use traversal. Viewport selection, actual form history/guards and copied-file
editing pass. The original preferences were restored exactly after quitting.
This is a bounded test configuration, not a Qt fix or a replacement host; see
the [profile procedure](acceptance/computer-use-profile.md).

## Prompt20 slicer observation

Installed official PrusaSlicer2.9.7 universal app (native arm64 available) in
`~/Applications/PrusaSlicer-2.9.7.app`. Release DMG size/digest, strict deep
signatures and actual installed CLI help were checked. Only the app was copied;
no drivers or additional host Qt/Python installed. Actual local imports report
correct mm dimensions and manifold parts; see
[print preparation](print-preparation.md) and its evidence. Printer equipment,
actual material/process and physical fit remain unresolved. The default profile
is explicitly a configurable demonstration, independent of visible slicer presets.

## Prompt21 CPU rendering observation

Official Blender4.5.16 LTS arm64, build3f6797307da5, runs as a separate background
process from `~/Applications/Blender-4.5.16.app`. Verified official digest, app
signature, installed help/operators and actual glTF import/CPU still. Final
automated render6.11s, owned Blender lifetime peak277905408 bytes; actual native
button run5.84s/290881536 bytes. One CPU thread and16samples at640×480. These are
modest fixture observations, not larger-workload/combined-process memory caps.
GPU choices remain untested/unselected. See [render integration](rendering.md).

## Prompt29 native SU2 runtime

SU2v8.6.0 arm64 serial runs from `.deps/su2-8.6.0-arm64/prefix/bin/SU2_CFD`.
Actual help/source-compatible official21iteration reference and native stop
checks pass. AppleClang16/SDK15.2/C++17/O2, MPI/OpenMP/AD disabled, with one verified
include-search workaround and unchanged release sources. Binary SHA2686b806…70291b8;
full bounded build receipt/source URLs/hashes in
[native runtime evidence](evidence/prompt29-native-runtime.json).
Separate1000iteration convergence FAIL and physical not_validated remain explicit;
see [scope](su2-reference.md). Small native solves peak about38MB; this is not a
full application memory budget. Corrected full compiler tree peaked about902MB
sampled; no OS hard-memory cap is claimed.

## Prompt30 mesher preparation

Gmsh4.15.2 official MacOSARM SDK is isolated at
`.deps/gmsh-4.15.2-macosarm-sdk/gmsh-4.15.2-MacOSARM-sdk`. Actual CLI/API4.15.2,
OCC7.8.1, arm64 dylib/binary and strict signatures verified. Python3.13.0 can load
the pinned SDK/lib/gmsh.py without a global installation/new environment.
SDK hash/public checksum, source/API/license matches and exact supported query
arguments are retained in [runtime record](../benchmarks/meshing/runtime.json).
GPLv2-or-later with its named-library linking exception is recorded; no
distribution/commercial-licensing conclusion or purchase is made. Mesh generation
and SU2 export were unrun at this preparation checkpoint. One heavy process,
normal system-pressure guard and explicit one-thread settings remain required.

Prompt30 subsequently demonstrated actual serial Gmsh mesh generation/SU2 export
and independent verification. Baseline coarse failed the fixed quality screen;
baseline fine stopped at its80,000-cell cap. The separately registered one-pass
Netgen candidate passed unchanged criteria with27,825tets/7,039nodes,3.373s and
329,711,616B lifetime peak native-child RSS, pressure1 throughout. This is a
bounded geometry-only Euler mesh, with no3D flow solve, viscous layer or larger
workload memory claim. See [meshing workflow](meshing.md). Source project and
global preferences remain byte-identical; strict FreeCAD signature passes after
the three console source captures, with no added-bytecode relocation required.

## Prompt31 bounded CFD observations

The supplied3D M6 hybrid mesh has140244cells/38810points. Independent verification
uses about355-358MB sampledRSS, releases its graph, then native serial CFD uses
about362-366MB sampledRSS; its2000-row run takes533.454s. Native execution passes,
but density-11.87599835 misses the fixed-12 screen and the original short
regression remainsFAIL. See [CFD quality and comparison](cfd-quality.md).
Four smaller channel meshes and a controlled extended domain complete serially;
the largest11520-cell case takes205.376s/76,087,296B sampled nativeRSS. The two
coarsest cases fail numerical checks; no GCI is claimed. Completed CFD pressure
flags remain normal1. These are observed cases, not a whole-application cap or
an inferred larger/viscous mesh budget.

A separately planned O3-default release-optimization build is isolated at
`.deps/su2-8.6.0-arm64-upstream-release/prefix`; the original O2 default is
preserved. Same source/toolchain/features,105options and307compiler commands
were compared, allowing only O2→O3 and output-path relocation. All2626 original
release files and the full4442-file source inventory remain unchanged. Native
compile267.870s/969,080,832B sampled full-tree peakRSS, normal1; signature/help/
SDK15.2/arm64/cleanup and receipt pass. No aggregate application-memory cap is
claimed. The unchanged2D short goldens pass; the3D short still fails with the
same four printed values, so optimization change did not resolve that mismatch.
The original runtime, failures and source-specific physical limits remain intact.

## Prompt32 structural runtime observations

The same signed FreeCAD weekly bundle provides native arm64 CalculiX2.23 at
`Contents/Resources/bin/ccx`, SHA256
`0daa4c4ec806877bae2114a8524ecf4f915634308c8fcaef054513d0b8964516`.
The [runtime receipt](evidence/prompt32-calculix-runtime/runtime-receipt.json)
pins seven numerical images, dependency aliases, source-backed formats and
statically linked SPOOLES evidence. No additional solver install/build occurred.
The version-only probe returns the documented exit201; actual beam solves
return0. Direct worker environment controls limit native numerical threads to1.

The corrected80/270/640-element C3D20R cantilever family runs serially in
.0440/.1303/.3223s with child-lifetime peak native RSS17,350,656/46,317,568/
96,239,616B, pressure normal1. These observed native-process figures exclude
whole-application memory and do not establish capacity for larger models.
Monitored stops remain512MiB/120s, parent140s and16MiB workfiles; diagnostic
negative cases use30/50s. See [beam verification](structural-beam.md).
All346 portable tests pass in development Python3.13.0, embedded Python3.13.18
and isolated-worker Python3.13.0. Synthetic job tests are distinct from the
actual CalculiX cases. Final read-only preservation checks confirm unchanged
source project/preferences and strict deep FreeCAD signature exit0.


## Prompt33 modal/thermal observations

The same pinned native CalculiX2.23 arm64/SPOOLES/ARPACK runtime executes both
features; no new solver install/build is needed. Modal80/270/640-element cases
take.0888/.2659/.6868s, peaking at108,888,064B child-lifetime native RSS. Thermal
4/32/256-element cases take.0211/.0212/.0308s, peaking at10,076,160B. Pressure
remains normal1, with direct serial thread controls and fresh process cleanup.
These limited observed cases do not establish aggregate application memory or
capacity for larger models. The native monitor is sampled, not an OS hard cap.
See [the separate reference gates](modal-thermal.md) and exact native evidence.

All364 portable tests pass in development3.13.0, embedded3.13.18 and isolated
worker3.13.0 after both features are implemented. Native saved-field regression
replay is distinct from synthetic job-process fixtures. Static checks cover227
Python sources and36 macros. No dependency version or host preference changed.


## Prompt34 assembly observations

The same FreeCAD27.1.0dev/Python3.13.18/Qt6.11.3 host runs three fresh console
phases in.796/2.523/.568s, with sampled native RSS up to120,438,784B and normal
pressure1. Demo creation/save RSS is116,146,176B; first explicit prototype mesh
is684B/12facets/8points with shared-instance cache reuse. The prior-fixture
baseline is not isolated model allocation or aggregate application memory.
See [assembly evidence](assemblies.md). No runtime dependency was added.

Pinned FreeCAD initializes isolated PyConfig without enabling environment-option
processing: a delivered PYTHONDONTWRITEBYTECODE=1 alone did not apply its flag.
An owned per-launch PYTHONUSERBASE with an exact90-byte .pth hook sets the flag
before later startup imports. Effective initial flag/marker/site/env were observed
in native console phases and the owned GUI startup. No bundle/global-site edit
was made; no guarantee is inferred for pre-site imports. The native console
attempts preserve exact preferences and strict deep vendor signature exit0.
The first GUI closure later exposed244 added bytecode caches and changed global
preferences after CUA bound an additional default Start window. Full failure
evidence is retained. Only listed added caches were preserved outside the bundle;
exact original preferences and strict deep vendor seal are restored/verified.

All382 portable tests pass in developer3.13.0, embedded3.13.18 and worker3.13.0;
static checks cover236Python sources/37macros. Actual GUI assembly controls and
demo viewport memory are unrun, distinct from empty-host startup observations.

The raw owned GUI process registered with macOS without a bundle identifier and
was absent from CUA inventory. It has exited normally, with fresh absence and
owned command-session exit0. A LaunchServices-based isolated GUI02 plan is
prepared, not executed. Its actual registration/startup/binding remain unverified;
memory pressure2 prevents launch even after the desktop unlocked and the user
closed unused apps. No dependency/version change or larger memory claim follows.

The later GUI04 succeeds after additional memory is freed, at normal1. Registered
LaunchServices startup verifies actual org.freecad.FreeCAD bundleID, scoped hook,
zero startup docs and safe CUA profile. Corrected headless-link visibility restore
now renders the aircraft; fresh GUI creation and saved hidden-view preservation
also pass. GUI RSS point samples314416/280080/306928KiB startup/opened/edited are
not peak, isolated allocation or aggregate application capacity. Exact prefs and
strict deep seal0 pass after preserving the one added ASCII cache outside bundle;
its creating process is unknown. All384 current-source portable tests pass in
each of the three runtimes. Native04 source fence covers28files, with no runtime
or dependency version change. See final34 acceptance for historical failures.


## Prompt35 load-transfer observations

The unchanged pinned native arm64 CalculiX2.23 runtime runs three mathematical
C3D8 wing cases serially in.07727/.01926/.02243s, child-lifetime peak nativeRSS
9,109,504/9,158,656/10,207,232B. Pressure stays normal1 with recorded owned
process/group absence. These are modest solver-process observations, not whole
application memory, OS hard caps or larger-model capacity. No install/build or
GUI launch was needed. Scope and reaction semantics are in [load transfer](load-transfer.md).

The existing bundled Python3.13.18 supplies Matplotlib3.11.2/NumPy2.5.3; installed
source metadata/API hashes and actual Agg figure records are retained. Lazy
plotting uses the same heavy lease, normal1 admission and512MiB sampled guard.
Final figures receive manual artifact review; failed layout attempts remain.
Portable412-test suites pass in developer3.13.0, embedded3.13.18 and worker3.13.0;
static checks cover247Python/37macros. Standalone bundled Python uses-B plus
PYTHONDONTWRITEBYTECODE=1. Original preferences/release pair remain byte/mode
exact and strict deep vendor seal exits0. No physical-validation claim follows.


## Prompt36 preliminary calculator observations

The host-independent scalar calculator uses only the Python standard library;
no runtime/dependency installation, native solver, FreeCAD GUI or heavy worker
is required. Actual public CLI calculations save/replay two small declared
reference cases. Existing VSPAERO7.2.2/XFOIL/SU2 adapters expose no verified
dedicated stability derivatives; source-level engine features are separate from
accepted adapter capability. No solver capability is inferred from the wake-CL
check or isolated airfoil moments. See [method and limits](performance-stability.md).

All429portable tests pass in developer3.13.0, embedded3.13.18 and worker3.13.0;
scoped251Python/37macros Python3.10 grammar/Ruff checks pass. Standalone bundled
Python uses-B and PYTHONDONTWRITEBYTECODE=1. Original release/preferences remain
byte/mode exact; strict deep vendor seal exits0 after the matrix. Physical and
dynamic/control/flight validity remain unestablished.


## Prompt37 static display observations

The unchanged pinned FreeCAD27.1.0devR20261110/Python3.13.18/Qt6.11.3 host supplies
the existing Sketcher/Part sleeve graph and linked assembly primitives. No new
runtime or Qt dependency is installed. Installed Revolution.Angle is float in
degrees; ExpressionEngine getter returns leading-dot named target paths, retained
as actual API observations after failed attempts. X-axis geometry and legacyZ
regression now pass together on the final source.

Final native09 phases take.759/1.480/.651s with maximum sampled RSS157,663,232B
and footprint78,627,704B. Pressure stays1; owned processes/groups are freshly
absent, original preferences exact and strict deep vendor seal0 before/after.
These modest sampled CAD cases are not lifetime peaks, OS caps or capacity for
larger models. No engine operating/material-performance value is inferred.

The final447-test suites pass in developer3.13.0, embedded3.13.18 and worker3.13.0;
258Python/38macros pass scoped grammar/Ruff checks. Synthetic pressure/cleanup
fixtures are separate from actual CAD and manual GUI observations.
Bounded prelaunch idle observes actual flags and never permits work at2 merely
because time elapsed. See [display method/evidence](engine-display.md).

Terra's two registered isolated GUI sessions verify visible rendering, public
parameter edits/save/reopen, fresh creation, static3MF export and separate derived
exploded inspection. Warning2 pauses model work; remaining actions run after
observednormal1. Both hosts close normally. Each final GUI seal initially reports
one unlisted ASCII bytecode addition, of unknown origin; exact-byte quarantine
outside the bundle and removal of only that addition restores strict seal0 with
the vendor manifest unchanged. Original preferences/release pair and final50
sources remain exact. This does not establish cache suppression or physical fit.


## Prompt38 independent requirements observations

The family-neutral selection/report boundary uses only the standard library.
Eight focused checks pass in developer3.13.0, standalone bundled3.13.18 and
worker3.13.0; one all-package import-boundary check and3-file Python3.10/Ruff
checks pass. All standalone Python processes use-B/PYTHONDONTWRITEBYTECODE=1.
No installation, runtime change, CAD GUI, solver job or engine analysis occurs.
Original preferences/release/saved pairs and prompt37 source50 remain exact;
strict deep vendor seal exits0. Family/use/method are still missing, so no engine
resource/capacity or numerical/physical-validity result follows. See
[requirements](engine-analysis-requirements.md).

The later explicit gas-turbine choice clears the family input only. The intended
use and selected numerical method remain missing. Primary MIT/NASA requirements
sources are captured with hashes; no engine runtime/API is selected or installed.
The conditional ideal-Brayton pilot budget is prospective, not a measurement.
Eight focused checks pass again in each selected Python runtime, one import check
and3-file grammar/Ruff checks pass, and final exact source/preferences/release/
saved-pair checks plus strict vendor seal0 pass. No engine calculation or native
host/solver runs. See [gas-turbine requirements](gas-turbine-requirements.md).

The user subsequently delegates scope choices. The selected educational ideal
Brayton model uses only Python's standard library; no dependency/runtime change.
Ten mathematical tests pass per developer/embedded/worker runtime, with one import
boundary and264Python/38macros static checks. These include a bounded CLI child
inside the portable tests, not an accepted monitored engine job. The separately
registered normal1 pilot remains unrun at actualwarning2. Final exact original
preferences/release/saved-pair checks and strict vendor seal0 pass. No production
engine-worker capacity or physical/operating validity is inferred.

## Local0.2.2 final observations

Fresh42 identity still reports M2/8589934592B/arm64, macOS26.5(25F71), developer
Python3.13.0 and Codex0.169.0. Installed addon uses pinned FreeCAD27.1.0devR20261110/
Python3.13.18/Qt6.11.3. Terminal native library, MCP2.3 Python and Blender4.5.16
CPU are explicit external runtimes, excluded from the193-file local package.

Final497 tests pass per runtime. Console bootstrap1.137s includes launch/check/
exit; GUI callback-ready0.526s includes500ms deliberate delay after macro start,
not cold LaunchServices latency. GUI startup RSS345653248B/footprint385303752B;
sampledmax RSS747290624B/lifetimepeak755990528B. Actual GUI edit0.726s, retained
CPU render5.036s. These establish no combined/OS cap, leak freedom or larger model
capacity. Ideal/performance/optimization CLI pilots observe0.062/0.055/1.150s at
normal1; the first clears the modest reference pilot only, not an engine worker.

GUI01 stopped model work at warning2/window-binding loss; GUI02 later completed
at normal1. Exact single unsealed ASCII cache additions were preserved outside
the closed host, then only those additions removed after manifest/hash/mode proof;
strict seal0 restored, creator unknown. Final14recorded owned PIDs absent and
original preferences/release exact. Full raw resource definitions and limits:
[final acceptance](releases/final-acceptance.md).
