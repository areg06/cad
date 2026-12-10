# Embedded local terminal

Use [`scripts/cad_cli.py`](../scripts/cad_cli.py) through the live command bridge
for supported revision-tracked CAD edits from this shell. These edits share
native transactions/Undo and invalidate an overlapping assistant turn. See
[commands and conflict handling](concurrency.md).

Open **AeroWorkbench → Terminal**. Each open CAD document has its own terminal
and Codex chat; a new project's chat starts when its terminal is first shown.
The native QTermWidget2.5.0 widget runs `/bin/zsh -l -i` on its own real POSIX PTY.
It supports shell editing,
ANSI/VT screen behavior, fullscreen applications, resize, Ctrl-C and bounded
scrollback. This is independent of the assistant's app-server conversation.
The maintained Konsole-derived parser/widget handles terminal behavior; the
project's adapter does not implement an escape-sequence renderer.

The large right-side dock is labelled **Terminal · project name** and shares
native tabs with Inspector. Switching the active document restores its terminal,
including its running job, scrollback and unsent input. Background terminals are
hidden and remain running. Switching workbenches also preserves them. A project's
**Codex chat** button focuses its existing session; it starts Codex only when that
panel has no shell, so it never injects a command into an existing job.

The directory label shows the session's starting directory and active project's
directory separately. Saved projects start in their FCStd directory, passed as
structured native arguments, including spaces and quotes. An unsaved project
defaults to the source workspace and is labelled unsaved. End session before
choosing a different directory; Use project directory follows the current saved
document. Changing documents does not silently move or reinterpret a running shell.
Ordinary shell `cd` changes the shell directory; its prompt remains the source
for that current directory, while the label deliberately says “Session starts in”.

The native renderer accepts interactive keyboard input. A renderer-scoped Qt
event filter accepts ShortcutOverride and forwards key events through the public
QTermWidget interface so the CAD host's single-key shortcuts cannot consume
terminal characters. Other host widgets keep their normal shortcuts.
An additional accessible
**Terminal line input → Send line** route feeds the same PTY and appends Enter;
it is not a separate command runner or a read-only log. This helps macOS
accessibility automation enter complete lines. Use the renderer for ordinary
interactive cursor/function-key navigation. Ctrl-C sends the actual interrupt
character to the foreground terminal job. End session or dock Close sends HUP
only to process groups in the live owned shell's POSIX session, then releases the
native widget/PTY through its supported lifecycle. Unrelated processes are not
targeted. Closing or ending a panel affects only its own terminal; quitting
FreeCAD ends all terminals owned by the application.


## Discuss model edits here

The normal Terminal command supplies the selected document's label, model path,
working directory and units to the installed Codex CLI. Saved documents start
in their own directory; unsaved documents use the application source workspace.
Private context files live under `.aeroworkbench/project-terminals/`. Save As or
renaming updates that context while keeping the same conversation and running
shell. A running shell's directory changes only through its normal `cd` command.
The existing conversation was adopted in place without a host or PTY restart.

Projects are distinguished by open document identity, including documents with
the same label. Closing/reopening a document or restarting the application is
not automatic chat resumption; use ordinary Codex history when needed. Each
terminal is a separate PTY/conversation, not an operating-system sandbox. Agents
must recheck document binding/revision through supported CAD tools before edits;
the context file itself is not a live CAD binding token.

New Codex starts require normal memory pressure and use existing CLI
authentication and policy. Hidden sessions are preserved rather than stopped to
make room. If startup is deferred, use **Codex chat** again when resources permit.

For the optional repository-level coursework helper, start a shell and run:

```sh
cd /path/to/CAD
.venv/bin/python -B scripts/talk_edits.py
```

This uses the installed Codex CLI and existing login/configuration/approval
policy. It opens the repository as its working root and supplies the coursework
handoff path; it does not import the desktop chat transcript. The helper does
not bypass approval/sandbox/trust settings or modify authentication storage.
If Codex is already running in the terminal, keep that conversation and provide
`projects/coursework-variant1/TERMINAL_HANDOFF.md` as context instead of starting
another copy. The handoff states the current model/source/evidence and the
limits of the existing managed-project MCP tools for a native mechanism.

The terminal renderer has a260px minimum height. By user preference, the modern
workspace opens it as a large right-side pane, targeting680px width (minimum560px),
with Inspector available in the neighbouring tab. This avoids the earlier
three-row Codex display. Send line sends a
real Return (CR); LF was interpreted as a draft newline by the Codex TUI.
`freecad/open_edit_terminal.FCMacro` applies the sizing/submission bindings to an
already-running panel without restarting its shell or foreground jobs. Closing
or ending the terminal still ends its owned session, so do not use app restart
as a routine reload step while that session is doing work.

## Dependency decision and build

