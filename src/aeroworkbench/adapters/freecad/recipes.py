"""Managed recipes composed from native Sketcher/Part feature dependencies."""

import json
import math
from dataclasses import asdict

from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.recipes import FuselageRecipe, PlateRecipe, RecipeComponent
from aeroworkbench.domain.validation import ValidationError

from .host import ensure_main_thread


def component_from_object(obj):
    return RecipeComponent.from_dict(decode_json(obj.RecipeJSON))


def _values(recipe):
    if isinstance(recipe, FuselageRecipe):
        result = {"RadialWall": recipe.radial_wall_mm}
        for i, station in enumerate(recipe.stations):
            result[f"Station{i}X"] = station.x_mm
            result[f"Station{i}Radius"] = station.radius_mm
        return result
    return {
        "".join(word.title() for word in name.removesuffix("_mm").split("_")): value
        for name, value in asdict(recipe).items()
    }


def _protect(obj):
    for name in ("StableId", "RecipeJSON", "Parameters", "Result", "OwnedFeatures"):
        obj.setEditorMode(name, 1)


class RecipeProxy:
    def execute(self, obj):
        ensure_main_thread()
        if obj.Result is None:
            raise ValidationError("Recipe result feature is missing")
        shape = obj.Result.Shape
        if (
            shape.isNull()
            or not shape.isValid()
            or not shape.isClosed()
            or len(shape.Solids) != 1
            or shape.Volume <= 0
        ):
            raise ValidationError("Recipe failed to produce one valid closed solid")
        obj.Shape = shape

    def onDocumentRestored(self, obj):
        _protect(obj)
        ensure_view(obj)

    def dumps(self):
        return None

    def loads(self, state):
        return None


class RecipeViewProvider:
    def attach(self, view):
        return None

    def getIcon(self):
        from .workbench import RESOURCES

        return str(RESOURCES / "create.svg")

    def dumps(self):
        return None

    def loads(self, state):
        return None


def ensure_view(obj):
    import FreeCAD as App

    if App.GuiUp and obj.ViewObject is not None:
        if not isinstance(obj.ViewObject.Proxy, RecipeViewProvider):
            obj.ViewObject.Proxy = RecipeViewProvider()
        obj.ViewObject.Visibility = True
        _hide(obj.OwnedFeatures)


def _add(doc, owned, kind, name):
    obj = doc.addObject(kind, name)
    owned.append(obj)
    return obj


def _rectangle(doc, owned, name, expressions, initial, placement=None):
    import Part
    import Sketcher

    import FreeCAD as App

    sketch = _add(doc, owned, "Sketcher::SketchObject", name)
    if placement is not None:
        sketch.Placement = placement
    x0, y0, x1, y1 = initial
    points = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    sketch.addGeometry(
        [
            Part.LineSegment(App.Vector(*a, 0), App.Vector(*b, 0))
            for a, b in zip(points, points[1:] + points[:1])
        ],
        False,
    )
    for i in range(4):
        sketch.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
        sketch.addConstraint(
            Sketcher.Constraint("Horizontal" if i % 2 == 0 else "Vertical", i)
        )
    # Explicit dimensions and an anchored lower-left point.
    if x0 == 0 and y0 == 0:
        sketch.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
    else:
        for axis, value in (("DistanceX", x0), ("DistanceY", y0)):
            if value == 0:
                sketch.addConstraint(Sketcher.Constraint("DistanceY", 0, 1, 0.0))
            else:
                index = sketch.addConstraint(Sketcher.Constraint(axis, 0, 1, value))
                sketch.renameConstraint(index, "Start" + axis[-1])
                sketch.setExpression(
                    f"Constraints.Start{axis[-1]}", expressions["start" + axis[-1]]
                )
    for edge, label, value in ((0, "Length", x1 - x0), (1, "Width", y1 - y0)):
        index = sketch.addConstraint(Sketcher.Constraint("Distance", edge, value))
        sketch.renameConstraint(index, label)
        sketch.setExpression("Constraints." + label, expressions[label])
    return sketch


