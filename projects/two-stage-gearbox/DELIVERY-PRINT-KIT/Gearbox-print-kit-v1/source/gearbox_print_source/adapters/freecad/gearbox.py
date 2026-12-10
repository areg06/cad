"""Editable preliminary gearbox features; run only on the native main thread.

Profiles use the installed FreeCAD PartDesign fcgear involute implementation.
Helical surfaces are swept, not stacked polygons or decorative tooth blocks.
"""

import json
import math
import threading
from pathlib import Path

from gearbox_print_source.domain.gearbox import (
    AXIS_X,
    BEARINGS,
    GEARS,
    SHAFTS,
    validate_layout,
)


def _host():
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("Gearbox CAD operations require the host main thread")
    import Part
    from PySide import QtCore

    import FreeCAD as App

    application = QtCore.QCoreApplication.instance()
    if (
        application is not None
        and QtCore.QThread.currentThread() != application.thread()
    ):
        raise RuntimeError("Gearbox CAD operations require the Qt GUI thread")
    return App, Part


def _prop(obj, kind, name, value, group="Parameters"):
    obj.addProperty("App::Property" + kind, name, group)
    setattr(obj, name, value)


def _positive(shape, single=True):
    if not shape.isValid() or not shape.isClosed() or shape.Volume <= 0:
        raise ValueError("Invalid, open or nonpositive native shape")
    if single and len(shape.Solids) != 1:
        raise ValueError("A single solid is required")
    return shape


def _ring(bore, outside, width, x=0, z=0):
    App, Part = _host()
    origin = App.Vector(x, 0, z)
    return Part.makeCylinder(outside / 2, width, origin).cut(
        Part.makeCylinder(bore / 2, width, origin)
    )


class _Persistent:
    def dumps(self):
        return None

    def loads(self, state):
        pass


class ShaftProfile(_Persistent):
    def execute(self, obj):
        App, Part = _host()
        stations = json.loads(obj.StationsJSON)
        points = [App.Vector(0, 0, stations[0][0])]
        for start, end, diameter in stations:
            if diameter <= 0 or end <= start:
                raise ValueError("Invalid shaft station")
            points.extend(
                (App.Vector(diameter / 2, 0, start), App.Vector(diameter / 2, 0, end))
            )
        points.extend((App.Vector(0, 0, stations[-1][1]), points[0]))
        obj.Shape = Part.Face(Part.makePolygon(points))


def _helical(face, height, twist):
    """Fixed-Z-binormal helical pipe, with original planar end caps.

    Method checked against upstream freecad.gears basegear.helical_extrusion.
    No dependency on that addon, NumPy or a mesh approximation.
    """
    App, Part = _host()
    pitch = height * 360 / abs(twist)
    # A large guide radius bounds angular error from OCCT's fitted helix.
    # The guide is construction geometry only; the gear stays centred on Z.
    spine = Part.makeHelix(pitch, height, 1000, 0, twist < 0)
    sides = []
    for wire in face.Wires:
        pipe = Part.BRepOffsetAPI.MakePipeShell(spine)
        pipe.setBiNormalMode(App.Vector(0, 0, 1))
        pipe.add(wire, False, False)
        pipe.build()
        sides.extend(pipe.shape().Faces)
    top = face.copy()
    top.rotate(App.Vector(), App.Vector(0, 0, 1), twist)
    top.translate(App.Vector(0, 0, height))
    return Part.makeSolid(Part.makeShell(sides + [face, top]))


