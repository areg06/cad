# Utility 44/45: investigate the macOS GUI failure

Date: 2026-11-14. Status: PENDING candidate evaluation.

## Observed problem

Computer Use access became available on continuation. In the actual FreeCAD GUI,
AeroWorkbench loaded, displayed correct empty-project/host information, created
a visible sample block, and displayed the selected block's stable UUID. During
the subsequent selection-clear check, the process terminated. The macOS report
shows a main-thread EXC_BAD_ACCESS/SIGSEGV with `objc_release`, NSArray release
and `QMacAccessibilityElement dealloc` in `libqcocoa.dylib`.

See [sanitized local evidence](../evidence/prompt04-gui-crash.json). The complete
system crash report is kept outside the repository; no incident/device UUIDs,
serial numbers or unrelated diagnostics were copied.

The local signature matches reports in
[FreeCAD #34140](https://github.com/FreeCAD/FreeCAD/issues/34140) and
[#30720](https://github.com/FreeCAD/FreeCAD/issues/30720). This relationship is an
inference from matching versions and frames, not a new proven root-cause finding.
A November 12 comment on #34140 reports successful testing of the November 11
weekly build with Qt 6.11.3 under accessibility clients. That report motivates
the candidate; it does not establish compatibility on this Mac.

## Isolated candidate and rollback

- Baseline: official FreeCAD 1.1.4, embedded Python 3.11.14 and Qt/PySide 6.8.3.
  Its headless checks pass; native GUI automation proved unstable here.
- Candidate: official `weekly-2026.11.11` macOS15-arm64 image. It is a development
  build, not a stable release. Expected FreeCAD 27.1.0 / Qt 6.11.3 based on the
  issue report; actual installed runtime and API inspection are still pending.
- Asset size 600,789,675 bytes; published SHA-256
  `324bb8d854cb1a2eda03c77b1937fb8b649f85420c993b74b4fecc852ec7f1d3`.
  [Official asset](https://github.com/FreeCAD/FreeCAD/releases/tag/weekly-2026.11.11).
- Download/install into ignored project `tmp/` for evaluation. Preserve the
  stable app and its original source/developer link. Do not modify Qt in either
  bundle or change global Python. Use one geometry/GUI workload at a time.
- Code/evidence branch: `fix/freecad-macos-accessibility`; baseline checkpoint:
  `96c67ba` on `main`. Existing project JSON fixtures remain version 1.
- Rollback: close the candidate, use `~/Applications/FreeCAD.app`, and restore
  its developer symlink with the existing installer if needed. Source changes
  are reviewable on the branch; no schema migration or saved design conversion
  has been performed.

## Required evidence before adoption

1. Match official image size/hash and verify the copied app signature.
2. Inspect actual Python, Qt/PySide, native architecture, host API conventions
   and bundled license metadata. Record changes in the dependency register.
3. Run existing core tests under the candidate's Python. Keep all existing
   numeric tolerances and expected results.
4. Run the existing 600 mm3 box and 4000 mm3 workbench backend checks with
   isolated configuration, plus actual host path discovery and reversible install.
5. Complete prompt 04's native GUI checks, including selection, dock lifecycle,
   ten workbench activation cycles and restart. Compare with the baseline crash.
6. Record measured resource use and any unsupported/untested behavior. There are
   no export/solver benchmarks yet at this stage; do not invent those results.

The candidate is not adopted while these checks are pending. Prompt 04 remains
blocked, and prompt 05 has not started.
