"""Transient Coin translations, without changing native CAD object placements."""

from aeroworkbench.adapters.exploded_layout import DisplayPart, exploded_offsets

from .host import ensure_main_thread
from .workspace_document import engine_parts, prepare_part_selection


class ExplodedView:
    def __init__(self):
        self.active = False
        self.nodes = []
        self.signature = None
        self.visibility = []

    def clear(self):
        ensure_main_thread()
        for root, node in self.nodes:
            try:
                if root.findChild(node) >= 0:
                    root.removeChild(node)
            finally:
                root.unref()
        self.nodes.clear()
        for obj, visible in getattr(self, "visibility", ()):
            try:
                if obj.ViewObject is not None:
                    obj.ViewObject.Visibility = visible
            except (ReferenceError, RuntimeError):
                # Closing/replacing the document can remove its native objects
                # before the workspace disposes of the transient preview.
                continue
        self.visibility = []
        self.signature = None
        self.active = False

    def sync(self, doc):
        if not self.active:
            return
        owners = [
            o
            for o in doc.Objects
            if (parts := engine_parts(o))
            and (o.ViewObject.Visibility or any(p.ViewObject.Visibility for p in parts))
        ]
        signature = (
            doc.Name,
            doc.AeroProject.ProjectJSON
            if doc.getObject("AeroProject") is not None
            else doc.AeroPrintManifest.ManifestJSON,
            tuple(o.Name for o in owners),
        )
        if signature == self.signature:
            return
        self.clear()
        self.active = True
        if not owners:
            self.signature = signature
            return
        from pivy import coin

        objects = [part for owner in owners for part in engine_parts(owner)]
        bounds = []
        for part in objects:
            box = part.Shape.optimalBoundingBox(False, False)
            bounds.append(
                DisplayPart(
                    part.Name,
                    (box.XMin, box.YMin, box.ZMin),
                    (box.XMax, box.YMax, box.ZMax),
                )
            )
        offsets = exploded_offsets(bounds)
        try:
            self.visibility = [
                (obj, bool(obj.ViewObject.Visibility)) for obj in [*owners, *objects]
            ]
            for owner in owners:
                owner.ViewObject.Visibility = False
            for part in objects:
                part.ViewObject.Visibility = True
            for part in objects:
                prepare_part_selection(doc, part)
                root = part.ViewObject.RootNode
                node = coin.SoTranslation()
                node.translation.setValue(*offsets[part.Name])
                root.ref()
                self.nodes.append((root, node))
                root.insertChild(node, 0)
            self.signature = signature
        except Exception:
            self.clear()
            raise

    def enable(self, doc):
        ensure_main_thread()
        self.active = True
        try:
            self.sync(doc)
        except Exception:
            self.clear()
            raise
