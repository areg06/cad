# AeroWorkbench workspace

From the checkout, double-click AeroWorkbench.command to open the engine in a
persistent dedicated profile. Its settings stay in the ignored .aeroworkbench
directory; the ordinary FreeCAD profile is preserved. This launcher has no test
timeout or automatic close. To open a different model, pass its path to
scripts/open_workspace.py. The existing FreeCAD installation also discovers the
developer workbench through its previously installed source link.

The0.3 interface keeps the native FreeCAD viewport at the center, with a component
navigator on the left and an inspector on the right. The header contains File,
Create, Undo/Redo, command search and context actions. Search commands with⌘K on
macOS. The component list uses ordinary Qt widgets for compatibility with this
host's recorded accessibility constraints.

Click a component to select it in the model. Search by its label, internal name
or group. Visibility checkboxes, Isolate selection and Show all affect displayed
components. The inspector shows measured X/Y/Z bounds in millimeters for one
selected shape. Fit and the view buttons reframe the native viewport.

Use Create for a wing, four-hole plate, fuselage section or revolved sleeve.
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
tools support managed AeroWorkbench projects; the standalone engine is edited
through its inspector. No assistant connection or remote design upload occurs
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
