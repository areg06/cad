# AeroWorkbench workspace

From the checkout, double-click AeroWorkbench.command to open a blank managed project in a
persistent dedicated profile. Its settings stay in the ignored .aeroworkbench
directory; the ordinary FreeCAD profile is preserved. This launcher has no test
timeout or automatic close. To open a different model, pass its path to
scripts/open_workspace.py. The existing FreeCAD installation also discovers the
developer workbench through its previously installed source link.

The default launch and `./AeroWorkbench.command --empty` both open an empty
project. They permit normal or elevated memory pressure; model creation or
loading an explicit model path requires normal pressure. Critical or unavailable pressure readings refuse both
launch modes. Opening the ordinary FreeCAD app shows its own start/workbench UI;
select AeroWorkbench there or use this launcher for the dedicated workspace.

The0.3 interface keeps the native FreeCAD viewport at the center, with a component
navigator on the left and an inspector on the right. The header contains File,
Create, Undo/Redo, command search and context actions. Search commands with⌘K on
macOS. The component list uses ordinary Qt widgets for compatibility with this
host's recorded accessibility constraints.

Managed engines expand into section groups and individual physical parts, with
component and part counts shown separately. Select a part to inspect its own
dimensions and highlight it in the model. Search retains its owning engine.
Click a component to select it in the model. Search by its label, internal name
or group. Visibility checkboxes, Isolate selection and Show all affect displayed
components. The inspector shows measured X/Y/Z bounds in millimeters for one
selected shape. Fit and the view buttons reframe the native viewport.

Use Create for an empty project, A320 engine schematic, wing, four-hole plate,
fuselage section or revolved sleeve.
Select a wing to load its typed parameter editor; edits rebuild together on
Apply. Recipe components expose Edit component dimensions. File saves the native
document and, for managed projects/assemblies, its matching manifest through the
existing persistence service. Standard keyboard Save/Open/Undo/Redo remain
available in the workspace.

The CFM56-7B schematic reference has an overall-dimension editor. Length is bounded
to2000–3000mm, fan diameter1300–1800mm and casing coverage180–360°. Apply and Section
view use validated native transactions with Undo/Redo. A new branch requires the
explicit Replace redo history checkbox. These bounds describe the original
schematic model's supported editing range; they are not engine operating limits.
Export STEP writes a fresh filename in millimeters, independently reimports it
and stores a checksum/validation receipt in .awb-export-records beside the file.

Assistant opens as an inspector tab; Terminal opens as a bottom drawer. Both use
their existing explicit connection/start controls. The assistant's declared CAD
tools support managed AeroWorkbench projects, including creation and independent
cloning of the CFM56-5B schematic. Connect, then enter: ‘Create a CFM56-5B
cutaway schematic for an A320ceo and make an independent clone.’ The standalone
CFM56-7B reference remains editable through its inspector. No assistant connection or remote design upload occurs
when opening the workspace.

The overflow menu contains print preparation, assembly, engine prototype,
aerodynamic/CFD evidence and recovery. Standard FreeCAD workspace returns to Part
and restores the previous window style and layout. Raw version/debug summaries,
the24-button toolbar and runtime diagnostic controls have been removed from the
default modeling flow. Backend commands and older release artifacts remain.

Implementation uses the installed FreeCAD27.1.0dev/Python3.13.18/Qt6.11.3 adapter.
The independent domain/command/worker layers contain no Qt or FreeCAD state.
Primary API references: [Qt6.11 QMainWindow](https://doc.qt.io/qtforpython-6.11/PySide6/QtWidgets/QMainWindow.html),
[Qt6.11 QDockWidget](https://doc.qt.io/qtforpython-6.11/PySide6/QtWidgets/QDockWidget.html),
[Qt6.11 style sheets](https://doc.qt.io/qt-6.11/stylesheet-reference.html) and
[FreeCAD workbench lifecycle](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Workbench_creation.md).
Viewport background/camera calls were checked against the exact installed
FreeCAD commit e140bd89c38a1822d5584348355489cb5515e33a:
[view wrapper](https://github.com/FreeCAD/FreeCAD/blob/e140bd89c38a1822d5584348355489cb5515e33a/src/Gui/FreeCADGui._View3DInventor.pyi),
[viewer implementation](https://github.com/FreeCAD/FreeCAD/blob/e140bd89c38a1822d5584348355489cb5515e33a/src/Gui/View3DViewerPy.cpp)
and [view settings](https://github.com/FreeCAD/FreeCAD/blob/e140bd89c38a1822d5584348355489cb5515e33a/src/Gui/View3DSettings.cpp).
Actual native/API and manual Computer Use evidence are recorded separately in
the UI01 progress entry; this guide alone makes no acceptance claim.


Exploded view spreads every physical piece of the displayed engine, including
fasteners hidden by its cutaway, and changes the button to Reassemble. Reassemble
restores the prior visibility. It uses transient display offsets; engineering
placements, recipes and exports keep the assembled geometry. The layout supports
up to1024 parts, validates bounding extents and separates their3D boxes with a modest gap.
Projected overlap can still depend on the viewing angle. Actual separation, repeated Reassemble toggles and active-mode Save pass;
all506native placements stay exactly unchanged. The control is at top-right,
immediately left of Render, and reads Reassemble while active. See UI01.3 for
the separately labelled native evidence.

### Engine motion preview

Open the modular engine kit and press **Animate** in the header or **Start
animation** in Inspector → Motion preview. **Pause** freezes the pose; **Reset
pose** returns to rest. Set preview speed from0.5to60RPM and drag **Turn selected
part** or enter a **Turn angle** for manual movement.

With **Move connected parts** checked, selecting a fan/LPC/LPT part turns the
whole LP shaft and the linked motor pulley. Selecting HPC/HPT turns the separate
HP shaft. Selecting the motor pulley drives LP through the nominal2:1belt
reduction. Casings, stationary vanes and supports stay fixed. With no part
selected, Animate drives LP. The HP shaft remains independent.

Uncheck **Move connected parts** to inspect just one selected component, then
choose X, Y or Z. It rotates about its centre with connections released; switching
modes resets the preview. This is visual kinematics, not force/contact or
continuous collision analysis. Motion does not change CAD placements or print
exports. Starting motion reassembles the exploded display; Exploded view first
resets motion. Document/workbench changes or geometry edits clear the preview.

### Intake and aerodynamic parts

**Airflow** opens Inspector → **Aerodynamics** and shows inlet/bypass/core air
paths. Animate/Pause air paths and See through casings are separate from rotor
motion. Select a blade or stationary vane to see its actual native section and
slow-model velocity/Reynolds screening. Select the spinner or a duct for its
meridional profile. Mechanical supports have no invented airfoil results.

Paths are illustrative; inputs are explicit assumptions. There is no engine CFD,
pressure field or aerodynamic quality score. See [engine airflow](engine-airflow.md)
for units, references, limitations and the JSON screening report.
