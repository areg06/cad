

## 2026-11-19 — MECHANISM03: reduced metal and visible printed bearings

**PASS (requested digital change):** User approves the proposed reduction from25
to12metal pieces and asks for visible bearings. A displayed optional choice
distinguishes printed collars from added metal ball bearings; no selection is
received. After displaying the choice again on request and allowing time to
reply, proceed with the stated printed-collar default, consistent with fewer
metal parts. These are actual printed plain-bearing sleeves/thrust collars,
never represented as rolling-element bearings.

Terra binds the actual weekly app by bundle path (the stable app shares its
bundle ID). Native saveCopy preserves the live v2 document before changing the
view: evidence/live-before.FCStd, ZIP valid; original path/Modified=true retained.
Exact BRep comparison of all42live components with v2 source passes, so no
unrecorded native geometry edits are discarded. Original document stays open.
No host/terminal restart, extra heavy host, global preference change or other
application termination is performed.

Revision3 is saved separately under
projects/coursework-variant1/print-kit-v2/low-metal-v3. All original revision2
top-level files remain intact. It contains38assembly pieces:26printed and12metal
(six M4 screws, six regular M4 nuts). Replace nine metal washers with three
printed lower washers plus six13.6mm-OD stepped teal bearing collars. The1mm nut
seat, original sleeves/clearances and screw engagement remain unchanged. Replace
the four M3 end-stop pieces with a single printed dovetail sliding stop with
two side-release hooks. Keep fixed D, rigid50deg open V and source kinematics.
The two latch arms share the inverted print bed face; a dedicated small track/
catch coupon permits fit/retention checks without a full base print.

**PASS (actual native GUI-thread geometry/export):** Final prepare11.451s;
host cumulative sampled peak RSS474890240B (not isolated task peak). All print
solids valid/closed/single/positive-volume.72poses at5deg,561exact BRep overlap
checks find none>1e-5mm3.101slider insertion samples,53pressed-stop slide samples
and21launch-pocket top-drop samples pass. Rigid lifting/withdrawal intersect the
retention features as intended. Linear1.2mm pressed-arm envelope is geometric,
not an elastic/force/fatigue analysis. All15independent3MF designs pass actual
file parse/closed/manifold/orientation/bed checks;15STEP counterparts export.
Both native documents close/reopen in the SAME running host with unchanged
geometry/placements. Fresh-process reopening is explicitly UNRUN to preserve
the FreeCAD-owned PTY; mesh self-intersection and continuous sweep remain unrun.

**PASS (native modern UI/API):**38components; six actual2.4mm-high teal printed
collars. Linked0/90/180/270angles, slider, fixedD/rigidV transform mapping,
Explode/Reassemble, Reset and unchanged saved placements pass. UI4.879s, host
cumulative peak RSS488718336B. Terra visually observes modern UI,38components,
six raised teal collars and two latch arms. Latch engagement is not measured by
the visual observation. Native viewport PNGs are labelled renders, not CUA
screenshots. Source updates are limited to the versioned generator, bearing/
explode presentation and normal coursework launch target. Existing v2 generator
calls remain reproducible through low_metal=False; v3 is an explicit opt-in.

**PASS (portable/static):**5domain tests and7workspace tests. Ruff and Python3.10
grammar checks pass for changed/staged code. The previous538-test suite is not
claimed rerun. English/Armenian v3 guides,15mesh/STEP pairs, native assembly/
print library, previews, manifest and adjacent Open-3D macro are provided.
Evidence is kept with the kit and indexed in docs/evidence/mechanism03.

**PENDING (physical):** printing, measured fits, actual fastener envelopes,
collar/washer creep or wear, latch elastic response, release/retention force,
fatigue and loaded operation. Digital clearance is not physical validation.
No purchase, printing, upload, publication, commit or push. Earlier external UNI
v2 delivery is intentionally unchanged. No numbered prompt follows42; next
eligible check is the fit coupons if the user chooses to print.
