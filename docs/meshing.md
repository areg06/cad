# Captured-wing fluid meshing

Prompt 30 demonstrates one bounded **Euler/slip-wall** mesh from the saved release
wing. The successful mesh has 27,825 positive connected tetrahedra and 7,039 nodes.
It passes the original geometric quality, volume, region and resource checks.
No 3D flow solve, grid-convergence study, viscous boundary layer or physical
validation is established by this result.

## Source and model

The host adapter captures only the selected wing from the saved geometry
revision. It checks the actual FreeCAD shape is valid, closed, one solid/one
shell, and records bounding box, volume, area, shortest edge, face/edge counts
and measured leading/trailing-edge landmarks. It rejects invalid state, invalid
units and degenerate features. Native capture runs on FreeCAD's main thread
without saving the source document. The domain and external workers import no
FreeCAD modules.

The measured wing is 1.1 m span with 0.2/0.12 m root/tip chords. Its original ruled
surface has 322 faces and 720 edges. This exact sharp, faceted outer solid is the
simplified aerodynamic surface; mechanical internals are excluded. No automatic
healing, analytical-profile substitution or surface smoothing is applied.
The original capture's unsupported Compound.CenterOfMass access failed; the
installed API and Part tests verified CenterOfGravity. The first failure and
final native capture are retained in [source evidence](evidence/prompt30-source-capture.json).

BREP is unitless: the sidecar explicitly declares CAD-FLU millimeters. The
native mesher applies `(-x,-y,z)*0.001` into CFD aft/right/up meters once.
Lengths, area and volume are checked at their respective scales. Measured
landmarks are already declared CFD meters. The canonical source hash refers
to the whole project geometry, with a separate selected-component ID and BREP
hash; it does not confuse native export bytes with canonical geometry identity.

Gmsh subtracts the closed wing from a box with 5 root chords upstream/laterally/
vertically and 10 downstream. It checks one fluid volume, box-minus-wing volume,
transformed geometry/landmarks, an interior wing point outside the fluid and a
farfield point inside it. All six box planes and the wing faces are classified
after the Boolean. No symmetry plane is used for this full-wing domain.

Physical groups are `fluid=(3,1)`, `wall=(2,11)`, `farfield=(2,12)`. SU2 exports
the surface names `wall`/`farfield`; the numeric physical IDs and OCC entity
mapping remain in the native receipt. An independent reader checks every
exterior cell face belongs to exactly one declared marker, internal face
incidence, one connected fluid component, positive cell Jacobians and volume
closure. Every farfield triangle must lie on exactly one declared box plane.
Global bounding-box extrema alone are insufficient.

## Actual attempts and fixed criteria

The [original plan](../benchmarks/meshing/plan.json) was committed as 6c26960
before any mesh. Minimum tetrahedral mean ratio 0.01, boundary triangle
quality 0.005, 80,000 cells/30,000 nodes, 512 MiB sampled native stop threshold,
120 s timeout and normal macOS pressure remained unchanged.

| Actual attempt | Result | Evidence |
| --- | --- | --- |
| Baseline chord/8 | Numerical FAIL; 29,782 cells / 7,211 nodes | 34 cells below 0.01; minimum 0.000814451 near sharp tip trailing edges |
| Baseline chord/16 | FAIL before export; 119,709 cells / 24,436 nodes | Fixed 80,000-cell cap; independent fine quality/labels UNRUN |
| Separately registered chord/8 + Netgen | Numerical PASS; 27,825 cells / 7,039 nodes | Minimum 0.0314989; all 9 checks pass |

The [optimizer candidate](../benchmarks/meshing/netgen-candidate.json) was
committed as f4015fe before its single actual run. Only Mesh.OptimizeNetgen
changed 0→1; geometry, sizes, criteria and caps stayed fixed. It generated the
2D boundary first, then used one automatic Netgen pass on the live OCC volume.
Exact coordinate/oriented-triangle/physical-group signatures before and after
match, independent of node numbering. The surface remains 8,544 wall triangles
plus 728 farfield triangles; all six farfield planes are independently covered.
The [source review](../benchmarks/meshing/optimizer-source-review.json) explains
why the fully discrete Netgen path and ignored `niter` argument were excluded.

The successful native child took 3.373 s with 329,711,616 B lifetime peak RSS and
normal pressure throughout; sampled memory is a stop guard, not an OS hard cap.
One heavy worker runs at a time. All five execution-source hashes matched before
and after the job; native child, adapter and supervisor were absent immediately
after completion. Coarse and fine failures remain intact alongside the pass in
[saved cases and plots](../examples/meshing/README.md).

