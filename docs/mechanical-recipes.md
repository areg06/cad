# Mechanical recipes and hollow fuselage sections

Prompt 12 adds a fixed recipe catalog, independent typed CreateRecipe/EditRecipe
actions, and native Sketcher/Part feature graphs. It shares ApplyEdits, units,
revision IDs, main-thread serialization, transactions, Undo/Redo, inspection,
linked persistence and recovery with wings. It does not implement a second
Sketcher or Part Design interface.

## Supported catalog and axes

All dimensions are millimetres in the declared project CAD FLU axes. Recipes are
anchored at the project origin; arbitrary part placement/assemblies are later
work. Plate X/Y/Z mean length/width/thickness. Sleeve revolves around CAD +Z.
Fuselage station X lies along CAD +X; circles lie in its YZ plane.

| Recipe | Native editable feature chain |
| --- | --- |
| Plate | dimension/parameter record → constrained rectangle sketch → solid Part::Extrusion; constrained four-circle sketch → hole extrusion; Part::Cut → four-corner Part::Fillet → managed result |
| Sleeve | constrained offset rectangular sketch in XZ → solid 360° Part::Revolution → managed result |
| Fuselage | explicit outer circular station sketches → solid ruled Part::Loft; inner circles with radius minus radial wall → second solid ruled loft; Part::Cut → managed result |

Each graph has native object links and dimension expressions. A plate length
change moves its right-hand holes through the existing constraints, rather than
deleting/recreating features or storing arbitrary face indices. The four outer
vertical corner edges are resolved from current measured geometry on each typed
edit, then passed to the supported native fillet. Ambiguous/missing corners
refuse. This is not general topological naming for arbitrary cuts or fillets.

The managed result stores a RecipeComponent and stable UUID. Its lightweight
RecipeProxy copies the native terminal feature's checked solid; it does not
replace native operation results with an opaque synthetic solid. The view
provider displays that result and hides construction features, including when
opening console-produced files. A real GUI renderer test caught and fixed the
initial missing view provider; the earlier manual blank-viewport observation is
retained as superseded evidence, not erased.

## Input and geometry boundaries

Plate lengths are finite 0.1–10000 mm; radius is positive and <= one quarter of
the smaller side. Hole inset must clear the corner radius plus hole radius;
four holes must fit without overlap. Only this rectangular four-hole pattern and
four vertical corner fillets are supported, not arbitrary edge blends.

Sleeve lengths/radii are finite 0.1–1000 mm; outer-minus-inner radius is >=0.1 mm.
The profile remains off the revolution axis and yields a hollow sleeve.

Fuselages use 2–8 circular stations with increasing X (>=1 mm spacing) and radial
slope magnitude <=0.5. Radii are 1–1000 mm; radial wall 0.1–100 mm and <= one
quarter of the smallest radius. The station count stays fixed for an existing
graph; create a new part to change it. Elliptical/spline profiles, smooth fairing,
nonuniform wall and arbitrary offsets are not implemented. Two concentric ruled
solids avoid a fragile shelling operation. A failed/missing inner cut is an error;
there is no solid-block fallback.

For a straight tapered segment with radial slope m and radial offset t, normal
wall is t/sqrt(1+m²). Do not call t a constant normal thickness. Native section
intersections, distance-to-inner-solid tests and inside/outside checks validate
the supported fixtures. Their measured tolerances do not establish printable
minimum walls, strength or airworthiness.

Validation checks component/proxy identity, dimension values, native graph types
and links, hole circles/stations, final solid bounds and net volume. The final
native result must match the managed shape. Geometry bounds use
`optimalBoundingBox(False, False)`: GUI display triangulation under-reported a
160 mm curved section as about 159.88 × 159.77 mm using ordinary BoundBox. The
geometry-based result is 160 mm within the 1e-5 mm dimensional test tolerance.
Shared inspection/persistence now use the same geometry-based method, so a
display mesh cannot change reported dimensions or saved-pair verification.

Typed edits group all parameter/dependency changes in one transaction. Native
delete removes the owned graph only when there are no external dependents;
one Undo restores it. The failure injection deliberately removed the inner-cut
tool during recompute. Recompute rejected, and abort restored the exact project,
parameter document and BREP hashes plus Undo/Redo counts. FreeCAD regenerated
internal `.Map.txt` topology metadata while recovering; those bytes differ and
no byte-identical topology-map rollback is claimed. The restored graph and wall
geometry were revalidated. Arbitrary external face attachments are outside this
recipe reference contract.

## Editing, files and schema

