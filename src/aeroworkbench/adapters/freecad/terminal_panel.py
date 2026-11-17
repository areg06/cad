"""A real local PTY terminal, distinct from the app-server conversation."""

from pathlib import Path

from .host import ensure_main_thread
from .terminal_native import ROOT, NativeTerminal, checked_directory

PANEL_ID = "AeroWorkbenchTerminalPanel"
_panel = None


def project_directory():
    import FreeCAD as App

    document = App.ActiveDocument
    if document is not None and document.FileName:
        return Path(document.FileName).resolve().parent, document.Label
    return ROOT, "Unsaved project" if document else "No saved project"


class TerminalPanel:
    def __init__(self, window):
        from PySide import QtCore, QtWidgets

        owner = self

        class TerminalDock(QtWidgets.QDockWidget):
            def closeEvent(self, event):
                owner.end()
                super().closeEvent(event)

        self.dock = TerminalDock("Terminal", window)
        self.dock.setObjectName(PANEL_ID)
        self.dock.setAccessibleName("Local interactive terminal")
        body = QtWidgets.QWidget(self.dock)
        self.layout = QtWidgets.QVBoxLayout(body)
        self.info = QtWidgets.QLabel(body)
        self.info.setTextFormat(QtCore.Qt.PlainText)
        self.info.setWordWrap(True)
        self.info.setObjectName("AeroTerminalDirectory")
        self.info.setAccessibleName("Terminal session directory")
        self.layout.addWidget(self.info)
        row = QtWidgets.QHBoxLayout()
        self.browse = QtWidgets.QPushButton("Choose directory…", body)
        self.browse.setAccessibleName("Choose terminal working directory")
        self.use_project = QtWidgets.QPushButton("Use project directory", body)
        self.use_project.setAccessibleName("Use active project directory")
        row.addWidget(self.browse)
        row.addWidget(self.use_project)
        self.layout.addLayout(row)
        self.status = QtWidgets.QLabel("No session", body)
        self.status.setAccessibleName("Terminal status")
        self.status.setTextFormat(QtCore.Qt.PlainText)
        self.status.setWordWrap(True)
        self.layout.addWidget(self.status)
        self.placeholder = QtWidgets.QLabel(
            "Start a local shell to use the terminal.", body
        )
        self.layout.addWidget(self.placeholder, 1)
        line = QtWidgets.QHBoxLayout()
        self.line_input = QtWidgets.QLineEdit(body)
        self.line_input.setObjectName("AeroTerminalLineInput")
        self.line_input.setAccessibleName("Terminal line input")
        self.line_input.setPlaceholderText("Send a line to the terminal…")
        self.line_input.setMaxLength(4096)
        self.send_line_button = QtWidgets.QPushButton("Send line", body)
        self.send_line_button.setAccessibleName("Send line to terminal")
        line.addWidget(self.line_input, 1)
        line.addWidget(self.send_line_button)
        self.layout.addLayout(line)
        buttons = QtWidgets.QHBoxLayout()
        self.start_button = QtWidgets.QPushButton("Start shell", body)
        self.start_button.setAccessibleName("Start terminal shell")
        self.interrupt = QtWidgets.QPushButton("Ctrl-C", body)
        self.interrupt.setAccessibleName("Interrupt terminal foreground process")
        self.end_button = QtWidgets.QPushButton("End session", body)
        self.end_button.setAccessibleName("End terminal shell and its jobs")
        for button in (self.start_button, self.interrupt, self.end_button):
            buttons.addWidget(button)
        self.layout.addLayout(buttons)
        self.dock.setWidget(body)
        window.addDockWidget(QtCore.Qt.RightDockWidgetArea, self.dock)
        from .panel import PANEL_ID as PROJECT_PANEL_ID

        project_dock = window.findChild(QtWidgets.QDockWidget, PROJECT_PANEL_ID)
        if project_dock is not None:
            window.tabifyDockWidget(project_dock, self.dock)
        window.resizeDocks([self.dock], [640], QtCore.Qt.Horizontal)
        self.directory, self.project_label = project_directory()
        self.terminal = None
        self.timer = QtCore.QTimer(self.dock)
        self.timer.setObjectName("AeroWorkbenchTerminalTimer")
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.start_button.clicked.connect(self.start)
        self.end_button.clicked.connect(self.end)
        self.interrupt.clicked.connect(self.ctrl_c)
        self.browse.clicked.connect(self.choose)
        self.use_project.clicked.connect(self.choose_project)
        self.line_input.returnPressed.connect(self.send_line)
        self.send_line_button.clicked.connect(self.send_line)
        self.refresh()

    def refresh(self):
        ensure_main_thread()
        running = self.terminal is not None and self.terminal.value("pid") > 0
        self.browse.setEnabled(self.terminal is None)
        self.use_project.setEnabled(self.terminal is None)
        self.start_button.setEnabled(self.terminal is None)
        self.end_button.setEnabled(self.terminal is not None)
        self.interrupt.setEnabled(running)
        self.line_input.setEnabled(running)
        self.send_line_button.setEnabled(running)
        active, label = project_directory()
        self.info.setText(
            f"Session starts in: {self.directory}\nActive project: {label} · {active}"
        )
        if self.terminal is not None:
            self.status.setText(
                "Shell running" if running else "Shell exited · End session to restart"
            )

    def start(self, clean=False):
        ensure_main_thread()
        if self.terminal is not None:
            return
        try:
            self.directory = checked_directory(self.directory)
            self.terminal = NativeTerminal(self.dock.widget())
            self.layout.insertWidget(3, self.terminal.widget, 1)
            self.placeholder.hide()
            self.terminal.start(self.directory, clean=clean)
            self.terminal.widget.setFocus()
            self.refresh()
        except Exception as exc:
            if self.terminal is not None:
                self.terminal.close()
                self.terminal = None
            self.placeholder.show()
            self.status.setText(
                f"Terminal unavailable: {exc}\n"
                "Build the optional native dependency with scripts/build_terminal.py."
            )
            self.refresh()

    def ctrl_c(self):
        if self.terminal is not None:
            self.terminal.send("\x03")

    def send_line(self):
        if self.terminal is not None and self.terminal.value("pid") > 0:
            self.terminal.send(self.line_input.text() + "\n")
            self.line_input.clear()

    def end(self):
        ensure_main_thread()
        if self.terminal is not None:
            self.terminal.close()
            self.terminal = None
        self.placeholder.show()
        self.status.setText("Session ended")
        self.refresh()

    def choose(self):
        from PySide import QtWidgets

        if self.terminal is not None:
            return
        directory = QtWidgets.QFileDialog.getExistingDirectory(
            self.dock, "Terminal working directory", str(self.directory)
        )
        if directory:
            self.directory = checked_directory(directory)
            self.refresh()

    def choose_project(self):
        if self.terminal is None:
            self.directory, self.project_label = project_directory()
            self.refresh()


def show_terminal():
    global _panel
    ensure_main_thread()
    import FreeCADGui as Gui
    from PySide import QtCore

    if _panel is None:
        _panel = TerminalPanel(Gui.getMainWindow())
        QtCore.QCoreApplication.instance().aboutToQuit.connect(_panel.end)
    _panel.dock.show()
    from .workspace import current_workspace

    if current_workspace() is not None:
        window = Gui.getMainWindow()
        window.addDockWidget(QtCore.Qt.BottomDockWidgetArea, _panel.dock)
        window.resizeDocks([_panel.dock], [210], QtCore.Qt.Vertical)
    _panel.dock.raise_()
    return _panel.dock


def hide_terminal():
    if _panel is not None:
        _panel.end()
        _panel.dock.hide()
