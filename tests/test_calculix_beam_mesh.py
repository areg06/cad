"""Geometry-only C3D20R mesh and load checks; no finite-element solve occurs."""

import copy
import math
import unittest
from dataclasses import replace

from aeroworkbench.adapters.calculix_beam_mesh import (
    generate_mesh,
    mesh_from_dict,
    verify_mesh,
)
from aeroworkbench.domain.structures import RectangularBeam, resultants


class BeamMeshTests(unittest.TestCase):
    def setUp(self):
        self.beam = RectangularBeam(1, 0.02, 0.02)
        self.small = generate_mesh(self.beam, (2, 1, 1))

    def test_three_registered_geometries_share_shape_and_verified_groups(self):
        for divisions, nodes, cells, face in (
            ((10, 1, 1), 128, 10, 8),
            ((20, 2, 2), 621, 80, 21),
            ((40, 4, 4), 3665, 640, 65),
        ):
            with self.subTest(divisions=divisions):
                mesh = generate_mesh(self.beam, divisions)
                report = verify_mesh(mesh, self.beam)
                self.assertEqual((report["nodes"], report["elements"]), (nodes, cells))
                self.assertEqual((len(mesh.fixed), len(mesh.tip)), (face, face))
                self.assertAlmostEqual(report["volume_m3"], 0.0004, delta=1e-15)
                self.assertGreater(report["positive_constant_Jacobian_m3"], 0)
                self.assertEqual(mesh_from_dict(mesh.to_dict(), self.beam), mesh)
                forces = [
                    (mesh.nodes[node - 1], (0, 0, -weight))
                    for node, weight in mesh.tip_weights
                ]
                force = resultants(forces)
                for actual, expected in zip(force["force_N"], (0, 0, -1)):
                    self.assertAlmostEqual(actual, expected, delta=1e-14)
                for actual, expected in zip(force["moment_N_m"], (0, 1, 0)):
                    self.assertAlmostEqual(actual, expected, delta=1e-14)

    def test_face_weights_match_independent_quadrature_of_quadratic_basis(self):
        # Integrate face8 basis over [-1,1]^2, normalized by its area4.
        g = 1 / math.sqrt(3)
        integrated = [0.0] * 8
        for x in (-g, g):
            for y in (-g, g):
                corner = [
                    (1 + a * x) * (1 + b * y) * (a * x + b * y - 1) / 4
                    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
                edge = [
                    (1 - x * x) * (1 - y) / 2,
                    (1 + x) * (1 - y * y) / 2,
                    (1 - x * x) * (1 + y) / 2,
                    (1 - x) * (1 - y * y) / 2,
                ]
                for i, value in enumerate(corner + edge):
                    integrated[i] += value / 4
        actual = sorted(weight for _, weight in self.small.tip_weights)
        for a, b in zip(actual, sorted(integrated)):
            self.assertAlmostEqual(a, b, delta=1e-15)
        self.assertEqual(sum(weight < 0 for weight in actual), 4)

    def test_gauss3_and4_are_not_corner3_and4(self):
        p3, p4 = self.small.gauss_point(1, 3), self.small.gauss_point(1, 4)
        self.assertLess(p3[0], p4[0])
        self.assertEqual(p3[1:], p4[1:])
        cell = self.small.elements[0]
        self.assertGreater(
            self.small.nodes[cell[2] - 1][0], self.small.nodes[cell[3] - 1][0]
        )

    def test_moved_midnode_wrong_order_or_wrong_boundary_cannot_pass_counts(self):
        mesh = self.small
        changed = list(mesh.nodes)
        node = mesh.elements[0][8] - 1
        x, y, z = changed[node]
        changed[node] = (x, y + 1e-7, z)
        bad_cell = list(mesh.elements[0])
        bad_cell[2], bad_cell[3] = bad_cell[3], bad_cell[2]
        for wrong in (
            replace(mesh, nodes=tuple(changed)),
            replace(mesh, elements=(tuple(bad_cell), *mesh.elements[1:])),
            replace(mesh, fixed=mesh.fixed[:-1]),
            replace(mesh, tip=mesh.tip + mesh.fixed[:1]),
            replace(mesh, tip_weights=tuple((n, abs(w)) for n, w in mesh.tip_weights)),
        ):
            with self.subTest(wrong=wrong.divisions), self.assertRaises(ValueError):
                verify_mesh(wrong, self.beam)

    def test_malformed_or_boolean_identifiers_and_units_are_refused(self):
        for mutation in ("empty_row", "bool_id", "bool_group", "units", "schema"):
            raw = copy.deepcopy(self.small.to_dict())
            if mutation == "empty_row":
                raw["nodes"][0] = []
            elif mutation == "bool_id":
                raw["nodes"][0][0] = True
            elif mutation == "bool_group":
                raw["groups"]["FIXED"][0] = True
            elif mutation == "units":
                raw["length_unit"] = "mm"
            else:
                raw["schema_version"] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                mesh_from_dict(raw, self.beam)


if __name__ == "__main__":
    unittest.main()
