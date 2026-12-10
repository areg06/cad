PRIVATE JET TURBOFAN EDUCATIONAL ASSEMBLY KIT
Revision 1 - PRIVATE_JET01 - 2026-11-20

LATEST PRINTER RELEASE: all-plastic-v3/Aviation-Institute-PRINT-PACK-v3.zip
is also on the Desktop. Its included23-page illustrated PDF gives all138design
quantities,11assembly steps,19rotor recipes and170pin/keeper joint assignments.
A separate PDF copy is on the Desktop. Current size stays725.5mm long.
Print StageA73pieces first; StageB728follows physical fit approval.

ALL-PLASTIC REVISION3: digital model and supplier package are ready under
all-plastic-v3/README.md.780assembly pieces+21coupons; no purchased metal hardware.
The existing live project now contains V3, installed at actual normal memory1
with the same document, project metadata and terminal/Codex processes. Open
all-plastic-v3/model/All-Plastic-assembly.FCStd. V3 has340printed pin/keeper
pieces, coloured magenta; V2 purchased screws were listed separately and absent
from CAD. Earlier packages and a working V2 saveCopy remain preserved.

HISTORICAL PROJECT UPDATE 2026-11-21: axial institute revision2 previously
occupied the same project with434 separate pieces. Its files and package remain
under axial-institute-v2/. The status/history below describes revision1.

STATUS: PASS for native project installation, separate parts, visual animation
and digitally verified STL/3MF delivery. Earlier memory-pressure refusals below
are retained history. The current project is populated and saved.
Physical fit, strength and wear are PENDING. Start with the seven fit samples.
Use Private-Jet-Trainer-PRINT-KIT-v1.zip; the earlier DESIGN-DRAFT is historical.
Optional STEP accuracy failed, so STEP is excluded from the supplier package.

The exact target is AeroWorkbenchProject1, terminal context
262586b5-cca1-45ac-83e8-d21ad9dbdf25. It now contains 128 separate physical objects
and is saved as model/Private-Jet-Trainer-assembly.FCStd. The original blank project
is preserved beside it. Native checks confirm the same document, project metadata,
terminal identity and original shell/Codex processes. Other documents are preserved;
no document/terminal redirection or host restart.

USE THE ASSEMBLED PROJECT
Open model/Private-Jet-Trainer-assembly.FCStd in AeroWorkbench. Components contains
individual named parts; Fan is expanded. Use the eye controls, selection and
Isolate to inspect one piece. Exploded view separates parts; Reassemble restores
their assembled display positions. Several upper case halves start hidden so
the internal engine remains visible in its assembled coordinates.

Click Animate or Start animation in Inspector > Motion. The fan, booster and both
LP turbines share one shaft. Select an HP part (for example the centrifugal
impeller) to turn the independent HP shaft, impeller, slinger and HPT. Stationary
vanes, bearings and cases stay fixed. Uncheck Move connected parts, select a part,
choose X/Y/Z and change Turn to inspect that one part independently. Pause stops
the preview; Reset pose removes its visual turns. Preview default is 6 RPM and
automatically pauses at warning memory pressure. This is visual kinematics only.
Airflow analysis is unavailable for this kit. Animation never changes CAD
placements or creates a powered-engine capability.

DESIGN
Original 330 mm hand-turned trainer, 160 mm fan, 208 mm maximum case-lug span.
FJ44-1A-inspired business-jet architecture: fan, one axial booster, centrifugal
compressor, folded annular combustor, one HP turbine and two LP turbine stages.
The concentric LP and HP shafts connect the appropriate rotors independently.

44 unique designs / 128 assembly pieces + 5 fit-test pieces = 133 printed pieces.
64 individual axial rotor blades, 5 discs, 10 blade-retaining rings. Separate
impeller, three shaft pieces, collars, spinner, casing halves, stationary vane/
bearing half-rings, combustor halves, fuel-slinger teaching ring and two cradles.
Each component is a separate native object and each export contains one piece.
There is no single fused engine or print-in-place mechanism in the supplier kit.

Detachable fan/booster blades are a teaching adaptation; production integrated
construction is not reproduced. The impeller and individual stator half-rings
retain integral vanes. Blade counts/profiles, dimensions, fittings, plain bearings,
case splits and supports are original educational choices, not production data.
No operating engine, fuel, ignition, compressed-air or powered rotor is specified.

57 screws plus 57 M3 nuts are purchased separately: 114 metal items.
Exact details, individual counts and the six hardware lines are in the print kit.
Assumed PETG FDM baseline, .4 mm nozzle, .2 mm layers, 220x220x250 mm build volume.
No actual printer, measured fit, strength, wear, balance or physical operation data.

