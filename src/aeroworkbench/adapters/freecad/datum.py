"""Dependent semantic point geometry linked to its native wing and project."""

import math

from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.references import (
    UnresolvedReference,
    WingDatum,
    resolve_wing_datum,
)

from .host import ensure_main_thread
from .wing import WingProxy, component_from_object


class DatumProxy:
    def dumps(self):
        return None

    def loads(self, state):
        return None

    def execute(self, obj):
        ensure_main_thread()
        import Part

        import FreeCAD as App

        reference = WingDatum.from_dict(decode_json(obj.ReferenceJSON))
        if not isinstance(getattr(obj.SourceWing, "Proxy", None), WingProxy):
            raise UnresolvedReference("Referenced native wing proxy is unavailable")
        origin = resolve_wing_datum(component_from_object(obj.SourceWing), reference)
        project = Project.from_json(obj.ProjectRecord.ProjectJSON)
        obj.Shape = Part.Vertex(App.Vector(*origin))
        obj.SourceGeometryRevision = project.geometry.id


def create_datum(doc, reference):
    ensure_main_thread()
    from .durability import (
        initialize_metadata,
        references_from_metadata,
        write_references,
    )

    sources = [
        o for o in doc.Objects if getattr(o, "StableId", None) == reference.component_id
    ]
    if len(sources) != 1 or not isinstance(
        getattr(sources[0], "Proxy", None), WingProxy
    ):
        raise UnresolvedReference("Referenced managed wing is missing or ambiguous")
    resolve_wing_datum(component_from_object(sources[0]), reference)
    if any(
        reference.id in (getattr(o, "StableId", None), getattr(o, "ReferenceId", None))
        for o in doc.Objects
    ):
        raise UnresolvedReference("Reference identity already exists")
    metadata = doc.getObject("AeroProject")
    initialize_metadata(metadata)
    refs = references_from_metadata(metadata)
    obj = doc.addObject("Part::FeaturePython", "WingDatum")
    obj.Label = "Wing datum: " + reference.station
    for name in ("ReferenceId", "ReferenceJSON", "SourceGeometryRevision"):
        obj.addProperty("App::PropertyString", name, "AeroWorkbench")
        obj.setEditorMode(name, 1)
    for name in ("SourceWing", "ProjectRecord"):
        obj.addProperty("App::PropertyLink", name, "AeroWorkbench")
        obj.setEditorMode(name, 1)
    import json

    obj.ReferenceId = reference.id
    obj.ReferenceJSON = json.dumps(reference.to_dict(), sort_keys=True)
    obj.SourceWing = sources[0]
    obj.ProjectRecord = metadata
    obj.Proxy = DatumProxy()
    write_references(metadata, refs + (reference,))
    return obj


def validate_datums(doc, project):
    from .durability import references_from_metadata

    refs = references_from_metadata(doc.getObject("AeroProject"))
    objects = [o for o in doc.Objects if "ReferenceId" in o.PropertiesList]
    if len(objects) != len(refs) or len({o.ReferenceId for o in objects}) != len(
        objects
    ):
        raise UnresolvedReference("Semantic datum inventory is missing or ambiguous")
    index = {o.ReferenceId: o for o in objects}
    for reference in refs:
        obj = index.get(reference.id)
        if obj is None or not isinstance(obj.Proxy, DatumProxy):
            raise UnresolvedReference("Semantic datum Python proxy was not restored")
        if WingDatum.from_dict(decode_json(obj.ReferenceJSON)) != reference:
            raise UnresolvedReference("Stored datum definitions disagree")
        if not isinstance(getattr(obj.SourceWing, "Proxy", None), WingProxy):
            raise UnresolvedReference("Referenced wing proxy is unavailable")
        if obj.SourceWing.Document != doc:
            raise UnresolvedReference(
                "A wing datum must reference its own project document"
            )
        origin = resolve_wing_datum(component_from_object(obj.SourceWing), reference)
        if (
            obj.ProjectRecord != doc.getObject("AeroProject")
            or obj.SourceGeometryRevision != project.geometry.id
        ):
            raise UnresolvedReference("Datum geometry revision link is stale")
        if (
            obj.Shape.isNull()
            or not obj.Shape.isValid()
            or len(obj.Shape.Vertexes) != 1
        ):
            raise UnresolvedReference("Datum did not regenerate one valid point")
        point = obj.Shape.Vertexes[0].Point
        if not all(
            math.isclose(a, b, abs_tol=1e-7, rel_tol=0)
            for a, b in zip((point.x, point.y, point.z), origin)
        ):
            raise UnresolvedReference(
                "Datum geometry does not match its semantic reference"
            )
