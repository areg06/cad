# Prompt30 preregistered simple-wing mesh feasibility

`plan.json` was committed before any native mesh generation. SHA256:
45f4cc9f84c4046f85a7310728bdcaa28b0dbe0c73951d4b75ffb29c7601e691.
`source/mesh-plan.json` is an identical input copy for worker capture.

The source is the selected saved wing79a0deba…e1d83f84 from geometry47cacf34…b5ebc,
canonical SHA979aa774…20d6f1. Native console capture preserves the original file
and extracts its actual closed wing only, with322faces/720edges and measured
landmarks. BREP coordinates are unitless CAD-FLU millimeters, explicitly rotated
180deg aboutZ and scaled.001 into CFD aft/right/up meters. Landmark coordinates
are already declared CFD meters. Root chord0.2m; full span1.1m.

Gmsh4.15.2 SDK/API/OCC7.8.1 arm64 compatibility, hashes, actual query probes and
license are retained in `runtime.json`; no generated mesh is claimed here.
The source/API review preserves exact official sources and their observed limits.

Initial scope is Euler/slip-wall tetrahedral feasibility, without a physicaly+
or viscous-layer claim. Near-surface scalar sizes are chord/8 then chord/16;
the Distance field is an approximate sampled point cloud, not exact wall distance.
Actual off-wall node distances must be measured independently after export.
The source review's separate y+ calculation is explicitly SYNTHETIC planning.

Stable physical groups are fluid1/wall11/farfield12, assigned after Boolean
classification; full wing needs no symmetry plane. Each mesh must retain all
fluid cells and correct nonempty wall/farfield boundary tags. Resource/quality/
volume/units/label criteria are fixed before seeing meshes. The original gate
also permits a precise limitation and supported external/import workflow.

Gmsh's2D BoundaryLayer field is not a3D layer proof. Its3D topological extrusion
API exists; the official rounded-wing example does not establish valid layers on
this sharp/faceted/tapered source. Tet refinement will not be relabelled as BL
adequacy. No3D CFD, physical validation, upload, purchase or manufacturing here.
