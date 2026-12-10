"""Serialized native transactions; no shape-internal edits or automatic disk saves."""

import threading
from contextlib import ExitStack, contextmanager
from dataclasses import replace

from aeroworkbench.commands.editing import (
    CreateBox,
    CreateRecipe,
    CreateWing,
    CreateWingDatum,
    DeleteObject,
    EditBox,
    EditRecipe,
    EditWing,
    MutationOutcome,
)
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode, Revision
from aeroworkbench.domain.model import GeometryRevision, Project
from aeroworkbench.domain.recipes import RecipeComponent
from aeroworkbench.domain.references import UnresolvedReference
from aeroworkbench.domain.validation import stable_id

from .host import ensure_main_thread
from .inspection import FreeCADInspection

_MUTATIONS = threading.Lock()
TRANSACTION_NAME = "AeroWorkbench: Edit geometry"


def managed_transaction_id(name):
    if name == TRANSACTION_NAME:
        return None  # Backward-compatible managed entries from earlier tasks.
    prefix = TRANSACTION_NAME + " ["
    if isinstance(name, str) and name.startswith(prefix) and name.endswith("]"):
        try:
            return stable_id(name[len(prefix) : -1], "transaction id")
        except ValueError:
            pass
    raise CommandFailure(ErrorCode.HISTORY_UNAVAILABLE, "No managed history entry")


def _write_project(doc, project):
    doc.getObject("AeroProject").ProjectJSON = project.to_json()


def _recompute(doc):
    # Native return value is a recompute count, not a success boolean.
    doc.recompute()


def _gui_document(doc):
    import FreeCAD as App

    if App.GuiUp:
        import FreeCADGui as Gui

        return Gui.getDocument(doc.Name)
    return None


