"""Independent closed-form mass/inertia fixtures, not a native CAD observation."""

import json
import math
import unittest
from dataclasses import replace

from aeroworkbench.domain.assembly import (
    ZERO_TENSOR,
    AircraftAssembly,
    ComponentInstance,
    LocalMass,
    MassInput,
    PartDefinition,
    PrimitiveSubmodel,
    combine_mass_properties,
    component_bounds_mm,
    mass_balance,
)
from aeroworkbench.domain.frames import Transform
from aeroworkbench.domain.validation import UnsupportedSchema, new_id


class MassFixtureTests(unittest.TestCase):
    def matrix_close(self, actual, expected, places=12):
        for arow, erow in zip(actual, expected):
            for a, e in zip(arow, erow):
                self.assertAlmostEqual(a, e, places=places)

    def test_two_point_masses_have_independent_cg_products_and_parallel_axes(self):
        result = combine_mass_properties(
            (
                (LocalMass(2, (0, 0, 0), ZERO_TENSOR), Transform((1000, 0, 0))),
                (LocalMass(3, (0, 0, 0), ZERO_TENSOR), Transform((0, 2000, 0))),
            )
        )
        self.assertEqual(result["total_mass_kg"], 5)
        self.assertEqual(result["center_of_gravity_m"], [0.4, 1.2, 0])
        self.matrix_close(
            result["inertia_about_CG_kg_m2"], [[4.8, 2.4, 0], [2.4, 1.2, 0], [0, 0, 6]]
        )
        self.matrix_close(
            result["inertia_about_origin_kg_m2"], [[12, 0, 0], [0, 2, 0], [0, 0, 14]]
        )

    def test_rotated_corner_box_density_cg_and_both_tensor_origins(self):
        shape = PrimitiveSubmodel("box", (20, 40, 60))
        density = MassInput("density", 250, "mathematical density kg/m^3")
        local = shape.mass_properties(density.mass_kg(shape))
        self.assertAlmostEqual(local.mass_kg, 0.012)
        self.assertEqual(local.center_m, (0.01, 0.02, 0.03))
        self.matrix_close(
            local.inertia_cg_kg_m2, [[5.2e-6, 0, 0], [0, 4e-6, 0], [0, 0, 2e-6]]
        )
        pose = Transform((40, -40, 20), yaw_deg=math.degrees(math.atan2(0.8, 0.6)))
        result = combine_mass_properties(((local, pose),))
        for a, e in zip(result["center_of_gravity_m"], (0.03, -0.02, 0.05)):
            self.assertAlmostEqual(a, e)
        self.matrix_close(
            result["inertia_about_CG_kg_m2"],
            [[4.432e-6, 5.76e-7, 0], [5.76e-7, 4.768e-6, 0], [0, 0, 2e-6]],
        )
        self.matrix_close(
            result["inertia_about_origin_kg_m2"],
            [
                [3.9232e-5, 7.776e-6, -1.8e-5],
                [7.776e-6, 4.5568e-5, 1.2e-5],
                [-1.8e-5, 1.2e-5, 1.76e-5],
            ],
        )

    def test_invalid_tensors_and_ambiguous_unsourced_mass_refuse(self):
        for tensor in (
            ((-1, 0, 0), (0, 1, 0), (0, 0, 1)),
            ((1, 0, 0), (0, 1, 0), (0, 0, 3)),
            ((1, 0.5, 0), (0, 1, 0), (0, 0, 1)),
            ((1, 2, 0), (2, 1, 0), (0, 0, 1)),
        ):
            with self.assertRaises(ValueError):
                LocalMass(1, (0, 0, 0), tensor)
        for mode, value, source in (
            ("explicit_mass", 0, "source"),
            ("density", -1, "source"),
            ("density", 10, ""),
            ("missing", 0, "unprovided"),
            ("explicit_mass", True, "source"),
        ):
            with self.assertRaises(ValueError):
                MassInput(mode, value, source)
        m = MassInput("density", 100, "source").to_dict()
        m["explicit_mass_kg"] = 2
        with self.assertRaises(ValueError):
            MassInput.from_dict(m)
        m = MassInput("density", 100, "source").to_dict()
        m["unit"] = "kg/mm^3"
        with self.assertRaises(ValueError):
            MassInput.from_dict(m)

    def test_cylinder_inertia_and_rigid_shape_bounds(self):
        part = PartDefinition(
            new_id(), "Cylinder", PrimitiveSubmodel("cylinder", (200, 10))
        )
        local = part.submodel.mass_properties(3)
        self.assertEqual(local.center_m, (0.1, 0, 0))
        self.assertAlmostEqual(local.inertia_cg_kg_m2[0][0], 0.00015)
        self.assertAlmostEqual(local.inertia_cg_kg_m2[1][1], 0.010075)
        low, high = component_bounds_mm(part, Transform((100, 200, 300), yaw_deg=90))
        for a, e in zip((*low, *high), (90, 200, 290, 110, 400, 310)):
            self.assertAlmostEqual(a, e)
        part = replace(part, submodel=PrimitiveSubmodel("box", (20, 40, 60)))
        low, high = component_bounds_mm(
            part, Transform((40, -40, 20), yaw_deg=math.degrees(math.atan2(0.8, 0.6)))
        )
        for a, e in zip((*low, *high), (8, -40, 20, 52, 0, 80)):
            self.assertAlmostEqual(a, e)


