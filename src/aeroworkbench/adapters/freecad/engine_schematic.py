"""Managed CFM56-5B native feature graph; GUI-thread calls only."""

import json
import math
from contextlib import contextmanager

from aeroworkbench.domain.cfm56 import (
    FAN_BLADE_COUNT,
    NOTICE,
    CFM56Recipe,
    blade_profile,
    blade_rows,
    revolved_volume,
    sections,
)
from aeroworkbench.domain.validation import ValidationError

from .host import ensure_main_thread
from .recipes import RecipeProxy, RecipeViewProvider, _protect, component_from_object

COLORS = {
    "case": (0.65, 0.71, 0.77),
    "shaft": (0.25, 0.28, 0.32),
    "fan": (0.58, 0.69, 0.79),
    "lpc": (0.28, 0.52, 0.7),
    "hpc": (0.42, 0.49, 0.58),
    "combustor": (0.8, 0.42, 0.17),
    "hpt": (0.59, 0.29, 0.21),
    "lpt": (0.73, 0.58, 0.31),
}


def _property(obj, kind, name, value, group="Reference model"):
    obj.addProperty(kind, name, group)
    setattr(obj, name, value)


def _hide(obj):
    obj.Visibility = False
    if obj.ViewObject is not None:
        obj.ViewObject.Visibility = False


def _part(doc, group, kind, name, role, label=None):
    obj = doc.addObject(kind, name)
    group.addObject(obj)
    obj.Label = label or name
    _property(obj, "App::PropertyString", "ModelRole", role)
    _property(
        obj,
        "App::PropertyString",
        "GeometryProvenance",
        "Schematic estimated geometry; see model reference record",
    )
    return obj


def _profile(doc, group, name, points, expressions=None):
    import Part
    import Sketcher

    import FreeCAD as App

    sketch = doc.addObject("Sketcher::SketchObject", name)
    group.addObject(sketch)
    sketch.addGeometry(
        [
            Part.LineSegment(App.Vector(x, y, 0), App.Vector(a, b, 0))
            for (x, y), (a, b) in zip(points, (*points[1:], points[0]))
        ],
        False,
    )
    for i, (x, y) in enumerate(points):
        sketch.addConstraint(
            Sketcher.Constraint("Coincident", i, 2, (i + 1) % len(points), 1)
        )
        for axis, value in (("X", x), ("Y", y)):
            assert abs(value) > 1e-08, "Use positive local coordinate offsets"
            index = sketch.addConstraint(
                Sketcher.Constraint("Distance" + axis, i, 1, value)
            )
            alias = f"P{i}{axis}"
            sketch.renameConstraint(index, alias)
            if expressions:
                sketch.setExpression(
                    "Constraints." + alias, expressions[i][0 if axis == "X" else 1]
                )
    _hide(sketch)
    return sketch


def _style(obj, role):
    obj.Visibility = True
    if obj.ViewObject is not None:
        obj.ViewObject.Visibility = True
        if obj.TypeId == "App::Link":
            return
        obj.ViewObject.ShapeColor = COLORS[role]
        obj.ViewObject.LineColor = (0.13, 0.15, 0.19)
        obj.ViewObject.DisplayMode = "Flat Lines"
        obj.ViewObject.LineWidth = 1.0
        obj.ViewObject.Deviation = 0.4


