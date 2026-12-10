# Two-stage coaxial input/output gearbox

## Current print delivery: half size, 20 physical pieces

The user selected a half-size enclosed model for a 220 mm printer. The current
files are in `print-kit-v2-20parts/`: exactly 20 individual solids in `STEP-PARTS/`,
exactly 20 printable meshes in `PRINT-20-PARTS/`, and the separate assembled
STEP/native CAD in `model/`. Overall size is approximately 276 x 181 x 201 mm.
Read `READ-ME-FIRST.txt` there. This supersedes the 590-piece print prototype.
Digital checks pass; physical fits and snap performance remain untested.

The remainder of this README describes the preserved full-size engineering
master and earlier delivery history.

Prepared from the user's 2026-11-26 specification and
[reference sketch](https://areg06.github.io/UNI/meqenamaseri%20tesutyun/eskiz_review.png).
Dimensions are millimetres. X-Z is the front plane; Y is depth. Input/output are
on the right at X=0; the intermediate shaft is on the left at X=-200.

The native model is `model/Two-stage-gearbox.FCStd`. It retains the editable
definitions and kinematics. See `ASSUMPTIONS.txt` before lecturer approval and
`DELIVERY_STATUS.txt` for accepted/pending checks. The accepted
`model/Two-stage-gearbox.step` is a clean leaf-only assembly with 95 physical
solids, verified by fresh native import. The earlier export with duplicated
construction definitions is retained only as rejected evidence.

Open `Open-Gearbox.FCMacro` in FreeCAD and execute it so the feature proxies are
available before opening the model. The delivery includes their Python sources.
On this machine they are also available through AeroWorkbench's source checkout.
Opening the FCStd alone preserves cached geometry, but recomputing its custom
features needs those sources. No gear addon needs to be installed: profiles use
FreeCAD's bundled PartDesign `fcgear` implementation.

Edit the named `ParametricDefinitions` objects for teeth, normal module, pressure
angle, helix angle/hand, face width, bore, centre plane and root fillet coefficient.
Each shaft has an editable meridian station list and a native 360-degree
`Part::Revolution`. Gear and shaft instances are separate named components.
Housing wall/cover/clearance values are in `HousingParameters`. Bearing definitions
contain catalogue envelopes, contact-angle and opposed contact-direction fields.
`Motion.InputDegrees` is the single motion input. Recompute after editing.

The motion expressions are `theta2 = -theta1*37/156` and
`theta3 = -theta2*33/127`. All four gears use the same driver as their shaft.
At each stage centre plane, tooth-centre/space-centre phasing is set for the
stated tooth counts and axis ordering. Stage I converts normal module and pressure
angle into transverse values; addendum/dedendum remain based on normal module.

The involute profiles use the installed native high-precision split Bezier
implementation, including root fillets. Helical faces use OCCT fixed-Z-binormal
sweeps with a large construction-guide radius to control angular fitting error.
They are BRep solids rather than polygon teeth or a stack of discs.

The review images are in `views/01-front-orthographic.png`,
`views/02-isometric-cutaway.png` and `views/03-exploded-assembly.png`. They are
depth-buffered orthographic renders of actual native CAD tessellation, distinct
from native GUI/CUA observations. Front looks along +Y, so X increases to the
right and Z upward. Isometric cutaway removes the front and top covers. Exploded
offsets are for inspection only. Terra verified the cached native part viewer,
modern whole-mechanism preview and animation. Editing the full parametric graph
in the GUI remains untested; bundled-source editing/recompute passed in a fresh
isolated native console process.

Acceptance receipts under `evidence/` distinguish analytic checks, actual native
BRep/API checks, sampled gear-contact checks and separate Terra UI observations.
Historical failed/blocked attempts are retained. Final acceptance must identify
the final file hashes rather than treating every historical receipt as current.
Static interference uses broad-phase separation, exact cylindrical/cavity
containment proofs and BRep common volume for the remaining pairs. Gear contact
uses the actual cached BRep clipped to the intersection of both bounding boxes;
this contains every possible common point and avoids full-wheel boolean costs.

Focused checks and regeneration, from the repository root:

```sh
.venv/bin/python -B -m unittest discover -s tests -p test_gearbox.py -v
.venv/bin/python -B scripts/run_gearbox_native.py create NEW_RUN
.venv/bin/python -B scripts/run_gearbox_native.py validate NEW_RUN_2
.venv/bin/python -B scripts/run_gearbox_native.py contact NEW_RUN_3 --series
.venv/bin/python -B scripts/run_gearbox_native.py export NEW_RUN_4
```

Use fresh run names. Native runners retain the project's normal-memory admission,
1 GB sampled-memory stop and one-heavy-worker policy. No publication, purchase,
design upload or manufacturing is included.
# Printed full-size derivative

The separate `print-kit-v1/` directory contains the printed-bushing/pin prototype.
Start with `Two-stage-gearbox-FIRST-FIT-BATCH.zip` (36 pieces, 30 mesh designs).
The complete `Two-stage-gearbox-FULL-SIZE-PRINT-KIT-v1.zip` includes
native CAD, source, all 110 STL/3MF designs, BOM and the illustrated guide.
STL/3MF are alternative formats; quantities come from the CSV, in millimetres
at 100% size. All 992 current-geometry static collision candidates pass with
zero measured common volume. Native alignment, shaft-end gap and portable
bushing edit/undo/redo checks pass. The 572-piece remainder follows physical
fit approval; no physical print or fit is claimed. See `print-kit-v1/VALIDATION.json`.
The original Steel 45 engineering assembly remains unchanged.
