# Prompt 04: workbench shell acceptance

Date: 2026-11-14. Overall status: **BLOCKED on stable GUI completion**.
Implementation and developer installation exist. The initial Computer Use
permission blocker was resolved on continuation. Workbench load, empty-project
display, visible sample creation and real selection inspection were observed.
FreeCAD then terminated in Qt's macOS accessibility code. Remaining lifecycle
checks are pending the [isolated runtime evaluation](freecad-runtime-upgrade.md).

## Implemented

- FreeCAD `Init.py`/`InitGui.py` entry points and an AeroWorkbench registration.
- One toolbar/menu with Create sample, Inspect selection and Project panel.
- A main-window-owned dock displaying project name, geometry revision, status,
  selected-object details and host/Python/Qt diagnostics.
- Lazy host imports, main-thread guards and no background AI, solver, timer or
  application-created signal connections. Initialize/registration guards and a
  named dock lookup are intended to prevent duplicates; the GUI behavior is
  unverified until the sequence below is observed.
- A developer installer that discovers the real user app-data directory through
  `FreeCAD.getUserAppDataDir()` in the selected runtime and manages only its own
  symlink. Existing unrelated workbenches are protected.

## Observed evidence

| Check | Kind | Result |
| --- | --- | --- |
| Core, import boundaries, worker-thread rejection and installer ownership | Automated Python tests | PASS: 14 tests on Python 3.13.0 and host Python 3.11.14 |
| Ruff lint and formatting | Static checks | PASS: `make lint PYTHON=.venv/bin/python` |
| Real host path probe, install/remove/reinstall | Live CLI/filesystem | PASS: [installer evidence](../evidence/prompt04-installer.json) |
| Sample creation, metadata, diagnostics, object-detail formatter | Live FreeCAD console | PASS: [backend evidence](../evidence/prompt04-console.json); one valid 40 x 20 x 5 mm solid, 3999.999999999999 mm3 vs 4000 mm3 expected |
| Workbench load, toolbar/menu, dock and actual selected-object inspection | Live GUI | PASS: observed with Computer Use on continuation; see [GUI evidence](../evidence/prompt04-gui-crash.json) |
| Repeated activation, selection clearing and complete dock/restart lifecycle | Live GUI | BLOCKED: native Qt accessibility failure; runtime candidate evaluation pending |

Console formatting of a list of objects does not prove the GUI selection command
works. Main-thread rejection in a core test does not prove GUI responsiveness.
No sample document was saved by the console check.

## Developer installation and launch

Run from this repository:

```sh
python3 scripts/install_workbench.py install --host "$HOME/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
open "$HOME/Applications/FreeCAD.app"
```

The install step has already run successfully. It leaves this owned link:
`/Users/aregkhachatryan/Library/Application Support/FreeCAD/v1-1/Mod/AeroWorkbench`
to this checkout's `freecad/AeroWorkbench`. Restart an already-open FreeCAD to
refresh its workbench list. Select **AeroWorkbench** in the workbench selector.
This is a source/developer install, not the distributable package from prompt 41.

To remove the owned link, close FreeCAD and run:

```sh
python3 scripts/install_workbench.py remove --host "$HOME/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
```

Re-run the install command to restore it. Removal does not delete source files,
documents or the parent Mod directory, and refuses to touch an unowned target.

## Required manual GUI smoke sequence

Steps 1-4 were observed on continuation, except floating the dock in step 2.
The complete sequence remains **UNVERIFIED** after the native crash. Record all
remaining outcomes before changing prompt 04 to PASS or starting prompt 05.

1. Start a fresh FreeCAD session and select AeroWorkbench. Confirm one entry in
   the selector, one AeroWorkbench menu, one toolbar and one project dock.
2. With no document open, confirm Project = No document, revision = `-`, and
   status = Create a sample. Confirm FreeCAD 1.1.4 / Python 3.11.14 / Qt 6.8.3
   diagnostics. Confirm the panel can be moved, docked and closed.
3. Choose **AeroWorkbench > Create sample**. Confirm a visible block, tree entries
   AeroWorkbench project and Sample block, project = AeroWorkbenchSample,
   geometry revision = 0 and status = Sample project ready.
4. Select SampleBlock in the tree or viewport. Choose **Inspect selection**.
   Confirm name SampleBlock, type Part::Feature and a UUID in the project panel.
5. Clear selection and run Inspect selection again. Confirm Selection: empty and
   no geometry or tree changes.
6. Close the dock and use **Project panel** to reopen it. Confirm only one dock
   exists and it still shows the active project's metadata/diagnostics.
7. Switch between Part and AeroWorkbench ten times. Confirm one menu, one
   toolbar and one dock, with responsive interactions. Create a second sample
   and confirm one new document per click, not multiple invocations.
8. Close the disposable sample documents without saving; close FreeCAD. Start
   it again and confirm one workbench entry and one set of controls.
9. For complete removal/reinstallation observation, close FreeCAD, run the remove
   command, start it and confirm AeroWorkbench is absent. Close it, run install,
   restart, and repeat steps 1-4. The final installed link should remain present.

## API sources reviewed

Installed FreeCAD 1.1.4 sources: `Mod/Part/InitGui.py` (Gui.Workbench),
`Mod/Draft/InitGui.py` (Python workbench class), `Mod/OpenSCAD/InitGui.py`
(appendToolbar/appendMenu), `Mod/AddonManager/Addon.py` (listWorkbenches),
`Mod/Draft/draftviewproviders/view_draft_annotation.py` (listCommands),
`Mod/Draft/draftutils/gui_utils.py` (Selection.getSelection),
`Mod/Fem/femexamples/examplesgui.py` (dock placement), and BIM/FEM examples
(axonometric view). The host's own Qt bindings are used. Backend property/shape
APIs were exercised by the live console check.

Next gate: finish prompt 04 GUI observations; prompt 05 depends on that result.