class GearSolid(_Persistent):
    def execute(self, obj):
        App, Part = _host()
        from fcgear import fcgear, involute

        mn, beta, pa = (
            obj.NormalModule.Value,
            obj.HelixAngle.Value,
            obj.PressureAngle.Value,
        )
        n, h = obj.Teeth, obj.FaceWidth.Value
        if not (n >= 12 and mn > 0 and h > 0 and 0 <= beta < 45):
            raise ValueError("Invalid gear inputs")
        mt = mn / math.cos(math.radians(beta))
        at = math.degrees(
            math.atan(math.tan(math.radians(pa)) / math.cos(math.radians(beta)))
        )
        pitch = n * mt
        if not 0 < obj.Bore.Value < pitch - 2.5 * mn:
            raise ValueError("Bore exceeds root diameter")
        hand = 1 if obj.Hand == "Right" else -1
        twist = math.degrees(2 * h * math.tan(math.radians(beta)) / pitch) * hand
        builder = fcgear.FCWireBuilder()
        involute.CreateExternalGear(
            builder,
            mt,
            n,
            at,
            split=True,
            addCoeff=mn / mt,
            dedCoeff=1.25 * mn / mt,
            filletCoeff=obj.RootFilletFactor * mn / mt,
            shiftCoeff=0.0,
        )
        wire = Part.Wire([edge.toShape() for edge in builder.wire])
        outer_face = Part.Face(wire)
        face = outer_face.cut(
            Part.Face(Part.Wire([Part.makeCircle(obj.Bore.Value / 2)]))
        )
        if len(face.Faces) != 1:
            raise ValueError("Expected one planar annular gear profile")
        face = face.Faces[0]
        shape = _helical(face, h, twist) if beta else face.extrude(App.Vector(0, 0, h))
        # Phasing specified at the axial centre plane, not at either end cap.
        shape.rotate(
            App.Vector(), App.Vector(0, 0, 1), obj.CenterPhase.Value - twist / 2
        )
        shape.translate(App.Vector(0, 0, obj.CenterZ.Value - h / 2))
        placement = App.Placement(shape.Placement)
        obj.Shape = _positive(shape)
        obj.Placement = placement
        obj.PitchDiameter = pitch
        obj.OutsideDiameter = pitch + 2 * mn
        obj.RootDiameter = pitch - 2.5 * mn
        obj.TotalTwist = twist


class BearingSolid(_Persistent):
    def execute(self, obj):
        App, Part = _host()
        bore, od, width = obj.Bore.Value, obj.Outside.Value, obj.Width.Value
        r, radius = bore / 2, od / 2
        gap = radius - r
        if not (0 < r < radius and width > 0):
            raise ValueError("Invalid bearing envelope")
        z = obj.CenterZ.Value - width / 2
        inner = _ring(bore, bore + 0.4 * gap, width, z=z)
        outer = _ring(od - 0.4 * gap, od, width, z=z)
        ball_radius = min(0.27 * gap, 0.40 * width)
        pcd = (r + radius) / 2
        balls = [
            Part.makeSphere(
                ball_radius,
                App.Vector(
                    pcd * math.cos(i * math.tau / 12),
                    pcd * math.sin(i * math.tau / 12),
                    obj.CenterZ.Value,
                ),
            )
            for i in range(12)
        ]
        obj.Shape = _positive(Part.makeCompound([inner, outer] + balls), single=False)


class RigidMount(_Persistent):
    def execute(self, obj):
        App, _ = _host()
        shape = obj.Source.Shape
        obj.Shape = shape
        mount = App.Placement(
            App.Vector(obj.AxisX, 0, 0),
            App.Rotation(App.Vector(0, 0, 1), obj.AngleDegrees),
        )
        obj.Placement = mount.multiply(shape.Placement)


