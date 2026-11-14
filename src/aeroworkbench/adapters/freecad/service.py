"""Compose the one command path used by the GUI and future transports."""

from aeroworkbench.commands.editing import ApplyEdits, Redo, Undo
from aeroworkbench.commands.inspection import Dispatcher

from .editing import FreeCADCommands


def create_dispatcher(document_source=None, selection_source=None, **dependencies):
    backend = FreeCADCommands(document_source, selection_source, **dependencies)
    dispatcher = Dispatcher(backend)
    dispatcher.register(ApplyEdits, "apply_edits", backend.apply_edits)
    dispatcher.register(Undo, "undo", backend.undo)
    dispatcher.register(Redo, "redo", backend.redo)
    return dispatcher