def create_engine_object(doc, component, check_cancelled=lambda: None):
    ensure_main_thread()
    import FreeCAD as App

    p = component.recipe
    if not isinstance(p, CFM56Recipe):
        raise ValidationError("Validated CFM56-5B recipe required")
    before = {o.Name for o in doc.Objects}
    obj = doc.addObject("Part::FeaturePython", "CFM56Engine")
    for kind, name in (
        ("App::PropertyString", "StableId"),
        ("App::PropertyString", "RecipeJSON"),
        ("App::PropertyLink", "Parameters"),
        ("App::PropertyLink", "Result"),
        ("App::PropertyLinkList", "OwnedFeatures"),
        ("App::PropertyLinkList", "PhysicalParts"),
        ("App::PropertyString", "ModelNotice"),
    ):
        obj.addProperty(kind, name, "AeroWorkbench")
    obj.StableId, obj.Label = component.id, component.name
    obj.RecipeJSON = json.dumps(component.to_dict(), sort_keys=True)
    obj.ModelNotice = NOTICE
    controls = doc.addObject("App::FeaturePython", "EngineParameters")
    controls.Label = "Model dimensions - sourced and estimated"
    for kind, name, value in (
        ("App::PropertyLength", "EngineLength", p.length_mm),
        ("App::PropertyLength", "FanDiameter", p.fan_diameter_mm),
        ("App::PropertyLength", "EnvelopeWidth", 1908),
        ("App::PropertyLength", "EnvelopeHeight", 2105),
        ("App::PropertyFloat", "ShellSweepDeg", p.shell_sweep_deg),
        ("App::PropertyInteger", "FanBladeCount", FAN_BLADE_COUNT),
        ("App::PropertyString", "Notice", NOTICE),
    ):
        _property(controls, kind, name, value)
    _property(controls, "App::PropertyLength", "FanRadius", p.fan_diameter_mm / 2)
    controls.setExpression("FanRadius", "FanDiameter / 2")
    _property(controls, "App::PropertyLength", "FlangeDatumSpan", 2599.7)
    controls.setExpression("FlangeDatumSpan", "EngineLength * 0.89")
    for name in (
        "Notice",
        "FanBladeCount",
        "EnvelopeWidth",
        "EnvelopeHeight",
        "FanRadius",
    ):
        controls.setEditorMode(name, 1)
    geometry = doc.addObject("App::DocumentObjectGroup", "Geometry")
    geometry.Label = "Engine sections - reference geometry"
    construction = doc.addObject("App::DocumentObjectGroup", "Construction")
    construction.Label = "Native profiles and blade prototypes"
    physical = []
    for section in sections():
        check_cancelled()
        xy = section.coordinates(p)
        expressions = tuple(
            (
                (
                    f"{controls.Name}.EngineLength * {x:.12g}",
                    f"{controls.Name}.FanRadius * {r:.12g}",
                )
                for x, r in section.points
            )
        )
        sketch = _profile(doc, construction, section.name + "Profile", xy, expressions)
        if section.cutaway:
            sketch.Placement.Rotation = App.Rotation(App.Vector(1, 0, 0), 180)
        result = _part(
            doc, geometry, "Part::Revolution", section.name, section.role, section.label
        )
        result.Source = sketch
        result.Axis = (1, 0, 0)
        result.Base = (0, 0, 0)
        result.Solid = True
        result.Angle = p.shell_sweep_deg if section.cutaway else 360
        if section.cutaway:
            result.setExpression("Angle", f"{controls.Name}.ShellSweepDeg")
        _style(result, section.role)
        physical.append(result)
    for row in blade_rows():
        check_cancelled()
        profiles = []
        for index, t in enumerate((0, 0.5, 1)):
            chord = row.chord_mm * (0.68 + 0.32 * t)
            coords = blade_profile(
                chord,
                48 - 23 * t,
                35 * t * t if row.role == "fan" else 5 * t,
                8 if row.role == "fan" else 3,
            )
            ox = min((x for x, y in coords)) - 1
            oy = min((y for x, y in coords)) - 1
            local = tuple(((x - ox, y - oy) for x, y in coords))
            sketch = _profile(
                doc, construction, f"{row.name}BladeSection{index}", local
            )
            sketch.Placement = App.Placement(
                App.Vector(
                    row.station * p.length_mm + ox,
                    (row.inner_fraction + (row.outer_fraction - row.inner_fraction) * t)
                    * p.fan_diameter_mm
                    / 2,
                    oy,
                ),
                App.Rotation(App.Vector(1, 0, 0), 90),
            )
            sketch.setExpression(
                "Placement.Base.x",
                f"{controls.Name}.EngineLength * {row.station} + {ox} mm",
            )
            fraction = (
                row.inner_fraction + (row.outer_fraction - row.inner_fraction) * t
            )
            sketch.setExpression(
                "Placement.Base.y", f"{controls.Name}.FanRadius * {fraction}"
            )
            profiles.append(sketch)
        proto = _part(
            doc, construction, "Part::Loft", row.name + "BladePrototype", row.role
        )
        proto.Sections = profiles
        proto.Solid = True
        proto.Ruled = True
        _hide(proto)
        for index in range(row.count):
            link = _part(
                doc,
                geometry,
                "App::Link",
                f"{row.name}Blade{index + 1:02d}",
                row.role,
                f"{row.name} blade {index + 1:02d}"
                + ("" if row.actual_blade_count else " - schematic repeat"),
            )
            link.LinkedObject = proto
            link.LinkTransform = False
            link.Placement = App.Placement(
                App.Vector(), App.Rotation(App.Vector(1, 0, 0), 360 * index / row.count)
            )
            _style(link, row.role)
            physical.append(link)
    for name, role, x0, height, r0, r1 in (
        ("Spinner", "fan", 0, 0.15, 0.004, 0.285),
        ("ExhaustCone", "lpt", 0.81, 0.19, 0.225, 0.007),
    ):
        cone = _part(doc, geometry, "Part::Cone", name, role)
        cone.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), App.Vector(1, 0, 0))
        cone.setExpression("Placement.Base.x", f"{controls.Name}.EngineLength * {x0}")
        cone.setExpression("Height", f"{controls.Name}.EngineLength * {height}")
        cone.setExpression("Radius1", f"{controls.Name}.FanRadius * {r0}")
        cone.setExpression("Radius2", f"{controls.Name}.FanRadius * {r1}")
        _style(cone, role)
        physical.append(cone)
    envelope = doc.addObject("Part::Box", "PublishedEnvelope")
    construction.addObject(envelope)
    envelope.Label = "TRANSVERSE REFERENCE ENVELOPE; axial extent is estimated"
    envelope.setExpression("Length", f"{controls.Name}.EngineLength")
    envelope.setExpression("Width", f"{controls.Name}.EnvelopeWidth")
    envelope.setExpression("Height", f"{controls.Name}.EnvelopeHeight")
    envelope.setExpression("Placement.Base.y", f"-{controls.Name}.EnvelopeWidth/2")
    envelope.setExpression("Placement.Base.z", f"-{controls.Name}.EnvelopeHeight/2")
    _hide(envelope)
    _property(
        controls,
        "App::PropertyString",
        "StageLayoutJSON",
        json.dumps({"fan": 1, "LPC": 4, "HPC": 9, "HPT": 1, "LPT": 4}),
    )

    result = doc.addObject("Part::Compound", "EngineCompound")
    result.Links = physical
    obj.Parameters, obj.Result = controls, result
    obj.PhysicalParts = physical
    obj.OwnedFeatures = [
        o for o in doc.Objects if o.Name not in before and o.Name != obj.Name
    ]
    obj.Proxy = EngineProxy()
    _protect(obj)
    obj.setEditorMode("PhysicalParts", 1)
    obj.setEditorMode("ModelNotice", 1)
    ensure_engine_view(obj)
    return obj


