"""One host-owned dock; document events refresh it on the GUI event loop."""

from .host import diagnostics, document_summary, ensure_main_thread

PANEL_ID = "AeroWorkbenchProjectPanel"
SUMMARY_ID = "AeroWorkbenchProjectSummary"
_observer = None
_form = None
_runtime_controls = None


def _render(dock, detail=""):
    from PySide import QtWidgets

    import FreeCAD as App

    summary = dock.findChild(QtWidgets.QPlainTextEdit, SUMMARY_ID)
    state = document_summary(App.ActiveDocument)
    versions = diagnostics()
    summary.setPlainText(
        f"Project: {state['project']}\nGeometry revision: {state['revision']}\n"
        f"Status: {state['status']}\n\n{detail}\n\n"
        f"FreeCAD {versions['freecad']}\nPython {versions['python']}\n"
        f"Qt {versions['qt']}\nArchitecture: {versions['architecture']}"
    )


class _DocumentObserver:
    def __init__(self, dock):
        from PySide import QtCore

        self.dock = dock
        self.attached = False
        # Deletion/activation callbacks can precede the final ActiveDocument.
        # Coalesce into one refresh after those synchronous events settle.
        self.timer = QtCore.QTimer(dock)
        self.timer.setSingleShot(True)
        self.timer.setInterval(0)
        self.timer.timeout.connect(self.refresh)

    def attach(self):
        import FreeCAD as App

        if not self.attached:
            App.addDocumentObserver(self)
            self.attached = True

    def detach(self):
        import FreeCAD as App

        self.timer.stop()
        if self.attached:
            App.removeDocumentObserver(self)
            self.attached = False

    def refresh(self):
        ensure_main_thread()
        if self.attached and self.dock.isVisible():
            _render(self.dock)
            if _form is not None:
                _form.refresh_context()

    def _schedule(self, doc):
        if self.attached and not self.timer.isActive():
            self.timer.start()

    slotCreatedDocument = _schedule
    slotDeletedDocument = _schedule
    slotActivateDocument = _schedule
    slotRelabelDocument = _schedule
    slotRecomputedDocument = _schedule


def show_panel(detail=""):
    global _observer, _form, _runtime_controls
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    window = Gui.getMainWindow()
    dock = window.findChild(QtWidgets.QDockWidget, PANEL_ID)
    if dock is None:
        dock = QtWidgets.QDockWidget("AeroWorkbench project", window)
        dock.setObjectName(PANEL_ID)
        container = QtWidgets.QWidget(dock)
        layout = QtWidgets.QVBoxLayout(container)
        summary = QtWidgets.QPlainTextEdit(container)
        summary.setObjectName(SUMMARY_ID)
        summary.setReadOnly(True)
        summary.setMinimumHeight(100)
        layout.addWidget(summary, 1)
        from .manual_panel import WingParameterForm

        _form = WingParameterForm(container)
        layout.addWidget(_form.widget)
        from .runtime_panel import RuntimeControls

        _runtime_controls = RuntimeControls(dock)
        layout.addWidget(_runtime_controls.widget)
        dock.setWidget(container)
        window.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
    if _observer is None:
        _observer = _DocumentObserver(dock)
    _observer.attach()
    if _runtime_controls is not None:
        _runtime_controls.activate()
    _render(dock, detail)
    dock.show()
    dock.raise_()
    return dock


def hide_panel():
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtWidgets

    if _observer is not None:
        _observer.detach()
    if _runtime_controls is not None:
        _runtime_controls.deactivate()
    dock = Gui.getMainWindow().findChild(QtWidgets.QDockWidget, PANEL_ID)
    if dock is not None:
        dock.hide()
