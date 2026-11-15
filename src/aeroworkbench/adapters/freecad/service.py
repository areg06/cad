"""Compose the one command path used by the GUI and future transports."""

from aeroworkbench.commands.editing import ApplyEdits, Redo, Undo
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
    return dispatcher
