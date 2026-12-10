# Variant1 — corrected rigid-V mechanism, revision2

**Revision 2 removes the extra C–E brace. CDE is one rigid V-shaped lever. D is a fixed-location pivot; CD and DE swing together at a constant 50° angle. Scheme link 2 is the straight BC rod; CDE is scheme link 3. File prefixes are print identifiers, not scheme-link numbers.**

If you already printed revision 1, only `04-bell-crank-CDE` needs replacing. The other eleven 3MF mesh payloads are byte-identical.

This is the mechanism animated in your UNI → kursayin ashxatanq → Variant1 →
bacatrutyun.html. Its centre distances, 50° bell crank, clockwise crank and slider
branch are preserved at **35% of the coursework's real dimensions**. It is a
hand-operated teaching model. The coursework's 210 RPM and working forces are not
design ratings for these printed parts.

![Assembly reference](assembly-reference.svg)

![Native FreeCAD view](assembly-preview.png)

## Open and move the 3D model

On this Mac, from the CAD folder:

```sh
.venv/bin/python -B scripts/open_coursework_mechanism.py
```

Or open FreeCAD, use **Macro → Macros → ...** to select `Open-3D.FCMacro`, then
**Execute**. The macro uses the AeroWorkbench source in Desktop/CAD. The native
`Variant1-assembly.FCStd` itself opens independently; the macro adds the controls.

The model opens in the modern **AeroWorkbench** interface. The mechanism controls are embedded in its **Inspector**, and all 42 separate pieces appear in **Components**. The header **Animate** and **Exploded view / Reassemble** buttons control this mechanism.

Use **Start animation / Pause**, the **crank angle** field or slider, and
**Explode parts / Reassemble**. Explode is an inspection layout; use the numbered assembly order below. Changing the crank angle solves all connected
link positions; arbitrary independent link rotation would violate the linkage.
Top view matches the source scheme. 3D view shows the separate joint layers.
Motion and exploded display are transient: saved CAD placements stay at position 0.

`Variant1-print-parts.FCStd` contains the individual print solids, each at the
print origin. They deliberately overlap in that library document. For slicing,
use the separate 3MF files below; quantity is recorded in `print-set.json`.
STEP files provide exact individual CAD solids. 3MF files declare millimetres and
already have the intended bed orientation and Z=0.

## Print quantities

| File prefix | Part | Qty |
|---|---|---:|
|01|Base, A/D pivot supports and captive guide|1|
|02|Orange crank wheel AB|1|
|03|Green connecting link BC|1|
|04|Purple V-shaped bell crank CDE, one rigid piece|1|
|05|Blue output link EF|1|
|06|Pink captive slider F|1|
|07|Removable guide end cap|1|
|08-bushing-short|7.8OD /4.4ID ×4.4mm pivot sleeve, A/D|2|
|08-bushing-long|7.8OD /4.4ID ×14.4mm pivot sleeve, B/C/E/F|4|
|09|12OD /8.3ID ×5.6mm interlink spacer, B/C/E/F|4|
|TEST-guide|Guide clearance coupon|1 test|
|TEST-pivot|8.1 /8.3 /8.5mm bore coupon, left to right|1 test|

There are 17 printed assembly pieces, plus two test pieces. The complete digital
assembly has 42 physical pieces including the separately shown metal hardware.

| Metal hardware | Qty | Required envelope |
|---|---:|---|
|M4×16 button-head screw, A/D|2|Head≤7.6mm diameter, ≤2.2mm high|
|M4×25 button-head screw, B/C/E/F|4|Same head envelope|
|Regular M4 hex nut|6|7mm across flats, ≤3.2mm thick|
|Wide M4 metal washer|9|12mm OD, 4.3–4.5mm ID, 1.0mm nominal thickness|
|M3×10 button-head screw, end cap|2|≤5.7mm diameter head|
|Regular M3 hex nut, captive in base|2|5.5mm across flats, ≤2.4mm thick|

Fastener lengths are measured under the head. The hardware CAD is an envelope,
without real threads/tool recesses. The pivot screw heads must be low button
heads: taller socket heads can hit the base. At F there is **no lower washer**;
it would foul the guide lips. Nine washers is intentional.