@contextmanager
def engine_budget():
    from aeroworkbench.adapters.process_metrics import (
        admission_bytes,
        own_process_memory,
    )
    from aeroworkbench.adapters.runtime_state import get_runtime
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag
    from aeroworkbench.commands.inspection import CommandFailure, ErrorCode

    if memory_pressure_flag() != 1:
        raise CommandFailure(
            ErrorCode.MEMORY_ADMISSION,
            "Free memory before building the engine schematic",
        )
    sample = own_process_memory()
    if sample["rss_bytes"] >= 1024**3:
        raise CommandFailure(
            ErrorCode.MEMORY_ADMISSION,
            "Engine schematic exceeds the native memory budget",
        )
    with get_runtime().admission.claim(admission_bytes(sample)):
        yield


def ensure_engine_view(obj, *, preserve_visibility=False):
    import FreeCAD as App

    if App.GuiUp and obj.ViewObject is not None:
        visible = bool(obj.ViewObject.Visibility) if preserve_visibility else True
        if not isinstance(obj.ViewObject.Proxy, EngineViewProvider):
            obj.ViewObject.Proxy = EngineViewProvider()
        obj.ViewObject.Proxy.obj = obj
        obj.ViewObject.ShapeColor = (0.65, 0.71, 0.77)
        obj.ViewObject.LineColor = (0.16, 0.20, 0.26)
        obj.ViewObject.DisplayMode = "Flat Lines"
        obj.ViewObject.Visibility = visible
        physical = {p.Name for p in obj.PhysicalParts}
        for child in obj.OwnedFeatures:
            if child.ViewObject is not None:
                if not preserve_visibility or child.Name not in physical:
                    child.ViewObject.Visibility = False


