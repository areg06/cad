"""Native Qt controls and transient Coin preview; saved CAD stays assembled."""

import json
import math
import time
from pathlib import Path

from aeroworkbench.domain.coursework_mechanism import MechanismSpec, poses, position

from .coursework_mechanism import COLORS
from .host import ensure_main_thread


class MechanismView:
    def __init__(self, doc):
        from pivy import coin

        ensure_main_thread()
        self.doc = doc
        self.spec = MechanismSpec(**json.loads(doc.CourseworkMechanism.SpecJSON))
        self.original = poses(0, self.spec)
        self.nodes = []
        self.phi = 0.0
        self.exploded = False
        for obj in doc.CourseworkMechanism.Group:
            node = coin.SoTransform()
            node.ref()
            root = obj.ViewObject.RootNode
            root.ref()
            root.insertChild(node, 0)
            self.nodes.append((obj, root, node))

    def set(self, phi, exploded=False):
        from pivy import coin

        ensure_main_thread()
        if not math.isfinite(phi):
            raise ValueError("Finite crank angle required")
        current = poses(phi, self.spec)
        for obj, _, node in self.nodes:
            x, y, deg = current[obj.MotionGroup]
            x0, y0, deg0 = self.original[obj.MotionGroup]
            delta = math.radians(deg - deg0)
            dx = x - x0 * math.cos(delta) + y0 * math.sin(delta)
            dy = y - x0 * math.sin(delta) - y0 * math.cos(delta)
            dz = 0.0
            if exploded:
                name = obj.Label
                if name.startswith("HW-"):
                    dx += 16
                    dz = -15 if "screw" in name else 85
                    if "washer" in name:
                        dz = 65 if name.endswith("-1") else 55
                elif name.startswith("08-"):
                    dz = 35
                elif name.startswith("09-"):
                    dz = 52
                elif name.startswith(("10-", "11-")):
                    dz = 65 if name.startswith("11-") else -5
                elif obj.MotionGroup in ("coupler", "rod"):
                    dz = 75
                elif not name.startswith("01-"):
                    dz = 20
            node.translation.setValue(dx, dy, dz)
            node.rotation.setValue(coin.SbVec3f(0, 0, 1), delta)
        self.phi, self.exploded = phi % 360, exploded

    def clear(self):
        ensure_main_thread()
        for _, root, node in self.nodes:
            try:
                i = root.findChild(node)
                if i >= 0:
                    root.removeChild(i)
            finally:
                root.unref()
                node.unref()
        self.nodes.clear()


def show(model):
    """Open the mechanism in the established AeroWorkbench workspace."""
    import FreeCADGui as Gui

    import FreeCAD as App

    from .workbench import register_workbench
    from .workspace import current_workspace, show_workspace
    from .workspace_document import open_document

    ensure_main_thread()
    model = Path(model).resolve(strict=True)
    doc = next(
        (
            d
            for d in App.listDocuments().values()
            if d.FileName and Path(d.FileName).resolve() == model
        ),
        None,
    )
    if doc is None:
        doc = open_document(model)
    if doc.getObject("CourseworkMechanism") is None:
        raise ValueError("Open a coursework mechanism assembly")
    App.setActiveDocument(doc.Name)
    register_workbench()
    Gui.activateWorkbench("AeroWorkbench")
    show_workspace()
    workspace = current_workspace()
    workspace.expanded.add("parts")
    workspace.refresh()
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    return workspace.mechanism_controls


