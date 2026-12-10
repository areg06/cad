# Aviation institute axial teaching engine — revision 2

A new [all-plastic revision3](../all-plastic-v3/README.md) has completed digital
acceptance and is now installed in the same project at actual normal memory 1.
This revision2 and a working saveCopy remain preserved. V2's purchased screws
are listed separately and are absent from its CAD geometry; V3 models its
340 printed pin/keeper pieces individually.

This preserved AeroWorkbench revision contains an assembly with **434
separate physical parts**, including **252 individual rotor blades**. This is an
original CFM56-style teaching model with one fan, four LPC, nine HPC, one HPT and
four LPT stages. The earlier FJ44-inspired model remains preserved in revision 1.

The compressor annulus contracts, the combustor widens, the turbine annulus
expands, and four added nozzle quarters form the final converging outer tailpipe.
Nominal compressor exit/inlet annulus area is 0.338; turbine exit/inlet area is
1.883. These are geometric area ratios, not pressure ratios. Rotor work causes
compression; the narrowing passage accommodates the increasing density.

## Open and inspect

- [Current project](model/Axial-Institute-assembly.FCStd) retains the original
  document/project metadata and its embedded terminal session.
- [Accepted standalone assembly](model/Axial-Institute-accepted-assembly.FCStd)
  is the independently reopened CAD source for this revision.
- [Preserved revision 1](model/Private-Jet-v1-before-institute.FCStd) is the
  saveCopy made immediately before replacing the project's engine.
- [Local supplier ZIP](Axial-Institute-PRINT-KIT-v2.zip) is also copied to the
  Desktop with the same name. Nothing has been sent to a supplier.

Components lists individual parts beneath one assembly. Select/Isolate a piece,
or use Exploded view and Reassemble. Engine anatomy offers Cutaway, Complete
casing, a 19-stage table and Animate air path. Selecting a stage highlights its
actual rotor disc. The table uses explicit readable colours under macOS dark
appearance.

Motion turns the connected LP set (fan, four LPC and four LPT rows), or the
independent HP set after selecting an HPC/HPT part. Uncheck Move connected parts
to rotate one selected part around X, Y or Z. Pause and Reset pose remove the
visual movement. These previews preserve physical CAD placements. Playback
automatically pauses at warning memory pressure. Actual revision-2 timer
acceptance is recorded separately from manual controls below.

Air paths, particle movement and pressure trends are **qualitative teaching
illustrations**. No CFD pressure, temperature, mass flow, useful thrust or
performance has been computed. The blade/duct screening uses measured CAD
sections and explicitly assumed conditions, not a flow solution.

## Prototype printing and assembly

The supplier package contains 99 unique print designs in both STL and 3MF. The
formats are alternatives. PRINT_ORDER.csv specifies **434 assembly pieces plus
four fit coupons = 438 shipped printed pieces**.

Print Stage A first: 24 pieces, consisting of 20 production samples and four
coupons. After actual fit approval, print the remaining 414 pieces and reuse the
20 accepted production samples. Return separate labelled bags. The four-page
teaching/assembly guide is inside the ZIP and under output/pdf in the repository.

Bounded starting process: FDM PETG, 0.4 mm nozzle, 0.2 mm layers and an assumed
220 × 220 × 250 mm build envelope. Orientations are supplied; supports/brims still
need actual slicer inspection. Hardware lengths, heads, nuts, thread retention
and accessible clearances are a **provisional fit plan**. Physical fits, printed
strength, wear and rotation remain PENDING. Approve samples before the full run.

This physical revision is hand turned. The inherited geometry specification
retains legacy motor/belt fields for source compatibility; no motor, belt,
reduction or operating-speed rating is assigned to this revision. The former
driven pulley is an LP handwheel. Digital animation speed is a preview control.

## Evidence and provenance

Native FreeCAD 27.1.0 / Python 3.13.18 / Qt 6.11.3 arm64 was used. Construction
reuses 430 immutable source parts and their exact placements from the validated
CFM56-5B kit. Three motor-only components are excluded. Four CoreNozzle quarters
are new. The organizer has no duplicate whole-engine Shape; every physical leaf
is a separate native solid.

- Native construction and 16 exact added-nozzle interface checks: PASS,
  [native-06](evidence/native-06/result.json).
- Fresh-process reopen: PASS, 434 valid closed positive single solids; 430 reused
  objects match source volumes, world vertices and bounds,
  [native-07](evidence/native-07/result.json).
- Same-project installation and native UI observation: PASS,
  [installation](evidence/install-project.json). Original terminal identity and
  shell/Codex PIDs are preserved. No other app was closed or restarted.
- Manual native controls: PASS, single-part selection/isolation, X/Y/Z rotation,
  434 transient explode nodes and Reassemble, stage selection, casing controls,
  104 illustrative paths and 208 markers, manual phase update and cleanup.
  Saved shapes/placements and the original chat remain intact. See the
  [native control receipt](evidence/manual-controls-airflow-native.json).
  Terra observes the actual live blue intake/cyan bypass/orange core overlay.
- Saved project ZIP/XML: PASS, 434 typed physical objects; their part quantities
  independently match PRINT_ORDER.csv. The immediate v1 backup has 128 parts.
  [Saved-file receipt](evidence/saved-project-files.json) is distinct from the
  accepted source's fresh-process native reopening.
- Mesh checks: PASS for all 99 STL/3MF designs, quantities, alternative-format
  bounds and volumes, [mesh receipt](evidence/delivery-mesh-checks.json).
  General mesh self-intersection and physical fit are not established.
- Supplier archive integrity: PASS, 206 files and verified archived bytes,
  [delivery receipt](evidence/delivery-package.json).
- Portable/synthetic tests: PASS, 35 focused tests; Ruff and Python 3.10 grammar
  pass. The full suite was not rerun,
  [portable receipt](evidence/portable-checks.json).
- Actual timer playback: BLOCKED. The first check reaches manual independent
  LP/HP rotations, but pressure changes to warning2 before timer admission.
  A bounded retry records 60 warning2 readings over 30.067 seconds and never
  starts a retry. Existing pressure guards are unchanged. See
  [initial check](evidence/animation-airflow-native-initial-refusal.json) and
  [bounded admission](evidence/animation-retry-admission.json).

The primary teaching references and immutable source hashes are in
[design-plan.json](design-plan.json). FAA Powerplant chapter 1, UK AP3456 volume 3
and NASA compressor/turbine thermodynamics inform the explanation. The geometry
does not reproduce OEM manufacturing data or establish an operating engine.

No publication, upload, purchase or physical manufacturing was performed. No
numbered playbook prompt follows 42. Remaining acceptance work is the guarded
revision-2 timer demonstration at actual normal memory, then physical sample
checks when printing is arranged.
