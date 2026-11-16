# Homogeneous cantilever verification (prompt 32)

Status: **PENDING; no native beam solution yet**. The installed CalculiX identity,
mathematical reference, mesh/input verification and synthetic parser checks exist.
The real completion gate requires an actual beam solution to agree with the
analytical benchmark and satisfy applied/support force and moment equilibrium.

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
The three meshes have10×1×1,20×2×2 and40×4×4 elements:10/80/640 elements and
128/621/3665 shared nodes. The mesher verifies complete affine coverage,
corner/midside sharing, positive nominal Jacobians, and all-and-only FIXED/TIP
node membership. Boundary faces have8/21/65 nodes. A rigid-body constraint rank6
is required before normal execution; this does not certify FE stiffness rank.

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
pilot and resource review precede larger levels. Actual capacity is still
unmeasured at this preparation checkpoint.

Normal preflight refuses missing material/units/source or an incomplete clamp.
The separately registered [negative plan](../benchmarks/structural-beam-negative/proposal.json)
deliberately removes the clamp or material definitions from the verified coarse
deck. A separate diagnostic adapter has30 s native/50 s parent budgets and can
never publish an accepted result, including native exit0. Actual failures,
timeouts and publication refusal will be distinguished. Synthetic fixtures are
labelled separately. Native positive and negative cases are currently **UNRUN**.

Primary references: [CalculiX2.23 manual](https://www.dhondt.de/ccx_2.23.pdf),
[official source](https://www.dhondt.de/ccx_2.23.src.tar.bz2),
[MIT beam formulas](https://ocw.mit.edu/courses/1-050-solid-mechanics-fall-2004/fd4eff39aec922b8c07660006f40686e_pset04_11.pdf).
Exact hashes, API source facts, original-coordinate/shape proofs and analytical
source receipts are in the [benchmark bundle](../benchmarks/structural-beam/README.md).