class EngineViewProvider(RecipeViewProvider):
    def attach(self, view):
        self.obj = view.Object

    def claimChildren(self):
        obj = getattr(self, "obj", None)
        return list(obj.PhysicalParts) if obj is not None else []


class EngineProxy(RecipeProxy):
    def execute(self, obj):
        ensure_main_thread()
        if obj.Result is None or obj.Result.Shape.isNull():
            raise ValidationError("Engine compound is missing")
        shape = obj.Result.Shape
        if (
            not shape.isValid()
            or len(shape.Solids) != 183
            or any(not s.isClosed() for s in shape.Solids)
        ):
            raise ValidationError("Engine must contain183valid closed component solids")
        obj.Shape = shape

    def onDocumentRestored(self, obj):
        _protect(obj)
        ensure_engine_view(obj, preserve_visibility=True)


def update_engine_object(obj, component):
    if not isinstance(obj.Proxy, EngineProxy) or component.id != obj.StableId:
        raise ValidationError("Select the managed CFM56-5B schematic")
    obj.Label = component.name
    obj.RecipeJSON = json.dumps(component.to_dict(), sort_keys=True)
    obj.Parameters.EngineLength = component.recipe.length_mm
    obj.Parameters.FanDiameter = component.recipe.fan_diameter_mm
    obj.Parameters.ShellSweepDeg = component.recipe.shell_sweep_deg
    ensure_engine_view(obj, preserve_visibility=True)


def _same_cached_geometry(shape, result):
    if shape.isSame(result):
        return True
    actual, expected = shape.exportBrepToString(), result.exportBrepToString()
    if actual == expected:
        return True
    # Restored copies have independent TShapes. OCCT's Checked flag can differ
    # after validating a linked dependency, without a geometry change. Re-read
    # FreeCAD's V1 BRep through OCCT to reset that cache, retaining the complete
    # topology, placements, orientations and geometry in the comparison.
    import Part

    normalized = []
    for text in (actual, expected):
        if not text.lstrip().startswith("CASCADE Topology V1,"):
            return False
        restored = Part.Shape()
        restored.importBrepFromString(text)
        normalized.append(restored.exportBrepToString())
    return normalized[0] == normalized[1]


