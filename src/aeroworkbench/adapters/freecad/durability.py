"""Native metadata lifecycle and saved-pair verification without GUI widgets."""

import hashlib
import json
import math
from pathlib import Path

from aeroworkbench.adapters.sidecar import read_manifest
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.domain.manifest import SavedObject, decode_json, portable_path
from aeroworkbench.domain.references import UnresolvedReference, WingDatum
from aeroworkbench.domain.validation import (
    UnsupportedSchema,
    ValidationError,
    array,
    records,
)

from .host import ensure_main_thread


def register_proxy_types():
    """Load only this addon's known lightweight proxy modules before restore."""
    from .datum import DatumProxy
    from .engine_schematic import EngineProxy
    from .recipes import RecipeProxy
    from .wing import WingProxy

    return ProjectProxy, WingProxy, DatumProxy, RecipeProxy, EngineProxy


class ProjectProxy:
    def __init__(self):
        self.loads(None)

    def dumps(self):
        return None

    def execute(self, obj):
        return None

    def loads(self, state):
        self.validated_path = None
        self.warnings = ()
        self.recovery_source = None

    def onDocumentRestored(self, obj):
        self.loads(None)
        for name in ("ProjectJSON", "ManifestFile", "ReferencesJSON"):
            if name in obj.PropertiesList:
                obj.setEditorMode(name, 1)


def initialize_metadata(metadata):
    ensure_main_thread()
    if metadata.Proxy is not None and not isinstance(metadata.Proxy, ProjectProxy):
        raise CommandFailure(
            ErrorCode.INVALID_PROJECT,
            "Unsupported native project proxy; preserve it and use a compatible reader",
        )
    for name, initial in (("ManifestFile", ""), ("ReferencesJSON", "[]")):
        if name not in metadata.PropertiesList:
            metadata.addProperty("App::PropertyString", name, "AeroWorkbench")
            setattr(metadata, name, initial)
        metadata.setEditorMode(name, 1)
    if not isinstance(metadata.Proxy, ProjectProxy):
        metadata.Proxy = ProjectProxy()


def references_from_metadata(metadata):
    if "ReferencesJSON" not in metadata.PropertiesList:
        return ()
    refs = tuple(
        WingDatum.from_dict(value)
        for value in array(decode_json(metadata.ReferencesJSON), "semantic references")
    )
    records(refs, WingDatum, "semantic references")
    return refs


def write_references(metadata, references):
    records(references, WingDatum, "semantic references")
    metadata.ReferencesJSON = json.dumps(
        [r.to_dict() for r in references], sort_keys=True, allow_nan=False
    )


def sidecar_path(path):
    return Path(path).with_suffix(".awb.json")


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def saved_objects(doc, project):
    from aeroworkbench.domain.recipes import RecipeComponent

    from .inspection import FreeCADInspection
    from .recipes import validate_recipe
    from .wing import WingProxy, component_from_object

    components = {c.id: c for c in project.geometry.components}
    objects = []
    for obj in doc.Objects:
        if "StableId" not in obj.PropertiesList:
            continue
        measured = FreeCADInspection._inspect(project, obj)
        if (
            measured.findings
            or not measured.kernel_valid
            or measured.topology != "closed_solid"
            or measured.dimensions is None
            or measured.volume is None
        ):
            raise ValidationError("A saved managed solid is invalid or unrecomputed")
        if obj.StableId in components:
            component = components[obj.StableId]
            if isinstance(component, RecipeComponent):
                validate_recipe(obj, component)
            elif not isinstance(obj.Proxy, WingProxy):
                raise ValidationError("Wing Python proxy was not restored")
            elif component_from_object(obj) != component:
                raise ValidationError(
                    "Native wing parameters disagree with project metadata"
                )
            if (
                obj.Placement.Base.Length > 1e-9
                or abs(obj.Placement.Rotation.Angle) > 1e-12
            ):
                raise ValidationError("Wing placement must use its component transform")
        objects.append(
            SavedObject(
                obj.StableId,
                obj.Name,
                obj.TypeId,
                measured.dimensions,
                measured.volume.value,
            )
        )
    records(tuple(objects), SavedObject, "saved objects")
    if not set(components) <= {o.id for o in objects}:
        raise ValidationError("Project metadata references a missing component")
    from .datum import validate_datums

    validate_datums(doc, project)
    return tuple(objects)


