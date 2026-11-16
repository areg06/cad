# CalculiX 2.23 steady thermal reference — research only

No thermal solver, GUI, build or scientific plot was run. Page38 was extracted
and visually reviewed. The installed ccx2.23 arm64/SPOOLES runtime and its receipt
are reused from prompt32; no version probe was repeated.

- Use `*HEAT TRANSFER,STEADY STATE,SOLVER=SPOOLES,DIRECT` and one procedural
  increment `1.,1.`. Source `heattransfers.f:48-53,100-146` sets nmethod1 for
  steady state, versus transient nmethod4. This constant-k mathematical problem
  is linear, while the general heat-transfer procedure uses nonlinear iteration.
- Use full-integration `C3D8` (eight nodes,2×2×2 Gauss points). The manual lists
  `DC3D8` as an identical compatibility alias; `elements.f:126-139` removes its
  D-prefix. `e_c3d_th.f:155-181,306-321` selects eight points. Do not use C3D8R.
  The structural C3D20R one-layer guard is not a thermal C3D8 restriction.
- The material contains a separate `*CONDUCTIVITY` definition, default `TYPE=ISO`,
  with units W/(m K) in SI. No elasticity or appearance property substitutes for
  conductivity. One constant row `10.` supplies the proposed verification value.
  No temperature dependence is invented.
- Temperature input constraints use **DOF11**: `COLD,11,11,300.` and
  `HOT,11,11,400.`. `bounadd.f:96-118` maps documented input11 to internal0.
  Internal degree0 must not be emitted as the documented boundary interface;
  this is not a claim that every native parser path rejects input0.
- Density and specific heat are not required for this no-body-load steady case.
  `calinput.f:1627-1718` requires them for dynamic/transient nmethod2/4. The
  pure-thermal ithermal2 branch skips elasticity. `node181.html` likewise requires
  heat capacity for transient calculations. Initial temperature300K can be an
  explicit starting guess; it does not create a transient experiment.
- Request `*NODE PRINT,NSET=NALL,TOTALS=NO` with `NT,RFL`, and
  `*EL PRINT,ELSET=EALL,GLOBAL=YES` with `HFL,COORD`. NT and TS are equivalent.
  Preserve raw node values and sum reactions independently by geometric groups.

## Actual source-defined DAT formats

| Key | Header prefix | Rows | SI units |
|---|---|---|---|
| NT | `temperatures for set NALL and time ...` | nodeID,T | K |
| RFL | `heat generation for set NALL and time ...` | nodeID,RFL | W |
| HFL | `heat flux (elem, integ.pnt.,qx,qy,qz) for set EALL and time ...` | elementID,IPID,qx,qy,qz | W/m² |
| COORD | `global coordinates (elem, integ.pnt.,x,y,z) for set EALL and time ...` | elementID,IPID,x,y,z | m |

`printout.f:128-146,276-294`, `printoutnode.f:79-89,113-119`, and
`printoutint.f:590-637` prove these headers/fields. Reals use E13.6 and header
time E14.7. RFL's “heat generation” heading is **nodal heat power**, not W/m³.
Check all nodes and all eight integration points per element, finite values,
unique IDs, source coordinates and final step/increment/time. Preserve the
already observed common STEP1/INCREMENT1 metadata support.

## Analytical signs and proposed case

The proposed rod is L0.1m, width/height0.01m, A1e-4m², k10W/(m K),
Tleft300K and Tright400K, with no sources, convection or radiation and insulated
remaining faces. Direct derivation gives:

`T(x)=300+1000*x`, `gradT=(1000,0,0) K/m`,
`q=-k*gradT=(-10000,0,0) W/m²`, `|Q|=1W`.

`thermmodel.f:42-56` explicitly computes q=-k gradT. The thermal nodal assembly
in `resultstherm.f:585-613` is fn(0,node)=-integral(q·gradN)dV, and RFL prints
that fn. Therefore **cold RFL sums to−1W, hot RFL to+1W**, total0: positive is
heat supplied to the body. Outward physical boundary heat-flow signs are opposite.
These are analytical/source predictions, not observed native values.

`proposal.json` offers nested4/32/256-element full-integration meshes
(20/81/425 nodes), temperature max error1e-3K, gradient/flux relative errors1e-5,
end/balance heat errors1e-5W, and boundary temperature error1e-6K. All are
prospective project screens above E13.6 rounding; root must select and freeze
before data. The exact linear field belongs to the affine C3D8 space, so report
raw patch-test errors and shared-node differences without claiming an observed
asymptotic order, GCI or general mesh independence.

Retain solver.log/.sta/.cvg and require native convergence evidence as well as
independent thermal checks. `checkconvergence.c:165-176,326-331,412-427` controls
thermal convergence and writes .sta only after convergence. Pure thermal runs
normally print `convergence`; the literal `thermal convergence` is for the
uncoupled branch, so do not require that more specific phrase blindly.
`openfile.f:56-85` documents .sta and .cvg headings, including flux/temperature
residual/correction columns. Actual values/iterations are UNRUN.

No claim is made about thermal stress, fatigue, creep, hot-engine life, radiation,
convection, transients, flutter or material allowables.

## Primary sources and local proof

- Official release page: https://www.dhondt.de/ (2.23 verified current).
- Official HTML manual: https://www.dhondt.de/ccx_2.23.htm.tar.bz2
  SHA256ed14b31b51972d5492209a42fcd52a062e36cbc7843bcd358617cb3aee0da736.
- Official source: https://www.dhondt.de/ccx_2.23.src.tar.bz2
  SHA2569c88385c10fb04f5dc6c4e98027a51bebdd8aee3920e05190d6c1dd08357d6e7.
- Source digests are observed after HTTPS download in32, not claimed as independently
  published checksums. This research reuses and rehashes those exact archives.
- `manual-pages.json`, `source-receipts.json` and `source-excerpts.json` bind exact
  installed-version API evidence. Source is GPL2; full license is already retained
  at `benchmarks/structural-beam/ccx-source-license.txt`.
- Runtime receipt: `docs/evidence/prompt32-calculix-runtime/runtime-receipt.json`,
  SHA25690e4c5538adcb44d062386f59671329cdf0e6915dde43c91b0a756709626729f.
  This vendor binary is pinned; no undocumented compiler/source attestation is made.
