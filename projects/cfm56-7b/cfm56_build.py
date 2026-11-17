"""Native, persistent features; saved FCStd needs no project Python proxy."""

import json
import math

from cfm56_layout import (
    FAN_BLADE_COUNT,
    NOTICE,
    Parameters,
    blade_profile,
    blade_rows,
    revolved_volume,
    sections,
)

COLORS = {
    "case": (0.65, 0.71, 0.77),
    "shaft": (0.25, 0.28, 0.32),
    "fan": (0.58, 0.69, 0.79),
    "lpc": (0.28, 0.52, 0.70),
    "hpc": (0.42, 0.49, 0.58),
    "combustor": (0.80, 0.42, 0.17),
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
            assert abs(value) > 1e-8, "Use positive local coordinate offsets"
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
            return  # Native links inherit appearance from their Part prototype.
        obj.ViewObject.ShapeColor = COLORS[role]
        obj.ViewObject.LineColor = (0.13, 0.15, 0.19)
        obj.ViewObject.DisplayMode = "Flat Lines"
        obj.ViewObject.LineWidth = 1.0
        obj.ViewObject.Deviation = 0.4


def build(parameters=None):
    import FreeCAD as App
    from aeroworkbench.adapters.freecad.host import ensure_main_thread

    ensure_main_thread()
    p = parameters or Parameters()
    doc = App.newDocument("CFM56_7B_Reference")
    doc.Label = "CFM56-7B - reference cutaway v0.1"
    doc.UndoMode = 1
    doc.openTransaction("Build CFM56-7B reference layout")
    try:
        controls = doc.addObject("App::FeaturePython", "Parameters")
        controls.Label = "Model dimensions - sourced and estimated"
        for kind, name, value in (
            ("App::PropertyLength", "EngineLength", p.length_mm),
            ("App::PropertyLength", "FanDiameter", p.fan_diameter_mm),
            ("App::PropertyLength", "EnvelopeWidth", 2118),
            ("App::PropertyLength", "EnvelopeHeight", 1829),
            ("App::PropertyFloat", "ShellSweepDeg", p.shell_sweep_deg),
            ("App::PropertyInteger", "FanBladeCount", FAN_BLADE_COUNT),
            ("App::PropertyString", "Notice", NOTICE),
        ):
            _property(controls, kind, name, value)
        _property(controls, "App::PropertyLength", "FanRadius", p.fan_diameter_mm / 2)
        controls.setExpression("FanRadius", "FanDiameter / 2")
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
            xy = section.coordinates(p)
            expressions = tuple(
                (
                    f"Parameters.EngineLength * {x:.12g}",
                    f"Parameters.FanRadius * {r:.12g}",
                )
                for x, r in section.points
            )
            sketch = _profile(
                doc, construction, section.name + "Profile", xy, expressions
            )
            # Missing quadrant faces camera at (-X,-Y,+Z).
            if section.cutaway:
                sketch.Placement.Rotation = App.Rotation(App.Vector(1, 0, 0), 180)
            result = _part(
                doc,
                geometry,
                "Part::Revolution",
                section.name,
                section.role,
                section.label,
            )
            result.Source = sketch
            result.Axis = (1, 0, 0)
            result.Base = (0, 0, 0)
            result.Solid = True
            result.Angle = p.shell_sweep_deg if section.cutaway else 360
            if section.cutaway:
                result.setExpression("Angle", "Parameters.ShellSweepDeg")
            _style(result, section.role)
            physical.append(result)
        for row in blade_rows():
            profiles = []
            for index, t in enumerate((0, 0.5, 1)):
                chord = row.chord_mm * (0.68 + 0.32 * t)
                coords = blade_profile(
                    chord,
                    48 - 23 * t,
                    35 * t * t if row.role == "fan" else 5 * t,
                    8 if row.role == "fan" else 3,
                )
                ox = min(x for x, y in coords) - 1
                oy = min(y for x, y in coords) - 1
                local = tuple((x - ox, y - oy) for x, y in coords)
                sketch = _profile(
                    doc, construction, f"{row.name}BladeSection{index}", local
                )
                sketch.Placement = App.Placement(
                    App.Vector(
                        row.station * p.length_mm + ox,
                        (
                            row.inner_fraction
                            + (row.outer_fraction - row.inner_fraction) * t
                        )
                        * p.fan_diameter_mm
                        / 2,
                        oy,
                    ),
                    App.Rotation(App.Vector(1, 0, 0), 90),
                )
                sketch.setExpression(
                    "Placement.Base.x",
                    f"Parameters.EngineLength * {row.station} + {ox} mm",
                )
                fraction = (
                    row.inner_fraction + (row.outer_fraction - row.inner_fraction) * t
                )
                sketch.setExpression(
                    "Placement.Base.y", f"Parameters.FanRadius * {fraction}"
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
                    App.Vector(),
                    App.Rotation(App.Vector(1, 0, 0), 360 * index / row.count),
                )
                _style(link, row.role)
                physical.append(link)
        for name, role, x0, height, r0, r1 in (
            ("Spinner", "fan", 0, 0.15, 0.004, 0.285),
            ("ExhaustCone", "lpt", 0.81, 0.19, 0.225, 0.007),
        ):
            cone = _part(doc, geometry, "Part::Cone", name, role)
            cone.Placement.Rotation = App.Rotation(
                App.Vector(0, 0, 1), App.Vector(1, 0, 0)
            )
            cone.setExpression("Placement.Base.x", f"Parameters.EngineLength * {x0}")
            cone.setExpression("Height", f"Parameters.EngineLength * {height}")
            cone.setExpression("Radius1", f"Parameters.FanRadius * {r0}")
            cone.setExpression("Radius2", f"Parameters.FanRadius * {r1}")
            _style(cone, role)
            physical.append(cone)
        envelope = doc.addObject("Part::Box", "PublishedEnvelope")
        construction.addObject(envelope)
        envelope.Label = "REFERENCE ENVELOPE incl accessories - not casing diameter"
        envelope.setExpression("Length", "Parameters.EngineLength")
        envelope.setExpression("Width", "Parameters.EnvelopeWidth")
        envelope.setExpression("Height", "Parameters.EnvelopeHeight")
        envelope.setExpression("Placement.Base.y", "-Parameters.EnvelopeWidth/2")
        envelope.setExpression("Placement.Base.z", "-Parameters.EnvelopeHeight/2")
        _hide(envelope)
        _property(controls, "App::PropertyLinkList", "PhysicalParts", physical)
        _property(
            controls,
            "App::PropertyString",
            "StageLayoutJSON",
            json.dumps({"fan": 1, "LPC": 3, "HPC": 9, "HPT": 1, "LPT": 4}),
        )
        doc.recompute()
        validate(doc)
        doc.commitTransaction()
        return doc
    except Exception:
        doc.abortTransaction()
        App.closeDocument(doc.Name)
        raise


def validate(doc):
    p = Parameters(
        float(doc.Parameters.EngineLength.Value),
        float(doc.Parameters.FanDiameter.Value),
        float(doc.Parameters.ShellSweepDeg),
    )
    rows = []
    for obj in doc.Parameters.PhysicalParts:
        if (
            not obj.Shape.isValid()
            or not obj.Shape.isClosed()
            or len(obj.Shape.Solids) != 1
            or obj.Shape.Volume <= 0
        ):
            raise ValueError(f"Invalid component {obj.Name}")
        rows.append(
            {"name": obj.Name, "type": obj.TypeId, "volume_mm3": obj.Shape.Volume}
        )
    bad = [
        o.Name for o in doc.Objects if any(s in ("Invalid", "Error") for s in o.State)
    ]
    if bad:
        raise ValueError(f"Failed native feature dependencies: {bad}")
    for section in sections():
        expected = revolved_volume(
            section.coordinates(p), p.shell_sweep_deg if section.cutaway else 360
        )
        if not math.isclose(
            doc.getObject(section.name).Shape.Volume, expected, rel_tol=1e-8, abs_tol=1
        ):
            raise ValueError(f"Independent revolve volume differs: {section.name}")
    return {
        "physical_parts": len(rows),
        "parts": rows,
        "layout": {"fan": 1, "LPC": 3, "HPC": 9, "HPT": 1, "LPT": 4},
        "parameters": {
            "length_mm": p.length_mm,
            "fan_diameter_mm": p.fan_diameter_mm,
            "shell_sweep_deg": p.shell_sweep_deg,
        },
        "notice": NOTICE,
    }


def style_restored(doc):
    # A headless save lacks GUI state. Style only this owned reference document.
    for obj in doc.Objects:
        if obj.ViewObject is not None and hasattr(obj, "Shape"):
            _hide(obj)
    for obj in doc.Parameters.PhysicalParts:
        if obj.TypeId == "App::Link":
            _style(obj.LinkedObject, obj.ModelRole)
            _hide(obj.LinkedObject)
        _style(obj, obj.ModelRole)
