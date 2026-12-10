"""GUI-thread document access for the modern workspace, never imported by domain."""

import json
import math
from contextlib import contextmanager
from pathlib import Path

from aeroworkbench.adapters.workspace_presenter import ComponentItem
from aeroworkbench.domain.reference_editor import REFERENCE_LAYOUT, ReferenceDimensions

from .execution import native_command
from .host import ensure_main_thread


@contextmanager
def _reference_budget():
    from aeroworkbench.adapters.process_metrics import (
        admission_bytes,
        own_process_memory,
    )
    from aeroworkbench.adapters.runtime_state import get_runtime
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    if memory_pressure_flag() != 1:
        raise ValueError("Free memory before rebuilding the engine model")
    with get_runtime().admission.claim(admission_bytes(own_process_memory())):
        yield


def document_kind(doc):
    if doc is None:
        return "empty"
    if (
        doc.getObject("AeroDeskEngine") is not None
        or doc.getObject("AeroPrivateJetKit") is not None
        or doc.getObject("AeroInstituteKit") is not None
    ):
        return "printkit"
    if doc.getObject("AeroProject") is not None:
        return "project"
    if doc.getObject("AeroAssembly") is not None:
        return "assembly"
    if doc.getObject("AeroPrintManifest") is not None:
        return "printkit"
    if doc.getObject("CourseworkMechanism") is not None:
        return "mechanism"
    p = doc.getObject("Parameters")
    if p is not None and all(
        hasattr(p, name)
        for name in (
            "EngineLength",
            "FanDiameter",
            "ShellSweepDeg",
            "PhysicalParts",
            "StageLayoutJSON",
        )
    ):
        try:
            if json.loads(p.StageLayoutJSON) == REFERENCE_LAYOUT:
                return "reference"
        except (ValueError, TypeError):
            pass
    return "native"


def components(doc):
    ensure_main_thread()
    if doc is None:
        return ()
    kind = document_kind(doc)
    if kind == "reference":
        objects = doc.Parameters.PhysicalParts
    elif kind == "printkit" and doc.getObject("PrintableEngine") is not None:
        objects = [doc.PrintableEngine]
    elif kind == "mechanism":
        objects = doc.CourseworkMechanism.Group
    elif kind == "assembly":
        objects = doc.AeroAssembly.Instances
    elif kind == "project":
        objects = [
            o
            for o in doc.Objects
            if getattr(o, "StableId", None) and hasattr(o, "Shape")
        ]
    else:
        objects = [
            o for o in doc.Objects if not o.InList and _native_geometry(o) is not None
        ]
    result = []
    for obj in objects:
        parts = engine_parts(obj)
        visible = bool(obj.ViewObject.Visibility) if obj.ViewObject else True
        result.append(
            ComponentItem(
                obj.Name,
                obj.Label,
                "engine" if parts else getattr(obj, "ModelRole", "parts"),
                visible or any(p.ViewObject.Visibility for p in parts),
            )
        )
        result.extend(
            ComponentItem(
                p.Name,
                p.Label,
                getattr(p, "ModelRole", "parts"),
                visible or bool(p.ViewObject.Visibility),
                obj.Name,
            )
            for p in parts
        )
    return tuple(result)


def engine_parts(obj):
    from .engine_print_kit import PrintableEngineProxy
    from .engine_schematic import EngineProxy

    return (
        tuple(obj.PhysicalParts)
        if isinstance(getattr(obj, "Proxy", None), (EngineProxy, PrintableEngineProxy))
        else ()
    )


def engine_owner(doc, obj):
    for root in doc.Objects:
        parts = engine_parts(root)
        if parts and (obj == root or obj in parts):
            return root
    return None


def prepare_part_selection(doc, obj):
    """Use the existing native parts for picking; never duplicate geometry."""
    owner = engine_owner(doc, obj)
    if owner is not None and obj != owner and owner.ViewObject.Visibility:
        owner.ViewObject.Visibility = False
        for part in engine_parts(owner):
            part.ViewObject.Visibility = True


def set_component_visibility(doc, obj, visible):
    owner = engine_owner(doc, obj)
    if owner == obj:
        obj.ViewObject.Visibility = False
        for part in engine_parts(obj):
            part.ViewObject.Visibility = bool(visible)
    elif owner is not None:
        prepare_part_selection(doc, obj)
        obj.ViewObject.Visibility = bool(visible)
    else:
        obj.ViewObject.Visibility = bool(visible)


def isolate_components(doc, names):
    items = components(doc)
    selected = set(names)
    for item in items:
        if item.parent_name is None:
            set_component_visibility(doc, doc.getObject(item.name), False)
    for item in items:
        if item.name in selected:
            set_component_visibility(doc, doc.getObject(item.name), True)


def read_dimensions(doc):
    p = doc.Parameters
    return ReferenceDimensions(
        float(p.EngineLength.Value), float(p.FanDiameter.Value), float(p.ShellSweepDeg)
    )


