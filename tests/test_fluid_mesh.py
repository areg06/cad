"""SYNTHETIC/injected first-order meshes only; no actual native meshing evidence."""

import hashlib
import math
import unittest
from dataclasses import FrozenInstanceError

from aeroworkbench.adapters.fluid_mesh import MAX_BYTES, parse_fluid_mesh

TET_POINTS = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
TET_FACES = ((5, (0, 2, 1)), (5, (0, 1, 3)), (5, (1, 2, 3)), (5, (2, 0, 3)))
PRISM_POINTS = TET_POINTS[:3] + ((0.0, 0.0, 1.0), (1.0, 0.0, 1.0), (0.0, 1.0, 1.0))
PRISM_FACES = (
    (5, (0, 2, 1)),
    (5, (3, 4, 5)),
    (9, (0, 1, 4, 3)),
    (9, (1, 2, 5, 4)),
    (9, (2, 0, 3, 5)),
)
PYRAMID_POINTS = (
    (0.0, 0.0, 0.0),
    (1.0, 0.0, 0.0),
    (1.0, 1.0, 0.0),
    (0.0, 1.0, 0.0),
    (0.5, 0.5, 1.0),
)
PYRAMID_FACES = (
    (9, (0, 3, 2, 1)),
    (5, (0, 1, 4)),
    (5, (1, 2, 4)),
    (5, (2, 3, 4)),
    (5, (3, 0, 4)),
)


def synthetic_mesh(points=TET_POINTS, cells=((10, (0, 1, 2, 3)),), markers=None):
    """Invented coordinates/topology in the release Gmsh SU2 writer's syntax."""
    if markers is None:
        markers = (("wall", TET_FACES[:1]), ("farfield", TET_FACES[1:]))
    lines = ["NDIME= 3", f"NELEM= {len(cells)}"]
    lines += [
        f"{kind} {' '.join(map(str, nodes))} {i}"
        for i, (kind, nodes) in enumerate(cells)
    ]
    lines += [f"NPOIN= {len(points)}"]
    lines += [
        f"{' '.join(format(x, '.16g') for x in point)} {i}"
        for i, point in enumerate(points)
    ]
    lines += [f"NMARK= {len(markers)}"]
    for name, faces in markers:
        lines += [f"MARKER_TAG= {name}", f"MARKER_ELEMS= {len(faces)}"]
        lines += [f"{kind} {' '.join(map(str, nodes))} " for kind, nodes in faces]
    return "\n".join(lines) + "\n"


def synthetic_prism(points=PRISM_POINTS, faces=PRISM_FACES):
    return synthetic_mesh(
        points, ((13, tuple(range(6))),), (("wall", faces[:1]), ("farfield", faces[1:]))
    )


def synthetic_pyramid(points=PYRAMID_POINTS):
    return synthetic_mesh(
        points,
        ((14, tuple(range(5))),),
        (("wall", PYRAMID_FACES[:1]), ("farfield", PYRAMID_FACES[1:])),
    )


