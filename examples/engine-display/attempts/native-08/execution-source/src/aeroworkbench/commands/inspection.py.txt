"""Typed inspection contracts and dispatcher, independent of host and transport."""

from __future__ import annotations

import logging
from contextlib import nullcontext
from dataclasses import asdict, dataclass, replace
from enum import Enum
from time import perf_counter
from typing import TYPE_CHECKING, Protocol

from aeroworkbench.domain.model import WingComponent
from aeroworkbench.domain.recipes import RecipeComponent
from aeroworkbench.domain.validation import integer, stable_id

if TYPE_CHECKING:
    from .assembly import AssemblyOutcome
    from .editing import MutationOutcome
    from .exporting import ExportOutcome
    from .persistence import PersistenceOutcome
    from .printing import PrintPreparationOutcome
    from .rendering import RenderSceneOutcome
    from .runtime import CheckpointOutcome, DiagnosticOutcome

LOG = logging.getLogger("aeroworkbench.commands")


class ErrorCode(str, Enum):
    MISSING_PROJECT = "missing_project"
    INVALID_PROJECT = "invalid_project"
    MISSING_OBJECT = "missing_object"
    INVALID_SELECTION = "invalid_selection"
    UNSUPPORTED_OBJECT_TYPE = "unsupported_object_type"
    STALE_REVISION = "stale_revision"
    WRONG_THREAD = "wrong_thread"
    INVALID_REQUEST = "invalid_request"
    HOST_ERROR = "host_error"
    BUSY = "busy"
    UNRECOMPUTED_DOCUMENT = "unrecomputed_document"
    UNDO_DISABLED = "undo_disabled"
    GEOMETRY_INVALID = "geometry_invalid"
    PERSISTENCE_FAILED = "persistence_failed"
    RECOMPUTE_FAILED = "recompute_failed"
    HISTORY_UNAVAILABLE = "history_unavailable"
    REDO_PENDING = "redo_pending"
    RECOVERY_FAILED = "recovery_failed"
    MISSING_MANIFEST = "missing_manifest"
    MANIFEST_MISMATCH = "manifest_mismatch"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    UNRESOLVED_REFERENCE = "unresolved_reference"
    MEMORY_ADMISSION = "memory_admission"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class CommandError:
    code: ErrorCode
    message: str


class CommandFailure(Exception):
    def __init__(self, code, message):
        self.error = CommandError(code, message)
        super().__init__(message)


@dataclass(frozen=True, kw_only=True)
class ReadRequest:
    expected_revision: str | None = None

    def __post_init__(self):
        if self.expected_revision is not None:
            stable_id(self.expected_revision, "expected revision")


@dataclass(frozen=True)
class GetProjectState(ReadRequest):
    pass


@dataclass(frozen=True)
class InspectSelection(ReadRequest):
    pass


@dataclass(frozen=True)
class MeasureObject(ReadRequest):
    object_id: str

    def __post_init__(self):
        super().__post_init__()
        stable_id(self.object_id, "object id")


@dataclass(frozen=True)
class ValidateGeometry(MeasureObject):
    allow_open_surface: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.allow_open_surface) is not bool:
            raise ValueError("allow_open_surface must be boolean")


@dataclass(frozen=True)
class Revision:
    id: str
    number: int

    def __post_init__(self):
        stable_id(self.id, "revision id")
        integer(self.number, "revision number")


@dataclass(frozen=True)
class Quantity:
    value: float
    unit: str


@dataclass(frozen=True)
class BoundingBox:
    minimum: tuple[float, float, float]
    maximum: tuple[float, float, float]
    unit: str = "mm"
    frame: str = "cad_flu"


@dataclass(frozen=True)
class ObjectInspection:
    object_id: str
    name: str
    label: str
    object_type: str
    project_id: str
    revision: Revision
    dimensions: tuple[float, float, float] | None
    dimension_unit: str
    bounding_box: BoundingBox | None
    solid_count: int
    volume: Quantity | None
    kernel_valid: bool
    topology: str
    findings: tuple[str, ...]


