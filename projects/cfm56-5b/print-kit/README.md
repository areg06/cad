# Modular engine display kit

Original FDM display model inspired by the CFM56-5B architecture. Fan diameter
240mm; engine body length404.101mm. This is a new derived kit; the earlier full
size schematic and its managed source/clone are preserved in `../model/`.
Production CFM blade coordinates, attachment tolerances and loads are unavailable;
internal blade counts, contours and mechanical joints are original print-adapted
geometry. This is a display mechanism, not an airworthy engine replica.

Open `engine-assembly.FCStd` in AeroWorkbench. Components expands to individual
physical parts. **Exploded view** separates parts; **Reassemble** restores the
view. The first casing quadrant is hidden to expose the internals; use its eye
control to show it. `engine-parts.FCStd` contains one specimen of each printable
part. `print-set.json` lists quantities, orientations, dimensions, file hashes,
mesh checks and the actual assumptions. Every `.3mf` contains one unique solid;
repeat it by the specified quantity. Do not slice the assembled engine as one job.
These are export snapshots: manual CAD edits do not regenerate the3MF files.
Only the recorded default preset has native acceptance evidence.

## Mechanical layout

- 36individual fan blades with axial dovetails and midspan abutments.
- 4LPC and9HPC rows, each12individual blades with dovetail roots.
- 1HPT and4LPT rows, each12individual blades with simplified two-lobe
fir-tree roots. Internal12-blade counts are display adaptations.
- Each rotor has its own slotted disk, two removable retaining rings and three
M3 through bolts. A blade slides into its disk axially; the spinner carries no
blade loads. Integral disk sleeves locate each rotor between stationary parts
with nominal0.2mm end clearances.
- The LP shaft drives the fan, LPC and LPT. The concentric hollow HP shaft links
HPC and HPT and can be turned independently by hand. The HP front shoulder and
rear locking collar locate the HP shaft. The LP tail sleeve locates the rear
pulley against its frame. Printed journal fits are prototypes, not ball bearings.
- Stationary rows come in four keyed quarters. Their rims seat in casing grooves.
The first core support has four axial bosses that fasten to the LPC case flange.
The inner combustor liner has radial attachment spokes and matching shell holes.
- Casings have quarter seams, paired M3 lugs and axial flange holes. The exhaust
cone has four front mounting spokes. Two separate saddles support the casing.
- The removable spinner has an internal D boss, three spokes and an M3 transverse
pin hole aligned with the front shaft. Attach it before installing the fan disk.

## Printer assumptions and first fit check

Demonstration volume220×220×250mm,0.4mm nozzle,0.2mm layers and PETG. These are
chosen defaults, not measurements of your printer. Nominal shell/root web target
is1.6mm or more; airfoil edges and thin retainers have their own explicit geometry.
Mating dovetail width clearance is0.4mm total, with0.2mm axial/floor allowance.
Print `root-fit-male` and the0.3/0.4/0.5mm socket coupons first, in their supplied
orientations. Record the actual free-sliding fit before repeating blades. Test
one blade, disk and both retainers before making all36fan blades.

Part files are placed on the bed in the recorded orientation. Radial blades and
axial disks may require a brim and removable supports, particularly under disk
sleeves, shrouds and twisted airfoils. Supply slicer settings for the actual
printer/material; no slicer toolpath or physical print has been produced. Modelled
M3/M2 tap pilots are unthreaded holes: printed thread engagement and retention
must be established on the chosen material. Clearance holes are3.4mm for M3 and
4.4mm for M4. Hardware is separate from printable geometry.

## Assembly order

1. Calibrate root fit, shaft bores and screw pilots. Deburr without changing root
flanks. Number each row and keep its disk, blades and retainers together.
2. Make each rotor on the bench: rear ring, disk, individual blades slid axially
into slots, then front ring. Fit all three through bolts. Each row uses its
own matching root style and length; the rings overlap the root ends radially.
3. Fit spinner/pin to the front LP shaft, then the fan. Assemble stationary
quarters around the shaft and rotor sleeves in station order. Seat keys/rims in
their matching case grooves. The fan/core support bosses bolt to the LPC flange.
4. Load HPC disks onto the HP shaft from the open rear end. Assemble the split
stationary rows/casings around the concentric shafts. Connect HPT to the same HP
shaft. Fit the HP rear frame and removable collar after the last HP rotor.
5. Fit the LPT rows, tail frame and LP tail drive sleeve. Assemble the split
combustor liner using its radial spoke holes, and bolt adjoining case flanges.
Fit the exhaust-cone spokes to the turbine rear flange. Close quadrant seams.
6. Seat the casings on both saddles and fasten their M4 feet to a flat board.
Mount the separate motor clamp on the same board. Fit both pulleys in one plane;
set actual shaft end float and verify that every blade row turns freely by hand.
Use the casing eye controls/exploded button to inspect the digital arrangement.

## Reference slow drive

