"""Rigid prototype/link assemblies, on the host GUI thread and command lock.

Prototype BREP coordinates are numeric part-local FRD millimetres, with identity
object placement. A link applies S*R and S*t, S=diag(1,-1,-1), exactly once to
map those local numbers to CAD FLU. No existing baked wing BREP is reused.
"""

import hashlib
import json
import math
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid5
from zipfile import BadZipFile, ZipFile

from aeroworkbench.adapters.assembly_demo import illustrative_aircraft
from aeroworkbench.adapters.assembly_store import (
    native_digest,
    read_record,
    sidecar_path,
    write_record,
)
from aeroworkbench.adapters.process_metrics import own_process_memory
from aeroworkbench.adapters.simulation_process import memory_pressure_flag
from aeroworkbench.commands.assembly import AssemblyOutcome
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode, Revision
from aeroworkbench.domain.assembly import (
    AircraftAssembly,
    PrimitiveSubmodel,
    component_bounds_mm,
    mass_balance,
)
from aeroworkbench.domain.validation import ValidationError
from aeroworkbench.workers.resources import MeshData, MeshKey, TessellationCache

from .editing import _MUTATIONS
from .host import ensure_main_thread
from .inspection import _active_document

SIGNS = (1, -1, -1)


def placement_components(transform):
    r = transform.rotation_matrix()
    return tuple(SIGNS[i] * transform.translation_mm[i] for i in range(3)), tuple(
        tuple(SIGNS[i] * r[i][j] for j in range(3)) for i in range(3)
    )


def _placement(transform):
    import FreeCAD as App

    t, r = placement_components(transform)
    matrix = App.Matrix()
    for i in range(3):
        for j in range(3):
            setattr(matrix, f"A{i + 1}{j + 1}", r[i][j])
    return App.Placement(App.Vector(*t), App.Rotation(matrix))


def _pose_matches(actual, transform):
    import FreeCAD as App

    t, r = placement_components(transform)
    for point in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)):
        v = actual.multVec(App.Vector(*point))
        if any(
            abs(a - (t[i] + sum(r[i][j] * point[j] for j in range(3)))) > 1e-7
            for i, a in enumerate((v.x, v.y, v.z))
        ):
            return False
    return True


def _normal_pressure():
    if memory_pressure_flag() != 1:
        raise CommandFailure(
            ErrorCode.MEMORY_ADMISSION,
            "Native assembly work requires normal system memory pressure",
        )


@contextmanager
def _exclusive():
    ensure_main_thread()
    import FreeCAD as App

    if not _MUTATIONS.acquire(blocking=False):
        raise CommandFailure(ErrorCode.BUSY, "Another CAD mutation is active")
    try:
        if App.getActiveTransaction() is not None:
            raise CommandFailure(ErrorCode.BUSY, "A native transaction is active")
        yield
    finally:
        _MUTATIONS.release()


class PartPrototypeProxy:
    def execute(self, obj):
        ensure_main_thread()
        import Part

        import FreeCAD as App

        shape = PrimitiveSubmodel.from_dict(json.loads(obj.SubmodelJSON))
        if shape.kind == "sleeve":
            obj.Shape = obj.RecipeResult.Shape
            return
        d = shape.dimensions_mm
        obj.Shape = (
            Part.makeBox(*d)
            if shape.kind == "box"
            else Part.makeCylinder(d[1], d[0], App.Vector(0, 0, 0), App.Vector(1, 0, 0))
        )

    def onDocumentRestored(self, obj):
        for name in (
            "AssemblyOwnerId",
            "PartDefinitionId",
            "SubmodelJSON",
            "RecipeFeatures",
            "RecipeResult",
        ):
            if name in obj.PropertiesList:
                obj.setEditorMode(name, 1)
        if obj.ViewObject is not None:
            obj.ViewObject.Visibility = False
        for child in getattr(obj, "RecipeFeatures", ()):
            if child is not None and child.ViewObject is not None:
                child.ViewObject.Visibility = False

    def dumps(self):
        return None

    def loads(self, state):
        return None


