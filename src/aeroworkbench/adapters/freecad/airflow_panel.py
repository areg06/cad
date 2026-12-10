"""Engine air-path illustration and measured-part aerodynamic screening UI."""

import json
import math
import time

from aeroworkbench.domain.engine_airflow import (
    FLOW_NOTICE,
    FlowInputs,
    section_screening,
)
from aeroworkbench.domain.engine_printing import EnginePrintSpec

from .airflow_view import AirflowView
from .engine_aerodynamics import inspect_surface
from .engine_motion import EngineMotion
from .execution import _COMMANDS, native_command


def section_plot_type(q, core, gui):
    class SectionPlot(q.QWidget):
        def __init__(self, parent):
            super().__init__(parent)
            self.data = None
            self.screening = None
            self.setMinimumHeight(160)
            self.setAccessibleName("Native aerodynamic section")

        def paintEvent(self, event):
            p = gui.QPainter(self)
            p.setRenderHint(gui.QPainter.Antialiasing)
            p.fillRect(self.rect(), gui.QColor("#f2f6fa"))
            curves = self.data.get("curves_mm", []) if self.data else []
            if not curves:
                p.setPen(gui.QColor("#536377"))
                p.drawText(
                    self.rect(),
                    core.Qt.AlignCenter,
                    "Select a blade, vane or duct surface",
                )
                return
            points = [v for curve in curves for v in curve]
            xmin, xmax = min(v[0] for v in points), max(v[0] for v in points)
            ymin, ymax = min(v[1] for v in points), max(v[1] for v in points)
            scale = min(
                (self.width() - 32) / max(xmax - xmin, 1e-6),
                (self.height() - 38) / max(ymax - ymin, 1e-6),
            )
            cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2

            def at(x, y):
                return core.QPointF(
                    self.width() / 2 + (x - cx) * scale,
                    self.height() / 2 - (y - cy) * scale,
                )

            p.setPen(gui.QPen(gui.QColor("#216bb4"), 2))
            for curve in curves:
                p.drawPolyline(gui.QPolygonF([at(*v) for v in curve]))
            p.setPen(gui.QColor("#536377"))
            p.drawText(
                8,
                17,
                "Native section · mm · chord horizontal"
                if self.data["kind"] == "airfoil"
                else "Native meridional cut · mm",
            )
            if (
                self.screening
                and self.screening["flow_chord_misalignment_deg"] is not None
            ):
                angle = math.radians(self.screening["flow_chord_misalignment_deg"])
                end = core.QPointF(self.width() * 0.27, self.height() * 0.72)
                start = end - core.QPointF(math.cos(angle) * 35, -math.sin(angle) * 35)
                p.setPen(gui.QPen(gui.QColor("#b16b09"), 2))
                p.drawLine(start, end)
                for offset in (-0.5, 0.5):
                    tail = end - core.QPointF(
                        math.cos(angle + offset) * 8, -math.sin(angle + offset) * 8
                    )
                    p.drawLine(tail, end)
                p.drawText(8, self.height() - 7, "Arrow: assumed local relative wind")

    return SectionPlot


