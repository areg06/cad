# Derived wing print trial

Prompt20 adds a digital preparation workflow. Actual printer dimensions,
material/process and physical fit remain user inputs. The default is visibly
**DEMONSTRATION — not your printer**, nominal220×220×250mm FDM, PLA demonstration,
0.4mm nozzle,0.2mm layers,0.8mm supported feature/wall thresholds. These numbers
are configurable assumptions, not a detected printer or material properties.
Selecting a preset or signing into a slicer does not identify physical equipment.

## Native workflow

Select a managed baseline wing in its engineering project. Open AeroWorkbench →
Prepare wing print trial. The modeless form remains usable beside the assembled
preview. Enter actual values and explicitly check the
user-supplied profile box only when appropriate. The initial process support is
FDM. Planning currently accepts identity placement and zero sweep, dihedral and
twist; unsupported geometry refuses before derivation. Coordinates/clearances
are mm. Choose left/right half, a10–300mm section and one to six pieces, each at
least5mm long.

Pins/sockets are optional. Default pin diameter3mm, protrusion4mm, **diametral**
clearance0.3mm (socket3.3mm, radial gap0.15mm), axial clearance0.2mm. These are
digital nominal dimensions. Blind-socket depth plus the requested end wall must
fit a segment. Optional coupons use the same fit values in separate male/female
blocks. Test coupons physically before committing to the section.

The finite trailing-edge checkbox explicitly trims only the derived section,
using the actual polygon profile and smallest selected chord. It makes a finite
aft cap; it does not thicken or revise the aerodynamic master. Leaving the sharp
edge unchanged produces a supported-feature warning.

Generate set creates a new UUID directory under the saved project's
`exports/print-sets`, or the runtime's project-specific exports for an unsaved
source. Nothing replaces an earlier set. Each part records its stable ID,
parent project/source/revision, native bounds/volume, print transform, checks and
file hash. The complete staged directory is renamed into place. This is local
atomic directory publication, not a power-loss/durable cross-file transaction.

Outputs:

- Numbered3MF files in upright print coordinates, each translated to bed origin.
  The proper180° rotation has determinant+1; no reflection or scale is applied.
- `assembly.FCStd`: independently reopened closed-solid preview in assembly
  coordinates, with source provenance. It is a derived document, not a new
  managed engineering project. Activate the engineering source to edit it.
- `print-set.json`: preparation profile, source revision and digital evidence.
- `measurement-sheet.html`: printable assembly order, nominal coupon/section
  dimensions, and blank actual/deviation/fit fields.
- `measurements.json`: user-entered physical record. Initial actuals are null,
  physical status PENDING. No code changes it to a physical PASS.

## Digital checks and limits

Every native part must be one valid positive-volume closed solid. Native preview
save/reopen checks inventory, parent identities, dimensions and volume. Compare
master metadata, BREP hashes, object inventory, native Undo/Redo, filename and
Modified flag before publication; a mismatch rejects the preparation.

Build checks compare the actual print-oriented axis-aligned dimensions with the
configured rectangular volume. They do not allow for brim, raft, skirt, supports,
toolhead exclusions or the complete arrangement of several parts on one bed.
Print individual pieces or review a layout in your slicer.

Supported feature checks cover the measured finite trailing-edge cap and pin
diameter. Wall checks sample actual CAD-Z material segments near the ends and
middle at several chord fractions, plus the socket depth. Socket rings sample
24 points at the configured radial material margin. These are explicitly
**approximate samples**, not a complete minimum-feature/normal-wall proof.
Coupon ligament checks are analytic. Unsampled features remain unverified.

3MF files use prompt19's independent bounded package/triangle checks: explicit
millimeters, one closed outward component, no degenerate/duplicate triangles or
open/nonmanifold/inconsistent edges. Deflection0.05mm/8°, max16MiB/100000 facets
per part. No general self-intersection or manufacturing guarantee is claimed.

`PASS_DEMONSTRATION` and `PASS_PROFILE` mean only the supported digital checks
passed. `WARN` retains useful valid files but reports a build/feature/wall failure.
Physical print and demonstrated fit are always separate and initially PENDING.

## Existing slicer integration

Check in slicer runs the installed **PrusaSlicer2.9.7** locally on a bounded
background worker, one heavy job through the shared admission policy. It first
verifies the installed help version, then imports each labelled3MF using:

```
PrusaSlicer --datadir OWN_TEMP_DIRECTORY --threads 1 --info PART.3mf
```

The isolated CLI profile is removed after the check; the user's running GUI,
account and printer preferences remain separate. No slicing, G-code, upload,
connection or printer commands are issued. Each imported part must be reported
manifold, one part, positive volume, with dimensions agreeing with the independent
mm mesh within0.002mm, volume within max(0.002mm³,1e-5relative). The slicer recenters
its diagnostic coordinates; dimension/volume agreement is checked rather than
requiring the original origin. The report is `slicer-check.json`. Logs are bounded
64KiB, each subprocess30s, cancellation terminates only its owned process group.
Close requests cancellation; the worker never touches FreeCAD objects.

The executable field is configurable, but other versions require API revalidation.
Use the numbered files in the slicer GUI to inspect placement and any needed
supports before manual printing. The nominal build profile is not installed as a
printer preset. Keep physical observations in the blank sheet/JSON yourself.

## Verified versions, sources and reproduction

Host: official FreeCAD weekly2026.11.11, observed27.1.0dev build20261110,
Python3.13.18, Qt6.11.3, arm64. Native copy/boolean/bounds/mesh APIs follow the
[verified export integration](verified-export.md), installed native signatures,
and [pinned FreeCAD source](https://github.com/FreeCAD/FreeCAD/tree/weekly-2026.11.11).
`newDocument(hidden=True)`, `saveCopy`, `openDocument(hidden=True)` are exercised
against the installed host; all CAD access stays on its GUI thread.

PrusaSlicer official
[2.9.7 release](https://github.com/prusa3d/PrusaSlicer/releases/tag/version_2.9.7),
universal arm64/x86_64 app only, copied to
`~/Applications/PrusaSlicer-2.9.7.app`. Official DMG142446004 bytes,
SHA256`f735f9d527823d159d9ac1e8f84ce1b74ea571e705e70e723bee546d070db60b`;
download digest and strict deep app signatures checked. No drivers installed.
The actual installed `--help`/`--help-fff` define the used CLI flags. Source and
[license](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.7/LICENSE) remain
upstream; redistribution is a later gate.

```
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_printing.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecad" \
  --work-dir tmp/prompt20/FRESH_DIRECTORY \
  --evidence docs/evidence/prompt20-print-trial.json
```

The real native acceptance includes left pinned/cropped sections, right-side
proper rotation, too-small build/sharp-edge warnings, preserved source and a
labelled simulated cooperative cancellation. Fresh files then enter the actual
slicer outside FreeCAD. Manual controls are separate Terra observations under
the [safe UI test profile](acceptance/computer-use-profile.md). No physical print
or measured fit is implied by these checks.
