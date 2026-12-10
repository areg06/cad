# Workspace map

The checkout separates application code, example data, user projects and local
runtime state. Existing paths are stable: launchers, saved project references,
acceptance runners and historical receipts use them.

| Location | Contents |
| --- | --- |
| [AeroWorkbench.command](../AeroWorkbench.command) | Normal modern workspace launcher |
| [src/aeroworkbench](../src/aeroworkbench) | Application implementation: domain, commands, adapters and workers |
| [freecad](../freecad) | FreeCAD workbench entry points and launch macros |
| [integrations](../integrations) | MCP service and native terminal integration |
| [scripts](../scripts) | Development tools, launchers, native acceptance runners and packaging commands |
| [tests](../tests) | Portable automated checks and native FreeCAD acceptance macros |
| [projects](../projects/README.md) | Coursework and engine project files, versioned print kits and project evidence |
| [examples](../examples) | Retained example CAD, analysis jobs, reports and regression results |
| [benchmarks](../benchmarks) | Reference inputs, runtime records and numerical acceptance definitions |
| [docs](.) | Feature guides, architecture, decisions, progress and acceptance evidence |
| [packaging](../packaging) | Local package metadata and dependency notices |
| [releases](../releases) | Previously accepted local release archives and receipts |
| `output/` | Generated report/render deliverables; includes unique retained output |
| `tmp/` | Historical run workspaces, source captures, recovery backups and vendor-cache quarantines |
| `.deps/` | Installed local solver, mesher and terminal runtimes, source and build provenance |
| `.venv/`, `.venv-mcp/`, `.venv-vsp/` | Separate developer and integration Python environments |
| `.aeroworkbench/` | Local workspace preferences, active bridge, terminal-associated host state and recovery files |

Start with the [project index](../projects/README.md) for CAD files and the
[modern workspace guide](modern-workspace.md) for application controls. Core
development commands are in the [main README](../README.md#develop-the-core).
The [environment record](environment.md) identifies the installed host and
optional tools.

[Progress](progress.md) records observed checks and limitations;
[decisions](decisions.md) records scope and design choices. The numbered
playbook ends at prompt 42. Subsequent work is recorded by task name and date.

## Cleanup and retained history

The 2026-11-19 cleanup removed unused application/dependency downloads, the
completed terminal SDK/build and superseded wheel experiment, project bytecode,
development caches, generated font caches and local Finder metadata. See the
[cleanup receipt](evidence/workspace-cleanup01/README.md) for exact counts,
preservation verification and the per-file deletion ledger.

`tmp/` is not entirely disposable in this checkout. In particular,
`scripts/check_final_release.py` and its native macro consume inputs under
`tmp/prompt42/`. Other historical runs contain unique failure logs, saved CAD
observations, backup preferences and quarantined vendor files. These remain at
their recorded locations. Earlier project revisions and unique `output/`
deliverables are retained too.

Installed `.deps/` runtimes and all three Python environments remain available.
Removed installers can be downloaded again using the versions and hashes in
the environment/evidence records. Rebuilding the terminal will recreate its
build-only SDK through the existing [build procedure](terminal.md).
