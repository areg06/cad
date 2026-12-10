"""Nominal geometry/teaching contracts; native acceptance has separate receipts."""

import json
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aeroworkbench.domain.engine_motion import HP
from aeroworkbench.domain.institute_axial import (
    stage_sections,
    teaching_definition,
    teaching_flow_paths,
)


class AxialTeachingTests(unittest.TestCase):
    def test_compressor_annulus_contracts_and_turbine_annulus_expands(self):
        sections = stage_sections()
        comp = [s for s in sections if s["role"] in ("lpc", "hpc")]
        turbine = [s for s in sections if s["role"] in ("hpt", "lpt")]
        self.assertEqual((len(comp), len(turbine)), (13, 5))
        self.assertTrue(
            all(b["annulus_mm2"] < a["annulus_mm2"] for a, b in zip(comp, comp[1:]))
        )
        self.assertTrue(
            all(
                b["annulus_mm2"] > a["annulus_mm2"]
                for a, b in zip(turbine, turbine[1:])
            )
        )
        for s in sections:
            self.assertAlmostEqual(
                s["annulus_mm2"], math.pi * (s["tip_mm"] ** 2 - s["hub_mm"] ** 2)
            )
        definition = teaching_definition()
        self.assertEqual(definition["flow_analysis"], "NOT_SOLVED")
        self.assertEqual(definition["physical_fit"], "PENDING")

    def test_illustrative_bundles_narrow_and_expand_with_the_design_annulus(self):
        paths = teaching_flow_paths()
        self.assertEqual({p.category for p in paths}, {"core", "bypass", "inlet"})
        core = [p for p in paths if p.category == "core"]
        self.assertEqual(len(core), 36)
        sections = stage_sections()

        def radius_at(path, x):
            for a, b in zip(path.points, path.points[1:]):
                if a[0] <= x <= b[0]:
                    t = (x - a[0]) / (b[0] - a[0])
                    y = a[1] + t * (b[1] - a[1])
                    z = a[2] + t * (b[2] - a[2])
                    return math.hypot(y, z)
            raise AssertionError("Station outside illustrative path")

        def width(name):
            x = next(s["x_mm"] for s in sections if s["name"] == name)
            radii = [radius_at(p, x) for p in core]
            return max(radii) - min(radii)

        self.assertLess(width("HPC9"), width("LPC1"))
        self.assertGreater(width("LPT4"), width("HPT1"))

    def test_empty_shape_organizer_still_exposes_individual_parts(self):
        from aeroworkbench.adapters.freecad import workspace_document as native
        from aeroworkbench.adapters.freecad.institute_axial import InstituteEngineProxy

        part = SimpleNamespace(
            Name="Blade",
            Label="Fan blade",
            ModelRole="fan",
            ViewObject=SimpleNamespace(Visibility=True),
        )
        root = SimpleNamespace(
            Name="PrintableEngine",
            Label="Engine",
            Proxy=InstituteEngineProxy(),
            PhysicalParts=[part],
            ViewObject=SimpleNamespace(Visibility=False),
        )
        doc = SimpleNamespace(
            PrintableEngine=root,
            getObject=lambda name: root
            if name in ("AeroInstituteKit", "AeroProject", "PrintableEngine")
            else None,
        )
        with patch.object(native, "ensure_main_thread"):
            items = native.components(doc)
        self.assertEqual([i.name for i in items], ["PrintableEngine", "Blade"])
        self.assertEqual(items[1].parent_name, "PrintableEngine")

    def test_axial_motion_uses_independent_spools_without_a_motor(self):
        from aeroworkbench.adapters.freecad import engine_motion as native

        part = SimpleNamespace(Name="HPC1", PrintPart="HPC1-blade")
        root = SimpleNamespace(PhysicalParts=[part])
        marker = SimpleNamespace(DefinitionJSON=json.dumps(teaching_definition()))
        manifest = SimpleNamespace(ManifestJSON="{}")
        objects = {
            "AeroInstituteKit": marker,
            "PrintableEngine": root,
            "AeroPrintManifest": manifest,
        }
        doc = SimpleNamespace(
            Name="Institute", PrintableEngine=root, getObject=objects.get
        )
        motion = native.EngineMotion()
        with patch.object(native, "ensure_main_thread"):
            motion.bind(doc)
        self.assertTrue(motion.institute_axial)
        self.assertFalse(motion.private_jet)
        self.assertEqual(motion.group(part), HP)
        self.assertEqual(motion.state.turn(HP, 45).lp, 0)
        self.assertFalse(hasattr(motion.state, "motor"))


if __name__ == "__main__":
    unittest.main()
