"""Read-only CFD quality view; all widgets stay on the host GUI thread."""

from pathlib import Path

from aeroworkbench.adapters.cfd_quality_report import (
    attach_pressure_comparison,
    describe_cfd,
    load_cfd_study,
)

from .host import ensure_main_thread

_panel = None


def _steady_text(assessment):
    if not assessment:
        return "Steady-flow quality is unavailable."
    lines = ["Steady-flow assessment: " + str(assessment.get("status", "UNAVAILABLE"))]
    for name, result in assessment.get("residuals", {}).items():
        lines.append(
            f"{name}: {result.get('status', 'UNAVAILABLE')}; "
            f"final log10 RMS {result.get('final_log10', 'unavailable')}; "
            f"limit {result.get('final_limit_log10', 'unavailable')}"
        )
    for name, result in assessment.get("coefficients", {}).items():
        step = result.get("mean_normalized_step", "unavailable")
        lines.append(
            f"{name}: {result.get('status', 'UNAVAILABLE')}; "
            f"mean normalized change {step}; "
            f"window range {result.get('normalized_window_range', 'unavailable')}"
        )
    # Historical2D assessments retain explicit failure reasons instead of maps.
    if not assessment.get("residuals") and not assessment.get("coefficients"):
        lines.extend(
            f"{item.get('name', 'check')}: {item.get('status', 'unavailable')}"
            for item in assessment.get("checks", [])
        )
        lines.extend(str(reason) for reason in assessment.get("failures", []))
    return "\n".join(lines)


class CFDQualityPanel:
    def __init__(self, parent):
        ensure_main_thread()
        from PySide import QtWidgets

        self.dialog = QtWidgets.QDialog(parent)
        self.dialog.setObjectName("AeroCFDQuality")
        self.dialog.setWindowTitle("CFD quality and reference evidence")
        self.dialog.resize(900, 720)
        layout = QtWidgets.QVBoxLayout(self.dialog)
        intro = QtWidgets.QLabel(
            "Saved CFD studies. Review setup, execution, numerical quality and "
            "experimental comparison separately. "
            "Physical validation is not established."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.path = QtWidgets.QLineEdit(str(Path.cwd()))
        self.path.setObjectName("AeroCFDJobFolder")
        self.path.setAccessibleName("Saved CFD job folder")
        layout.addWidget(self.path)
        self.comparison_path = QtWidgets.QLineEdit()
        self.comparison_path.setObjectName("AeroCFDComparisonReport")
        self.comparison_path.setAccessibleName("Pressure comparison report (optional)")
        self.comparison_path.setPlaceholderText(
            "Optional pressure-comparison.json report"
        )
        layout.addWidget(self.comparison_path)
        load = QtWidgets.QPushButton("Load CFD quality")
        load.setObjectName("AeroLoadCFDQuality")
        load.clicked.connect(self.load)
        self.path.returnPressed.connect(self.load)
        layout.addWidget(load)
        self.method = QtWidgets.QLabel("Choose a saved job folder")
        self.method.setWordWrap(True)
        layout.addWidget(self.method)
        form = QtWidgets.QFormLayout()
        self.states = {}
        for name, label in (
            ("setup", "Setup validity"),
            ("execution", "Execution completion"),
            ("numerical", "Steady numerical quality"),
            ("experimental", "Experimental agreement"),
        ):
            widget = QtWidgets.QLabel("UNAVAILABLE")
            widget.setObjectName("AeroCFDState_" + name)
            widget.setAccessibleName(label)
            form.addRow(label, widget)
            self.states[name] = widget
        layout.addLayout(form)
        self.comparison_notice = QtWidgets.QLabel("Pressure comparison: UNAVAILABLE")
        self.comparison_notice.setObjectName("AeroCFDComparisonAvailability")
        self.comparison_notice.setWordWrap(True)
        layout.addWidget(self.comparison_notice)
        self.notice = QtWidgets.QLabel("No verified CFD values loaded")
        self.notice.setObjectName("AeroCFDQualityNotice")
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.details = QtWidgets.QPlainTextEdit()
        self.details.setObjectName("AeroCFDQualityDetails")
        self.details.setAccessibleName("CFD numerical checks and limitations")
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)
        close = QtWidgets.QPushButton("Close")
        close.clicked.connect(self.dialog.close)
        layout.addWidget(close)

    def load(self):
        ensure_main_thread()
        study = load_cfd_study(self.path.text())
        if self.comparison_path.text().strip():
            attach_pressure_comparison(study, self.comparison_path.text().strip())
        view = describe_cfd(study)
        self.method.setText(view["method"])
        for name, widget in self.states.items():
            state = view["states"][name]
            widget.setText(state)
            # A process/regression pass never paints a global green result.
            widget.setStyleSheet("color: #a12828" if state == "FAIL" else "")
        self.notice.setText(view["message"])
        comparison = view.get("comparison")
        self.comparison_notice.setText(
            view.get("comparison_error")
            or (
                "Pressure comparison: "
                + comparison["status"]
                + " / "
                + comparison["interpretation"]
                if comparison
                else "Pressure comparison: UNAVAILABLE"
            )
        )
        lines = [_steady_text(view.get("steady_assessment"))]
        regression = view.get("official_regression")
        if regression:
            lines += [
                "",
                "Official short regression: "
                + str(regression.get("status", "UNAVAILABLE")),
                "This comparison does not establish steady-flow convergence.",
            ]
        if study.data is not None:
            lines += [
                "",
                view["source"],
                "Raw history and surface CSV: artifacts folder.",
                "Mesh/domain sensitivity and experimental comparisons "
                "have separate study reports.",
                "These benchmarks do not establish flight or viscous-flow validity.",
            ]
        if comparison:
            metrics = comparison.get("aggregate", {})
            lines += [
                "",
                "Pressure comparison against finite-Re experiment:",
                f"Covered taps: {metrics.get('covered')}/{metrics.get('requested')}",
                f"Cp RMSE: {metrics.get('RMSE')}; MAE: {metrics.get('MAE')}",
                "Fraction within reported ±0.02 Cp accuracy: "
                + str(metrics.get("fraction_within_0_02")),
                "Agreement has no pass/fail claim. "
                "Section6 station conflict is excluded.",
            ]
        self.details.setPlainText("\n".join(lines))


def show_cfd_quality():
    ensure_main_thread()
    import FreeCADGui as Gui

    global _panel
    if _panel is None:
        _panel = CFDQualityPanel(Gui.getMainWindow())
    _panel.dialog.show()
    _panel.dialog.raise_()
    return _panel
