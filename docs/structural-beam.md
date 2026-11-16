# Homogeneous cantilever verification (prompt 32)

Status: **PASS — corrected native benchmark and recorded acceptance checks**.
The actual beam agrees with the independent analytical reference and balances
applied/support force and moment. The original coarse sampling defect and first
parser failure remain retained. Physical validation and strength allowables are
not established.

## Selected case and assumptions

The [selected protocol](../benchmarks/structural-beam/proposal.json) was reviewed
before any structural solver data. It defines a new mathematical verification
case, rather than an official supplied regression. The straight rectangular
solid spans X=0..1 m, Y=−.01...01 m, Z=−.01...01 m in a right-handed structural
frame: X length, Y width, Z up. The source geometry, component and revision are
captured independently of the CAD host. This initial pipeline supports the
known affine rectangular solid; arbitrary imported CAD meshing is unsupported.

The verification material has E=200 GPa, ν=.3 and density7850 kg/m³, with explicit
SI units and a source describing these chosen mathematical inputs. Density is
retained for provenance; the static case has no gravity or inertia. There is no
named alloy, printed-part property, strength allowable or physical qualification.
The model is homogeneous isotropic linear elasticity with small deformation.

All translations of every X=0 face node are fixed. Solid nodes have no imposed
rotational DOFs. A uniform downward transverse traction on the X=1 face has
resultant Fz=−1 N and applied moment My=+1 N·m about the clamp centroid. It is
represented by consistent quadratic nodal forces: each face's four corners have
weight−1/12 and four midsides+1/3. Opposite signed corner forces are expected
from the shape-function integral. Contributions at shared nodes are assembled;
equal nodal forces would define a different traction. Force and first-moment
checks verify the actual serialized loads before native execution.

Euler-Bernoulli theory gives Iy=b·h³/12=1.3333333333333335e−8 m⁴ and tip
U3=Fz·L³/(3·E·Iy)=−.000125 m (−.125 mm). Expected support force is+1 N in Z and
support moment is−1 N·m in Y. Slenderness L/h=50 and predicted tip slope magnitude
.0001875 rad support the small-deflection reference. The idealization omits
shear deformation and local three-dimensional clamp/load effects. It provides
verification of this case, not measured structural accuracy.

## Discretization and native formats

The documented C3D20R quadratic brick uses20 nodes and8 integration points.
The original10×1×1 grid is excluded from supported positive analysis after a
demonstrated sampling-null mode. The mandatory
[family correction](../benchmarks/structural-beam/mesh-family-erratum.json)
defines20×2×2,30×3×3 and40×4×4 meshes:80/270/640 elements and621/1720/3665 nodes.
Physics, element formulation and numerical tolerances remain unchanged. The
mesher verifies complete affine coverage,
corner/midside sharing, positive nominal Jacobians, and all-and-only FIXED/TIP
node membership. Boundary faces have21/40/65 nodes. A rigid-body constraint rank6
is required before normal execution; this does not certify FE stiffness rank.
Normal admission also requires exact membership in the corrected family and at
least two cells in each direction. This excludes the observed mechanism, rather
than claiming a general stiffness-rank certificate.

Input verification independently reads the serialized coordinates, connectivity,
groups, material/section, loads, supports and output requests. Native ELEMENT
lines have at most16 entries: element ID+15 node IDs, then5 continuation IDs.
NSET lines also allow at most16 entries. Source code reads real tokens through
F20.0 fields, so the writer bounds tokens to20 characters and records the actual
decoded rounding. No generic17-digit spelling is assumed safe. Registered
geometry/load tolerances remain unchanged.

The requested DAT fields are nodal U, FIXED RF, and element S plus COORD. All
three displacement, three reaction and six stress components are parsed, with
complete node/element/IP coverage. COORD reports original integration-point
coordinates. Their agreement with the input geometry is checked before stress
mapping. Gauss IDs are lexicographic; their ordering differs from corner IDs3/4
and7/8. Native DAT scientific fields contain seven significant digits. RF includes
applied loads and reactions generally; this model applies no load at FIXED, so
its RF is the support reaction. Global moment is independently summed as r×RF.

## Prospective numerical criteria

Every level requires complete finite outputs, zero clamp translations within
1e−12 m, displacement in the load direction and force/moment equilibrium. Each
normalized residual component and L2 norm must be≤1e−4, using1 N and1 N·m
scales. The fine tip displacement must be within1% of Euler-Bernoulli, and the
medium/fine tip change must be≤.5%. Coarse/medium analytical errors are retained
as diagnostics; no monotonic approach to an idealization is invented. Three
levels do not establish an asymptotic order, GCI or universal mesh independence.

The fine native Sxx region uses X=.4...6 m and |Z|≥.005 m, away from the ends.
Its relative RMS difference from the analytical field at the actual original
Gauss coordinates must be≤5%. Two fixed physical probes at(.5,0,±.005) m use
trilinear interpolation between bracketing native Gauss samples; no extrapolation
or exact-native-sample claim. Their reference Sxx values are±187500 Pa, with a
5% fine-screen limit each. Original source coordinates define interpolation;
rounded output coordinates are checked rather than fitted.

