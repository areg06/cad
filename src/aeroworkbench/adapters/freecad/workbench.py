"""Lazy workbench registration verified on FreeCAD 1.1.4 and 27.1.0dev."""

import json
from pathlib import Path

from .host import create_project_document, ensure_main_thread

COMMANDS = (
    "Aero_CreateSample",
    "Aero_InspectSelection",
    "Aero_ShowProject",
    "Aero_Undo",
    "Aero_Redo",
)
RESOURCES = Path(__file__).with_name("resources")


def _create_sample():
    import FreeCADGui as Gui

    import FreeCAD as App
    from aeroworkbench.commands.editing import ApplyEdits, CreateBox
    from aeroworkbench.commands.inspection import GetProjectState
    from aeroworkbench.domain.primitives import BoxDimensions

    from .panel import show_panel
    from .service import create_dispatcher

    doc = create_project_document()
    try:
        dispatcher = create_dispatcher()
        state = dispatcher.execute(GetProjectState())
        if state.status != "ok":
            raise RuntimeError(state.error.message)
        result = dispatcher.execute(
            ApplyEdits(
                (
                    CreateBox(
                        BoxDimensions(40, 20, 5), label="Sample block (40 x 20 x 5 mm)"
                    ),
                ),
                expected_revision=state.data.revision.id,
            )
        )
        if result.status != "ok":
            raise RuntimeError(result.error.message)
    except Exception:
        App.closeDocument(doc.Name)
        raise
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    show_panel(json.dumps(result.to_dict(), indent=2))


def _inspect_selection():
    ensure_main_thread()

    from aeroworkbench.commands.inspection import InspectSelection

    from .panel import show_panel
    from .service import create_dispatcher

    result = create_dispatcher().execute(InspectSelection())
    show_panel(json.dumps(result.to_dict(), indent=2))


def _history(redo=False):
    from aeroworkbench.commands.editing import Redo, Undo
    from aeroworkbench.commands.inspection import GetProjectState

    from .panel import show_panel
    from .service import create_dispatcher

    dispatcher = create_dispatcher()
    state = dispatcher.execute(GetProjectState())
    result = state
    if state.status == "ok":
        operation = Redo if redo else Undo
        result = dispatcher.execute(operation(expected_revision=state.data.revision.id))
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
        _Command(
            "Undo geometry", "Undo one managed edit batch", "undo.svg", _history, True
        ),
        _Command(
            "Redo geometry",
            "Redo one managed edit batch",
            "redo.svg",
            lambda: _history(True),
            True,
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
