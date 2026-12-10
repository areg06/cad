"""Host-free reference arithmetic, persistence contract and malformed inputs."""

import math
import unittest
from dataclasses import replace

from aeroworkbench.commands.editing import ApplyEdits, CreateRecipe
from aeroworkbench.domain.cfm56 import (
    CFM56Recipe,
    blade_rows,
    revolved_volume,
    sections,
)
from aeroworkbench.domain.model import GeometryRevision, Project
from aeroworkbench.domain.recipes import RecipeComponent


class EngineSchematicTests(unittest.TestCase):
    def test_managed_engine_roundtrip_and_independent_clone_identity(self):
        original = RecipeComponent(name="CFM56-5B schematic", recipe=CFM56Recipe())
        clone = RecipeComponent(name="Engine copy", recipe=original.recipe)
        self.assertNotEqual(original.id, clone.id)
        project = Project(geometry=GeometryRevision(components=(original, clone)))
        self.assertEqual(Project.from_json(project.to_json()), project)
        self.assertEqual(original.recipe_type, "cfm56_5b")
        request = ApplyEdits(
            (CreateRecipe(original),), expected_revision=project.geometry.id
        )
        self.assertEqual(request.actions[0].object_id, original.id)
        edited = replace(clone, recipe=replace(clone.recipe, fan_diameter_mm=1700))
        self.assertAlmostEqual(original.recipe.fan_diameter_mm, 1734.82)
        self.assertEqual(edited.recipe.fan_diameter_mm, 1700)

    def test_reference_counts_are_distinct_from_estimated_blade_rows(self):
        values = sections()
        self.assertEqual(
            [
                sum(s.role == role for s in values)
                for role in ("lpc", "hpc", "hpt", "lpt")
            ],
            [4, 9, 1, 4],
        )
        rows = blade_rows()
        self.assertEqual(rows[0].count, 36)
        self.assertTrue(rows[0].actual_blade_count)
        self.assertTrue(all(not r.actual_blade_count for r in rows[1:]))
        self.assertEqual(len(values) + sum(r.count for r in rows) + 2, 183)

    def test_nominal_flange_span_is_not_overall_length(self):
        p = CFM56Recipe()
        a = next(s for s in sections() if s.name == "FanCase")
        b = next(s for s in sections() if s.name == "TurbineCase")
        self.assertAlmostEqual(
            max(x for x, _ in b.coordinates(p)) - min(x for x, _ in a.coordinates(p)),
            2599.7,
        )
        self.assertGreater(p.length_mm, 2599.7)
        self.assertAlmostEqual(p.fan_diameter_mm, 68.3 * 25.4)

    def test_invalid_units_nonfinite_values_and_unknown_fields_are_rejected(self):
        for value in (True, "270", math.nan, math.inf, 10**400, -1):
            with self.subTest(value=str(value)[:20]), self.assertRaises(ValueError):
                CFM56Recipe(shell_sweep_deg=value)
        part = RecipeComponent(recipe=CFM56Recipe()).to_dict()
        part["parameters"]["python"] = "do not execute"
        with self.assertRaises(ValueError):
            RecipeComponent.from_dict(part)

    def test_independent_volume_formula_and_positive_supported_sections(self):
        self.assertAlmostEqual(
            revolved_volume(((10, 2), (20, 2), (20, 4), (10, 4))), 120 * math.pi
        )
        for p in (
            CFM56Recipe(),
            CFM56Recipe(2000, 1300, 180),
            CFM56Recipe(3000, 1800, 360),
        ):
            for section in sections():
                self.assertGreater(revolved_volume(section.coordinates(p)), 0)


if __name__ == "__main__":
    unittest.main()
