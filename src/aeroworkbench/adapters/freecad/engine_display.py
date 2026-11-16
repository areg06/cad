"""Recipe/link display composition, derived inspection and verified static export."""

import hashlib
import json
import math
from dataclasses import asdict
from functools import wraps

from aeroworkbench.adapters.export_files import (
    prepare_root,
    publish_export,
    staging_file,
)
from aeroworkbench.adapters.process_metrics import admission_bytes, own_process_memory
from aeroworkbench.commands.exporting import ExportPart
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.domain.engine_display import (
    NOTICE,
    EngineDisplayParameters,
    display_assembly,
    verify_display_pattern,
)
from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.printing import build_fit
from aeroworkbench.domain.validation import fields, new_id
from aeroworkbench.workers.resources import AdmissionRejected

from .assembly import (
    FreeCADAssembly,
    _exclusive,
    _normal_pressure,
    _property,
    _sync,
    _world_shape,
    validate_native,
)
from .exporting import _mesh, export_root
from .host import diagnostics


def _parameters(doc):
    raw = decode_json(doc.AeroAssembly.EngineDisplayJSON)
    fields(
        raw,
        ("schema_version", "engine_family", "purpose", "parameters"),
        "engine display record",
    )
    if (
        type(raw["schema_version"]) is not int
        or raw["schema_version"] != 1
        or raw["engine_family"] is not None
        or raw["purpose"] != "non_operating_display"
    ):
        raise ValueError("Only an unresolved-family non-operating display is supported")
    return EngineDisplayParameters.from_dict(raw["parameters"])


def _raw_parameters(parameters):
    return json.dumps(
        {
            "schema_version": 1,
            "engine_family": None,
            "purpose": "non_operating_display",
            "parameters": parameters.to_dict(),
        },
        sort_keys=True,
    )


def _source_fingerprint(doc):
    return {
        "assembly": doc.AeroAssembly.AssemblyJSON,
        "display": doc.AeroAssembly.EngineDisplayJSON,
        "undo": list(doc.UndoNames),
        "redo": list(doc.RedoNames),
        "definitions": {
            o.PartDefinitionId: hashlib.sha256(
                o.Shape.exportBrepToString().encode()
            ).hexdigest()
            for o in doc.AeroAssembly.Definitions
        },
        "placements": {
            o.InstanceId: str(o.Placement) for o in doc.AeroAssembly.Instances
        },
    }


def static_display_export_root(doc, assembly_id, runtime_root):
    base = prepare_root(export_root(doc, assembly_id, runtime_root))
    return prepare_root(base / "static-display")


def style_display(doc, model):
    """Explicit setup; preserve normal GUI-saved view state on open."""
    parts = {p.id: p.name for p in model.parts}
    for obj in doc.AeroAssembly.Definitions:
        if obj.ViewObject is None:
            continue
        name = parts[obj.PartDefinitionId].rsplit(" ", 1)[-1]
        obj.ViewObject.ShapeColor = {
            "casing": (0.7, 0.75, 0.8),
            "shaft": (0.45, 0.45, 0.5),
            "hub": (0.25, 0.5, 0.8),
            "vane": (0.9, 0.55, 0.15),
        }.get(name, (0.65, 0.65, 0.7))
        obj.ViewObject.Transparency = 80 if name == "casing" else 0
        obj.ViewObject.Visibility = False
        for child in getattr(obj, "RecipeFeatures", ()):
            if child is not None and child.ViewObject is not None:
                child.ViewObject.Visibility = False


def native_display_clearances(doc, model, p):
    """Seven canonical representative pairs; indexed pattern symmetry is verified."""
    verify_display_pattern(model, p)
    links = {o.InstanceId: o for o in doc.AeroAssembly.Instances}
    by_name = {
        i.name.removeprefix("STATIC DISPLAY "): links[i.id] for i in model.instances
    }
    inside = p.casing_radius_mm - p.casing_wall_mm
    tip = math.hypot(
        p.vane_inner_radius_mm + p.vane_radial_length_mm, p.vane_width_mm / 2
    )
    pairs = [
        ("casing", "shaft", inside - p.shaft_radius_mm),
        ("casing", "hub", inside - p.hub_radius_mm),
        ("casing", "vane 01", inside - tip),
        ("hub", "shaft", p.hub_bore_mm - p.shaft_radius_mm),
        ("hub", "vane 01", p.vane_inner_radius_mm - p.hub_radius_mm),
        ("shaft", "vane 01", p.vane_inner_radius_mm - p.shaft_radius_mm),
        ("vane 01", "vane 02", None),
    ]
    shapes = {name: _world_shape(link) for name, link in by_name.items()}
    rows = []
    for first, second, expected in pairs:
        a, b = shapes[first], shapes[second]
        overlap = a.common(b).Volume
        distance = a.distToShape(b)[0]
        if overlap > 1e-8 or distance <= 1e-6:
            raise ValueError("Static display parts interfere or touch")
        if expected is not None and not math.isclose(
            distance, expected, rel_tol=1e-7, abs_tol=1e-6
        ):
            raise ValueError(
                "Native display clearance differs from its independent radius formula"
            )
        rows.append(
            {
                "first": first,
                "second": second,
                "intersection_mm3": overlap,
                "distance_mm": distance,
                "analytic_distance_mm": expected,
            }
        )
    return {
        "status": "PASS",
        "scope": "Seven canonical representative pairs after exact pattern/pose "
        "verification; not arbitrary-assembly collision certification",
        "pairs": rows,
    }


