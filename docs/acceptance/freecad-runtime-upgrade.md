# Utility 44/45: investigate the macOS GUI failure

Date: 2026-11-14. Status: PASS for developer adoption; production packaging deferred.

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
  build, not a stable release. Actual FreeCAD 27.1.0dev build 20261110,
  Python 3.13.18, Qt/PySide 6.11.3, native arm64 were observed locally.
- Asset size 600,789,675 bytes; published SHA-256
  `324bb8d854cb1a2eda03c77b1937fb8b649f85420c993b74b4fecc852ec7f1d3`.
  [Official asset](https://github.com/FreeCAD/FreeCAD/releases/tag/weekly-2026.11.11).
- Downloaded/installed into ignored project `tmp/` for evaluation, then moved the
  tested bundle to `~/Applications/FreeCAD-weekly-2026.11.11.app`. Preserve the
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

## Results

All six checks above completed for this project's current scope. Evidence:

- [Image/signature/install](../evidence/prompt45-candidate-install.json): official
  size/hash and original signature pass. Post-GUI signature check found 263 added
  runtime-generated `.pyc` files, no changed vendor resource. Preserved those in
  ignored `tmp/dependencies/candidate-generated-bytecode/`, then deep/strict
  signature passed again at the adopted path. CLI checks use
  `PYTHONDONTWRITEBYTECODE=1`; normal GUI launches may regenerate caches.
- [Core tests](../evidence/prompt45-candidate-core-tests.json): all 14 pass on
  embedded Python 3.13.18, repeated after the document-panel fix.
- [Baseline](../evidence/prompt45-baseline-compatibility.json) and
  [candidate](../evidence/prompt45-candidate-compatibility.json): unchanged
  600/4000 mm3 known answers, 1e-8 mm3 volume tolerance, 1e-9 mm dimensions;
  baseline FCStd reopen preserves exact project JSON and stable UUID. New sample
  creation also passes. GUI migration copied settings into separate v27-1;
  stable v1-1 settings and developer link remain intact.
- [Native GUI](../evidence/prompt04-gui-acceptance.json): full prompt 04 sequence,
  including ten activation cycles after fixing stale panel text on close,
  selection clear, dock lifecycle, restart and removal/reinstall passes. No
  candidate native crash observed in the bounded sequence.
- Installed Draft/Test source confirms observer APIs; existing workbench/shape
  APIs are exercised live. [Dependency register](../dependencies.md) records
  inspected Python license and sparse PySide version-only metadata. Exact full
  redistributed notices remain a prompt 41 requirement.
- Measured no-document snapshot after ten cycles: 309120 KiB RSS (~302 MiB),
  CPU 1.3%, disk available 5.9 GiB. No peak benchmark or solver/export capability
  is claimed; those integrations do not exist yet.

Adopt this weekly only for continued development. Stable 1.1.4 remains available
for rollback, with the known native accessibility failure documented above.
No schema or saved user-design migration was performed. Prompt 04 is PASS;
prompt 05 is next eligible.
