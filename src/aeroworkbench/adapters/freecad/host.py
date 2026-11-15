"""Host operations, imported lazily and executed only on the host's main thread."""

import platform
import threading

from aeroworkbench.domain.model import Project
from aeroworkbench.domain.validation import new_id


def ensure_main_thread():
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("FreeCAD operations must execute on the host main thread")
    from PySide import QtCore

    app = QtCore.QCoreApplication.instance()
    if app is not None and QtCore.QThread.currentThread() != app.thread():
        raise RuntimeError("FreeCAD operations must execute on the Qt GUI thread")


def diagnostics():
    from PySide import QtCore

    import FreeCAD as App

    return {
        "freecad": ".".join(App.Version()[:3]),
        "python": platform.python_version(),
        "qt": QtCore.qVersion(),
        "architecture": platform.machine(),
        "gui_up": bool(App.GuiUp),
    }


def create_sample_document():
    """Create a small host fixture; this is not the later parametric wing."""
    ensure_main_thread()
    import Part

    import FreeCAD as App

    doc = App.newDocument("AeroWorkbenchSample")
    try:
        project = Project(name=doc.Label)
        metadata = doc.addObject("App::FeaturePython", "AeroProject")
        metadata.Label = "AeroWorkbench project"
        metadata.addProperty("App::PropertyString", "ProjectJSON", "AeroWorkbench")
        metadata.ProjectJSON = project.to_json()
        metadata.setEditorMode("ProjectJSON", 1)
        box = doc.addObject("Part::Feature", "SampleBlock")
        box.Label = "Sample block (40 x 20 x 5 mm)"
        box.addProperty("App::PropertyString", "StableId", "AeroWorkbench")
        box.StableId = new_id()
        box.setEditorMode("StableId", 1)
        box.Shape = Part.makeBox(40.0, 20.0, 5.0)
        doc.recompute()
        if not box.Shape.isValid() or len(box.Shape.Solids) != 1:
            raise RuntimeError("Sample block did not produce one valid solid")
        return doc
    except Exception:
        App.closeDocument(doc.Name)
        raise


def create_project_document(name="AeroWorkbenchSample"):
    """Initialize a managed document; later solid edits go through the service."""
    ensure_main_thread()
    import FreeCAD as App

    doc = App.newDocument(name)
    try:
        doc.UndoMode = 1
        metadata = doc.addObject("App::FeaturePython", "AeroProject")
        metadata.Label = "AeroWorkbench project"
        metadata.addProperty("App::PropertyString", "ProjectJSON", "AeroWorkbench")
        metadata.ProjectJSON = Project(name=doc.Label).to_json()
        metadata.setEditorMode("ProjectJSON", 1)
        doc.recompute()
        return doc
    except Exception:
        App.closeDocument(doc.Name)
        raise


def document_summary(doc):
    """Inspect metadata without recomputing or changing document state."""
    if doc is None:
        return {"project": "No document", "revision": "-", "status": "Create a sample"}
    metadata = doc.getObject("AeroProject")
    if metadata is None or not hasattr(metadata, "ProjectJSON"):
        derived = doc.getObject("AeroPrintManifest")
        if derived is not None and hasattr(derived, "ManifestJSON"):
            from aeroworkbench.domain.manifest import decode_json

            try:
                record = decode_json(derived.ManifestJSON)
                if record.get("schema_version") != 1:
                    raise ValueError("Unsupported print preview record")
                return {
                    "project": doc.Label,
                    "revision": "parent " + str(record["parent_revision_number"]),
                    "status": "Derived print preview; physical fit PENDING. "
                    "Activate the engineering project to edit.",
                }
            except (ValueError, KeyError, AttributeError):
                return {
                    "project": doc.Label,
                    "revision": "invalid",
                    "status": "Invalid or unsupported print preview provenance",
                }
        return {
            "project": doc.Label,
            "revision": "unmanaged",
            "status": "No AeroWorkbench project record",
        }
    try:
        project = Project.from_json(metadata.ProjectJSON)
        return {
            "project": project.name,
            "revision": str(project.geometry.number),
            "status": "Project ready",
        }
    except ValueError as exc:
        return {"project": doc.Label, "revision": "invalid", "status": str(exc)}


def selection_summary(objects):
    return [
        {
            "name": obj.Name,
            "label": obj.Label,
            "type": obj.TypeId,
            "id": getattr(obj, "StableId", "unassigned host object"),
        }
        for obj in objects
    ]
