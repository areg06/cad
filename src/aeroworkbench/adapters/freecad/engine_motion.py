"""Transient shared Coin transforms for the explicit modular-kit connections."""

import json
import math

from aeroworkbench.domain.engine_motion import (
    FIXED,
    MOTOR,
    MotionState,
    motion_group,
)
from aeroworkbench.domain.private_jet_motion import PrivateJetMotionState, spool_group
from aeroworkbench.domain.validation import number

from .host import ensure_main_thread
from .workspace_document import prepare_part_selection


class EngineMotion:
    def __init__(self):
        self.document = None
        self.parts = ()
        self.nodes = {}
        self.attachments = []
        self.state = MotionState()
        self.inspected = None
        self.inspection_axis = 0
        self.inspection_angle = 0.0
        self.signature = None
        self.private_jet = False
        self.institute_axial = False
        self.all_plastic = False

    @staticmethod
    def available(doc):
        return bool(
            doc is not None
            and doc.getObject("PrintableEngine") is not None
            and (
                doc.getObject("AeroPrintManifest") is not None
                or doc.getObject("AeroPrivateJetKit") is not None
            )
        )

    def clear(self):
        ensure_main_thread()
        for root, node in self.attachments:
            try:
                index = root.findChild(node)
                if index >= 0:
                    root.removeChild(index)
            finally:
                root.unref()
        self.attachments.clear()
        for node in self.nodes.values():
            node.unref()
        self.nodes.clear()
        self.document = None
        self.parts = ()
        self.inspected = None
        self.inspection_angle = 0.0
        self.state = MotionState()
        self.signature = None
        self.private_jet = False
        self.institute_axial = False
        self.all_plastic = False

    def bind(self, doc):
        ensure_main_thread()
        if not self.available(doc):
            raise ValueError("Open the modular engine kit to preview its motion")
        parts = tuple(doc.PrintableEngine.PhysicalParts)
        private = doc.getObject("AeroPrivateJetKit")
        institute = doc.getObject("AeroInstituteKit")
        definition = (
            private.DefinitionJSON
            if private is not None
            else institute.DefinitionJSON
            if institute is not None
            else doc.AeroPrintManifest.ManifestJSON
        )
        signature = (
            doc.Name,
            definition,
            tuple(
                (p.Name, p.PrintPart, getattr(p, "MotionGroup", None)) for p in parts
            ),
        )
        if self.document is doc and self.signature == signature:
            return
        self.clear()
        manifest = json.loads(definition)
        all_plastic = (
            institute is not None and manifest.get("revision") == "axial-all-plastic-v3"
        )
        if not 1 <= len(parts) <= (1024 if all_plastic else 512):
            raise ValueError("Too many kit parts for this motion preview")
        if private is not None:
            if (
                manifest.get("schema_version") != 1
                or manifest.get("revision") != "educational-private-jet-v1-candidate"
            ):
                raise ValueError("Unsupported private-jet motion definition")
            for part in parts:
                spool_group(part.PrintPart)
            self.state = PrivateJetMotionState()
            self.private_jet = True
        elif institute is not None:
            if manifest.get("schema_version") != 1 or manifest.get("revision") not in (
                "axial-institute-v2",
                "axial-all-plastic-v3",
            ):
                raise ValueError("Unsupported axial institute motion definition")
            self.state = PrivateJetMotionState()
            self.institute_axial = True
            self.all_plastic = all_plastic
            if all_plastic and any(
                getattr(p, "MotionGroup", None) not in ("lp", "hp", FIXED)
                for p in parts
            ):
                raise ValueError(
                    "All-plastic parts require explicit valid spool connections"
                )
        else:
            self.state = MotionState(reduction=manifest["spec"]["belt_reduction"])
        self.document, self.parts, self.signature = doc, parts, signature

    def group(self, obj):
        if obj not in self.parts:
            return FIXED
        if self.all_plastic:
            return obj.MotionGroup
        return (
            spool_group(obj.PrintPart)
            if self.private_jet
            else motion_group(obj.PrintPart)
        )

    def _node(self, key, center):
        from pivy import coin

        if key not in self.nodes:
            node = coin.SoTransform()
            node.ref()
            node.center.setValue(*center)
            self.nodes[key] = node
        return self.nodes[key]

    def _attach(self, obj, node):
        # Render actual physical parts if the aggregate happens to be visible.
        prepare_part_selection(self.document, obj)
        root = obj.ViewObject.RootNode
        root.ref()
        self.attachments.append((root, node))
        root.insertChild(node, 0)

    def _attach_connected(self):
        # Coin permits one node in several parents. Updating three rotations
        # animates all linked parts without rebuilding geometry or their graph.
        if self.attachments:
            return
        for obj in self.parts:
            group = self.group(obj)
            if group == FIXED:
                continue
            center = (0, -60, -80) if group == MOTOR else (0, 0, 0)
            self._attach(obj, self._node(group, center))

    def turn(self, driver, degrees):
        ensure_main_thread()
        if self.inspected is not None:
            raise ValueError("Reset single-part inspection before connected motion")
        self.state = self.state.turn(driver, degrees)
        self._attach_connected()
        from pivy import coin

        for group, node in self.nodes.items():
            node.rotation.setValue(
                coin.SbVec3f(1, 0, 0), math.radians(self.state.angle(group))
            )

    def inspect(self, obj, axis, degrees):
        ensure_main_thread()
        if obj not in self.parts:
            raise ValueError("Select an individual kit part in Components")
        if type(axis) is not int or axis not in (0, 1, 2):
            raise ValueError("Choose X, Y or Z for the inspection axis")
        angle = number(degrees, "inspection angle", -3600, 3600)
        if self.inspected is not obj or self.inspection_axis != axis:
            doc = self.document
            self.clear()
            self.bind(doc)
            self.inspected, self.inspection_axis = obj, axis
        self.inspection_angle = (self.inspection_angle + angle) % 360
        if "inspection" not in self.nodes:
            box = obj.Shape.optimalBoundingBox(False, False)
            self._node(
                "inspection",
                (
                    (box.XMin + box.XMax) / 2,
                    (box.YMin + box.YMax) / 2,
                    (box.ZMin + box.ZMax) / 2,
                ),
            )
        node = self.nodes["inspection"]
        if not self.attachments:
            self._attach(obj, node)
        from pivy import coin

        vector = [0, 0, 0]
        vector[axis] = 1
        node.rotation.setValue(
            coin.SbVec3f(*vector), math.radians(self.inspection_angle)
        )

    def reset(self):
        doc = self.document
        self.clear()
        if doc is not None:
            self.bind(doc)
