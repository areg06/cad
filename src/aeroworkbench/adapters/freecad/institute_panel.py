"""Stage anatomy, nominal annulus and qualified flow teaching in the project UI."""

import json

from .execution import native_command

TABLE_STYLE = """
QTableWidget { color: #21394f; background: #ffffff;
    alternate-background-color: #eef4f9; gridline-color: #cfdae5;
    selection-color: #ffffff; selection-background-color: #216ba8; }
QTableWidget::item { color: #21394f; background: #ffffff; padding: 3px; }
QTableWidget::item:alternate { background: #eef4f9; }
QTableWidget::item:selected { color: #ffffff; background: #216ba8; }
QHeaderView::section { color: #21394f; background: #dfeaf4;
    border: 1px solid #cfdae5; padding: 4px; }
"""


def _plot_type(q, core, gui):
    class AnnulusPlot(q.QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.sections = ()
            self.setMinimumHeight(205)
            self.setAccessibleName("Axial compressor contraction and turbine expansion")

        def paintEvent(self, event):
            painter = gui.QPainter(self)
            painter.setRenderHint(gui.QPainter.Antialiasing)
            painter.fillRect(self.rect(), gui.QColor("#f0f5fa"))
            if not self.sections:
                return
            width, height = self.width(), self.height()
            last = self.sections[-1]["x_mm"] * 1.05
            radius = max(s["tip_mm"] for s in self.sections)

            def at(x, r):
                return core.QPointF(
                    12 + (width - 24) * x / last,
                    height * 0.56 - r / radius * (height * 0.39),
                )

            for s in self.sections:
                colour = "#2874b9" if s["role"] in ("fan", "lpc", "hpc") else "#ca7430"
                painter.setPen(gui.QPen(gui.QColor(colour), 2))
                painter.drawLine(at(s["x_mm"], s["hub_mm"]), at(s["x_mm"], s["tip_mm"]))
            for key in ("tip_mm", "hub_mm"):
                painter.setPen(gui.QPen(gui.QColor("#43546a"), 2))
                painter.drawPolyline(
                    gui.QPolygonF([at(s["x_mm"], s[key]) for s in self.sections[1:]])
                )
            painter.setPen(gui.QColor("#36516d"))
            painter.drawText(8, 16, "Nominal rotor annulus · side profile")
            painter.drawText(8, height - 38, "COMPRESSOR: pressure rises ↑")
            painter.drawText(8, height - 22, "TURBINE: pressure falls ↓")
            painter.drawText(8, height - 7, "Pressure trends are qualitative; no CFD")

    return AnnulusPlot


class InstituteControls:
    def __init__(self, workspace):
        self.workspace, self.doc, self.context = workspace, None, None
        self.updating = False
        q, core = workspace.QtWidgets, workspace.QtCore
        from PySide import QtGui

        self.widget = q.QWidget(workspace.engine_tabs)
        layout = q.QVBoxLayout(self.widget)
        title = q.QLabel("Axial engine anatomy", self.widget)
        title.setObjectName("AeroInspectorTitle")
        layout.addWidget(title)
        self.summary = q.QLabel(self.widget)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.plot = _plot_type(q, core, QtGui)(self.widget)
        layout.addWidget(self.plot)
        note = q.QLabel(
            "Compressor rotors add work. As density rises, the flow annulus narrows. "
            "Turbines extract shaft work while gas pressure and temperature fall. "
            "The wider combustor and the final nozzle have different jobs.",
            self.widget,
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        row = q.QHBoxLayout()
        cutaway = q.QPushButton("Cutaway", self.widget)
        complete = q.QPushButton("Complete casing", self.widget)
        cutaway.clicked.connect(lambda: workspace.perform(lambda: self.casing(False)))
        complete.clicked.connect(lambda: workspace.perform(lambda: self.casing(True)))
        row.addWidget(cutaway)
        row.addWidget(complete)
        layout.addLayout(row)
        self.flow = q.QPushButton("Animate air path", self.widget)
        self.flow.clicked.connect(lambda: workspace.perform(self.toggle_flow))
        layout.addWidget(self.flow)
        self.table = q.QTableWidget(0, 3, self.widget)
        self.table.setStyleSheet(TABLE_STYLE)
        self.table.setAlternatingRowColors(True)
        self.table.setAccessibleName("Stage blade span and nominal annulus area")
        self.table.setHorizontalHeaderLabels(["Stage", "Span mm", "Area mm²"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(q.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(q.QAbstractItemView.SelectRows)
        self.table.setMaximumHeight(270)
        self.table.horizontalHeader().setSectionResizeMode(q.QHeaderView.Stretch)
        self.table.currentCellChanged.connect(self.choose_stage)
        layout.addWidget(self.table)
        caution = q.QLabel(
            "A = π(Rtip² − Rhub²), excluding blade blockage. "
            "Areas are nominal design geometry. Moving paths and pressure arrows "
            "are teaching illustrations, not measured airflow or pressure. "
            "Select a stage to highlight its actual rotor disc.",
            self.widget,
        )
        caution.setWordWrap(True)
        layout.addWidget(caution)
        layout.addStretch()
        workspace.engine_tabs.addTab(self.widget, "Engine anatomy")

    def sync(self, doc):
        marker = doc.getObject("AeroInstituteKit") if doc is not None else None
        index = self.workspace.engine_tabs.indexOf(self.widget)
        self.workspace.engine_tabs.setTabVisible(index, marker is not None)
        self.doc = doc if marker is not None else None
        if marker is None:
            return
        context = (id(doc), marker.DefinitionJSON)
        if context != self.context:
            self.context = context
            self.data = json.loads(marker.DefinitionJSON)
            self.plot.sections = self.data["sections"]
            self.plot.update()
            compressor = self.data["compressor_outlet_inlet_annulus_ratio"]
            turbine = self.data["turbine_outlet_inlet_annulus_ratio"]
            self.summary.setText(
                "1 fan · 4 LPC · 9 HPC · 1 HPT · 4 LPT stages\n"
                f"Compressor exit area: {compressor:.3f}× inlet\n"
                f"Turbine exit area: {turbine:.3f}× inlet"
            )
            self.updating = True
            try:
                self.table.setRowCount(len(self.data["sections"]))
                for row, section in enumerate(self.data["sections"]):
                    for column, value in enumerate(
                        (
                            section["name"],
                            f"{section['blade_span_mm']:.1f}",
                            f"{section['annulus_mm2']:.0f}",
                        )
                    ):
                        self.table.setItem(
                            row,
                            column,
                            self.workspace.QtWidgets.QTableWidgetItem(value),
                        )
            finally:
                self.updating = False

    def _active(self):
        import FreeCAD as App

        if self.doc is None or App.ActiveDocument is not self.doc:
            raise ValueError("Select this institute engine project first")

    def casing(self, complete):
        self._active()
        self.workspace.airflow_controls.hide_overlay()
        with native_command():
            self.workspace.exploded_view.clear()
            if self.data.get("revision") == "axial-all-plastic-v3":
                from .institute_plastic import set_case_visibility

                set_case_visibility(self.doc, complete)
            else:
                for part in self.doc.PrintableEngine.PhysicalParts:
                    if part.PrintPart.endswith("-quarter"):
                        index = int(part.Label.rsplit(" ", 1)[-1])
                        part.ViewObject.Visibility = bool(
                            complete or index not in (1, 2)
                        )
        self.workspace.feedback(
            "Complete casing"
            if complete
            else "Cutaway: assembled rotor/stator stages exposed"
        )
        self.workspace.fit()

    def toggle_flow(self):
        self._active()
        controls = self.workspace.airflow_controls
        if controls.playing:
            controls.toggle_particles()
        else:
            controls.show.setChecked(True)
            controls.toggle_particles()
        self.flow.setText("Pause air path" if controls.playing else "Animate air path")

    def choose_stage(self, row, column, previous_row, previous_column):
        if self.updating or self.doc is None or row < 0:
            return
        name = self.data["sections"][row]["name"] + "-disk"
        part = next(
            p for p in self.doc.PrintableEngine.PhysicalParts if p.PrintPart == name
        )
        self.workspace.select(part.Name, expected_doc=self.doc)


def ensure_panel(workspace, doc):
    panel = getattr(workspace, "institute_controls", None)
    if (
        panel is None
        and doc is not None
        and doc.getObject("AeroInstituteKit") is not None
    ):
        panel = InstituteControls(workspace)
        workspace.institute_controls = panel
    if panel is not None:
        panel.sync(doc)
    return panel
