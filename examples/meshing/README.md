# Actual wing meshing feasibility

These are local, preserved Gmsh 4.15.2/OCC 7.8.1 runs on the same captured full-wing
BREP. The coordinate convention is metres, x aft/y right/z up. The selected model
is inviscid Euler with slip walls. No flow solver was run, and physical validation
is not established. Isotropic tetrahedral refinement does not demonstrate a
viscous boundary layer, achieved y+ or grid-converged aerodynamic accuracy.

| Actual case | Native tets | Nodes | Independent minimum tet mean ratio | Outcome |
| --- | ---: | ---: | ---: | --- |
| [Original coarse](coarse-01/run.json), chord/8 | 29,782 | 7,211 | 0.0008144509423991096 | Execution completed; quality FAIL against 0.01, with 34 deficient cells |
| [Original fine](fine-01/failure-summary.json), chord/16 | 119,709 | 24,436 | UNRUN | Native 80,000-cell cap exceeded; no SU2 export or accepted result |
| [Registered Netgen candidate](netgen-01/outcome-summary.json), chord/8 | 27,825 | 7,039 | 0.03149892321372288 | All 9 geometric screens PASS under unchanged thresholds/caps |

The original plan SHA256 is
`45f4cc9f84c4046f85a7310728bdcaa28b0dbe0c73951d4b75ffb29c7601e691`.
The separate pre-experiment candidate registration is
`04582e30f40c697e971e8dc44ea63ed1833a117cb3a90162c92985c3c99a7588`.
It changes only automatic Netgen optimization on the live OCC volume. Before/after
exact coordinate, oriented-triangle and physical-identity boundary signatures
match. Original failures were retained, and neither acceptance thresholds nor
geometry, size, physics or resource caps were loosened.

Both exported meshes have 8,544 wall triangles and 728 far-field triangles with
complete exterior coverage. The candidate covers 8,544/8,544 wall-adjacent
off-wall NODE diagnostics, with zero missing/nonpositive candidates. Its minimum,
median and maximum positive normal projections are approximately
0.0006094224/0.01656589/0.03180508 m. These geometric measurements are neither
prescribed layered heights nor achieved flow y+.

Each case retains its original capture, job specification, immutable input bytes,
working files, logs, accepted artifacts/result where present, and run/assessment
summaries. Duplicate work/artifact copies intentionally preserve the original
worker layout. Only three inactive `owner.lock` files were excluded. Saved PIDs
are historical provenance. The fine case deliberately has no `fluid.su2`.
[The copy manifest](provenance/copy-manifest.json) records original paths and
byte-for-byte copy hashes; no recorded input/output JSON was rewritten.

The five `.py.txt` files under [candidate source provenance](provenance/source-netgen/)
are the exact executed candidate sources, with their original freeze manifest.
The original baseline adapter/worker/native source bytes were not separately
archived and had different hashes. Their matching before/after source hash maps
remain in the baseline `run.json` records, along with the exact original baseline
runner. Candidate source copies therefore describe candidate execution only.
Both [historical runners](provenance/execution-provenance.json) and frozen sources
use `.py.txt` to preserve exact historical bytes outside active Python formatting
or import checks. The current implementation's baseline-spec compatibility does
not supply the missing original baseline source files.

[Read-only importer reports](import/) retain historical 01/02 reports, final 03
reports and the original supplied metadata. Final 03 importer source SHA256 is
`c84381aef8a9a792d47e5acb62c8840dd57cdd14be071f6fa4e88db6b7c9f8a3`;
the candidate passes and the original coarse mesh retains its quality failure.
Metadata records a caller-declared, hash-bound association with the captured
source; it is not a new live CAD observation or per-triangle BREP projection.
Recorded absolute paths remain historical and have not been silently relocated.

[Boundary views](plots/mesh-boundaries.png) show the actual candidate wall and
far-field triangulation. [Screening plots](plots/mesh-screening.png) independently
reparse both exported SU2 meshes and compare quality and first-offwall-node
distributions; the capped fine attempt is explicitly UNEXPORTED.
[Plot provenance](plots/plot-provenance.json) records actual inputs, code hashes
and Python/Matplotlib/NumPy versions. Plotting uses the portable reader and Agg;
it invokes no native mesh or CFD engines.

From the repository root, reproduce the figures with a compatible Matplotlib
environment. The observed embedded runtime command is:

```sh
PYTHONDONTWRITEBYTECODE=1 \
  /Users/aregkhachatryan/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/python \
  scripts/plot_meshing.py --examples examples/meshing
```

[The artifact inventory](artifact-inventory.json) lists SHA256/size for every saved
file below this directory except the inventory itself. Raw case and historical
source/runner copies are read-only. Regenerated plots change their own inventory
entries and require an explicit new inventory capture.