def _extrude(doc, owned, name, sketch, length):
    obj = _add(doc, owned, "Part::Extrusion", name)
    obj.Base = sketch
    obj.Dir = (0, 0, 1)
    obj.Solid = True
    obj.setExpression("LengthFwd", length)
    return obj


def _plate(doc, owned, parameters, recipe):
    import Part
    import Sketcher

    import FreeCAD as App

    p = parameters.Name
    outline = _rectangle(
        doc,
        owned,
        "PlateOutline",
        {"Length": f"{p}.Length", "Width": f"{p}.Width"},
        (0, 0, recipe.length_mm, recipe.width_mm),
    )
    pad = _extrude(doc, owned, "PlateExtrusion", outline, f"{p}.Thickness")
    holes = _add(doc, owned, "Sketcher::SketchObject", "HolePattern")
    positions = (
        ("EdgeInset", "EdgeInset"),
        ("Length - {p}.EdgeInset", "EdgeInset"),
        ("Length - {p}.EdgeInset", "Width - {p}.EdgeInset"),
        ("EdgeInset", "Width - {p}.EdgeInset"),
    )
    for i, (x, y) in enumerate(positions):
        holes.addGeometry(
            Part.Circle(
                App.Vector(15 + 30 * (i % 2), 15 + 30 * (i // 2), 0),
                App.Vector(0, 0, 1),
                recipe.hole_diameter_mm / 2,
            ),
            False,
        )
        for kind, label, value, expression in (
            ("DistanceX", "X", 15 + 30 * (i % 2), x),
            ("DistanceY", "Y", 15 + 30 * (i // 2), y),
        ):
            index = holes.addConstraint(Sketcher.Constraint(kind, i, 3, value))
            name = f"Hole{i}{label}"
            holes.renameConstraint(index, name)
            holes.setExpression("Constraints." + name, f"{p}." + expression.format(p=p))
        index = holes.addConstraint(
            Sketcher.Constraint("Diameter", i, recipe.hole_diameter_mm)
        )
        holes.renameConstraint(index, f"Diameter{i}")
        holes.setExpression(f"Constraints.Diameter{i}", f"{p}.HoleDiameter")
    tools = _extrude(doc, owned, "HoleExtrusion", holes, f"{p}.Thickness")
    cut = _add(doc, owned, "Part::Cut", "PlateCut")
    cut.Base, cut.Tool = pad, tools
    doc.recompute()
    fillet = _add(doc, owned, "Part::Fillet", "CornerFillet")
    fillet.Base = cut
    _fillet_edges(fillet, recipe)
    return fillet


def _fillet_edges(fillet, recipe):
    # Resolve semantic outer vertical corners from current measured geometry.
    # Numeric edge indices are regenerated for each supported recipe edit.
    found = []
    for i, edge in enumerate(fillet.Base.Shape.Edges, 1):
        bb = edge.BoundBox
        if (
            abs(bb.ZLength - recipe.thickness_mm) < 1e-6
            and bb.XLength < 1e-6
            and bb.YLength < 1e-6
            and min(abs(bb.XMin), abs(bb.XMin - recipe.length_mm)) < 1e-6
            and min(abs(bb.YMin), abs(bb.YMin - recipe.width_mm)) < 1e-6
        ):
            found.append((i, recipe.corner_radius_mm, recipe.corner_radius_mm))
    if len(found) != 4:
        raise ValidationError("Four outer corner edges could not be resolved")
    fillet.Edges = found


def _fuselage(doc, owned, parameters, recipe):
    import Part
    import Sketcher

    import FreeCAD as App

    p = parameters.Name
    lofts = []
    for inner in (False, True):
        sections = []
        for i, station in enumerate(recipe.stations):
            sketch = _add(
                doc,
                owned,
                "Sketcher::SketchObject",
                "InnerStation" if inner else "OuterStation",
            )
            sketch.Placement = App.Placement(
                App.Vector(station.x_mm, 0, 0),
                App.Rotation(App.Vector(0, 0, 1), App.Vector(1, 0, 0)),
            )
            sketch.setExpression("Placement.Base.x", f"{p}.Station{i}X")
            radius = station.radius_mm - (recipe.radial_wall_mm if inner else 0)
            sketch.addGeometry(
                Part.Circle(App.Vector(), App.Vector(0, 0, 1), radius), False
            )
            sketch.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))
            index = sketch.addConstraint(Sketcher.Constraint("Radius", 0, radius))
            sketch.renameConstraint(index, "Radius")
            sketch.setExpression(
                "Constraints.Radius",
                f"{p}.Station{i}Radius" + (f" - {p}.RadialWall" if inner else ""),
            )
            sections.append(sketch)
        loft = _add(doc, owned, "Part::Loft", "InnerLoft" if inner else "OuterLoft")
        loft.Sections = sections
        loft.Solid = True
        loft.Ruled = True
        lofts.append(loft)
    cut = _add(doc, owned, "Part::Cut", "HollowFuselage")
    cut.Base, cut.Tool = lofts
    return cut


def _sleeve(doc, owned, parameters, recipe, *, axis="z"):
    import FreeCAD as App

    if axis not in ("x", "z"):
        raise ValidationError("Sleeve recipe supports explicit X or Z axis")
    p = parameters.Name
    sketch = _rectangle(
        doc,
        owned,
        "SleeveProfile",
        {
            "Length": f"{p}.OuterRadius - {p}.InnerRadius",
            "Width": f"{p}.Length",
            "startX": f"{p}.InnerRadius",
        },
        (recipe.inner_radius_mm, 0, recipe.outer_radius_mm, recipe.length_mm),
        App.Placement(
            App.Vector(),
            App.Rotation(
                App.Vector(1, 1, 0) if axis == "x" else App.Vector(1, 0, 0),
                180 if axis == "x" else 90,
            ),
        ),
    )
    result = _add(doc, owned, "Part::Revolution", "SleeveRevolution")
    result.Source = sketch
    result.Axis = (1, 0, 0) if axis == "x" else (0, 0, 1)
    result.Base = (0, 0, 0)
    result.Angle = 360
    result.Solid = True
    return result


def create_recipe_object(doc, component, *, check_cancelled=lambda: None):
    ensure_main_thread()
    from aeroworkbench.domain.cfm56 import CFM56Recipe

    if isinstance(component.recipe, CFM56Recipe):
        from .engine_schematic import create_engine_object

        return create_engine_object(doc, component, check_cancelled)
    obj = doc.addObject("Part::FeaturePython", "RecipePart")
    for kind, name in (
        ("App::PropertyString", "StableId"),
        ("App::PropertyString", "RecipeJSON"),
        ("App::PropertyLink", "Parameters"),
        ("App::PropertyLink", "Result"),
        ("App::PropertyLinkList", "OwnedFeatures"),
    ):
        obj.addProperty(kind, name, "AeroWorkbench")
    obj.StableId, obj.Label = component.id, component.name
    obj.RecipeJSON = json.dumps(component.to_dict(), sort_keys=True)
    owned = []
    parameters = _add(doc, owned, "App::FeaturePython", "RecipeParameters")
    for name, value in _values(component.recipe).items():
        parameters.addProperty("App::PropertyLength", name, "Recipe dimensions")
        setattr(parameters, name, value)
        parameters.setEditorMode(name, 1)
    obj.Parameters = parameters
    builder = {"plate": _plate, "fuselage": _fuselage, "sleeve": _sleeve}[
        component.recipe_type
    ]
    obj.Result = builder(doc, owned, parameters, component.recipe)
    obj.OwnedFeatures = owned
    obj.Proxy = RecipeProxy()
    _protect(obj)
    ensure_view(obj)
    _hide(owned)
    return obj


def _hide(owned):
    import FreeCAD as App

    if App.GuiUp:
        for obj in owned:
            obj.ViewObject.Visibility = False


def update_recipe_object(obj, component):
    ensure_main_thread()
    from aeroworkbench.domain.cfm56 import CFM56Recipe

    if isinstance(component.recipe, CFM56Recipe):
        from .engine_schematic import update_engine_object

        return update_engine_object(obj, component)
    if (
        not isinstance(getattr(obj, "Proxy", None), RecipeProxy)
        or obj.StableId != component.id
    ):
        raise ValidationError("Object is not the requested managed recipe")
    old = component_from_object(obj)
    if type(old.recipe) is not type(component.recipe):
        raise ValidationError("Recipe type cannot change; create a new part")
    if isinstance(old.recipe, FuselageRecipe) and len(old.recipe.stations) != len(
        component.recipe.stations
    ):
        raise ValidationError(
            "Station count is fixed for this feature graph; create a new part"
        )
    obj.Label = component.name
    obj.RecipeJSON = json.dumps(component.to_dict(), sort_keys=True)
    for name, value in _values(component.recipe).items():
        setattr(obj.Parameters, name, value)
    if isinstance(component.recipe, PlateRecipe):
        obj.Document.recompute()
        _fillet_edges(obj.Result, component.recipe)
    _hide(obj.OwnedFeatures)


def validate_recipe(obj, component):
    from aeroworkbench.domain.cfm56 import CFM56Recipe

    if isinstance(component.recipe, CFM56Recipe):
        from .engine_schematic import validate_engine

        return validate_engine(obj, component)
    if (
        not isinstance(getattr(obj, "Proxy", None), RecipeProxy)
        or component_from_object(obj) != component
    ):
        raise ValidationError("Native recipe metadata/proxy disagrees with project")
    if obj.Parameters not in obj.OwnedFeatures or obj.Result not in obj.OwnedFeatures:
        raise ValidationError("Recipe feature links are incomplete")
    for name, value in _values(component.recipe).items():
        if abs(getattr(obj.Parameters, name).Value - value) > 1e-9:
            raise ValidationError("Native recipe dimensions disagree with project")
    if obj.Placement.Base.Length > 1e-9 or abs(obj.Placement.Rotation.Angle) > 1e-12:
        raise ValidationError("Recipe uses its declared CAD coordinates")
    owned = list(obj.OwnedFeatures)
    if len({o.Name for o in owned}) != len(owned) or obj.Result != owned[-1]:
        raise ValidationError("Recipe feature inventory is inconsistent")
    if not obj.Shape.isSame(obj.Result.Shape) and not math.isclose(
        obj.Shape.common(obj.Result.Shape).Volume,
        obj.Shape.Volume,
        rel_tol=1e-8,
        abs_tol=1e-4,
    ):
        raise ValidationError("Managed shape differs from native recipe result")
    recipe = component.recipe
    if isinstance(recipe, PlateRecipe):
        if [o.TypeId for o in owned] != [
            "App::FeaturePython",
            "Sketcher::SketchObject",
            "Part::Extrusion",
            "Sketcher::SketchObject",
            "Part::Extrusion",
            "Part::Cut",
            "Part::Fillet",
        ]:
            raise ValidationError("Plate feature graph is incompatible")
        _, outline, pad, holes, tools, cut, fillet = owned
        if (
            pad.Base != outline
            or tools.Base != holes
            or cut.Base != pad
            or cut.Tool != tools
            or fillet.Base != cut
        ):
            raise ValidationError("Plate feature links are incompatible")
        expected = (
            (recipe.edge_inset_mm, recipe.edge_inset_mm),
            (recipe.length_mm - recipe.edge_inset_mm, recipe.edge_inset_mm),
            (
                recipe.length_mm - recipe.edge_inset_mm,
                recipe.width_mm - recipe.edge_inset_mm,
            ),
            (recipe.edge_inset_mm, recipe.width_mm - recipe.edge_inset_mm),
        )
        if len(holes.Geometry) != 4:
            raise ValidationError("Expected four hole circles")
        for circle, (x, y) in zip(holes.Geometry, expected):
            if (
                not hasattr(circle, "Radius")
                or abs(circle.Location.x - x) > 1e-6
                or abs(circle.Location.y - y) > 1e-6
                or abs(circle.Radius - recipe.hole_diameter_mm / 2) > 1e-6
            ):
                raise ValidationError("Native hole pattern differs from recipe")
        expected_volume = recipe.net_volume_mm3
        expected_dimensions = (recipe.length_mm, recipe.width_mm, recipe.thickness_mm)
    elif isinstance(recipe, FuselageRecipe):
        count = len(recipe.stations)
        expected_types = (
            ["App::FeaturePython"]
            + ["Sketcher::SketchObject"] * count
            + ["Part::Loft"]
            + ["Sketcher::SketchObject"] * count
            + ["Part::Loft", "Part::Cut"]
        )
        if [o.TypeId for o in owned] != expected_types:
            raise ValidationError("Fuselage feature graph is incompatible")
        outer, inner = owned[count + 1], owned[-2]
        if obj.Result.Base != outer or obj.Result.Tool != inner:
            raise ValidationError("Fuselage must cut its explicit inner solid")
        for loft, is_inner, sections in (
            (outer, False, owned[1 : count + 1]),
            (inner, True, owned[count + 2 : -2]),
        ):
            if list(loft.Sections) != sections or not loft.Solid or not loft.Ruled:
                raise ValidationError(
                    "Expected solid ruled lofts through declared stations"
                )
            for sketch, station in zip(sections, recipe.stations):
                radius = station.radius_mm - (recipe.radial_wall_mm if is_inner else 0)
                if (
                    len(sketch.Geometry) != 1
                    or not hasattr(sketch.Geometry[0], "Radius")
                    or abs(sketch.Geometry[0].Radius - radius) > 1e-6
                    or sketch.Geometry[0].Location.Length > 1e-9
                    or abs(sketch.Placement.Base.x - station.x_mm) > 1e-9
                ):
                    raise ValidationError("Native station differs from recipe")
        span = recipe.stations[-1].x_mm - recipe.stations[0].x_mm
        diameter = 2 * max(s.radius_mm for s in recipe.stations)
        expected_dimensions = (span, diameter, diameter)
        t = recipe.radial_wall_mm
        expected_volume = sum(
            math.pi * (b.x_mm - a.x_mm) * (t * (a.radius_mm + b.radius_mm) - t * t)
            for a, b in zip(recipe.stations, recipe.stations[1:])
        )
    else:
        if [o.TypeId for o in owned] != [
            "App::FeaturePython",
            "Sketcher::SketchObject",
            "Part::Revolution",
        ] or obj.Result.Source != owned[1]:
            raise ValidationError("Sleeve revolution graph is incompatible")
        expected_volume = (
            math.pi
            * (recipe.outer_radius_mm**2 - recipe.inner_radius_mm**2)
            * recipe.length_mm
        )
        expected_dimensions = (
            2 * recipe.outer_radius_mm,
            2 * recipe.outer_radius_mm,
            recipe.length_mm,
        )
    bb = obj.Shape.optimalBoundingBox(False, False)
    if any(
        abs(a - b) > 1e-5
        for a, b in zip((bb.XLength, bb.YLength, bb.ZLength), expected_dimensions)
    ) or not math.isclose(
        obj.Shape.Volume, expected_volume, rel_tol=1e-8, abs_tol=1e-4
    ):
        raise ValidationError("Native recipe dimensions or net volume disagree")


def delete_recipe(obj):
    ensure_main_thread()
    from aeroworkbench.commands.inspection import CommandFailure, ErrorCode

    owned = list(obj.OwnedFeatures)
    allowed = set(o.Name for o in owned) | {obj.Name}
    if obj.InList or any(
        dep.Name not in allowed for part in owned for dep in part.InList
    ):
        raise CommandFailure(
            ErrorCode.UNSUPPORTED_OBJECT_TYPE, "Recipe has external dependents"
        )
    doc = obj.Document
    doc.removeObject(obj.Name)
    for part in reversed(owned):
        doc.removeObject(part.Name)
