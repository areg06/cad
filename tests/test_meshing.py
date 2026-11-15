"""Portable meshing contracts, using explicitly SYNTHETIC source measurements.

No FreeCAD/Gmsh/SU2 engine runs or physical boundary-layer evidence are implied.
"""

import json
import math
import unittest
from dataclasses import FrozenInstanceError, asdict, replace

from aeroworkbench.domain.frames import Frame, convert_frame
from aeroworkbench.domain.jobs import GeometryStamp
from aeroworkbench.domain.meshing import (
    CFD_FRAME,
    SlipMeshSettings,
    SurfaceSnapshot,
    cad_mm_to_cfd_m,
    first_node_spacing,
)


def synthetic_source(**changes):
    source = SurfaceSnapshot(
        GeometryStamp(
            "11111111-1111-4111-8111-111111111111",
            "22222222-2222-4222-8222-222222222222",
            "a" * 64,
            "canonical_project_geometry",
            "mm",
            "aircraft_frd",
            "deg",
        ),
        "33333333-3333-4333-8333-333333333333",
        "b" * 64,
        12345,
        (-200.0, -500.0, -20.0, 0.0, 500.0, 20.0),
        (-75.0, 0.0, 0.0),
        2_000_000.0,
        400_000.0,
        322,
        720,
        0.18,
        200.0,
        (
            ("root_le", (0.0, 0.0, 0.0)),
            ("root_te", (0.2, 0.0, 0.0)),
            ("right_tip_le", (0.0, 0.5, 0.0)),
            ("left_tip_le", (0.0, -0.5, 0.0)),
        ),
    )
    return replace(source, **changes) if changes else source


def spacing(**changes):
    assumptions = {
        "y_plus": 1.0,
        "density_kg_m3": 1.225,
        "viscosity_Pa_s": 1.7894e-5,
        "speed_m_s": 30.0,
        "assumed_skin_friction": 0.005,
    }
    assumptions.update(changes)
    return first_node_spacing(**assumptions)


