"""Behavioral preview tests: hidden assembly details show and then restore."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aeroworkbench.adapters.freecad import exploded_view as native


class Root:
    def __init__(self, fail=False):
        self.children = []
        self.references = 0
        self.fail = fail

    def findChild(self, node):
        return self.children.index(node) if node in self.children else -1

    def insertChild(self, node, index):
        if self.fail:
            raise RuntimeError("Native preview insertion failed")
        self.children.insert(index, node)

    def removeChild(self, node):
        self.children.pop(node) if isinstance(node, int) else self.children.remove(node)

    def ref(self):
        self.references += 1

    def unref(self):
        self.references -= 1


class Node:
    def __init__(self):
        self.translation = SimpleNamespace(setValue=lambda *values: None)


def scene(aggregate=False, fail=False):
    box = SimpleNamespace(XMin=0, YMin=0, ZMin=0, XMax=10, YMax=10, ZMax=10)
    parts = [
        SimpleNamespace(
            Name=name,
            Placement=("engineering", name),
            Shape=SimpleNamespace(optimalBoundingBox=lambda *args: box),
            ViewObject=SimpleNamespace(
                Visibility=visible, RootNode=Root(fail and i == 1)
            ),
        )
        for i, (name, visible) in enumerate(
            [("Casing", not aggregate), ("HiddenPin", False), ("HiddenKeeper", False)]
        )
    ]
    owner = SimpleNamespace(
        Name="Engine",
        PhysicalParts=parts,
        ViewObject=SimpleNamespace(Visibility=aggregate),
    )
    meta = SimpleNamespace(ProjectJSON="{}")
    doc = SimpleNamespace(
        Name="Project",
        Objects=[owner, *parts],
        AeroProject=meta,
        getObject=lambda name: meta if name == "AeroProject" else None,
    )
    return doc, owner, parts


class ExplodedViewTests(unittest.TestCase):
    def run_preview(self, doc, callback):
        with (
            patch.object(native, "ensure_main_thread"),
            patch.object(
                native, "engine_parts", lambda o: getattr(o, "PhysicalParts", ())
            ),
            patch.object(native, "prepare_part_selection"),
            patch.dict(
                sys.modules,
                {"pivy": SimpleNamespace(coin=SimpleNamespace(SoTranslation=Node))},
            ),
        ):
            callback(native.ExplodedView())

    def test_cutaway_hidden_fasteners_show_then_original_visibility_returns(self):
        doc, owner, parts = scene()
        poses = [p.Placement for p in parts]

        def check(view):
            view.enable(doc)
            self.assertTrue(all(p.ViewObject.Visibility for p in parts))
            self.assertEqual(len(view.nodes), 3)
            view.clear()
            self.assertEqual(
                [p.ViewObject.Visibility for p in parts], [True, False, False]
            )
            self.assertFalse(owner.ViewObject.Visibility)
            self.assertEqual([p.Placement for p in parts], poses)
            self.assertTrue(all(p.ViewObject.RootNode.references == 0 for p in parts))

        self.run_preview(doc, check)

    def test_aggregate_visibility_is_restored_after_reassemble(self):
        doc, owner, parts = scene(aggregate=True)

        def check(view):
            view.enable(doc)
            self.assertFalse(owner.ViewObject.Visibility)
            self.assertTrue(all(p.ViewObject.Visibility for p in parts))
            view.clear()
            self.assertTrue(owner.ViewObject.Visibility)
            self.assertFalse(any(p.ViewObject.Visibility for p in parts))

        self.run_preview(doc, check)

    def test_partial_native_failure_restores_hidden_parts_and_removes_nodes(self):
        doc, owner, parts = scene(fail=True)

        def check(view):
            with self.assertRaisesRegex(RuntimeError, "insertion failed"):
                view.enable(doc)
            self.assertFalse(view.active)
            self.assertEqual(view.nodes, [])
            self.assertEqual(
                [p.ViewObject.Visibility for p in parts], [True, False, False]
            )
            self.assertTrue(
                all(
                    not p.ViewObject.RootNode.children
                    and p.ViewObject.RootNode.references == 0
                    for p in parts
                )
            )

        self.run_preview(doc, check)
