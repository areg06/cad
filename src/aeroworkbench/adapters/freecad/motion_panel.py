"""Interactive linked-motion and detached-part inspection controls."""

import time

from aeroworkbench.domain.engine_motion import FIXED, HP, LP, MOTOR, rotation_step

from .engine_motion import EngineMotion
from .execution import _COMMANDS, native_command


class MotionControls:
    def __init__(self, workspace, parent):
        self.workspace = workspace
        self.motion = EngineMotion()
        self.doc = None
        self.selected = None
        self.context = None
        self.driver = LP
        self.last_angle = 0.0
        self.last_frame = 0.0
        self.last_pressure = 0.0
        self.playing = False
        self.updating = False
        q, core = workspace.QtWidgets, workspace.QtCore
        self.widget = q.QGroupBox("Motion preview", parent)
        self.widget.setObjectName("AeroMotionPanel")
        layout = q.QVBoxLayout(self.widget)
        self.note = workspace._label("", "AeroQuietText")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.connected = q.QCheckBox("Move connected parts", self.widget)
        self.connected.setChecked(True)
        self.connected.toggled.connect(lambda: workspace.perform(self.mode_changed))
        layout.addWidget(self.connected)
        form = q.QFormLayout()
        self.speed = q.QDoubleSpinBox(self.widget)
        self.speed.setRange(0.5, 60)
        self.speed.setValue(6)
        self.speed.setDecimals(1)
        self.speed.setSuffix(" RPM")
        self.speed.setAccessibleName("Preview speed")
        form.addRow("Speed", self.speed)
        self.axis = q.QComboBox(self.widget)
        self.axis.addItems(("X axis", "Y axis", "Z axis"))
        self.axis.setAccessibleName("Part rotation axis")
        self.axis.currentIndexChanged.connect(
            lambda: workspace.perform(self.axis_changed)
        )
        form.addRow("Part axis", self.axis)
        self.angle = q.QDoubleSpinBox(self.widget)
        self.angle.setRange(0, 360)
        self.angle.setDecimals(1)
        self.angle.setSuffix("°")
        self.angle.setAccessibleName("Turn angle")
        self.angle.valueChanged.connect(self._angle_entered)
        form.addRow("Turn", self.angle)
        layout.addLayout(form)
        self.slider = q.QSlider(core.Qt.Horizontal, self.widget)
        self.slider.setRange(0, 360)
        self.slider.setAccessibleName("Turn selected part")
        self.slider.valueChanged.connect(self._angle_entered)
        layout.addWidget(self.slider)
        row = q.QHBoxLayout()
        self.start = workspace._button("Start animation", self.toggle, "AeroPrimary")
        self.reset_button = workspace._button("Reset pose", self.reset)
        row.addWidget(self.start)
        row.addWidget(self.reset_button)
        layout.addLayout(row)
        self.timer = core.QTimer(workspace.window)
        self.timer.setObjectName("AeroMotionTimer")
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)
        self.widget.hide()

    def _show_angle(self, value):
        self.updating = True
        try:
            self.last_angle = value
            self.angle.setValue(value)
            self.slider.setValue(round(value))
        finally:
            self.updating = False

    def _phase(self):
        if not self.connected.isChecked():
            return self.motion.inspection_angle
        return self.motion.state.angle(self.driver) if self.driver != FIXED else 0.0

    def sync(self, doc, selected):
        available = EngineMotion.available(doc)
        self.widget.setVisible(
            available and self.workspace.engine_tabs.currentWidget() is self.widget
        )
        self.workspace.animate_button.setEnabled(available)
        if not available:
            self.close()
            return
        previous = self.motion.signature
        self.motion.bind(doc)
        obj = selected[0] if len(selected) == 1 else None
        context = (
            doc.Name,
            obj.Name if obj else None,
            len(selected),
            self.motion.signature,
        )
        if context != self.context or previous != self.motion.signature:
            self.pause()
            if self.motion.inspected is not None:
                self.motion.reset()
            self.doc, self.selected, self.context = doc, obj, context
            self._target()
            self._show_angle(self._phase())
        self._labels()

    def _target(self):
        if self.connected.isChecked():
            self.driver = (
                LP
                if self.selected is None or self.selected is self.doc.PrintableEngine
                else self.motion.group(self.selected)
            )
        else:
            self.driver = FIXED

    def _labels(self):
        linked = self.connected.isChecked()
        valid = (self.driver != FIXED) if linked else self.selected in self.motion.parts
        self.start.setEnabled(valid)
        self.slider.setEnabled(valid)
        self.angle.setEnabled(valid)
        self.speed.setEnabled(valid)
        self.axis.setEnabled(not linked and valid)
        label = "Pause animation" if self.playing else "Start animation"
        self.start.setText(label)
        self.start.setAccessibleName(label)
        self.workspace.animate_button.setText("Pause" if self.playing else "Animate")
        self.workspace.animate_button.setAccessibleName(
            "Pause animation" if self.playing else "Animate engine"
        )
        if not linked:
            description = (
                "Turn one part about its centre; connections released."
                if valid
                else "Select one individual part in Components."
            )
        elif self.driver == LP:
            description = (
                "LP shaft: fan, four LPC stages and four LPT stages turn together. "
                "HP shaft stays independent."
                if self.motion.institute_axial
                else "LP shaft: fan, booster and both LP turbines turn together. "
                "HP shaft stays independent."
                if self.motion.private_jet
                else "LP shaft: fan, LPC and LPT move together. Motor pulley turns2×."
            )
        elif self.driver == HP:
            description = (
                "HP shaft: nine HPC stages and the HP turbine turn together. "
                "LP shaft stays independent."
                if self.motion.institute_axial
                else "HP shaft: impeller, slinger and HP turbine turn together. "
                "LP shaft stays independent."
                if self.motion.private_jet
                else "HP shaft: HPC and HPT move together. LP shaft stays independent."
            )
        elif self.driver == MOTOR:
            description = (
                "Motor pulley drives the LP shaft through the2:1belt reduction."
            )
        else:
            description = (
                "This part is fixed to the casing. "
                "Uncheck Move connected parts to inspect it."
            )
        self.note.setText(
            description + " Visual kinematics; no force or collision simulation."
        )

    def _assembled(self):
        if self.workspace.exploded_view.active:
            self.workspace.exploded_view.clear()
            self.workspace.fit()
            self.workspace.schedule()

    def _turn(self, degrees):
        with native_command():
            self._assembled()
            if not self.connected.isChecked():
                self.workspace.airflow_controls.hide_overlay()
            if self.connected.isChecked():
                self.motion.turn(self.driver, degrees)
            else:
                self.motion.inspect(self.selected, self.axis.currentIndex(), degrees)

    def _angle_entered(self, value):
        if self.updating:
            return

        def apply():
            self.pause()
            self._turn(float(value) - self.last_angle)
            self._show_angle(float(value))

        self.workspace.perform(apply)

    def mode_changed(self):
        self.reset()
        self._target()
        self._labels()

    def axis_changed(self):
        if self.updating:
            return
        self.reset()

    def toggle(self):
        if self.playing:
            self.pause()
            return
        import FreeCAD as App

        if App.ActiveDocument is not self.doc:
            raise ValueError("Select a part in the active engine kit")
        self._turn(0)
        self.playing = True
        self.last_frame = time.monotonic()
        self.last_pressure = 0
        self.timer.start()
        self._labels()
        self.workspace.feedback("Motion preview · Pause or Reset pose to stop")

    def pause(self):
        self.playing = False
        self.timer.stop()
        self._labels()

    def reset(self):
        self.pause()
        self.motion.reset()
        self._show_angle(0.0)
        self.workspace.feedback("Motion preview reset")

    def close(self):
        self.pause()
        self.motion.clear()
        self.context = None
        self.doc = None
        self.selected = None

    def model_changed(self):
        self.close()

    def _tick(self):
        try:
            import FreeCAD as App

            now = time.monotonic()
            elapsed = now - self.last_frame
            self.last_frame = now
            if not self.workspace.active or App.ActiveDocument is not self.doc:
                self.close()
                return
            if self.workspace.window.isMinimized():
                self.pause()
                return
            if _COMMANDS.locked():
                return
            if now - self.last_pressure >= 1:
                from aeroworkbench.adapters.simulation_process import (
                    memory_pressure_flag,
                )

                self.last_pressure = now
                if memory_pressure_flag() != 1:
                    self.pause()
                    self.workspace.feedback(
                        "Animation paused: memory pressure; press Animate to resume"
                    )
                    return
            self._turn(rotation_step(self.speed.value(), elapsed))
            self._show_angle(self._phase())
        except Exception as exc:
            self.pause()
            self.workspace.feedback(str(exc))
