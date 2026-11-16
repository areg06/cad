"""Compose the one command path used by the GUI and future transports."""

from aeroworkbench.commands.assembly import (
    CheckAssemblyClearance,
    CreateAircraftDemo,
    CreateAssembly,
    GetAssemblyState,
    MakeInstanceIndependent,
    OpenAssembly,
    SaveAssembly,
    TessellateAssemblyPart,
    UpdateAssembly,
)
from aeroworkbench.commands.editing import ApplyEdits, Redo, Undo
from aeroworkbench.commands.engine_display import (
    CreateEngineDisplay,
    ExportStaticDisplayCasing,
    GetEngineDisplayState,
    InspectExplodedDisplay,
    UpdateEngineDisplay,
)
from aeroworkbench.commands.exporting import ExportPart
from aeroworkbench.commands.inspection import Dispatcher
from aeroworkbench.commands.persistence import OpenProject, SaveProject
from aeroworkbench.commands.printing import PreparePrint
from aeroworkbench.commands.rendering import PrepareRender
from aeroworkbench.commands.runtime import (
    CreateCheckpoint,
    RecoverCheckpoint,
    RunDiagnostics,
)

from .assembly import FreeCADAssembly
from .engine_display import FreeCADEngineDisplay
from .execution import native_command
from .runtime import FreeCADRuntime


def create_dispatcher(document_source=None, selection_source=None, **dependencies):
    backend = FreeCADRuntime(document_source, selection_source, **dependencies)
    dispatcher = Dispatcher(backend, execution_guard=native_command)
    dispatcher.register(ApplyEdits, "apply_edits", backend.apply_edits)
    dispatcher.register(Undo, "undo", backend.undo)
    dispatcher.register(Redo, "redo", backend.redo)
    dispatcher.register(SaveProject, "save_project", backend.save_project)
    dispatcher.register(OpenProject, "open_project", backend.open_project)
    dispatcher.register(
        CreateCheckpoint, "create_checkpoint", backend.create_checkpoint
    )
    dispatcher.register(
        RecoverCheckpoint, "recover_checkpoint", backend.recover_checkpoint
    )
    dispatcher.register(RunDiagnostics, "run_diagnostics", backend.run_diagnostics)
    dispatcher.register(ExportPart, "export_part", backend.export_part)
    dispatcher.register(PreparePrint, "prepare_print", backend.prepare_print)
    dispatcher.register(PrepareRender, "prepare_render", backend.prepare_render)
    assembly = FreeCADAssembly(backend._document)
    for request, name, handler in (
        (CreateAircraftDemo, "create_aircraft_demo", assembly.create_demo),
        (CreateAssembly, "create_assembly", assembly.create),
        (GetAssemblyState, "get_assembly_state", assembly.get_state),
        (UpdateAssembly, "update_assembly", assembly.update),
        (
            MakeInstanceIndependent,
            "make_instance_independent",
            assembly.make_independent,
        ),
        (SaveAssembly, "save_assembly", assembly.save),
        (OpenAssembly, "open_assembly", assembly.open),
        (CheckAssemblyClearance, "check_assembly_clearance", assembly.clearance),
        (TessellateAssemblyPart, "tessellate_assembly_part", assembly.tessellate),
    ):
        dispatcher.register(request, name, handler)
    display = FreeCADEngineDisplay(backend)
    for request, name, handler in (
        (CreateEngineDisplay, "create_engine_display", display.create),
        (GetEngineDisplayState, "get_engine_display_state", display.get_state),
        (UpdateEngineDisplay, "update_engine_display", display.update),
        (InspectExplodedDisplay, "inspect_exploded_display", display.inspect_exploded),
        (
            ExportStaticDisplayCasing,
            "export_static_display_casing",
            display.export_casing,
        ),
    ):
        dispatcher.register(request, name, handler)
    return dispatcher
