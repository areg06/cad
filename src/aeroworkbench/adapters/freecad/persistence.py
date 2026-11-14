"""Explicit native save/open and linked manifest verification."""

from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.sidecar import write_manifest
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.commands.persistence import PersistenceOutcome
from aeroworkbench.domain.manifest import Manifest
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.references import UnresolvedReference
from aeroworkbench.domain.validation import UnsupportedSchema, ValidationError

from .durability import (
    file_sha256,
    initialize_metadata,
    load_manifest,
    optional_warnings,
    references_from_metadata,
    saved_objects,
    sidecar_path,
    verify_document,
)
from .editing import _MUTATIONS, FreeCADCommands
from .host import ensure_main_thread


def native_path(value):
    try:
        path = Path(value).expanduser().resolve()
    except (ValueError, OSError):
        raise CommandFailure(
            ErrorCode.INVALID_REQUEST, "Invalid native document path"
        ) from None
    if path.suffix.lower() != ".fcstd":
        raise CommandFailure(
            ErrorCode.INVALID_REQUEST, "Choose a native .FCStd document"
        )
    return path


class FreeCADPersistence(FreeCADCommands):
    def save_project(self, request):
        with self._exclusive(request, check_durability=False) as (doc, project):
            path = native_path(request.path)
            sidecar = sidecar_path(path)
            same_file = bool(doc.FileName) and Path(doc.FileName).resolve() == path
            if path.exists() and not same_file:
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST, "Save As target already exists"
                )
            if not path.parent.is_dir():
                raise CommandFailure(
                    ErrorCode.PERSISTENCE_FAILED, "Save folder does not exist"
                )
            metadata = doc.getObject("AeroProject")
            recovery_source = getattr(metadata.Proxy, "recovery_source", None)
            if recovery_source and path.parent == Path(recovery_source).parent:
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST,
                    "Choose a Save As folder outside the recovery generation",
                )
            if sidecar.exists():
                previous = load_manifest(sidecar)
                if previous.project.id != project.id:
                    raise CommandFailure(
                        ErrorCode.MANIFEST_MISMATCH,
                        "Manifest belongs to another project; "
                        "choose a new Save As path",
                    )
                if (
                    path.exists()
                    and previous.native_sha256 != file_sha256(path)
                    and not request.repair_manifest
                ):
                    raise CommandFailure(
                        ErrorCode.MANIFEST_MISMATCH,
                        "Saved native/manifest pair disagrees; explicitly repair "
                        "or choose a new Save As path",
                    )
            elif (
                same_file
                and getattr(metadata, "ManifestFile", "")
                and not request.repair_manifest
            ):
                raise CommandFailure(
                    ErrorCode.MISSING_MANIFEST,
                    "Manifest missing; explicitly repair or choose a new Save As path",
                )
            if doc.RedoCount and (
                getattr(metadata, "ManifestFile", "") != sidecar.name
                or "ReferencesJSON" not in metadata.PropertiesList
            ):
                raise CommandFailure(
                    ErrorCode.REDO_PENDING,
                    "Finish redo before changing the native manifest link",
                )
            try:
                objects = saved_objects(doc, project)
                refs = references_from_metadata(metadata)
                warnings = optional_warnings(project, path.parent)
                candidate = Manifest(path.name, "0" * 64, project, objects, refs)
                initialize_metadata(metadata)
                metadata.Proxy.validated_path = None
                if metadata.ManifestFile != sidecar.name:
                    metadata.ManifestFile = sidecar.name
                self._recompute_checked(doc)
                self._validate(doc, project)
                result = doc.saveAs(str(path))
                if result is False or not path.is_file():
                    raise OSError("Native save did not produce a document")
                manifest = replace(candidate, native_sha256=file_sha256(path))
                write_manifest(sidecar, manifest)
                # Validate the actual pair, not only the in-memory serialization.
                verify_document(doc, project, force=True)
                metadata.Proxy.recovery_source = None
            except CommandFailure:
                raise
            except UnsupportedSchema as exc:
                raise CommandFailure(ErrorCode.UNSUPPORTED_SCHEMA, str(exc)) from None
            except UnresolvedReference as exc:
                raise CommandFailure(ErrorCode.UNRESOLVED_REFERENCE, str(exc)) from None
            except ValidationError as exc:
                raise CommandFailure(ErrorCode.INVALID_PROJECT, str(exc)) from None
            except (OSError, RuntimeError):
                raise CommandFailure(
                    ErrorCode.PERSISTENCE_FAILED,
                    "Save may be partial; verify the native/manifest pair "
                    "and last-good backup",
                ) from None
            return PersistenceOutcome(
                project.id, project.geometry.id, str(path), str(sidecar), warnings
            )

    def open_project(self, request):
        try:
            ensure_main_thread()
        except RuntimeError:
            raise CommandFailure(
                ErrorCode.WRONG_THREAD, "Open on the host main thread"
            ) from None
        import FreeCAD as App

        if not _MUTATIONS.acquire(blocking=False):
            raise CommandFailure(ErrorCode.BUSY, "Another mutation is in progress")
        doc = None
        previous = None
        try:
            if App.getActiveTransaction() is not None:
                raise CommandFailure(ErrorCode.BUSY, "A host transaction is open")
            path = native_path(request.path)
            if not path.is_file():
                raise CommandFailure(
                    ErrorCode.PERSISTENCE_FAILED, "Native document is missing"
                )
            if any(
                d.FileName and Path(d.FileName).resolve() == path
                for d in App.listDocuments().values()
            ):
                raise CommandFailure(ErrorCode.BUSY, "Native document is already open")
            manifest = load_manifest(sidecar_path(path))
            if (
                manifest.native_filename != path.name
                or file_sha256(path) != manifest.native_sha256
            ):
                raise CommandFailure(
                    ErrorCode.MANIFEST_MISMATCH,
                    "Native file and manifest disagree; "
                    "no automatic overwrite is permitted",
                )
            previous = App.ActiveDocument
            doc = App.openDocument(str(path))
            metadata = doc.getObject("AeroProject")
            if metadata is None or "ProjectJSON" not in metadata.PropertiesList:
                raise CommandFailure(
                    ErrorCode.INVALID_PROJECT, "Native project metadata is missing"
                )
            project = Project.from_json(metadata.ProjectJSON)
            if getattr(metadata, "ManifestFile", "") != sidecar_path(path).name:
                raise CommandFailure(
                    ErrorCode.MISSING_MANIFEST,
                    "Native manifest link is missing or incompatible",
                )
            warnings = verify_document(doc, project, force=True)
            doc.UndoMode = 1
            self._recompute_checked(doc)
            self._validate(doc, project)
            return PersistenceOutcome(
                project.id,
                project.geometry.id,
                str(path),
                str(sidecar_path(path)),
                warnings,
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
            if isinstance(exc, UnresolvedReference):
                raise CommandFailure(ErrorCode.UNRESOLVED_REFERENCE, str(exc)) from None
            if isinstance(exc, ValidationError):
                raise CommandFailure(ErrorCode.INVALID_PROJECT, str(exc)) from None
            raise CommandFailure(
                ErrorCode.PERSISTENCE_FAILED,
                "Could not restore and validate the native project",
            ) from None
        finally:
            _MUTATIONS.release()