class AssemblyRecordProxy:
    def __init__(self):
        self.loads(None)

    def execute(self, obj):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        self.cache = None
        self.mesh_builds = 0

    def onDocumentRestored(self, obj):
        self.loads(None)
        for name in ("AssemblyJSON", "Definitions", "Instances", "EngineDisplayJSON"):
            if name in obj.PropertiesList:
                obj.setEditorMode(name, 1)


def _has_gui_state(path):
    # read_record has already bounded and authenticated the native file. Only
    # inspect ZIP metadata; never decompress GUI or geometry content here.
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 1024:
                raise ValueError("Unsupported assembly archive inventory")
            return any(entry.filename == "GuiDocument.xml" for entry in entries)
    except (BadZipFile, OSError, ValueError) as exc:
        raise CommandFailure(
            ErrorCode.INVALID_PROJECT, "Invalid native assembly archive"
        ) from exc


def _restore_headless_views(doc):
    # This is only for native files with no GuiDocument.xml. In the pinned host,
    # Link.finishRestoring skips the base App.Visibility -> GUI visibility sync.
    # Never apply this to a GUI save: its explicit hidden views take precedence.
    restored = 0
    for obj in doc.AeroAssembly.Definitions:
        if obj.ViewObject is not None:
            if obj.ViewObject.Proxy is None:
                obj.ViewObject.Proxy = 0  # Activate default Part view provider.
            obj.ViewObject.Visibility = False
    for obj in doc.AeroAssembly.Instances:
        if obj.ViewObject is not None:
            obj.ViewObject.Visibility = bool(obj.Visibility)
            restored += 1
    if "EngineDisplayJSON" in doc.AeroAssembly.PropertiesList:
        from .engine_display import style_display

        style_display(doc, AircraftAssembly.from_json(doc.AeroAssembly.AssemblyJSON))
    return restored


def _property(obj, name, value, kind="App::PropertyString"):
    obj.addProperty(kind, name, "AeroWorkbench assembly")
    setattr(obj, name, value)
    obj.setEditorMode(name, 1)


def _metadata(doc, assembly):
    obj = doc.addObject("App::FeaturePython", "AeroAssembly")
    obj.Label = "ILLUSTRATIVE aircraft assembly record"
    _property(obj, "AssemblyJSON", assembly.to_json())
    _property(obj, "Definitions", [], "App::PropertyLinkList")
    _property(obj, "Instances", [], "App::PropertyLinkList")
    obj.Proxy = AssemblyRecordProxy()
    return obj