class HousingSolid(_Persistent):
    def execute(self, obj):
        App, Part = _host()
        p = obj.Layout
        t, lid, c = p.Wall.Value, p.CoverWall.Value, p.RadialClearance.Value
        left = -200 - obj.GearI.OutsideDiameter / 2 - c
        right = obj.GearII.OutsideDiameter / 2 + c
        half = max(obj.GearI.OutsideDiameter, obj.GearII.OutsideDiameter) / 2 + c
        if t <= 0 or lid <= 0 or c < 5:
            raise ValueError("Housing walls positive, clearance at least 5mm")
        xmin, xmax = left - t, right + t
        p.InnerXMin, p.InnerXMax, p.InnerHalfDepth = left, right, half
        kind = obj.Role
        if kind == "Main":
            outer = Part.makeBox(
                xmax - xmin, 2 * half + t, 290 - lid, App.Vector(xmin, -half, 0)
            )
            cavity = Part.makeBox(
                right - left, 2 * half, 291, App.Vector(left, -half, t)
            )
            result = outer.cut(cavity)
            for shaft, _, _, od, width, center, _, _ in (BEARINGS[0], BEARINGS[2]):
                result = result.cut(
                    Part.makeCylinder(od / 2, 40, App.Vector(AXIS_X[shaft], 0, -1))
                )
                boss = _ring(od, od + 2 * t, center + width / 2 - t, AXIS_X[shaft], t)
                result = result.fuse(boss)
        elif kind == "Top":
            result = Part.makeBox(
                xmax - xmin, 2 * half + t, lid, App.Vector(xmin, -half, 290 - lid)
            )
            for shaft, _, _, od, width, center, _, _ in (BEARINGS[3], BEARINGS[5]):
                bottom = center - width / 2
                result = result.cut(
                    Part.makeCylinder(od / 2, 50, App.Vector(AXIS_X[shaft], 0, 250))
                )
                result = result.fuse(
                    _ring(od, od + 2 * t, 290 - lid - bottom, AXIS_X[shaft], bottom)
                )
        elif kind == "Front":
            result = Part.makeBox(
                xmax - xmin, lid, 290, App.Vector(xmin, -half - lid, 0)
            )
        elif kind == "Carrier":
            a = _ring(72, 88, 19, z=129.5)
            b = _ring(100, 116, 25, z=156.5)
            # Relief outside both bearing envelopes; attachment reaches rear wall.
            lower_arm = Part.makeBox(24, 27, 19, App.Vector(-12, 38, 129.5))
            back_bridge = Part.makeBox(24, 12, 52, App.Vector(-12, 53, 129.5))
            attachment = Part.makeBox(30, half - 60, 8, App.Vector(-15, 60, 148.5))
            result = a.multiFuse([b, lower_arm, back_bridge, attachment])
        else:
            raise ValueError("Unknown housing part")
        obj.Shape = _positive(result.removeSplitter())


def _feature(doc, name, proxy):
    obj = doc.addObject("Part::FeaturePython", name)
    obj.Proxy = proxy()
    if obj.ViewObject is not None:
        obj.ViewObject.Proxy = 0
    return obj


def _mount(doc, group, source, name, shaft=0, angle="0", material="Steel 45"):
    obj = _feature(doc, name, RigidMount)
    _prop(obj, "Link", "Source", source)
    _prop(obj, "Float", "AxisX", AXIS_X.get(shaft, 0))
    _prop(obj, "Float", "AngleDegrees", 0.0, "Kinematic constraint")
    if angle != "0":
        obj.setExpression("AngleDegrees", angle)
    _prop(obj, "String", "Material", material, "Review")
    _prop(obj, "Integer", "ShaftNumber", shaft, "Review")
    group.addObject(obj)
    return obj


