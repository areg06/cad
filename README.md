# AeroWorkbench

An aviation CAD application built first as a FreeCAD workbench, with an
independent Python domain/command layer, an embedded Codex assistant and a real
terminal. The project is being implemented through the supplied numbered
playbook; see [progress](docs/progress.md) for actual supported capabilities.

The core currently supports validated project/wing schemas, explicit units and
frames, stable IDs and JSON round trips. See [units and frames](docs/units-and-frames.md).
Workbench geometry and Codex integration are not implemented yet. FreeCAD and
solver packages are not Python dependencies of the core.

## Develop the core

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
make test PYTHON=.venv/bin/python
make lint PYTHON=.venv/bin/python
```

Without installing any dependencies, run `make test` with a compatible Python.
The core uses Python 3.10-compatible syntax. Import checks passed on development
Python 3.13.0 and FreeCAD 1.1.4's Python 3.11.14. FreeCAD supplies Qt/PySide6 6.8.3;
use its embedded interpreter for native modules. See [environment](docs/environment.md).
Never install a second Qt into FreeCAD.

## Code boundaries

| Package | Responsibility |
| --- | --- |
| `domain` | Host-independent units, geometry parameters and project schemas |
| `commands` | Validated, transport-independent operations |
| `adapters/freecad` | Host geometry, GUI, main-thread scheduling and persistence |
| `adapters/codex` | Codex protocol/process integration |
| `workers` | Background job contracts, with one heavy worker by default |

Adapters are intentionally empty until their numbered implementation tasks.
See [scope](docs/product-scope.md), [architecture](docs/adr/0001-host-boundaries.md),
[decisions](docs/decisions.md) and [working rules](AGENTS.md).