class MeshingDomainTests(unittest.TestCase):
    def test_cad_mm_conversion_is_proper_rotation_and_explicit_si_scale(self):
        # CAD axes are forward/left/up. Two sign changes preserve handedness;
        # applying this directly to aircraft FRD would retain down incorrectly.
        x = cad_mm_to_cfd_m((1000.0, 0.0, 0.0))
        y = cad_mm_to_cfd_m((0.0, 1000.0, 0.0))
        z = cad_mm_to_cfd_m((0.0, 0.0, 1000.0))
        self.assertEqual(
            (x, y, z), ((-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
        )
        cross = (
            x[1] * y[2] - x[2] * y[1],
            x[2] * y[0] - x[0] * y[2],
            x[0] * y[1] - x[1] * y[0],
        )
        self.assertEqual(cross, z)
        self.assertEqual(sum(a * b for a, b in zip(cross, z)), 1.0)
        point = (123.4, -567.8, 90.1)
        mapped = cad_mm_to_cfd_m(point)
        self.assertAlmostEqual(
            math.dist((0.0, 0.0, 0.0), mapped), math.dist((0.0, 0.0, 0.0), point) / 1000
        )
        aircraft = (1000.0, 2000.0, 3000.0)
        cad = convert_frame(aircraft, Frame.AIRCRAFT, Frame.CAD)
        self.assertEqual(cad_mm_to_cfd_m(cad), (-1.0, 2.0, -3.0))
        for invalid in (
            (math.nan, 0.0, 0.0),
            (0.0, math.inf, 0.0),
            (True, 0.0, 0.0),
            (0.0, 0.0),
            "1000,0,0",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                cad_mm_to_cfd_m(invalid)

    def test_asymmetric_bounding_box_reorders_extrema_after_rotation(self):
        bounds = (-250.0, -700.0, -40.0, 20.0, 300.0, 30.0)
        source = synthetic_source(
            bounds_cad_mm=bounds,
            center_cad_mm=(-100.0, -100.0, -5.0),
            landmarks=(
                ("minimum", cad_mm_to_cfd_m(bounds[:3])),
                ("maximum", cad_mm_to_cfd_m(bounds[3:])),
                ("root_le", (0.0, 0.0, 0.0)),
                ("root_te", (0.2, 0.0, 0.0)),
            ),
        )
        target = source.bounds_cfd_m
        self.assertEqual(target, (-0.02, -0.3, -0.04, 0.25, 0.7, 0.03))
        for x in (bounds[0], bounds[3]):
            for y in (bounds[1], bounds[4]):
                for z in (bounds[2], bounds[5]):
                    for d, value in enumerate(cad_mm_to_cfd_m((x, y, z))):
                        self.assertLessEqual(target[d], value)
                        self.assertLessEqual(value, target[d + 3])
        original_box_volume = math.prod(b - a for a, b in zip(bounds[:3], bounds[3:]))
        mapped_box_volume = math.prod(b - a for a, b in zip(target[:3], target[3:]))
        self.assertAlmostEqual(mapped_box_volume, original_box_volume * 1e-9)

    def test_surface_json_roundtrip_preserves_identity_and_is_immutable(self):
        source = synthetic_source()
        document = json.loads(json.dumps(source.to_dict(), allow_nan=False))
        recovered = SurfaceSnapshot.from_dict(document)
        self.assertEqual(recovered, source)
        self.assertEqual(recovered.geometry.sha256, "a" * 64)
        self.assertEqual(recovered.brep_sha256, "b" * 64)
        self.assertEqual(recovered.landmarks, source.landmarks)
        self.assertEqual(document["source_frame"], "cad_flu")
        self.assertEqual(document["source_length_unit"], "mm")
        self.assertEqual(document["target_frame"], CFD_FRAME)
        self.assertEqual(document["target_length_unit"], "m")
        self.assertEqual(document["landmark_frame"], CFD_FRAME)
        self.assertEqual(document["landmark_length_unit"], "m")
        document["bounds_cad_mm"][0] = -999
        document["landmarks"][0][1][0] = 100
        document["geometry"]["sha256"] = "c" * 64
        self.assertEqual(source.bounds_cad_mm[0], -200.0)
        self.assertEqual(source.landmarks[0][1][0], 0.0)
        self.assertEqual(source.geometry.sha256, "a" * 64)
        with self.assertRaises(FrozenInstanceError):
            source.root_chord_mm = 400

    def test_surface_rejects_changed_units_frames_identity_and_unknown_fields(self):
        source = synthetic_source()
        for field, value in (
            ("source_frame", "aircraft_frd"),
            ("source_length_unit", "m"),
            ("target_frame", "cad_flu"),
            ("target_length_unit", "mm"),
            ("landmark_frame", "cad_flu"),
            ("landmark_length_unit", "mm"),
        ):
            document = json.loads(json.dumps(source.to_dict()))
            document[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                SurfaceSnapshot.from_dict(document)
        for changes in (
            {"length_unit": "m"},
            {"frame": "cad_flu"},
            {"angle_unit": "rad"},
            {"representation": "brep"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(source, geometry=replace(source.geometry, **changes))
        for change in ({"extra": 1}, {"source_frame": None}):
            document = json.loads(json.dumps(source.to_dict()))
            document.update(change)
            with self.assertRaises(ValueError):
                SurfaceSnapshot.from_dict(document)
        document = source.to_dict()
        del document["source_length_unit"]
        with self.assertRaises(ValueError):
            SurfaceSnapshot.from_dict(document)

    def test_small_source_geometry_counts_sizes_and_numeric_bounds_are_enforced(self):
        invalid = (
            {"brep_bytes": 0},
            {"brep_bytes": 4 * 1024 * 1024 + 1},
            {"bounds_cad_mm": (-200.0, -500.0, -20.0, -200.0, 500.0, 20.0)},
            {"bounds_cad_mm": (-5000.01, -500.0, -20.0, 0.0, 500.0, 20.0)},
            {"bounds_cad_mm": (-200.0, -500.0, -20.0, 0.0, 500.0, math.inf)},
            {"bounds_cad_mm": [-200.0, -500.0, -20.0, 0.0, 500.0, 20.0]},
            {"volume_mm3": 0.0},
            {"area_mm2": -1.0},
            {"min_edge_mm": 1e-8},
            {"face_count": 3},
            {"face_count": 513},
            {"edge_count": 5},
            {"edge_count": 2049},
            {"root_chord_mm": 9.99},
            {"root_chord_mm": 1000.01},
            {"face_count": True},
            {"root_chord_mm": "200 mm"},
            {"center_cad_mm": (math.nan, 0.0, 0.0)},
            {"landmarks": synthetic_source().landmarks[:3]},
            {"landmarks": (("same", (0.0, 0.0, 0.0)),) * 4},
            {"landmarks": (("bad name", (0.0, 0.0, 0.0)),) * 4},
            {"component_id": "not-a-uuid"},
            {"brep_sha256": "not-a-hash"},
        )
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                synthetic_source(**changes)
        accepted = synthetic_source(
            bounds_cad_mm=(-5000.0, -500.0, -20.0, 0.0, 500.0, 20.0),
            face_count=512,
            edge_count=2048,
            brep_bytes=4 * 1024 * 1024,
        )
        self.assertEqual(accepted.bounds_cad_mm[3] - accepted.bounds_cad_mm[0], 5000.0)

    def test_synthetic_surface_measurements_must_be_self_consistent(self):
        source = synthetic_source()
        bbox_volume = 200.0 * 1000.0 * 40.0
        diagonal = math.sqrt(200.0**2 + 1000.0**2 + 40.0**2)
        bad_landmarks = (("outside", (-1e-7, 0.0, 0.0)), *source.landmarks[1:])
        for changes in (
            {"center_cad_mm": (1e-4, 0.0, 0.0)},
            {"volume_mm3": bbox_volume * (1 + 2e-6)},
            {"min_edge_mm": diagonal * (1 + 2e-6)},
            {"landmarks": bad_landmarks},
            {"bounds_cad_mm": (-100000.001, -500.0, -20.0, -99800.0, 500.0, 20.0)},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(source, **changes)
        # Each independently documented tolerance admits only its small margin.
        accepted = replace(
            source,
            center_cad_mm=(0.5e-6, 0.0, 0.0),
            volume_mm3=bbox_volume * (1 + 0.5e-6),
            min_edge_mm=diagonal * (1 + 0.5e-6),
            landmarks=(("near_minimum", (-0.5e-9, 0.0, 0.0)), *source.landmarks[1:]),
        )
        self.assertEqual(accepted.landmarks[0][1][0], -0.5e-9)
        translated_bounds = (-100000.0, -500.0, -20.0, -99800.0, 500.0, 20.0)
        translated = replace(
            source,
            bounds_cad_mm=translated_bounds,
            center_cad_mm=(-99900.0, 0.0, 0.0),
            landmarks=(
                ("a", (99.8, -0.5, -0.02)),
                ("b", (100.0, 0.5, 0.02)),
                ("c", (99.8, 0.0, 0.0)),
                ("d", (100.0, 0.0, 0.0)),
            ),
        )
        self.assertEqual(translated.bounds_cfd_m[3], 100.0)

    def test_coarse_and_fine_plans_keep_slip_geometry_targets_separate_from_yplus(self):
        source = synthetic_source()
        coarse, fine = SlipMeshSettings(8), SlipMeshSettings(16)
        plan = coarse.plan(source)
        self.assertEqual(plan["model"], "Euler")
        self.assertEqual(plan["wall_treatment"], "inviscid_slip")
        self.assertIsNone(plan["y_plus_target"])
        self.assertIn("no viscous layer claim", plan["boundary_layer"])
        self.assertAlmostEqual(plan["wall_size_m"], 0.025)
        self.assertAlmostEqual(fine.plan(source)["wall_size_m"], 0.0125)
        self.assertEqual(plan["wall_size_m"], 2 * fine.plan(source)["wall_size_m"])
        self.assertAlmostEqual(plan["far_size_m"], 0.4)
        self.assertEqual(plan["farfield_bounds_m"], [-1.0, -1.5, -1.02, 2.2, 1.5, 1.02])
        self.assertEqual(
            plan["stable_regions"],
            {"fluid": [3, 1], "wall": [2, 11], "farfield": [2, 12]},
        )
        self.assertEqual((plan["threads"], plan["element_order"]), (1, 1))
        self.assertEqual(plan["max_cells"], 80000)
        self.assertEqual(plan["max_nodes"], 30000)
        plan["stable_regions"]["wall"][1] = 999
        plan["farfield_bounds_m"][0] = -999
        self.assertEqual(coarse.plan(source)["stable_regions"]["wall"][1], 11)
        self.assertEqual(coarse.plan(source)["farfield_bounds_m"][0], -1.0)
        self.assertEqual(SlipMeshSettings(**json.loads(json.dumps(asdict(fine)))), fine)
        with self.assertRaises(FrozenInstanceError):
            coarse.chord_divisions = 16
        for values in (
            (7, 80000, 30000),
            (9, 80000, 30000),
            (17, 80000, 30000),
            (True, 80000, 30000),
            (8, 80001, 30000),
            (8, 80000, 30001),
            (8, 99, 30000),
            (8, 80000, 99),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                SlipMeshSettings(*values)
        with self.assertRaises(ValueError):
            coarse.plan(source.to_dict())

    def test_explicit_cf_spacing_is_first_node_distance_with_no_centroid_factor(self):
        # SYNTHETIC planning inputs: Cf is declared, not fitted or a new solver
        # model. u_tau=30*sqrt(.005/2)=1.5; y=mu/(rho*u_tau).
        expected = 9.738231292517005e-6
        self.assertAlmostEqual(spacing(), expected, places=18)
        self.assertNotAlmostEqual(spacing(), 2 * expected, places=12)
        for changes, multiplier in (
            ({"y_plus": 2.0}, 2.0),
            ({"viscosity_Pa_s": 2 * 1.7894e-5}, 2.0),
            ({"density_kg_m3": 2 * 1.225}, 0.5),
            ({"speed_m_s": 60.0}, 0.5),
            ({"assumed_skin_friction": 0.02}, 0.5),
        ):
            with self.subTest(changes=changes):
                self.assertAlmostEqual(
                    spacing(**changes), expected * multiplier, places=18
                )
        self.assertIsNone(SlipMeshSettings(8).plan(synthetic_source())["y_plus_target"])
        for field in (
            "y_plus",
            "density_kg_m3",
            "viscosity_Pa_s",
            "speed_m_s",
            "assumed_skin_friction",
        ):
            for value in (0.0, -1.0, True, math.nan, math.inf, "1"):
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    spacing(**{field: value})

    def test_explicit_spacing_rejects_overflow_and_underflow_results(self):
        for changes in (
            {"y_plus": 1e308, "viscosity_Pa_s": 1e308},
            {"density_kg_m3": 1e308, "speed_m_s": 1e308},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                spacing(**changes)


if __name__ == "__main__":
    unittest.main()
