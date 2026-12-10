# Workspace cleanup — 2026-11-19

Initial cleanup removed 11,259 files and 144 SDK symlinks: 2,212,405,438 logical
file bytes (2.21 GB / 2.06 GiB). This is the sum of deleted file lengths, not a
measurement of APFS physical space reclaimed.

- [Cleanup receipt](cleanup.json): deletion groups, reasons and retained replacements.
- [Per-file ledger](removed-files.csv.gz): compressed CSV with paths, sizes,
  SHA-256 hashes or symlink targets, and removal reasons.
- [Regenerated caches](regenerated-caches.csv.gz): 188 cache files cleared again
  after they reappeared during verification; 2,535,333 additional deleted bytes.
- [Preservation verification](preservation.json): comparison against the pre-cleanup
  file snapshot, with deliberate documentation edits excluded. No retained file
  is missing. 34,861 records are unchanged; a concurrent edit to
  `terminal_panel.py` was left intact and its before/current hashes recorded.
- [Portable test result](portable-tests.json): suite result after cleanup.
- [Sandbox attempt](portable-tests-sandbox.json): initial permission errors,
  superseded by the approved passing rerun.
- [Navigation checks](navigation.json): new links, launch targets and protected
  acceptance inputs.

The [intermediate verification](preservation-after-tests.json) detected caches
that had reappeared and the concurrent source change. The final preservation
receipt distinguishes exact snapshot comparison from retaining all files; it
does not claim the concurrent edit was made or validated by this cleanup.

Only ignored paths were selected. Candidates were checked against tracked files,
open files and mounted disk images before removal; their hashes, modes and
modification times were rechecked immediately before deletion. The terminal
library is loaded from `.deps/terminal-native` and resolves Qt through the
installed FreeCAD bundle; the removed SDK is build-only.

All CAD models, earlier revisions, source changes, unique reports, solver results,
historical acceptance inputs, vendor-cache quarantines and recovery backups are
retained. Installed runtimes, Python environments and active host state remain.
No app/session was restarted or sent input. No native GUI, solver or physical
manufacturing check is claimed by this filesystem cleanup.
