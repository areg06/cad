"""Display math, logical identities and boundary checks; native geometry is separate."""

import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from aeroworkbench.commands.engine_display import (
    CreateEngineDisplay,
    ExportStaticDisplayCasing,
    UpdateEngineDisplay,
)
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.domain.assembly import (
    AircraftAssembly,
    MassInput,
    PartDefinition,
    PrimitiveSubmodel,
    component_bounds_mm,
    mass_balance,
)
from aeroworkbench.domain.engine_display import (
    NOTICE,
    EngineDisplayParameters,
    display_assembly,
    verify_display_pattern,
)
from aeroworkbench.domain.frames import Transform
from aeroworkbench.domain.validation import new_id


class StaticDisplayTests(unittest.TestCase):
    def test_static_export_rejects_exports_symlink_before_creating_child(self):
        from aeroworkbench.adapters.freecad.engine_display import (
            static_display_export_root,
        )

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            project = folder / "project"
            outside = folder / "outside"
            project.mkdir()
            outside.mkdir()
            native = project / "source.FCStd"
            native.write_bytes(b"SYNTHETIC no CAD")
            (project / "exports").symlink_to(outside, target_is_directory=True)
            doc = SimpleNamespace(FileName=str(native))
            with self.assertRaisesRegex(ValueError, "symlink"):
                static_display_export_root(doc, new_id(), folder / "runtime")
            self.assertEqual(list(outside.iterdir()), [])
            (project / "exports").unlink()
            result = static_display_export_root(doc, new_id(), folder / "runtime")
            self.assertEqual(result, (project / "exports/static-display").resolve())

    def test_cached_shape_cannot_hide_an_owned_recipe_error_SYNTHETIC(self):
        from aeroworkbench.adapters.freecad.assembly import _validate_sleeve

        children = [
            SimpleNamespace(TypeId=kind, State=[state])
            for kind, state in (
                ("App::FeaturePython", "Up-to-date"),
                ("Sketcher::SketchObject", "Error"),
                ("Part::Revolution", "Up-to-date"),
            )
        ]
        obj = SimpleNamespace(RecipeFeatures=children, Shape=Mock())
        with self.assertRaisesRegex(ValueError, "dependency reports"):
            _validate_sleeve(obj, None, None)
        obj.Shape.common.assert_not_called()

    def test_sleeve_has_independent_annular_volume_center_and_inertia(self):
        shape = PrimitiveSubmodel("sleeve", (100, 20, 10))
        self.assertAlmostEqual(shape.volume_m3, 30000 * math.pi * 1e-9, places=16)
        props = shape.mass_properties(1)
        self.assertEqual(props.center_m, (0.05, 0, 0))
        self.assertAlmostEqual(props.inertia_cg_kg_m2[0][0], 0.00025, places=15)
        self.assertAlmostEqual(props.inertia_cg_kg_m2[1][1], 0.0115 / 12, places=15)
        self.assertEqual(PrimitiveSubmodel.from_dict(shape.to_dict()), shape)
        part = PartDefinition(new_id(), "Mathematical annulus", shape)
        low, high = component_bounds_mm(part, Transform(pitch_deg=90))
        for a, b in zip((*low, *high), (-20, -20, -100, 20, 20, 0)):
            self.assertAlmostEqual(a, b, places=10)

    def test_sample_is_four_definitions_with_shared_vanes_and_missing_mass(self):
        model = display_assembly()
        self.assertEqual(len(model.parts), 4)
        self.assertEqual(len(model.instances), 11)
        self.assertEqual(
            [p.submodel.kind for p in model.parts],
            ["sleeve", "cylinder", "sleeve", "box"],
        )
        self.assertEqual(len({i.part_id for i in model.instances[3:]}), 1)
        self.assertEqual(mass_balance(model)["status"], "UNAVAILABLE")
        self.assertEqual(len(mass_balance(model)["missing"]), 11)
        self.assertIn("engine family UNRESOLVED", model.note)
        self.assertEqual(AircraftAssembly.from_json(model.to_json()), model)

    def test_independent_common_density_mass_and_symmetric_CG(self):
        model = display_assembly()
        model = replace(
            model,
            parts=tuple(
                replace(
                    p,
                    mass=MassInput(
                        "density",
                        1000,
                        "Chosen mathematical verification density; "
                        "not a measured material",
                    ),
                )
                for p in model.parts
            ),
        )
        result = mass_balance(model)
        expected = (5797 * math.pi + 1632) * 1e-6
        self.assertEqual(result["status"], "COMPLETE_ASSUMPTIONS")
        self.assertAlmostEqual(result["total_mass_kg"], expected, places=14)
        for actual, value in zip(result["center_of_gravity_m"], (0.02, 0, 0)):
            self.assertAlmostEqual(actual, value, places=14)
        mc, ms, mh, mv = (
            4960 * math.pi * 1e-6,
            630 * math.pi * 1e-6,
            207 * math.pi * 1e-6,
            1632e-6,
        )
        expected_ixx = (
            mc * 962e-6 + ms * 4.5e-6 + mh * 38.125e-6 + mv * (991 / 3 + 0.75) * 1e-6
        )
        self.assertAlmostEqual(
            result["inertia_about_CG_kg_m2"][0][0], expected_ixx, places=15
        )
        self.assertEqual(result["physical_validation"], "not_validated")

    def test_pattern_ordinals_survive_count_edits_without_aliasing_new_definitions(
        self,
    ):
        params = EngineDisplayParameters()
        first = display_assembly(params)
        second = display_assembly(replace(params, vane_count=10), first)
        self.assertEqual([p.id for p in first.parts], [p.id for p in second.parts])
        self.assertEqual(
            [i.id for i in first.instances], [i.id for i in second.instances[:11]]
        )
        self.assertEqual(len({i.id for i in second.instances}), 13)
        self.assertNotEqual(first.revision_id, second.revision_id)
        self.assertEqual(second.revision_number, 1)
        third = display_assembly(params, second)
        self.assertEqual(first.instances, third.instances)
        self.assertTrue(verify_display_pattern(second, replace(params, vane_count=10)))

    def test_dimension_updates_preserve_supplied_mass_and_instance_override(self):
        params = EngineDisplayParameters()
        model = display_assembly(params)
        provided = MassInput(
            "explicit_mass", 0.01, "Chosen verification component mass"
        )
        model = replace(
            model,
            parts=(replace(model.parts[0], mass=provided), *model.parts[1:]),
            instances=(
                replace(model.instances[0], mass_override=provided),
                *model.instances[1:],
            ),
        )
        edited = display_assembly(replace(params, casing_length_mm=42), model)
        self.assertEqual(edited.parts[0].mass, provided)
        self.assertEqual(edited.instances[0].mass_override, provided)

    def test_manual_pose_or_definition_edit_cannot_be_silently_regenerated(self):
        p = EngineDisplayParameters()
        model = display_assembly(p)
        edited = replace(
            model,
            instances=(
                replace(model.instances[0], transform=Transform((1, 0, 0))),
                *model.instances[1:],
            ),
        )
        with self.assertRaisesRegex(ValueError, "edited independently"):
            verify_display_pattern(edited, p)
        edited = replace(
            model,
            parts=(
                replace(
                    model.parts[0], submodel=PrimitiveSubmodel("sleeve", (45, 32, 30))
                ),
                *model.parts[1:],
            ),
        )
        with self.assertRaises(ValueError):
            verify_display_pattern(edited, p)

    def test_clearance_and_bounded_count_refusals_precede_native_geometry(self):
        p = EngineDisplayParameters()
        for values in (
            {"shaft_radius_mm": 3.4},
            {"casing_wall_mm": 0.5},
            {"hub_bore_mm": 7.5},
            {"vane_inner_radius_mm": 8.1},
            {"vane_radial_length_mm": 30},
            {"vane_width_mm": 20},
            {"rotor_x_mm": 0.1},
            {"shaft_length_mm": 42},
            {"vane_count": 17},
            {"vane_count": True},
            {"casing_radius_mm": float("nan")},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                replace(p, **values)
        for dims in ((100, 20, 20), (100, 20, 0), (100, 20, 19.95), (1001, 20, 10)):
            with self.subTest(dims=dims), self.assertRaises(ValueError):
                PrimitiveSubmodel("sleeve", dims)

    def test_default_pattern_wedge_radial_and_axial_clearance_proofs(self):
        p = EngineDisplayParameters()
        model = display_assembly(p)
        self.assertGreater(
            p.casing_radius_mm - p.casing_wall_mm - math.hypot(26, 1.5), 0.5
        )
        self.assertLess(math.atan2(1.5, 9), math.pi / 8)
        # Independent cardinal vane origin and radial center positions at quarter turn.
        first, third = model.instances[3], model.instances[5]
        self.assertEqual(first.transform.translation_mm, (18, 9, -1.5))
        for actual, expected in zip(third.transform.translation_mm, (18, 1.5, 9)):
            self.assertAlmostEqual(actual, expected, places=12)
        for i in model.instances[3:]:
            center = i.transform.apply((2, 8.5, 1.5))
            self.assertAlmostEqual(center[0], 20, places=12)
            self.assertAlmostEqual(math.hypot(center[1], center[2]), 17.5, places=12)

    def test_commands_reject_implicit_operating_fields_and_bad_revision(self):
        self.assertIn("non-operating", NOTICE)
        self.assertIsInstance(CreateEngineDisplay().parameters, EngineDisplayParameters)
        self.assertTrue(ExportStaticDisplayCasing().profile.demonstration)
        with self.assertRaises(ValueError):
            UpdateEngineDisplay()
        data = EngineDisplayParameters().to_dict()
        data["operating_RPM"] = 100
        with self.assertRaises(ValueError):
            EngineDisplayParameters.from_dict(data)

    def test_warning_pressure_stops_before_document_or_runtime_access_SYNTHETIC(self):
        from aeroworkbench.adapters.freecad.engine_display import FreeCADEngineDisplay

        backend = Mock()
        adapter = FreeCADEngineDisplay(backend)
        with patch(
            "aeroworkbench.adapters.freecad.engine_display._normal_pressure",
            side_effect=CommandFailure(
                ErrorCode.MEMORY_ADMISSION, "normal pressure required"
            ),
        ):
            with self.assertRaises(CommandFailure):
                adapter.create(CreateEngineDisplay())
        backend.runtime.assert_not_called()
        backend._document.assert_not_called()


if __name__ == "__main__":
    unittest.main()