Global integration-point stress peaks remain local mesh diagnostics. Clamp and
load edges can be singular or highly local. Their maxima are not converged
physical stresses or allowable strength values. Interior stress verification is
kept separate from these peaks.

## Execution and failure tests

CalculiX2.23 is bundled as a native arm64 executable with the signed FreeCAD
distribution. The [runtime admission](evidence/prompt32-calculix-runtime/admission.json)
pins its receipt, seven images and dependency aliases. Source-backed `-v` is a
metadata probe that exits201; it is not a structural solve or failure thereof.
Physical `ccx -i beam` reads beam.inp and normally exits0. The provider build
stamp differs from the upstream source stamp; no verbatim source-build
attestation or undocumented build flags are inferred.

The isolated worker runs outside the CAD UI under JobManager ownership. Serial
thread settings are passed directly in its environment. Normal limits are
512 MiB sampled native memory,120 s native/140 s parent,16 MiB workfiles and
normal Darwin pressure1. These are monitored stops, not OS hard caps. A coarse
pilot and resource review precede larger levels. Capacity observations are
limited to the specific results below.

Normal preflight refuses missing material/units/source or an incomplete clamp.
The separately registered [negative plan](../benchmarks/structural-beam-negative/proposal.json)
deliberately removes the clamp or material definitions from the verified coarse
deck. A separate diagnostic adapter has30 s native/50 s parent budgets and can
never publish an accepted result, including native exit0. Actual failures,
timeouts and publication refusal will be distinguished. Synthetic fixtures are
labelled separately. Both corrected native negative fixtures reached failed jobs
without accepted results: the underconstrained solve returned0 and was refused
publication; missing material triggered detected native error output and a stop.

## Actual corrected results and failure history

| Elements | Tip area-average U3(mm) | EB relative error | Native time(s) |
| --- | ---: | ---: | ---: |
|80 |−.12463835 |.28932% |.0440 |
|270 |−.12477950 |.17640% |.1303 |
|640 |−.12481937 |.14450% |.3223 |

The medium/fine change is.03194%, below.5%. Fine normalized force/moment L2
residuals are9.8e−6/2.0e−8, below1e−4. Fine native-region Sxx relative RMS
error is1.2271e−5, below.05, and both fixed-probe checks pass. All three corrected
models have finite complete fields; max|Uy| is about1.3e−8 m and Uz is in the
expected downward range. The largest native peak is96,239,616 B, pressure1,
with actual owned process/group absence and unchanged execution-source hashes.
These are observations for this serial bounded case, not an inferred larger
mesh, aggregate application-memory or physical-strength capability.

The first native solve exited0 but its worker rejected the DAT STEP/INCREMENT
prologue before acceptance. Its exact output is now a parser regression fixture;
the original failed job was not promoted. A later original-family study passed
its limited scalar checks but exposed the coarse zero-energy displacement field.
The [source/algebraic audit](evidence/prompt32-coarse-sampling-nullmode/audit.json)
shows a non-rigid field with zero strain at the sampled points, zero tip-traction
work and zero motion at the clamp. It matches the large observed nodal
oscillations to about1.5e−8 m. Agreement in mean deflection and sampled stress
does not qualify that field. The source finding does not measure a stiffness
condition number or prove how the solver selected mode amplitudes.

Original inputs, outputs, source copies, accepted limited checks and the failed
family qualification remain unchanged. Legacy v1 is available read-only with
acceptance UNAVAILABLE, the original coarse explicitly UNSAFE. Contract2 binds
the correction before the new solves and prevents that mesh entering normal
analysis. No tolerance or material/load adjustment was used to hide the defect.

Primary references: [CalculiX2.23 manual](https://www.dhondt.de/ccx_2.23.pdf),
[official source](https://www.dhondt.de/ccx_2.23.src.tar.bz2),
[MIT beam formulas](https://ocw.mit.edu/courses/1-050-solid-mechanics-fall-2004/fd4eff39aec922b8c07660006f40686e_pset04_11.pdf).
Exact hashes, API source facts, original-coordinate/shape proofs and analytical
source receipts are in the [benchmark bundle](../benchmarks/structural-beam/README.md).

## Acceptance evidence and retained artifacts

The [acceptance record](evidence/prompt32-acceptance.json) distinguishes native
CalculiX evidence from portable/SYNTHETIC tests and manual plot review. All346
portable tests pass in each of the development, embedded-host and isolated-worker
interpreters. Final static checks pass for219 Python files and36 native macros.
A final formatter removes parentheses around an unchanged hash literal; AST
equality and18 focused checks pass afterward. Frozen executed sources and plans
retain their original bytes.

The [archive](../examples/structural-beam/README.md) retains all12 native attempts,
including failures and ineligible original-family data, plus exact source copies,
registration/runtime proofs and three reviewed figures. Its inventory hashes
every retained file except itself. No solver runs during plotting or packaging.
Source project/preferences are unchanged and the vendor strict deep signature
passes. No native structural UI or physical test is claimed by this host-free
benchmark. Next eligible prompt:33, modal and thermal benchmark cases.
