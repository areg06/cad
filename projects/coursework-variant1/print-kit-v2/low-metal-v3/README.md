# Variant1 — revision 3, reduced metal and visible plain bearings

Revision 3 has **38 assembly pieces: 26 printed pieces and 12 metal pieces**.
It replaces the nine metal washers with three printed thrust washers and six
raised bearing collars. A printed sliding latch replaces the guide stop's two
M3 screws and two nuts. Revision 2 and the original coursework files are preserved.

The six teal bearing assemblies are **printed plain-bearing sleeves and stepped
thrust collars**, with no balls or rolling-element bearing rating. The visible
collars are actual exported solids: 13.6 mm OD, 4.4 mm bore, a 1 mm nut seat and a
1.4 mm raised rim. The rim has a 45° inside slope and 0.9 mm minimum wall.

![Native FreeCAD assembly render](assembly-preview.png)

## Open and move

Open `Variant1-assembly.FCStd` in AeroWorkbench, or execute the adjacent
`Open-3D.FCMacro` for the modern workspace controls. The header's **Animate** and
**Exploded view** actions operate this model. The Inspector includes crank angle,
Pause, Reset and view controls. There are 38 components; the teal bearing collars
can be selected separately. Animation is transient and leaves saved placements
assembled at angle zero.

The original fixed D position, rigid 50° V-shaped CD/DE lever, link centre
distances, 35% scale and approximately 24.5 mm slider travel are unchanged.
This remains a hand-operated teaching model, with no motor or load rating.

## Print quantities

Use the individual millimetre 3MF files at **100% scale**. Each is already placed
in its intended print orientation at Z=0. STEP files retain exact CAD solids.
The print-library FCStd intentionally overlaps the individual designs at the
print origin; do not slice that whole document as an assembled build plate.

| File prefix | Part | Quantity |
|---|---|---:|
|01|Base, pivot supports, guide and latch tracks/catches|1|
|02|Crank wheel AB|1|
|03|Connecting link BC|1|
|04|Rigid V-shaped bell crank CDE|1|
|05|Output link EF|1|
|06|Captive slider F|1|
|07|Printed removable guide-stop latch|1|
|08-bushing-short|7.8 OD / 4.4 ID × 4.4 mm sleeve at A/D|2|
|08-bushing-long|7.8 OD / 4.4 ID × 14.4 mm sleeve at B/C/E/F|4|
|09|12 OD / 8.3 ID × 5.6 mm interlink spacer|4|
|10|12 OD / 4.4 ID × 1 mm lower thrust washer, B/C/E|3|
|11|Visible stepped bearing collar, A/B/C/D/E/F|6|
|TEST-guide|Guide fit coupon|1 test|
|TEST-pivot|8.1 / 8.3 / 8.5 mm bore coupon|1 test|
|TEST-latch|Exact latch track/catch coupon, use with actual part 07|1 test|

There are 12 unique assembly print designs and 3 coupon designs. PETG, 0.4 mm
nozzle, 0.2 mm layers and a 220×220×250 mm bed remain declared starting defaults.
Use four walls and solid sleeves, spacers, washers, collars and latch arms.
The base is approximately 201.5×176.3×11.6 mm. Inspect the slicer's actual paths,
including small collar rims, before printing.

The latch's crossbar top and both full-length arms face down on the bed; its
dovetail feet face up. The supplied 3MF already has this orientation. Print
collars flat with the cupped rim upward. The slider retains its earlier inverted
flange-down orientation. No print, fit or fatigue test has been performed.

## Remaining metal hardware

| Hardware | Quantity | Envelope |
|---|---:|---|
|M4×16 button-head screw, A/D|2|Head ≤7.6 mm diameter, ≤2.2 mm high|
|M4×25 button-head screw, B/C/E/F|4|Same head envelope|
|Regular M4 hex nut|6|7 mm across flats, ≤3.2 mm thick|

No metal washers, M3 screws or M3 nuts are used in revision 3. The original
1 mm nut-seat height, sleeve lengths, 0.2 mm axial running gaps and screw
engagement are retained. Actual hardware dimensions remain unmeasured.

## Assembly and fit checks

1. Test the pivot and guide coupons with the actual sleeve and slider. Test the
   latch coupon with part 07 before committing to the base. The two latch arms
   must release by hand, the stop must slide freely and remain captured when
   released. Nominal track flank clearance is approximately 0.35 mm in X, with
   0.3 mm clearance below the dovetail feet. These are design dimensions, not
   measured printer capability.
2. Assemble B/C/E/F with lower members 02/04/04/06 and upper members 03/03/05/05.
   Place a long sleeve through each joint and one printed interlink spacer
   between the link layers. B/C/E get a lower printed washer and M4×25 screw
   inserted from below. F gets **no lower washer**: its button head bears on
   the sleeve so it clears the guide lips.
3. Fit a stepped collar above each upper link, cup facing upward around its M4
   nut. Tighten gently against the sleeve while checking free link rotation.
   The raised rim surrounds the nut; the nut seats on the original 1 mm web.
4. With the stop removed, insert the complete slider joint endwise into the
   open guide. Then install A/D with M4×16 screws from beneath the base, short
   sleeves, collars and regular nuts above the lower moving links.
5. Drop the stop's dovetail feet into the two enlarged launch pockets, 26 mm
   behind its final position. Squeeze both side hooks inward and slide the stop
   26 mm toward the guide until the hooks are beyond the fixed catches. Release
   both arms and check that the stop cannot lift or slide back. To remove,
   squeeze both arms inward, slide back to the launch pockets and lift out.
6. Slowly turn the wheel through a full unloaded revolution. Check that every
   joint turns freely and the slider moves without binding. If it binds, check
   fit, link order, spacer/collar seating and F's omitted lower washer.

## Observed digital checks

Actual FreeCAD 27.1.0dev (20261110, e140bd89c) in the existing GUI host:

- All print parts are single valid closed positive-volume solids.
- 72 motion poses at 5° intervals: 561 exact BRep overlap checks, no overlap
  above 1e−5 mm³. This is sampled clearance, with no continuous swept proof.
- 101 slider insertion poses, 53 released-latch slide poses and 21 top-drop
  poses pass. Rigid lifting and withdrawal are obstructed by the designed
  tracks/hooks. The 1.2 mm pressed-arm shape is a geometric release envelope;
  elastic response, release force, retention force and fatigue are untested.
- All 15 exported 3MF designs reopen as closed, manifold, outward meshes within
  the declared bed. Mesh self-intersection analysis remains unperformed.
- Both native documents close and reopen in the **same running host**, preserving
  geometry and assembly placements. A fresh-process reopen was deliberately
  unrun to preserve the live FreeCAD-owned terminal.
- Modern 38-component navigation, angle/slider controls, fixed D/rigid V,
  Explode/Reassemble and unchanged saved placements pass native API checks.
- Terra observes the actual modern workspace, six raised teal collars and the
  guide-stop arms; that visual observation does not measure latch engagement.

Native receipts and the original unsaved-document backup are in `evidence`.
Geometry/export source is retained in `source`, and `run_native.py` records the
bounded GUI-thread workflow. These scripts never restart or close FreeCAD.

Design references: [FreeCAD document save-copy API](https://freecad.github.io/SourceDoc/d8/d3e/classApp_1_1Document.html)
and [Formlabs snap-fit design guidance](https://formlabs.com/blog/designing-3d-printed-snap-fit-enclosures/).
The installed API docstring and actual native execution are recorded separately;
generic design guidance does not validate these PETG parts.

Physical printing, fit, wear, retention and loaded operation remain **PENDING**.
