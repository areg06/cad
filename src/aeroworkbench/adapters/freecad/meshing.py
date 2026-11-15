"""Read-only main-thread outer-wing BREP capture for an isolated mesh worker."""

import hashlib

from aeroworkbench.domain.jobs import GeometryStamp, geometry_digest
from aeroworkbench.domain.meshing import SurfaceSnapshot
from aeroworkbench.domain.model import WingComponent

from .aerodynamics import measure_wing
from .host import ensure_main_thread
from .wing import component_from_object


def capture_wing_surface(doc, project, component):
    ensure_main_thread()
    if (
        not isinstance(component, WingComponent)
        or component not in project.geometry.components
    ):
        raise ValueError("Select a wing in the declared geometry revision")
    matching = [o for o in doc.Objects if getattr(o, "StableId", None) == component.id]
    if len(matching) != 1:
        raise ValueError("Selected stable wing identity is missing or ambiguous")
    obj = matching[0]
    if component_from_object(obj) != component or any(
        state in obj.State for state in ("Invalid", "Touched")
    ):
        raise ValueError("Native parameters differ from selected geometry revision")
    shape = obj.Shape.copy(True, False)
    if (
        shape.isNull()
        or not shape.isValid()
        or not shape.isClosed()
        or len(shape.Solids) != 1
        or len(shape.Shells) != 1
        or shape.Volume <= 0
    ):
        raise ValueError("One valid closed, cavity-free outer wing solid required")
    measured = measure_wing(shape, component)
    box = shape.optimalBoundingBox(False, False)
    brep = shape.exportBrepToString().encode()
    source = SurfaceSnapshot(
        GeometryStamp(
            project.id,
            project.geometry.id,
            geometry_digest(project.geometry),
            "canonical_project_geometry",
            "mm",
            "aircraft_frd",
            "deg",
        ),
        component.id,
        hashlib.sha256(brep).hexdigest(),
        len(brep),
        (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax),
        tuple(shape.CenterOfGravity),
        shape.Volume,
        shape.Area,
        len(shape.Faces),
        len(shape.Edges),
        min(e.Length for e in shape.Edges),
        component.parameters.root_chord_mm,
        tuple(
            (row["name"] + "_" + name, tuple(point))
            for row in measured["stations"]
            for name, point in row["points"].items()
        ),
    )
    return source, brep
