"""One dock owned by the host main window; no background workers or timers."""

from .host import diagnostics, document_summary, ensure_main_thread

PANEL_ID = "AeroWorkbenchProjectPanel"
SUMMARY_ID = "AeroWorkbenchProjectSummary"


def show_panel(detail=""):
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    import FreeCAD as App

    window = Gui.getMainWindow()
    dock = window.findChild(QtWidgets.QDockWidget, PANEL_ID)
    if dock is None:
        dock = QtWidgets.QDockWidget("AeroWorkbench project", window)
        dock.setObjectName(PANEL_ID)
        summary = QtWidgets.QPlainTextEdit(dock)
        summary.setObjectName(SUMMARY_ID)
        summary.setReadOnly(True)
        dock.setWidget(summary)
        window.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
    summary = dock.findChild(QtWidgets.QPlainTextEdit, SUMMARY_ID)
    state = document_summary(App.ActiveDocument)
    versions = diagnostics()
    summary.setPlainText(
        f"Project: {state['project']}\nGeometry revision: {state['revision']}\n"
        f"Status: {state['status']}\n\n{detail}\n\n"
        f"FreeCAD {versions['freecad']}\nPython {versions['python']}\n"
        f"Qt {versions['qt']}\nArchitecture: {versions['architecture']}"
    )
    dock.show()
    dock.raise_()
    return dock


def hide_panel():
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtWidgets

    dock = Gui.getMainWindow().findChild(QtWidgets.QDockWidget, PANEL_ID)
    if dock is not None:
        dock.hide()
