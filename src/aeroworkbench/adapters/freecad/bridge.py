"""Explicit local bridge; one Qt timer marshals every CAD read/write to GUI."""

from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.codex.scope import TurnScope
from aeroworkbench.adapters.local_bridge import (
    MUTATING_METHODS,
    CallQueue,
    LocalServer,
    error_result,
)
from aeroworkbench.commands.editing import (
    ApplyEdits,
    CreateRecipe,
    CreateWing,
    EditRecipe,
    EditWing,
    Undo,
)
from aeroworkbench.commands.exporting import ExportPart, ExportSettings
from aeroworkbench.commands.inspection import (
    GetProjectState,
    InspectSelection,
    MeasureObject,
    ProjectState,
    ValidateGeometry,
)
from aeroworkbench.domain.cfm56 import CFM56Recipe
from aeroworkbench.domain.model import Project, WingComponent, WingParameters
from aeroworkbench.domain.recipes import RecipeComponent
from aeroworkbench.domain.validation import fields, new_id, number, stable_id

from .host import ensure_main_thread
from .service import create_dispatcher

PARAMETER_UNITS = {
    "total_span_mm": "mm",
    "root_chord_mm": "mm",
    "tip_chord_mm": "mm",
    "sweep_deg": "deg",
    "dihedral_deg": "deg",
    "twist_deg": "deg",
    "length_mm": "mm",
    "fan_diameter_mm": "mm",
    "shell_sweep_deg": "deg",
}
_controller = None