class AirflowControls:
    def __init__(self, workspace, parent):
        self.workspace = workspace
        self.doc = None
        self.selection = None
        self.context = None
        self.view = AirflowView()
        self.data = None
        self.screening = None
        self.playing = False
        self.updating = False
        self.last_time = 0.0
        self.last_pressure = 0.0
        q, core = workspace.QtWidgets, workspace.QtCore
        from PySide import QtGui

        self.widget = q.QWidget(parent)
        layout = q.QVBoxLayout(self.widget)
        layout.setContentsMargins(3, 8, 3, 0)
        intro = workspace._label(
            "Slow display model · geometry and kinematic screening", "AeroQuietText"
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.show = q.QCheckBox("Show intake / bypass / core air paths", self.widget)
        self.show.setAccessibleName("Show engine air paths")
        self.show.toggled.connect(lambda: workspace.perform(self.show_changed))
        layout.addWidget(self.show)
        self.ghost = q.QCheckBox("See through casings", self.widget)
        self.ghost.setChecked(True)
        self.ghost.toggled.connect(lambda: workspace.perform(self.ghost_changed))
        layout.addWidget(self.ghost)
        self.play = workspace._button(
            "Animate air paths", self.toggle_particles, "AeroPrimary"
        )
        layout.addWidget(self.play)
        legend = workspace._label(
            "Blue: inlet   Cyan: bypass   Orange: core\n" + FLOW_NOTICE, "AeroQuietText"
        )
        legend.setWordWrap(True)
        layout.addWidget(legend)
        self.purpose = workspace._label(
            "Select an aerodynamic surface in Components.", "AeroQuietText"
        )
        self.purpose.setWordWrap(True)
        layout.addWidget(self.purpose)
        self.span = q.QComboBox(self.widget)
        self.span.addItems(("Outer78% blade span", "Inner22% blade span"))
        self.span.setAccessibleName("Blade section position")
        self.span.currentIndexChanged.connect(
            lambda: workspace.perform(self.section_changed)
        )
        layout.addWidget(self.span)
        self.plot = section_plot_type(q, core, QtGui)(self.widget)
        layout.addWidget(self.plot)
        self.geometry = workspace._label("", "AeroQuietText")
        self.geometry.setWordWrap(True)
        layout.addWidget(self.geometry)
        form = q.QFormLayout()
        self.inputs = {}
        for key, title, low, high, value, suffix in (
            ("lp_rpm", "Assumed LP RPM", -60, 60, -30, " RPM"),
            ("hp_rpm", "Assumed HP RPM", -60, 60, 0, " RPM"),
            ("axial_m_s", "Local axial airspeed", -5, 5, 0, " m/s"),
            ("swirl_m_s", "Local swirl airspeed", -5, 5, 0, " m/s"),
        ):
            field = q.QDoubleSpinBox(self.widget)
            field.setRange(low, high)
            field.setDecimals(2)
            field.setSuffix(suffix)
            field.setValue(value)
            field.setAccessibleName(title)
            field.setToolTip(
                (
                    "Assumption, not a flow measurement. RPM sign follows the CAD +X "
                    "right-hand axis; swirl positive is tangential +theta."
                )
            )
            field.valueChanged.connect(self.conditions_changed)
            form.addRow(title, field)
            self.inputs[key] = field
        layout.addLayout(form)
        self.results = workspace._label("", "AeroQuietText")
        self.results.setWordWrap(True)
        layout.addWidget(self.results)
        self.notice = workspace._label("", "AeroQuietText")
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.export = workspace._button("Save screening report…", self.save_report)
        layout.addWidget(self.export)
        self.timer = core.QTimer(workspace.window)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.tick)

    def settings(self):
        return FlowInputs(**{k: v.value() for k, v in self.inputs.items()})

    def sync(self, doc, selected):
        available = (
            EngineMotion.available(doc)
            and doc.getObject("AeroPrintManifest") is not None
        )
        self.workspace.airflow_button.setEnabled(available)
        self.widget.setEnabled(available)
        self.workspace.engine_tabs.setTabEnabled(
            self.workspace.engine_tabs.indexOf(self.widget), available
        )
        if not available:
            self.close()
            return
        obj = (
            selected[0]
            if len(selected) == 1 and selected[0] in doc.PrintableEngine.PhysicalParts
            else None
        )
        context = (
            doc.Name,
            obj.Name if obj else None,
            self.span.currentIndex(),
            doc.AeroPrintManifest.ManifestJSON,
        )
        if doc is not self.doc:
            self.close()
            self.doc = doc
        self.selection = obj
        if context != self.context:
            self.context = context
            self.data = None
            self.screening = None
            self.render()
            if (
                obj is not None
                and self.workspace.engine_tabs.currentWidget() is self.widget
            ):
                self.read_section()
        self.labels()

    def read_section(self):
        if self.doc is None or self.selection is None:
            return
        self.data = None
        self.screening = None
        self.render()
        try:
            with native_command():
                self.data = inspect_surface(
                    self.doc, self.selection, 4 if self.span.currentIndex() == 0 else 2
                )
            self.render()
        except Exception as exc:
            self.purpose.setText(str(exc))
            self.plot.update()

    def section_changed(self):
        self.context = None
        self.read_section()

    def activated(self):
        if self.doc is not None:
            self.read_section()

    def conditions_changed(self, *args):
        if self.data:
            self.render()

    def render(self):
        data = self.data
        self.plot.data = data
        self.plot.screening = None
        self.geometry.clear()
        self.results.clear()
        self.notice.clear()
        self.export.setEnabled(data is not None)
        self.span.setEnabled(
            bool(data and data["kind"] == "airfoil" and data["name"].endswith("-blade"))
        )
        if data is None:
            self.purpose.setText(
                "Select a blade, stationary vane, spinner or duct surface."
            )
            self.plot.update()
            return
        self.purpose.setText(data["name"] + "\n" + data["purpose"])
        if data["kind"] == "airfoil":
            self.screening = section_screening(data, self.settings())
            self.plot.screening = self.screening
            self.geometry.setText(
                f"BRep cut: r = {data['radius_mm']:.1f} mm · "
                f"chord = {data['chord_mm']:.2f} mm\n"
                f"Thickness/chord = {100 * data['thickness_ratio']:.1f}%\n"
                f"TE = {data['trailing_edge_mm']:.2f} mm "
                f"({100 * data['trailing_edge_ratio']:.1f}%)\n"
                f"Stagger = {data['stagger_deg']:.1f}° · "
                f"solidity = {self.screening['solidity']:.2f}"
            )
            flow = self.screening
            incidence = flow["flow_chord_misalignment_deg"]
            inc = "undefined" if incidence is None else f"{incidence:.1f}°"
            self.results.setText(
                f"Relative airspeed = {flow['relative_speed_m_s']:.3f} m/s\n"
                f"Re = {flow['reynolds']:.0f} · Mach = {flow['mach']:.4f}\n"
                f"Flow/chord misalignment = {inc}\n"
                "Dry-air reference: 15°C, 101325 Pa; design pose."
            )
            self.notice.setText(
                "\n".join(flow["warnings"])
                + (
                    "\nAxial/swirl speeds are local assumptions. Induced intake flow, "
                    "lift/drag, losses and efficiency are not solved."
                )
            )
        elif data["kind"] == "surface":
            self.geometry.setText(
                f"Measured meridional profile · length{data['axial_length_mm']:.1f}mm"
            )
            self.notice.setText(
                (
                    "Geometry view only. Pressure recovery, separation and duct "
                    "losses are not calculated."
                )
            )
        self.plot.update()

    def labels(self):
        self.workspace.airflow_button.setChecked(self.view.active)
        self.play.setText("Pause air paths" if self.playing else "Animate air paths")
        self.play.setAccessibleName(
            "Pause air paths" if self.playing else "Animate air paths"
        )

    def toggle(self):
        self.workspace.engine_tabs.setCurrentWidget(self.widget)
        self.show.setChecked(not self.show.isChecked())

    def show_changed(self):
        if self.updating:
            return
        if not self.show.isChecked():
            self.hide_overlay()
            return
        if self.doc is None:
            raise ValueError("Open the modular engine kit")
        with native_command():
            if self.workspace.exploded_view.active:
                self.workspace.exploded_view.clear()
            if self.workspace.motion_controls.motion.inspected is not None:
                self.workspace.motion_controls.reset()
            spec = EnginePrintSpec(
                **json.loads(self.doc.AeroPrintManifest.ManifestJSON)["spec"]
            )
            self.view.show(self.doc, spec, self.ghost.isChecked())
        self.labels()
        self.workspace.fit()

    def ghost_changed(self):
        if self.view.active:
            with native_command():
                self.view.set_ghost(self.ghost.isChecked(), self.doc)

    def pause(self):
        self.playing = False
        self.timer.stop()
        self.labels()

    def hide_overlay(self):
        self.pause()
        self.view.clear()
        self.updating = True
        try:
            self.show.setChecked(False)
        finally:
            self.updating = False
        self.labels()

    def close(self):
        self.hide_overlay()
        self.doc = None
        self.selection = None
        self.context = None
        self.data = None
        self.screening = None
        self.render()

    def model_changed(self):
        self.close()

    def toggle_particles(self):
        if self.playing:
            self.pause()
            return
        if not self.show.isChecked():
            self.show.setChecked(True)
        self.playing = True
        self.last_time = time.monotonic()
        self.last_pressure = 0.0
        self.timer.start()
        self.labels()

    def tick(self):
        try:
            import FreeCAD as App

            now = time.monotonic()
            dt = min(now - self.last_time, 0.1)
            self.last_time = now
            if not self.workspace.active or App.ActiveDocument is not self.doc:
                self.close()
                return
            if _COMMANDS.locked():
                return
            if now - self.last_pressure > 1:
                from aeroworkbench.adapters.simulation_process import (
                    memory_pressure_flag,
                )

                self.last_pressure = now
                if memory_pressure_flag() != 1:
                    self.pause()
                    self.workspace.feedback(
                        "Air-path animation paused for memory pressure"
                    )
                    return
            with native_command():
                self.view.update(self.view.phase + dt * 0.12)
        except Exception as exc:
            self.pause()
            self.workspace.feedback(str(exc))

    def save_report(self):
        if not self.data:
            raise ValueError("Select an aerodynamic surface first")
        path, _ = self.workspace.QtWidgets.QFileDialog.getSaveFileName(
            self.workspace.window,
            "Save aerodynamic screening",
            "",
            "JSON report (*.json)",
        )
        if path:
            from pathlib import Path

            Path(path).write_text(
                json.dumps(
                    {
                        "kind": "native_geometry_and_kinematic_screening",
                        "section": self.data,
                        "screening": self.screening,
                        "air_path_notice": FLOW_NOTICE,
                        "CFD": "not_run",
                        "physical_validation": "not_established",
                    },
                    indent=2,
                )
                + "\n"
            )
            self.workspace.feedback("Aerodynamic screening report saved")
