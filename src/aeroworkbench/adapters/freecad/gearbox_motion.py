"""Transient gearbox kinematics in the native viewport; no CAD placement edits."""

import json
import math
import time

from aeroworkbench.domain.gearbox import AXIS_X, angles

from .host import ensure_main_thread

ROTATING = {
    "Shaft1": 1,
    "G1_Input_37_RH": 1,
    "Shaft2": 2,
    "G2_Intermediate_156_LH": 2,
    "G3_Intermediate_33_Spur": 2,
    "Shaft3": 3,
    "G4_Output_127_Spur": 3,
}


def available(doc):
    return bool(
        doc is not None
        and doc.getObject("GearboxMotionPreview") is not None
        and all(doc.getObject(name) is not None for name in ROTATING)
    )


class GearboxView:
    def __init__(self, doc):
        from pivy import coin

        ensure_main_thread()
        self.doc = doc
        self.phi = 0.0
        self.exploded = False
        self.rotations = {}
        self.attachments = []
        self.markers = []
        self.offsets = json.loads(doc.GearboxMotionPreview.ExplodedOffsetsJSON)
        for shaft in (1, 2, 3):
            node = coin.SoTransform()
            node.ref()
            node.center.setValue(AXIS_X[shaft], 0, 0)
            self.rotations[shaft] = node
        for name in self.offsets:
            obj = doc.getObject(name)
            if obj is None:
                continue
            root = obj.ViewObject.RootNode
            root.ref()
            offset = coin.SoTransform()
            offset.ref()
            shaft = ROTATING.get(name)
            if shaft is not None:
                root.insertChild(self.rotations[shaft], 0)
            root.insertChild(offset, 0)
            self.attachments.append((obj, root, offset, shaft))
        # Small display-only dots make direction visible on circular gear faces.
        for name, r, z in (
            ("G1_Input_37_RH", 32, 125.4),
            ("G2_Intermediate_156_LH", 146, 122.9),
            ("G3_Intermediate_33_Spur", 32, 240.4),
            ("G4_Output_127_Spur", 144, 237.9),
        ):
            shaft = ROTATING[name]
            marker = coin.SoSeparator()
            marker.ref()
            material = coin.SoMaterial()
            color = {
                1: (0.95, 0.18, 0.12),
                2: (0.15, 0.48, 0.95),
                3: (0.15, 0.78, 0.34),
            }[shaft]
            material.diffuseColor.setValue(*color)
            material.emissiveColor.setValue(*(v * 0.25 for v in color))
            position = coin.SoTranslation()
            position.translation.setValue(AXIS_X[shaft] + r, 0, z)
            sphere = coin.SoSphere()
            sphere.radius = 2.3
            marker.addChild(material)
            marker.addChild(position)
            marker.addChild(sphere)
            root = doc.getObject(name).ViewObject.RootNode
            root.addChild(marker)
            self.markers.append((root, marker))
        self.set(0)

    def set(self, phi, exploded=None):
        from pivy import coin

        ensure_main_thread()
        if not math.isfinite(phi):
            raise ValueError("Finite input angle required")
        if exploded is not None:
            self.exploded = bool(exploded)
        for shaft, angle in enumerate(angles(phi), 1):
            self.rotations[shaft].rotation.setValue(
                coin.SbVec3f(0, 0, 1), math.radians(angle % 360)
            )
        for obj, _, offset, _ in self.attachments:
            offset.translation.setValue(
                *(self.offsets[obj.Name] if self.exploded else (0, 0, 0))
            )
        self.phi = phi

    def clear(self):
        ensure_main_thread()
        for root, marker in self.markers:
            index = root.findChild(marker)
            if index >= 0:
                root.removeChild(index)
            marker.unref()
        self.markers.clear()
        for _, root, offset, shaft in self.attachments:
            for node in (offset, self.rotations.get(shaft)):
                if node is not None:
                    index = root.findChild(node)
                    if index >= 0:
                        root.removeChild(index)
            offset.unref()
            root.unref()
        self.attachments.clear()
        for node in self.rotations.values():
            node.unref()
        self.rotations.clear()