def optional_warnings(project, directory):
    warnings = []
    for analysis in project.analyses:
        uri = analysis.result_uri
        if "://" in uri:
            warnings.append("optional_result_remote_not_checked:" + analysis.id)
            continue
        portable_path(uri)
        target = (Path(directory) / uri).resolve()
        if not target.is_relative_to(Path(directory).resolve()):
            raise ValidationError("Optional result path escapes the project folder")
        if not target.is_file():
            warnings.append("optional_result_missing:" + analysis.id)
    return tuple(warnings)


def load_manifest(path):
    try:
        return read_manifest(path)
    except FileNotFoundError:
        raise CommandFailure(
            ErrorCode.MISSING_MANIFEST, "Project manifest is missing"
        ) from None
    except UnsupportedSchema as exc:
        raise CommandFailure(ErrorCode.UNSUPPORTED_SCHEMA, str(exc)) from None
    except (ValueError, OSError, UnicodeError):
        raise CommandFailure(
            ErrorCode.INVALID_PROJECT, "Project manifest is invalid or unreadable"
        ) from None


def compare_snapshot(doc, project, manifest):
    metadata = doc.getObject("AeroProject")
    if manifest.project != project or manifest.references != references_from_metadata(
        metadata
    ):
        raise ValidationError("Native project metadata and manifest disagree")
    actual = saved_objects(doc, project)
    if len(actual) != len(manifest.objects):
        raise ValidationError("Native object inventory and manifest disagree")
    expected = {o.id: o for o in manifest.objects}
    for obj in actual:
        old = expected.get(obj.id)
        if old is None or (old.native_name, old.native_type) != (
            obj.native_name,
            obj.native_type,
        ):
            raise ValidationError("Native object identities and manifest disagree")
        if any(abs(a - b) > 1e-6 for a, b in zip(old.dimensions_mm, obj.dimensions_mm)):
            raise ValidationError("Native dimensions and manifest disagree")
        if not math.isclose(
            old.volume_mm3, obj.volume_mm3, rel_tol=1e-10, abs_tol=1e-5
        ):
            raise ValidationError("Native volume and manifest disagree")


def verify_document(doc, project, *, force=False):
    metadata = doc.getObject("AeroProject")
    link = getattr(metadata, "ManifestFile", "")
    # Old native-only files remain readable; durable Open requires a manifest.
    if not link:
        return ("native_only_project_without_manifest",)
    if not isinstance(metadata.Proxy, ProjectProxy):
        raise CommandFailure(
            ErrorCode.INVALID_PROJECT, "Project Python proxy was not restored"
        )
    path = Path(doc.FileName).resolve()
    if not force and metadata.Proxy.validated_path == str(path):
        return metadata.Proxy.warnings
    try:
        portable_path(link, filename=True)
        if link != sidecar_path(path).name:
            raise ValidationError(
                "Native manifest link does not match its document filename"
            )
        manifest = load_manifest(path.parent / link)
        if (
            manifest.native_filename != path.name
            or file_sha256(path) != manifest.native_sha256
        ):
            raise ValidationError("Native document and manifest file hash disagree")
        compare_snapshot(doc, project, manifest)
        warnings = optional_warnings(project, path.parent)
    except CommandFailure:
        raise
    except UnresolvedReference as exc:
        raise CommandFailure(ErrorCode.UNRESOLVED_REFERENCE, str(exc)) from None
    except (ValidationError, OSError) as exc:
        raise CommandFailure(ErrorCode.MANIFEST_MISMATCH, str(exc)) from None
    metadata.Proxy.validated_path = str(path)
    metadata.Proxy.warnings = warnings
    return warnings