@dataclass(frozen=True)
class UnsupportedObject:
    name: str
    object_type: str
    reason: str


@dataclass(frozen=True)
class ProjectState:
    project_id: str
    name: str
    revision: Revision
    objects: tuple[ObjectInspection, ...]
    unsupported_objects: tuple[UnsupportedObject, ...]
    components: tuple[WingComponent | RecipeComponent, ...] = ()
    undo_count: int = 0
    redo_count: int = 0


@dataclass(frozen=True)
class SelectionInspection:
    objects: tuple[ObjectInspection, ...]


@dataclass(frozen=True)
class GeometryValidation:
    inspection: ObjectInspection
    accepted: bool
    intent: str


InspectionData = (
    ProjectState | ObjectInspection | SelectionInspection | GeometryValidation
)


@dataclass(frozen=True)
class CommandResult:
    command: str
    status: str
    data: (
        InspectionData
        | AssemblyOutcome
        | MutationOutcome
        | ExportOutcome
        | PersistenceOutcome
        | PrintPreparationOutcome
        | RenderSceneOutcome
        | CheckpointOutcome
        | DiagnosticOutcome
        | None
    ) = None
    error: CommandError | None = None
    transaction_id: str | None = None
    summary: str = ""

    def to_dict(self):
        return asdict(self)


class InspectionPort(Protocol):
    def get_project_state(self, request: GetProjectState) -> ProjectState: ...
    def inspect_selection(self, request: InspectSelection) -> SelectionInspection: ...
    def measure_object(self, request: MeasureObject) -> ObjectInspection: ...
    def validate_geometry(self, request: ValidateGeometry) -> GeometryValidation: ...


class Dispatcher:
    def __init__(self, backend: InspectionPort, *, execution_guard=nullcontext):
        self._execution_guard = execution_guard
        self._handlers = {
            GetProjectState: ("get_project_state", backend.get_project_state),
            InspectSelection: ("inspect_selection", backend.inspect_selection),
            MeasureObject: ("measure_object", backend.measure_object),
            ValidateGeometry: ("validate_geometry", backend.validate_geometry),
        }

    def register(self, request_type, name, handler):
        if request_type in self._handlers:
            raise ValueError("Request type already registered")
        self._handlers[request_type] = (name, handler)

    def execute(self, request) -> CommandResult:
        started = perf_counter()
        name, handler = self._handlers.get(type(request), ("unknown", None))
        try:
            if handler is None:
                raise CommandFailure(ErrorCode.INVALID_REQUEST, "Unknown request type")
            with self._execution_guard():
                result = CommandResult(name, "ok", data=handler(request))
        except CommandFailure as exc:
            result = CommandResult(name, "error", error=exc.error)
        except Exception:
            # Exception strings may include design names, paths or private input.
            result = CommandResult(
                name,
                "error",
                error=CommandError(ErrorCode.HOST_ERROR, "Host operation failed"),
            )
        summary = result.error.code.value if result.error else "completed"
        if result.data is not None:
            changes = [
                f"{len(getattr(result.data, key))} {key}"
                for key in ("created", "edited", "deleted")
                if getattr(result.data, key, ())
            ]
            revision = getattr(result.data, "revision", None)
            if changes:
                summary = "; ".join(changes)
            if revision is not None and hasattr(revision, "number"):
                summary += f"; revision {revision.number}"
            if hasattr(result.data, "bytes") and hasattr(result.data, "format"):
                summary = (
                    f"{result.data.format.upper()} export; {result.data.bytes} bytes"
                )
        result = replace(
            result,
            transaction_id=getattr(request, "transaction_id", None),
            summary=summary,
        )
        elapsed_ms = (perf_counter() - started) * 1000
        LOG.info(
            "command=%s duration_ms=%.3f status=%s",
            name,
            elapsed_ms,
            result.status,
            extra={
                "awb_event": {
                    "event": "command",
                    "command": name,
                    "duration_ms": elapsed_ms,
                    "status": result.status,
                    "transaction_id": result.transaction_id,
                }
            },
        )
        return result
