"""Lazy Qt form with explicit grouped Apply; no rebuild on text changes."""

from aeroworkbench.commands.inspection import CommandFailure
from aeroworkbench.domain.model import WingParameters

from .host import ensure_main_thread
from .manual import WingEditSession

FIELDS = (
    ("total_span_mm", "Full span (mm)", "AeroWingSpan"),
    ("root_chord_mm", "Root chord (mm)", "AeroWingRootChord"),
    ("tip_chord_mm", "Tip chord (mm)", "AeroWingTipChord"),
    ("sweep_deg", "Sweep (deg)", "AeroWingSweep"),
    ("dihedral_deg", "Dihedral (deg)", "AeroWingDihedral"),
    ("twist_deg", "Tip twist (deg)", "AeroWingTwist"),
)


class WingParameterForm:
    def __init__(self, parent, *, compact=False):
        ensure_main_thread()
        from PySide import QtCore, QtWidgets

        self.compact = compact
        self.session = WingEditSession()
        self.widget = QtWidgets.QGroupBox("Wing parameters", parent)
        self.widget.setObjectName("AeroWingParameterForm")
        self.widget.setMinimumWidth(250 if compact else 300)
        layout = QtWidgets.QVBoxLayout(self.widget)
        self.info = QtWidgets.QLabel(
            "Select a wing and load its parameters.", self.widget
        )
        self.info.setObjectName("AeroWingLoadedInfo")
        self.info.setTextFormat(QtCore.Qt.PlainText)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        form = QtWidgets.QFormLayout()
        self.fields = {}
        for key, label, object_name in FIELDS:
            field = QtWidgets.QLineEdit(self.widget)
            field.setObjectName(object_name)
            field.setAccessibleName(label)
            field.setMaxLength(64)
            self.fields[key] = field
            form.addRow(label, field)
        self.airfoil = QtWidgets.QComboBox(self.widget)
        self.airfoil.setObjectName("AeroWingAirfoil")
        self.airfoil.addItem("NACA 0012", "0012")
        form.addRow("Airfoil", self.airfoil)
        layout.addLayout(form)
        ranges = QtWidgets.QLabel(
            "Input bounds: span/chords 1–100000 mm; "
            "sweep ±60°, dihedral ±45°, twist ±30°. "
            "NACA 0012 supported. Rebuild occurs only on Apply.",
            self.widget,
        )
        ranges.setWordWrap(True)
        ranges.setVisible(not compact)
        layout.addWidget(ranges)
        self.discard_redo = QtWidgets.QCheckBox(
            "Discard redo to start a new branch", self.widget
        )
        self.discard_redo.setObjectName("AeroWingDiscardRedo")
        if compact:
            self.discard_redo.setText("Replace redo history")
        self.discard_redo.setEnabled(False)
        layout.addWidget(self.discard_redo)
        buttons = QtWidgets.QHBoxLayout()
        self.load_button = QtWidgets.QPushButton("Load selected wing", self.widget)
        self.load_button.setObjectName("AeroWingLoad")
        if compact:
            self.load_button.setText("Reload")
        self.apply_button = QtWidgets.QPushButton("Apply", self.widget)
        self.apply_button.setObjectName("AeroWingApply")
        if compact:
            self.apply_button.setProperty("primary", True)
        self.apply_button.setEnabled(False)
        buttons.addWidget(self.load_button)
        buttons.addWidget(self.apply_button)
        layout.addLayout(buttons)
        self.status = QtWidgets.QLabel("", self.widget)
        self.status.setObjectName("AeroWingEditorStatus")
        self.status.setTextFormat(QtCore.Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.load_button.clicked.connect(self.load)
        self.apply_button.clicked.connect(self.apply)

    def _error(self, exc):
        message = str(exc)
        for key, label, _ in FIELDS:
            message = message.replace(key, label)
        self.status.setStyleSheet("color: #c62828")
        self.status.setText(message)

    def _display(self, loaded):
        for key, field in self.fields.items():
            field.setText(repr(getattr(loaded.component.parameters, key)))
        self.discard_redo.setChecked(False)
        self.discard_redo.setEnabled(loaded.redo_count > 0)
        dimensions = " × ".join(format(v, ".6g") for v in loaded.measured.dimensions)
        timing = (
            f"\nLast Apply: {loaded.elapsed_ms:.0f} ms" if loaded.elapsed_ms else ""
        )
        self.info.setText(
            f"{loaded.component.name} · revision {loaded.revision.number}\n"
            f"Measured: {dimensions} mm{timing}"
        )
        self.apply_button.setEnabled(True)
        self.status.setStyleSheet("")
        self.status.setText("Ready. Changes are grouped into one undo step.")
        if loaded.transaction_id:
            self.status.setText(
                f"{loaded.result_summary}\nTransaction: {loaded.transaction_id}"
            )
        if self.compact:
            self.info.setText(
                f"{loaded.component.name} · revision {loaded.revision.number}"
            )
            self.status.setText(
                "Dimensions updated" if loaded.transaction_id else "Ready to edit"
            )
            self.discard_redo.setVisible(loaded.redo_count > 0)

    def load(self):
        try:
            self._display(self.session.load())
        except (CommandFailure, ValueError) as exc:
            self.apply_button.setEnabled(False)
            self._error(exc)

    def apply(self):
        try:
            values = {}
            for key, label, _ in FIELDS:
                try:
                    values[key] = float(self.fields[key].text())
                except ValueError:
                    raise ValueError(f"{label}: enter a finite number") from None
            parameters = WingParameters(**values, airfoil=self.airfoil.currentData())
            self._display(
                self.session.apply(
                    parameters, discard_redo=self.discard_redo.isChecked()
                )
            )
        except (CommandFailure, ValueError) as exc:
            self._error(exc)

    def refresh_context(self):
        if self.session.loaded is None:
            return
        try:
            self.session.check_current()
        except (CommandFailure, ValueError):
            self.apply_button.setEnabled(False)
            self.status.setText(
                "Document, selection or revision changed. Load selected wing again."
            )
