"""Exact STEP export for the standalone, explicitly schematic engine model."""

import hashlib
from pathlib import Path

from aeroworkbench.adapters.export_files import (
    prepare_root,
    publish_export,
    staging_file,
)
from aeroworkbench.adapters.process_metrics import admission_bytes, own_process_memory
from aeroworkbench.adapters.runtime_state import get_runtime
from aeroworkbench.adapters.simulation_process import memory_pressure_flag

from .execution import native_command
from .workspace_document import _validate_reference, document_kind, read_dimensions


def export_reference(doc, path):
    """Validate source and independently reimport before exclusive publication."""
    import Part

    import FreeCAD as App

    path = Path(path).expanduser().absolute()
    if path.suffix.lower() not in (".step", ".stp"):
        raise ValueError("Choose a .step file")
    root = prepare_root(path.parent)
    path = root / path.name
    if path.exists() or path.is_symlink():
        raise ValueError("Choose a new filename to preserve the existing export")
    with native_command():
        if App.ActiveDocument is not doc or document_kind(doc) != "reference":
            raise ValueError("Select the engine reference model before exporting")
        if memory_pressure_flag() != 1:
            raise ValueError("Free memory before exporting this model")
        with get_runtime().admission.claim(admission_bytes(own_process_memory())):
            _validate_reference(doc)
            from .exporting import _step

            candidate = Part.makeCompound(
                [o.Shape for o in doc.Parameters.PhysicalParts]
            )
            with staging_file(root, "step") as stage:
                verification = _step(candidate, stage, "mm", doc)
                payload = stage.read_bytes()
                dimensions = read_dimensions(doc)
                record = {
                    "kind": "schematic reference engine STEP; "
                    "no physical qualification",
                    "format": "STEP",
                    "unit": "mm",
                    "filename": path.name,
                    "sha256": hashlib.sha256(payload).hexdigest(),
                    "bytes": len(payload),
                    "solid_count": len(candidate.Solids),
                    "source_dimensions": {
                        "length_mm": dimensions.length_mm,
                        "fan_diameter_mm": dimensions.fan_diameter_mm,
                        "shell_sweep_deg": dimensions.shell_sweep_deg,
                    },
                    "verification": verification,
                }
                receipt = publish_export(stage, path, record)
    return path, receipt


def export_reference_dialog(window, feedback):
    from PySide import QtWidgets

    import FreeCAD as App

    doc = App.ActiveDocument
    default = (
        str(Path(doc.FileName).with_name("engine-export.step"))
        if doc.FileName
        else "engine-export.step"
    )
    path, _ = QtWidgets.QFileDialog.getSaveFileName(
        window, "Export engine as STEP", default, "STEP model (*.step)"
    )
    if not path:
        return
    if Path(path).suffix.lower() not in (".step", ".stp"):
        path += ".step"
    result, _ = export_reference(doc, path)
    feedback("Exported " + result.name + " · mm · verified solid geometry")