FILES
  Private-Jet-Trainer-PRINT-KIT-v1.zip - sendable local staged-print supplier pack
  print-company-v1/PRINT_ORDER.txt - every exact detail/quantity and Stage A/B counts
  print-company-v1/Private-Jet-Trainer-Print-and-Assembly.pdf - seven-page final brief
  print-company-v1/STL and 3MF - 44 individual alternatives in each format
  print-company-v1/HARDWARE.txt, ASSEMBLY.txt, FIT_MEASUREMENTS.txt - working guides
  print-company-v1/kit-manifest.json, SHA256SUMS.txt - checks and file hashes
  model/Private-Jet-Trainer-accepted-assembly.FCStd - 128 separate native objects
  model/Private-Jet-Trainer-assembly.FCStd - current saved live project, same chat
  model/empty-AeroWorkbenchProject1-before-private-jet.FCStd - original blank backup
  model/Private-Jet-Trainer-unique-print-parts.FCStd - 44 named individual designs
  evidence/native-10 - accepted actual console solids/mesh/intersection/reopen run
  evidence/install-result.json - successful exact-target native GUI installation
  evidence/assemble-in-project.json - same document/metadata/PTY preservation
  evidence/assembled-project-ui.json - native part selection/isolation/explode checks
  evidence/animation-native.json - actual Coin/controls/timer and save checks
  design-plan.json - host-independent candidate definition, counts and sources
  design-draft/DRAFT-PRINT-ORDER.txt - each exact P number/count and future filename
  design-draft/DRAFT-ASSEMBLY.txt - candidate student assembly sequence
  design-draft/Private-Jet-Trainer-DRAFT-Print-and-Assembly.pdf - seven-page brief
  Private-Jet-Trainer-DESIGN-DRAFT.zip - historical planning bundle, superseded
  evidence/native-01/result.json - actual refused native attempt at pressure2
  evidence/project-probe.json - exact native project/API binding observation
  evidence/software-checks.json - focused portable/static and PDF/archive checks

REPRODUCTION / REMAINING WORK
  .venv/bin/python -B scripts/build_private_jet_kit.py --prepare
  .venv/bin/python -B scripts/run_private_jet_native.py NEW_RUN_NAME
  tmp/printer-package/pdf-venv/bin/python -B scripts/build_private_jet_delivery.py

Use the installed initialized FreeCAD console, not a direct Python extension
import. run_private_jet_native.py uses the established private configuration,
bytecode bootstrap and external monitor. It launches only at pressure1(normal),
keeps the existing single-heavy-worker lease, samples memory/pressure and stops
the owned process/group on pressure change, 1 GiB memory or 120 second timeout.
The native code also checkpoints between CAD calls. These are sampled stops,
not OS memory caps or a claim about unseen instantaneous peaks.

Native-10 PASS: 44 unique valid solids, 128 separate assembled printed pieces,
88 STL/3MF files with closed/manifold/oriented single components; build-envelope,
bounds and volume comparisons pass. Mesh coordinates use a .001 mm grid to avoid
the installed 3MF writer's numerical seam collapse; maximum relative mesh volume
error is .00590801 (below the registered 1% check). General mesh self-intersection
analysis is UNRUN. Five repeated-interface proofs report zero common/outside-sector
volume. AABB, construction-derived radial exclusions, repeated-interface proofs
and 97 remaining exact common checks find no printed-part solid intersections.
This is the nominal assembly, not a continuous motion/fastener/physical fit proof.

Native save/reopen passes in the same isolated console process. Separate fresh-
process reopen tooling exists but is UNRUN; do not promote it to PASS.
Physical prints, shaft/root/nut fits and student assembly must be checked separately.
Installation preserved the blank document with saveCopy and checked the exact
terminal/project/revision. It proceeded only at actual normal1. Earlier attempts
stopped before merge and remain preserved alongside the successful receipt.

Native run measured 33.632 s outer monitor / 33.380 s native phase, pressure1
throughout, maximum sampled RSS 421,904,384 bytes; owned worker/group absent.
Failures remain under native-01 through native-09: initial warning2, direct Python
exit139, STEP volume mismatch, mesh seam degeneracy, two timeouts and a stator/lug
collision. The seat was recut after lug fusion and native-10 passes. STEP remains
excluded rather than loosening its accuracy check. See docs/progress.md.

Use the PDF's primary references. EASA IM.E.016 issue13 section III.2 defines the
selected stage architecture. Smithsonian describes the business-jet context and
integrated fan/compressor construction. NASA CR-2003-212466 is the reference for
the folded/radial combustor and slinger concept. Geometry is original. Prusa's
PETG guidance informs starting process choices only, not this model's validation.

No design upload, supplier message, purchase, publication or manufacturing command.
No numbered prompt follows42. Next optional checks are fresh-process reopening
under normal memory pressure and physical sample fits when printing is arranged.
The digital supplier pack is complete; physical sample approval is still required.

Historical live check: two installation refusals are preserved. A bounded GUI wait
records61actual pressure2samples over30.287s and never calls the installer. The
project remains empty with its terminal running. See evidence/deferred-install.json.

2026-11-21 screenshot follow-up: accepted CAD and supplier ZIP hashes/CRC still
pass. A fresh exact-target GUI retry records 60 warning2 samples over 30.100s and
does not call the installer. Same empty project and chat remain visible. See
evidence/resume-from-screenshot.json and screenshot-followup.json. The seven
Stage A pieces are five coupons plus two production shafts, reused in the kit.

2026-11-21 assembled-project and animation follow-up: installation, 128 native
single-solid objects, selection/isolation, Exploded/Reassemble and same chat pass.
Two shared Coin rotations drive74 LP and22 HP parts;32 stationary parts stay fixed.
Actual Qt animation advances21.812deg in0.714s at normal1; native UI separately
shows6RPM movement, Pause and Reset. Save during preview preserves physical shapes
and placements. Accepted source CAD and supplier ZIP hashes remain unchanged.
The current project is left assembled, reset, with Motion controls ready.

NEXT REVISION: user requests an aviation-institute model with a visible narrowing
compressor annulus and expanding turbine passage, and explicitly selects a
multi-stage axial teaching engine. Preserve this working FJ44-inspired revision1;
the next revision uses a separately labelled original axial teaching architecture.
