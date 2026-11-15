"""A session-bound manual editor sharing the agent-facing command path."""

from dataclasses import dataclass, replace
from time import perf_counter

from aeroworkbench.commands.editing import ApplyEdits, EditWing
from aeroworkbench.commands.inspection import (
    CommandFailure,
    ErrorCode,
    GetProjectState,
    ObjectInspection,
    Revision,
)
from aeroworkbench.domain.model import WingComponent, WingParameters

from .host import ensure_main_thread
from .inspection import _active_document, _selection
from .service import create_dispatcher
from .wing import WingProxy, component_from_object


@dataclass(frozen=True)
class LoadedWing:
    project_id: str
    revision: Revision
    component: WingComponent
    measured: ObjectInspection
    elapsed_ms: float = 0.0
    redo_count: int = 0
    transaction_id: str | None = None
    result_summary: str = ""


class WingEditSession:
    def __init__(self, document_source=None, selection_source=None):
        self._document = document_source or _active_document
        self._selection = selection_source or _selection
        self.dispatcher = create_dispatcher(self._document, self._selection)
        self.bound_document = None
        self.loaded = None

    @staticmethod
    def _live_selection(doc, selected):
        try:
            if doc is None or len(selected) != 1:
                return False
            obj = selected[0]
            name = obj.Name
            return (
                isinstance(name, str)
                and obj.Document == doc
                and doc.getObject(name) is obj
            )
        except (ReferenceError, RuntimeError, TypeError):
            return False

    def _state(self, expected_revision=None):
        result = self.dispatcher.execute(
            GetProjectState(expected_revision=expected_revision)
        )
        if result.status != "ok":
            raise CommandFailure(result.error.code, result.error.message)
        return result.data

    @staticmethod
    def _loaded(state, object_id, elapsed_ms=0.0, *, transaction_id=None, summary=""):
        component = next((c for c in state.components if c.id == object_id), None)
        measured = next((o for o in state.objects if o.object_id == object_id), None)
        if not isinstance(component, WingComponent) or measured is None:
            raise CommandFailure(ErrorCode.INVALID_SELECTION, "Select one managed wing")
        if (
            not measured.kernel_valid
            or measured.dimensions is None
            or measured.topology != "closed_solid"
            or measured.findings
        ):
            raise CommandFailure(
                ErrorCode.GEOMETRY_INVALID,
                "Resolve wing geometry/recompute errors first",
            )
        return LoadedWing(
            state.project_id,
            state.revision,
            component,
            measured,
            elapsed_ms,
            state.redo_count,
            transaction_id,
            summary,
        )

    def load(self):
        ensure_main_thread()
        self.bound_document, self.loaded = None, None
        doc = self._document()
        selected = self._selection() if doc is not None else []
        if not self._live_selection(doc, selected) or not isinstance(
            getattr(selected[0], "Proxy", None), WingProxy
        ):
            raise CommandFailure(
                ErrorCode.INVALID_SELECTION,
                "Select exactly one managed wing, then Load selected wing",
            )
        state = self._state()
        loaded = self._loaded(state, selected[0].StableId)
        if component_from_object(selected[0]) != loaded.component:
            raise CommandFailure(
                ErrorCode.INVALID_PROJECT,
                "Native properties differ from the project record; "
                "undo raw property edits",
            )
        self.bound_document, self.loaded = doc, loaded
        return loaded

    def check_current(self):
        ensure_main_thread()
        if self.loaded is None:
            raise CommandFailure(
                ErrorCode.INVALID_SELECTION, "Load a selected wing first"
            )
        doc = self._document()
        if doc is not self.bound_document:
            raise CommandFailure(
                ErrorCode.INVALID_SELECTION,
                "Active document changed; reload the selected wing",
            )
        selected = self._selection()
        if (
            not self._live_selection(doc, selected)
            or getattr(selected[0], "StableId", None) != self.loaded.component.id
        ):
            raise CommandFailure(
                ErrorCode.INVALID_SELECTION,
                "Selection changed; reload the selected wing",
            )
        state = self._state(self.loaded.revision.id)
        if state.project_id != self.loaded.project_id:
            raise CommandFailure(
                ErrorCode.INVALID_PROJECT,
                "Project identity changed; reload the selected wing",
            )
        return state

    def apply(self, parameters, *, discard_redo=False):
        if not isinstance(parameters, WingParameters):
            raise ValueError("Validated WingParameters required")
        self.check_current()
        component = replace(self.loaded.component, parameters=parameters)
        if component == self.loaded.component:
            raise CommandFailure(
                ErrorCode.INVALID_REQUEST, "No parameter changes to apply"
            )
        started = perf_counter()
        result = self.dispatcher.execute(
            ApplyEdits(
                (EditWing(component),),
                expected_revision=self.loaded.revision.id,
                discard_redo=discard_redo,
            )
        )
        elapsed = (perf_counter() - started) * 1000
        if result.status != "ok":
            raise CommandFailure(result.error.code, result.error.message)
        self.loaded = self._loaded(
            self._state(),
            component.id,
            elapsed,
            transaction_id=result.transaction_id,
            summary=result.summary,
        )
        return self.loaded