class FreeCADCommands(FreeCADInspection):
    def __init__(
        self,
        document_source=None,
        selection_source=None,
        *,
        write_project=None,
        recompute=None,
        cancel_requested=None,
    ):
        super().__init__(document_source, selection_source)
        # Trusted adapter dependencies permit failure-injection acceptance tests.
        # These callables are never supplied through command requests/transport.
        self._write_project = write_project or _write_project
        self._recompute_document = recompute or _recompute
        self._cancel_requested = cancel_requested or (lambda: False)

    def _check_cancelled(self):
        # Trusted execution context only; never supplied as a transport field.
        try:
            cancelled = self._cancel_requested()
        except Exception:
            cancelled = True
        if cancelled:
            raise CommandFailure(
                ErrorCode.CANCELLED, "Operation cancelled at a safe checkpoint"
            )

    @contextmanager
    def _exclusive(self, request, *, check_durability=True):
        try:
            ensure_main_thread()
        except RuntimeError:
            raise CommandFailure(
                ErrorCode.WRONG_THREAD, "Use the host main thread"
            ) from None
        if not _MUTATIONS.acquire(blocking=False):
            raise CommandFailure(ErrorCode.BUSY, "Another mutation is in progress")
        try:
            import FreeCAD as App

            doc, project, index = self._context(
                request, check_durability=check_durability
            )
            if (
                App.getActiveTransaction() is not None
                or doc.HasPendingTransaction
                or doc.Transacting
            ):
                raise CommandFailure(
                    ErrorCode.BUSY, "A host transaction is already open"
                )
            if doc.UndoMode != 1:
                raise CommandFailure(
                    ErrorCode.UNDO_DISABLED, "Project undo must be enabled"
                )
            if doc.isTouched():
                raise CommandFailure(
                    ErrorCode.UNRECOMPUTED_DOCUMENT,
                    "Recompute pending document changes first",
                )
            if any("Invalid" in obj.State for obj in doc.Objects):
                raise CommandFailure(
                    ErrorCode.GEOMETRY_INVALID,
                    "Resolve invalid host objects before editing",
                )
            yield doc, project
        finally:
            _MUTATIONS.release()

    @staticmethod
    def _find(doc, object_id):
        for obj in doc.Objects:
            if object_id in (
                getattr(obj, "StableId", None),
                getattr(obj, "ReferenceId", None),
            ):
                return obj
        raise CommandFailure(ErrorCode.MISSING_OBJECT, "Object no longer exists")

    @staticmethod
    def _set_dimensions(obj, dimensions):
        obj.Length = dimensions.length_mm
        obj.Width = dimensions.width_mm
        obj.Height = dimensions.height_mm

    def _apply(self, doc, action):
        if type(action) is CreateRecipe:
            from .recipes import create_recipe_object

            if any(
                getattr(o, "StableId", None) == action.object_id for o in doc.Objects
            ):
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST, "Object identity already exists"
                )
            create_recipe_object(
                doc, action.component, check_cancelled=self._check_cancelled
            )
            return "created"
        if type(action) is CreateWingDatum:
            from .datum import create_datum

            try:
                create_datum(doc, action.reference)
            except UnresolvedReference as exc:
                raise CommandFailure(ErrorCode.UNRESOLVED_REFERENCE, str(exc)) from None
            return "created"
        if type(action) is CreateWing:
            from .wing import create_wing_object

            if any(
                getattr(o, "StableId", None) == action.object_id for o in doc.Objects
            ):
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST, "Object identity already exists"
                )
            create_wing_object(doc, action.component)
            return "created"
        if type(action) is CreateBox:
            if any(
                getattr(o, "StableId", None) == action.object_id for o in doc.Objects
            ):
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST, "Object identity already exists"
                )
            obj = doc.addObject("Part::Box", "AeroBox")
            obj.addProperty("App::PropertyString", "StableId", "AeroWorkbench")
            obj.StableId = action.object_id
            obj.setEditorMode("StableId", 1)
            obj.Label = action.label
            self._set_dimensions(obj, action.dimensions)
            return "created"
        obj = self._find(doc, action.object_id)
        if type(action) is EditRecipe:
            from .recipes import update_recipe_object

            try:
                update_recipe_object(obj, action.component)
            except ValueError as exc:
                raise CommandFailure(ErrorCode.INVALID_REQUEST, str(exc)) from None
            return "edited"
        if type(action) is EditWing:
            from .wing import WingProxy, update_wing_object

            if not isinstance(getattr(obj, "Proxy", None), WingProxy):
                raise CommandFailure(
                    ErrorCode.UNSUPPORTED_OBJECT_TYPE, "Object is not a managed wing"
                )
            update_wing_object(obj, action.component)
            return "edited"
        if type(action) is EditBox:
            if obj.TypeId != "Part::Box":
                raise CommandFailure(
                    ErrorCode.UNSUPPORTED_OBJECT_TYPE, "Object is not a parametric box"
                )
            self._set_dimensions(obj, action.dimensions)
            return "edited"
        if type(action) is DeleteObject:
            from .recipes import RecipeProxy, delete_recipe

            if isinstance(getattr(obj, "Proxy", None), RecipeProxy):
                delete_recipe(obj)
                return "deleted"
            if not obj.isDerivedFrom("Part::Feature") or obj.InList:
                raise CommandFailure(
                    ErrorCode.UNSUPPORTED_OBJECT_TYPE,
                    "Object is unsupported or has dependents",
                )
            if "ReferenceId" in obj.PropertiesList:
                from .durability import references_from_metadata, write_references

                metadata = doc.getObject("AeroProject")
                write_references(
                    metadata,
                    tuple(
                        r
                        for r in references_from_metadata(metadata)
                        if r.id != action.object_id
                    ),
                )
            doc.removeObject(obj.Name)
            return "deleted"
        raise CommandFailure(ErrorCode.INVALID_REQUEST, "Unsupported edit action")

    def _recompute_checked(self, doc):
        try:
            self._recompute_document(doc)
        except Exception:
            raise CommandFailure(
                ErrorCode.RECOMPUTE_FAILED, "Geometry recompute failed"
            ) from None
        if doc.isTouched() or any("Invalid" in obj.State for obj in doc.Objects):
            raise CommandFailure(
                ErrorCode.RECOMPUTE_FAILED, "Document did not recompute cleanly"
            )

    def _validate(self, doc, project):
        for obj in doc.Objects:
            if "StableId" not in obj.PropertiesList or not obj.isDerivedFrom(
                "Part::Feature"
            ):
                continue
            inspected = self._inspect(project, obj)
            if not inspected.kernel_valid or inspected.topology != "closed_solid":
                raise CommandFailure(
                    ErrorCode.GEOMETRY_INVALID, "Managed solid validation failed"
                )
        from .datum import validate_datums
        from .recipes import RecipeProxy, component_from_object, validate_recipe

        for obj in doc.Objects:
            if isinstance(getattr(obj, "Proxy", None), RecipeProxy):
                try:
                    validate_recipe(obj, component_from_object(obj))
                except ValueError as exc:
                    raise CommandFailure(ErrorCode.GEOMETRY_INVALID, str(exc)) from None

        try:
            validate_datums(doc, project)
        except UnresolvedReference as exc:
            raise CommandFailure(ErrorCode.UNRESOLVED_REFERENCE, str(exc)) from None

    @staticmethod
    def _restore_flags(doc, gui, modified):
        # _exclusive only admits an initially recomputed document. Abort restores
        # the saved native properties/shapes but leaves objects Touched in this host.
        # FeaturePython execution failures also leave Invalid after native abort.
        # Rebuild restored valid parameters before clearing introduced flags.
        if any("Invalid" in obj.State for obj in doc.Objects):
            doc.recompute()
            if any("Invalid" in obj.State for obj in doc.Objects) or doc.isTouched():
                raise RuntimeError("Restored document could not recompute")
        doc.purgeTouched()
        if gui is not None:
            gui.Modified = modified

    def apply_edits(self, request):
        with self._exclusive(request) as (doc, project), ExitStack() as resources:
            from aeroworkbench.domain.cfm56 import CFM56Recipe

            if any(
                isinstance(
                    getattr(getattr(a, "component", None), "recipe", None), CFM56Recipe
                )
                for a in request.actions
            ):
                from .engine_schematic import engine_budget

                resources.enter_context(engine_budget())
            self._check_cancelled()
            if doc.RedoCount and not request.discard_redo:
                raise CommandFailure(
                    ErrorCode.REDO_PENDING,
                    "Redo exists; explicitly discard it to start a new branch",
                )
            gui = _gui_document(doc)
            modified = gui.Modified if gui is not None else None
            changes = {"created": [], "edited": [], "deleted": []}
            components = {c.id: c for c in project.geometry.components}
            doc.openTransaction(f"{TRANSACTION_NAME} [{request.transaction_id}]")
            try:
                for action in request.actions:
                    self._check_cancelled()
                    changes[self._apply(doc, action)].append(action.object_id)
                    if type(action) in (CreateWing, EditWing, CreateRecipe, EditRecipe):
                        components[action.object_id] = action.component
                    elif type(action) is DeleteObject:
                        components.pop(action.object_id, None)
                    self._check_cancelled()
                self._recompute_checked(doc)
                self._check_cancelled()
                self._validate(doc, project)
                updated = replace(
                    project,
                    schema_version=max(project.schema_version, 2)
                    if any(isinstance(c, RecipeComponent) for c in components.values())
                    else project.schema_version,
                    geometry=GeometryRevision(
                        number=project.geometry.number + 1,
                        components=tuple(components.values()),
                    ),
                )
                try:
                    self._write_project(doc, updated)
                except Exception:
                    raise CommandFailure(
                        ErrorCode.PERSISTENCE_FAILED,
                        "Project record persistence failed",
                    ) from None
                self._recompute_checked(doc)
                self._validate(doc, updated)
                # Verify the stored record before committing the transaction.
                if doc.getObject("AeroProject").ProjectJSON != updated.to_json():
                    raise CommandFailure(
                        ErrorCode.PERSISTENCE_FAILED, "Project record mismatch"
                    )
                self._check_cancelled()
                doc.commitTransaction()
            except Exception:
                try:
                    doc.abortTransaction()
                    self._restore_flags(doc, gui, modified)
                except Exception:
                    raise CommandFailure(
                        ErrorCode.RECOVERY_FAILED,
                        "Rollback failed; stop editing this document",
                    ) from None
                raise
            return MutationOutcome(
                project.id,
                Revision(project.geometry.id, project.geometry.number),
                Revision(updated.geometry.id, updated.geometry.number),
                **{name: tuple(ids) for name, ids in changes.items()},
            )

    def _history(self, request, *, redo):
        with self._exclusive(request) as (doc, project):
            self._check_cancelled()
            names = doc.RedoNames if redo else doc.UndoNames
            if not names:
                raise CommandFailure(
                    ErrorCode.HISTORY_UNAVAILABLE, "No managed history entry"
                )
            source_transaction_id = managed_transaction_id(names[0])
            gui = _gui_document(doc)
            modified = gui.Modified if gui is not None else None
            operation, reverse = (doc.redo, doc.undo) if redo else (doc.undo, doc.redo)
            operation()
            try:
                self._recompute_checked(doc)
                restored = Project.from_json(doc.getObject("AeroProject").ProjectJSON)
                self._validate(doc, restored)
                self._check_cancelled()
            except Exception:
                try:
                    reverse()
                    # Recover through the real host, bypassing injected failures.
                    _recompute(doc)
                    self._validate(doc, project)
                    self._restore_flags(doc, gui, modified)
                except Exception:
                    raise CommandFailure(
                        ErrorCode.RECOVERY_FAILED, "History recovery failed"
                    ) from None
                raise
            return MutationOutcome(
                project.id,
                Revision(project.geometry.id, project.geometry.number),
                Revision(restored.geometry.id, restored.geometry.number),
                source_transaction_id=source_transaction_id,
            )

    def undo(self, request):
        return self._history(request, redo=False)

    def redo(self, request):
        return self._history(request, redo=True)