External parallel shaft, nominal2:1round-belt reduction:16mm driven pitch radius,
8mm motor pitch radius and100mm centre distance (motor centreY=-60,Z=-80mm).
Both grooves lie in the same X plane. A25mm cylindrical gearmotor housing and
4mm D motor shaft are assumptions behind the separate clamp/pulley, based on the
Pololu99:1 LP12V family. No actual motor was detected or bought. The motor itself,
belt, controller and electrical parts are hardware, not printed motor replicas.

The reference57RPM motor's typical±20% gives68.4/2=34.2RPM as a design estimate.
It is not a guaranteed speed limit. The user's rotor limit is60RPM; actual
motor/controller/encoder speed, belt pitch and shutdown behavior remain to be
measured. The hollow HP spool is unpowered. Printed shaft/coupling strength,
fastener retention, balance and support deflection remain unmeasured; the digital
kit is not a powered operating qualification. A continuous prepared metal LP
spindle matching the8mm D interface is the intended option for a validated drive;
the split printed shaft is a display/fit prototype.

## Hardware schedule for fit planning

| Interface | Starting quantity / size assumption |
| --- | --- |
| Fan retainers |3×M3×25 through bolts, washers and locking nuts |
| LPC retainers |12×M3×20 through bolts, washers and locking nuts |
| HPC/HPT/LPT retainers |42×M3×16 through bolts, washers and locking nuts |
| Casing seams |64×M3×12 through bolts and nuts; two lugs/seam/module |
| Five axial casing joints |20×M3×12 through bolts and nuts |
| LPC support bosses |4×M3×16 through bolts and nuts |
| Inner liner supports |8×M3×35 through bolts and nuts; confirm reach |
| Spinner pin |1×M3×20 through bolt and locking nut |
| Motor clamp |2×M3×12 through bolts and nuts |
| Pulleys |2×M3 set screws after tap/retention coupon checks |
| HP rear collar |1×M2 set screw after tap/retention coupon check |
| Stand and motor feet |12×M4 board fasteners; length depends on board |

Lengths are fit-planning choices, not measured purchased hardware. Check real
head/nut/washer dimensions and access before procurement. Exact native/mesh and
fresh-reopen results are in `print-set.json` and `evidence/`; physical coupon fit,
printing, balancing and powered operation remain explicitly PENDING.

## Primary references

[GKN fan blade](https://www.gknaerospace.com/media/iwxh5uum/cfm56-5b-1st-stage-fan-blade-m.pdf)
and [fan disk](https://www.gknaerospace.com/media/ebspa5lm/cfm56-5b-1st-stage-fan-disk.pdf):
public36-blade/disk architecture and midspan-shroud reference, not production
root dimensions. [Prusa design guidance](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135)
informs coupon calibration. [Pololu reference motor](https://www.pololu.com/product/3255/specs)
and [encoder variant](https://www.pololu.com/product/4887/specs) supply labelled
motor/shaft assumptions. Geometry uses the installed FreeCAD27.1.0dev commit
`e140bd89c38a1822d5584348355489cb5515e33a`, OCCT8.0.1 and its verified B-spline
interpolation bindings. Actual UI observations are recorded separately from
console geometry checks.

## Animation and manual rotation

Press **Animate** in the workspace header. Inspector → **Motion preview** has
Start/Pause, preview speed, a turn-angle slider and **Reset pose**. Select an
individual fan/LPC/LPT part to turn the linked LP shaft, or an HPC/HPT part for
the independent HP shaft. Selecting the motor pulley drives the LP shaft through
the2:1belt ratio. Stationary parts stay fixed in this mode.

Uncheck **Move connected parts** to turn just the selected component about its
centre, choosing X/Y/Z. Connections are released for this inspection mode.
Switching modes or pressing Reset returns to rest. This is a viewport kinematic
preview: it does not change the exported model, solve forces/contact, or qualify
a powered physical model.

## Intake view and aerodynamic sections

Click **Airflow** to show blue inlet, cyan bypass and orange core routes. The
Aerodynamics tab offers animated air-path markers and transparent casing views.
Select a blade/vane to inspect its native airfoil section and the slow-model
velocity/Reynolds screening, or select a spinner/duct for its meridional profile.
**Save screening report** writes the assumptions and native curves to JSON.

These paths illustrate the route of air; they do not predict the amount drawn
in by the printed fan. At the default assumed-30RPM and zero specified local
axial/swirl speeds, the outer fan section has calculated Re about300. Its0.8mm
printable trailing edge is about5.85% of chord. No lift/drag, pressure, mass flow
or efficiency result is inferred. See [screening definitions](../../../docs/engine-airflow.md).

The original tested export assembly is preserved as `engine-assembly-print-source.FCStd`.
`engine-assembly.FCStd` includes a later save, preserved as observed; the individual
3MF snapshots were not regenerated by that save.

For a fresh intake view, run from the repository root:

```sh
.venv/bin/python -B scripts/open_workspace.py --airflow projects/cfm56-5b/print-kit/engine-assembly.FCStd
```
