# AeroWorkbench

Open `AeroWorkbench.command` for the modern workspace. Browse the
[workspace map](docs/workspace.md) for code, checks, evidence and local tools,
or the [project index](projects/README.md) for the current coursework mechanism
and engine models. The coursework launcher's current default is
[revision 3 with printed bearings](projects/coursework-variant1/README.md).

Local0.2.2 checkpoint: [final acceptance and limits](docs/releases/final-acceptance.md),
[package](releases/0.2.2/AeroWorkbench-0.2.2-local.zip),
[installation](docs/install-macos.md) and [user guide](docs/user-guide.md).
All numbered playbook gates are recorded; advanced data-dependent branches,
unresolved CFD numerical checks and physical qualification remain explicit.
The package is UNLICENSED for local evaluation; nothing has been published.

An aviation CAD application built first as a FreeCAD workbench, with an
independent Python domain/command layer, an embedded Codex assistant and a real
terminal. The project is being implemented through the supplied numbered
playbook; see [progress](docs/progress.md) for actual supported capabilities.

The core currently supports validated project/wing schemas, explicit units and
frames, stable IDs and JSON round trips. See [units and frames](docs/units-and-frames.md).
Typed read-only commands provide measured shape inspection, revision checks and
structured errors; see [inspection commands](docs/inspection-commands.md).
Simple box edits use typed native transactions with rollback and managed
undo/redo; see [editing and revision policy](docs/transactional-editing.md).
Normalized NACA profiles and preserved coordinate imports now produce validated
closed section wires; see [airfoils and preview](docs/airfoils.md).
The first parametric wing rebuilds through transactional commands; open the
[baseline sample](examples/baseline-wing.FCStd) and see [wing conventions](docs/wing.md).
The workbench shell is installed for development, with a tested sample-block
backend and completed live GUI acceptance. Follow the
[launch and GUI checks](docs/acceptance/prompt04-workbench.md). The
[manual wing editor](docs/manual-wing-editing.md) passes native validation,
Apply, undo/redo and reopened-file checks. Computer Use uses a documented
[temporary UI profile](docs/acceptance/computer-use-profile.md) because the host's
default item views expose a Qt accessibility crash.
Explicit Save/Save As/Open verifies linked native documents and manifests;
fresh-process reopening and moved folders pass. See
[persistence and semantic datums](docs/persistence.md) and the
[durable sample](examples/durable-wing/README.md).
Opt-in recovery checkpoints and process diagnostics now measure actual wing
rebuilds and mesh bytes, with bounded cache/log retention. See
[recovery and measured baseline](docs/recovery-diagnostics.md).
Native mechanical recipes now provide a dimensioned plate, hollow circular-station
fuselage and revolved sleeve, with reopened feature graphs and independent
geometry checks. See [recipes](docs/mechanical-recipes.md) and
[example files](examples/recipes/README.md).
An external [MCP command service](docs/mcp-service.md) now controls the live host
through a private GUI-thread bridge; all eight tools passed actual SDK/FreeCAD
checks. The supported [Codex app-server adapter](docs/app-server.md) and docked
[assistant panel](docs/assistant-panel.md) pass real model/CAD/Stop checks. The
optional [native PTY terminal](docs/terminal.md) builds maintained QTermWidget
against the existing host Qt. FreeCAD and solver packages are not Python
dependencies of the core. [Concurrent editing and failure handling](docs/concurrency.md)
cover transaction summaries, cooperative cancellation and tracked terminal edits.
The [verified export workflow](docs/verified-export.md) provides precise STEP,
derived STL/3MF, format settings and independent geometry/scale validation.
The [print trial workflow](docs/print-preparation.md) splits a derived wing section,
adds optional fit features/coupons, checks a configurable demonstration or supplied
profile, and verifies labelled parts in the local slicer. Physical fit stays pending.
The [render adapter](docs/rendering.md) exports revision-bound glTF and runs an
owned cancellable Blender CPU preview. See the [asymmetric example](examples/render/README.md)
and [actual still](docs/assets/prompt21-render.png).
The [analysis job system](docs/analysis-jobs.md) provides a persistent one-worker
queue, owned cancellation, crash recovery and revision/settings staleness. Its
initial adapter is explicitly SYNTHETIC lifecycle testing; no physics is computed.
The [isolated airfoil adapter](docs/isolated-airfoil-analysis.md) now runs verified
native XFOIL on actual normalized profiles, preserves nonconverged gaps and raw
files, and passes a documented numerical reference. It produces isolated2D
coefficients only; see the [actual cases](examples/airfoil-analysis/README.md).
The [OpenVSP/VSPAERO adapter](docs/openvsp-vspaero.md) now checks exported wing
stations/span/area against actual CAD measurements and runs a separate native
single-wing study. [Saved cases](examples/vspaero/README.md) retain induced and
empirical drag separately, with numerical coverage and physical limits visible.
The [SU2 reference adapter](docs/su2-reference.md) runs the official supplied-mesh
regression and retains a separate longer-run convergence failure. The
[geometry-to-mesh workflow](docs/meshing.md) demonstrates a labeled Euler/slip
wing mesh, preserves the coarse/fine failures and supports bounded external
SU2 mesh inspection. These checks establish no viscous or physical validation.
The [CFD quality tools](docs/cfd-quality.md) keep execution, convergence and
experimental comparison separate, retain the supplied3D wing's numerical
failures and refuse extrapolation from unconverged channel meshes.

