# All-plastic axial institute trainer — revision 3

This revision replaces purchased metal fasteners with **170 printed pin/keeper
joints**, a two-piece shaft capture collar, an integral rear handwheel, segmented
shafts and closed printed support cradles. The assembly has **780 physical pieces**,
including **252 individual rotor blades** and **340 connector pieces**. No metal
screws, nuts, grub screws, inserts, glue or baseboard hardware are required by this
prototype bill of materials.

Digital construction, fresh-process reopening, mesh validation and nominal static
collision checks **PASS**. Physical fits, retention, strength, wear, runout and
assembly remain **PENDING**. This is a hand-turned educational prototype.

## Files and current project

- [Accepted self-contained assembly](model/All-Plastic-accepted-assembly.FCStd)
- [Installed project with its terminal context](model/All-Plastic-assembly.FCStd)
- [Unique print-design library](model/All-Plastic-parts.FCStd)
- [Send this printer ZIP](Aviation-Institute-PRINT-PACK-v3.zip), also on the Desktop
- [23-page illustrated quantities and assembly booklet](../../../output/pdf/Aviation-Institute-Print-and-Assembly-v3.pdf), also inside the ZIP and on the Desktop
- [Print quantities](print-company-v3/PRINT_ORDER.csv)
- [Joint-to-bag mapping](print-company-v3/ENGINE_JOINTS.csv)
- [Earlier supplier package](All-Plastic-PRINT-KIT-v3.zip) and its four-page guide remain preserved

The assembly stores 138 print definitions inside the file, with 780 separately
placed native linked instances. Definitions share geometry to keep memory and file
size modest; physical pieces retain their own names, selection, visibility,
placements and explicit LP/HP/fixed connection assignments. The masters and fit
coupons are excluded from the physical assembly count.

**V3 is installed in the existing project.** The guarded retry waited until
actual memory pressure 1 before loading the 780-piece assembly. The document,
original project JSON, terminal UUID and running shell/Codex processes are
preserved. The previous project is saved as
[V2 preservation copy](model/Axial-v2-before-all-plastic.FCStd).

V2's purchased screws were listed separately and are absent from its CAD geometry.
V3 replaces them with the 340 printed pin/keeper pieces. The updated display code
colours these magenta and reveals all physical pieces in Exploded view, then
restores cutaway visibility on Reassemble. Portable lifecycle tests and actual
native visibility/restoration checks pass. Motion/airflow acceptance is recorded
separately from those visibility checks.

Native independent-spool/single-part controls and actual motion/air-path timers
also pass. Terra independently observed the final exploded model with bright
magenta fasteners, Reassemble and the original project terminal visible. Click
**Reassemble** to restore the cutaway; **Motion** provides Start animation and
single-part X/Y/Z inspection. The model includes printed plain-bearing supports;
no purchased ball bearings are specified for gentle hand turning. Physical
friction and wear still require prototype checking.

## What changed

One fan, four LPC, nine HPC, one HPT and four LPT stages retain the original blade
profiles, roots, fan diameter and annulus radii. Stage/case stations are spaced
1.8 times farther apart so printed locks clear the fixed rows. New hub sleeves,
case flanges/lugs and cradle laps match those stations. Four LP and two HP shaft
sections fit the assumed bed. The handwheel and tail sleeve are part of the rear
LP section; the HP collar captures an actual shaft groove using two printed pins.
Each stand closes with two bed-sized strap halves and three pin/keeper joints.

The native complete-assembly bounding envelope is approximately
**726 × 279 × 285 mm**, including stands/flanges. Every individual design passes
its 220 × 220 × 250 mm bed-envelope check in the supplied orientation. The
assembled fan is 240 mm in diameter; larger flanges explain the overall width.

Source airfoils are original teaching geometry, not OEM manufacturing data. The
compressor annulus contracts and turbine annulus expands; nominal exit/inlet area
ratios remain 0.338 and 1.883. These are not pressure ratios. Air paths and pressure
trends remain qualitative. No CFD, forces, useful thrust or efficiency is solved.

## Prototype print order

There are **138 designs**, supplied as STL and 3MF alternatives. Print one format
per part at 100% millimetre scale. PRINT_ORDER.csv is the quantity authority.

