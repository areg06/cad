"""Disposable unpickable air-path diagram in the native scene graph."""

import json
import math

from aeroworkbench.domain.engine_airflow import flow_paths, path_point

from .host import ensure_main_thread

COLORS = {
    "inlet": (0.12, 0.46, 0.95),
    "bypass": (0.05, 0.70, 0.78),
    "core": (0.98, 0.53, 0.08),
}


class AirflowView:
    def __init__(self):
        self.root = None
        self.node = None
        self.paths = ()
        self.particles = {}
        self.ghosts = []
        self.ghost_material = None
        self.phase = 0.0

    @property
    def active(self):
        return self.node is not None

    def clear(self):
        ensure_main_thread()
        self.set_ghost(False)
        if self.root is not None:
            try:
                index = self.root.findChild(self.node)
                if index >= 0:
                    self.root.removeChild(index)
            finally:
                self.root.unref()
                self.node.unref()
        self.root = None
        self.node = None
        self.paths = ()
        self.particles = {}
        self.phase = 0.0

    def show(self, doc, spec, ghost=True):
        ensure_main_thread()
        import FreeCADGui as Gui
        from pivy import coin

        self.clear()
        teaching = doc.getObject("AeroInstituteKit") is not None
        axial_scale = 1.0
        if teaching:
            from aeroworkbench.domain.engine_airflow import AirPath
            from aeroworkbench.domain.institute_axial import teaching_flow_paths

            self.paths = teaching_flow_paths(spec)
            axial_scale = json.loads(doc.AeroInstituteKit.DefinitionJSON).get(
                "axial_scale", 1.0
            )
            if axial_scale != 1.0:
                self.paths = tuple(
                    AirPath(
                        p.category,
                        tuple((x * axial_scale, y, z) for x, y, z in p.points),
                    )
                    for p in self.paths
                )
        else:
            self.paths = flow_paths(spec)
        self.root = Gui.getDocument(doc.Name).activeView().getSceneGraph()
        self.root.ref()
        self.node = coin.SoSeparator()
        self.node.ref()
        try:
            pick = coin.SoPickStyle()
            pick.style = coin.SoPickStyle.UNPICKABLE
            self.node.addChild(pick)
            # Emissive base colours remain readable without implying a scalar field.
            light = coin.SoLightModel()
            light.model = coin.SoLightModel.BASE_COLOR
            self.node.addChild(light)
            for category, color in COLORS.items():
                group = coin.SoSeparator()
                self.node.addChild(group)
                material = coin.SoBaseColor()
                material.rgb = color
                group.addChild(material)
                style = coin.SoDrawStyle()
                style.lineWidth = 1.5
                style.pointSize = 5.0
                group.addChild(style)
                paths = [p for p in self.paths if p.category == category]
                points = [p for path in paths for p in path.points]
                coords = coin.SoCoordinate3()
                coords.point.setValues(0, points)
                group.addChild(coords)
                lines = coin.SoLineSet()
                lines.numVertices.setValues(0, [len(p.points) for p in paths])
                group.addChild(lines)
                # Direction arrowheads are purely diagram geometry.
                arrowpoints = []
                for path in paths:
                    p = path_point(path, 0.7)
                    q = path_point(path, 0.69)
                    d = [a - b for a, b in zip(p, q)]
                    length = math.sqrt(sum(v * v for v in d))
                    d = [v / length for v in d]
                    n = [-d[1], d[0], 0]
                    nlength = math.hypot(n[0], n[1])
                    n = [v / nlength for v in n]
                    arrowpoints.extend(
                        [
                            tuple(p[i] - 3 * d[i] + 1.3 * n[i] for i in range(3)),
                            p,
                            tuple(p[i] - 3 * d[i] - 1.3 * n[i] for i in range(3)),
                        ]
                    )
                arrows = coin.SoCoordinate3()
                arrows.point.setValues(0, arrowpoints)
                group.addChild(arrows)
                arrowlines = coin.SoLineSet()
                arrowlines.numVertices.setValues(0, [3] * len(paths))
                group.addChild(arrowlines)
                particles = coin.SoCoordinate3()
                group.addChild(particles)
                markers = coin.SoPointSet()
                markers.numPoints = 2 * len(paths)
                group.addChild(markers)
                self.particles[category] = (particles, paths)
            if teaching:
                self._teaching_labels(spec, axial_scale)
            self.root.addChild(self.node)
            self.update(0.0)
            if ghost:
                self.set_ghost(True, doc)
        except Exception:
            self.clear()
            raise

    def update(self, phase):
        ensure_main_thread()
        self.phase = phase % 1
        for coords, paths in self.particles.values():
            values = [
                path_point(path, self.phase + offset + i * 0.037)
                for i, path in enumerate(paths)
                for offset in (0.0, 0.5)
            ]
            coords.point.setValues(0, values)

    def _teaching_labels(self, spec, axial_scale=1.0):
        from pivy import coin

        for station, height, lines in (
            (0.41, 0.92, ("COMPRESSION",)),
            (0.66, 0.88, ("COMBUSTOR",)),
            (0.86, 1.05, ("EXPANSION",)),
        ):
            group = coin.SoSeparator()
            location = coin.SoTranslation()
            location.translation.setValue(
                station * spec.length_mm * axial_scale, 0, height * spec.radius_mm
            )
            group.addChild(location)
            colour = coin.SoBaseColor()
            colour.rgb = (0.12, 0.23, 0.37)
            group.addChild(colour)
            font = coin.SoFont()
            font.size = 18
            group.addChild(font)
            text = coin.SoText2()
            text.string.setValues(0, list(lines))
            group.addChild(text)
            self.node.addChild(group)

    def set_ghost(self, enabled, doc=None):
        ensure_main_thread()
        if not enabled:
            for root in self.ghosts:
                try:
                    i = root.findChild(self.ghost_material)
                    if i >= 0:
                        root.removeChild(i)
                finally:
                    root.unref()
            self.ghosts = []
            if self.ghost_material is not None:
                self.ghost_material.unref()
            self.ghost_material = None
        elif not self.ghosts and doc is not None:
            from pivy import coin

            from .engine_aerodynamics import SURFACES

            node = coin.SoMaterial()
            node.ref()
            node.transparency = 0.78
            node.setOverride(True)
            self.ghost_material = node
            for obj in doc.PrintableEngine.PhysicalParts:
                if obj.PrintPart.removesuffix("-quarter") not in SURFACES:
                    continue
                root = obj.ViewObject.RootNode
                root.ref()
                self.ghosts.append(root)
                root.insertChild(node, 0)
