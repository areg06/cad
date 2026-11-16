# One-way aerodynamic-to-structural load transfer (prompt35)

Status: **PENDING native reaction and visual acceptance**. Prerequisite34 PASS
is committed28691ca. The core/serialized-input/SYNTHETIC reaction tests pass;
no native35 structural result or load figure has run at this registration.

## Supported initial representation

This profile uses a mathematical prismatic wing: chord0.2m, semispan1m,
thickness0.04m. Source coordinates are aircraft FRD: Xforward, Yright, Zdown;
the planar upper interface is Z=−0.02m with known outward normal(0,0,−1).
The right wing spans Y0..1m; explicit mirrored geometry spans−1..1m.
It is not the existing NACA CAD loft or an imported CFD surface. All properties
and loads are declared analytic verification inputs, physically unvalidated.

Wing component UUID, revision UUID and canonical physical-geometry hash bind
source and receiver. Source case UUID, pressure reference, frame, length/load
units and moment origin are immutable captured inputs. The mapper requires an
explicit current geometry and refuses mismatched/stale identities or dimensions.
Worker contract1 additionally binds native inputs, mesh, material, protocol,
runtime and execution sources; JobManager retains revision/settings staleness.

The domain and worker interfaces import neither FreeCAD nor Qt. Application
adapters can call `AeroLoadCase`, `ReceiverGrid`, `map_loads` and the immutable
`capture_case` API; the public reference runner exposes the accepted profile.
No native CAD document is mutated by this coupling pipeline.

## Integration and coordinate conventions

Each receiver top cell uses the four affine bilinear Q4 shape functions. Nodal
force is `f_a = integral(N_a * traction dA)` for a pressure patch or
`f_a = integral(N_a(line(y)) * q(y) dy)` for a sectional force. Source patch
boundaries and receiver cell boundaries form exact overlap rectangles; sectional
source intervals are split at receiver span cuts. Two-point Gauss in each
active direction is exact for these constant-pressure/linear-section cases.
Partition unity and coordinate reproduction conserve resultant force and moment
without a posthoc redistribution. Source totals use independent area/centroid
and exact piecewise-linear zeroth/first-moment formulas, not the mapping quadrature.

A line exactly on a chord grid edge belongs to one half-open cell; the outer
right edge is included. This prevents double loading at X=0.05m. Scalar shape
weights use unsigned area; the known physical top normal is explicit, not
inferred from receiver indexing. Pressure traction is `-p_gauge * n_outward`.
The selected absolute101225Pa minus reference101325Pa gives−100Pa gauge and
upward FRD traction(0,0,−100)Pa. Already-gauge inputs require reference0;
wrong/nonunit top normals and unsupported units/frames are refused.

Source loads and reports remain in FRD. The structural solver uses the proper
rotation `R(x,y,z)=(y,x,-z)`, so positions, forces and moments all transform byR;
the moment origin transforms too. MirrorY is a separate improper reflection:
forces/normals transform byS=diag(1,−1,1), moments bydet(S)S. The source geometry
is explicitly reflected; there is no implicit force doubling or reflection
masquerading as a rigid rotation.

