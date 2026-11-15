"""Modeless, read-only solver browser. CAD reads stay on the GUI thread."""

from dataclasses import asdict, replace
from pathlib import Path

from aeroworkbench.adapters.analysis_report import (
    export_comparison,
    plot_png,
    value_text,
)
from aeroworkbench.adapters.analysis_results import (
    comparison,
    describe,
    discover,
    load_study,
    settings_status,
    source_status,
    study_title,
)
from aeroworkbench.commands.inspection import GetProjectState
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.validation import new_id

from .host import ensure_main_thread
from .runtime import FreeCADRuntime
from .service import create_dispatcher

_browser = None


def live_sources():
    ensure_main_thread()
    import FreeCAD as App

    current, unknown = [], []
    documents = App.listDocuments()
    if len(documents) > 64:
        return current, unknown
    for doc in documents.values():
        metadata = doc.getObject("AeroProject")
        if metadata is None:
            continue
        try:
            project = Project.from_json(metadata.ProjectJSON)
            result = create_dispatcher(lambda doc=doc: doc).execute(GetProjectState())
            if result.status != "ok":
                unknown.append(project.id)
                continue
            current.append(asdict(FreeCADRuntime._analysis_stamp(project)))
        except (ValueError, AttributeError, RuntimeError):
            # An unreadable identity cannot accidentally make any imported case current.
            continue
    return current, unknown


