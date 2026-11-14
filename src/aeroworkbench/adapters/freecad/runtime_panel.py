"""One owned timer and explicit opt-in recovery/resource controls."""

import hashlib
from pathlib import Path

from aeroworkbench.adapters.runtime_state import get_runtime, peek_runtime
from aeroworkbench.commands.inspection import GetProjectState
from aeroworkbench.commands.runtime import (
    CreateCheckpoint,
    RecoverCheckpoint,
    RunDiagnostics,
)

from .service import create_dispatcher


class RuntimeControls:
    def __init__(self, parent):
        from PySide import QtCore, QtWidgets

        self.widget = QtWidgets.QGroupBox("Recovery and diagnostics", parent)
        layout = QtWidgets.QVBoxLayout(self.widget)
        self.enabled = QtWidgets.QCheckBox("Autosave recovery (30 s)", self.widget)
        self.enabled.setObjectName("AeroWorkbenchAutosaveEnabled")
        self.enabled.setToolTip("Save recovery copies of changed projects; keep three.")
        layout.addWidget(self.enabled)
        row = QtWidgets.QHBoxLayout()
        for title, callback in (
            ("Checkpoint now", self.checkpoint),
            ("Open recovery…", self.recover),
            ("Run diagnostics", self.diagnose),
        ):
            button = QtWidgets.QPushButton(title, self.widget)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)
        self.status = QtWidgets.QLabel("Recovery and process diagnostics are opt-in.")
        self.status.setObjectName("AeroWorkbenchRuntimeStatus")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        layout.addWidget(self.status)
        # Construct/connect once. Workbench activation reuses this controller.
        self.timer = QtCore.QTimer(parent)
        self.timer.setObjectName("AeroWorkbenchRecoveryTimer")
        self.timer.timeout.connect(self.autosave)
        self.enabled.toggled.connect(self.toggle)
        self.active = False

    def activate(self):
        self.active = True
        self.toggle(self.enabled.isChecked())

    def deactivate(self):
        self.active = False
        self.timer.stop()
        runtime = peek_runtime()
        if runtime is not None:
            runtime.close()

    def toggle(self, enabled):
        if not enabled or not self.active:
            self.timer.stop()
            return
        try:
            runtime = get_runtime()
            interval = runtime.policy.autosave_interval_s
            self.enabled.setText(f"Autosave recovery ({interval} s)")
            self.timer.start(interval * 1000)
            self.status.setText("Autosave enabled for changed active projects.")
        except (ValueError, OSError) as exc:
            self.timer.stop()
            self.status.setText(str(exc))

    def _run(self, request):
        result = create_dispatcher().execute(request)
        if result.status != "ok":
            raise ValueError(result.error.message)
        return result.data

    def checkpoint(self, automatic=False):
        # Qt clicked supplies a bool; only autosave passes automatic=True.
        try:
            import FreeCAD as App

            doc = App.ActiveDocument
            metadata = doc.getObject("AeroProject") if doc else None
            if metadata is None:
                if automatic:
                    return
                raise ValueError("Open a managed project first.")
            from aeroworkbench.domain.model import Project

            project = Project.from_json(metadata.ProjectJSON)
            fingerprint = hashlib.sha256(
                (
                    metadata.ProjectJSON + getattr(metadata, "ReferencesJSON", "")
                ).encode()
            ).hexdigest()
            runtime = get_runtime()
            if automatic and not runtime.needs_checkpoint(project.id, fingerprint):
                return
            result = self._run(CreateCheckpoint(project.geometry.id))
            prefix = "Autosaved recovery" if automatic else "Checkpoint saved"
            self.status.setText(
                f"{prefix}: {result.native_bytes} bytes\n{result.record_path}"
            )
        except (ValueError, OSError) as exc:
            self.status.setText(str(exc))

    def autosave(self):
        self.checkpoint(automatic=True)

    def recover(self):
        import FreeCADGui as Gui
        from PySide import QtWidgets

        try:
            runtime = get_runtime()
            initial = str(runtime.recovery.root)
            if runtime.last_checkpoints:
                initial = str(
                    Path(next(reversed(runtime.last_checkpoints.values()))[1])
                )
            path, _ = QtWidgets.QFileDialog.getOpenFileName(
                Gui.getMainWindow(),
                "Open recovery as unsaved copy",
                initial,
                "Recovery record (recovery.json)",
            )
            if not path:
                return
            self._run(RecoverCheckpoint(str(path)))
            Gui.activeDocument().activeView().viewAxonometric()
            Gui.activeDocument().activeView().fitAll()
            self.status.setText("Recovered as an unsaved copy. Use Save project as…")
        except (ValueError, OSError) as exc:
            self.status.setText(str(exc))

    def diagnose(self):
        import FreeCADGui as Gui

        try:
            state = self._run(GetProjectState())
            selected = Gui.Selection.getSelection()
            if len(selected) != 1 or not getattr(selected[0], "StableId", None):
                raise ValueError("Select one managed wing in the viewport.")
            result = self._run(RunDiagnostics(selected[0].StableId, state.revision.id))
            report = result.report
            memory = report["memory_after"]
            self.status.setText(
                f"Rebuild {report['kernel_rebuild_ms']:.0f} ms; "
                f"mesh {report['mesh_export_bytes']} bytes; "
                f"process RSS {memory['rss_bytes'] / 1048576:.1f} MiB.\n"
                f"{result.report_path}"
            )
        except (ValueError, OSError) as exc:
            self.status.setText(str(exc))