def _sync(doc, assembly):
    meta = doc.getObject("AeroAssembly")
    definitions = {o.PartDefinitionId: o for o in meta.Definitions}
    links = {o.InstanceId: o for o in meta.Instances}
    wanted_instances = {i.id for i in assembly.instances}
    wanted_parts = {p.id for p in assembly.parts}
    for identifier, obj in links.items():
        if identifier not in wanted_instances:
            doc.removeObject(obj.Name)
    current_parts = []
    for part in assembly.parts:
        obj = definitions.get(part.id)
        if obj is None:
            obj = doc.addObject("Part::FeaturePython", "AssemblyPrototype")
            _property(obj, "AssemblyOwnerId", assembly.id)
            _property(obj, "PartDefinitionId", part.id)
            _property(
                obj, "SubmodelJSON", json.dumps(part.submodel.to_dict(), sort_keys=True)
            )
            obj.Proxy = PartPrototypeProxy()
            definitions[part.id] = obj
            if obj.ViewObject is not None:
                obj.ViewObject.Proxy = 0  # New FeaturePython needs a view provider.
                role = next(
                    (i.role for i in assembly.instances if i.part_id == part.id),
                    "other",
                )
                obj.ViewObject.ShapeColor = {
                    "wing": (0.85, 0.75, 0.15),
                    "tail": (0.2, 0.65, 0.3),
                    "fuselage": (0.65, 0.65, 0.7),
                    "propulsion": (0.8, 0.2, 0.15),
                    "payload": (0.25, 0.45, 0.85),
                    "other": (0.6, 0.4, 0.6),
                }[role]
                if role == "fuselage":
                    obj.ViewObject.Transparency = 70
        raw = json.dumps(part.submodel.to_dict(), sort_keys=True)
        if part.submodel.kind == "sleeve":
            _sync_sleeve(doc, obj, part, assembly.id)
        elif "RecipeFeatures" in obj.PropertiesList:
            raise ValidationError(
                "Create a new definition to change sleeve recipe kind"
            )
        if obj.SubmodelJSON != raw:
            obj.SubmodelJSON = raw
        obj.Label = part.name + " [editable definition]"
        current_parts.append(obj)
    doc.recompute()
    current_links = []
    for instance in assembly.instances:
        obj = links.get(instance.id)
        if obj is None:
            obj = doc.addObject("App::Link", "AircraftInstance")
            _property(obj, "AssemblyOwnerId", assembly.id)
            _property(obj, "InstanceId", instance.id)
            _property(obj, "PartDefinitionId", instance.part_id)
            if obj.ViewObject is not None:
                obj.ViewObject.Visibility = True
        obj.PartDefinitionId = instance.part_id
        obj.LinkedObject = definitions[instance.part_id]
        obj.LinkTransform = False
        obj.Scale = 1
        obj.ScaleVector = (1, 1, 1)
        obj.Placement = _placement(instance.transform)
        obj.Label = instance.name + " [" + instance.role + "]"
        current_links.append(obj)
        for name in (
            "LinkTransform",
            "Scale",
            "ScaleVector",
            "Placement",
            "LinkPlacement",
            "LinkedObject",
        ):
            obj.setEditorMode(name, 1)
    meta.Definitions = current_parts
    meta.Instances = current_links
    meta.AssemblyJSON = assembly.to_json()
    for identifier, obj in definitions.items():
        if identifier not in wanted_parts:
            children = list(getattr(obj, "RecipeFeatures", ()))
            doc.removeObject(obj.Name)
            for child in reversed(children):
                doc.removeObject(child.Name)
    doc.recompute()
    for obj in current_parts:
        if obj.ViewObject is not None:
            obj.ViewObject.Visibility = False


def _sync_sleeve(doc, obj, part, owner):
    from aeroworkbench.domain.recipes import SleeveRecipe

    from .recipes import _sleeve, _values

    length, outer, inner = part.submodel.dimensions_mm
    recipe = SleeveRecipe(outer, inner, length)
    if "RecipeFeatures" not in obj.PropertiesList:
        owned = []
        params = doc.addObject("App::FeaturePython", "AssemblySleeveParameters")
        owned.append(params)
        for name, value in _values(recipe).items():
            params.addProperty("App::PropertyLength", name, "Display recipe dimensions")
            setattr(params, name, value)
            params.setEditorMode(name, 1)
        result = _sleeve(doc, owned, params, recipe, axis="x")
        for child in owned:
            _property(child, "AssemblyOwnerId", owner)
            _property(child, "AssemblyRecipeOwnerId", part.id)
        _property(obj, "RecipeFeatures", owned, "App::PropertyLinkList")
        _property(obj, "RecipeResult", result, "App::PropertyLink")
    else:
        params = obj.RecipeFeatures[0]
        for name, value in _values(recipe).items():
            setattr(params, name, value)
    for child in obj.RecipeFeatures:
        if child.ViewObject is not None:
            child.ViewObject.Visibility = False


