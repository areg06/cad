"""Recipe boundaries and independent analytic expectations; not native CAD."""

import json
import math
import unittest
from dataclasses import replace

from aeroworkbench.commands.editing import ApplyEdits, CreateRecipe, EditRecipe
from aeroworkbench.domain.model import GeometryRevision, Project, WingComponent
from aeroworkbench.domain.recipes import (
    CircularStation,
    FuselageRecipe,
    PlateRecipe,
    RecipeComponent,
    SleeveRecipe,
)
from aeroworkbench.domain.validation import new_id


class RecipeTests(unittest.TestCase):
    def test_schema2_catalog_roundtrip_and_legacy_v1_preservation(self):
        for recipe in (PlateRecipe(), FuselageRecipe(), SleeveRecipe()):
            part = RecipeComponent(recipe=recipe)
            project = Project(
                geometry=GeometryRevision(components=(WingComponent(), part))
            )
            self.assertEqual(Project.from_dict(project.to_dict()), project)
            self.assertEqual(Project.from_json(project.to_json()), project)
            with self.assertRaisesRegex(ValueError, "schema 2"):
                replace(project, schema_version=1)
            request = ApplyEdits(
                (CreateRecipe(part), EditRecipe(part)), expected_revision=new_id()
            )
            self.assertEqual(request.actions[0].object_id, part.id)
        legacy = Project(
            schema_version=1, geometry=GeometryRevision(components=(WingComponent(),))
        )
        self.assertEqual(Project.from_json(legacy.to_json()).schema_version, 1)

    def test_plate_known_net_volume_and_clearance_rejections(self):
        plate = PlateRecipe()
        self.assertAlmostEqual(plate.net_volume_mm3, 56839.00888156923, places=7)
        self.assertAlmostEqual(
            replace(plate, length_mm=140).net_volume_mm3 - plate.net_volume_mm3,
            20 * 80 * 6,
        )
        for changes in (
            {"corner_radius_mm": 30},
            {"edge_inset_mm": 7},
            {"width_mm": 20},
            {"thickness_mm": float("nan")},
            {"hole_diameter_mm": True},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(plate, **changes)

    def test_fuselage_radial_and_normal_wall_are_distinct_on_taper(self):
        fuselage = FuselageRecipe()
        self.assertAlmostEqual(
            fuselage.minimum_normal_wall_mm, 2 / math.sqrt(1.01), places=12
        )
        self.assertLess(fuselage.minimum_normal_wall_mm, fuselage.radial_wall_mm)
        for changes in (
            {"radial_wall_mm": 20},
            {"stations": (CircularStation(0, 60), CircularStation(0, 80))},
            {"stations": (CircularStation(0, 60), CircularStation(10, 80))},
            {"stations": ()},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(fuselage, **changes)
        with self.assertRaises(ValueError):
            SleeveRecipe(inner_radius_mm=20)

    def test_unknown_fields_recipe_and_station_data_never_execute(self):
        data = RecipeComponent(recipe=FuselageRecipe()).to_dict()
        data["parameters"]["stations"][0]["unexpected"] = "code"
        with self.assertRaises(ValueError):
            RecipeComponent.from_dict(data)
        for kind in ("arbitrary_python", [], None):
            data = RecipeComponent().to_dict()
            data["recipe_type"] = kind
            with self.assertRaises(ValueError):
                RecipeComponent.from_dict(json.loads(json.dumps(data)))


if __name__ == "__main__":
    unittest.main()
