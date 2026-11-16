"""Native exact STEP/derived meshes with independent validation before publish."""

import hashlib
import json
import math
import re
import time
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.adapters.export_files import (
    check_target,
    prepare_root,
    publish_export,
    staging_file,
)
from aeroworkbench.commands.exporting import ExportOutcome
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.domain.export_validation import (
    MAX_BYTES,
    check_mesh,
    parse_mesh,
    step_length_unit,
)
from aeroworkbench.domain.validation import new_id

from .host import diagnostics


def export_root(doc, project_id, runtime_root):
    if doc.FileName:
        return Path(doc.FileName).resolve().parent / "exports"
    return Path(runtime_root) / "exports" / project_id


def _step(candidate, path, unit, source_doc):
    import Part

    import FreeCAD as App

    original_units = Part.exportUnits()
    try:
        Part.setStaticValue("write.step.unit", "MM" if unit == "mm" else "INCH")
        candidate.exportStep(str(path))
    finally:
        Part.setStaticValue("write.step.unit", original_units["write.step.unit"])
    if (
        not 0 < path.stat().st_size <= MAX_BYTES
        or step_length_unit(path.read_bytes()) != unit
    ):
        raise ValueError("STEP file size or declared context units did not verify")
    fresh = App.newDocument("AeroExportVerification", hidden=True, temp=True)
    try:
        imported = fresh.addObject("Part::Feature", "ReimportedSTEP")
        imported.Shape = Part.read(str(path))
        fresh.recompute()
        shape = imported.Shape
        if (
            not shape.isValid()
            or not shape.isClosed()
            or len(shape.Solids) != len(candidate.Solids)
        ):
            raise ValueError("STEP did not reopen as the expected closed solids")
        a, b = (
            candidate.optimalBoundingBox(False, False),
            shape.optimalBoundingBox(False, False),
        )
        dims = (b.XLength, b.YLength, b.ZLength)
        if any(
            abs(x - y) > 1e-4
            for x, y in zip(
                (a.XMin, a.YMin, a.ZMin, a.XMax, a.YMax, a.ZMax),
                (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax),
            )
        ):
            raise ValueError("STEP reimport dimensions differ by more than0.0001mm")
        if not math.isclose(shape.Volume, candidate.Volume, rel_tol=1e-7, abs_tol=1e-3):
            raise ValueError("STEP reimport volume differs beyond tolerance")
        header = path.read_bytes()[:8192].decode("ascii", errors="replace")
        schema = re.search(r"FILE_SCHEMA\s*\(\s*\((.*?)\)\s*\)", header, re.S)
        result = {
            "fresh_document": True,
            "dimensions_mm": dims,
            "volume_mm3": shape.Volume,
            "solid_count": len(shape.Solids),
            "dimension_tolerance_mm": 1e-4,
            "volume_relative_tolerance": 1e-7,
            "volume_absolute_tolerance_mm3": 1e-3,
            "file_schema": schema.group(1).strip() if schema else "unidentified",
            "file_unit": unit,
            "file_unit_verified": True,
            "native_units_restored": Part.exportUnits() == original_units,
        }
    finally:
        App.closeDocument(fresh.Name)
        App.setActiveDocument(source_doc.Name)
    return result