def create_controls(doc, parent, workspace):
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    import FreeCAD as App
    from aeroworkbench.adapters.process_metrics import own_process_memory
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    class Controller(QtWidgets.QWidget):
        def __init__(self):
            super().__init__(parent)
            self.setObjectName("AeroGearboxMotionControls")
            self.view = GearboxView(doc)
            self.playing = False
            self.closed = False
            self.frames = 0
            self.last_time = 0.0
            self.last_sample = 0.0
            self.samples = []
            self.baseline = {
                obj.Name: list(obj.Placement.toMatrix().A)
                for obj, _, _, _ in self.view.attachments
            }
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(QtWidgets.QLabel("<b>Gearbox animation</b>"))
            note = QtWidgets.QLabel(
                "Input/output: same direction\nStage ratios: −37/156 and −33/127\n"
                "Overall reduction: 16.226:1"
            )
            note.setWordWrap(True)
            layout.addWidget(note)
            form = QtWidgets.QFormLayout()
            self.speed = QtWidgets.QDoubleSpinBox()
            self.speed.setRange(0.5, 60)
            self.speed.setValue(12)
            self.speed.setSuffix(" RPM")
            self.speed.setAccessibleName("Gearbox preview input speed")
            self.speed.valueChanged.connect(self.show_speed)
            form.addRow("Preview input speed", self.speed)
            layout.addLayout(form)
            self.ratios = QtWidgets.QLabel()
            self.ratios.setWordWrap(True)
            layout.addWidget(self.ratios)
            row = QtWidgets.QHBoxLayout()
            self.start = QtWidgets.QPushButton("Start animation")
            self.start.setAccessibleName("Start gearbox animation")
            self.start.clicked.connect(self.toggle)
            self.reset = QtWidgets.QPushButton("Reset pose")
            self.reset.clicked.connect(self.reset_pose)
            row.addWidget(self.start)
            row.addWidget(self.reset)
            layout.addLayout(row)
            self.phase = QtWidgets.QLabel()
            self.phase.setWordWrap(True)
            layout.addWidget(self.phase)
            label = QtWidgets.QLabel(
                "Visual kinematics · coloured dots track each shaft.\n"
                "Housing and bearing supports stay fixed."
            )
            label.setWordWrap(True)
            layout.addWidget(label)
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(33)
            self.timer.timeout.connect(self.tick)
            self.show_speed()
            self.show_phase()

        def show_speed(self, *args):
            rpm = self.speed.value()
            output = angles(rpm)
            self.ratios.setText(
                f"Intermediate: {output[1]:.3f} RPM\nOutput: {output[2]:.3f} RPM"
            )

        def show_phase(self):
            a, b, c = angles(self.view.phi)
            self.phase.setText(
                f"Input {a % 360:.1f}°\nIntermediate {b % 360:.1f}° · "
                f"Output {c % 360:.1f}°"
            )

        def pause(self):
            self.timer.stop()
            self.playing = False
            self.start.setText("Start animation")
            self.start.setAccessibleName("Start gearbox animation")
            workspace.schedule()

        def toggle(self):
            if self.playing:
                self.pause()
                return
            if self.view.exploded:
                self.view.set(self.view.phi, False)
            self.playing = True
            self.last_time = time.monotonic()
            self.timer.start()
            self.start.setText("Pause animation")
            self.start.setAccessibleName("Pause gearbox animation")
            workspace.schedule()

        def tick(self):
            try:
                if not workspace.active or App.ActiveDocument is not doc:
                    self.pause()
                    return
                now = time.monotonic()
                dt = min(0.15, max(0, now - self.last_time))
                self.last_time = now
                if now - self.last_sample >= 1:
                    sample = own_process_memory()
                    sample["pressure"] = memory_pressure_flag()
                    sample["system_pressure_measured"] = True
                    self.samples.append(sample)
                    self.samples = self.samples[-120:]
                    self.last_sample = now
                    if (
                        sample["pressure"] not in (1, 2)
                        or max(
                            sample["rss_bytes"], sample["physical_footprint_bytes"] or 0
                        )
                        > 768 * 1024 * 1024
                    ):
                        self.pause()
                        workspace.feedback("Preview paused at the memory budget")
                        return
                self.view.set(self.view.phi + self.speed.value() * 6 * dt)
                self.frames += 1
                self.show_phase()
            except Exception as exc:
                self.pause()
                workspace.feedback(str(exc))

        def reset_pose(self):
            self.pause()
            self.view.set(0, False)
            self.show_phase()

        def toggle_exploded(self):
            self.pause()
            self.view.set(self.view.phi, not self.view.exploded)
            Gui.activeDocument().activeView().fitAll()
            workspace.schedule()

        def closeEvent(self, event):
            if not self.closed:
                self.pause()
                self.view.clear()
                self.closed = True
            super().closeEvent(event)

    return Controller()
