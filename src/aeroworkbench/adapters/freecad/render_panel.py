"""Modeless revision-bound CPU preview; owned worker never touches CAD objects."""

import threading
from pathlib import Path

from aeroworkbench.adapters.blender import default_executable, render_job
from aeroworkbench.adapters.process_metrics import admission_bytes, own_process_memory
from aeroworkbench.adapters.runtime_state import get_runtime
from aeroworkbench.commands.inspection import GetProjectState
from aeroworkbench.commands.rendering import PrepareRender
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.rendering import RenderSettings, SavedCamera

from .host import ensure_main_thread
from .service import create_dispatcher

_dialog = None
_worker = None
_quit_connected = False
last_scene = None
last_render = None


def _shutdown():
    if _worker is not None:
        _worker[1].set()
        _worker[0].join(timeout=3)


def show_render():
    global _dialog, _quit_connected
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtCore, QtGui, QtWidgets

    import FreeCAD as App

    if _dialog is not None and _dialog.isVisible():
        _dialog.raise_()
        _dialog.activateWindow()
        return
    if _worker is not None and _worker[0].is_alive():
        QtWidgets.QMessageBox.information(
            Gui.getMainWindow(), "Render preview", "Previous renderer is stopping."
        )
        return
    if _dialog is not None:
        _dialog.deleteLater()
    _dialog = None
    dispatcher = create_dispatcher()
    result = dispatcher.execute(GetProjectState())
    selected = [obj for obj in Gui.Selection.getSelection() if hasattr(obj, "Shape")]
    doc = App.ActiveDocument
    scope = "Selected components"
    if result.status == "ok" and not selected:
        managed = {item.object_id for item in result.data.objects}
        selected = [
            obj
            for obj in doc.Objects
            if hasattr(obj, "Shape") and getattr(obj, "StableId", None) in managed
        ]
        scope = "All managed project components (no solid selected)"
    if (
        result.status != "ok"
        or not selected
        or len(selected) > 16
        or any(
            obj.Document is not doc
            or not getattr(obj, "StableId", None)
            or not any(item.object_id == obj.StableId for item in result.data.objects)
            for obj in selected
        )
    ):
        QtWidgets.QMessageBox.information(
            Gui.getMainWindow(),
            "Render preview",
            "Select1–16 managed solid components in the active project.",
        )
        return
    ids = tuple(obj.StableId for obj in selected)
    revision = result.data.revision
    runtime = get_runtime()
    if not _quit_connected:
        QtCore.QCoreApplication.instance().aboutToQuit.connect(_shutdown)
        _quit_connected = True
    dialog = _dialog = QtWidgets.QDialog(Gui.getMainWindow())
    dialog.setObjectName("AeroRenderPreviewDialog")
    dialog.setWindowTitle("CPU render preview")
    dialog.resize(760, 720)
    layout = QtWidgets.QVBoxLayout(dialog)
    context = QtWidgets.QLabel(
        f"{scope}: {len(ids)} · geometry revision {revision.number}\n"
        + ", ".join(obj.Label for obj in selected)[:240]
        + "\n"
        "Appearance palette: blue, copper, green by component order; derived only.",
        dialog,
    )
    context.setObjectName("AeroRenderSourceContext")
    context.setTextFormat(QtCore.Qt.PlainText)
    context.setWordWrap(True)
    layout.addWidget(context)
    form = QtWidgets.QFormLayout()
    camera = SavedCamera()
    eye = QtWidgets.QLineEdit(", ".join(str(v) for v in camera.eye_cad_mm), dialog)
    eye.setAccessibleName("Camera eye CAD mm")
    target = QtWidgets.QLineEdit(
        ", ".join(str(v) for v in camera.target_cad_mm), dialog
    )
    target.setAccessibleName("Camera target CAD mm")
    form.addRow("Camera eye X,Y,Z mm", eye)
    form.addRow("Camera target X,Y,Z mm", target)
    fov = QtWidgets.QDoubleSpinBox(dialog)
    fov.setRange(15, 80)
    fov.setValue(40)
    fov.setAccessibleName("Vertical field of view degrees")
    form.addRow("Vertical field of view °", fov)
    quality = QtWidgets.QComboBox(dialog)
    quality.setAccessibleName("CPU preview quality")
    quality.addItem("640 × 480 ·16 samples · CPU, one thread", (640, 480, 16))
    quality.addItem("320 × 240 ·8 samples · CPU, one thread", (320, 240, 8))
    form.addRow("Preview", quality)
    executable = QtWidgets.QLineEdit(str(default_executable()), dialog)
    executable.setAccessibleName("Blender executable")
    form.addRow("Blender4.5.16", executable)
    layout.addLayout(form)
    status = QtWidgets.QLabel(
        "Ready. The camera is saved with the derived scene.", dialog
    )
    status.setObjectName("AeroRenderStatus")
    status.setAccessibleName("Render result")
    status.setTextFormat(QtCore.Qt.PlainText)
    status.setWordWrap(True)
    layout.addWidget(status)
    preview = QtWidgets.QLabel("Rendered preview appears here", dialog)
    preview.setObjectName("AeroRenderedImage")
    preview.setAlignment(QtCore.Qt.AlignCenter)
    preview.setMinimumHeight(220)
    layout.addWidget(preview, 1)
    buttons = QtWidgets.QDialogButtonBox(dialog)
    start = buttons.addButton("Render", QtWidgets.QDialogButtonBox.ActionRole)
    stop = buttons.addButton("Stop", QtWidgets.QDialogButtonBox.ActionRole)
    close = buttons.addButton("Close", QtWidgets.QDialogButtonBox.RejectRole)
    stop.setEnabled(False)
    layout.addWidget(buttons)
    timer = QtCore.QTimer(dialog)
    timer.setInterval(100)
    pending = [None]
    displayed = [False]

    def render():
        global _worker, last_scene, last_render
        try:
            if App.ActiveDocument is not doc or any(
                doc.getObject(o.Name) is not o for o in selected
            ):
                raise ValueError("Bound source changed; reopen the render form")
            if not Path(executable.text()).is_file():
                raise ValueError(
                    "Blender dependency unavailable; select its installed executable"
                )
            saved = SavedCamera(
                tuple(float(v.strip()) for v in eye.text().split(",")),
                tuple(float(v.strip()) for v in target.text().split(",")),
                fov.value(),
            )
            width, height, samples = quality.currentData()
            start.setEnabled(False)
            close.setEnabled(False)
            try:
                last_scene = dispatcher.execute(
                    PrepareRender(
                        ids, revision.id, saved, RenderSettings(width, height, samples)
                    )
                )
            finally:
                close.setEnabled(True)
            if last_scene.status != "ok":
                raise ValueError(last_scene.error.message)
            if not dialog.isVisible():
                return
            directory = last_scene.data.directory
            executable_path = executable.text()
            cancel, reply = threading.Event(), {}
            current = admission_bytes(own_process_memory())
            last_render = None
            preview.clear()
            preview.setText("Rendering…")
            status.setText(
                f"CPU renderer running · source revision {revision.number}\n"
                f"{revision.id}"
            )

            def run():
                try:
                    with runtime.admission.claim(current):
                        reply["data"] = render_job(directory, executable_path, cancel)
                except Exception as exc:
                    reply["error"] = str(exc)[:1200]

            thread = threading.Thread(target=run, name="AeroCPUStill", daemon=True)
            pending[0] = _worker = (thread, cancel, reply)
            displayed[0] = False
            timer.setInterval(100)
            stop.setEnabled(True)
            thread.start()
            timer.start()
        except (ValueError, OSError, RuntimeError) as exc:
            start.setEnabled(True)
            status.setText(str(exc))

    def poll():
        global last_render
        thread, _, reply = pending[0]
        if thread.is_alive():
            return
        stop.setEnabled(False)
        start.setEnabled(True)
        last_render = reply
        if "error" in reply:
            timer.stop()
            status.setText(reply["error"])
            preview.clear()
            return
        data = reply["data"]
        if not displayed[0]:
            image = QtGui.QPixmap(data["image_path"])
            preview.setPixmap(
                image.scaled(
                    680, 380, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation
                )
            )
            displayed[0] = True
            timer.setInterval(500)
        # Keep the completed preview's provenance current after later edits or
        # document switches. Reading canonical metadata avoids rebuilding or
        # inspecting CAD while another main-thread command is in progress.
        matching = False
        if App.ActiveDocument is doc:
            try:
                matching = (
                    Project.from_json(doc.AeroProject.ProjectJSON).geometry.id
                    == revision.id
                )
            except (AttributeError, RuntimeError, ValueError):
                pass
        suffix = (
            "Source revision still current."
            if matching
            else "Source changed; this image belongs to the recorded earlier revision."
        )
        status.setText(
            f"Rendered revision {revision.number} ({revision.id})\n"
            f"{data['render_ms'] / 1000:.2f}s CPU · "
            f"{suffix}\n{data['image_path']}"
        )

    def cancel():
        if pending[0] is not None:
            pending[0][1].set()
            status.setText("Stopping owned renderer…")

    def finish():
        cancel()
        timer.stop()

    start.clicked.connect(render)
    stop.clicked.connect(cancel)
    close.clicked.connect(dialog.reject)
    timer.timeout.connect(poll)
    dialog.finished.connect(finish)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
