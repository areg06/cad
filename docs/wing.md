# First recomputable wing

Prompt 08, 2026-11-14: PASS. Prompt 07 passed before this task began.

Open [the baseline sample](../examples/baseline-wing.FCStd) in the adopted host.
Its [recipe](../examples/baseline-wing-recipe.json) and
[manifest](../examples/baseline-wing-manifest.json) record parameters, identity,
source hash and measured geometry. **Create wing** generates the same geometry
through the typed command service.

## Geometry and conventions

Baseline: NACA 0012, sharp trailing edge, **1000 mm full span**, root chord 200 mm,
tip chord 120 mm, zero sweep/dihedral/twist. Each semispan is 500 mm. Root/mid/tip
stations at fractions 0/.5/1 use compatible 80-edge polygon wires. Native ruled
solid half-lofts are fused at the center and checked for one valid positive-volume
solid. No fillets, smoothing or manufacturing changes are added.

- Positive sweep moves the **untwisted leading edge** aft by
  `abs(span)*tan(sweep)`.
- Positive dihedral raises tips by `abs(span)*tan(dihedral)`.
- Twist is local pitch about **aircraft +Y through the quarter chord**, positive
  nose up on both sides. Parameters interpolate at the three stations; between
  stations the ruled interpolation is explicit.
- Mirror aircraft Y, apply component transform, then convert to CAD FLU.
  Profile aft/up mapping follows [airfoils](airfoils.md).

The native parent name is `Wing` (normal FreeCAD suffixes for extra wings).
Station names left_root/mid/tip and right_root/mid/tip are deterministic internal
definitions, not extra document objects. Rebuild preserves parent UUID/name;
face and edge indices are not durable references.

## Parameters and recovery

Typed CreateWing/EditWing actions update native properties and the immutable
component snapshot in one existing transaction. Properties TotalSpan, RootChord,
TipChord, Sweep, Dihedral, TipTwist and Airfoil are set by those commands. Read-only metadata
stores StableId, component transform and station definitions. WingProxy.execute
validates WingParameters, constructs the candidate locally and assigns it only
after the one-solid checks pass. Stateless dumps/loads store no live references;
native properties retain the state. Save/reopen and forced rebuild pass.

Installed Part BasicShapes/PartDesign sources verified FeaturePython.execute,
stateless persistence and view-provider patterns. makePolygon, makeLoft, fuse
and removeSplitter were exercised on FreeCAD 27.1.0dev.

An impossible loft revealed Invalid surviving native abort after geometry had
restored. Recovery now recomputes restored valid parameters when needed, verifies
that state, then restores touched and GUI Modified flags. The original failure
record remains. Inspection also reports invalid/pending native state rather than
accepting an old valid BREP as the current parameter result.

Prompt 08 tested dimensional editing through EditWing. The prompt 09
[manual parameter panel](manual-wing-editing.md) now routes supported manual
edits through that command and makes the ordinary native parameter property
editors read-only. Native panel acceptance passes in the documented startup
profile; the default-layout Qt accessibility issue remains a host limitation.

## Evidence

- 29 core tests pass on developer Python 3.13.0 and host Python 3.13.18, with
  GUI-free imports and independent span/taper/sweep/twist/dihedral sign oracles.
  Zero/negative dimensions and untyped requests reject. Ruff lint/format pass.
- [Console acceptance](evidence/prompt08-console.json): baseline bounds
  (-200,-500,-11.9976866963)..(0,500,11.9976866963) mm, one valid solid,
  volume 2133055.739160021 mm^3. Sampled height 23.9953733925 mm is distinct from
  the nominal continuous 24 mm.
- A hull of actual CAD vertices projected to XY measures **160000 mm^2**, matching
  independent trapezoid `1000*(200+120)/2`. This projection check is limited to
  the untwisted convex baseline/edited planforms. Mirrored vertex discrepancy
  is 0 mm, within 1e-7 mm. Rebuild at span/root/tip 1200/240/140 measures
  227999.99999999997 mm^2 versus 228000 expected; identity and domain/native
  parameters agree through undo/redo.
- A real coincident-section loft raises CADKernelError inside FeaturePython.execute.
  Full payload, shape/parameters, revision, flags and history recover.
  [Original failure](evidence/prompt08-native-rollback-state.json) and
  [passing GUI API check](evidence/prompt08-gui-api.json) identify fault injection
  separately from mocks; the GUI run preserves a clean Modified flag.
- [64 live corner cases](evidence/prompt08-range.json) cover all combinations of
  span {600,1400}, root {150,260}, tip {80,160} mm, sweep {-10,15}, dihedral {-3,5},
  twist {-5,8} degrees. Each produces one valid solid and the requested full span.
  This is sampled coverage, not proof of every intermediate combination or the
  wider domain admission bounds. Every candidate must pass native checks.
- [Native GUI controls](evidence/prompt08-gui-controls.json): visible wing and
  1000/200/120 mm properties, selection measurements, managed undo/redo, delivered
  sample reopen with the recipe UUID and clean closure. GUI observations and
  GUI API/macro runs are separately labeled.

Bounds/planform tolerances: 1e-6 mm/mm^2; symmetry: 1e-7 mm. Sampled height uses a
.0002*root-chord mm band around nominal 12% thickness. An initial baseline command
took about .99 s. The corner run took 61.45 s wall time, max RSS 951353344 bytes
(~907 MiB), one workload at a time; no large-assembly budget is inferred.

## Reproduce

Run tests/freecad/wing.FCMacro with isolated selected freecadcmd, empty stdin,
PYTHONDONTWRITEBYTECODE=1, AWB_SOURCE_ROOT, AWB_FIXTURE_DIR and AWB_EVIDENCE_FILE.
The JSON must say PASS. wing_range.FCMacro is the separate matrix. The wing macro
also runs in the GUI binary for distinct API acceptance.

Generate a sample into a fresh directory:

```sh
PYTHONDONTWRITEBYTECODE=1 AWB_SOURCE_ROOT="$PWD" \
  AWB_OUTPUT_DIR="$PWD/tmp/wing-reproduction" \
  "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd" \
  --user-cfg tmp/prompt08/user.cfg --system-cfg tmp/prompt08/system.cfg \
  scripts/generate_baseline_wing.FCMacro < /dev/null
```

Existing outputs are protected. Geometry/component ID are reproducible;
project/revision UUIDs and file timestamps are new per generation. Geometry
checks establish no aerodynamic, structural or manufacturing result.
Next eligible prompt: 10.