class ResultsBrowser:
    def __init__(self, parent):
        from PySide import QtCore, QtWidgets

        self.studies, self.views, self.statuses = [], [], []
        self.notice = ""
        self.setting_states = []
        self.paths = ()
        self.dialog = QtWidgets.QDialog(parent)
        self.dialog.setObjectName("AeroAnalysisResults")
        self.dialog.setWindowTitle("Aerodynamic studies and comparison")
        self.dialog.resize(1040, 800)
        layout = QtWidgets.QVBoxLayout(self.dialog)
        intro = QtWidgets.QLabel(
            "Saved XFOIL / VSPAERO studies - preliminary analysis; "
            "physical validation NOT established"
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        remote = QtWidgets.QLabel(
            "Remote host: UNVERIFIED / not configured. Export only; no uploads. "
            "Paid execution disabled; user-set resource/cost policy required."
        )
        remote.setObjectName("AeroRemoteExecutionStatus")
        remote.setWordWrap(True)
        layout.addWidget(remote)
        row = QtWidgets.QHBoxLayout()
        self.root = QtWidgets.QLineEdit(str(Path.cwd()))
        self.root.setAccessibleName("Study folder or parent")
        self.root.setObjectName("AeroStudyRoot")
        row.addWidget(self.root, 1)
        load = QtWidgets.QPushButton("Load / refresh studies")
        load.setObjectName("AeroLoadStudies")
        load.clicked.connect(self.load)
        row.addWidget(load)
        layout.addLayout(row)
        form = QtWidgets.QFormLayout()
        self.a, self.b = QtWidgets.QComboBox(), QtWidgets.QComboBox()
        self.a.setAccessibleName("Study A")
        self.b.setAccessibleName("Study B")
        self.a.setObjectName("AeroStudyA")
        self.b.setObjectName("AeroStudyB")
        for label, box in (("A", self.a), ("B", self.b)):
            box.setEditable(True)
            box.setInsertPolicy(QtWidgets.QComboBox.NoInsert)
            box.setFocusPolicy(QtCore.Qt.StrongFocus)
            box.lineEdit().setAccessibleName(f"Study {label} name")
            box.lineEdit().setObjectName(f"AeroStudy{label}Name")
            box.lineEdit().setPlaceholderText("Type an exact folder name, or choose")
            box.lineEdit().returnPressed.connect(self.select)
        self.a.currentIndexChanged.connect(self.select)
        self.b.currentIndexChanged.connect(self.select)
        for label, box in (("A", self.a), ("B", self.b)):
            row = QtWidgets.QHBoxLayout()
            row.addWidget(box, 1)
            previous = QtWidgets.QPushButton(f"Previous {label}")
            following = QtWidgets.QPushButton(f"Next {label}")
            previous.setAccessibleName(f"Previous study {label}")
            following.setAccessibleName(f"Next study {label}")
            previous.clicked.connect(
                lambda checked=False, box=box: box.setCurrentIndex(
                    max(0, box.currentIndex() - 1)
                )
            )
            following.clicked.connect(
                lambda checked=False, box=box: box.setCurrentIndex(
                    min(box.count() - 1, box.currentIndex() + 1)
                )
            )
            row.addWidget(previous)
            row.addWidget(following)
            form.addRow("Study " + label + (" (optional)" if label == "B" else ""), row)
        layout.addLayout(form)
        read = QtWidgets.QPushButton("Read selected studies")
        read.setObjectName("AeroReadSelectedStudies")
        read.clicked.connect(self.select)
        layout.addWidget(read)
        self.normalize = QtWidgets.QCheckBox(
            "Explicitly scale wing coefficients to A's Sref and MAC "
            "(same moment origin/axes required)"
        )
        self.normalize.setObjectName("AeroCommonReferences")
        self.normalize.toggled.connect(self.select)
        layout.addWidget(self.normalize)
        self.state = QtWidgets.QLabel(
            "Load a study folder or its immediate parent. No solver is launched."
        )
        self.state.setObjectName("AeroResultsStatus")
        self.state.setTextFormat(QtCore.Qt.PlainText)
        self.state.setWordWrap(True)
        layout.addWidget(self.state)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("AeroResultsTabs")
        self.details = QtWidgets.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Study assumptions and provenance")
        self.details.setObjectName("AeroStudyDetails")
        self.tabs.addTab(self.details, "Conditions and status")
        scroll = QtWidgets.QScrollArea()
        self.image = QtWidgets.QLabel("Verified study plots appear here")
        self.image.setAlignment(QtCore.Qt.AlignCenter)
        self.image.setAccessibleName("Aerodynamic comparison plots")
        scroll.setWidget(self.image)
        scroll.setWidgetResizable(True)
        self.tabs.addTab(scroll, "Plots")
        self.values = QtWidgets.QPlainTextEdit()
        self.values.setReadOnly(True)
        self.values.setAccessibleName("Exact coefficients and failed points")
        self.values.setObjectName("AeroStudyValues")
        self.tabs.addTab(self.values, "Values and failures")
        layout.addWidget(self.tabs, 1)
        row = QtWidgets.QHBoxLayout()
        self.output = QtWidgets.QLineEdit(
            str(
                Path.home()
                / "Documents"
                / "AeroWorkbenchReports"
                / ("comparison-" + new_id()[:8])
            )
        )
        self.output.setAccessibleName("New comparison report folder")
        self.output.setObjectName("AeroResultsOutput")
        row.addWidget(self.output, 1)
        self.export = QtWidgets.QPushButton("Export PDF + raw report")
        self.export.setObjectName("AeroExportComparison")
        self.export.clicked.connect(self.save)
        self.export.setEnabled(False)
        row.addWidget(self.export)
        self.bundle_export = QtWidgets.QPushButton("Export worker bundle")
        self.bundle_export.setObjectName("AeroExportWorkerBundle")
        self.bundle_export.setEnabled(False)
        self.bundle_export.clicked.connect(self.save_bundle)
        row.addWidget(self.bundle_export)
        close = QtWidgets.QPushButton("Close")
        close.clicked.connect(self.dialog.close)
        row.addWidget(close)
        layout.addLayout(row)
        self.timer = QtCore.QTimer(self.dialog)
        self.timer.setInterval(600)
        self.timer.timeout.connect(self.refresh_status)
        self.dialog.finished.connect(self.timer.stop)
        QtCore.QCoreApplication.instance().aboutToQuit.connect(self.timer.stop)
        for box in (self.a, self.b):
            box.editTextChanged.connect(
                lambda text, box=box: self.selection_pending(box)
            )

    def selection_pending(self, box):
        if box.currentIndex() >= 0 and box.currentText() == box.itemText(
            box.currentIndex()
        ):
            # Choosing an existing item emits both index and text signals. Its
            # index handler already loads it; the text signal is not a new edit.
            return
        # A typed name is only a request until Read/Return resolves it. Never
        # export the previous study under a newly typed selector label.
        self.studies, self.views = [], []
        self.export.setEnabled(False)
        self.bundle_export.setEnabled(False)
        self.details.clear()
        self.values.clear()
        self.image.clear()
        self.state.setText("Selection changed. Press Read selected studies.")

    def load(self):
        try:
            self.paths = discover(self.root.text())
            for box in (self.a, self.b):
                box.blockSignals(True)
                box.clear()
                box.addItem("No study", None)
                for path in self.paths:
                    box.addItem(study_title(path), str(path))
                box.blockSignals(False)
            self.a.setCurrentIndex(1 if self.paths else 0)
            self.select()
            if not self.paths:
                self.state.setText(
                    "No immediate study folders found. "
                    "Choose a narrower study location."
                )
        except (OSError, ValueError) as exc:
            self.paths = ()
            self.studies, self.views = [], []
            self.export.setEnabled(False)
            self.bundle_export.setEnabled(False)
            self.details.clear()
            self.values.clear()
            self.image.clear()
            self.state.setText("Load failed: " + str(exc))

    def select(self, *unused):
        from PySide import QtCore, QtGui

        self.export.setEnabled(False)
        self.bundle_export.setEnabled(False)
        self.notice = ""
        self.studies = []
        self.views = []
        self.values.clear()
        self.image.clear()
        try:
            paths = [self.selected_path(box) for box in (self.a, self.b)]
            if paths[0] is None:
                raise ValueError("Choose Study A first")
            self.studies = [load_study(path) for path in paths if path]
            self.views = comparison(self.studies, self.normalize.isChecked())
            self.values.setPlainText(value_text(self.views))
            png = plot_png(self.studies, self.views)
            pixmap = QtGui.QPixmap()
            if not pixmap.loadFromData(png, "PNG"):
                raise ValueError("Cannot decode result plot")
            self.image.setPixmap(
                pixmap.scaledToWidth(960, QtCore.Qt.SmoothTransformation)
            )
            self.export.setEnabled(True)
            self.bundle_export.setEnabled(self.studies[0].data is not None)
            self.refresh_status(force=True)
        except (OSError, ValueError, ImportError) as exc:
            self.state.setText("Comparison unavailable: " + str(exc))
            self.details.setPlainText(
                "\n\n".join(describe(s, "UNVERIFIED") for s in self.studies)
            )

    @staticmethod
    def selected_path(box):
        name = box.currentText().strip()
        if not name or name == "No study":
            previous = box.blockSignals(True)
            box.setCurrentIndex(0)
            box.blockSignals(previous)
            return None
        matches = [
            (i, box.itemData(i))
            for i in range(1, box.count())
            if name in (box.itemText(i), Path(box.itemData(i)).name)
        ]
        if len(matches) != 1:
            raise ValueError(
                "Type an exact listed study folder name, then Read selected studies"
            )
        index, path = matches[0]
        previous = box.blockSignals(True)
        box.setCurrentIndex(index)
        box.blockSignals(previous)
        return path

    def refresh_status(self, force=False):
        if not self.dialog.isVisible() and not force:
            return
        current, unknown = live_sources()
        statuses = [source_status(s, current, unknown) for s in self.studies]
        setting_states = [settings_status(s) for s in self.studies]
        if force or statuses != self.statuses or setting_states != self.setting_states:
            self.statuses = statuses
            self.setting_states = setting_states
            self.details.setPlainText(
                "\n\n".join(
                    f"{'AB'[i]} - " + describe(s, statuses[i])
                    for i, s in enumerate(self.studies)
                )
            )
        if self.views:
            # Keep geometry state next to every tab, including plots and values.
            numerical = [
                s.result["numerical_checks"]["status"] if s.result else "unavailable"
                for s in self.studies
            ]
            labels = [
                f"{'AB'[i]}: {s.state} / numerical "
                f"{numerical[i]}"
                + (" / INCOMPLETE DATA" if s.error else "")
                + f" / {statuses[i]}\n{setting_states[i]}"
                for i, s in enumerate(self.studies)
            ]
            labels += [
                f"{'AB'[i]}: {s.location['label']}"
                for i, s in enumerate(self.studies)
                if s.location
            ]
            if self.notice:
                labels.append(self.notice)
            for i, study in enumerate(self.studies):
                if study.data:
                    c = study.data["conditions"]
                    speed = (
                        f"{c['speed_m_s']:g} m/s"
                        if c["speed_m_s"] is not None
                        else "unavailable"
                    )
                    flow = f"V={speed}; Re={c['reynolds']:.6g}; M={c['mach']:g}"
                    air = c["atmosphere"]
                    density = (
                        f"rho={air['density_kg_m3']} kg/m3"
                        if air
                        else "atmosphere/speed unavailable"
                    )
                    ref = study.data.get(
                        "references", study.data.get("coefficient_references")
                    )
                    reference = (
                        f"S={ref['area_m2']:g} m2; MAC={ref['mac_m']:.6g} m"
                        if study.method == "wing_3d"
                        else f"chord={c['chord_m']:g} m; moment c/4"
                    )
                    labels.append(
                        f"{'AB'[i]} {study.spec.solver_name}, "
                        f"rev {study.spec.geometry.revision_id[:8]}: "
                        + flow
                        + "; "
                        + density
                        + "; "
                        + reference
                    )
            self.state.setText("\n".join(labels))
            self.state.setStyleSheet(
                "color: #b01c2e;"
                if any("STALE" in s for s in statuses + setting_states)
                else ""
            )

    def save(self):
        try:
            self.refresh_status(force=True)
            path = export_comparison(
                self.output.text(),
                self.studies,
                self.statuses,
                self.normalize.isChecked(),
            )
            self.notice = (
                "Exported PDF, full values and verified raw provenance: " + str(path)
            )
            self.refresh_status(force=True)
        except (OSError, ValueError, ImportError) as exc:
            self.notice = "Export failed: " + str(exc)
            self.refresh_status(force=True)

    def save_bundle(self):
        from aeroworkbench.adapters.job_bundles import create_job_bundle

        try:
            if not self.views or not self.studies or not self.studies[0].data:
                raise ValueError("Read a verified Study A before exporting a job")
            study = self.studies[0]
            spec = replace(study.spec, id=new_id(), case_id=new_id())
            bundle = create_job_bundle(
                spec,
                {
                    item.name: study.directory / "inputs" / item.name
                    for item in spec.inputs
                },
                self.output.text(),
                source_job_id=study.spec.id,
            )
            self.notice = (
                "Exported worker bundle locally; no upload/remote launch. "
                + bundle["directory"]
                + "\nSHA256: "
                + bundle["sha256"]
                + "; remote operation UNVERIFIED"
            )
        except (OSError, ValueError) as exc:
            self.notice = "Bundle export failed: " + str(exc)
        self.refresh_status(force=True)


def show_results():
    global _browser
    ensure_main_thread()
    import FreeCADGui as Gui

    if _browser is None:
        _browser = ResultsBrowser(Gui.getMainWindow())
    _browser.dialog.show()
    _browser.dialog.raise_()
    _browser.dialog.activateWindow()
    _browser.timer.start()
    _browser.refresh_status(force=True)
    return _browser
