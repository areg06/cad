"""Desk-model wiring and light colour preview in the existing Inspector."""

from pathlib import Path

from .execution import native_command

ROOT = Path(__file__).resolve().parents[4]


def show_design_preview(workspace):
    """Small static design viewer; no CAD objects, application restart or timer."""
    from PySide import QtGui

    from .host import ensure_main_thread

    ensure_main_thread()
    q = workspace.QtWidgets
    dialog = q.QDialog(workspace.window)
    dialog.setWindowTitle("Desk engine design · CAD installation pending")
    dialog.resize(1050, 820)
    layout = q.QVBoxLayout(dialog)
    tabs = q.QTabWidget(dialog)
    for title, filename in (
        ("Intake and lighting", "intake-layout.svg"),
        ("Electrical connections", "wiring.svg"),
    ):
        view = q.QTextBrowser(tabs)
        path = ROOT / "projects/desk-engine" / filename
        pixmap = QtGui.QPixmap(str(path))
        if pixmap.isNull():
            raise ValueError("The design diagram could not be rendered")
        view.setHtml(f'<img src="{path}" width="970">')
        tabs.addTab(view, title)
    layout.addWidget(tabs)
    tabs.currentChanged.connect(
        lambda index: workspace.QtCore.QTimer.singleShot(
            0, lambda: tabs.widget(index).verticalScrollBar().setValue(0)
        )
    )
    close = q.QPushButton("Close design preview", dialog)
    close.clicked.connect(dialog.close)
    layout.addWidget(close)
    dialog.setAttribute(workspace.QtCore.Qt.WA_DeleteOnClose)
    dialog.show()
    workspace.desk_design_dialog = dialog
    return dialog


def ensure_panel(workspace, doc):
    q = workspace.QtWidgets
    panel = getattr(workspace, "desk_electrical_panel", None)
    if panel is None and doc is not None and doc.getObject("AeroDeskEngine"):
        panel = q.QWidget(workspace.engine_tabs)
        layout = q.QVBoxLayout(panel)
        text = q.QLabel(
            "12V electric desk display\n"
            "Blue: inlet · Yellow: combustor illustration\n"
            "The lights and motor have independent power switches.",
            panel,
        )
        text.setWordWrap(True)
        layout.addWidget(text)
        light = q.QCheckBox("Preview lights on", panel)
        light.setChecked(True)
        layout.addWidget(light)
        routes = q.QCheckBox("Show electrical cable routes", panel)
        routes.setChecked(True)
        layout.addWidget(routes)
        wiring = q.QPushButton("Show wiring connections", panel)
        layout.addWidget(wiring)
        notice = q.QLabel(
            "Colour and cable previews only. No connected hardware.\n"
            "Target drive: about28.5RPM; actual RPM, airflow and fits pending.\n"
            "Box lid is hidden to show the electronics space.",
            panel,
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        layout.addStretch()

        def change_lights(on):
            import FreeCAD as App

            current = App.ActiveDocument
            if current is None or current.getObject("AeroDeskEngine") is None:
                return
            with native_command():
                for index, obj in enumerate(current.AeroDeskEngine.LightObjects):
                    obj.ViewObject.ShapeColor = (
                        ((0.1, 0.55, 1.0) if index < 4 else (1.0, 0.55, 0.08))
                        if on
                        else (0.15, 0.17, 0.2)
                    )

        def change_routes(on):
            import FreeCAD as App

            current = App.ActiveDocument
            if current is None or current.getObject("AeroDeskEngine") is None:
                return
            with native_command():
                for obj in current.AeroDeskEngine.CableObjects:
                    obj.ViewObject.Visibility = on

        def show_wiring():
            dialog = q.QDialog(workspace.window)
            dialog.setWindowTitle("Desk engine · electrical connections")
            dialog.resize(950, 680)
            content = q.QVBoxLayout(dialog)
            browser = q.QTextBrowser(dialog)
            diagram = ROOT / "projects/desk-engine/wiring.svg"
            browser.setHtml(
                f'<img src="{diagram}" width="870"><br>'
                "<b>Every LED has its own1.5kohm/0.25W resistor.</b><br>"
                "U1: supplied MD10-POT potentiometer and run/direction harnesses. "
                "LEDs connect to the DC bus, never to the reversible motor outputs.<br>"
                "Red:positive DC; black:return; orange/blue:motor outputs. "
                "Terminal labels govern,not wire colour.<br>"
                "Use an external regulated12V supply. Verify polarity and inspect "
                "all connections before any powered test. The fuse protects wiring; "
                "it does not guarantee motor stall protection.<br>"
                "Detailed BOM,netlist and first fit sequence: "
                "projects/desk-engine/README.md"
            )
            content.addWidget(browser)
            close = q.QPushButton("Close", dialog)
            close.clicked.connect(dialog.close)
            content.addWidget(close)
            dialog.setAttribute(workspace.QtCore.Qt.WA_DeleteOnClose)
            dialog.show()
            workspace.desk_wiring_dialog = dialog

        light.toggled.connect(
            lambda value: workspace.perform(lambda: change_lights(value))
        )
        routes.toggled.connect(
            lambda value: workspace.perform(lambda: change_routes(value))
        )
        wiring.clicked.connect(lambda: workspace.perform(show_wiring))
        workspace.desk_electrical_panel = panel
        workspace.engine_tabs.addTab(panel, "Electrical")
    if panel is not None:
        index = workspace.engine_tabs.indexOf(panel)
        workspace.engine_tabs.setTabVisible(
            index, doc is not None and doc.getObject("AeroDeskEngine") is not None
        )
    return panel