class NativeCommands:
    def __init__(self):
        self._cancel_requested = lambda: False
        self.dispatcher = create_dispatcher(
            cancel_requested=lambda: self._cancel_requested()
        )
        self.document = None
        self.session_id = None
        self.turn_scope = None

    def sync(self):
        ensure_main_thread()
        import FreeCAD as App

        current = App.ActiveDocument
        if current is not self.document:
            if self.turn_scope is not None:
                self.turn_scope.invalidate("Active document changed; start a new turn")
            self.document = current
            self.session_id = new_id() if current is not None else None
        return current

    def clear(self):
        self.document = None
        self.session_id = None
        self.turn_scope = None

    def bind_turn(self, session_id, revision_id, *, client_id=None):
        ensure_main_thread()
        self.sync()
        if session_id != self.session_id:
            raise ValueError("Document changed before turn submission")
        self.turn_scope = TurnScope(session_id, revision_id, client_id=client_id)

    def turn_context_error(self):
        scope = self.turn_scope
        if scope is None:
            return ""
        metadata = self.document.getObject("AeroProject") if self.document else None
        try:
            revision = Project.from_json(metadata.ProjectJSON).geometry.id
        except (AttributeError, ValueError):
            revision = None
        return scope.check(self.session_id, revision)

    def handle(self, request, *, cancel_requested=None):
        ensure_main_thread()
        transport_cancelled = cancel_requested or (lambda: False)
        scope = self.turn_scope
        self._cancel_requested = lambda: transport_cancelled() or (
            request.client_id is not None
            and scope is not None
            and request.client_id == scope.client_id
            and bool(scope.invalid_reason)
        )
        try:
            return self._handle(request)
        finally:
            self._cancel_requested = lambda: False

    def _handle(self, request):
        ensure_main_thread()
        import FreeCAD as App

        doc = self.sync()
        base = {
            "document_session_id": self.session_id,
            "host_main_thread": True,
            "host_gui_up": bool(App.GuiUp),
            "transaction_id": request.id
            if request.method in MUTATING_METHODS
            else None,
        }
        scope = self.turn_scope
        context_error = ""
        if request.client_id is not None:
            if scope is None or request.client_id != scope.client_id:
                context_error = "Assistant turn changed; request is no longer active"
            else:
                context_error = self.turn_context_error()
        elif scope is not None and scope.client_id is None:
            context_error = self.turn_context_error()  # Legacy in-process scope.
        if context_error:
            return {
                **base,
                **error_result(request.method, "turn_context_changed", context_error),
            }
        if doc is None:
            return {
                **base,
                **error_result(request.method, "missing_project", "No active project"),
            }
        if request.session_id is not None and request.session_id != self.session_id:
            return {
                **base,
                **error_result(
                    request.method,
                    "wrong_session",
                    "Document session changed; inspect again",
                ),
            }
        try:
            args = request.arguments
            expected = args.get("expected_revision")
            if request.method != "get_project_state" or expected is not None:
                stable_id(expected, "expected revision")
            operation = request.method
            if operation in (
                "get_project_state",
                "inspect_selection",
                "undo_transaction",
            ):
                fields(args, ("expected_revision",), "command arguments")
                command = {
                    "get_project_state": GetProjectState,
                    "inspect_selection": InspectSelection,
                    "undo_transaction": Undo,
                }[operation](expected_revision=expected)
                if operation == "undo_transaction":
                    command = Undo(
                        expected_revision=expected, transaction_id=request.id
                    )
            elif operation == "measure_object":
                fields(args, ("expected_revision", "object_id"), "command arguments")
                command = MeasureObject(args["object_id"], expected_revision=expected)
            elif operation == "validate_geometry":
                fields(
                    args,
                    ("expected_revision", "object_id", "allow_open_surface"),
                    "command arguments",
                )
                command = ValidateGeometry(
                    args["object_id"],
                    expected_revision=expected,
                    allow_open_surface=args["allow_open_surface"],
                )
            elif operation == "create_wing":
                fields(
                    args,
                    (
                        "expected_revision",
                        "parameters",
                        "length_unit",
                        "angle_unit",
                        "discard_redo",
                    ),
                    "command arguments",
                )
                if args["length_unit"] != "mm" or args["angle_unit"] != "deg":
                    raise ValueError("Wing parameters require explicit mm and deg")
                command = ApplyEdits(
                    (
                        CreateWing(
                            WingComponent(
                                parameters=WingParameters.from_dict(args["parameters"])
                            )
                        ),
                    ),
                    expected_revision=expected,
                    discard_redo=args["discard_redo"],
                    transaction_id=request.id,
                )
            elif operation in ("create_engine_schematic", "clone_engine_schematic"):
                if operation == "create_engine_schematic":
                    fields(
                        args,
                        (
                            "expected_revision",
                            "parameters",
                            "engine_family",
                            "length_unit",
                            "angle_unit",
                            "discard_redo",
                        ),
                        "engine schematic arguments",
                    )
                    if (
                        args["engine_family"] != "CFM56-5B"
                        or args["length_unit"] != "mm"
                        or args["angle_unit"] != "deg"
                    ):
                        raise ValueError(
                            "Only the CFM56-5B schematic in mm/deg is supported"
                        )
                    parameters = fields(
                        args["parameters"],
                        CFM56Recipe.__dataclass_fields__,
                        "engine parameters",
                    )
                    component = RecipeComponent(
                        name="A320ceo CFM56-5B · schematic",
                        recipe=CFM56Recipe(**parameters),
                    )
                else:
                    fields(
                        args,
                        ("expected_revision", "object_id", "discard_redo"),
                        "engine clone arguments",
                    )
                    stable_id(args["object_id"], "engine object")
                    state = self.dispatcher.execute(
                        GetProjectState(expected_revision=expected)
                    )
                    if state.status != "ok":
                        return {**base, **state.to_dict(), "command": operation}
                    original = next(
                        (c for c in state.data.components if c.id == args["object_id"]),
                        None,
                    )
                    if not isinstance(original, RecipeComponent) or not isinstance(
                        original.recipe, CFM56Recipe
                    ):
                        raise ValueError(
                            "Clone requires a managed CFM56-5B schematic object"
                        )
                    component = replace(
                        original,
                        id=new_id(),
                        name="CFM56-5B schematic · independent copy",
                    )
                command = ApplyEdits(
                    (CreateRecipe(component),),
                    expected_revision=expected,
                    discard_redo=args["discard_redo"],
                    transaction_id=request.id,
                )
            elif operation == "set_parameter":
                fields(
                    args,
                    (
                        "expected_revision",
                        "object_id",
                        "parameter",
                        "value",
                        "unit",
                        "discard_redo",
                    ),
                    "command arguments",
                )
                name = args["parameter"]
                if (
                    not isinstance(name, str)
                    or name not in PARAMETER_UNITS
                    or args["unit"] != PARAMETER_UNITS[name]
                ):
                    raise ValueError(
                        "Use a supported wing parameter and its mm/deg unit"
                    )
                value = number(args["value"], name)
                state = self.dispatcher.execute(
                    GetProjectState(expected_revision=expected)
                )
                if state.status != "ok":
                    return {
                        **base,
                        **state.to_dict(),
                        "command": operation,
                        "transaction_id": request.id,
                    }
                stable_id(args["object_id"], "wing object")
                component = next(
                    (c for c in state.data.components if c.id == args["object_id"]),
                    None,
                )
                if (
                    isinstance(component, WingComponent)
                    and name in WingParameters.__dataclass_fields__
                    and name != "airfoil"
                ):
                    parameters = replace(component.parameters, **{name: value})
                    action = EditWing(replace(component, parameters=parameters))
                elif (
                    isinstance(component, RecipeComponent)
                    and isinstance(component.recipe, CFM56Recipe)
                    and name in CFM56Recipe.__dataclass_fields__
                ):
                    parameters = replace(component.recipe, **{name: value})
                    action = EditRecipe(replace(component, recipe=parameters))
                else:
                    return {
                        **base,
                        **error_result(
                            operation,
                            "unsupported_object_type",
                            "Use a declared parameter of this wing or engine schematic",
                        ),
                    }
                command = ApplyEdits(
                    (action,),
                    expected_revision=expected,
                    discard_redo=args["discard_redo"],
                    transaction_id=request.id,
                )
            elif operation == "export_part":
                fields(
                    args,
                    ("expected_revision", "object_id", "format", "length_unit")
                    + (("settings",) if "settings" in args else ()),
                    "command arguments",
                )
                settings = args.get("settings")
                if settings is not None:
                    fields(
                        settings, ExportSettings.__dataclass_fields__, "export settings"
                    )
                command = ExportPart(
                    args["object_id"],
                    expected,
                    args["format"],
                    args["length_unit"],
                    settings=ExportSettings(**settings)
                    if settings is not None
                    else ExportSettings(),
                )
            else:
                raise ValueError("Unsupported command")
            result = self.dispatcher.execute(command)
            encoded = result.to_dict()
            encoded["command"] = operation
            if base["transaction_id"] is not None and encoded["transaction_id"] is None:
                encoded["transaction_id"] = base["transaction_id"]
            if result.status == "ok" and isinstance(result.data, ProjectState):
                encoded["data"]["components"] = [
                    c.to_dict() for c in result.data.components
                ]
                encoded["data"]["units"] = {"length": "mm", "angle": "deg"}
            if (
                result.status == "ok"
                and operation in ("create_engine_schematic", "clone_engine_schematic")
                and App.GuiUp
            ):
                # Geometry is already committed. A view failure must never
                # encourage replay of the successful creation transaction.
                try:
                    import FreeCADGui as Gui

                    view = Gui.activeDocument().activeView()
                    view.viewAxonometric()
                    from PySide import QtCore

                    def finish_frame(expected_doc=doc):
                        if App.ActiveDocument is expected_doc and Gui.activeDocument():
                            Gui.activeDocument().activeView().fitAll()

                    # Let the committed shape's scene update finish before
                    # the final fit; never rebuild geometry from this callback.
                    QtCore.QTimer.singleShot(100, finish_frame)
                    view.fitAll()
                    encoded["view_updated"] = True
                except Exception as exc:
                    encoded["view_updated"] = False
                    encoded["view_update_error"] = type(exc).__name__
            if result.status == "ok" and self.turn_scope is not None:
                # Only this serialized bridge's successful edits advance the
                # allowed revision. Manual edits never refresh the binding.
                metadata = doc.getObject("AeroProject")
                revision = Project.from_json(metadata.ProjectJSON).geometry.id
                if request.client_id == self.turn_scope.client_id:
                    self.turn_scope.advance(revision)
                elif revision != self.turn_scope.revision_id:
                    self.turn_scope.invalidate(
                        "Project changed outside this turn; start a new turn"
                    )
            return {**base, **encoded}
        except ValueError as exc:
            return {**base, **error_result(request.method, "invalid_request", str(exc))}