class FluidMeshTests(unittest.TestCase):
    def test_pyramid_exact_volume_collapsed_apex_and_warped_base_flux(self):
        mesh = parse_fluid_mesh(synthetic_pyramid())
        self.assertAlmostEqual(mesh.cells[0].volume, 1 / 3)
        self.assertEqual(mesh.cells[0].min_jacobian, 0.0)
        self.assertEqual(mesh.wall_spacing[0].normal_heights, (1.0,))
        self.assertIn("apex", mesh.report()["jacobian_interpretation"])
        warped = PYRAMID_POINTS[:2] + ((1.0, 1.0, 0.2),) + PYRAMID_POINTS[3:]
        report = parse_fluid_mesh(synthetic_pyramid(warped)).report()
        self.assertAlmostEqual(report["total_volume"], 0.95 / 3)
        self.assertAlmostEqual(report["closure"]["boundary_volume"], 0.95 / 3)
        self.assertGreater(report["quality"]["min_pyramid_base_scaled_jacobian"], 0)

    def test_folded_pyramid_rejected_despite_positive_volume_and_gauss_samples(self):
        # F=.3-.4r-.4s+.8rs; four2x2Gauss samples are positive, but
        # corners(1,0)/(0,1) are negative. Mean F=.1 gives positive volume.
        g = (0.5 - math.sqrt(1 / 12), 0.5 + math.sqrt(1 / 12))
        for r in g:
            for s in g:
                self.assertGreater(0.3 - 0.4 * r - 0.4 * s + 0.8 * r * s, 0)
        folded = PYRAMID_POINTS[:2] + (
            (1.0, 1.0, 0.8),
            PYRAMID_POINTS[3],
            (0.5, 0.5, 0.3),
        )
        with self.assertRaisesRegex(ValueError, "nonpositive collapsed"):
            parse_fluid_mesh(synthetic_pyramid(folded))

    def test_explicit_uppercase_wall_marker_preserves_names_and_spacing(self):
        raw = synthetic_mesh(
            markers=(("WING", TET_FACES[:1]), ("FARFIELD", TET_FACES[1:]))
        )
        mesh = parse_fluid_mesh(
            raw, expected_markers=("WING", "FARFIELD"), wall_marker="WING"
        )
        self.assertEqual(set(mesh.markers), {"WING", "FARFIELD"})
        self.assertEqual(mesh.report()["wall_spacing"]["covered_faces"], 1)
        self.assertEqual(mesh.report()["wall_spacing"]["wall_marker"], "WING")
        with self.assertRaisesRegex(ValueError, "wall marker"):
            parse_fluid_mesh(raw, expected_markers=("WING", "FARFIELD"))

    def test_synthetic_tetra_exact_volume_closure_normals_and_node_spacing(self):
        raw = synthetic_mesh()
        mesh = parse_fluid_mesh(raw.encode())
        report = mesh.report()
        self.assertEqual(mesh.sha256, hashlib.sha256(raw.encode()).hexdigest())
        self.assertEqual(mesh.points, TET_POINTS)
        self.assertEqual(mesh.cells[0].kind, 10)
        self.assertEqual(mesh.cells[0].nodes, (0, 1, 2, 3))
        self.assertAlmostEqual(report["total_volume"], 1 / 6)
        self.assertAlmostEqual(report["closure"]["boundary_volume"], 1 / 6)
        self.assertLessEqual(
            report["closure"]["absolute_error"], report["closure"]["tolerance"]
        )
        self.assertEqual(report["cells_by_type"], {"10": 1})
        self.assertEqual(report["markers"]["wall"]["winding_aligned"], 1)
        self.assertEqual(report["markers"]["wall"]["area"], 0.5)
        self.assertEqual(
            report["markers"]["wall"]["outward_vector_area"], [0.0, 0.0, -0.5]
        )
        self.assertEqual(mesh.wall_spacing[0].offwall_node_ids, (3,))
        self.assertEqual(mesh.wall_spacing[0].normal_heights, (1.0,))
        self.assertEqual(report["wall_spacing"]["min_first_height"], 1.0)
        self.assertNotEqual(report["wall_spacing"]["min_first_height"], 0.25)
        self.assertGreater(report["quality"]["min_tet_mean_ratio"], 0.0)
        self.assertLessEqual(report["quality"]["min_tet_mean_ratio"], 1.0)
        self.assertIn("not_encoded", report["coordinate_unit"])
        self.assertIn("not SU2", report["wall_spacing"]["limits"])
        with self.assertRaises(TypeError):
            mesh.markers["wall"] = ()
        with self.assertRaises(FrozenInstanceError):
            mesh.cells[0].volume = 10.0
        report["total_volume"] = 999
        self.assertAlmostEqual(mesh.report()["total_volume"], 1 / 6)

    def test_synthetic_prism_analytic_jacobian_and_warped_quad_flux(self):
        mesh = parse_fluid_mesh(synthetic_prism())
        self.assertAlmostEqual(mesh.cells[0].volume, 0.5)
        self.assertAlmostEqual(mesh.cells[0].min_jacobian, 1.0)
        self.assertAlmostEqual(mesh.cells[0].quality, 1.0)
        self.assertEqual(mesh.wall_spacing[0].normal_heights, (1.0, 1.0, 1.0))
        self.assertEqual(mesh.report()["markers"]["farfield"]["quads"], 3)
        self.assertEqual(mesh.report()["quality"]["max_quad_warp_distance"], 0.0)
        # Analytic map: detJ=1+.2*s-.04*r*t, triangle-average r=s=1/3.
        # Integral over the reference prism is exactly .53, min detJ=.96.
        warped = PRISM_POINTS[:4] + ((1.0, 0.2, 1.0), (0.0, 1.0, 1.2))
        mesh = parse_fluid_mesh(synthetic_prism(warped))
        self.assertAlmostEqual(mesh.cells[0].volume, 0.53)
        self.assertAlmostEqual(mesh.cells[0].min_jacobian, 0.96)
        self.assertAlmostEqual(mesh.report()["closure"]["boundary_volume"], 0.53)
        self.assertGreater(mesh.report()["quality"]["max_quad_warp_distance"], 0.0)
        self.assertIn("approximate", mesh.report()["quality"]["quad_area"])

    def test_explicit_native_prism_ordering_is_fixed_not_adaptive_repair(self):
        # Same physical prism, nativeSU2 reference convention. Boundary node
        # names/coordinates are unchanged; only the volume-cell list differs.
        native = synthetic_prism().replace("13 0 1 2 3 4 5 0", "13 1 0 2 4 3 5 0")
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            parse_fluid_mesh(native)
        mesh = parse_fluid_mesh(native, prism_ordering="su2_native")
        self.assertEqual(mesh.cells[0].nodes, tuple(range(6)))
        self.assertAlmostEqual(mesh.cells[0].volume, 0.5)
        self.assertAlmostEqual(mesh.cells[0].min_jacobian, 1.0)
        self.assertEqual(mesh.sha256, hashlib.sha256(native.encode()).hexdigest())
        self.assertEqual(
            mesh.report()["prism_node_ordering"]["input_profile"], "su2_native"
        )
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            parse_fluid_mesh(synthetic_prism(), prism_ordering="su2_native")
        with self.assertRaisesRegex(ValueError, "ordering profile"):
            parse_fluid_mesh(native, prism_ordering="automatic_flip")

    def test_synthetic_hybrid_prism_tet_face_incidence_is_conforming(self):
        points = PRISM_POINTS + ((0.0, 0.0, 2.0),)
        cells = ((13, tuple(range(6))), (10, (3, 4, 5, 6)))
        boundary = (
            PRISM_FACES[:1]
            + PRISM_FACES[2:]
            + ((5, (3, 4, 6)), (5, (4, 5, 6)), (5, (5, 3, 6)))
        )
        raw = synthetic_mesh(
            points, cells, (("wall", boundary[:1]), ("farfield", boundary[1:]))
        )
        report = parse_fluid_mesh(raw).report()
        self.assertEqual(report["cells_by_type"], {"10": 1, "13": 1})
        self.assertAlmostEqual(report["total_volume"], 2 / 3)
        self.assertEqual(report["interior_faces"], 1)
        self.assertEqual(report["boundary_faces"], 7)
        self.assertEqual(report["connected_fluid_components"], 1)

    def test_synthetic_winding_is_diagnostic_and_expected_regions_are_explicit(self):
        reversed_wall = ((5, tuple(reversed(TET_FACES[0][1]))),)
        raw = synthetic_mesh(
            markers=(("wall", reversed_wall), ("farfield", TET_FACES[1:]))
        )
        report = parse_fluid_mesh(raw).report()
        self.assertEqual(report["markers"]["wall"]["winding_reversed"], 1)
        self.assertAlmostEqual(report["closure"]["boundary_volume"], 1 / 6)
        raw = synthetic_mesh(
            markers=(
                ("wall", TET_FACES[:1]),
                ("farfield", TET_FACES[1:3]),
                ("symmetry", TET_FACES[3:]),
            )
        )
        with self.assertRaisesRegex(ValueError, "Marker count"):
            parse_fluid_mesh(raw)
        report = parse_fluid_mesh(
            raw, expected_markers=("wall", "farfield", "symmetry")
        ).report()
        self.assertEqual(set(report["markers"]), {"wall", "farfield", "symmetry"})

    def test_synthetic_folded_prism_is_rejected_between_positive_sample_planes(self):
        # detJ=(1-4*t)*(1-3*t) is positive at t=0,.5,1, but negative
        # at its stationary point t=7/24. Six-corner or midplane-only tests miss it.
        for t in (0.0, 0.5, 1.0):
            self.assertGreater((1 - 4 * t) * (1 - 3 * t), 0)
        self.assertLess((1 - 4 * (7 / 24)) * (1 - 3 * (7 / 24)), 0)
        folded = PRISM_POINTS[:3] + (
            (0.0, 0.0, 1.0),
            (-3.0, 0.0, 1.0),
            (0.0, -2.0, 1.0),
        )
        with self.assertRaisesRegex(ValueError, "nonpositive.*Jacobian"):
            parse_fluid_mesh(synthetic_prism(folded))
        inverted = PRISM_POINTS[:3] + tuple((x, y, -z) for x, y, z in PRISM_POINTS[3:])
        with self.assertRaises(ValueError):
            parse_fluid_mesh(synthetic_prism(inverted))
        collapsed_midplane = PRISM_POINTS[:3] + (
            (0.0, 0.0, 1.0),
            (-1.0, 0.0, 1.0),
            (0.0, -1.0, 1.0),
        )
        with self.assertRaises(ValueError):
            parse_fluid_mesh(synthetic_prism(collapsed_midplane))

    def test_synthetic_invalid_ids_cells_numeric_values_and_resource_bounds(self):
        raw = synthetic_mesh()
        mutations = {
            "dimension": raw.replace("NDIME= 3", "NDIME= 2", 1),
            "unsupported hex": raw.replace("10 0 1 2 3 0", "12 0 1 2 3 0", 1),
            "high order": raw.replace("10 0 1 2 3 0", "24 0 1 2 3 0", 1),
            "cell ID": raw.replace("10 0 1 2 3 0", "10 0 1 2 3 1", 1),
            "duplicate node": raw.replace("10 0 1 2 3 0", "10 0 1 1 3 0", 1),
            "node outside": raw.replace("10 0 1 2 3 0", "10 0 1 2 4 0", 1),
            "negative tet": raw.replace("10 0 1 2 3 0", "10 0 2 1 3 0", 1),
            "point ID": raw.replace("0 0 0 0\n", "0 0 0 1\n", 1),
            "duplicate coordinate": raw.replace("1 0 0 1\n", "0 0 0 1\n", 1),
            "nonfinite": raw.replace("1 0 0 1\n", "nan 0 0 1\n", 1),
            "overflow": raw.replace("1 0 0 1\n", "1e999 0 0 1\n", 1),
            "python numeric": raw.replace("1 0 0 1\n", "1_0 0 0 1\n", 1),
            "cell bound": raw.replace("NELEM= 1", "NELEM= 150001", 1),
            "point bound": raw.replace("NPOIN= 4", "NPOIN= 50001", 1),
            "boundary bound": raw.replace("MARKER_ELEMS= 1", "MARKER_ELEMS= 60001", 1),
            "marker bound": raw.replace("NMARK= 2", "NMARK= 4", 1),
            "empty marker": raw.replace("MARKER_ELEMS= 1", "MARKER_ELEMS= 0", 1),
            "unknown marker": raw.replace("MARKER_TAG= wall", "MARKER_TAG= unknown", 1),
            "duplicate marker": raw.replace(
                "MARKER_TAG= farfield", "MARKER_TAG= wall", 1
            ),
            "truncated": raw.rsplit("\n", 3)[0],
            "extra section": raw + "NDIME=3\n",
            "nonascii": raw + "\u00e9",
            "control": raw + "\x00",
        }
        for name, bad in mutations.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                parse_fluid_mesh(bad)
        with self.assertRaises(ValueError):
            parse_fluid_mesh(b" " * (MAX_BYTES + 1))
        for expected in ((), ("wall", "wall"), ("bad name",), ("a", "b", "c", "d")):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                parse_fluid_mesh(raw, expected_markers=expected)

    def test_synthetic_boundary_coverage_duplicates_and_quad_order_are_strict(self):
        bad_markers = (
            (("wall", TET_FACES[:1]), ("farfield", TET_FACES[1:3])),
            (("wall", TET_FACES[:1]), ("farfield", TET_FACES)),
            (("wall", ((5, (0, 1, 1)),)), ("farfield", TET_FACES[1:])),
            (("wall", ((5, (0, 1, 4)),)), ("farfield", TET_FACES[1:])),
            (("wall", ((9, (0, 1, 2, 3)),)), ("farfield", TET_FACES[1:])),
        )
        for markers in bad_markers:
            with self.subTest(markers=markers), self.assertRaises(ValueError):
                parse_fluid_mesh(synthetic_mesh(markers=markers))
        bowtie = PRISM_FACES[:2] + ((9, (0, 4, 1, 3)),) + PRISM_FACES[3:]
        with self.assertRaisesRegex(ValueError, "quad ordering"):
            parse_fluid_mesh(synthetic_prism(faces=bowtie))

    def test_synthetic_disconnected_overlapping_nonmanifold_and_orphan_are_rejected(
        self,
    ):
        points = TET_POINTS + tuple((x + 3, y, z) for x, y, z in TET_POINTS)
        cells = ((10, (0, 1, 2, 3)), (10, (4, 5, 6, 7)))
        second = tuple((kind, tuple(i + 4 for i in face)) for kind, face in TET_FACES)
        markers = (("wall", TET_FACES[:1]), ("farfield", TET_FACES[1:] + second))
        with self.assertRaisesRegex(ValueError, "connected"):
            parse_fluid_mesh(synthetic_mesh(points, cells, markers))
        with self.assertRaisesRegex(ValueError, "orphan"):
            parse_fluid_mesh(synthetic_mesh(TET_POINTS + ((2.0, 2.0, 2.0),)))
        overlapping = TET_POINTS + ((0.2, 0.2, 2.0),)
        cells = ((10, (0, 1, 2, 3)), (10, (0, 1, 2, 4)))
        with self.assertRaisesRegex(ValueError, "opposite winding"):
            parse_fluid_mesh(synthetic_mesh(overlapping, cells))
        cells += ((10, (0, 1, 2, 5)),)
        with self.assertRaisesRegex(ValueError, "Nonmanifold"):
            parse_fluid_mesh(synthetic_mesh(overlapping + ((0.1, 0.1, 3.0),), cells))
        cells = ((10, (0, 1, 2, 3)), (10, (1, 2, 0, 3)))
        with self.assertRaisesRegex(ValueError, "Duplicate fluid cell"):
            parse_fluid_mesh(synthetic_mesh(TET_POINTS, cells))

    def test_synthetic_wall_with_no_offwall_vertex_is_reported_without_yplus_claim(
        self,
    ):
        # All four vertices lie on at least one wall face: there is no adjacent
        # offwall vertex even though the topological volume is positive.
        markers = (("wall", TET_FACES[:3]), ("farfield", TET_FACES[3:]))
        report = parse_fluid_mesh(synthetic_mesh(markers=markers)).report()
        self.assertEqual(report["wall_spacing"]["missing_faces"], 3)
        self.assertIsNone(report["wall_spacing"]["min_first_height"])
        self.assertIn("not", report["wall_spacing"]["limits"])
        self.assertTrue(math.isfinite(report["total_volume"]))


if __name__ == "__main__":
    unittest.main()
