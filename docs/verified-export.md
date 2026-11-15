# Verified digital export

Select one managed solid and choose **AeroWorkbench → Export selected part…**.
Choose the format, file name and applicable settings. Export displays measured
file size/time and the source geometry revision. A saved project writes only to
its sibling `exports` folder. An unsaved project writes to its own runtime export
folder, shown in the dialog. Names cannot escape this folder; symlink targets
and a symlink export root refuse. Existing files require an explicit Replace
choice. The command checks the confirmed file fingerprint again before publishing.

The dialog binds the named part and source revision when opened. Incidental
selection changes do not retarget it; document/object changes or a stale geometry
revision reject the export. Reopen the dialog to choose a different part.

| Format | Settings and units | Verification before publication |
| --- | --- | --- |
| STEP | Precise copied BREP; file units mm or inch; observed native AP214 schema is recorded | Context length-unit references checked, then imported into a fresh hidden temporary native document; valid closed solids, dimensions and volume compared |
| STL | Binary or ASCII; model coordinates always mm, with no universal file unit declaration | Separate standard-library parser checks triangle geometry, winding, connectivity and bounds |
| 3MF | Real ZIP/OPC package from the maintained host Mesh library, explicit millimeter units | Separate ZIP/XML parser checks package relationships, unit, mesh/build references and the same mesh geometry checks |

The installed runtime is FreeCAD 27.1.0dev build20261110 commit
e140bd89c38a1822d5584348355489cb5515e33a, Python 3.13.18 / Qt 6.11.3. An actual
100 mm-box probe produced a 1112-byte real 3MF with model XML, root relationship and
content types. No extra library or second Qt runtime was installed. A filename
extension is never substituted for missing format support.

## Accuracy, settings and limits

Mesh defaults are 0.1 mm absolute linear deflection and 10° angular deflection;
allowed values are 0.01–5 mm and 1–60°. Meshes derive from a copy with independent
geometry and no copied triangulation. The aerodynamic/native master, project
metadata and Undo/Redo history are not changed by export. Mesh settings cannot
silently affect precise STEP; nondefault settings for an inapplicable format
refuse. STEP changes only its scoped in-memory output unit and restores it; no
user preference is written. The native schema is observed rather than guessed.

STEP dimension tolerance is 0.0001 mm; volume tolerance is 1e-7 relative or 0.001 mm³
absolute. Reimport uses a fresh hidden temporary document and restores the active
source document. The file's actual context unit is verified independently of
its successful native reimport: an inch file must still reopen at 100 mm for the
known 100 mm fixture.

The independent mesh checks require finite coordinates, nonzero triangle area,
no duplicate triangles, no open/non-manifold edges, opposite traversal of each
shared edge, the intended number of connected closed components and positive
signed volume for every component. Equal coordinates are welded exactly; there
is no proximity merge that silently removes a small feature. Degeneracy threshold
is twice-area ≤ 1e-12 mm². Bounds compare with native extrema within
max(0.001 mm, 2 × linear deflection); mesh/native volume difference is measured and
reported, not assumed zero or treated as an exact discretization bound.

This is a bounded validator for the application's own export subset, not a
general 3MF assembly/material importer or full conformance certificate. It accepts
one 3MF mesh object with one identity build item and explicit mm. Separate enclosed
cavity shells need containment classification and currently refuse mesh export.
Self-intersections are not checked. Digital topology/scale does not establish
printer fit, minimum printable features, material strength or flight approval.

Limits are 16 MiB per output and 100000 mesh facets; 3MF package XML is bounded to
32 MiB expanded and 16 entries. The host checks output size after the native writer
returns, so this is not an OS disk/memory cap. Existing one-heavy-job admission
applies; native kernel execution cannot be preempted.

## Publication and metadata

Native writers write a uniquely owned temporary file with the correct extension
inside the destination folder. Validation completes before any final file appears.
An immutable JSON receipt under `.awb-export-records` is saved first, recording
project/revision/object UUIDs, effective settings, file units, bytes/SHA256,
verification results and runtime versions. The result includes this receipt path.
New final files publish with an exclusive atomic link; confirmed replacements use
atomic rename. A failed validation or pre-publication failure preserves the prior
destination. Temporary files and only that attempt's unpublished receipt are removed.

The final data-file publication is atomic. It is not a cross-file transaction or
a claim of power-loss durability: a crash between receipt creation and publication
can leave an unused receipt. Historical receipts remain after overwrite; compare
their hash with the current file before treating them as its provenance. The
supported GUI/command path serializes publication. The fingerprint check is not an
OS compare-and-swap guarantee against arbitrary same-user external writers.

The MCP `export_part` tool adds optional typed settings and format 3mf, retaining
eight tools. It chooses a fresh file name and exposes no caller-controlled path
or overwrite authority. Manual overwrite confirmation stays in the application.
Model lengths remain explicitly mm even when STEP file storage is inches.

## Reproduction and primary APIs

```sh
.venv/bin/python scripts/check_exports.py \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt19/new-export-run --evidence tmp/prompt19/export.json
.venv-mcp/bin/python scripts/check_mcp.py \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt19/new-sdk-run --evidence tmp/prompt19/sdk.json
```

The native harness uses a 100×20×10mm box and baseline wing, verifies actual files,
fresh reimports, source snapshot preservation and confirmed/unconfirmed overwrites.
An injected publication failure is explicitly a simulation, not a disk-full test.
The runner independently reparses final file bytes outside FreeCAD. The SDK run
exercises actual stdio/private socket calls with STEP inch, ASCII STL and 3MF
settings. Pure tests cover malformed meshes, orientation, components and bounded
input. Terra's visible control checks are recorded separately in progress/evidence.

APIs were checked in the installed bindings/docstrings and matching primary source:

- [TopoShape copy/exportStep](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/TopoShapePyImp.cpp),
  [precise STEP writer](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/TopoShape.cpp).
- [Part exportUnits/setStaticValue](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/AppPartPy.cpp),
  [hidden temporary document API](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/App/ApplicationPy.cpp).
- [Mesh write format mapping](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Mesh/App/MeshPyImp.cpp),
  [maintained native 3MF writer](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Mesh/App/Core/IO/Writer3MF.cpp).
- [MeshPart meshing API](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/MeshPart/App/AppMeshPartPy.cpp).
