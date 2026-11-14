"""Lazy workbench registration verified on FreeCAD 1.1.4 and 27.1.0dev."""

import json
from pathlib import Path

from .host import create_sample_document, ensure_main_thread

COMMANDS = ("Aero_CreateSample", "Aero_InspectSelection", "Aero_ShowProject")
RESOURCES = Path(__file__).with_name("resources")


def _create_sample():
    import FreeCADGui as Gui

    from .panel import show_panel

    create_sample_document()
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    show_panel("A simple CAD fixture; wing generation is a later task.")


def _inspect_selection():
    ensure_main_thread()

    from aeroworkbench.commands.inspection import Dispatcher, InspectSelection

    from .inspection import FreeCADInspection
    from .panel import show_panel

    result = Dispatcher(FreeCADInspection()).execute(InspectSelection())
    show_panel(json.dumps(result.to_dict(), indent=2))


class _Command:
    def __init__(self, title, tooltip, icon, callback, requires_document=False):
        self.title = title
        self.tooltip = tooltip
        self.icon = icon
        self.callback = callback
        self.requires_document = requires_document

    def GetResources(self):
        return {
            "MenuText": self.title,
            "ToolTip": self.tooltip,
            "Pixmap": str(RESOURCES / self.icon),
        }

    def IsActive(self):
        import FreeCAD as App

        return not self.requires_document or App.ActiveDocument is not None

    def Activated(self):
        import FreeCAD as App

        try:
            ensure_main_thread()
            self.callback()
        except Exception as exc:
            App.Console.PrintError(f"AeroWorkbench: {exc}\n")


def register_commands():
    ensure_main_thread()
    import FreeCADGui as Gui

    from .panel import show_panel

    definitions = (
        _Command(
            "Create sample",
            "Create a 40 x 20 x 5 mm sample block",
            "create.svg",
            _create_sample,
        ),
        _Command(
            "Inspect selection",
            "Show selected objects without editing",
            "inspect.svg",
            _inspect_selection,
            True,
        ),
        _Command(
            "Project panel",
            "Open the project panel and host diagnostics",
            "panel.svg",
            show_panel,
        ),
    )
    existing = set(Gui.listCommands())
    for name, command in zip(COMMANDS, definitions):
        if name not in existing:
            Gui.addCommand(name, command)


def register_workbench():
    ensure_main_thread()
    import FreeCADGui as Gui

    if "AeroWorkbench" in Gui.listWorkbenches():
        return

    class AeroWorkbench(Gui.Workbench):
        MenuText = "AeroWorkbench"
        ToolTip = "Aviation CAD project tools"
        Icon = str(RESOURCES / "workbench.svg")

        def Initialize(self):
            if getattr(self, "_initialized", False):
                return
            register_commands()
            self.appendToolbar("AeroWorkbench", list(COMMANDS))
            self.appendMenu("AeroWorkbench", list(COMMANDS))
            self._initialized = True

        def Activated(self):
            from .panel import show_panel

            show_panel()

        def Deactivated(self):
            from .panel import hide_panel

            hide_panel()

        def GetClassName(self):
            return "Gui::PythonWorkbench"

    Gui.addWorkbench(AeroWorkbench())