def _mesh(candidate, path, request, *, label=None):
    import MeshPart

    settings = request.settings
    if len(candidate.Shells) != len(candidate.Solids):
        raise ValueError("Separate enclosed cavity shells need containment validation")
    mesh = MeshPart.meshFromShape(
        Shape=candidate,
        LinearDeflection=settings.linear_deflection_mm,
        AngularDeflection=math.radians(settings.angular_deflection_deg),
        Relative=False,
    )
    if not 0 < mesh.CountFacets <= 100000:
        raise ValueError("Mesh exceeds the supported100000-facet limit")
    format = (
        "3MF"
        if request.format == "3mf"
        else ("AST" if settings.stl_encoding == "ascii" else "STL")
    )
    if label is None:
        mesh.write(str(path), format)
    else:
        mesh.write(str(path), format, label)
    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Export exceeds the16MiB file limit")
    raw = path.read_bytes()
    triangles = parse_mesh(raw, request.format)
    checked = check_mesh(triangles, expected_components=len(candidate.Solids))
    if not checked.passed:
        raise ValueError(
            "Mesh is not outward, consistently oriented, closed and manifold: "
            + json.dumps(asdict(checked), separators=(",", ":"))[:1000]
        )
    bbox = candidate.optimalBoundingBox(False, False)
    tolerance = max(0.001, 2 * settings.linear_deflection_mm)
    native_bounds = (
        (bbox.XMin, bbox.YMin, bbox.ZMin),
        (bbox.XMax, bbox.YMax, bbox.ZMax),
    )
    if any(
        abs(x - y) > tolerance
        for native, mesh_bound in zip(native_bounds, checked.bounds_mm)
        for x, y in zip(native, mesh_bound)
    ):
        raise ValueError("Mesh dimensions exceed the tessellation comparison tolerance")
    result = asdict(checked)
    result.update(
        passed=True,
        bounds_tolerance_mm=tolerance,
        exact_coordinate_welding=True,
        self_intersection_checked=False,
        volume_error_mm3=sum(checked.signed_volumes_mm3) - candidate.Volume,
    )
    return result


def export_verified(backend, doc, project, request):
    from .durability import saved_objects

    started = time.perf_counter()
    saved_objects(doc, project)
    obj = backend._find(doc, request.object_id)
    if getattr(obj, "StableId", None) != request.object_id:
        raise CommandFailure(
            ErrorCode.UNSUPPORTED_OBJECT_TYPE, "Select a managed solid for export"
        )
    inspected = backend._inspect(project, obj)
    if inspected.topology != "closed_solid" or not inspected.kernel_valid:
        raise ValueError("Export requires a valid managed closed solid")
    root = prepare_root(export_root(doc, project.id, backend.runtime().root))
    filename = request.filename or f"{obj.StableId}-{new_id()}.{request.format}"
    target = root / filename
    check_target(target, request.replace_sha256)
    # Copy underlying geometry and exclude triangulation; never mesh the master.
    candidate = obj.Shape.copy(True, False)
    with staging_file(root, request.format) as stage:
        backend._check_cancelled()
        verified = (
            _step(candidate, stage, request.settings.step_file_unit, doc)
            if request.format == "step"
            else _mesh(candidate, stage, request)
        )
        size = stage.stat().st_size
        if not 0 < size <= MAX_BYTES:
            raise ValueError("Export exceeds the16MiB file limit")
        digest = hashlib.sha256(stage.read_bytes()).hexdigest()
        backend._check_cancelled()
        units = (
            request.settings.step_file_unit
            if request.format == "step"
            else "millimeter"
            if request.format == "3mf"
            else "unitless; coordinates mm"
        )
        elapsed = (time.perf_counter() - started) * 1000
        metadata = {
            "schema_version": 1,
            "project_id": project.id,
            "geometry_revision_id": project.geometry.id,
            "object_id": obj.StableId,
            "filename": filename,
            "format": request.format,
            "model_length_unit": "mm",
            "file_units": units,
            "bytes": size,
            "sha256": digest,
            "settings": asdict(request.settings),
            "verification": verified,
            "host": diagnostics(),
            "validation_elapsed_ms": elapsed,
            "manufacturing_validated": False,
        }
        record = publish_export(stage, target, metadata, request.replace_sha256)
    return ExportOutcome(
        project.id,
        project.geometry.id,
        obj.StableId,
        str(target),
        request.format,
        "mm",
        units,
        size,
        digest,
        metadata_path=str(record),
        elapsed_ms=(time.perf_counter() - started) * 1000,
        verification=verified,
    )