def _validate_sleeve(obj, part, owner):
    from aeroworkbench.domain.recipes import SleeveRecipe

    from .recipes import _values

    owned = list(obj.RecipeFeatures)
    if [o.TypeId for o in owned] != [
        "App::FeaturePython",
        "Sketcher::SketchObject",
        "Part::Revolution",
    ]:
        raise ValidationError(
            "Sleeve must retain its existing parameter/sketch/revolution graph"
        )
    params, sketch, result = owned
    if any(state in ("Invalid", "Error") for child in owned for state in child.State):
        raise ValidationError("Sleeve dependency reports an invalid recompute state")
    if any(
        o.AssemblyOwnerId != owner or o.AssemblyRecipeOwnerId != part.id for o in owned
    ):
        raise ValidationError("Sleeve recipe dependency ownership differs")
    length, outer, inner = part.submodel.dimensions_mm
    for name, expected in _values(SleeveRecipe(outer, inner, length)).items():
        if abs(getattr(params, name).Value - expected) > 1e-9:
            raise ValidationError("Sleeve graph parameters differ from submodel")
    if (
        obj.RecipeResult != result
        or result.Source != sketch
        or tuple(result.Axis) != (1.0, 0.0, 0.0)
        or result.Base.Length > 1e-9
        or abs(result.Angle - 360) > 1e-9
        or not result.Solid
    ):
        raise ValidationError("Sleeve revolution links/axis/base/angle differ")
    if getattr(result, "AxisLink", None) and result.AxisLink[0] is not None:
        raise ValidationError("Sleeve axis must use the declared vector")
    expected_expressions = {
        ".Constraints.StartX": params.Name + ".InnerRadius",
        ".Constraints.Length": params.Name
        + ".OuterRadius - "
        + params.Name
        + ".InnerRadius",
        ".Constraints.Width": params.Name + ".Length",
    }
    if (
        len(sketch.ExpressionEngine) != 3
        or dict(sketch.ExpressionEngine) != expected_expressions
    ):
        error = ValidationError("Sleeve sketch expression bindings differ")
        error.native_observation = {
            "actual_expression_rows": list(sketch.ExpressionEngine),
            "expected_named_bindings": expected_expressions,
            "angle_python_type": type(result.Angle).__name__,
            "angle_deg": result.Angle,
        }
        raise error
    if len(sketch.Geometry) != 4 or sketch.Placement.Base.Length > 1e-9:
        raise ValidationError("Sleeve profile must be the declared rectangle")
    points = [(inner, 0), (outer, 0), (outer, length), (inner, length)]
    for edge, (a, b) in zip(sketch.Geometry, zip(points, points[1:] + points[:1])):
        if any(
            abs(x - y) > 1e-7
            for x, y in zip((*edge.StartPoint, *edge.EndPoint), (*a, 0, *b, 0))
        ):
            raise ValidationError("Sleeve profile vertices differ")
    # Proper half-turn maps local radius/length(u,v,0) to global(v,u,0).
    import FreeCAD as App

    for point, expected in (
        ((1, 0, 0), (0, 1, 0)),
        ((0, 1, 0), (1, 0, 0)),
        ((0, 0, 1), (0, 0, -1)),
    ):
        actual = sketch.Placement.Rotation.multVec(App.Vector(*point))
        if (actual - App.Vector(*expected)).Length > 1e-9:
            raise ValidationError("Sleeve profile orientation differs")
    if not math.isclose(
        obj.Shape.common(result.Shape).Volume,
        obj.Shape.Volume,
        rel_tol=1e-8,
        abs_tol=1e-6,
    ):
        raise ValidationError("Prototype differs from retained sleeve recipe result")
    return owned


def _world_shape(link):
    # Identity-placement prototypes are checked before this operation. Explicit
    # copy placement avoids relying on a forwarded Link.Shape's transform rules.
    shape = link.LinkedObject.Shape.copy()
    shape.Placement = link.Placement
    return shape