Supplier dimensional references checked 2026-11-18:
[Würth ISO7380-1 M4×16](https://eshop.wuerth.de/Screw-with-flattened-half-round-head-and-hexagon-socket-ISO-7380-1-steel-0109-plain-SCR-BUT-ISO7380-1-0109-HS25-M4X16/006002416.sku/en/US/EUR/)
supports the button-head envelope;
[Accu DIN9021 M4×12 washer](https://www.accu.co.uk/metric-flat-washers/407092-HPW-M4-V2-A4-BL)
lists 12 mm OD, 4.3 mm nominal bore and 0.9–1.1 mm thickness. The CAD washer is nominal 1 mm;
measure the actual washers. A/D use a regular nut, not a taller locknut, and need
full nut engagement. No hardware has been purchased or physically checked.

## FDM preparation

Chosen bounded defaults, because no printer was specified: 220×220×250mm build
volume, 0.4mm nozzle, 0.2mm layers, PETG, four perimeter walls, five top/bottom layers,
25% infill; solid sleeves and spacers. These are starting settings, not a tested
printer profile. The base is 201.5×176.3×9.8mm. Individual parts fit the declared
bed; leave room for your brim and printer exclusion zones.

Keep every 3MF at **100%**. Parts are already oriented: flat links/base down;
slider flange down with shoes upward; sleeve bores vertical. The guide uses
45° lips. No support is intended in the bearing holes or guide; check the slicer
preview and test the coupons for sag, elephant foot and friction.

First print both TEST files, one short sleeve and the actual slider 06. The sleeve
should turn freely in the 8.3 mm centre bore without a press fit. The slider should
enter endwise and move freely while remaining captured. Nominal pivot diametral
clearance is 0.5 mm; shoe lateral clearance is 1.0 mm total, neck 1.2 mm total, floor 0.6 mm.
If the coupons bind, correct the printer's hole/first-layer compensation and
repeat them before printing the full base. Preserve all link centre distances;
do not independently scale mating parts.

## Assembly order

1. Identify A/B on crank 02, B/C on link 03, D/C/E on bell crank 04, E/F on link 05
   and F on slider 06 using the diagram. All large bearing holes are 8.3 mm.
2. Assemble B/C/E/F with the lower members 02/04/04/06 and upper members 03/03/05/05.
   Each joint receives a long sleeve. Between the two members place one 5.6 mm
   printed spacer around that sleeve. At B/C/E put one wide metal washer below
   the sleeve, insert an M4×25 screw from below, and put a wide washer and nut on
   top. At F the button head seats directly against the sleeve: **omit the
   lower washer**. The slider's underside recess provides head access.
3. Tighten each nut against its sleeve, while checking that the printed links
   still rotate freely. The sleeve carries the clamping force. The nominal
   lower layer is Z10–14mm and upper layer Z20–24mm, with 0.2mm axial running gaps
   at each link face. Do not clamp the moving links solid.
4. With cap 07 removed, slide F into the guide from its open end (the end closer
   to D). The guide catches the shoe shoulders. The rest of the linkage can
   remain loosely assembled while you align A and D.
5. Insert the two M4×16 screws into the recessed base holes from underneath.
   Place the short sleeves on the raised A/D supports. Lower the crank onto A
   and the bell crank onto D. Add one wide washer and regular nut at each pivot.
   Check free rotation and full nut engagement. The base underside stays flat.
6. Drop the two M3 nuts into the hexagonal base pockets at the open guide end.
   Fit cap 07 and secure it with the two M3×10 screws from above. The nuts lift
   inside their pockets as the cap is tightened; screw tips remain recessed.
7. Turn the orange wheel slowly through a full revolution by hand. The green
   link must drive the purple bell crank and blue link, moving F about 24.5 mm.
   Stop if it binds; check the layer order, spacers, guide and F's omitted lower
   washer. Do this unloaded. Motor drive and the original coursework loads are
   outside this model's design scope.

## Digital evidence and physical limits

Native FreeCAD 27.1.0dev / Python 3.13.18 / OCCT 8.0.1 checks pass for every one-solid,
closed, positive-volume print part; all 12 independent3MF meshes are closed,
manifold, consistently oriented and within the bed. Each mesh's self-intersection
check remains explicitly unperformed by the exporter. Exact BRep intersections
at 72 poses (5° steps) find no overlap above 1e−5mm³; this is a sampled check, not a
continuous swept-volume proof. 101 half-millimetre insertion samples pass for
the slider with its joint hardware and the cap removed. Native assembly and
print solids reopen in a fresh process. Source positions match 24 captured
reference poses; portable closure tests cover a full turn at 0.5° increments.

Physical printing, measured fit, wear, assembly and loaded operation are PENDING.
The fit coupons make those remaining checks small and reviewable.