## Develop the core

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
make test PYTHON=.venv/bin/python
make lint PYTHON=.venv/bin/python
```

Without installing any dependencies, run `make test` with a compatible Python.
The core uses Python 3.10-compatible syntax. Import checks passed on development
Python 3.13.0, stable FreeCAD 1.1.4's Python 3.11.14, and the adopted development
host's Python 3.13.18. The current developer host is official FreeCAD weekly
2026.11.11 (27.1.0dev / Qt 6.11.3), installed beside the stable rollback app.
Use the selected host's embedded interpreter for native modules.
See [environment](docs/environment.md).
Never install a second Qt into FreeCAD.

## Code boundaries

| Package | Responsibility |
| --- | --- |
| `domain` | Host-independent units, geometry parameters and project schemas |
| `commands` | Validated, transport-independent operations |
| `adapters/freecad` | Host geometry, GUI, main-thread scheduling and persistence |
| `adapters/codex` | Codex protocol/process integration |
| `workers` | Background job contracts, with one heavy worker by default |

The FreeCAD adapter contains the host integration. The Codex adapter speaks the
supported app-server protocol; the terminal has its own shell/PTY state.
The [structural beam pipeline](docs/structural-beam.md) verifies a homogeneous
cantilever with native CalculiX; its [retained cases](examples/structural-beam/README.md)
include the corrected passing mesh family and original failures. General aircraft
structural analysis remains for later numbered tasks. Resource admission and
tessellation-cache policy live under workers.
Separate [modal and steady-thermal references](docs/modal-thermal.md) add native
frequency/mode-vector and temperature/heat-balance verification, with explicitly
scaled visual mode shapes and independent conductivity properties.
The [assembly model](docs/assemblies.md) adds editable primitive definitions,
physical instances and sourced mass/CG/inertia, with passing independent native
fixtures and matched [saved examples](examples/aircraft-assembly/README.md).
Independent native fixtures and actual GUI mass/edit/save/visibility checks pass;
the [accepted illustrative assembly](docs/evidence/prompt34-acceptance.json)
remains physically unvalidated.
The [one-way load-transfer pipeline](docs/load-transfer.md) conserves force and
moment between differing analytic source and structural receiver grids, with
passing native support reactions and [saved load figures](examples/load-transfer/README.md).
Its initial rectangular-wing profile verifies static equilibrium; actual CFD
coupling, structural accuracy and physical validation remain outside this gate.
The [preliminary performance/static calculator](docs/performance-stability.md)
adds sourced wing loading, bounded force/power balance and local CG sensitivity,
with reproducible mathematical and documented MIT reference cases. Missing inputs,
stale snapshots and out-of-envelope requests remain explicit; pitch trim and
physical flight validity are unassessed.
The [static engine display](docs/engine-display.md) reuses sleeve recipes and
assembly links for editable illustrative casing, shaft, hub and patterned vanes,
with passing native persistence, clearance and static3MF checks, plus actual UI
creation/edit/save/reopen/export and exploded inspection. Engine family
was unresolved at display acceptance; the user subsequently selected gas turbine
for the requirements branch. Operating performance is not specified.
The [engine-analysis requirements gate](docs/engine-analysis-requirements.md)
selects educational ideal-Brayton reference algebra under the user's delegation.
Its typed mathematical model has passing reference/refusal checks; dependent
real-engine physics remains blocked on actual component/operating/material data.
The [bounded span sweep](docs/span-sweeps.md) preserves source CAD and saves actual
conditional preliminary calculations, with verified cancellation/resume, exact
cache reuse, failed points and independent comparison of candidate outputs.
The [constrained grid optimizer](docs/optimization.md) keeps required lift fixed,
retains infeasible designs and independently re-evaluates its selected span under
the same explicit preliminary-model limits.
See [scope](docs/product-scope.md), [architecture](docs/adr/0001-host-boundaries.md),
[decisions](docs/decisions.md) and [working rules](AGENTS.md).
