"""Bound-source print planning with explicit assumptions and local slicer review."""

import threading
from pathlib import Path

from aeroworkbench.adapters.process_metrics import admission_bytes, own_process_memory
from aeroworkbench.adapters.runtime_state import get_runtime
from aeroworkbench.adapters.slicer import check_print_set, default_executable
from aeroworkbench.commands.inspection import GetProjectState
from aeroworkbench.commands.printing import PreparePrint
from aeroworkbench.domain.model import Project, WingComponent
from aeroworkbench.domain.printing import PrinterProfile, PrintSection

from .host import ensure_main_thread
from .service import create_dispatcher

_dialog = None
_worker = None
last_result = None
last_slicer_result = None


def show_print():
    global _dialog
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtCore, QtGui, QtWidgets

    import FreeCAD as App

    if _dialog is not None and _dialog.isVisible():
        _dialog.raise_()
        return
    if _worker is not None and _worker[0].is_alive():
        QtWidgets.QMessageBox.information(
            Gui.getMainWindow(),
            "Print preparation",
            "Previous slicer check is stopping.",
        )
        return
    if _dialog is not None:
        _dialog.deleteLater()
    _dialog = None
    dispatcher = create_dispatcher()
    state = dispatcher.execute(GetProjectState())
    selected = Gui.Selection.getSelection()
    doc = App.ActiveDocument
    object_id = getattr(selected[0], "StableId", None) if len(selected) == 1 else None
    component = None
    if state.status == "ok" and object_id:
        project = Project.from_json(doc.AeroProject.ProjectJSON)
        component = next(
            (c for c in project.geometry.components if c.id == object_id), None
        )
    if not isinstance(component, WingComponent) or selected[0].Document is not doc:
        QtWidgets.QMessageBox.information(
            Gui.getMainWindow(),
            "Print preparation",
            "Select one managed baseline wing.",
        )
        return
    obj, revision = selected[0], state.data.revision
    dialog = _dialog = QtWidgets.QDialog(Gui.getMainWindow())
    dialog.setObjectName("AeroPrintPreparationDialog")
    dialog.setWindowTitle("Prepare wing print trial")
    dialog.resize(660, 680)
    layout = QtWidgets.QVBoxLayout(dialog)
    context = QtWidgets.QLabel(
        f"{obj.Label} · source revision {revision.number}\n"
        "Derived parts preserve the engineering master. Physical print/fit: PENDING.",
        dialog,
    )
    context.setTextFormat(QtCore.Qt.PlainText)
    context.setWordWrap(True)
    layout.addWidget(context)
    tabs = QtWidgets.QTabWidget(dialog)
    layout.addWidget(tabs)
    forms = []
    for title in ("Printer assumptions", "Section and fit"):
        page = QtWidgets.QWidget(dialog)
        form = QtWidgets.QFormLayout(page)
        tabs.addTab(page, title)
        forms.append(form)
    profile_form, section_form = forms

    def line(form, label, value):
        widget = QtWidgets.QLineEdit(value, dialog)
        widget.setAccessibleName(label)
        form.addRow(label, widget)
        return widget

    def spin(form, label, value, low, high, decimals=2):
        widget = QtWidgets.QDoubleSpinBox(dialog)
        widget.setAccessibleName(label)
        widget.setDecimals(decimals)
        widget.setRange(low, high)
        widget.setValue(value)
        form.addRow(label, widget)
        return widget

    demo = QtWidgets.QLabel("DEMONSTRATION PROFILE — not your printer", dialog)
    demo.setWordWrap(True)
    profile_form.addRow(demo)
    supplied = QtWidgets.QCheckBox(
        "These values describe my actual printer/process", dialog
    )
    profile_form.addRow(supplied)
    supplied.toggled.connect(
        lambda yes: demo.setText(
            "USER-SUPPLIED PROFILE — physical fit PENDING"
            if yes
            else "DEMONSTRATION PROFILE — not your printer"
        )
    )
    name = line(profile_form, "Profile name", "Configurable demonstration")
    volume = [
        spin(profile_form, f"Build {axis} mm", v, 10, 3000)
        for axis, v in zip("XYZ", (220, 220, 250))
    ]
    profile_form.addRow(
        QtWidgets.QLabel("Process: FDM (initial supported process)", dialog)
    )
    material = line(profile_form, "Material", "PLA demonstration")
    nozzle = spin(profile_form, "Nozzle mm", 0.4, 0.01, 20)
    layer = spin(profile_form, "Layer height mm", 0.2, 0.01, 20)
    feature = spin(profile_form, "Minimum feature mm", 0.8, 0.01, 20)
    wall = spin(profile_form, "Minimum wall mm", 0.8, 0.01, 20)
    side = QtWidgets.QComboBox(dialog)
    side.setAccessibleName("Wing half")
    side.addItems(("left", "right"))
    section_form.addRow("Wing half", side)
    start = spin(section_form, "Start from center mm", 50, 0, 100000)
    end = spin(section_form, "End from center mm", 150, 0.1, 100000)
    pieces = QtWidgets.QSpinBox(dialog)
    pieces.setAccessibleName("Split piece count")
    pieces.setRange(1, 6)
    pieces.setValue(2)
    section_form.addRow("Split piece count", pieces)
    alignment = QtWidgets.QCheckBox("Add alignment pins and sockets", dialog)
    section_form.addRow(alignment)
    pin_d = spin(section_form, "Pin diameter mm", 3, 1, 10)
    pin_l = spin(section_form, "Pin length mm", 4, 1, 15)
    gap = spin(section_form, "Diametral clearance mm", 0.3, 0.05, 2)
    axial = spin(section_form, "Axial clearance mm", 0.2, 0.05, 2)
    finite = QtWidgets.QCheckBox(
        "Trim derived trailing edge to finite thickness", dialog
    )
    section_form.addRow(finite)
    thickness = spin(section_form, "Trailing edge target mm", 1, 0.1, 5)
    thickness.setEnabled(False)
    finite.toggled.connect(thickness.setEnabled)
    coupon = QtWidgets.QCheckBox("Include separate male/female fit coupons", dialog)
    coupon.setChecked(True)
    section_form.addRow(coupon)
    notice = QtWidgets.QLabel(
        "Wall checks sample CAD-Z material rays and socket rings; unsampled features "
        "remain unverified. Sharp trailing edges trigger a readiness warning.",
        dialog,
    )
    notice.setWordWrap(True)
    section_form.addRow(notice)
    slicer_path = QtWidgets.QLineEdit(str(default_executable()), dialog)
    slicer_path.setAccessibleName("PrusaSlicer executable")
    layout.addWidget(slicer_path)
    status = QtWidgets.QPlainTextEdit(dialog)
    status.setObjectName("AeroPrintStatus")
    status.setAccessibleName("Print preparation result")
    status.setReadOnly(True)
    status.setMaximumHeight(130)
    layout.addWidget(status)
    buttons = QtWidgets.QDialogButtonBox(dialog)
    generate = buttons.addButton("Generate set", QtWidgets.QDialogButtonBox.ActionRole)
    check = buttons.addButton("Check in slicer", QtWidgets.QDialogButtonBox.ActionRole)
    sheet = buttons.addButton(
        "Measurement sheet", QtWidgets.QDialogButtonBox.ActionRole
    )
    close = buttons.addButton("Close", QtWidgets.QDialogButtonBox.RejectRole)
    check.setEnabled(False)
    sheet.setEnabled(False)
    layout.addWidget(buttons)
    outcome = [None]
    timer = QtCore.QTimer(dialog)
    timer.setInterval(100)
    pending = [None]

    def create():
        global last_result
        try:
            if App.ActiveDocument is not doc or doc.getObject(obj.Name) is not obj:
                raise ValueError(
                    "Activate the bound engineering source and reopen this dialog"
                )
            request = PreparePrint(
                object_id,
                revision.id,
                PrinterProfile(
                    name.text(),
                    tuple(v.value() for v in volume),
                    "FDM",
                    material.text(),
                    nozzle.value(),
                    layer.value(),
                    feature.value(),
                    wall.value(),
                    not supplied.isChecked(),
                ),
                PrintSection(
                    side.currentText(),
                    start.value(),
                    end.value(),
                    pieces.value(),
                    alignment.isChecked(),
                    pin_d.value(),
                    pin_l.value(),
                    gap.value(),
                    axial.value(),
                    thickness.value() if finite.isChecked() else None,
                    coupon.isChecked(),
                ),
            )
            generate.setEnabled(False)
            close.setEnabled(False)
            try:
                last_result = dispatcher.execute(request)
            finally:
                generate.setEnabled(True)
                close.setEnabled(True)
            if last_result.status != "ok":
                raise ValueError(last_result.error.message)
            outcome[0] = last_result.data
            check.setEnabled(True)
            sheet.setEnabled(True)
            lines = [
                f"Digital: {outcome[0].digital_status}; physical fit: PENDING",
                "Assembly: numbered wing pieces from root to tip; test coupons first.",
            ]
            for part in outcome[0].parts:
                dims = " × ".join(
                    f"{v:.3f}" for v in part["print_bounds"]["dimensions_mm"]
                )
                lines.append(
                    f"{part['label']}: {dims} mm; build fit {part['build_volume_fit']}"
                )
                lines.append(
                    f"  supported feature {part['checks']['minimum_feature_pass']}; "
                    f"wall check {part['checks']['wall_sampling_pass']}"
                )
            lines.append(outcome[0].output_dir)
            status.setPlainText("\n".join(lines))
            # Native document activation can raise the main window over this form.
            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
        except (ValueError, OSError, ReferenceError, RuntimeError) as exc:
            status.setPlainText(str(exc))

    def start_check():
        global _worker
        runtime = get_runtime()
        directory, executable = outcome[0].output_dir, slicer_path.text()
        cancelled, result = threading.Event(), {}
        current = admission_bytes(own_process_memory())

        def run():
            try:
                with runtime.admission.claim(current):
                    result["data"] = check_print_set(directory, executable, cancelled)
            except Exception as exc:
                result["error"] = str(exc)[:1200]

        worker = threading.Thread(target=run, name="AeroSlicerImport", daemon=True)
        pending[0] = _worker = (worker, cancelled, result)
        check.setEnabled(False)
        generate.setEnabled(False)
        status.appendPlainText("Importing labelled parts in the local slicer…")
        worker.start()
        timer.start()

    def poll():
        global last_slicer_result
        worker, _, result = pending[0]
        if worker.is_alive():
            return
        timer.stop()
        check.setEnabled(True)
        generate.setEnabled(True)
        last_slicer_result = result
        if "error" in result:
            status.appendPlainText("Slicer check: " + result["error"])
        else:
            status.appendPlainText(
                f"Slicer import PASS: {len(result['data']['parts'])} parts; "
                "mm dimensions and manifold meshes agree. Physical fit: PENDING."
            )

    def finish():
        if pending[0] is not None:
            pending[0][1].set()
        timer.stop()

    generate.clicked.connect(create)
    check.clicked.connect(start_check)
    sheet.clicked.connect(
        lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(
                str(Path(outcome[0].output_dir) / "measurement-sheet.html")
            )
        )
    )
    close.clicked.connect(dialog.reject)
    timer.timeout.connect(poll)
    dialog.finished.connect(finish)
    # Return from the host command before any later native document activation.
    # A modal exec keeps FreeCAD's command/wait state alive across the preview open.
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
