"""Read-only FreeCAD implementation. Never recomputes or assigns properties."""

from aeroworkbench.commands.inspection import (
    BoundingBox,
    CommandFailure,
    ErrorCode,
    GeometryValidation,
    ObjectInspection,
    ProjectState,
    Quantity,
    Revision,
    SelectionInspection,
    UnsupportedObject,
)
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.validation import (
    UnsupportedSchema,
    ValidationError,
    number,
    stable_id,
)

from .host import ensure_main_thread


def _active_document():
    import FreeCAD as App

    return App.ActiveDocument


def _selection():
    import FreeCAD as App

    if not App.GuiUp:
        raise CommandFailure(
            ErrorCode.INVALID_SELECTION, "Selection requires a GUI session"
        )
    import FreeCADGui as Gui

    return Gui.Selection.getSelection()


class FreeCADInspection:
    def __init__(self, document_source=None, selection_source=None):
        self._document = document_source or _active_document
        self._selection = selection_source or _selection

    def _context(self, request, *, check_durability=True):
        try:
            ensure_main_thread()
        except RuntimeError:
            raise CommandFailure(
                ErrorCode.WRONG_THREAD, "Run geometry commands on the host main thread"
            ) from None
        doc = self._document()
        if doc is None:
            raise CommandFailure(ErrorCode.MISSING_PROJECT, "No active project")
        if doc.Transacting or doc.HasPendingTransaction:
            raise CommandFailure(ErrorCode.BUSY, "A host transaction is in progress")
        metadata = doc.getObject("AeroProject")
        if metadata is None or "ProjectJSON" not in metadata.PropertiesList:
            if doc.getObject("AeroPrintManifest") is not None:
                raise CommandFailure(
                    ErrorCode.INVALID_PROJECT,
                    "Derived print preview: "
                    "activate the engineering source project to edit",
                )
            raise CommandFailure(ErrorCode.INVALID_PROJECT, "No project record")
        try:
            project = Project.from_json(metadata.ProjectJSON)
        except UnsupportedSchema as exc:
            raise CommandFailure(ErrorCode.UNSUPPORTED_SCHEMA, str(exc)) from None
        except ValidationError:
            raise CommandFailure(
                ErrorCode.INVALID_PROJECT, "Invalid project record"
            ) from None
        if check_durability:
            from .durability import verify_document

            verify_document(doc, project)
        if (
            request.expected_revision is not None
            and request.expected_revision != project.geometry.id
        ):
            raise CommandFailure(ErrorCode.STALE_REVISION, "Project revision changed")
        index = {}
        for obj in doc.Objects:
            if "StableId" not in obj.PropertiesList:
                continue
            try:
                object_id = stable_id(obj.StableId, "object id")
            except ValidationError:
                raise CommandFailure(
                    ErrorCode.INVALID_PROJECT, "Invalid stored object identity"
                ) from None
            if object_id in index:
                raise CommandFailure(
                    ErrorCode.INVALID_PROJECT, "Duplicate stored object identity"
                )
            index[object_id] = obj
        return doc, project, index

    def _object(self, request):
        doc, project, index = self._context(request)
        obj = index.get(request.object_id)
        if obj is None:
            raise CommandFailure(ErrorCode.MISSING_OBJECT, "Object no longer exists")
        return project, obj

    @staticmethod
    def _inspect(project, obj):
        if not obj.isDerivedFrom("Part::Feature"):
            raise CommandFailure(
                ErrorCode.UNSUPPORTED_OBJECT_TYPE, "Object has no supported Part shape"
            )
        shape = obj.Shape
        findings = []
        if "Invalid" in obj.State:
            findings.append("host_object_invalid")
        if "Touched" in obj.State:
            findings.append("pending_recompute")
        dimensions, bounds, volume = None, None, None
        solids = len(shape.Solids) if not shape.isNull() else 0
        valid = not shape.isNull() and shape.isValid()
        topology = "empty"
        if shape.isNull():
            findings.append("empty_shape")
        else:
            if not valid:
                findings.append("kernel_invalid")
            # Display triangulation can under-bound curved native geometry.
            bb = shape.optimalBoundingBox(False, False)
            minimum = tuple(number(v, "bound") for v in (bb.XMin, bb.YMin, bb.ZMin))
            maximum = tuple(number(v, "bound") for v in (bb.XMax, bb.YMax, bb.ZMax))
            if any(hi < lo for lo, hi in zip(minimum, maximum)):
                raise CommandFailure(ErrorCode.HOST_ERROR, "Invalid shape bounds")
            bounds = BoundingBox(minimum, maximum)
            dimensions = tuple(hi - lo for lo, hi in zip(minimum, maximum))
            # Be conservative with compounds containing extra faces or wires.
            closed_solids = (
                solids > 0
                and all(s.isClosed() for s in shape.Solids)
                and sum(len(s.Faces) for s in shape.Solids) == len(shape.Faces)
                and sum(len(s.Edges) for s in shape.Solids) == len(shape.Edges)
            )
            if closed_solids:
                topology = "closed_solid"
                if valid:
                    measured = number(shape.Volume, "volume", 0)
                    volume = Quantity(measured, "mm^3")
            elif solids:
                topology = "mixed"
                findings.append("mixed_or_unclosed_topology")
            elif shape.Faces:
                topology = "closed_shell" if shape.isClosed() else "open_surface"
                findings.append("no_enclosed_solid_volume")
            else:
                topology = "wire_or_points"
                findings.append("no_enclosed_solid_volume")
        return ObjectInspection(
            obj.StableId,
            obj.Name,
            obj.Label,
            obj.TypeId,
            project.id,
            Revision(project.geometry.id, project.geometry.number),
            dimensions,
            "mm",
            bounds,
            solids,
            volume,
            bool(valid),
            topology,
            tuple(findings),
        )

    def get_project_state(self, request):
        doc, project, index = self._context(request)
        from .engine_schematic import EngineProxy

        engine_owned = {
            child.Name
            for obj in doc.Objects
            if isinstance(getattr(obj, "Proxy", None), EngineProxy)
            for child in obj.OwnedFeatures
        }
        objects, unsupported = [], []
        for obj in doc.Objects:
            if obj.Name == "AeroProject" or obj.Name in engine_owned:
                continue
            if "StableId" not in obj.PropertiesList:
                unsupported.append(
                    UnsupportedObject(obj.Name, obj.TypeId, "no_stable_id")
                )
            elif not obj.isDerivedFrom("Part::Feature"):
                unsupported.append(
                    UnsupportedObject(obj.Name, obj.TypeId, "unsupported_object_type")
                )
            else:
                objects.append(self._inspect(project, obj))
        return ProjectState(
            project.id,
            project.name,
            Revision(project.geometry.id, project.geometry.number),
            tuple(objects),
            tuple(unsupported),
            project.geometry.components,
            doc.UndoCount,
            doc.RedoCount,
        )

    def inspect_selection(self, request):
        doc, project, index = self._context(request)
        selected = self._selection()
        if not selected:
            raise CommandFailure(ErrorCode.INVALID_SELECTION, "Select a project object")
        objects = []
        for obj in selected:
            try:
                if obj.Document != doc or doc.getObject(obj.Name) is None:
                    raise ReferenceError
                object_id = getattr(obj, "StableId", None)
            except (ReferenceError, RuntimeError):
                raise CommandFailure(
                    ErrorCode.INVALID_SELECTION,
                    "Selection is outside the active project",
                ) from None
            if object_id not in index:
                raise CommandFailure(
                    ErrorCode.UNSUPPORTED_OBJECT_TYPE, "Selected object is unmanaged"
                )
            objects.append(self._inspect(project, index[object_id]))
        return SelectionInspection(tuple(objects))

    def measure_object(self, request):
        project, obj = self._object(request)
        return self._inspect(project, obj)

    def validate_geometry(self, request):
        inspection = self.measure_object(request)
        accepted = (
            inspection.kernel_valid
            and not any(
                finding in inspection.findings
                for finding in ("host_object_invalid", "pending_recompute")
            )
            and (
                inspection.topology == "closed_solid"
                or (
                    request.allow_open_surface and inspection.topology == "open_surface"
                )
            )
        )
        return GeometryValidation(
            inspection,
            accepted,
            "open_surface_allowed" if request.allow_open_surface else "closed_solid",
        )
