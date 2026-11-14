"""GUI-thread recovery and opt-in native geometry/resource diagnostics."""

import hashlib
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from aeroworkbench.adapters.process_metrics import admission_bytes, own_process_memory
from aeroworkbench.adapters.recovery_store import read_record
from aeroworkbench.adapters.runtime_state import get_runtime, peek_runtime
from aeroworkbench.adapters.sidecar import atomic_bytes
from aeroworkbench.commands.exporting import ExportOutcome
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.commands.persistence import PersistenceOutcome
from aeroworkbench.commands.runtime import CheckpointOutcome, DiagnosticOutcome
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.validation import UnsupportedSchema, ValidationError, new_id
from aeroworkbench.workers.resources import AdmissionRejected, MeshData, MeshKey

from .durability import (
    ProjectProxy,
    compare_snapshot,
    initialize_metadata,
    references_from_metadata,
    register_proxy_types,
    saved_objects,
)
from .editing import _MUTATIONS, _gui_document
from .host import diagnostics, ensure_main_thread
from .persistence import FreeCADPersistence
from .wing import WingProxy, build_wing, component_from_object


class FreeCADRuntime(FreeCADPersistence):
    def __init__(
        self,
        document_source=None,
        selection_source=None,
        *,
        runtime=None,
        **dependencies,
    ):
        super().__init__(document_source, selection_source, **dependencies)
        self._runtime = runtime

    def runtime(self):
        return self._runtime or get_runtime()

    def _invalidate(self, revision):
        runtime = self._runtime or peek_runtime()
        if runtime is not None:
            runtime.cache.select_revision(revision)

    def apply_edits(self, request):
        result = super().apply_edits(request)
        self._invalidate(result.revision.id)
        return result

    def _history(self, request, *, redo):
        result = super()._history(request, redo=redo)
        self._invalidate(result.revision.id)
        return result

    def create_checkpoint(self, request):
        with self._exclusive(request, check_durability=False) as (doc, project):
            runtime = self.runtime()
            runtime.log.enable()
            memory = own_process_memory()
            try:
                with runtime.admission.claim(admission_bytes(memory)):
                    objects = saved_objects(doc, project)
                    metadata = doc.getObject("AeroProject")
                    if metadata.Proxy is not None and not isinstance(
                        metadata.Proxy, ProjectProxy
                    ):
                        raise ValidationError("Unsupported project proxy for recovery")
                    refs = references_from_metadata(metadata)
                    before = (
                        doc.FileName,
                        metadata.ProjectJSON,
                        doc.UndoCount,
                        doc.RedoCount,
                    )
                    gui = _gui_document(doc)
                    modified = gui.Modified if gui else None

                    def write_native(path):
                        try:
                            doc.saveCopy(str(path))
                        finally:
                            if gui is not None:
                                gui.Modified = modified
                        after = (
                            doc.FileName,
                            metadata.ProjectJSON,
                            doc.UndoCount,
                            doc.RedoCount,
                        )
                        if before != after:
                            raise RuntimeError(
                                "Recovery copy changed its source document"
                            )

                    path, record, size = runtime.recovery.save(
                        project,
                        objects,
                        refs,
                        Path(doc.FileName).name if doc.FileName else "",
                        write_native,
                    )
                    fingerprint = hashlib.sha256(
                        (
                            metadata.ProjectJSON
                            + getattr(metadata, "ReferencesJSON", "")
                        ).encode()
                    ).hexdigest()
                    runtime.note_checkpoint(project.id, fingerprint, path)
                runtime.log.event("checkpoint", "ok")
                return CheckpointOutcome(
                    project.id, record.snapshot.project.geometry.id, str(path), size
                )
            except AdmissionRejected as exc:
                raise CommandFailure(ErrorCode.MEMORY_ADMISSION, str(exc)) from None
            except (ValueError, OSError, RuntimeError):
                runtime.log.event("checkpoint", "error")
                raise CommandFailure(
                    ErrorCode.PERSISTENCE_FAILED,
                    "Recovery snapshot failed; prior records retained",
                ) from None

    def recover_checkpoint(self, request):
        try:
            ensure_main_thread()
        except RuntimeError:
            raise CommandFailure(
                ErrorCode.WRONG_THREAD, "Recover on the host main thread"
            ) from None
        import FreeCAD as App

        register_proxy_types()
        if not _MUTATIONS.acquire(blocking=False):
            raise CommandFailure(ErrorCode.BUSY, "Another mutation is in progress")
        doc = None
        previous = App.ActiveDocument
        try:
            if App.getActiveTransaction() is not None:
                raise CommandFailure(ErrorCode.BUSY, "A host transaction is open")
            path = Path(request.path).expanduser().resolve()
            record, native = read_record(path)
            if any(
                d.FileName and Path(d.FileName).resolve() == native
                for d in App.listDocuments().values()
            ):
                raise CommandFailure(
                    ErrorCode.BUSY, "Recovery snapshot is already open"
                )
            runtime = self.runtime()
            runtime.log.enable()
            with runtime.admission.claim(admission_bytes(own_process_memory())):
                doc = App.openDocument(str(native))
                metadata = doc.getObject("AeroProject")
                if metadata is None or "ProjectJSON" not in metadata.PropertiesList:
                    raise ValidationError("Recovery native project metadata missing")
                project = Project.from_json(metadata.ProjectJSON)
                compare_snapshot(doc, project, record.snapshot)
                # Only this loaded copy changes; the stored checkpoint stays intact.
                doc.UndoMode = 0
                initialize_metadata(metadata)
                metadata.ManifestFile = ""
                metadata.Proxy.recovery_source = str(native)
                doc.FileName = ""
                doc.Label = "Recovered: " + project.name
                doc.recompute()
                self._validate(doc, project)
                doc.UndoMode = 1
                gui = _gui_document(doc)
                if gui is not None:
                    gui.Modified = True
            runtime.log.event("recover", "ok")
            return PersistenceOutcome(
                project.id,
                project.geometry.id,
                "",
                str(path),
                ("recovered_unsaved_copy_use_save_as",),
            )
        except Exception as exc:
            if doc is not None:
                App.closeDocument(doc.Name)
                if previous is not None:
                    App.setActiveDocument(previous.Name)
            if isinstance(exc, CommandFailure):
                raise
            if isinstance(exc, UnsupportedSchema):
                raise CommandFailure(ErrorCode.UNSUPPORTED_SCHEMA, str(exc)) from None
            if isinstance(exc, AdmissionRejected):
                raise CommandFailure(ErrorCode.MEMORY_ADMISSION, str(exc)) from None
            raise CommandFailure(
                ErrorCode.RECOVERY_FAILED,
                "Recovery record could not be verified; original data retained",
            ) from None
        finally:
            _MUTATIONS.release()

    def run_diagnostics(self, request):
        with self._exclusive(request) as (doc, project):
            runtime = self.runtime()
            runtime.log.enable()
            before = own_process_memory()
            try:
                with runtime.admission.claim(admission_bytes(before)) as admission:
                    obj = self._find(doc, request.object_id)
                    if not isinstance(getattr(obj, "Proxy", None), WingProxy):
                        raise CommandFailure(
                            ErrorCode.UNSUPPORTED_OBJECT_TYPE,
                            "Select one managed wing for rebuild diagnostics",
                        )
                    saved_objects(doc, project)
                    component = component_from_object(obj)
                    started = time.perf_counter()
                    candidate, _ = build_wing(component)
                    rebuild_ms = (time.perf_counter() - started) * 1000
                    brep = obj.Shape.exportBrepToString()
                    key = MeshKey(
                        project.geometry.id,
                        obj.StableId,
                        hashlib.sha256(brep.encode()).hexdigest(),
                        request.linear_deflection_mm,
                        request.angular_deflection_deg,
                    )
                    data = runtime.cache.get(key)
                    hit = data is not None
                    identifier = new_id()
                    directory = runtime.root / "diagnostics"
                    directory.mkdir(parents=True, exist_ok=True)
                    path = directory / f"mesh-{identifier}.stl"
                    mesh_started = time.perf_counter()
                    lazy_before = "MeshPart" in sys.modules
                    tessellation_ms = None
                    if data is None:
                        import MeshPart

                        tess_started = time.perf_counter()
                        mesh = MeshPart.meshFromShape(
                            Shape=candidate,
                            LinearDeflection=request.linear_deflection_mm,
                            AngularDeflection=math.radians(
                                request.angular_deflection_deg
                            ),
                            Relative=False,
                        )
                        tessellation_ms = (time.perf_counter() - tess_started) * 1000
                        mesh.write(str(path))
                        size = path.stat().st_size
                        facets, points = mesh.CountFacets, mesh.CountPoints
                        del mesh
                        if size <= runtime.policy.cache_bytes:
                            data = MeshData(path.read_bytes(), facets, points)
                            runtime.cache.put(key, data)
                    else:
                        atomic_bytes(path, data.stl)
                        size, facets, points = len(data.stl), data.facets, data.points
                    export_ms = (time.perf_counter() - mesh_started) * 1000
                    del candidate
                    after = own_process_memory()
                ui_timers = None
                import FreeCAD as App

                if App.GuiUp:
                    import FreeCADGui as Gui
                    from PySide import QtCore

                    ui_timers = len(
                        Gui.getMainWindow().findChildren(
                            QtCore.QTimer, "AeroWorkbenchRecoveryTimer"
                        )
                    )
                report = {
                    "schema_version": 1,
                    "kind": "AeroWorkbench diagnostic",
                    "diagnostic_id": identifier,
                    "created_utc": datetime.now(timezone.utc).isoformat(),
                    "host": diagnostics(),
                    "project_id": project.id,
                    "geometry_revision_id": project.geometry.id,
                    "object_id": obj.StableId,
                    "kernel_rebuild_ms": rebuild_ms,
                    "mesh_export_ms": export_ms,
                    "tessellation_ms": tessellation_ms,
                    "mesh_export_bytes": size,
                    "mesh_facets": facets,
                    "mesh_points": points,
                    "mesh_coordinates_unit": "mm",
                    "linear_deflection_mm": request.linear_deflection_mm,
                    "angular_deflection_deg": request.angular_deflection_deg,
                    "memory_before": before,
                    "memory_after": after,
                    "admission": admission,
                    "cache_hit": hit,
                    "cache_entries": runtime.cache.entries,
                    "cache_payload_bytes": runtime.cache.payload_bytes,
                    "mesh_module_loaded_before_request": lazy_before,
                    "active_heavy_jobs_after": runtime.admission.active_jobs,
                    "owned_recovery_timer_count": ui_timers,
                }
                output = runtime.save_diagnostic(identifier, report)
                runtime.log.event("diagnostics", "ok", duration_ms=rebuild_ms)
                return DiagnosticOutcome(str(output), report)
            except AdmissionRejected as exc:
                raise CommandFailure(ErrorCode.MEMORY_ADMISSION, str(exc)) from None
            except CommandFailure:
                raise
            except (ValueError, OSError, RuntimeError):
                runtime.log.event("diagnostics", "error")
                raise CommandFailure(
                    ErrorCode.HOST_ERROR, "Opt-in diagnostic failed"
                ) from None

    def export_part(self, request):
        with self._exclusive(request) as (doc, project):
            runtime = self.runtime()
            directory = runtime.root / "exports" / new_id()
            try:
                with runtime.admission.claim(admission_bytes(own_process_memory())):
                    saved_objects(doc, project)
                    obj = self._find(doc, request.object_id)
                    if not getattr(obj, "StableId", None):
                        raise CommandFailure(
                            ErrorCode.UNSUPPORTED_OBJECT_TYPE,
                            "Select a managed solid for export",
                        )
                    inspected = self._inspect(project, obj)
                    if (
                        inspected.topology != "closed_solid"
                        or not inspected.kernel_valid
                    ):
                        raise CommandFailure(
                            ErrorCode.GEOMETRY_INVALID,
                            "Export requires a valid managed closed solid",
                        )
                    directory.mkdir(parents=True, exist_ok=False)
                    path = directory / f"{request.object_id}.{request.format}"
                    candidate = obj.Shape.copy()
                    if request.format == "step":
                        candidate.exportStep(str(path))
                        import Part

                        reopened = Part.read(str(path))
                        if (
                            not reopened.isValid()
                            or not reopened.isClosed()
                            or len(reopened.Solids) != inspected.solid_count
                        ):
                            raise ValueError(
                                "Exported STEP did not reopen as a valid solid"
                            )
                        bb = reopened.optimalBoundingBox(False, False)
                        if any(
                            abs(a - b) > 1e-4
                            for a, b in zip(
                                (bb.XLength, bb.YLength, bb.ZLength),
                                inspected.dimensions,
                            )
                        ) or not math.isclose(
                            reopened.Volume,
                            inspected.volume.value,
                            rel_tol=1e-7,
                            abs_tol=1e-3,
                        ):
                            raise ValueError("Exported STEP measurements changed")
                        file_units = "declared in STEP; reimport verified in model mm"
                        del reopened
                    else:
                        import MeshPart

                        mesh = MeshPart.meshFromShape(
                            Shape=candidate,
                            LinearDeflection=1.0,
                            AngularDeflection=math.radians(30),
                            Relative=False,
                        )
                        if not mesh.CountFacets:
                            raise ValueError("Exported mesh is empty")
                        mesh.write(str(path))
                        del mesh
                        file_units = "unitless STL; coordinates represent mm"
                    del candidate
                    size = path.stat().st_size
                    if not 0 < size <= 16 * 1024 * 1024:
                        raise ValueError(
                            "Export exceeds the supported 16 MiB file size"
                        )
                    from .durability import file_sha256

                    return ExportOutcome(
                        project.id,
                        project.geometry.id,
                        obj.StableId,
                        str(path),
                        request.format,
                        "mm",
                        file_units,
                        size,
                        file_sha256(path),
                    )
            except AdmissionRejected as exc:
                raise CommandFailure(ErrorCode.MEMORY_ADMISSION, str(exc)) from None
            except CommandFailure:
                raise
            except (ValueError, OSError, RuntimeError):
                raise CommandFailure(
                    ErrorCode.PERSISTENCE_FAILED, "Digital export failed validation"
                ) from None
            finally:
                # Retain only successful artifacts; remove only this job's known file.
                import sys

                if sys.exc_info()[0] is not None and directory.exists():
                    for suffix in ("step", "stl"):
                        (directory / f"{request.object_id}.{suffix}").unlink(
                            missing_ok=True
                        )
                    try:
                        directory.rmdir()
                    except OSError:
                        pass