The method is a bounded affine subset of the documented
[common-refinement load integration](https://geubelle.aerospace.illinois.edu/files/2016/03/49_JCP_2006_NonMatchingCurved.pdf).
Exact source/manual hashes, selected tolerances and independent derivations are
retained in [the registration](../benchmarks/load-transfer/README.md).

## Structural fixture and reaction bookkeeping

Fully integrated C3D8 solids use10×4×2 cells for each right-wing case:
80elements/165nodes,55top receiver nodes and15clamped nodes. The mirrored wing
uses20×4×2cells and an exact central clamp. Every translation on the Y_FRD=0
section is fixed; solid rotational DOFs/free nodal couples are unsupported.
Mesh checks cover shared affine nodes, positive nominal Jacobians, connectivity,
all-and-only top/root membership and constrained rigid-motion rank6. The rank
check does not certify a general FE stiffness matrix. Fully integrated C3D8 can
be too stiff in bending, so acceptance assesses equilibrium, not deflection or
stress accuracy. No contact, composites, plasticity or deformation feedback.

The mathematical isotropic material has E200GPa, nu0.3 and density7850kg/m3,
with explicit chosen-input provenance and no named measured alloy/allowable.
Static analysis has no gravity or inertial load. The [pinned native CalculiX2.23
runtime](evidence/prompt32-calculix-runtime/runtime-receipt.json) is unchanged.

The [official manual](https://www.dhondt.de/ccx_2.23.pdf) defines printed `RF` as
external force: reaction plus applied CLOAD/DLOAD. Consistent mapping can put
loads on clamped top nodes. Do not drop those loads or call rawRF a support
reaction. This profile uses no DLOAD and recovers physical support at each root
node as `RFprinted - actual_decoded_CLOAD_FIXED`. Moments sum original position
cross force about declared origin(0,0,0)m. RawRF, applied root load and corrected
support totals are retained separately.

Independent input inspection reads actual serialized coordinates, connectivity,
groups, material, support/output requests and CLOAD values. Native real tokens
fit the documented20columns. The separate bounded DAT parser requires complete
global U/NALL and RF/FIXED tables at final time1; there is no borrowed beam
stress/coordinate/eigenmode acceptance. Parsed printed values have seven
significant digits and are not exact internal arithmetic.

## Predeclared cases and error gates

| Case | Source F_FRD (N) | Source M_FRD (N m) |
| --- | --- | --- |
| Four-cell constant pressure patch, X.05...15 / Y.13...87m | (0,0,−7.4) | (−3.7,.74,0) |
| Asymmetric section q(y) at(.05,y,−.02)m | (−2,0,−5) | (−3,.29,7/6) |
| Explicit mirrored full-wing section | (−4,0,−10) | (0,.58,0) |

The sectional force is `q(y)=(-(1+2y),0,-(2+6y)) N/m`, sampled at
Y0/.17/.58/1m, unlike the receiver grid. Patch cells split at X.092/Y.31m,
also unlike the receiver mesh. These known distributions precede actual CFD.

Mapping and serialization require both every normalized component and each
force/moment L2 residual≤1e−10. Corrected native supports require≤1e−4 against
the actual decoded structural loads and independently against source totals.
Force/moment scales are separate max(sourceL2,1N)/max(sourceMomentL2,1N m).
Clamp displacements≤1e−12m, complete finite fields, positive linear load work
and maximum displacement/semispan≤1e−3 are selected scope checks. No analytical
displacement/stress accuracy, asymptotic refinement or GCI is asserted.

Keep analytic→mapped, mapped→serialized and actual-load→native-reaction errors
separate. A good solver reaction cannot repair a bad mapping, nor can mapping
conservation establish structural/experimental accuracy.

## Public execution and inspection

Prepare/commit an execution plan before running any native case:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv-vsp/bin/python -B scripts/check_load_transfer.py plan \
  --directory benchmarks/load-transfer-execution-01
```

Use its exact SHA256 for `case --case pressure_right --directory <fresh-path>
--plan <plan-json> --plan-sha256 <sha>`. Review that pilot's native peak/time,
normal1 pressure, source fence and fresh process/group absence. Other registered
cases require `--pilot <pressure-case-directory>`; raw replay verifies the pilot.
Each run uses the existing one-heavy-worker lease, serial environment,512MiB
sampled native stop,120s native/140s parent deadline,8MiB workfile limit and512MiB
reserve. These are monitored guards, not OS hard caps. No native run at pressure2.

`inspect --directory <job-directory>` replays captured input and raw native DAT,
checks accepted receipt authority/artifacts/values, and recomputes all gates.
After the three cases are present, `study --directory <parent>` aggregates them
without solving again. Failures and original inputs remain untouched.

`plot_load_transfer.py --job <accepted-job> --directory <fresh-output>` lazily
uses the bundled Matplotlib/Agg runtime, with a separate normal1/512MiB plot
guard and one-heavy lease. Source patch resultants[N] or sectional samples[N/m]
and transferred nodal forces[N] are labelled separately; arrows use declared
relative scales and no fictitious deformation. Figures require actual visual
inspection after rendering. Plotting does not run a structural solver.

Native and figure acceptance remain UNRUN at this registration checkpoint.