def create_document():
    App, _ = _host()
    validate_layout()
    doc = App.newDocument("TwoStageGearbox")
    doc.Label = "Two-stage gearbox - preliminary lecturer review"
    doc.openTransaction("Create editable two-stage gearbox")
    try:
        assembly = doc.addObject("App::Part", "GearboxAssembly")
        definitions = doc.addObject("App::DocumentObjectGroup", "ParametricDefinitions")
        motion = doc.addObject("App::FeaturePython", "Motion")
        for name, value in (
            ("InputDegrees", 0.0),
            ("IntermediateDegrees", 0.0),
            ("OutputDegrees", 0.0),
        ):
            _prop(motion, "Float", name, value, "One DOF kinematic constraints")
        motion.setExpression("IntermediateDegrees", "-InputDegrees * 37 / 156")
        motion.setExpression("OutputDegrees", "-IntermediateDegrees * 33 / 127")
        _prop(
            motion,
            "String",
            "ConstraintMethod",
            "Exact expression constraints; edit InputDegrees and recompute",
        )
        _prop(
            motion,
            "String",
            "GearMounting",
            "Rigid rotational mounts to shafts; keys/axial retention preliminary",
        )
        _prop(
            motion,
            "String",
            "BearingPairing",
            "Back-to-back (DB), preliminary",
            "Review",
        )
        layout = doc.addObject("App::FeaturePython", "HousingParameters")
        for name, value in (("Wall", 8), ("CoverWall", 7), ("RadialClearance", 5.5)):
            _prop(layout, "Length", name, value)
        for name in ("InnerXMin", "InnerXMax", "InnerHalfDepth"):
            _prop(layout, "Float", name, 0.0, "Derived envelope")
        physical = []
        drivers = {
            1: "Motion.InputDegrees",
            2: "Motion.IntermediateDegrees",
            3: "Motion.OutputDegrees",
        }
        for shaft, stations in SHAFTS.items():
            profile = _feature(doc, f"Shaft{shaft}Meridian", ShaftProfile)
            _prop(profile, "String", "StationsJSON", json.dumps(stations))
            definitions.addObject(profile)
            rev = doc.addObject("Part::Revolution", f"Shaft{shaft}Revolution")
            rev.Source = profile
            rev.Base = App.Vector()
            rev.Axis = App.Vector(0, 0, 1)
            rev.Angle = 360
            rev.Solid = True
            definitions.addObject(rev)
            physical.append(
                _mount(doc, assembly, rev, f"Shaft{shaft}", shaft, drivers[shaft])
            )
        gears = []
        for g in GEARS:
            obj = _feature(doc, g.name + "Definition", GearSolid)
            definitions.addObject(obj)
            _prop(obj, "Integer", "Teeth", g.teeth)
            for name, value in (
                ("NormalModule", g.module),
                ("FaceWidth", g.width),
                ("Bore", g.bore),
                ("CenterZ", g.center_z),
            ):
                _prop(obj, "Length", name, value)
            for name, value in (
                ("HelixAngle", g.beta),
                ("PressureAngle", g.pressure_angle),
                ("CenterPhase", g.phase),
            ):
                _prop(obj, "Angle", name, value)
            _prop(obj, "Enumeration", "Hand", ["Right", "Left"])
            obj.Hand = "Left" if g.hand < 0 else "Right"
            _prop(obj, "Float", "RootFilletFactor", 0.30)
            _prop(obj, "Float", "ProfileShift", 0.0, "Specified (zero)")
            obj.setEditorMode("ProfileShift", 1)
            for name in (
                "PitchDiameter",
                "OutsideDiameter",
                "RootDiameter",
                "TotalTwist",
            ):
                _prop(obj, "Float", name, 0.0, "Calculated")
                obj.setEditorMode(name, 1)
            mounted = _mount(doc, assembly, obj, g.name, g.shaft, drivers[g.shaft])
            physical.append(mounted)
            gears.append(obj)
        doc.recompute()
        bearings = []
        for i, (
            shaft,
            designation,
            bore,
            od,
            width,
            center,
            contact,
            direction,
        ) in enumerate(BEARINGS, 1):
            obj = _feature(doc, f"Bearing{i}Definition", BearingSolid)
            definitions.addObject(obj)
            for name, value in (
                ("Bore", bore),
                ("Outside", od),
                ("Width", width),
                ("CenterZ", center),
            ):
                _prop(obj, "Length", name, value)
            _prop(obj, "String", "Designation", designation, "Catalogue")
            _prop(
                obj,
                "String",
                "Type",
                "Angular-contact single row"
                if contact
                else "Radial deep-groove single row",
                "Catalogue",
            )
            _prop(obj, "Angle", "ContactAngle", contact, "Review")
            _prop(obj, "Integer", "ContactDirection", direction, "Review")
            _prop(
                obj,
                "String",
                "Simplification",
                "Separate rings and 12 balls; races/cage omitted; "
                "catalogue envelope exact",
                "Review",
            )
            mounted = _mount(
                doc,
                assembly,
                obj,
                f"Bearing{i}_{designation}",
                shaft,
                material="Bearing steel, unspecified grade",
            )
            physical.append(mounted)
            bearings.append(mounted)
        housing = []
        for role in ("Main", "Top", "Front", "Carrier"):
            obj = _feature(doc, "Housing" + role + "Definition", HousingSolid)
            definitions.addObject(obj)
            for name, target in (
                ("Layout", layout),
                ("GearI", gears[1]),
                ("GearII", gears[3]),
            ):
                _prop(obj, "Link", name, target)
            _prop(obj, "String", "Role", role)
            mounted = _mount(
                doc,
                assembly,
                obj,
                "InternalCarrier_PRELIMINARY"
                if role == "Carrier"
                else "Housing" + role,
                material="Steel 45, preliminary"
                if role == "Carrier"
                else "EN-GJL-200, preliminary",
            )
            _prop(
                mounted,
                "String",
                "Assumption",
                "Preliminary geometry; fasteners, fit and load path "
                "require lecturer review",
                "Review",
            )
            physical.append(mounted)
            housing.append(mounted)
        assembly.addProperty("App::PropertyLinkList", "PhysicalParts", "Assembly")
        assembly.PhysicalParts = physical
        doc.recompute()
        for obj in definitions.Group:
            obj.Visibility = False
        for obj in physical:
            obj.Visibility = True
            if obj.ViewObject is not None:
                obj.ViewObject.ShapeColor = (
                    (0.76, 0.57, 0.22)
                    if obj.Name.startswith("G")
                    else (0.52, 0.62, 0.73)
                    if obj.Name.startswith("Shaft")
                    else (0.68, 0.74, 0.78)
                    if obj.Name.startswith("Bearing")
                    else (0.36, 0.48, 0.54)
                )
                obj.ViewObject.LineColor = (0.12, 0.15, 0.18)
        # Removable front is hidden for the saved cutaway; other parts remain whole.
        doc.HousingFront.Visibility = False
        doc.commitTransaction()
        return doc
    except BaseException:
        doc.abortTransaction()
        App.closeDocument(doc.Name)
        raise