def _validate_reference(doc):
    read_dimensions(doc)
    if any(any(s in ("Invalid", "Error") for s in obj.State) for obj in doc.Objects):
        raise ValueError("A model feature failed to rebuild. The edit was rolled back.")
    for obj in doc.Parameters.PhysicalParts:
        shape = obj.Shape
        if (
            shape.isNull()
            or not shape.isValid()
            or not shape.isClosed()
            or len(shape.Solids) != 1
        ):
            raise ValueError("A component is no longer a valid closed solid.")


def edit_reference(doc, expected, updated, *, discard_redo=False):
    import FreeCAD as App

    if not isinstance(updated, ReferenceDimensions):
        raise ValueError("Validated reference dimensions required")
    with native_command(), _reference_budget():
        if App.ActiveDocument is not doc or document_kind(doc) != "reference":
            raise ValueError("Active model changed. Reload its dimensions.")
        if read_dimensions(doc) != expected:
            raise ValueError("Model dimensions changed. Reload before applying.")
        if App.getActiveTransaction() is not None or doc.HasPendingTransaction:
            raise ValueError("Finish the current model operation first.")
        if doc.RedoCount and not discard_redo:
            raise ValueError(
                "Select ‘Replace redo history’ before starting a new edit."
            )
        if expected == updated:
            return
        if doc.UndoMode != 1:
            doc.UndoMode = 1
        doc.openTransaction("AeroWorkbench: Reference dimensions")
        try:
            p = doc.Parameters
            p.EngineLength = updated.length_mm
            p.FanDiameter = updated.fan_diameter_mm
            p.ShellSweepDeg = updated.shell_sweep_deg
            doc.recompute()
            _validate_reference(doc)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            doc.recompute()
            raise


def reference_history(doc, redo=False):
    import FreeCAD as App

    with native_command():
        if App.ActiveDocument is not doc or document_kind(doc) != "reference":
            raise ValueError("Select the reference model first")
        if App.getActiveTransaction() is not None or doc.HasPendingTransaction:
            raise ValueError("Finish the current model operation first")
        action, reverse = (doc.redo, doc.undo) if redo else (doc.undo, doc.redo)
        action()
        try:
            doc.recompute()
            _validate_reference(doc)
        except Exception:
            reverse()
            doc.recompute()
            raise


def save_document(doc, path):
    import FreeCAD as App
    from aeroworkbench.commands.assembly import SaveAssembly
    from aeroworkbench.commands.inspection import GetProjectState
    from aeroworkbench.commands.persistence import SaveProject

    from .service import create_dispatcher

    kind = document_kind(doc)
    if kind in ("project", "assembly"):
        service = create_dispatcher()
        if kind == "project":
            result = service.execute(GetProjectState())
            if result.status != "ok":
                raise ValueError(result.error.message)
            request = SaveProject(str(path), result.data.revision.id)
        else:
            from aeroworkbench.domain.assembly import AircraftAssembly

            model = AircraftAssembly.from_json(doc.AeroAssembly.AssemblyJSON)
            request = SaveAssembly(str(path), model.revision_id)
        result = service.execute(request)
        if result.status != "ok":
            if "Finish redo before changing" in result.error.message:
                raise ValueError("Redo the pending change before saving to a new file")
            raise ValueError(result.error.message)
    else:
        with native_command():
            if App.ActiveDocument is not doc:
                raise ValueError("The active model changed before saving")
            if kind == "reference":
                _validate_reference(doc)
            if doc.saveAs(str(path)) is False:
                raise ValueError("The document could not be saved")


def open_document(path):
    import FreeCAD as App
    from aeroworkbench.commands.assembly import OpenAssembly
    from aeroworkbench.commands.persistence import OpenProject

    from .service import create_dispatcher

    path = Path(path).expanduser().resolve()
    if path.with_suffix(".awb.json").is_file():
        result = create_dispatcher().execute(OpenProject(str(path)))
    elif path.with_suffix(".awb-assembly.json").is_file():
        result = create_dispatcher().execute(OpenAssembly(str(path)))
    else:
        with native_command():
            doc = App.openDocument(str(path))
            if doc.getObject("PrintableEngine") is not None:
                from zipfile import ZipFile

                from .engine_print_kit import initialise_print_view
                from .engine_schematic import ensure_engine_view

                with ZipFile(path) as archive:
                    has_view = "GuiDocument.xml" in archive.namelist()
                if App.GuiUp and not has_view:
                    initialise_print_view(doc)
                else:
                    ensure_engine_view(doc.PrintableEngine, preserve_visibility=True)
            if document_kind(doc) == "reference":
                doc.UndoMode = 1
            return doc
    if result.status != "ok":
        raise ValueError(result.error.message)
    return App.ActiveDocument


def _native_geometry(obj):
    shape = getattr(obj, "Shape", None)
    if shape is not None and not shape.isNull():
        return shape
    mesh = getattr(obj, "Mesh", None)
    return mesh if mesh is not None and mesh.CountFacets > 0 else None


def selection_dimensions(objects):
    if len(objects) != 1:
        return None
    geometry = _native_geometry(objects[0])
    if geometry is None:
        return None
    box = (
        geometry.optimalBoundingBox(False, False)
        if hasattr(geometry, "optimalBoundingBox")
        else geometry.BoundBox
    )
    values = (box.XLength, box.YLength, box.ZLength)
    return values if all(math.isfinite(v) for v in values) else None