def _admitted(handler):
    @wraps(handler)
    def wrapped(self, request):
        _normal_pressure()
        try:
            with self.backend.runtime().admission.claim(
                admission_bytes(own_process_memory())
            ):
                return handler(self, request)
        except AdmissionRejected as exc:
            raise CommandFailure(ErrorCode.MEMORY_ADMISSION, str(exc)) from None

    return wrapped


class FreeCADEngineDisplay:
    def __init__(self, backend):
        self.backend = backend
        self.assembly = FreeCADAssembly(backend._document)

    def _context(self, expected=None):
        doc, model = self.assembly._context(expected)
        if "EngineDisplayJSON" not in doc.AeroAssembly.PropertiesList:
            raise CommandFailure(
                ErrorCode.INVALID_PROJECT, "Choose a static engine display"
            )
        return doc, model, _parameters(doc)

    def _outcome(self, doc, model, parameters, **details):
        try:
            verify_display_pattern(model, parameters)
            status = "parameterized_pattern"
        except ValueError:
            status = "independently_edited_preserve_before_regenerating"
        return self.assembly._outcome(
            doc,
            model,
            engine_family=None,
            purpose="non_operating_display",
            notice=NOTICE,
            display_parameters=parameters.to_dict(),
            pattern_status=status,
            **details,
        )

    @_admitted
    def create(self, request):
        import FreeCAD as App

        model = display_assembly(request.parameters)
        self.assembly._create(lambda: model)
        doc = App.ActiveDocument
        try:
            _property(
                doc.AeroAssembly,
                "EngineDisplayJSON",
                _raw_parameters(request.parameters),
            )
            doc.Label = "STATIC DISPLAY PROTOTYPE — engine family unresolved"
            style_display(doc, model)
            clearances = native_display_clearances(doc, model, request.parameters)
            return self._outcome(
                doc, model, request.parameters, display_clearances=clearances
            )
        except Exception:
            App.closeDocument(doc.Name)
            raise

    def get_state(self, request):
        doc, model, parameters = self._context(request.expected_revision)
        return self._outcome(doc, model, parameters)

    @_admitted
    def update(self, request):
        with _exclusive():
            doc, previous, parameters = self._context(request.expected_revision)
            verify_display_pattern(previous, parameters)
            _normal_pressure()
            model = display_assembly(request.parameters, previous)
            doc.openTransaction("Edit non-operating engine display")
            try:
                _sync(doc, model)
                doc.AeroAssembly.EngineDisplayJSON = _raw_parameters(request.parameters)
                validate_native(doc, model)
                verify_display_pattern(model, request.parameters)
                clearances = native_display_clearances(doc, model, request.parameters)
                style_display(doc, model)
                doc.commitTransaction()
            except Exception:
                doc.abortTransaction()
                doc.recompute()
                raise
            return self._outcome(
                doc, model, request.parameters, display_clearances=clearances
            )

    @_admitted
    def inspect_exploded(self, request):
        import FreeCAD as App

        with _exclusive():
            doc, model, parameters = self._context(request.expected_revision)
            _normal_pressure()
            before = _source_fingerprint(doc)
            view = App.newDocument("StaticDisplayExplodedInspection")
            try:
                view.Label = "DERIVED STATIC DISPLAY — exploded inspection only"
                record = view.addObject("App::FeaturePython", "DisplayInspectionSource")
                for name, value in (
                    ("AssemblyId", model.id),
                    ("SourceRevisionId", model.revision_id),
                    (
                        "Purpose",
                        "Derived exploded inspection; engineering placements "
                        "and mass unchanged",
                    ),
                ):
                    _property(record, name, value)
                parts = {p.id: p.name for p in model.parts}
                for link in doc.AeroAssembly.Instances:
                    name = parts[link.PartDefinitionId]
                    group = (
                        0
                        if name.endswith("casing")
                        else 1
                        if name.endswith("shaft")
                        else 2
                    )
                    obj = view.addObject("Part::Feature", "DisplayInspectionPart")
                    obj.Label = "INSPECTION ONLY — " + link.Label
                    shape = _world_shape(link).copy(True, False)
                    shape.translate(App.Vector(group * request.separation_mm, 0, 0))
                    obj.Shape = shape
                    _property(obj, "SourceInstanceId", link.InstanceId)
                    _property(obj, "SourceRevisionId", model.revision_id)
                view.recompute()
                if App.GuiUp:
                    import FreeCADGui as Gui

                    Gui.getDocument(view.Name).activeView().viewAxonometric()
                    Gui.getDocument(view.Name).activeView().fitAll()
                if _source_fingerprint(doc) != before:
                    raise ValueError("Derived inspection changed its source")
                return self._outcome(
                    doc,
                    model,
                    parameters,
                    inspection_document=view.Name,
                    inspection_source_unchanged=True,
                )
            except Exception:
                App.closeDocument(view.Name)
                raise

    @_admitted
    def export_casing(self, request):
        import FreeCAD as App

        with _exclusive():
            doc, model, parameters = self._context(request.expected_revision)
            verify_display_pattern(model, parameters)
            _normal_pressure()
            before = _source_fingerprint(doc)
            part = next(p for p in model.parts if p.name == "STATIC DISPLAY casing")
            instance = next(i for i in model.instances if i.part_id == part.id)
            obj = next(
                o for o in doc.AeroAssembly.Definitions if o.PartDefinitionId == part.id
            )
            candidate = obj.Shape.copy(True, False)
            candidate.transformShape(
                App.Rotation(App.Vector(1, 0, 0), App.Vector(0, 0, 1)).toMatrix()
            )
            bb = candidate.optimalBoundingBox(False, False)
            candidate.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
            bb = candidate.optimalBoundingBox(False, False)
            dims = (bb.XLength, bb.YLength, bb.ZLength)
            profile = request.profile
            if not build_fit(dims, profile) or parameters.casing_wall_mm < max(
                profile.minimum_wall_mm, profile.minimum_feature_mm
            ):
                raise ValueError(
                    "Static casing does not fit the explicit print profile/wall rules"
                )
            root = static_display_export_root(
                doc, model.id, self.backend.runtime().root
            )
            target = root / ("STATIC_DISPLAY_CASING-" + new_id() + ".3mf")
            export = ExportPart(
                instance.id,
                model.revision_id,
                "3mf",
                "mm",
                request.settings,
                target.name,
            )
            with staging_file(root, "3mf") as stage:
                verified = _mesh(
                    candidate,
                    stage,
                    export,
                    label="STATIC DISPLAY ONLY — NON OPERATING CASING",
                )
                if _source_fingerprint(doc) != before:
                    raise ValueError("Static export changed its engineering source")
                metadata = {
                    "schema_version": 1,
                    "purpose": "non_operating_static_display",
                    "engine_family": None,
                    "notice": NOTICE,
                    "assembly_id": model.id,
                    "geometry_revision_id": model.revision_id,
                    "part_definition_id": part.id,
                    "source_instance_id": instance.id,
                    "source_submodel_sha256": part.submodel.geometry_sha256,
                    "source_BREP_sha256": before["definitions"][part.id],
                    "filename": target.name,
                    "format": "3mf",
                    "model_length_unit": "mm",
                    "file_units": "millimeter",
                    "bytes": stage.stat().st_size,
                    "sha256": hashlib.sha256(stage.read_bytes()).hexdigest(),
                    "settings": asdict(request.settings),
                    "verification": verified,
                    "print_profile": profile.to_dict(),
                    "print_checks": {
                        "build_fit": True,
                        "analytic_straight_radial_wall_mm": parameters.casing_wall_mm,
                        "print_pose": "casing axis +Z, minimum bounds at zero",
                        "supports_overhangs_adhesion": "not_assessed",
                        "source_unchanged": True,
                    },
                    "host": diagnostics(),
                    "manufacturing_validated": False,
                    "physical_fit_status": "PENDING",
                }
                record = publish_export(stage, target, metadata)
            return self._outcome(
                doc,
                model,
                parameters,
                static_display_export={
                    "path": str(target),
                    "metadata_path": str(record),
                    **metadata,
                },
            )
