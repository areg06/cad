# Static engine display prototype

Prompt37 status: **PASS — native and actual UI checks complete**. Engine family was
**UNRESOLVED at prompt37 acceptance**. The user subsequently selected gas turbine
for prompt38's requirements branch; the saved display stays generic. The sample
is deliberately illustrative, with no operating RPM,
temperature/pressure ratings, material allowables or fatigue life. Separate
display vanes and a printable casing establish no operational hardware.

## Editable model

The default model has four shared definitions and11physical instances: a hollow
casing, a solid shaft, a hollow hub and8rectangular vanes. Casing/hub reuse the
existing sleeve sketch/revolution recipe, with an explicit proper profile rotation
for an X-axis revolution. The legacy Z-axis sleeve remains supported. Shaft and
vanes reuse existing assembly cylinder/box primitives; App::Link instances reuse
one vane prototype. There is no second geometry engine.

Chosen dimensions, in millimetres: casing length40/outer radius32/inner radius30;
shaft length70/radius3; hub length4/outer radius8/bore radius3.5; each vane axial4,
radial17,tangential3,starting radius9. The rotor starts at X18. These constants
are illustrative inputs. All local shapes use numeric FRD coordinates; the
existing link placement maps them to CAD FLU exactly once.

Choose **AeroWorkbench → Static engine display prototype…**. Named controls edit
dimensions, vane count3..16 and rotor axial placement. Apply uses one native
transaction and expected revision. Definition and indexed vane UUIDs survive
count changes. **Edit placements and mass…** opens the common assembly editor
for individual rigid poses and sourced mass inputs. Independent geometry/pose
edits are preserved and prevent automatic preset regeneration until a matching
pattern is restored or a new display is created. Refresh after common edits.

All masses initially remain missing. The common editor reports completeness;
it does not treat missing values as zero total mass. Explicit mass or density
assumes a uniform distribution within the supported solid, with source text.
The acceptance fixture's chosen1000kg/m³ is mathematical verification input,
not a measured material or an allowable.

## Geometry and inspection

Dimension guards require positive sleeve walls, shaft/bore and hub/vane gaps,
tip clearance, nonoverlapping angular sectors and axial clearance from the casing
ends. Native checks verify closed solids, independent volume/CG/inertia, rigid
placements and the exact recipe dependency graph. Invalid/Error states on any
owned recipe dependency refuse even if the host retains a last-valid cached shape.

Create/update additionally checks seven canonical representative native pairs:
casing–shaft/hub/vane, hub–shaft/vane, shaft–vane and adjacent vanes. Six radial
distances have independent analytic answers; all must remain separated with
zero intersection within the registered tolerances. This relies on the checked
canonical pattern and is not an arbitrary-assembly collision certificate. The
common component editor also supports explicit native pair clearance checks.

**Open exploded inspection** creates a separate derived document of copied world
shapes, tagged with source revision and instance IDs. It does not change source
placements or mass. Its offsets are inspection layout, not an engineering state.
The panel remains bound to its source; **Fit display** returns to that source.
Save/reopen uses the existing native/sidecar assembly pairing, including display
parameters and stable pattern references. Source UUIDs never derive from native
object names.

## Static print export

**Export static casing 3MF** copies the casing into a standing-axis print pose.
It reuses the verified mesh writer, independent topology/scale parser and atomic
publication/receipt workflow. The explicit print profile must fit the bounding
dimensions and known straight radial wall. Default profile is a demonstration,
not the user's printer. No physical printer or manufacturing action is launched.

Exports use the saved assembly's `exports/static-display` folder or its owned
runtime export folder. Fresh filenames prevent blind overwrite. Receipts bind
assembly/revision/definition/instance IDs, source geometry hashes, settings,
profile, measured mesh verification and host version. The source BREP, parameters,
placements and Undo/Redo history are checked unchanged before publication.
Self-intersection, supports/overhangs, adhesion, physical fit and material strength
remain unvalidated. Mesh dimensions/topology and build-volume/wall checks are
digital checks only.

## Verification

[Prospective protocol](../benchmarks/engine-display/selection.json) and
[primary API facts](../benchmarks/engine-display/api-integration-review.json)
are recorded before native output. Native phases use the existing isolated
bootstrap/create/reopen harness, normal pressure1, one heavy lease,512MiB sampled
stop and120s per phase. The startup userbase hook must be observed; no pre-site
no-write guarantee is inferred. Source, preferences, release and strict vendor
seal evidence remain separate from GUI observations.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_engine_display.py plan \
  --host <selected-freecadcmd> --directory <fresh-plan-directory>
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/check_engine_display.py run \
  --host <selected-freecadcmd> --directory <fresh-run-directory> \
  --plan <plan-json> --plan-sha256 <exact-sha256>
```

Portable tests cover annular mass properties, known display totals, count identity,
invalid dimensions/clearances, manual-edit preservation, filesystem boundaries
and synthetic harness failures.18focused checks pass. Native09 passes the full
registered default-Z/X, negative-dependency/rollback, editing, count identity,
mass, derived inspection, save/reopen and actual3MF checks on unchanged50sources.
It also refuses an owned exports symlink without changing its target. Expected
stale/manual-drift/profile refusals are separate negative checks.

Native phases take.759/1.480/.651s, maximum sampled RSS157,663,232B, pressure1.
These samples establish no larger-model or whole-application capacity. Exact
preferences and strict vendor seal0 pass before/after; owned process/groups are
freshly absent. See [native evidence](evidence/prompt37-native-summary.json).
Earlier API-format failures, no-launch resource stops and a caller-hash refusal
remain retained. Installed Revolution.Angle is float degrees; ExpressionEngine
returns leading-dot named targets. Neither correction changes geometry targets.

The final447-test matrix passes in all three selected Python environments, with
zero errors, failures or skips; scoped258Python/38macros static checks pass.
Terra manually observes the native sample, changes count/dimensions/placement,
and saves/closes/reopens it through the public panel in GUI01. GUI02 creates a
fresh default display, saves it, exports the casing, and opens a separate visible
exploded inspection while retaining the source tab. Its measured export has
576facets,64×64×40mm bounds and a matching receipt SHA256. CUA screenshots were
inspected but not saved; these are manual observations, not retained image proof.

Model work stops while actual pressure is2 and resumes only after observing1.
Both GUI hosts close normally; preferences and the50-file source fence remain
exact. Each GUI closure initially fails the strict seal on one unlisted ASCII
bytecode addition. Its exact bytes/mode are preserved outside the bundle and only
that addition removed; the unchanged vendor manifest and final strict seal0 are
verified. The creator is unknown, and the startup hook establishes no general
no-write guarantee. See [GUI01](evidence/prompt37-gui01-observation.json),
[GUI02](evidence/prompt37-gui02-observation.json),
[preservation](evidence/prompt37-final-preservation.json) and
[acceptance](evidence/prompt37-acceptance.json). Physical fit, operation and
material performance remain unvalidated. Prompt38 has the gas-turbine family
selection and still requires intended use before dependent physics work.
