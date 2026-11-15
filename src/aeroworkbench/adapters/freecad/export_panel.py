"""Selected-part export dialog with format settings and explicit overwrite review."""

from pathlib import Path

from aeroworkbench.adapters.export_files import target_fingerprint
from aeroworkbench.adapters.runtime_state import get_runtime
from aeroworkbench.commands.exporting import ExportPart, ExportSettings
from aeroworkbench.commands.inspection import GetProjectState

from .exporting import export_root
from .host import ensure_main_thread
from .service import create_dispatcher

_dialog = None
last_result = None


def show_export():
    global _dialog
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    import FreeCAD as App

    if _dialog is not None and _dialog.isVisible():
        _dialog.raise_()
        _dialog.activateWindow()
        return
    if _dialog is not None:
        _dialog.deleteLater()
        _dialog = None
    dispatcher = create_dispatcher()
    result = dispatcher.execute(GetProjectState())
    selected = Gui.Selection.getSelection()
    document = App.ActiveDocument
    object_id = getattr(selected[0], "StableId", None) if len(selected) == 1 else None
    if (
        result.status != "ok"
        or not object_id
        or selected[0].Document is not document
        or not any(o.object_id == object_id for o in result.data.objects)
    ):
        QtWidgets.QMessageBox.information(
            Gui.getMainWindow(),
            "Verified export",
            "Select one managed solid in the active project.",
        )
        return
    state, obj = result.data, selected[0]
    root = export_root(document, state.project_id, get_runtime().root)
    dialog = _dialog = QtWidgets.QDialog(Gui.getMainWindow())
    dialog.setObjectName("AeroVerifiedExportDialog")
    dialog.setWindowTitle("Verified export")
    dialog.setMinimumWidth(500)
    layout = QtWidgets.QVBoxLayout(dialog)
    context = QtWidgets.QLabel(
        f"{obj.Label} · geometry revision {state.revision.number}\n"
        f"Export folder: {root}",
        dialog,
    )
    context.setTextFormat(QtCore.Qt.PlainText)
    context.setWordWrap(True)
    layout.addWidget(context)
    form = QtWidgets.QFormLayout()
    format = QtWidgets.QComboBox(dialog)
    format.setAccessibleName("Export format")
    for label, value in (
        ("STEP · precise geometry", "step"),
        ("STL · derived mesh", "stl"),
        ("3MF · derived mesh", "3mf"),
    ):
        format.addItem(label, value)
    form.addRow("Format", format)
    filename = QtWidgets.QLineEdit(obj.Name + ".step", dialog)
    filename.setMaxLength(160)
    filename.setAccessibleName("Export file name")
    form.addRow("File name", filename)
    step_unit = QtWidgets.QComboBox(dialog)
    step_unit.setAccessibleName("STEP file units")
    step_unit.addItem("Millimeters", "mm")
    step_unit.addItem("Inches", "inch")
    form.addRow("STEP file units", step_unit)
    encoding = QtWidgets.QComboBox(dialog)
    encoding.setAccessibleName("STL encoding")
    encoding.addItem("Binary", "binary")
    encoding.addItem("ASCII", "ascii")
    form.addRow("STL encoding", encoding)
    linear = QtWidgets.QDoubleSpinBox(dialog)
    linear.setAccessibleName("Mesh linear deflection mm")
    linear.setDecimals(3)
    linear.setRange(0.01, 5)
    linear.setSingleStep(0.01)
    linear.setValue(0.1)
    linear.setSuffix(" mm")
    form.addRow("Mesh linear deflection", linear)
    angular = QtWidgets.QDoubleSpinBox(dialog)
    angular.setAccessibleName("Mesh angular deflection degrees")
    angular.setRange(1, 60)
    angular.setValue(10)
    angular.setSuffix("°")
    form.addRow("Mesh angular deflection", angular)
    layout.addLayout(form)
    hint = QtWidgets.QLabel(
        "Model coordinates remain mm. STL has no universal unit declaration. "
        "Export verification is digital; physical print fit is unmeasured.",
        dialog,
    )
    hint.setWordWrap(True)
    layout.addWidget(hint)
    status = QtWidgets.QLabel("", dialog)
    status.setObjectName("AeroExportStatus")
    status.setAccessibleName("Export result")
    status.setTextFormat(QtCore.Qt.PlainText)
    status.setWordWrap(True)
    layout.addWidget(status)
    buttons = QtWidgets.QDialogButtonBox(dialog)
    export_button = buttons.addButton("Export", QtWidgets.QDialogButtonBox.ActionRole)
    close_button = buttons.addButton("Close", QtWidgets.QDialogButtonBox.RejectRole)
    close_button.clicked.connect(dialog.reject)
    layout.addWidget(buttons)

    def update_format():
        value = format.currentData()
        filename.setText(Path(filename.text()).stem + "." + value)
        step_unit.setEnabled(value == "step")
        encoding.setEnabled(value == "stl")
        linear.setEnabled(value != "step")
        angular.setEnabled(value != "step")

    format.currentIndexChanged.connect(update_format)
    update_format()

    def export():
        global last_result
        try:
            if (
                App.ActiveDocument is not document
                or document.getObject(obj.Name) is not obj
                or getattr(obj, "StableId", None) != object_id
            ):
                raise ValueError("Document or bound object changed. Reopen export.")
            value = format.currentData()
            settings = ExportSettings(
                linear_deflection_mm=linear.value() if value != "step" else 0.1,
                angular_deflection_deg=angular.value() if value != "step" else 10,
                stl_encoding=encoding.currentData() if value == "stl" else "binary",
                step_file_unit=step_unit.currentData() if value == "step" else "mm",
            )
            # Validate the name before any filesystem access or overwrite question.
            request = ExportPart(
                object_id, state.revision.id, value, "mm", settings, filename.text()
            )
            if root.is_symlink():
                raise ValueError("Export root must remain inside the project")
            existing = target_fingerprint(root / request.filename)
            if existing is not None:
                answer = QtWidgets.QMessageBox.question(
                    dialog,
                    "Replace export?",
                    f"Replace {request.filename} in the export folder?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                    QtWidgets.QMessageBox.No,
                )
                if answer != QtWidgets.QMessageBox.Yes:
                    status.setText("Existing export preserved.")
                    return
                request = ExportPart(
                    object_id,
                    state.revision.id,
                    value,
                    "mm",
                    settings,
                    request.filename,
                    existing,
                )
            export_button.setEnabled(False)
            close_button.setEnabled(False)
            try:
                last_result = dispatcher.execute(request)
            finally:
                export_button.setEnabled(True)
                close_button.setEnabled(True)
            if last_result.status != "ok":
                raise ValueError(last_result.error.message)
            data = last_result.data
            status.setText(
                f"Verified {value.upper()}: {data.bytes:,} bytes · "
                f"{data.elapsed_ms:.0f} ms\n{data.path}\n"
                f"Geometry revision {state.revision.number}; metadata saved."
            )
        except (ValueError, OSError, ReferenceError, RuntimeError) as exc:
            status.setText(str(exc))

    export_button.clicked.connect(export)
    dialog.exec()
