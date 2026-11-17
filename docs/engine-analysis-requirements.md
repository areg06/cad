# Engine analysis requirements gate

Prompt38: **PASS for the selected requirements/contract scope**. The user selected
**gas turbine**, then delegated remaining choices on2026-11-17. Select an educational
ideal constant-cp Brayton power-cycle reference. Prompt37's
editable static display and digital print export pass. They supply no operating
engine data. The actual delegation, first analysis, constructed mathematical
reference, typed contracts, prospective budget and ordered data gates are in
[branch requirements](gas-turbine-requirements.md). Real-engine physics remains
BLOCKED where required component/operating/material/validation data is absent.

The actual family/use/delegation-provenance record is
[selection.json](../benchmarks/engine-analysis/selection.json). The earlier all-null
snapshots remain under history. The gas-turbine choice supplies no particular
architecture, operating point or measured component data.

## Current capability and interface

Existing accepted adapters cover isolated airfoils, a single-wing VSPAERO model,
fixed supplied Euler reference cases and bounded structural reference/wing-load
cases. None is an accepted engine-physics module. The preliminary performance
calculator consumes supplied shaft-power/efficiency curves; it does not generate
engine maps. The static display has no operating data. This is a limitation of
the accepted adapters, not a claim about every capability of their upstream
solver source.

[EngineSelection](../src/aeroworkbench/domain/engine_requirements.py) is an
immutable host-independent input boundary with explicit nullable family/use and
selection provenance. Its output reports missing choices and keeps advanced
physics BLOCKED, first analysis null and numerical prediction null. Even a
complete choice requires a separately scoped method/data/validation gate; a
selection is not a functioning simulation or launch authorization. No worker is
registered by this interface.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B \
  scripts/check_engine_requirements.py \
  --selection benchmarks/engine-analysis/selection.json
```

This read-only command returns2 for a valid blocked requirement report,1 for
invalid input. It launches no CAD host/solver and writes no result files. JSON
must have exactly the schema fields, no duplicate/nonfinite values, and be at
most16KiB. A partial answer clears only its own missing selection field.

Future selected-module contracts must carry typed dimensional inputs with units,
provenance and applicability bounds, method/version/reference-case identity,
component/configuration identity and boundary-condition conventions. Require
only actual dependencies of that specific method, and distinguish missing input
from an invalid input or out-of-envelope request. Do not hide quantities in
untyped settings. Existing JobSpec/Adapter/JobManager and resource monitoring are
reusable execution/provenance transport, not engine validation. Review supported
units only after method selection; do not silently reinterpret RPM, angular
speed, absolute/gauge pressure, static/total temperature or electrical quantities.

## Work after selection

1. Record the actual family, intended use and one narrow question. Keep all other
   analysis disciplines out of that first scope.
2. Capture primary method/reference sources and their versions/hashes. Identify
   the assumptions, component configuration and applicability range. Select one
   documented case with independently checkable expected values; if none is
   available, keep validation blocked.
3. List required operating conditions, component data/maps, material-temperature
   data, boundary conditions and validation evidence. Mark each supplied,
   missing or not applicable with a reason; do not require unrelated advanced
   inputs for a narrow system-level case. Record expert judgments separately.
4. Specify the selected module's typed input/output contract and validation,
   reference tolerances justified before execution, missing-data behavior and
   ordered family-specific backlog. Keep mathematical verification separate
   from experimental validation and operational limits.
5. Register a modest prospective resource budget for that actual method. Default
   to one heavy worker, actual normal-pressure admission and monitored elapsed/
   memory/disk bounds on the8GiB target. No engine-runtime measurement exists
   yet, so numerical resource values and capacities remain unselected.
6. Before live implementation, state every outstanding data/expert prerequisite.
   Do not fabricate component maps or convert a reference result into an
   operating limit. Live implementation remains blocked until its prerequisites
   and acceptance protocol are explicit.

Keep these future tasks separate; the actual backlog depends on the family:

| Discipline | Required scoping evidence before implementation |
| --- | --- |
| System performance | Energy/power/thrust definitions, configuration, operating point, source data or maps and independent reference comparison |
| Component flow | Fluid model, actual passage geometry, inlet/outlet/rotation conditions, numerical method and mesh/convergence/validation evidence |
| Thermal loading | Heat sources, temperature-dependent properties, interfaces, thermal boundary conditions and documented heat-balance/reference checks |
| Structural life | Sourced loads, temperature/stress history, material/allowable/fatigue data, life method and expert-reviewed validation scope |
| Rotor dynamics | Rotor/support/bearing model, speed/loading definitions, damping/gyroscopic assumptions and modal/response reference evidence |

These rows are requirements categories, not selected analysis implementations.
The gas-turbine-specific backlog and primary reference candidates are documented;
selection of the numerical module/reference and implementation of its contract
remain deferred until the required intended-use answer. Physical testing, engine design
ratings and operational approval remain unestablished.

## Independent verification

Eight focused checks pass in each of the three selected Python environments;
the all-package host-forbidden import check and three-file Python3.10/Ruff checks
pass. Actual public CLI inspection returns expected blocked exit2. Original
preferences/release/saved pairs, prompt37 source fence and strict vendor seal0
pass separate preservation checks. See
[focused evidence](evidence/prompt38-independent-checks.json),
[actual requirement report](evidence/prompt38-selection-report.json) and
[preservation](evidence/prompt38-independent-preservation.json).

Those earlier checks supported only the independent selection interface; their
then-BLOCKED status is historical. The later delegated scope adds the implemented
ideal-cycle contract and10focused checks per runtime. No new full regression
matrix, native engine integration or physical check is claimed by this task.

After the actual gas-turbine choice, eight focused tests pass again per runtime
and the public report lists only intended_use as missing. The field-specific
reason preserves partial answers instead of requesting the family again. See
[continuation checks](evidence/prompt38-gas-turbine-01-checks.json). Primary-source
research and the proposed numerical reference have not run an engine model.
