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
    "Aero_CreateWing",
    "Aero_SaveProject",
    "Aero_SaveProjectAs",
    "Aero_OpenProject",
    "Aero_CreatePlate",
    "Aero_CreateFuselage",
    "Aero_CreateSleeve",
    "Aero_EditRecipe",
    "Aero_StartBridge",
    "Aero_StopBridge",
    "Aero_ShowAssistant",
    "Aero_ShowTerminal",
    "Aero_ExportPart",
    "Aero_PreparePrint",
    "Aero_RenderPreview",
    "Aero_ShowResults",
    "Aero_ShowCFDQuality",
    "Aero_ShowAssembly",
    "Aero_ShowEngineDisplay",
    "Aero_NewProject",
    "Aero_CreateCFM56",
)
RESOURCES = Path(__file__).with_name("resources")


def _create_geometry(action, document_name):
    import FreeCADGui as Gui

    import FreeCAD as App
    from aeroworkbench.commands.editing import ApplyEdits
    from aeroworkbench.commands.inspection import GetProjectState

    from .panel import show_panel
    from .service import create_dispatcher

    doc = create_project_document(document_name)
    try:
        dispatcher = create_dispatcher()
        state = dispatcher.execute(GetProjectState())
        if state.status != "ok":
            raise RuntimeError(state.error.message)
        result = dispatcher.execute(
            ApplyEdits(
                (action,),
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


def _create_sample():
    from aeroworkbench.commands.editing import CreateBox
    from aeroworkbench.domain.primitives import BoxDimensions

    _create_geometry(
        CreateBox(BoxDimensions(40, 20, 5), label="Sample block (40 x 20 x 5 mm)"),
        "AeroWorkbenchSample",
    )


def _create_wing():
    from aeroworkbench.commands.editing import CreateWing

    _create_geometry(CreateWing(), "AeroWorkbenchWing")


def _create_recipe(kind):
    from aeroworkbench.commands.editing import CreateRecipe
    from aeroworkbench.domain.recipes import RECIPES, RecipeComponent

    component = RecipeComponent(
        name="A320ceo CFM56-5B · schematic" if kind == "cfm56_5b" else kind.title(),
        recipe=RECIPES[kind](),
    )
    _create_geometry(CreateRecipe(component), "AeroWorkbench" + kind.title())


def _new_project():
    from .panel import show_panel

    create_project_document("AeroWorkbenchProject")
    show_panel("Ready. Open Assistant, connect and describe your model.")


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


def _save_project(save_as=False):
    import FreeCADGui as Gui
    from PySide import QtWidgets

    import FreeCAD as App
    from aeroworkbench.commands.inspection import GetProjectState
    from aeroworkbench.commands.persistence import SaveProject

    from .panel import show_panel
    from .service import create_dispatcher

    dispatcher = create_dispatcher()
    # Save can repair a missing sidecar only through the explicit API option.
    # A new Save As path preserves the old pair and is available in the UI.
    state = dispatcher.execute(GetProjectState())
    if state.status != "ok":
        from aeroworkbench.domain.model import Project

        doc = App.ActiveDocument
        metadata = doc.getObject("AeroProject") if doc is not None else None
        if not save_as or metadata is None:
            show_panel(json.dumps(state.to_dict(), indent=2))
            return
        expected = Project.from_json(metadata.ProjectJSON).geometry.id
    else:
        expected = state.data.revision.id
    doc = App.ActiveDocument
    path = doc.FileName
    if save_as or not path:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            Gui.getMainWindow(),
            "Save AeroWorkbench project",
            path or "project.FCStd",
            "FreeCAD document (*.FCStd)",
        )
        if not path:
            return
        if not path.lower().endswith(".fcstd"):
            path += ".FCStd"
    result = dispatcher.execute(SaveProject(str(path), expected))
    show_panel(json.dumps(result.to_dict(), indent=2))


def _open_project():
    import FreeCADGui as Gui
    from PySide import QtWidgets

    from aeroworkbench.commands.persistence import OpenProject

    from .panel import show_panel
    from .service import create_dispatcher

    path, _ = QtWidgets.QFileDialog.getOpenFileName(
        Gui.getMainWindow(),
        "Open AeroWorkbench project",
        "",
        "FreeCAD document (*.FCStd)",
    )
    if not path:
        return
    result = create_dispatcher().execute(OpenProject(str(path)))
    if result.status == "ok":
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
    show_panel(json.dumps(result.to_dict(), indent=2))


def _bridge(start):
    from .bridge import start_bridge, stop_bridge
    from .panel import show_panel

    if start:
        path = start_bridge()
        show_panel(f"Local command bridge enabled. Private discovery file:\n{path}")
    else:
        stop_bridge()
        show_panel("Local command bridge stopped.")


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

    from .assembly_panel import show_assembly
    from .assistant_panel import show_assistant
    from .cfd_panel import show_cfd_quality
    from .engine_display_panel import show_engine_display
    from .export_panel import show_export
    from .panel import show_panel
    from .print_panel import show_print
    from .recipe_panel import edit_selected_recipe
    from .render_panel import show_render
    from .results_panel import show_results
    from .terminal_panel import show_terminal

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
            "Design workspace",
            "Open the model navigator and inspector",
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
        _Command(
            "Create wing",
            "Create the baseline 1000 mm full-span NACA 0012 wing",
            "wing.svg",
            _create_wing,
        ),
        _Command(
            "Save project",
            "Save native document and linked manifest",
            "panel.svg",
            _save_project,
            True,
        ),
        _Command(
            "Save project as…",
            "Save to a new native document and linked manifest",
            "panel.svg",
            lambda: _save_project(True),
            True,
        ),
        _Command(
            "Open project…",
            "Open and verify a native document and its manifest",
            "create.svg",
            _open_project,
        ),
        _Command(
            "Create plate",
            "Create dimensioned four-hole plate with corner fillets",
            "create.svg",
            lambda: _create_recipe("plate"),
        ),
        _Command(
            "Create fuselage section",
            "Create hollow ruled circular-station section",
            "wing.svg",
            lambda: _create_recipe("fuselage"),
        ),
        _Command(
            "Create revolved sleeve",
            "Create a dimensioned revolved hollow sleeve",
            "create.svg",
            lambda: _create_recipe("sleeve"),
        ),
        _Command(
            "Edit selected recipe…",
            "Edit bounded recipe dimensions in one transaction",
            "panel.svg",
            edit_selected_recipe,
            True,
        ),
        _Command(
            "Start command bridge",
            "Enable the private local MCP adapter channel",
            "panel.svg",
            lambda: _bridge(True),
        ),
        _Command(
            "Stop command bridge",
            "Disconnect clients and stop the local command queue",
            "panel.svg",
            lambda: _bridge(False),
        ),
        _Command(
            "Codex assistant",
            "Open the docked Codex assistant",
            "panel.svg",
            show_assistant,
        ),
        _Command(
            "Terminal",
            "Open the interactive local terminal",
            "panel.svg",
            show_terminal,
        ),
        _Command(
            "Export selected part…",
            "Verify and export precise STEP or derived STL/3MF",
            "panel.svg",
            show_export,
            True,
        ),
        _Command(
            "Prepare wing print trial…",
            "Split a derived section, check fit assumptions and export a labelled set",
            "panel.svg",
            show_print,
            True,
        ),
        _Command(
            "Render selected components…",
            "Create a revision-bound CPU studio preview with Blender",
            "panel.svg",
            show_render,
            True,
        ),
        _Command(
            "Aerodynamic results and comparison…",
            "Browse verified XFOIL/VSPAERO studies and export their comparison",
            "inspect.svg",
            show_results,
        ),
        _Command(
            "CFD quality and reference evidence…",
            "Review saved CFD setup, execution, steady quality and comparison limits",
            "inspect.svg",
            show_cfd_quality,
        ),
        _Command(
            "Aircraft assembly, mass and balance…",
            "Inspect illustrative rigid assemblies, mass sources, CG and inertia",
            "wing.svg",
            show_assembly,
        ),
        _Command(
            "Static engine display prototype…",
            "Edit illustrative non-operating parts; engine family unresolved",
            "panel.svg",
            show_engine_display,
        ),
        _Command(
            "New project",
            "Start a blank assistant-ready project",
            "create.svg",
            _new_project,
        ),
        _Command(
            "A320 engine schematic",
            "Create an editable CFM56-5B schematic reference",
            "create.svg",
            lambda: _create_recipe("cfm56_5b"),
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
            self.appendMenu(
                "AeroWorkbench",
                [
                    "Aero_ShowProject",
                    "Aero_CreateWing",
                    "Aero_CreatePlate",
                    "Aero_CreateFuselage",
                    "Aero_CreateSleeve",
                    "Aero_SaveProject",
                    "Aero_OpenProject",
                    "Aero_ShowAssistant",
                    "Aero_ShowTerminal",
                ],
            )
            self._initialized = True

        def Activated(self):
            from PySide import QtCore

            # FreeCAD is still rebuilding its menus/toolbars in this callback.
            # Let that native activation finish before replacing window chrome.
            self._aero_active = True
            QtCore.QTimer.singleShot(0, self._show_workspace)

        def _show_workspace(self):
            if getattr(self, "_aero_active", False):
                from .panel import show_panel

                show_panel()

        def Deactivated(self):
            self._aero_active = False
            from .assistant_panel import hide_assistant
            from .bridge import stop_bridge
            from .panel import hide_panel
            from .terminal_panel import hide_terminal

            hide_assistant()
            hide_terminal()
            stop_bridge()
            hide_panel()

        def GetClassName(self):
            return "Gui::PythonWorkbench"

    Gui.addWorkbench(AeroWorkbench())