1. **Stage A: 73 pieces first** — 52 production samples plus all 21 coupons.
2. Measure root/pin/bore/keeper/coupling/collar/spinner/cradle fits and record
   retention and repeated assembly in FIT_CHECKS.csv with photographs.
3. After actual approval, print **728 remaining pieces** and reuse the accepted
   52 production pieces. Final shipment: **780 assembly pieces + 21 coupons = 801**.

Starting assumptions are PETG FDM, 0.4 mm nozzle, 0.2 mm layers, solid connectors/
shafts/roots/collars and supplied bed orientations. Actual supports, bridges,
surface finish and process calibration require slicer/printer review. Shaft and
pin lengths lie in the bed plane; keeper keys print flat. Do not force fits or
scale only one mating part. The guide explains assembly order and tail-side
insertion of the exhaust-cone/nozzle seam keepers.

This package is prepared locally. No supplier was contacted, files uploaded,
services purchased or physical printing launched.

The current printer release contains all 138 unchanged STL/3MF alternatives,
PRINT_ORDER.csv, ENGINE_JOINTS.csv, FIT_CHECKS.csv and one authoritative illustrated
PDF. The booklet includes a preview and quantities for every design, 19 rotor
recipes, shaft/printed-lock diagrams, 11 assembly steps and all 170 connector
assignments. First print 73 pieces; approve physical fits before the remaining
728. The complete assembled size remains 725.5 mm long.

## Evidence

- [Current illustrated supplier-release checks](supplier-release-v3/delivery-checks.json):
  284 ZIP entries byte/CRC verified, all 276 mesh files unchanged, identical
  Desktop copies and reviewed PDF included. ZIP SHA-256:
  `f053a24ca7b64adc6457a04ad2666cbbf82f6368370b982dcbbc76522654a4f7`.
- [23-page PDF review](supplier-release-v3/pdf-review.json): every page visually
  checked; independent PDF extraction matches all 138 quantity rows and all
  170 pin/keeper/spool/target assignments. All 16 tail-side keeper notes appear.

- [Digital acceptance](evidence/digital-acceptance.json): 780 valid closed positive
  single-solid instances, self-contained masters, fresh-process volume/world-bound
  checks and all 32 final static collision batches pass. There are 3,863 exact
  common checks; 204 unchanged same-row blade-repeat pairs inherit the immutable
  source's existing acceptance. No intersection exceeds 1e-5 mm³.
- [Final native candidate](evidence/native-10/result.json): accepted SHA-256
  `bd42290481c99c288ce6216a3e11272e59b3701d6443ac10c2f5b491d66e948b`.
- [Mesh delivery checks](evidence/delivery-mesh-checks.json): all 138 independently
  parsed STL/3MF pairs pass topology, component, bounds and volume checks. General
  mesh self-intersection is UNRUN.
- [PDF review](evidence/pdf-review.json): all four rendered pages reviewed;
  final package renders match the reviewed layout.
- [Package integrity](evidence/delivery-package.json): all 284 archive entries
  byte-verified and matching Desktop copy. SHA-256:
  `4e04e84a6f2776ec28da453bd718407cbc668d8bdac1b6a44d5be0dd360ebb65`.
- [Same-project installation](evidence/install-project.json),
  [native controls](evidence/manual-controls-native.json),
  [actual Qt timers](evidence/timer-native.json),
  [separate Terra observation](evidence/native-ui-observation.json) and
  [saved-file checks](evidence/saved-project-checks.json): PASS. The original
  document metadata, terminal identity and shell/Codex processes are preserved.

Final monitored phases run sequentially at actual normal1, with unchanged
120-second/1-GiB sampled-memory stops. Maximum sampled RSS is 312,852,480 bytes
and footprint 249,398,160 bytes; all owned workers/groups are absent afterward.
Native runtime: FreeCAD 27.1.0, Python 3.13.18, Qt 6.11.3, arm64. Earlier failed
contacts and memory refusals are retained as history, not counted as passes.

Continuous rotation/insertion collision sweeps and physical qualification remain
UNRUN/PENDING. See the separate native installation, controls and timer receipts;
automatic playback retains its normal-memory guard. See
[fastener visibility status](evidence/fastener-visibility.json). No numbered prompt
follows 42.