def validate_engine(obj, component):
    ensure_main_thread()
    import FreeCAD as App

    if (
        not isinstance(obj.Proxy, EngineProxy)
        or component_from_object(obj) != component
    ):
        raise ValidationError("Engine metadata/proxy disagrees with project")
    p = component.recipe
    controls = obj.Parameters
    owned = list(obj.OwnedFeatures)
    names = {o.Name for o in owned}
    parts = list(obj.PhysicalParts)
    if (
        len(names) != len(owned)
        or controls not in owned
        or obj.Result != owned[-1]
        or len(parts) != 183
        or len({o.Name for o in parts}) != 183
        or any(o.Name not in names for o in parts)
        or list(obj.Result.Links) != parts
    ):
        raise ValidationError("Engine native feature ownership is incomplete")
    for name, expected in (
        ("EngineLength", p.length_mm),
        ("FanDiameter", p.fan_diameter_mm),
        ("ShellSweepDeg", p.shell_sweep_deg),
    ):
        actual = getattr(controls, name)
        if not math.isclose(
            float(actual.Value if hasattr(actual, "Value") else actual),
            expected,
            rel_tol=0,
            abs_tol=1e-7,
        ):
            raise ValidationError("Engine controls disagree with recipe")
    if obj.Placement.Base.Length > 1e-9 or abs(obj.Placement.Rotation.Angle) > 1e-12:
        raise ValidationError("Engine uses its declared CAD coordinates")
    if any(any(s in ("Invalid", "Error") for s in o.State) for o in owned):
        raise ValidationError("A native engine dependency failed")
    for part in parts:
        s = part.Shape
        if (
            s.isNull()
            or not s.isValid()
            or len(s.Solids) != 1
            or not s.isClosed()
            or s.Volume <= 0
        ):
            raise ValidationError("An engine component is not a valid closed solid")
    offset = 0
    for section, part in zip(sections(), parts):
        expected = revolved_volume(
            section.coordinates(p), p.shell_sweep_deg if section.cutaway else 360
        )
        if (
            part.TypeId != "Part::Revolution"
            or part.Source.Name not in names
            or not math.isclose(part.Shape.Volume, expected, rel_tol=1e-8, abs_tol=1)
            or part.ModelRole != section.role
        ):
            raise ValidationError(
                "Engine revolution differs from its independent section"
            )
        offset += 1
    for row in blade_rows():
        links = parts[offset : offset + row.count]
        prototype = links[0].LinkedObject
        if (
            prototype.Name not in names
            or prototype.TypeId != "Part::Loft"
            or len(prototype.Sections) != 3
            or not prototype.Solid
            or not prototype.Ruled
        ):
            raise ValidationError("Engine blade prototype is incomplete")
        if any(s.Name not in names for s in prototype.Sections):
            raise ValidationError("Engine blade profiles belong to another component")
        for index, link in enumerate(links):
            theta = math.radians(360 * index / row.count)
            actual = link.Placement.multVec(App.Vector(0, 1, 0))
            expected = App.Vector(0, math.cos(theta), math.sin(theta))
            if (
                link.TypeId != "App::Link"
                or link.LinkedObject != prototype
                or link.LinkTransform
                or (actual - expected).Length > 1e-7
                or link.ModelRole != row.role
                or not math.isclose(
                    link.Shape.Volume, prototype.Shape.Volume, rel_tol=1e-9
                )
            ):
                raise ValidationError(
                    "Engine radial blade instances differ from the pattern"
                )
        offset += row.count
    if offset != 181 or any(part.TypeId != "Part::Cone" for part in parts[offset:]):
        raise ValidationError("Engine cone topology is incomplete")
    shape = obj.Shape
    if (
        shape.isNull()
        or not shape.isValid()
        or len(shape.Solids) != 183
        or not _same_cached_geometry(shape, obj.Result.Shape)
        or not math.isclose(
            shape.Volume,
            sum(part.Shape.Volume for part in parts),
            rel_tol=1e-8,
            abs_tol=1,
        )
    ):
        raise ValidationError("Managed engine compound differs from its native parts")
    return {
        "solid_count": 183,
        "fan_instances": 36,
        "stage_layout": {"fan": 1, "LPC": 4, "HPC": 9, "HPT": 1, "LPT": 4},
        "notice": NOTICE,
    }
