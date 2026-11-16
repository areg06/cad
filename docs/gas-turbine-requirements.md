# Gas-turbine branch requirements

The user selected **gas turbine** on2026-11-17. Intended use is still missing;
the focused use question is pending. Prompt38 remains **BLOCKED** on that input.
No turbojet/turbofan/turboprop/turboshaft architecture, operating condition or
engine design has been selected. The existing display stays illustrative.

## Proposed first analysis

Propose one ideal, constant-specific-heat Brayton **power-cycle reference case**,
reporting state temperatures, work/heat per unit mass and thermal efficiency.
This is a candidate for a learning/reference task. It is not yet the selected
analysis, and it supplies no aircraft thrust, fuel consumption or real-engine
rating. The intended use must establish whether it answers a useful question.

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

Proposed adapter interface, to finalize after intended-use selection:

| Direction | Typed quantities and required context |
| --- | --- |
| Input | Case UUID; explicit user selection/use; fixed method/version; absolute low pressure inPa; cold/hot cycle temperatures inK; pressure ratio and gamma dimensionless; constant cp inJ/(kg·K); provenance and idealization qualification |
| Output | Input digest/method identity; four cycle-state pressuresPa/temperaturesK; positive compressor work input and turbine work outputJ/kg; net work and heat-in/heat-outJ/kg; dimensionless thermal efficiency; numerical-check status; physical validation unestablished |
| Refusals | Missing use/provenance/units, nonfinite/nonpositive quantities, pressure ratio≤1, gamma≤1, hot state no hotter than compressed state, overflow, unsupported losses/maps or requested real-engine outputs |
| Applicability | Fixed mass of calorically perfect ideal gas; reversible adiabatic compressor/full expander; isobaric heat addition/rejection; no pressure losses, cooling, fuel-mass addition, heat loss, kinetic/potential energy or mechanical losses |

These are proposed numerical contracts, not implemented engine simulation.
Only the independent family/use/provenance contract currently exists in code.
No dependency is inferred from the display geometry, and no engine worker is
registered. Numerical consistency checks must compare both heat and work routes
and refuse a result whose provenance or state conventions differ.
The generic worker quantity allowlist currently lacksJ/kg; a selected numerical
adapter must add/validate its required specific-energy unit before registration,
without passing dimensional quantities through untyped settings.

## Constructed mathematical reference proposal

Use MIT's equations with deliberately chosen verification constants:
low pressure100000Pa, cold temperature300K, hot temperature1200K,
pressure ratio2^(7/2), gamma7/5 and cp1000J/(kg·K). All are mathematical fixture
inputs; none is the user's operating point, measured gas property or hardware
limit. The numbers are constructed here, not published experimental results.

Their exact temperature ratio is2, giving compressed/exhaust temperatures600K,
compressor/turbine/net work300000/600000/300000J/kg, heat-in/out600000/300000J/kg,
and thermal efficiency0.5. The independent first-law route and pressure-ratio
efficiency relation must agree. Propose relative1e−10/absolute1e−6 in the declared
dimensional units and absolute1e−12 for efficiency; these are prospective
arithmetic checks, not physical error estimates. No model has been run for this
proposal. A zero-heat/zero-net-work boundary must be refused rather than reported
as a useful engine state.

Proposed pilot budget: one scalar case in one standard-library process,
one heavy lease if routed through the worker manager, actual normal-pressure1
admission,30s elapsed stop,256MiB sampled RSS stop,8MiB workspace, and512MiB free
disk reserve. These are prospective modest execution limits, not measured engine
runtime/capacity or operating limits. Register the exact implementation/reference
and monitor protocol before any live model run; do not expand a workload from an
estimate alone.

## Data prerequisites and separate future tasks

[NASA/TM-2016-219147](https://ntrs.nasa.gov/citations/20160012485) describes
component-map/design-point modeling beyond an ideal cycle. That report is a
reference candidate, not an installed/accepted engine adapter or permission to
fill missing maps. Its illustrative engine data must not become the user's data.

| Order / discipline | Remaining inputs and acceptance evidence |
| --- | --- |
| 1. Requirements | Actual intended use and question; choose a bounded first method/reference case with explicit assumptions. Current blocker. |
| 2. Ideal system reference, conditional | Finalize the numerical contract above, independently check constructed arithmetic, reject invalid cycles, persist/replay exact inputs/results and measure the registered pilot. Verification establishes only the ideal equations. |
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

Before live implementation, intended use and the first method's applicability
remain required. If the use concerns an actual engine, architecture, operating
conditions, trustworthy component/reference data and the model's engineering
judgments must also be explicit. Physical testing and operating qualification
remain unestablished. Source receipts/hashes are in
[gas-turbine-sources-01.json](../benchmarks/engine-analysis/gas-turbine-sources-01.json).