def validate_native(doc, assembly):
    ensure_main_thread()
    meta = doc.getObject("AeroAssembly")
    if meta is None or not isinstance(meta.Proxy, AssemblyRecordProxy):
        raise ValidationError("Assembly record proxy missing")
    if AircraftAssembly.from_json(meta.AssemblyJSON) != assembly:
        raise ValidationError("Native/domain assembly mismatch")
    definitions = {o.PartDefinitionId: o for o in meta.Definitions}
    links = {o.InstanceId: o for o in meta.Instances}
    expected_names = {o.Name for o in (*meta.Definitions, *meta.Instances)}
    for part in assembly.parts:
        if part.submodel.kind == "sleeve":
            try:
                owned = _validate_sleeve(definitions[part.id], part, assembly.id)
                expected_names.update(o.Name for o in owned)
            except (AttributeError, KeyError, TypeError) as exc:
                raise ValidationError("Incomplete sleeve recipe dependencies") from exc
    for obj in doc.Objects:
        if obj.Name == "AeroAssembly":
            continue
        owned = (
            "AssemblyOwnerId" in obj.PropertiesList
            and obj.AssemblyOwnerId == assembly.id
        )
        if (owned or hasattr(obj, "Shape")) and obj.Name not in expected_names:
            raise ValidationError(
                "Unregistered native geometry is excluded from the model; "
                "preserve it and add an explicit assembly definition/instance"
            )
    if (
        len(definitions) != len(meta.Definitions)
        or set(definitions) != {p.id for p in assembly.parts}
        or len(links) != len(meta.Instances)
        or set(links) != {i.id for i in assembly.instances}
    ):
        raise ValidationError("Native assembly identities or references differ")
    for part in assembly.parts:
        obj = definitions[part.id]
        if (
            obj.AssemblyOwnerId != assembly.id
            or not isinstance(obj.Proxy, PartPrototypeProxy)
            or PrimitiveSubmodel.from_dict(json.loads(obj.SubmodelJSON))
            != part.submodel
        ):
            raise ValidationError("Editable part submodel differs")
        if (
            obj.Placement.Base.Length > 1e-9
            or abs(obj.Placement.Rotation.Angle) > 1e-12
        ):
            raise ValidationError("Prototype placement must be identity")
        shape = obj.Shape
        if any(s in ("Invalid", "Error") for s in obj.State):
            raise ValidationError("Native part reports an invalid recompute state")
        if (
            shape.isNull()
            or not shape.isValid()
            or not shape.isClosed()
            or len(shape.Solids) != 1
            or shape.Volume <= 0
        ):
            raise ValidationError("Supported part must be one valid closed solid")
        if not math.isclose(
            shape.Volume * 1e-9, part.submodel.volume_m3, rel_tol=1e-8, abs_tol=1e-18
        ):
            raise ValidationError(
                "Native primitive volume differs from independent formula"
            )
        expected = part.submodel.mass_properties(1)  # Unit-mass geometry audit only.
        center = shape.CenterOfMass
        if any(
            abs(a * 0.001 - b) > 1e-9
            for a, b in zip((center.x, center.y, center.z), expected.center_m)
        ):
            raise ValidationError("Native local center differs")
        tensor = shape.MatrixOfInertia
        scale = 1e-6 / shape.Volume
        expected_scale = max(abs(v) for row in expected.inertia_cg_kg_m2 for v in row)
        if any(
            abs(
                getattr(tensor, f"A{i + 1}{j + 1}") * scale
                - expected.inertia_cg_kg_m2[i][j]
            )
            > max(1e-18, expected_scale * 1e-8)
            for i in range(3)
            for j in range(3)
        ):
            raise ValidationError(
                "Native unit-mass central tensor differs from independent formula"
            )
    parts = {p.id: p for p in assembly.parts}
    for instance in assembly.instances:
        obj = links[instance.id]
        if (
            obj.TypeId != "App::Link"
            or obj.AssemblyOwnerId != assembly.id
            or obj.PartDefinitionId != instance.part_id
            or obj.LinkedObject is None
            or obj.LinkedObject.Name != definitions[instance.part_id].Name
            or obj.LinkedObject.Document.Name != doc.Name
            or obj.LinkTransform
            or obj.Scale != 1
            or tuple(obj.ScaleVector) != (1, 1, 1)
            or not _pose_matches(obj.Placement, instance.transform)
        ):
            raise ValidationError(
                "Rigid linked instance differs from the assembly model"
            )
        low, high = component_bounds_mm(parts[instance.part_id], instance.transform)
        expected_low = (low[0], -high[1], -high[2])
        expected_high = (high[0], -low[1], -low[2])
        bounds = _world_shape(obj).BoundBox
        if any(
            abs(a - b) > 1e-5
            for a, b in zip(
                (
                    bounds.XMin,
                    bounds.YMin,
                    bounds.ZMin,
                    bounds.XMax,
                    bounds.YMax,
                    bounds.ZMax,
                ),
                (*expected_low, *expected_high),
            )
        ):
            raise ValidationError(
                "Placed native bounds differ from independent rigid transform"
            )
    return {
        "status": "PASS",
        "part_definitions": len(definitions),
        "physical_instances": len(links),
        "frame_map": "p_CAD=S*(R*p_part_numeric_FRD+t); S=diag(1,-1,-1)",
        "native_tensor_scope": "unit-mass uniform primitive geometry audit; "
        "not an assumed component mass",
    }