Workbench commands create a default plate, fuselage or sleeve. Select a final
part and use **Edit selected recipe…** for a bounded dimension dialog. Fuselage
stations are one `X, radius` pair per line. Apply checks document/selection,
expected revision, strict units/ranges and geometry, with explicit redo discard
when needed. Ordinary managed source properties are read-only. Existing native
Sketcher and Part tools remain available; unsupported manual feature rewiring
can leave data inconsistent and is not silently adopted into the recipe.

Project schema **2** adds the explicit `kind: recipe` component variant and
recipe_type/parameters. Existing schema-1 wing projects still read and preserve
their version; adding a recipe upgrades their project snapshot transactionally.
New projects use schema 2. Future schemas and recipe data inside schema 1 refuse.
No existing delivered wing was rewritten. Manifest/recovery wrapper schemas
remain 1 and contain the independently versioned Project. Older readers reject
the new project schema instead of misreading it as a wing.

Use AeroWorkbench Save/Open for linked native/manifest checks. Sketch constraints,
expressions, native features, stable IDs and RecipeProxy survive fresh-process
reopening. Native measurements compare with the domain snapshot; unsupported
parameter/shape divergence refuses. GUI native API tests additionally reopen the
delivered files, edit, save a new pair, Undo and render both restored states.
Manual controls remain separately reported and must not be inferred from API
calls.

## Observed digital checks

- Plate 120×80×6 mm, four diameter-6 holes, 15 mm inset, corner radius 4:
  `(120*80 - 4*pi*3² - (4-pi)*4²)*6 = 56839.0088815692 mm³`, matching OCC to
  1e-5 mm³ absolute / 1e-10 relative test tolerance. Length 140 gives
  66439.0088815692 mm³ and drives right-hole X 105→125 mm while preserving native
  feature names, constraints and component UUID.
- Fuselage stations (0,60),(200,80),(400,60) mm, radial wall 2: measured exterior
  400×160×160 and interior 400×156×156 mm. At X=100 and 300, section radii 70/68
  mm and measured normal wall 1.99007438042 mm match independent expectations
  within 1e-6 mm. Centreline is outside material; a midpoint in the wall is inside.
  Wall edit to 3 mm gives 70/67 mm sections and normal wall 2.98511157063 mm.
- Sleeve radii 20/15 mm, length 60: measured volume 32986.7228626928 mm³ matches
  pi*(20²-15²)*60. Fresh reopen and length edit to 75 mm work.
- All fixtures produce one valid closed solid, retain their feature graph after
  reopening, and pass typed edit/Undo/Redo/Save As. The original saved examples
  are unchanged by the reopen tests.

See [delivered fixtures](../examples/recipes/README.md),
[native process evidence](evidence/prompt12-processes.json),
[creation measurements](evidence/prompt12-create.json),
[fresh reopen/edits/failure injection](evidence/prompt12-reopen.json),
[GUI API rendering and edits](evidence/prompt12-gui-api-views.json) and
[shared command regressions](evidence/prompt12-shared-regressions.json).
These are software/geometry checks, not physical manufacturing measurements.

Reproduce console checks in a new work directory:

```sh
.venv/bin/python scripts/check_recipes.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd" \
  --work-dir tmp/recipe-new-run --evidence-dir docs/evidence
```

The separate recipe_views.FCMacro runs only in the GUI host with
AWB_SOURCE_ROOT, AWB_WORK_DIR (new output folder) and AWB_EVIDENCE_FILE. It saves
native viewport images and closes generated documents/window through normal
host cleanup. It is a GUI-API test, not Computer Use. Keep manual profile checks
with Terra and restore original preferences after the session.

## Verified APIs

Adopted FreeCAD 27.1.0dev/Python3.13.18/Qt6.11.3; primary sources checked at
weekly-2026.11.11 and against actual native operations:

- [FeatureExtrusion.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/FeatureExtrusion.cpp):
  Base, Dir, LengthFwd and Solid.
- [FeatureRevolution.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/FeatureRevolution.cpp):
  Source, Axis, Base, Angle and Solid.
- [PartFeatures.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/PartFeatures.cpp):
  Part::Loft Sections/Solid/Ruled and native error returns.
- [FeatureFillet.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/FeatureFillet.cpp):
  base feature and edge/radius list, with failed blends reported.
- [TopoShapePyImp.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/Part/App/TopoShapePyImp.cpp):
  geometry-based optimalBoundingBox, section/slice and distance APIs; runtime
  docstrings verify the positional booleans for excluding display triangulation.
- Installed Part/BasicShapes/{Shapes,ViewProviderShapes}.py demonstrate the
  FeaturePython/view-provider pairing. Installed Sketcher operations verify
  native geometric/dimensional constraints and expression-driven dimensions.
  Native Conic.Center emitted a deprecation warning; implementation uses the
  installed version's Location property instead.