Selected maintained upstream: [LXQt QTermWidget2.5.0](https://github.com/lxqt/qtermwidget/tree/2.5.0),
released2026-11-03. The [public widget interface](https://github.com/lxqt/qtermwidget/blob/2.5.0/lib/qtermwidget.h)
was checked against the source and installed behavior. The actual development
host is Apple Silicon / FreeCAD27.1.0dev / Python3.13.18 / Qt/PySide6.11.3.

The first precompiled pyside6-qtermwidget0.6.6.11.2 arm64/cp313 candidate failed
actual load: it expects framework-style Qt6.11.2/abi3 libraries unavailable in
this conda-based host. Its package metadata also pins those exact versions.
Installing a second Qt/PySide runtime into FreeCAD was rejected as the integration
approach. Existing WebEngine Python stubs also fail actual import because
libQt6WebEngineWidgets.6.dylib is absent; no running WebEngine memory measurement
or success is claimed. The xterm/addon-fit fallback candidates remain unused.

Build the maintained C++ widget against matching6.11.3 public headers and the
actual host's Qt libraries/moc/uic. A narrow project-owned C ABI exposes widget
creation, shell setup, native dimensions, input and disposal. The already loaded
host shiboken wraps the returned QWidget pointer; no extra Python binding ABI is
introduced. Native acceptance confirms exactly one host QtCore image loaded.
No vendor library, application signature or global runtime path is modified.

Build inputs are pinned by SHA256: QTermWidget2.5.0 source and matching
conda-forge qt6-main6.11.3 arm64 SDK. The SDK supplies headers outside the app;
the output links FreeCAD's installed Qt. One compiler runs at a time. The
initial measured full build took24.16s, peak RSS257163264 bytes; this is compiler
RSS, not a system-wide memory guarantee. SDK extraction used275688592 file bytes.
Build-only CMake4.4.5 and zstandard0.25.0 are in the developer environment.

```sh
.venv/bin/python -m pip install cmake==4.4.5 zstandard==0.25.0
.venv/bin/python scripts/build_terminal.py \
  --host-resources /path/to/FreeCAD.app/Contents/Resources \
  --work-dir tmp/terminal-build
```

The script checks archive hashes/path and size boundaries, compiles serially,
copies resources/notices, and writes an optional local install under ignored
`.deps/terminal-native`. Restart FreeCAD after a rebuild. The loader verifies
binary/source hashes and exact tested Qt/architecture; changed host versions
require rebuild and renewed acceptance. This is local development installation,
not a redistributable package. Upstream licenses/notices and unresolved project
source licensing are recorded in the dependency register; distribution remains
a separate later gate.

## Bounds, state and checks

Scrollback is2000 lines, diagnostic snapshots at most256KiB, and each explicit
send at most64KiB. The accessible line field holds at most4096 characters. Raw
terminal streams, commands, environment values and auth text are not automatically
logged. Interactive shell history remains the user's normal shell configuration.
HOME and supported Codex authentication storage remain unchanged. Host-specific
Python/Qt/dyld paths are cleared only in the shell's child environment, with a
normal executable PATH; user login-shell setup can adjust its own environment.

The initial native widget/PTY spike observed RSS315179008→326811648 bytes and a
decreasing physical-footprint snapshot as startup settled. These are two brief
samples, not a precise per-widget physical cost. The more complete acceptance
includes scrollback, fullscreen vi and GUI layout; use its recorded before/after
RSS/physical-footprint values. There is no OS cap on arbitrary user shell jobs.

```sh
.venv/bin/python scripts/check_terminal.py \
  --host /path/to/FreeCAD.app/Contents/Resources/bin/freecad \
  --work-dir tmp/prompt17/new-unused-run \
  --evidence docs/evidence/prompt17-live-terminal.json
```

Actual GUI-API/PTY checks verify the saved project path containing spaces/quote,
tty allocation, shell editing, ANSI, actual `codex --version`, fullscreen `vi`,
changed native columns matching `stty size`, Ctrl-C of a foreground sleep,
2000-line scrollback and owned-job cleanup with an unrelated process surviving.
Synthetic Qt key events separately verify the widget's keyboard encoder. These
are distinct from manual Computer Use and do not establish a real Codex model
turn. Terra's actual interactive Codex TUI/reply and native controls are recorded
as separate evidence in the progress record.

Initial manual Cua typing lost some character bursts. A subsequent failing native
Qt keyboard regression led to the scoped host-shortcut guard; the same regression
now passes, including ShortcutOverride acceptance. The accessible field's explicit
value/Send route is also tested separately. Manual observations and any remaining
automation/focus limits are recorded in the progress record rather than inferred
from synthetic events. App-server status/history never derives from terminal text.
The final Terra run also confirms direct typed markers, Backspace correction,
keyboard Ctrl-C and visible scrollbar navigation without lost characters in that
sequence. The prior failures remain historical evidence. Native GUI-API resize
measurements are separate from the unverified manual width-drag attempt.
Terminal commands that edit CAD must use the supported command/MCP boundary;
uncontrolled external scripts cannot inherit in-process revision/transaction
guarantees. The full concurrency contract is prompt18's separate task.

The final preservation check found264 signature-reported added Python cache
files from earlier host launches. They were preserved outside the application;
no original signed resource was changed, and deep/strict signature verification
passes again. Reproducible launches set `PYTHONDONTWRITEBYTECODE=1` and manual
verification uses LaunchServices to bind the intended app instance. Exact
original temporary-profile preferences were restored after each manual cycle.