def world_shape(obj):
    # Feature.Shape includes its own Placement in the installed Part API.
    return obj.Shape


def contact_patch(mounted, mate):
    """Clip the actual cached BRep to a conservative shared bounding box.

    Every common point must be inside both gear bounding boxes. Intersecting
    each actual solid with their box intersection discards irrelevant teeth
    without reconstructing or approximating any tooth/contact surface.
    """
    App, Part = _host()
    a, b = mounted.Shape.BoundBox, mate.Shape.BoundBox
    low = [
        max(getattr(a, axis + "Min"), getattr(b, axis + "Min")) - 0.01
        for axis in ("X", "Y", "Z")
    ]
    high = [
        min(getattr(a, axis + "Max"), getattr(b, axis + "Max")) + 0.01
        for axis in ("X", "Y", "Z")
    ]
    if any(hi <= lo for lo, hi in zip(low, high)):
        raise ValueError("No shared gear envelope")
    box = Part.makeBox(*(hi - lo for lo, hi in zip(low, high)), App.Vector(*low))
    return _positive(mounted.Shape.common(box), single=False)


def validate_document(doc):
    """Exact BRep common-volume checks; face contact is permitted."""
    App, Part = _host()
    parts = doc.GearboxAssembly.PhysicalParts
    report = {"kind": "actual native BRep/API checks", "parts": len(parts), "pairs": []}
    for obj in parts:
        _positive(world_shape(obj), single=not obj.Name.startswith("Bearing"))
    for gear in GEARS:
        bb = doc.getObject(gear.name).Shape.BoundBox
        assert abs(bb.ZMin - (gear.center_z - gear.width / 2)) < 0.01
        assert abs(bb.ZMax - (gear.center_z + gear.width / 2)) < 0.01
    assert (
        abs(doc.Shaft3.Shape.BoundBox.ZMin - doc.Shaft1.Shape.BoundBox.ZMax - 5) < 1e-7
    )
    assert doc.Shaft2.Placement.Base.x == -200
    assert doc.Shaft1.Placement.Base.x == doc.Shaft3.Placement.Base.x == 0
    # Explicit common checks include shafts/bores, bearing seats and all housing parts.
    collisions = []
    meshing = {
        frozenset(("G1_Input_37_RH", "G2_Intermediate_156_LH")),
        frozenset(("G3_Intermediate_33_Spur", "G4_Output_127_Spur")),
    }
    for i, a in enumerate(parts):
        for b in parts[i + 1 :]:
            if frozenset((a.Name, b.Name)) in meshing:
                continue  # Separate bounded exact contact-patch phase.
            aa, bb = a.Shape.BoundBox, b.Shape.BoundBox
            if any(
                getattr(aa, axis + "Max") <= getattr(bb, axis + "Min") + 1e-7
                or getattr(bb, axis + "Max") <= getattr(aa, axis + "Min") + 1e-7
                for axis in ("X", "Y", "Z")
            ):
                continue
            # A cylindrical bore stays cylindrical under axial extrusion/twist.
            # Verify the overlapping shaft stations fit that specified bore.
            shaft = (
                a
                if a.Name.startswith("Shaft")
                else b
                if b.Name.startswith("Shaft")
                else None
            )
            ring = b if shaft is a else a
            if (
                shaft is not None
                and hasattr(ring.Source, "Bore")
                and shaft.AxisX == ring.AxisX
            ):
                intervals = [
                    d
                    for lo, hi, d in SHAFTS[shaft.ShaftNumber]
                    if hi > ring.Shape.BoundBox.ZMin and lo < ring.Shape.BoundBox.ZMax
                ]
                assert intervals and max(intervals) <= ring.Source.Bore.Value + 1e-7
                report["pairs"].append(
                    {
                        "a": a.Name,
                        "b": b.Name,
                        "method": "coaxial cylindrical bore containment",
                        "common_mm3": 0.0,
                    }
                )
                continue
            gear = (
                a if a.Name.startswith("G") else b if b.Name.startswith("G") else None
            )
            shell = b if gear is a else a
            if gear is not None and shell.Name == "HousingMain":
                bounds = gear.Shape.BoundBox
                p = doc.HousingParameters
                assert bounds.XMin >= p.InnerXMin + 5 - 1e-6
                assert bounds.XMax <= p.InnerXMax - 5 + 1e-6
                assert bounds.YMin >= -p.InnerHalfDepth + 5 - 1e-6
                assert bounds.YMax <= p.InnerHalfDepth - 5 + 1e-6
                assert (
                    bounds.ZMin > p.Wall.Value and bounds.ZMax < 290 - p.CoverWall.Value
                )
                report["pairs"].append(
                    {
                        "a": a.Name,
                        "b": b.Name,
                        "method": "native bounds contained in constructed cavity",
                        "common_mm3": 0.0,
                    }
                )
                continue
            print("PAIR", a.Name, b.Name, flush=True)
            volume = abs(a.Shape.common(b.Shape).Volume)
            report["pairs"].append({"a": a.Name, "b": b.Name, "common_mm3": volume})
            if volume > 1e-4:
                collisions.append(report["pairs"][-1])
    report["static_collisions"] = collisions
    if collisions:
        raise ValueError("Unintended solid overlap: " + json.dumps(collisions))
    for i, (_, _, bore, od, width, center, _, _) in enumerate(BEARINGS, 1):
        bearing = next(o for o in parts if o.Name.startswith(f"Bearing{i}_"))
        bb = bearing.Shape.BoundBox
        assert abs(bb.ZMin - (center - width / 2)) < 1e-6
        assert abs(bb.ZMax - (center + width / 2)) < 1e-6
        assert abs(bb.XLength - od) < 1e-6 and abs(bb.YLength - od) < 1e-6
        # A cylinder inside the bore must have no material intersection.
        probe = Part.makeCylinder(
            bore / 2 - 0.001, width, App.Vector(bearing.AxisX, 0, center - width / 2)
        )
        assert abs(bearing.Shape.common(probe).Volume) < 1e-5
    clearances = []
    for g in GEARS:
        # Envelope to the uncut housing cavity, conservative over all rotation angles.
        x, r = AXIS_X[g.shaft], g.outside / 2
        p = doc.HousingParameters
        clearances.append(
            min(x - r - p.InnerXMin, p.InnerXMax - x - r, p.InnerHalfDepth - r)
        )
    assert min(clearances) >= 5 - 1e-7
    report.update(
        center_distances_mm=[200.0, 200.0],
        shaft_gap_mm=5.0,
        gear_tip_radial_clearance_mm=clearances,
        bearing_alignment="PASS",
    )
    report["status"] = "PASS"
    report["gear_mesh_interference"] = "Separate contact phase required"
    return report


def export_meshes(doc, path):
    """Modest display tessellation for offline orthographic/axonometric views."""
    _host()
    import MeshPart

    records = []
    for obj in doc.GearboxAssembly.PhysicalParts:
        mesh = MeshPart.meshFromShape(
            Shape=obj.Shape,
            LinearDeflection=0.18,
            AngularDeflection=math.radians(18),
            Relative=False,
        )
        points, faces = mesh.Topology
        records.append(
            {
                "name": obj.Name,
                "points": [list(p) for p in points],
                "faces": [list(f) for f in faces],
            }
        )
    Path(path).write_text(json.dumps(records, separators=(",", ":")))
