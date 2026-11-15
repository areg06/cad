"""Publish a derived print set and preview while preserving its engineering source."""

import hashlib
import json
import os
import shutil
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.adapters.export_files import prepare_root
from aeroworkbench.adapters.print_artifacts import write_guides
from aeroworkbench.commands.exporting import ExportPart, ExportSettings
from aeroworkbench.commands.printing import PrintPreparationOutcome
from aeroworkbench.domain.validation import new_id

from .exporting import _mesh, export_root
from .host import diagnostics
from .print_geometry import bounds, derive_parts, valid_solid


def source_snapshot(doc):
    import FreeCAD as App

    state = {
        "project_json": doc.AeroProject.ProjectJSON,
        "objects": sorted(obj.Name for obj in doc.Objects),
        "undo": list(doc.UndoNames),
        "redo": list(doc.RedoNames),
        "filename": doc.FileName,
        "brep": {
            obj.Name: hashlib.sha256(
                obj.Shape.exportBrepToString().encode()
            ).hexdigest()
            for obj in doc.Objects
            if hasattr(obj, "Shape")
        },
    }
    if App.GuiUp:
        import FreeCADGui as Gui

        state["modified"] = Gui.getDocument(doc.Name).Modified
    return state


def _write_preview(path, manifest, parts, source_doc):
    import FreeCAD as App

    preview = App.newDocument("AeroPrintPreview", hidden=True)
    try:
        preview.Label = "Derived print preview — " + source_doc.Label
        record = preview.addObject("App::FeaturePython", "AeroPrintManifest")
        record.addProperty("App::PropertyString", "ManifestJSON", "AeroWorkbench")
        record.ManifestJSON = json.dumps(manifest, allow_nan=False)
        record.setEditorMode("ManifestJSON", 1)
        for index, data in enumerate(parts):
            obj = preview.addObject("Part::Feature", f"PrintPart{index + 1:02d}")
            obj.Label = data["label"]
            obj.Shape = data["assembly_shape"].copy(True, False)
            for key, value in (
                ("StableId", data["id"]),
                ("ParentRevisionId", manifest["parent_revision_id"]),
                ("ParentObjectId", manifest["source_object_id"]),
            ):
                obj.addProperty("App::PropertyString", key, "AeroWorkbench")
                setattr(obj, key, value)
                obj.setEditorMode(key, 1)
            if App.GuiUp and obj.ViewObject is not None:
                obj.ViewObject.ShapeColor = (
                    (0.3, 0.55, 0.85) if index % 2 == 0 else (0.9, 0.6, 0.2)
                )
        preview.recompute()
        preview.saveCopy(str(path))
    finally:
        App.closeDocument(preview.Name)
        App.setActiveDocument(source_doc.Name)
    # Verify the actual native file in a different document instance.
    reopened = App.openDocument(str(path), hidden=True)
    try:
        stored = json.loads(reopened.AeroPrintManifest.ManifestJSON)
        if stored != json.loads(json.dumps(manifest)):
            raise ValueError("Reopened print preview provenance changed")
        shapes = [obj for obj in reopened.Objects if hasattr(obj, "StableId")]
        if len(shapes) != len(parts):
            raise ValueError("Native print preview inventory did not reopen")
        by_id = {obj.StableId: obj for obj in shapes}
        for part in parts:
            obj = by_id[part["id"]]
            if (
                obj.ParentRevisionId != manifest["parent_revision_id"]
                or obj.ParentObjectId != manifest["source_object_id"]
            ):
                raise ValueError("Reopened print part lost its parent identity")
            shape = valid_solid(obj.Shape)
            if abs(shape.Volume - part["volume_mm3"]) > max(
                1e-4, part["volume_mm3"] * 1e-8
            ):
                raise ValueError("Reopened print preview volume changed")
            measured = bounds(shape)
            if any(
                abs(a - b) > 1e-4
                for a, b in zip(
                    measured["dimensions_mm"], part["assembly_bounds"]["dimensions_mm"]
                )
            ):
                raise ValueError("Reopened print preview dimensions changed")
    finally:
        App.closeDocument(reopened.Name)
        App.setActiveDocument(source_doc.Name)


def prepare_print_set(backend, doc, project, component, request):
    import FreeCAD as App

    started = time.perf_counter()
    backend._check_cancelled()
    original = source_snapshot(doc)
    source = backend._find(doc, request.object_id)
    parts, summary = derive_parts(
        source.Shape,
        component,
        request.section,
        request.profile,
        backend._check_cancelled,
    )
    base = prepare_root(export_root(doc, project.id, backend.runtime().root))
    root = prepare_root(base / "print-sets")
    identifier = new_id()
    stage = Path(tempfile.mkdtemp(prefix=".awb-print-", dir=root))
    final = root / identifier
    published = False
    try:
        records = []
        for part in parts:
            backend._check_cancelled()
            filename = part["label"] + ".3mf"
            export = ExportPart(
                part["id"],
                project.geometry.id,
                "3mf",
                "mm",
                ExportSettings(linear_deflection_mm=0.05, angular_deflection_deg=8),
                filename,
            )
            path = stage / filename
            verification = _mesh(part["print_shape"], path, export, label=part["label"])
            data = {
                k: v
                for k, v in part.items()
                if k not in ("assembly_shape", "print_shape")
            }
            data.update(
                filename=filename,
                bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                parent_revision_id=project.geometry.id,
                mesh_verification=verification,
            )
            records.append(data)
        ready = all(
            part["build_volume_fit"]
            and part["checks"]["minimum_feature_pass"]
            and part["checks"]["wall_sampling_pass"]
            for part in parts
        )
        digital = (
            ("PASS_DEMONSTRATION" if request.profile.demonstration else "PASS_PROFILE")
            if ready
            else "WARN"
        )
        manifest = {
            "schema_version": 1,
            "kind": "AeroWorkbench derived print preparation",
            "preparation_id": identifier,
            "parent_project_id": project.id,
            "parent_revision_id": project.geometry.id,
            "parent_revision_number": project.geometry.number,
            "source_object_id": source.StableId,
            "source_name": source.Label,
            "source_brep_sha256": original["brep"][source.Name],
            "model_length_unit": "mm",
            "profile": request.profile.to_dict(),
            "section": asdict(request.section),
            "geometry_summary": summary,
            "parts": records,
            "digital_status": digital,
            "physical_fit_status": "PENDING",
            "physical_measurements": None,
            "host": diagnostics(),
            "self_intersections_checked": False,
            "geometry_and_mesh_elapsed_ms": (time.perf_counter() - started) * 1000,
        }
        write_guides(stage, manifest)
        _write_preview(stage / "assembly.FCStd", manifest, parts, doc)
        (stage / "print-set.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n"
        )
        if source_snapshot(doc) != original:
            raise ValueError("Print preparation changed the engineering source")
        backend._check_cancelled()
        if final.exists():
            raise ValueError("Print-set destination already exists")
        os.rename(
            stage, final
        )  # Publish only a complete new set; never overwrite a set.
        published = True
        preview = App.openDocument(str(final / "assembly.FCStd"))
        if App.GuiUp:
            import FreeCADGui as Gui

            Gui.getDocument(preview.Name).activeView().viewAxonometric()
            Gui.getDocument(preview.Name).activeView().fitAll()
        return PrintPreparationOutcome(
            project.id,
            project.geometry.id,
            source.StableId,
            str(final),
            str(final / "assembly.FCStd"),
            tuple(records),
            digital,
            preparation_id=identifier,
            elapsed_ms=(time.perf_counter() - started) * 1000,
        )
    finally:
        if not published:
            shutil.rmtree(stage)
