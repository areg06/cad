# Continue model edits from the app terminal

## Current revision3 — 2026-11-19

This section supersedes the historical revision2 inventory/model details below.
User approved reducing metal and requested visible bearings. The new native
model is projects/coursework-variant1/print-kit-v2/low-metal-v3/Variant1-assembly.FCStd.
It has38components:26printed and12metal (six M4 screws/six nuts),15unique print
designs including three coupons. Six raised teal collars and sleeves are actual
printed plain-bearing parts; no ball bearings or decorative rolling elements.
Printed lower washers/collars replace nine metal washers. A printed dovetail
stop with two squeeze-release hooks replaces all four M3 end-stop parts.
Fixed D, rigid50deg V, dimensions and source motion are unchanged.

The modern UI is active. Original unsaved v2 document stays open and its
saveCopy backup/state receipt is in low-metal-v3/evidence/live-before.*.
All native/mesh/UI digital checks are documented in docs/progress.md under
MECHANISM03 and low-metal-v3/evidence. Same-host reopen is tested; fresh-process
reopen is deliberately unrun to preserve the FreeCAD-owned terminal. No host
or terminal restart. Physical fit, latch force/life and wear remain PENDING.
English/Armenian guides and revised3MF/STEP/native files are beside the model.
Older UNI revision2 delivery is unchanged. Do not close the host, upload designs,
purchase or manufacture without instruction. Check actual open/unsaved state
again before further changes. No numbered prompt follows42.

## Historical revision2 handoff

The user wants to discuss and perform subsequent edits in Codex running in
AeroWorkbench's real terminal, rather than in the separate desktop chat.
Read the repository AGENTS.md and the latest progress/decisions records.
The numbered playbook ends at42 and is complete; wait for the user's next edit.

The last verified active model is
`projects/coursework-variant1/print-kit-v2/Variant1-assembly.FCStd`.
The app's terminal confirmed this model's directory and label at handoff.
Check the actual open/saved state before making changes; the saved file does
not establish whether the user has unsaved native edits.

## Current model

- Source: Desktop/UNI/kursayin ashxatanq/Variant1/bacatrutyun.html and its
  source/model.py. Original UNI inputs are preserved. Captured source constants,
  hashes and reference poses are in `source-reference.json` beside this file.
- Six-link hand-operated teaching model at35% real scale: source link1 AB,
  link2 BC, link3 CDE, link4 EF, link5 slider F, plus ground.
- Corrected CDE is one rigid V-shaped part, with NO C-E crossbar. CD/DE retain
  their50deg relative angle. D is fixed in position and the lever pivots about D.
  An optional earlier question about fully locking it to ground was unanswered;
  follow the actual source animation unless the user explicitly changes that.
-42assembly pieces,17printed pieces,12unique print designs including two fit
  coupons. The revision2 delivery is `3D-print-kit-v2` under the UNI Variant1
  folder. The earlier triangular-brace kit is preserved historical output.
- PETG,220x220x250mm bed,0.4mm nozzle/0.2mm layers are declared defaults. Physical
  print/fit checks are unrun. This is not designed for the coursework's210RPM or
  working forces. Do not launch manufacturing, purchases, publication or uploads.

## Implementation and evidence

- `src/aeroworkbench/domain/coursework_mechanism.py`: independent position solver.
- `src/aeroworkbench/adapters/freecad/coursework_mechanism.py`: actual printable
  solids, native document factory, print orientation and sampled collisions.
- `src/aeroworkbench/adapters/freecad/coursework_motion.py`: transient linked
  preview embedded in the modern Inspector. Keep AeroWorkbench active; do not
  switch to PartWorkbench for the user-facing workflow.
- `scripts/open_coursework_mechanism.py` delegates to the normal modern launcher.
- `scripts/check_coursework_mechanism.py` checks real geometry/export/reopen;
  `scripts/check_coursework_motion.py` checks actual modern UI/motion/reopen.
- Latest portable suite:538PASS. Native digital geometry, fixed-D/rigid-arm
  motion,42-component navigation, header Animate/Explode and document lifecycle
  passed. Receipts: docs/evidence/mechanism02 and mechanism-ui03.

## Working safely in this terminal session

This is a normal interactive Codex session with repository access. Its context
is this handoff, not the full desktop chat transcript. Do not claim it has
automatically inherited that conversation or acquired unsupported live tools.

The existing wing/engine MCP editing tools require a managed AeroProject. This
native CourseworkMechanism is not that project type. Do not call wing tools to
edit it or present an unsupported tool call as a successful mechanism edit.
Use the source workflow and implement/validate an appropriate bounded GUI-thread
refresh if a requested change needs live rebuilding. Discuss any missing native
capability here in the terminal. Keep the user's changes and actual evidence.

The Codex process is inside the FreeCAD-owned PTY: quitting/restarting FreeCAD
can terminate this conversation. Do not close the host or kill its terminal as
a routine reload step. Preserve native unsaved work and keep the modern UI.
Run one heavy worker at a time; do not start a second heavy CAD host alongside
the open GUI. Follow the repository's resource and native transaction rules.

If the user has already asked for an edit in this terminal conversation, read
this context and continue with that request. Otherwise briefly acknowledge
readiness and wait. The handoff itself does not request a geometry change.