## Wall treatment and spacing

Actual wall treatment is inviscid slip. There is no selected Reynolds number,
viscosity, turbulence model, physical y+ target or prism-layer adequacy claim.
Near-wall sizes chord/8=0.025 m and chord/16=0.0125 m are geometric field targets.
The Distance field samples CAD faces with Sampling 20; it is an approximate
point cloud, not exact surface distance or a guarantee of actual edge lengths.

For each exported wall triangle, the independent diagnostic inspects adjacent
off-wall **nodes**, excludes all wall nodes, and measures positive projections
onto the cell-derived wall normal. Successful mesh coverage is 8,544 / 8,544 faces,
no missing/nonpositive candidates. Min/median/max first heights are
0.000609422/0.0165659/0.0318051 m. These are local face-plane diagnostics, not SU2's
nearest-neighbor choice, CAD wall distance, actual flow y+ or a centroid 2x rule.

The separate SYNTHETIC planning example uses y+=1, U=30 m/s, density 1.225 kg/m3,
dynamic viscosity 1.7894e-5 Pa·s and assumed Cf=0.005. With
`u_tau=U*sqrt(Cf/2)`, `y=y_plus*mu/(rho*u_tau)` gives 9.73823e-6 m. Those assumed
viscous inputs were never assigned to the actual Euler mesh. Gmsh's 2D
BoundaryLayer field is insufficient for 3D layers; the maintained 3D topological
extrusion API exists, but collision-free valid layers on this sharp 322-face
wing remain unverified. Tetrahedral refinement supplies no such evidence.

## Run and inspect

The isolated official arm64 Gmsh 4.15.2 SDK uses OCC 7.8.1, verified CLI/API and
strict signatures. [Runtime identity/license](../benchmarks/meshing/runtime.json)
and [exact-version source review](../benchmarks/meshing/source-research.json)
pin source/SDK/API/library hashes and GPLv2-or-later with its named-library
linking exception. Current manual flags rejected by the installed release were
recorded; the worker uses installed supported APIs/options. No global mesher,
second Qt stack or in-process FreeCAD solver is installed.

From the project root, in normal memory pressure:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_meshing.py generate \
  --directory tmp/my-coarse-mesh --divisions 8 \
  --optimization-profile netgen_once_occ
```

The output directory must be fresh. Baseline is also available for the original
8/16 cases; the registered Netgen candidate permits only chord/8. Raw logs,
monitor, inputs and receipts are retained even on failure. Completed execution
and numerical acceptance are separate states. The generation CLI wraps the same
capture/JobManager/worker path exercised by the retained actual run; its inspect
mode is separately exercised against both actual exported meshes.

External first-order native SU2 ASCII meshes can be inspected without loading
any CAD/mesher/solver engine:

```sh
.venv/bin/python scripts/check_meshing.py inspect \
  --mesh path/to/fluid.su2 --metadata path/to/import-metadata.json \
  --divisions 8 --evidence tmp/import-inspection.json
```

The declaration must contain exactly schema_version=1, mesh_sha256,
source_geometry (full GeometryStamp), component_id, source_brep_sha256,
frame=`cfd_aft_right_up`, length_unit=`m`, regions=`["wall","farfield"]`,
wall_treatment=`inviscid_slip`. The source-derived policy preserves original
quality thresholds/caps. It represents acceptance requirements, not evidence
that an external generator used Gmsh settings. Metadata examples and separate
read-only reports accompany the saved cases.

This route checks caller-declared, hash-bound source association, not external
generator authenticity or per-triangle BREP conformity. Bounds/volume checks
cannot prove exact source-surface conformity. Live CAD and BREP projection are
not observed. Positive first-order prisms can be parsed/diagnosed, but no prism
shape floor or viscous-layer policy is registered; their presence prevents
approval. No global cell-intersection search, arbitrary-aircraft robustness,
flow convergence, grid independence or flight/physical validation is claimed.

Prompt31 subsequently verified that native SU2 CPrism ordering differs from the
legacy standard-wedge reference used in synthetic prism tests. The reader now
requires the explicit `su2_native` profile for that source convention, applying a
fixed reference-coordinate permutation without changing raw mesh bytes, point
positions or cell node sets. The default remains `standard_wedge`; no adaptive
inversion repair occurs. This does not broaden prompt30's tetrahedral-only
external-import approval. See the separately pinned
[source-format erratum](../benchmarks/cfd-wing/mesh-ordering-erratum.json).
