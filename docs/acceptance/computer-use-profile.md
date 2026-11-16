# Native UI test profile

The adopted FreeCAD 27.1.0dev / Qt 6.11.3 runtime has crashed in macOS
accessibilitySelectedChildren while Computer Use traversed host item views.
The default-layout failures remain recorded; this profile does not patch Qt or
establish general accessibility stability.

The exact release's
[MainWindow.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Gui/MainWindow.cpp)
implements Enabled controls for ComboView, TreeView and PropertyView. When false
at startup, their constructors are skipped. Closing their docks after native
accessibility traversal was unreliable. This profile prevents their creation
before the first traversal and uses viewport selection with the AeroWorkbench
parameter form. It also disables the Start page and autoloads AeroWorkbench.
These are ordinary application preferences. Accessibility and security settings
are unchanged, and vendor application files are untouched.

Run from the repository with the selected GUI host closed:

```sh
.venv/bin/python scripts/freecad_ui_profile.py prepare \
  --config "$HOME/Library/Preferences/FreeCAD/v27-1/user.cfg" \
  --state-dir tmp/ui-profile-run \
  --host-executable "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecad"
```

Use a fresh state directory for each run. The helper refuses a running host or
an existing state record. It preserves the original configuration bytes, hash
and mode under the ignored state directory before applying the temporary copy.
It changes no geometry or native documents. Keep this directory until restoration
has completed; its original preferences must not be committed or published.

Terra performs native Computer Use checks. Before creating geometry, confirm
the Model/tree/property item views are absent in both AX state and a raised
native screenshot. Use actual viewport selection and the real workbench
controls. Distinguish an accessibility crash, a capture-service error and a
product validation error; a transient tool error alone is not a crash report.
Record the test configuration with its evidence.

Pass `PYTHONDONTWRITEBYTECODE=1` directly to the owned native host process and
every bundled-Python child, or direct Python caches outside the app bundle.
Do not assume a shell variable is forwarded by LaunchServices. Verify the
vendor's strict deep signature before/after the session. Prompt31 found144
added bytecode caches; only the codesign-listed additions were preserved
outside the app, and strict verification then passed. No sealed resource,
signature or security setting was changed. See
[preservation evidence](../evidence/prompt31-final-preservation.json).

The later unlocked session used `open --env` rather than the requested direct
owned-process launch. Delivery was not verified inside FreeCAD;144 added caches
were generated again. Native UI observations passed, and only the listed cache
additions were quarantined before strict verification passed again. Do not infer
that `open --env` establishes cache suppression. Capture an owned PID and verify
the effective setting on future launches; preserve the actual seal result.

Prompt34 subsequently established that this FreeCAD build initializes Python
without applying environment options: direct delivery of that variable alone
also leaves the initial flag false. For the pinned host, prepare a fresh owned
launch-only userbase using `prepare_scoped_userbase` in
`scripts/check_assemblies.py`, then supply its path as PYTHONUSERBASE to the
direct owned process. Its fixed .pth enables the flag before later startup
imports. Require the observed initial flag, assembly_launch_v1 marker, actual
USER_SITE and delivered environment in the startup record. The hook is observed
effective in both actual console and GUI startups; it edits neither the vendor
bundle nor global user site. Pre-site import protection is not inferred. Still
check the strict vendor seal after safe closure; that final GUI check remains
pending while prompt34's Mac session is locked. See
[current GUI evidence](../evidence/prompt34-gui-01/initial-observation.json).

The unlocked34 continuation found that the direct raw host had no bundle ID and
no CUA inventory surface. `getApp` instead bound a default Start window with
unsafe item views. Do not call a possibly launching binder unless inventory and
actual process identity establish the intended surface. The second-window Quit
was issued before independent ownership verification; that failure is recorded,
with disabled Save/no save prompt observed and full document inventory unknown.
The original owned host later exited normally through a freshly revalidated
NSRunningApplication normal termination request, without forced signals.

After closing all matching hosts, closure checks found244 added bytecode files
and changed preferences. The exact listed additions were preserved outside the
bundle and the verified original preferences restored; strict seal and exact
preference hash/mode now PASS. The initial failure remains in
[recovery evidence](../evidence/prompt34-gui-01/baseline-recovery.json).
The next registered-app plan uses documented installed `open` arguments and the
scoped startup hook, but remains unexecuted at pressure2. Require observed correct
bundle registration, effective hook and safe profile before CUA model work.

Registered LaunchServices launch later succeeds in GUI04: actual bundle ID,
scoped initial flag/marker, zero startup docs, expected isolated config and safe
profile are observed before CUA binds. Use fresh owned work/profile paths with
the [audited launch structure](../evidence/prompt34-gui-04/launch-plan.json);
do not replay completed test paths or let getApp auto-launch a default host.
open-W owns the launcher lifetime rather than the LaunchServices GUI process
group; revalidate actual PID/start/arguments/bootstrap identity for normal Quit.

When a just-launched known-empty host observes pressure2, stop model work and
retain it idle until actualnormal1 rather than repeat startup allocations.
The accepted GUI04 stays atnormal1 for model work. Actual rendering, panel mass,
save/reopen, hidden-view persistence and fresh creation pass. Its single added
ASCII cache is retained outside the bundle and strict seal0 restored after Quit;
creating process unknown. Effective site hook does not establish pre-site or
other-process cache suppression. No sealed resource, signature or security
setting is modified. See [final preservation](../evidence/prompt34-final-preservation.json).

Close generated documents, discard their test changes and quit the host. Then:

```sh
.venv/bin/python scripts/freecad_ui_profile.py restore \
  --config "$HOME/Library/Preferences/FreeCAD/v27-1/user.cfg" \
  --state-dir tmp/ui-profile-run \
  --host-executable "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecad"
```

Restoration checks the original backup hash, writes its exact bytes/mode
atomically and verifies the result before clearing the active state. Host
changes made during the temporary session are deliberately discarded. A corrupt
backup or different configuration path refuses restoration without changing
the current file. Keep the backup and investigate such an error.

Three file/configuration tests verify exact restoration after a simulated host
rewrite, permission preservation, corrupt-backup refusal, malformed input and
reuse protection. They are not native CAD/UI tests. A live running-host attempt
also refused before creating a new profile. Current bounded native observations
are in [prompt09 startup-profile evidence](../evidence/prompt09-startup-profile-gui.json).
The profile is a test configuration, not a replacement host or a default-layout
fix. Follow [progress](../progress.md) for the actual acceptance result.