class AssemblyIdentityTests(unittest.TestCase):
    def setUp(self):
        self.part = PartDefinition(
            new_id(),
            "Editable cube",
            PrimitiveSubmodel("box", (100, 100, 100)),
            MassInput("explicit_mass", 2, "chosen two-mass reference"),
        )
        self.left = ComponentInstance(
            new_id(), "First mass", self.part.id, "payload", Transform((950, -50, -50))
        )
        self.right = ComponentInstance(
            new_id(),
            "Second mass",
            self.part.id,
            "payload",
            Transform((-50, 1950, -50)),
            MassInput("explicit_mass", 3, "explicit second component override"),
        )
        self.assembly = AircraftAssembly(
            parts=(self.part,), instances=(self.left, self.right)
        )

    def test_two_uniform_boxes_add_known_intrinsic_inertia_and_override(self):
        result = mass_balance(self.assembly)
        self.assertEqual(result["status"], "COMPLETE_ASSUMPTIONS")
        self.assertEqual(result["total_mass_kg"], 5)
        self.assertEqual(result["center_of_gravity_m"], [0.4, 1.2, 0])
        expected = [
            [4.8 + 1 / 120, 2.4, 0],
            [2.4, 1.2 + 1 / 120, 0],
            [0, 0, 6 + 1 / 120],
        ]
        for arow, erow in zip(result["inertia_about_CG_kg_m2"], expected):
            for a, e in zip(arow, erow):
                self.assertAlmostEqual(a, e)
        self.assertEqual(
            result["components"][1]["precedence"], "explicit_instance_override"
        )

    def test_missing_mass_is_visible_and_never_an_implicit_zero(self):
        unknown = replace(
            self.right, mass_override=MassInput(source="Sensor mass not supplied")
        )
        result = mass_balance(self.assembly.revise(instances=(self.left, unknown)))
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["known_mass_kg"], 2)
        for key in ("total_mass_kg", "center_of_gravity_m", "inertia_about_CG_kg_m2"):
            self.assertIsNone(result[key])
        self.assertEqual(result["missing"][0]["instance_id"], unknown.id)
        self.assertIn("not supplied", result["missing"][0]["reason"])

    def test_shared_definition_and_independent_clone_keep_instance_identity(self):
        shared = self.assembly.revise(
            instances=(self.left, replace(self.right, mass_override=None))
        )
        independent = shared.make_independent(self.right.id)
        self.assertEqual(
            tuple(i.id for i in shared.instances),
            tuple(i.id for i in independent.instances),
        )
        self.assertEqual(independent.instances[0].part_id, self.part.id)
        self.assertNotEqual(independent.instances[1].part_id, self.part.id)
        edited = independent.revise(
            parts=tuple(
                replace(p, mass=MassInput("explicit_mass", 4, "illustrative mass edit"))
                if p.id == self.part.id
                else p
                for p in independent.parts
            )
        )
        result = mass_balance(edited)
        self.assertEqual([r["mass_kg"] for r in result["components"]], [4, 2])
        self.assertEqual(result["total_mass_kg"], 6)
        for a, e in zip(result["center_of_gravity_m"], (2 / 3, 2 / 3, 0)):
            self.assertAlmostEqual(a, e)
        self.assertEqual(edited.id, self.assembly.id)
        self.assertNotEqual(edited.revision_id, independent.revision_id)

    def test_round_trip_preserves_editable_submodels_refs_transforms_and_sources(self):
        original = self.assembly.make_independent(self.right.id)
        restored = AircraftAssembly.from_json(original.to_json())
        self.assertEqual(restored, original)
        self.assertEqual(mass_balance(restored), mass_balance(original))
        raw = original.to_dict()
        raw["schema_version"] = 2
        with self.assertRaises(UnsupportedSchema):
            AircraftAssembly.from_dict(raw)
        raw = original.to_dict()
        raw["instances"][0]["part_id"] = new_id()
        with self.assertRaises(ValueError):
            AircraftAssembly.from_dict(raw)
        raw = original.to_dict()
        raw["parts"][0]["id"] = original.instances[0].id
        with self.assertRaises(ValueError):
            AircraftAssembly.from_dict(raw)
        with self.assertRaises(ValueError):
            AircraftAssembly.from_json('{"id":"x","id":"y"}')
        with self.assertRaises(ValueError):
            AircraftAssembly.from_json(json.dumps({"schema_version": float("nan")}))


if __name__ == "__main__":
    unittest.main()