def create_controls(doc, parent, workspace):
    """Embedded inspector widget; document/workbench lifecycle belongs to Workspace."""
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    import FreeCAD as App

    ensure_main_thread()
    for obj in doc.CourseworkMechanism.Group:
        obj.ViewObject.ShapeColor = COLORS[
            "hardware"
            if not obj.Printable
            else "bearing"
            if obj.Label.startswith(("08-", "11-"))
            and getattr(doc.CourseworkMechanism, "DesignRevision", 1) >= 3
            else "spacer"
            if obj.Label.startswith(("08-", "09-", "10-"))
            else obj.MotionGroup
        ]
        obj.ViewObject.LineColor = (0.10, 0.12, 0.15)
        obj.ViewObject.DisplayMode = "Flat Lines"

    # View styles are presentation; the source assembly is never saved here.
    class Controller(QtWidgets.QWidget):
        def __init__(self):
            super().__init__(parent)
            self.setObjectName("AeroMechanismControls")
            self.view = MechanismView(doc)
            self.playing = False
            self.closed = False
            self.last_time = 0.0
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)
            title = QtWidgets.QLabel("<b>Six-link mechanism · Variant 1</b>")
            layout.addWidget(title)
            info = QtWidgets.QLabel("Turn crank AB to move all connected links.")
            info.setWordWrap(True)
            layout.addWidget(info)
            self.connection_note = QtWidgets.QLabel(
                "Scheme: 1 AB · 2 BC · 3 CDE · 4 EF · 5 F\n"
                "D: fixed pivot centre. CD and DE form one rigid 50° V lever."
            )
            self.connection_note.setWordWrap(True)
            layout.addWidget(self.connection_note)
            if getattr(doc.CourseworkMechanism, "DesignRevision", 1) >= 3:
                bearing_note = QtWidgets.QLabel(
                    "Revision3 ·12 metal pieces. Teal collars/sleeves are "
                    "printed plain bearings. Guide stop has two release hooks."
                )
                bearing_note.setWordWrap(True)
                layout.addWidget(bearing_note)
            if getattr(doc.CourseworkMechanism, "DesignRevision", 1) < 2:
                old = QtWidgets.QLabel(
                    "This is the earlier file with the extra C–E brace. "
                    "Open the corrected print-kit-v2 assembly."
                )
                old.setWordWrap(True)
                layout.addWidget(old)
            self.start = QtWidgets.QPushButton("Start animation")
            self.start.setObjectName("AeroPrimary")
            self.start.clicked.connect(self.toggle)
            layout.addWidget(self.start)
            self.angle = QtWidgets.QDoubleSpinBox()
            self.angle.setRange(0, 360)
            self.angle.setDecimals(1)
            self.angle.setSingleStep(5)
            self.angle.setSuffix("°")
            self.angle.valueChanged.connect(self.turn)
            layout.addWidget(
                QtWidgets.QLabel("Crank angle φ — change this to drive all links")
            )
            layout.addWidget(self.angle)
            self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            self.slider.setRange(0, 3600)
            self.slider.valueChanged.connect(lambda x: self.angle.setValue(x / 10))
            layout.addWidget(self.slider)
            self.speed = QtWidgets.QDoubleSpinBox()
            self.speed.setRange(0.5, 10)
            self.speed.setValue(4)
            self.speed.setSuffix(" RPM (preview)")
            layout.addWidget(self.speed)
            self.displacement = QtWidgets.QLabel()
            layout.addWidget(self.displacement)
            self.explode = QtWidgets.QPushButton("Explode parts")
            self.explode.clicked.connect(self.toggle_exploded)
            layout.addWidget(self.explode)
            self.reset = QtWidgets.QPushButton("Reset pose")
            self.reset.clicked.connect(self.reset_view)
            layout.addWidget(self.reset)
            views = QtWidgets.QHBoxLayout()
            top = QtWidgets.QPushButton("Top view")
            top.clicked.connect(lambda: Gui.activeDocument().activeView().viewTop())
            views.addWidget(top)
            iso = QtWidgets.QPushButton("3D view")
            iso.clicked.connect(
                lambda: Gui.activeDocument().activeView().viewAxonometric()
            )
            views.addWidget(iso)
            layout.addLayout(views)
            note = QtWidgets.QLabel(
                "Animation and Explode leave saved part placements assembled."
            )
            note.setWordWrap(True)
            layout.addWidget(note)
            layout.addStretch()
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(33)
            self.timer.timeout.connect(self.tick)

            class Observer:
                def slotDeletedDocument(_, deleted):
                    if deleted is doc:
                        self.close()

            self.observer = Observer()
            App.addDocumentObserver(self.observer)
            self.turn(0)

        def pause(self):
            self.timer.stop()
            self.playing = False
            self.start.setText("Start animation")
            workspace.schedule()

        def toggle(self):
            if self.playing:
                self.pause()
                return
            if self.view.exploded:
                self.toggle_exploded()
            self.playing = True
            self.last_time = time.monotonic()
            self.timer.start()
            self.start.setText("Pause animation")
            workspace.schedule()

        def tick(self):
            if App.ActiveDocument is not doc or doc.Name not in App.listDocuments():
                self.close()
                return
            now = time.monotonic()
            dt = min(0.1, max(0, now - self.last_time))
            self.last_time = now
            self.angle.setValue(
                (self.angle.value() + self.speed.value() * 6 * dt) % 360
            )

        def turn(self, phi):
            self.slider.blockSignals(True)
            self.slider.setValue(round(phi * 10))
            self.slider.blockSignals(False)
            self.view.set(phi, self.view.exploded)
            p, p0 = position(phi, self.view.spec), position(0, self.view.spec)
            travel = p0["F"][1] - p["F"][1]
            self.displacement.setText(f"Slider travel: {travel:.2f} mm")

        def toggle_exploded(self):
            self.pause()
            self.view.set(self.angle.value(), not self.view.exploded)
            self.explode.setText(
                "Reassemble" if self.view.exploded else "Explode parts"
            )
            Gui.activeDocument().activeView().fitAll()
            workspace.schedule()

        def reset_view(self):
            self.pause()
            self.view.set(0, False)
            self.explode.setText("Explode parts")
            self.angle.setValue(0)
            Gui.activeDocument().activeView().fitAll()
            workspace.schedule()

        def closeEvent(self, event):
            if not self.closed:
                self.pause()
                self.view.clear()
                App.removeDocumentObserver(self.observer)
                self.closed = True
            super().closeEvent(event)

    return Controller()