class BridgeController:
    def __init__(self, parent):
        ensure_main_thread()
        from PySide import QtCore

        import FreeCAD as App

        self.context = NativeCommands()
        self.calls = CallQueue()
        self.endpoint = (
            Path(App.getUserAppDataDir()) / "AeroWorkbench" / "bridge" / "endpoint.json"
        )
        self.server = LocalServer(self.endpoint, self.calls)
        self.closed = False
        self.pumping = False
        self.stop_requested = False
        self.timer = QtCore.QTimer(parent)
        self.timer.setObjectName("AeroWorkbenchCommandBridgeTimer")
        self.timer.setInterval(20)
        self.timer.timeout.connect(self.pump)
        self.timer.start()
        self.application = QtCore.QCoreApplication.instance()
        self.application.aboutToQuit.connect(self.stop)

    def pump(self):
        ensure_main_thread()
        if not self.closed and not self.pumping:
            self.pumping = True
            try:
                self.context.sync()

                def handle(request, *, cancel_requested):
                    return self.context.handle(
                        request,
                        cancel_requested=lambda: cancel_requested()
                        or self.stop_requested,
                    )

                self.calls.drain(handle, with_cancellation=True)
            finally:
                self.pumping = False
                if self.stop_requested:
                    self.stop()

    def stop(self):
        global _controller
        ensure_main_thread()
        if self.closed:
            return
        if self.pumping:
            self.stop_requested = True
            return
        self.closed = True
        self.timer.stop()
        self.timer.timeout.disconnect(self.pump)
        self.timer.deleteLater()
        self.server.close()
        self.context.clear()
        try:
            self.application.aboutToQuit.disconnect(self.stop)
        except (RuntimeError, TypeError):
            pass
        if _controller is self:
            _controller = None


def start_bridge():
    global _controller
    ensure_main_thread()
    import FreeCADGui as Gui

    if _controller is None:
        _controller = BridgeController(Gui.getMainWindow())
    return _controller.endpoint


def stop_bridge():
    ensure_main_thread()
    if _controller is not None:
        _controller.stop()
