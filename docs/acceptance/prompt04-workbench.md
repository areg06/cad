# Prompt 04: workbench shell acceptance

Date: 2026-11-14. Overall status: **PASS on the adopted developer runtime**.
Initial Computer Use permission and stable-host Qt accessibility blockers are
resolved for this gate. The full sequence below passed on official weekly
2026.11.11 (FreeCAD 27.1.0dev / Python 3.13.18 / Qt 6.11.3 arm64).
See [runtime evaluation and rollback](freecad-runtime-upgrade.md).

## Implemented

- FreeCAD `Init.py`/`InitGui.py` entry points and an AeroWorkbench registration.
- One toolbar/menu with Create sample, Inspect selection and Project panel.
- A main-window-owned dock displaying project name, geometry revision, status,
  selected-object details and host/Python/Qt diagnostics.
- Lazy host imports and main-thread guards. One document observer while active,
  detached on deactivation, and a single-shot GUI timer coalesce lifecycle
  refreshes. No recurring timer, background AI or solver. Initialize/registration
  guards and named dock lookup passed ten live activation cycles after the fix.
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
| Repeated activation, selection clearing and complete dock/restart lifecycle | Live GUI | PASS on candidate: [final GUI evidence](../evidence/prompt04-gui-acceptance.json) |
| Document closure refresh | Live GUI regression | FAIL initially, then PASS after lifecycle observer fix; close-all returns to No document automatically |
| Candidate core and baseline geometry compatibility | Automated core + live console | PASS: 14 tests on embedded Python 3.13.18; unchanged numeric tolerances and exact baseline JSON/UUID reopen |

Console formatting of a list of objects does not prove the GUI selection command
works. Main-thread rejection in a core test does not prove GUI responsiveness.
No sample document was saved by the console check.

## Developer installation and launch

Run from this repository:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/install_workbench.py install --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
open "$HOME/Applications/FreeCAD-weekly-2026.11.11.app"
```

The install step has already run successfully. It leaves this owned link:
`/Users/aregkhachatryan/Library/Application Support/FreeCAD/v27-1/Mod/AeroWorkbench`
to this checkout's `freecad/AeroWorkbench`. Restart an already-open FreeCAD to
refresh its workbench list. Select **AeroWorkbench** in the workbench selector.
This is a source/developer install, not the distributable package from prompt 41.

To remove the owned link, close FreeCAD and run:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/install_workbench.py remove --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd"
```

Re-run the install command to restore it. Removal does not delete source files,
documents or the parent Mod directory, and refuses to touch an unowned target.

## Completed native GUI smoke sequence

All nine steps passed using Computer Use against the actual native GUI.
No mock observation is counted as a GUI pass. Samples were disposable generated
fixtures and closed unsaved. The baseline crash evidence is preserved separately.

1. Start a fresh FreeCAD session and select AeroWorkbench. Confirm one entry in
   the selector, one AeroWorkbench menu, one toolbar and one project dock.
2. With no document open, confirm Project = No document, revision = `-`, and
   status = Create a sample. Confirm FreeCAD 27.1.0 / Python 3.13.18 / Qt 6.11.3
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

Candidate 27.1.0dev installed source also verified `slotActivateDocument`,
`slotDeletedDocument`, `slotCreatedDocument`, `slotRelabelDocument` and
`slotRecomputedDocument` in `Mod/Test/Document.py:DocumentObserverCases`, with
practical observer usage in `Mod/Draft/DraftGui.py`. Registration/removal examples
are in `Mod/Draft/draftguitools/gui_edit.py`. Qt timer parent ownership,
single-shot configuration and GUI thread behavior follow the
[official QTimer API](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QTimer.html).
The queued refresh reads the final ActiveDocument and skips a hidden dock.

Next eligible prompt: 05.
