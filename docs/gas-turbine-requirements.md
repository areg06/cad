# Gas-turbine branch requirements

The user selected **gas turbine** and then delegated the remaining choices
on2026-11-17. Choose **learning/reference analysis of an ideal Brayton power
cycle** under that delegation. Prompt38's requirements/contract gate is **PASS**.
No turbojet/turbofan/turboprop/turboshaft architecture, operating condition or
engine design has been selected. The existing display stays illustrative.

## Selected first analysis

Select one ideal, constant-specific-heat Brayton **power-cycle reference case**,
reporting state temperatures, work/heat per unit mass and thermal efficiency.
It answers how its abstract cycle states, energy transfers and ideal efficiency
relate under the declared assumptions. It supplies no aircraft thrust, fuel
consumption or real-engine rating.

[MIT section3.7](https://web.mit.edu/16.unified/www/SPRING/propulsion/notes/node27.html)
defines the ideal cycle with reversible adiabatic compression/expansion and
constant-pressure heat transfer. With constant cp/gamma, its equations relate
heat, net work and efficiency to the cycle states and pressure ratio. The
[NASA aircraft-cycle description](https://www.grc.nasa.gov/www/k-12/airplane/brayton.html)
separates the shaft turbine from the nozzle; a whole power-cycle expansion must
not be relabelled as a turbojet's compressor-driving turbine.
The cycle states are abstract thermodynamic states with negligible kinetic energy;
no aircraft freestream/static-to-total conversion or engine station mapping is
implied by their numbering.

Implemented host-independent input/output contract in
[gas_turbine.py](../src/aeroworkbench/domain/gas_turbine.py):

| Direction | Typed quantities and required context |
| --- | --- |
| Input | Case UUID; explicit user selection/use; fixed method/version; absolute low pressure inPa; cold/hot cycle temperatures inK; pressure ratio and gamma dimensionless; constant cp inJ/(kg·K); provenance and idealization qualification |
| Output | Input digest/method identity; four cycle-state pressuresPa/temperaturesK; positive compressor work input and turbine work outputJ/kg; net work and heat-in/heat-outJ/kg; dimensionless thermal efficiency; numerical-check status; physical validation unestablished |
| Refusals | Missing use/provenance/units, nonfinite/nonpositive quantities, pressure ratio≤1, gamma≤1, hot state no hotter than compressed state, overflow, unsupported losses/maps or requested real-engine outputs |
| Applicability | Fixed mass of calorically perfect ideal gas; reversible adiabatic compressor/full expander; isobaric heat addition/rejection; no pressure losses, cooling, fuel-mass addition, heat loss, kinetic/potential energy or mechanical losses |

This is implemented ideal reference algebra, with immutable canonical inputs and
typed states/results. It is not a real-engine simulation.
No dependency is inferred from the display geometry, and no engine worker is
registered. Numerical consistency checks must compare both heat and work routes
and refuse a result whose provenance or state conventions differ.
The separate generic worker quantity allowlist currently lacksJ/kg. This small
calculator uses its own explicit SI boundary; any future worker registration must
add/validate that unit without using untyped settings to bypass it.

## Constructed mathematical reference and evidence

Use MIT's equations with deliberately chosen verification constants:
low pressure100000Pa, cold temperature300K, hot temperature1200K,
pressure ratio2^(7/2), gamma7/5 and cp1000J/(kg·K). All are mathematical fixture
inputs; none is the user's operating point, measured gas property or hardware
limit. The numbers are constructed here, not published experimental results.

Their exact temperature ratio is2, giving compressed/exhaust temperatures600K,
compressor/turbine/net work300000/600000/300000J/kg, heat-in/out600000/300000J/kg,
and thermal efficiency0.5. The independent first-law route and pressure-ratio
efficiency relation agree in the focused reference check. Use relative1e−10/absolute1e−6 in the declared
dimensional units and absolute1e−12 for efficiency; these are prospective
arithmetic checks, not physical error estimates. Ten focused mathematical tests
pass in each of the three Python runtimes, including the public CLI, invalid
inputs, immutable capture, unit/provenance guards and inconsistent-output refusal.
Zero-heat/zero-net-work and nonfinite cases are refused.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_gas_turbine.py \
  --inputs benchmarks/engine-analysis/ideal-brayton-reference.json
```

Registered prospective pilot budget: one scalar case in one standard-library process,
one heavy lease if routed through the worker manager, actual normal-pressure1
admission,30s elapsed stop,256MiB sampled RSS stop,8MiB workspace, and512MiB free
disk reserve. These are prospective modest execution limits, not measured engine
runtime/capacity or operating limits. Register the exact implementation/reference
and monitor protocol before any live model run; do not expand a workload from an
estimate alone. At prompt38 the separate monitored pilot was unrun at warning2;
lightweight portable mathematical/CLI checks do not establish that pilot's memory
or elapsed capacity. Prompt38 is a requirements/contract gate and does not require
a live engine worker. Reference inputs, source receipts, numerical protocol and
deferred-engine data gates are explicit.

Prompt42 later completes the modest installed0.2.2 reference CLI at normal1:
0.062051s,24788992B reaped-child lifetime max RSS,300000J/kg net work and0.5
efficiency. See [actual installed math](evidence/prompt42-installed-math.json).
This clears the ideal-reference CLI pilot only; no production engine worker,
persistent engine-study manager or real-engine capacity/limits are established.
Earlier prospective/unrun selection snapshots remain unchanged as history.

## Data prerequisites and separate future tasks

[NASA/TM-2016-219147](https://ntrs.nasa.gov/citations/20160012485) describes
component-map/design-point modeling beyond an ideal cycle. That report is a
reference candidate, not an installed/accepted engine adapter or permission to
fill missing maps. Its illustrative engine data must not become the user's data.

| Order / discipline | Remaining inputs and acceptance evidence |
| --- | --- |
| 1. Requirements | PASS: delegated learning/reference use, ideal power-cycle question, primary equations, explicit constructed case and assumptions. |
| 2. Ideal system reference | Contract/arithmetic/public CLI and prompt42 monitored ideal-reference CLI pilot PASS. Persistent engine-study/operating worker remains absent; larger execution needs measured cost. Verification establishes ideal equations only. |
| 3. Real design-point performance | Actual architecture/spool arrangement, station definitions, inlet conditions/flight point, gas/fuel properties, component efficiencies/losses, bleed/cooling and shaft/nozzle balances; sourced design data and a matching documented reference comparison. Missing. |
| 4. Off-design system performance | Sourced compressor/turbine maps with corrected-speed/flow definitions, reference conditions, interpolation/scaling validity, operating-line matching and reference data; convergence and no-extrapolation evidence. Missing. |
| 5. Component flow | Actual passage/rotating geometry, frame/speed, fluid/turbulence/compressibility model and inlet/outlet/wall conditions; rotating-interface, mesh/convergence and experimental/reference checks. Existing supplied Euler cases do not validate this branch. |
| 6. Thermal loading | Gas-side heat transfer/temperature distribution, cooling/contact/radiation conditions, geometry and temperature-dependent properties; heat-balance and documented thermal benchmark plus validation scope. Missing. |
| 7. Structural life | Sourced mechanical/thermal load histories, material condition, temperature-dependent constitutive/allowable/fatigue/creep data and a suitable failure/life method; expert-reviewed applicability and validation. Missing. |
| 8. Rotor dynamics | Rotor/inertia/shaft/support/bearing model, speed history, damping, gyroscopic/unbalance assumptions and critical-speed definitions; independent modal/response benchmarks and relevant validation. Missing. |

Only the selected method's actual dependencies should block its work. Maps and
hot-section material data are not inputs to the proposed ideal algebra, but are
required where the later model depends on them. No temperature limit, RPM,
pressure rating, fatigue life or surge margin has been invented.

Before real-engine implementation, architecture, operating
conditions, trustworthy component/reference data and the model's engineering
judgments must be explicit. Those dependent branches remain BLOCKED on their data.
Physical testing and operating qualification
remain unestablished. Source receipts/hashes are in
[gas-turbine-sources-01.json](../benchmarks/engine-analysis/gas-turbine-sources-01.json).