class FreeCADAssembly:
    def __init__(self, document_source=None):
        self._document = document_source or _active_document

    def _context(self, expected=None):
        ensure_main_thread()
        doc = self._document()
        if doc is None:
            raise CommandFailure(
                ErrorCode.MISSING_PROJECT, "No active assembly document"
            )
        if doc.Transacting or doc.HasPendingTransaction:
            raise CommandFailure(ErrorCode.BUSY, "A native transaction is active")
        meta = doc.getObject("AeroAssembly")
        if meta is None:
            raise CommandFailure(
                ErrorCode.INVALID_PROJECT, "Use an aircraft assembly document"
            )
        try:
            model = AircraftAssembly.from_json(meta.AssemblyJSON)
            validate_native(doc, model)
        except (ValueError, AttributeError) as exc:
            raise CommandFailure(ErrorCode.INVALID_PROJECT, str(exc)) from None
        if expected is not None and expected != model.revision_id:
            raise CommandFailure(
                ErrorCode.STALE_REVISION, "Assembly changed; refresh before editing"
            )
        return doc, model

    @staticmethod
    def _outcome(doc, model, **details):
        meta = doc.getObject("AeroAssembly")
        cache = meta.Proxy.cache
        return AssemblyOutcome(
            model.id,
            Revision(model.revision_id, model.revision_number),
            model.to_dict(),
            mass_balance(model),
            {
                "native_path": doc.FileName,
                "explicit_mesh_builds": meta.Proxy.mesh_builds,
                "explicit_mesh_cache_entries": cache.entries if cache else 0,
                "mesh_scope": "Prototype cache only; native viewport still "
                "triangulates visible geometry",
                **details,
            },
        )

    def get_state(self, request):
        doc, model = self._context(request.expected_revision)
        return self._outcome(doc, model)

    def _create(self, model_factory):
        import FreeCAD as App

        with _exclusive():
            _normal_pressure()
            before = own_process_memory()
            model = model_factory()
            doc = App.newDocument("IllustrativeAircraftAssembly")
            App.setActiveDocument(doc.Name)
            doc.UndoMode = 1
            try:
                _metadata(doc, model)
                _sync(doc, model)
                validation = validate_native(doc, model)
                return self._outcome(
                    doc,
                    model,
                    validation=validation,
                    memory_before=before,
                    memory_after=own_process_memory(),
                )
            except Exception:
                App.closeDocument(doc.Name)
                raise

    def create_demo(self, request):
        return self._create(illustrative_aircraft)

    def create(self, request):
        return self._create(lambda: request.assembly)

    def update(self, request):
        with _exclusive():
            doc, previous = self._context(request.expected_revision)
            model = request.assembly
            if (
                model.id != previous.id
                or model.revision_number != previous.revision_number + 1
                or model.revision_id == previous.revision_id
            ):
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST,
                    "Keep assembly identity and use one new revision",
                )
            if any(
                p.id not in {q.id for q in previous.parts}
                or p.submodel
                != next(q for q in previous.parts if q.id == p.id).submodel
                for p in model.parts
            ):
                _normal_pressure()
            doc.openTransaction("Edit aircraft assembly")
            try:
                _sync(doc, model)
                validation = validate_native(doc, model)
                doc.commitTransaction()
            except Exception:
                doc.abortTransaction()
                doc.recompute()
                raise
            return self._outcome(doc, model, validation=validation)

    def make_independent(self, request):
        from aeroworkbench.commands.assembly import UpdateAssembly

        _, model = self._context(request.expected_revision)
        return self.update(
            UpdateAssembly(
                model.make_independent(request.instance_id), model.revision_id
            )
        )

    def save(self, request):
        with _exclusive():
            doc, model = self._context(request.expected_revision)
            path = Path(request.path).expanduser().resolve()
            if path.suffix.lower() != ".fcstd" or not path.parent.is_dir():
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST,
                    "Choose an existing folder and .FCStd filename",
                )
            same = bool(doc.FileName) and Path(doc.FileName).resolve() == path
            if path.exists() and not same:
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST, "Save As target already exists"
                )
            sidecar = sidecar_path(path)
            if sidecar.exists():
                _, previous = read_record(sidecar, native=path)
                if previous.id != model.id:
                    raise CommandFailure(
                        ErrorCode.MANIFEST_MISMATCH,
                        "Record belongs to another assembly",
                    )
            elif same:
                raise CommandFailure(
                    ErrorCode.MISSING_MANIFEST,
                    "Matching assembly record missing; preserve file and use Save As",
                )
            if doc.saveAs(str(path)) is False:
                raise CommandFailure(
                    ErrorCode.PERSISTENCE_FAILED, "Native assembly save failed"
                )
            write_record(sidecar, path, model)
            read_record(sidecar, native=path)
            return self._outcome(
                doc,
                model,
                saved_native_sha256=native_digest(path),
                manifest_path=str(sidecar),
            )

    def open(self, request):
        import FreeCAD as App

        with _exclusive():
            _normal_pressure()
            path = Path(request.path).expanduser().resolve()
            if path.suffix.lower() != ".fcstd":
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST, "Choose a matched .FCStd assembly"
                )
            _, saved = read_record(sidecar_path(path), native=path)
            has_gui_state = _has_gui_state(path)
            if any(
                d.FileName and Path(d.FileName).resolve() == path
                for d in App.listDocuments().values()
            ):
                raise CommandFailure(
                    ErrorCode.INVALID_REQUEST,
                    "Assembly is already open; activate its document",
                )
            previous = App.ActiveDocument
            doc = None
            before = own_process_memory()
            try:
                doc = App.openDocument(str(path))
                App.setActiveDocument(doc.Name)
                doc.UndoMode = 1
                restored = AircraftAssembly.from_json(doc.AeroAssembly.AssemblyJSON)
                if restored != saved:
                    raise ValidationError("Native assembly and sidecar disagree")
                validation = validate_native(doc, restored)
                restored_views = 0 if has_gui_state else _restore_headless_views(doc)
                return self._outcome(
                    doc,
                    restored,
                    validation=validation,
                    memory_before=before,
                    memory_after=own_process_memory(),
                    saved_gui_state_present=has_gui_state,
                    restored_headless_link_views=restored_views,
                )
            except Exception:
                if doc is not None:
                    App.closeDocument(doc.Name)
                if previous is not None:
                    App.setActiveDocument(previous.Name)
                raise

    def clearance(self, request):
        doc, model = self._context(request.expected_revision)
        _normal_pressure()
        index = {o.InstanceId: o for o in doc.AeroAssembly.Instances}
        if request.first_id not in index or request.second_id not in index:
            raise CommandFailure(
                ErrorCode.MISSING_OBJECT, "Assembly instance is missing"
            )
        first, second = (
            _world_shape(index[i]) for i in (request.first_id, request.second_id)
        )
        started = time.perf_counter()
        before = own_process_memory()
        distance = first.distToShape(second)[0]
        overlap = first.common(second).Volume
        if (
            not math.isfinite(distance)
            or not math.isfinite(overlap)
            or distance < 0
            or overlap < 0
        ):
            raise ValidationError("Finite geometric clearance required")
        state = (
            "OVERLAP"
            if overlap > request.tolerance_mm**3
            else "TOUCH_OR_WITHIN_TOLERANCE"
            if distance <= request.tolerance_mm
            else "SEPARATED"
        )
        return self._outcome(
            doc,
            model,
            clearance={
                "classification": state,
                "minimum_distance_mm": distance,
                "common_volume_mm3": overlap,
                "classification_tolerance_mm": request.tolerance_mm,
                "instances": [request.first_id, request.second_id],
                "elapsed_s": time.perf_counter() - started,
                "memory_before": before,
                "memory_after": own_process_memory(),
                "scope": "One explicit pair of supported rigid solids; "
                "no automatic large-assembly scan. Kernel may use internal threads.",
            },
        )

    def tessellate(self, request):
        doc, model = self._context(request.expected_revision)
        _normal_pressure()
        instance = next(
            (i for i in model.instances if i.id == request.instance_id), None
        )
        if instance is None:
            raise CommandFailure(ErrorCode.MISSING_OBJECT, "Assembly instance missing")
        part = next(p for p in model.parts if p.id == instance.part_id)
        meta = doc.AeroAssembly
        prototype = next(o for o in meta.Definitions if o.PartDefinitionId == part.id)
        raw = prototype.Shape.exportBrepToString().encode()
        geometry_digest = hashlib.sha256(
            json.dumps(
                [(p.id, p.submodel.geometry_sha256) for p in model.parts]
            ).encode()
        ).hexdigest()
        geometry_revision = str(uuid5(UUID(model.id), geometry_digest))
        key = MeshKey(
            geometry_revision,
            part.id,
            hashlib.sha256(raw).hexdigest(),
            request.linear_deflection_mm,
            request.angular_deflection_deg,
        )
        if meta.Proxy.cache is None:
            meta.Proxy.cache = TessellationCache(
                max_entries=8, max_bytes=8 * 1024 * 1024
            )
        cache = meta.Proxy.cache
        data = cache.get(key)
        hit = data is not None
        before = own_process_memory()
        lazy_before = "MeshPart" in sys.modules
        started = time.perf_counter()
        if data is None:
            import MeshPart

            mesh = MeshPart.meshFromShape(
                Shape=prototype.Shape.copy(),
                LinearDeflection=request.linear_deflection_mm,
                AngularDeflection=math.radians(request.angular_deflection_deg),
                Relative=False,
            )
            with tempfile.TemporaryDirectory(prefix="awb-assembly-mesh-") as directory:
                path = Path(directory) / "prototype.stl"
                mesh.write(str(path))
                if path.stat().st_size > 8 * 1024 * 1024:
                    raise ValidationError("Prototype mesh exceeds8MiB cache bound")
                data = MeshData(path.read_bytes(), mesh.CountFacets, mesh.CountPoints)
            del mesh
            cache.put(key, data)
            meta.Proxy.mesh_builds += 1
        return self._outcome(
            doc,
            model,
            tessellation={
                "length_unit": "mm",
                "coordinate_frame": "part_local_numeric_frd",
                "prototype_id": part.id,
                "cache_hit": hit,
                "geometry_revision": geometry_revision,
                "bytes": len(data.stl),
                "facets": data.facets,
                "points": data.points,
                "elapsed_s": time.perf_counter() - started,
                "MeshPart_imported_before": lazy_before,
                "memory_before": before,
                "memory_after": own_process_memory(),
                "scope": "One requested local prototype; shared instances reuse it. "
                "Native display tessellation is separate.",
            },
        )
