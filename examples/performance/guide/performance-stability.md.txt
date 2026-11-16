# Bounded preliminary performance and static stability

Prompt36 **PASS** provides a small host-independent analytic calculator. Saved
case replay and the full429-test matrix pass in all three environments. It launches no
FreeCAD, aerodynamic solver or heavy worker. Inputs describe a fixed complete-
aircraft configuration; numerical agreement verifies arithmetic, not a vehicle.

## Supported calculations

Wing loading requires explicit weight in newtons and reference wing area.
The steady wings-level force/power calculation additionally requires density,
viscosity, sound speed, a sourced linear lift curve, a parabolic drag polar with
the same wing-area reference, and speed-bounded shaft power/propeller efficiency.
It uses

`q=rho V²/2; CL=W/(qS); alpha=(CL−CL0)/CLalpha; CD=CD0+k CL²; D=qS CD`

and `Pprop_required=DV`, `Pshaft_required=DV/eta`,
`Pprop_available=eta Pshaft_available`. Power and efficiency interpolate linearly
between explicitly supplied speed rows. Positive excess power is conditional
force/power feasibility. Pitch trim, controls, climb rate, endurance and range
are not assessed. The formulas follow [NASA lift](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/lift-equation/),
[NASA drag](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/drag-equation/)
and [MIT propeller power notes](https://web.mit.edu/16.unified/www/archives%202007-2008/spring%20temps/psets/systems/airpowernotes.pdf).

The declared aerodynamic speed, Reynolds, Mach and linear-alpha intervals all
apply; this drag/lift profile limits Mach to0.3 and alpha to±0.3rad or narrower
supplied bounds. These are scope limits, not accuracy guarantees. Queries outside
any aerodynamic/propulsion interval retain their reasons and `prediction:null`.
The calculator does not interpolate altitude, temperature or aircraft state.

Stall speed is `sqrt(2W/(rho S CLmax))` only when a separately sourced, justified
maximum for the complete fixed aircraft configuration exists. Its Reynolds/Mach
envelope must include the calculated point. The example has no CLmax and reports
missing data. A deliberately chosen mathematical CLmax tests the formula only;
it supplies no aircraft stall evidence. Explicit CLmax also bounds the power
calculation when provided. An airfoil/wing-only scope is rejected.

## Static reference conventions

The separate local stability calculation accepts fixed-control `CZ_alpha` and
`Cm_alpha` in radians in **equilibrium stability FRD axes**: Xforward along the
reference velocity, Yright, Zdown, positive pitch moment nose up. Aft displacement
`h` is measured along the negative sourceX direction and divided by reference
chord. The input declares its coordinate origin; it is not assumed to be MAC LE.

For a pure reference translation, `Cm_alpha(h)=Cm_alpha_ref−(h−href) CZ_alpha`.
Thus the neutral reference shift is `href+Cm_alpha_ref/CZ_alpha`. Negative
`Cm_alpha` is locally restoring. The neutral classification uses an arithmetic
absolute threshold1e−12/rad, not a physical uncertainty band. A neutral point
outside the declared CG interval is unavailable, with no extrapolated position
or margin. No fuselage-to-stability rotation, assembly CG binding, derivative
recomputation or re-trim is inferred.

The documented [MIT B747 source](https://ocw.mit.edu/courses/16-333-aircraft-stability-and-control-fall-2004/65d2451d3566ca3a6daa8171040d43d3_lecture4.m)
provides dimensional derivatives at Mach0.8,40000ft,level flight. Using its
rho=.3045kg/m³,U=235.9m/s,S=511m²,cbar=8.324m gives
CZalpha=−4.92018698656/rad and Cmalpha=−1.02310631229/rad. The independently
derived neutral reference shift is.207940534595chord, or1.73089700997m aft of
the original referenceCG. Its absolute MAC-LE CG and fuselage incidence are
unstated. These are derived reference translations, not published measured
neutral-point values or new solver output. [MIT's axis/linearization notes](https://ocw.mit.edu/courses/16-333-aircraft-stability-and-control-fall-2004/c6eee980ed173de9dde7f4ee453354ee_lecture_4.pdf)
also distinguish CZalpha from negative lift-curve slope. The case leaves unrelated
performance inputs missing. Its local Mach0.8 derivative translation does not
extend the separate low-Mach performance model.

## Inputs, saved records and freshness

See [mathematical inputs](../benchmarks/performance/analytic-aircraft.json) and
[MIT reference inputs](../benchmarks/performance/mit-b747-local.json).
Each block is either explicit sourced data or `null`; unknown fields, invalid
units/frames, nonfinite values, unsupported scope and invalid intervals refuse.
The small request is bounded to16speeds and9CG points. Geometry records include
a declared source snapshot SHA256, revision UUID and reference representation.
The supplied reference scalars do not establish a native CAD or BREP match.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_performance.py evaluate \
  --inputs benchmarks/performance/analytic-aircraft.json --directory <fresh-path>
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_performance.py inspect \
  --directory <saved-path> --current <current-inputs.json>
```

The save writes immutable input/result files and exact implementation snapshots,
publishing its record last after checking the source fence. Existing paths refuse.
Inspection verifies hashes and frozen/current implementation bytes, then replays
the algebra. Changed code or altered results refuse; historical files remain.
Freshness is `current_declared_inputs` only relative to the explicitly supplied
current snapshot; absent current context gives `unknown_stale`. Live CAD is not
observed. Recapture source hashes/revisions/configuration when they change.

Per-study fingerprints include their required dependencies, optional CLmax for
power, and case/project/revision/configuration context. Weight changes invalidate
wing loading, power and stall; propulsion changes invalidate power; source local
derivative changes invalidate CG sensitivity. Geometry/hash/revision changes
invalidate every study. Fixed-source stability data are not silently updated
when an unrelated performance atmosphere changes.

Existing [solver capabilities](../benchmarks/performance/installed-capability-audit.json)
expose no verified dedicated static derivatives. VSPAERO's wake-CL check is a
limited numerical-history check; XFOIL is isolated2D; SU2 cases have fixed source
conditions. Separate engine source routines are not accepted adapter capabilities.
Static stability is separate from dynamic response, control behavior and flutter.
No flight approval or physical validation is generated.

## Verification records

[Independent worked examples and primary-source metadata](../benchmarks/performance/README.md)
precede the final saved study runs. The mathematical case has W100N,rho1.25,S2m²,
V20m/s,CD0.02,k.05,eta.8,Pshaft300W: wing loading50N/m²,CL.2,D11N,
required propulsive/shaft power220/275W and excess propulsive power20W. The
independent check uses `D=W CD/CL`. A250W variant has a20W deficit. These chosen
constants, including the artificial constant atmosphere, are not a real aircraft.

Focused arithmetic, refusal and persistence tests are distinct from native solver
integration, manual UI observations and physical checks. All17focused checks and
12public saved-case comparisons pass, alongside429tests in each runtime. Exact
source/release/preferences and strict deep vendor seal checks pass. See
[acceptance](evidence/prompt36-acceptance.json), [saved cases](../examples/performance/README.md)
and [public invalidation evidence](evidence/prompt36-public-freshness.json).
