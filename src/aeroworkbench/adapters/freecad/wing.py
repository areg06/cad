"""Recomputable one-solid wing with properties backed by the domain schema."""

import json
from dataclasses import asdict

from aeroworkbench.domain.airfoil import naca4
from aeroworkbench.domain.frames import Transform
from aeroworkbench.domain.model import WingComponent, WingParameters
from aeroworkbench.domain.validation import ValidationError
from aeroworkbench.domain.wing import station_point, wing_stations

from .host import ensure_main_thread

PARAMETERS = {
    "total_span_mm": ("TotalSpan", "App::PropertyLength", "Full left-to-right span"),
    "root_chord_mm": ("RootChord", "App::PropertyLength", "Root chord"),
    "tip_chord_mm": ("TipChord", "App::PropertyLength", "Tip chord"),
    "sweep_deg": (
        "Sweep",
        "App::PropertyAngle",
        "Untwisted leading-edge sweep; positive aft",
    ),
    "dihedral_deg": ("Dihedral", "App::PropertyAngle", "Positive tips up"),
    "twist_deg": (
        "TipTwist",
        "App::PropertyAngle",
        "Pitch about aircraft +Y at quarter chord; positive nose up",
    ),
}


def component_from_object(obj):
    parameters = {
        key: float(getattr(obj, spec[0]).Value) for key, spec in PARAMETERS.items()
    }
    parameters["airfoil"] = obj.Airfoil
    return WingComponent(
        id=obj.StableId,
        name=obj.Label,
        parameters=WingParameters(**parameters),
        transform=Transform.from_dict(json.loads(obj.ComponentTransformJSON)),
    )


def build_wing(component):
    ensure_main_thread()
    if not isinstance(component, WingComponent):
        raise ValidationError("A validated WingComponent is required")
    import Part

    import FreeCAD as App

    profile = naca4(component.parameters.airfoil)
    halves, definitions = [], []
    for side in ("left", "right"):
        wires = []
        for station in wing_stations(component.parameters, side):
            points = [
                App.Vector(*station_point(component, station, u, v))
                for u, v in profile.points
            ]
            wire = Part.makePolygon(points + points[:1])
            if (
                not wire.isValid()
                or not wire.isClosed()
                or len(wire.Edges) != len(profile.points)
            ):
                raise ValidationError("Incompatible or invalid wing station wire")
            wires.append(wire)
            definitions.append(asdict(station))
        half = Part.makeLoft(wires, True, True)
        if not half.isValid() or len(half.Solids) != 1 or half.Volume <= 0:
            raise ValidationError("Wing half did not produce one positive-volume solid")
        halves.append(half)
    shape = halves[0].fuse(halves[1]).removeSplitter()
    if not shape.isValid() or len(shape.Solids) != 1 or shape.Volume <= 0:
        raise ValidationError("Wing halves did not join into one valid solid")
    return shape, definitions


class WingProxy:
    def onDocumentRestored(self, obj):
        protect_property_editors(obj)

    def execute(self, obj):
        shape, stations = build_wing(component_from_object(obj))
        obj.Shape = shape
        obj.StationDefinitions = json.dumps(stations, sort_keys=True, allow_nan=False)

    def dumps(self):
        return None

    def loads(self, state):
        return None


class WingViewProvider:
    def attach(self, view):
        return None

    def getIcon(self):
        from .workbench import RESOURCES

        return str(RESOURCES / "wing.svg")

    def dumps(self):
        return None

    def loads(self, state):
        return None


def update_wing_object(obj, component):
    ensure_main_thread()
    if not isinstance(getattr(obj, "Proxy", None), WingProxy):
        raise ValidationError("Object is not a managed wing")
    if obj.StableId != component.id:
        raise ValidationError("Wing parent identity cannot change")
    obj.Label = component.name
    for key, spec in PARAMETERS.items():
        setattr(obj, spec[0], getattr(component.parameters, key))
    obj.Airfoil = component.parameters.airfoil
    obj.ComponentTransformJSON = json.dumps(
        component.transform.to_dict(), sort_keys=True
    )


def create_wing_object(doc, component):
    ensure_main_thread()
    import FreeCAD as App

    obj = doc.addObject("Part::FeaturePython", "Wing")
    obj.addProperty("App::PropertyString", "StableId", "AeroWorkbench")
    obj.StableId = component.id
    obj.setEditorMode("StableId", 1)
    for key, (name, kind, help_text) in PARAMETERS.items():
        obj.addProperty(kind, name, "Wing", help_text)
    for name in ("Airfoil", "ComponentTransformJSON", "StationDefinitions"):
        obj.addProperty("App::PropertyString", name, "Wing")
    obj.setEditorMode("ComponentTransformJSON", 1)
    obj.setEditorMode("StationDefinitions", 1)
    obj.Proxy = WingProxy()
    update_wing_object(obj, component)
    protect_property_editors(obj)
    if App.GuiUp:
        obj.ViewObject.Proxy = WingViewProvider()
    return obj


def protect_property_editors(obj):
    """All supported manual changes use the parameter panel's edit command."""
    for name in [spec[0] for spec in PARAMETERS.values()] + ["Airfoil"]:
        obj.setEditorMode(name, 1)
