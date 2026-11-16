"""Editable static display dimensions; uses the shared serialized command service."""

import json
from pathlib import Path

from aeroworkbench.commands.assembly import OpenAssembly, SaveAssembly
from aeroworkbench.commands.engine_display import (
    CreateEngineDisplay,
    ExportStaticDisplayCasing,
    GetEngineDisplayState,
    InspectExplodedDisplay,
    UpdateEngineDisplay,
)
from aeroworkbench.domain.engine_display import NOTICE, EngineDisplayParameters

from .host import ensure_main_thread

_panel = None


class EngineDisplayPanel:
    def __init__(self, parent):
        from PySide import QtWidgets

        from .service import create_dispatcher

        self.doc_name = None
        self.state = None
        self.service = create_dispatcher(document_source=self.document)
        self.dialog = QtWidgets.QDialog(parent)
        self.dialog.setWindowTitle(
            "Static engine display prototype — family unresolved"
        )
        self.dialog.setObjectName("AeroEngineDisplay")
        self.dialog.resize(760, 820)
        layout = QtWidgets.QVBoxLayout(self.dialog)
        notice = QtWidgets.QLabel(NOTICE)
        notice.setWordWrap(True)
        layout.addWidget(notice)
        row = QtWidgets.QHBoxLayout()
        layout.addLayout(row)

        def button(label, callback, target):
            b = QtWidgets.QPushButton(label)
            b.setAccessibleName(label)
            b.clicked.connect(callback)
            target.addWidget(b)
            return b

        button("Create display prototype", self.create, row)
        button("Refresh display", self.refresh, row)
        button("Open display…", self.open, row)
        button("Save display as…", self.save, row)
        form = QtWidgets.QFormLayout()
        layout.addLayout(form)
        self.controls = {}
        labels = {
            "casing_radius_mm": "Casing outer radius mm",
            "casing_wall_mm": "Casing wall mm",
            "casing_length_mm": "Casing length mm",
            "shaft_radius_mm": "Shaft radius mm",
            "shaft_length_mm": "Shaft length mm",
            "hub_radius_mm": "Hub outer radius mm",
            "hub_bore_mm": "Hub bore radius mm",
            "rotor_length_mm": "Rotor axial thickness mm",
            "vane_inner_radius_mm": "Vane inner radius mm",
            "vane_radial_length_mm": "Vane radial length mm",
            "vane_width_mm": "Vane tangential width mm",
            "vane_count": "Display vane count",
            "rotor_x_mm": "Rotor axial start mm",
        }
        defaults = EngineDisplayParameters()
        for name, label in labels.items():
            spin = (
                QtWidgets.QSpinBox()
                if name == "vane_count"
                else QtWidgets.QDoubleSpinBox()
            )
            spin.setRange(3, 16) if name == "vane_count" else spin.setRange(0.1, 200)
            if name != "vane_count":
                spin.setDecimals(3)
            spin.setValue(getattr(defaults, name))
            spin.setAccessibleName(label)
            form.addRow(label, spin)
            self.controls[name] = spin
        actions = QtWidgets.QHBoxLayout()
        layout.addLayout(actions)
        button("Apply display dimensions", self.apply, actions)
        button("Edit placements and mass…", self.components, actions)
        button("Fit display", self.fit, actions)
        inspect = QtWidgets.QHBoxLayout()
        layout.addLayout(inspect)
        button("Open exploded inspection", self.exploded, inspect)
        button("Export static casing 3MF", self.export, inspect)
        self.status = QtWidgets.QLabel("Create or open a display prototype")
        self.status.setAccessibleName("Display source and mass availability")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.report = QtWidgets.QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName(
            "Display parameters, provenance and export report"
        )
        layout.addWidget(self.report, 1)
        self.refresh()

    def document(self):
        import FreeCAD as App

        if self.doc_name is None:
            return App.ActiveDocument
        return App.listDocuments().get(self.doc_name)

    def execute(self, request):
        result = self.service.execute(request)
        if result.status != "ok":
            self.status.setText(result.error.message)
            return None
        self.report.setPlainText(json.dumps(result.to_dict(), indent=2))
        return result.data

    def show_state(self, data):
        if data is None:
            return
        self.state = data
        params = data.details.get("display_parameters")
        if params:
            for name, value in params.items():
                self.controls[name].setValue(value)
        self.status.setText(
            f"Source {data.assembly_id}, revision {data.revision.number}. "
            f"Mass: {data.mass_balance['status']}; "
            f"missing inputs: {len(data.mass_balance['missing'])}. "
            f"Pattern: {data.details.get('pattern_status', 'refresh to inspect')}. "
            "Family UNRESOLVED."
        )

    def refresh(self):
        self.show_state(self.execute(GetEngineDisplayState()))

    def create(self):
        import FreeCAD as App

        try:
            parameters = EngineDisplayParameters(
                **{name: spin.value() for name, spin in self.controls.items()}
            )
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        data = self.execute(CreateEngineDisplay(parameters))
        if data is not None:
            self.doc_name = App.ActiveDocument.Name
            self.show_state(data)
            self.fit()

    def apply(self):
        if self.state is None:
            return
        try:
            params = EngineDisplayParameters(
                **{name: spin.value() for name, spin in self.controls.items()}
            )
            data = self.execute(UpdateEngineDisplay(params, self.state.revision.id))
            self.show_state(data)
        except ValueError as exc:
            self.status.setText(str(exc))

    def fit(self):
        import FreeCADGui as Gui

        import FreeCAD as App

        doc = self.document()
        if doc is not None:
            App.setActiveDocument(doc.Name)
            Gui.getDocument(doc.Name).activeView().viewAxonometric()
            Gui.getDocument(doc.Name).activeView().fitAll()

    def components(self):
        from .assembly_panel import show_assembly

        if self.document() is not None:
            self.fit()
            show_assembly()

    def exploded(self):
        if self.state is not None:
            self.execute(
                InspectExplodedDisplay(expected_revision=self.state.revision.id)
            )

    def export(self):
        if self.state is not None:
            self.execute(
                ExportStaticDisplayCasing(expected_revision=self.state.revision.id)
            )

    def save(self):
        from PySide import QtWidgets

        if self.state is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self.dialog,
            "Save static display",
            str(Path.home() / "static-display.FCStd"),
            "FreeCAD (*.FCStd)",
        )
        if path:
            data = self.execute(SaveAssembly(path, self.state.revision.id))
            if data is not None:
                self.refresh()

    def open(self):
        from PySide import QtWidgets

        import FreeCAD as App

        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self.dialog, "Open static display", "", "FreeCAD (*.FCStd)"
        )
        if path:
            data = self.execute(OpenAssembly(path))
            if data is not None:
                self.doc_name = App.ActiveDocument.Name
                self.refresh()
                self.fit()


def show_engine_display():
    global _panel
    ensure_main_thread()
    import FreeCADGui as Gui

    if _panel is None:
        _panel = EngineDisplayPanel(Gui.getMainWindow())
    else:
        _panel.refresh()
    _panel.dialog.show()
    _panel.dialog.raise_()
    _panel.dialog.activateWindow()
    return _panel
