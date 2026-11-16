"""SYNTHETIC hollow-box import fixtures; no CAD/mesher/solver execution.

The closed inner box stands in for source measurements solely to exercise the
portable contract. It is not an aviation mesh or boundary-layer demonstration.
"""

import hashlib
import itertools
import json
import unittest
from dataclasses import asdict, replace

from aeroworkbench.adapters.fluid_import import inspect_import
from aeroworkbench.domain.jobs import GeometryStamp
from aeroworkbench.domain.meshing import CFD_FRAME, SlipMeshSettings, SurfaceSnapshot


def synthetic_source():
    return SurfaceSnapshot(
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
        1234,
        (-100.0, -100.0, -100.0, 100.0, 100.0, 100.0),
        (0.0, 0.0, 0.0),
        8_000_000.0,
        240_000.0,
        6,
        12,
        200.0,
        200.0,
        (
            ("a", (-0.1, -0.1, -0.1)),
            ("b", (0.1, 0.1, 0.1)),
            ("c", (0.1, -0.1, -0.1)),
            ("d", (-0.1, 0.1, 0.1)),
        ),
    )


def _det(a, b, c, d):
    u = tuple(x - y for x, y in zip(b, a))
    v = tuple(x - y for x, y in zip(c, a))
    w = tuple(x - y for x, y in zip(d, a))
    return (
        u[0] * (v[1] * w[2] - v[2] * w[1])
        - u[1] * (v[0] * w[2] - v[2] * w[0])
        + u[2] * (v[0] * w[1] - v[1] * w[0])
    )


def _positive(nodes, points):
    if _det(*(points[i] for i in nodes)) < 0:
        nodes = (nodes[1], nodes[0], *nodes[2:])
    return tuple(nodes)


def hollow_box(*, prisms=False, pyramids=False):
    """Structured bricks minus one inner brick, independently triangulated.

    Boundary faces come from brick neighbors, not the production reader's face
    table. Every exterior triangle/quad has a known outer/cavity classification.
    """
    axes = (
        (-1.1, -0.6, -0.1, 0.1, 2.1),
        (-1.1, -0.6, -0.1, 0.1, 1.1),
        (-1.1, -0.6, -0.1, 0.1, 1.1),
    )
    indices = list(itertools.product(range(5), repeat=3))
    ids = {index: i for i, index in enumerate(indices)}
    points = [tuple(axes[d][index[d]] for d in range(3)) for index in indices]
    void = (2, 2, 2)
    cells = []
    markers = {"wall": [], "farfield": []}
    for base in itertools.product(range(4), repeat=3):
        if base == void:
            continue
        if pyramids:
            center = len(points)
            points.append(
                tuple((axes[d][base[d]] + axes[d][base[d] + 1]) / 2 for d in range(3))
            )
            for d in range(3):
                others = [axis for axis in range(3) if axis != d]
                for end in (0, 1):
                    corners = []
                    for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        vertex = list(base)
                        vertex[d] += end
                        vertex[others[0]] += du
                        vertex[others[1]] += dv
                        corners.append(ids[tuple(vertex)])
                    if (
                        _det(
                            points[corners[0]],
                            points[corners[1]],
                            points[corners[3]],
                            points[center],
                        )
                        < 0
                    ):
                        corners.reverse()
                    cells.append((14, (*corners, center)))
        elif prisms:
            i, j, k = base
            for triangle in (
                ((i, j), (i + 1, j), (i + 1, j + 1)),
                ((i, j), (i + 1, j + 1), (i, j + 1)),
            ):
                nodes = tuple(ids[(x, y, z)] for z in (k, k + 1) for x, y in triangle)
                cells.append((13, nodes))
        else:
            for permutation in itertools.permutations(range(3)):
                vertex = list(base)
                nodes = [ids[tuple(vertex)]]
                for d in permutation:
                    vertex[d] += 1
                    nodes.append(ids[tuple(vertex)])
                cells.append((10, _positive(nodes, points)))
        # Geometric brick boundary against outside box or removed cavity.
        for d in range(3):
            others = [axis for axis in range(3) if axis != d]
            for end in (0, 1):
                neighbor = list(base)
                neighbor[d] += 1 if end else -1
                if tuple(neighbor) != void and all(0 <= v < 4 for v in neighbor):
                    continue
                region = "wall" if tuple(neighbor) == void else "farfield"
                corner = list(base)
                corner[d] += end
                quad = []
                for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    vertex = corner.copy()
                    vertex[others[0]] += du
                    vertex[others[1]] += dv
                    quad.append(ids[tuple(vertex)])
                # Raw boundary winding may be opposite; the reader diagnoses it.
                if pyramids or (prisms and d != 2):
                    markers[region].append((9, tuple(quad)))
                else:
                    markers[region].extend(
                        (
                            (5, (quad[0], quad[1], quad[2])),
                            (5, (quad[0], quad[2], quad[3])),
                        )
                    )
    return points, cells, markers


def mesh_text(points, cells, markers):
    lines = ["NDIME= 3", f"NELEM= {len(cells)}"]
    lines += [
        f"{kind} {' '.join(map(str, nodes))} {i}"
        for i, (kind, nodes) in enumerate(cells)
    ]
    lines += [f"NPOIN= {len(points)}"]
    lines += [
        f"{' '.join(format(v, '.16g') for v in p)} {i}" for i, p in enumerate(points)
    ]
    lines += ["NMARK= 2"]
    for name in ("wall", "farfield"):
        lines += [f"MARKER_TAG= {name}", f"MARKER_ELEMS= {len(markers[name])}"]
        lines += [
            f"{kind} {' '.join(map(str, nodes))} " for kind, nodes in markers[name]
        ]
    return ("\n".join(lines) + "\n").encode()


def metadata_for(raw, source):
    return {
        "schema_version": 1,
        "mesh_sha256": hashlib.sha256(raw).hexdigest(),
        "source_geometry": asdict(source.geometry),
        "component_id": source.component_id,
        "source_brep_sha256": source.brep_sha256,
        "frame": CFD_FRAME,
        "length_unit": "m",
        "regions": ["wall", "farfield"],
        "wall_treatment": "inviscid_slip",
    }


def checks(report):
    return {row["name"]: row for row in report["geometric_checks"]}


class FluidImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = synthetic_source()
        cls.plan = SlipMeshSettings(8).plan(cls.source)
        cls.points, cls.cells, cls.markers = hollow_box()
        cls.raw = mesh_text(cls.points, cls.cells, cls.markers)

    def inspect(self, raw=None, source=None, plan=None, metadata=None):
        raw = self.raw if raw is None else raw
        source = self.source if source is None else source
        return inspect_import(
            raw,
            metadata or metadata_for(raw, source),
            source,
            self.plan if plan is None else plan,
        )

    def test_synthetic_hollow_box_pass_is_geometric_read_only_and_snapshot_scoped(self):
        metadata = metadata_for(self.raw, self.source)
        plan = json.loads(json.dumps(self.plan))
        before = json.dumps({"metadata": metadata, "plan": plan}, sort_keys=True)
        report = self.inspect(metadata=metadata, plan=plan)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["usable_for_bounded_euler_geometry"])
        self.assertEqual(report["independent_mesh"]["cells"], 378)
        self.assertEqual(report["independent_mesh"]["points"], 125)
        self.assertAlmostEqual(report["independent_mesh"]["total_volume"], 15.48)
        self.assertAlmostEqual(report["actual_wall_geometry"]["area_m2"], 0.24)
        self.assertEqual(report["native_execution"], "not_performed")
        self.assertEqual(report["physical_validation"], "not_validated")
        self.assertEqual(
            report["source_binding"]["live_CAD_observation"], "not_performed"
        )
        self.assertIn("snapshot only", report["source_binding"]["applicability"])
        self.assertIsNone(report["y_plus_target"])
        self.assertEqual(report["viscous_boundary_layer_validation"], "not_established")
        self.assertEqual(
            json.dumps({"metadata": metadata, "plan": plan}, sort_keys=True), before
        )
        self.assertEqual(report["acceptance_policy"], plan)
        self.assertIn("not_observed", report["external_generator_settings"])
        json.dumps(report, allow_nan=False)

    def test_metadata_rejects_hash_source_units_frames_and_unknown_claims(self):
        valid = metadata_for(self.raw, self.source)
        changes = (
            {"schema_version": True},
            {"schema_version": 1.0},
            {"schema_version": 2},
            {"mesh_sha256": "c" * 64},
            {"source_brep_sha256": "c" * 64},
            {"component_id": "44444444-4444-4444-8444-444444444444"},
            {"frame": "cad_flu"},
            {"length_unit": "mm"},
            {"regions": ["wall", "farfield", "symmetry"]},
            {"regions": ["wall", "wall"]},
            {"regions": ("wall", "farfield")},
            {"wall_treatment": "no_slip"},
            {"physical_validation": "validated"},
        )
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.inspect(metadata={**valid, **change})
        for field, value in (
            ("sha256", "c" * 64),
            ("frame", "cad_flu"),
            ("revision_id", "44444444-4444-4444-8444-444444444444"),
        ):
            altered = {
                **valid,
                "source_geometry": {**valid["source_geometry"], field: value},
            }
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.inspect(metadata=altered)
        missing = valid.copy()
        del missing["source_brep_sha256"]
        with self.assertRaises(ValueError):
            self.inspect(metadata=missing)

    def test_weakened_or_unrelated_acceptance_plan_is_rejected(self):
        for change in (
            {"min_tet_mean_ratio": 0.00001},
            {"min_surface_triangle_quality": 0.0},
            {"geometry_relative_tolerance": 0.1},
            {"bounds_tolerance_m": 0.1},
            {"max_cells": 80001},
            {"max_nodes": 30001},
            {"model": "RANS"},
            {"wall_size_m": 0.1},
            {"y_plus_target": 1},
            {"unexpected": True},
            {"threads": True},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.inspect(plan={**self.plan, **change})
        fine = SlipMeshSettings(16).plan(self.source)
        self.assertEqual(self.inspect(plan=fine)["status"], "PASS")

    def test_nonplanar_farfield_face_fails_even_when_global_bounds_and_volume_pass(
        self,
    ):
        points = list(self.points)
        node = points.index((-1.1, -0.6, -0.6))
        points[node] = (-1.1 + 1e-5, -0.6, -0.6)
        raw = mesh_text(points, self.cells, self.markers)
        report = self.inspect(raw=raw)
        by_name = checks(report)
        self.assertEqual(by_name["fluid_bounds_m"]["status"], "PASS")
        self.assertEqual(
            by_name["fluid_volume_matches_box_minus_source"]["status"], "PASS"
        )
        self.assertEqual(by_name["every_farfield_face_on_box_plane"]["status"], "FAIL")
        self.assertGreater(
            by_name["every_farfield_face_on_box_plane"]["observed"]["unmatched_faces"],
            0,
        )
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["usable_for_bounded_euler_geometry"])

    def test_wrong_declared_source_volume_is_reported_as_geometric_failure(self):
        source = replace(self.source, volume_mm3=4_000_000.0)
        report = self.inspect(source=source, plan=SlipMeshSettings(8).plan(source))
        self.assertEqual(
            checks(report)["fluid_volume_matches_box_minus_source"]["status"], "FAIL"
        )
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["usable_for_bounded_euler_geometry"])

    def test_tiny_exterior_face_near_two_planes_is_ambiguous_and_fails(self):
        points, cells = list(self.points), list(self.cells)
        markers = {name: list(faces) for name, faces in self.markers.items()}
        # Split a real exterior triangle without moving its geometry. A point
        # just inside its edge creates a tiny positive face within tolerance
        # of both x_min and y_min. This is ambiguity, not a missing plane.
        for face_index, (_, nodes) in enumerate(markers["farfield"]):
            if all(points[i][0] == -1.1 for i in nodes):
                edge = [i for i in nodes if points[i][1] == -1.1]
                if len(edge) == 2:
                    break
        else:
            self.fail("Synthetic fixture lacks the intended outer edge triangle")
        opposite = next(i for i in nodes if i not in edge)
        mid = [(points[edge[0]][d] + points[edge[1]][d]) / 2 for d in range(3)]
        points.append(
            tuple(
                (1 - 1e-7) * v + 1e-7 * points[opposite][d] for d, v in enumerate(mid)
            )
        )
        new = len(points) - 1
        cell_index = next(
            i
            for i, (_, cell_nodes) in enumerate(cells)
            if set(nodes) <= set(cell_nodes)
        )
        _, original = cells.pop(cell_index)
        apex = next(i for i in original if i not in nodes)
        new_faces = [(5, (a, b, new)) for a, b in zip(nodes, (*nodes[1:], nodes[0]))]
        cells.extend((10, _positive((*face, apex), points)) for _, face in new_faces)
        markers["farfield"][face_index : face_index + 1] = new_faces
        report = self.inspect(raw=mesh_text(points, cells, markers))
        by_name = checks(report)
        self.assertEqual(
            by_name["positive_connected_labeled_topology"]["status"], "PASS"
        )
        self.assertEqual(by_name["fluid_bounds_m"]["status"], "PASS")
        self.assertEqual(
            by_name["fluid_volume_matches_box_minus_source"]["status"], "PASS"
        )
        planes = by_name["every_farfield_face_on_box_plane"]
        self.assertEqual(planes["observed"]["unmatched_faces"], 0)
        self.assertGreater(planes["observed"]["multiple_planes_within_tolerance"], 0)
        self.assertEqual(planes["status"], "FAIL")
        self.assertFalse(report["usable_for_bounded_euler_geometry"])

    def test_low_tet_quality_stays_fail_with_unchanged_boundary_and_volume(self):
        points, cells = list(self.points), list(self.cells)
        kind, nodes = cells.pop(0)
        self.assertEqual(kind, 10)
        center = [sum(points[i][d] for i in nodes) / 4 for d in range(3)]
        first = points[nodes[0]]
        points.append(tuple((1 - 1e-7) * a + 1e-7 * b for a, b in zip(first, center)))
        new = len(points) - 1
        for face in itertools.combinations(nodes, 3):
            cells.append((10, _positive((*face, new), points)))
        report = self.inspect(raw=mesh_text(points, cells, self.markers))
        by_name = checks(report)
        self.assertEqual(by_name["tet_mean_ratio"]["status"], "FAIL")
        self.assertEqual(by_name["every_farfield_face_on_box_plane"]["status"], "PASS")
        self.assertEqual(
            by_name["fluid_volume_matches_box_minus_source"]["status"], "PASS"
        )
        self.assertEqual(report["acceptance_policy"]["min_tet_mean_ratio"], 0.01)
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["usable_for_bounded_euler_geometry"])

    def test_count_caps_are_enforced_below_reader_resource_bounds(self):
        policy = SlipMeshSettings(8, max_cells=100, max_nodes=100).plan(self.source)
        report = self.inspect(plan=policy)
        self.assertEqual(checks(report)["cell_count_cap"]["status"], "FAIL")
        self.assertEqual(checks(report)["node_count_cap"]["status"], "FAIL")
        self.assertEqual(report["status"], "FAIL")

    def test_synthetic_prisms_are_ingested_but_not_promoted_or_called_layers(self):
        raw = mesh_text(*hollow_box(prisms=True))
        report = self.inspect(raw=raw)
        self.assertEqual(report["independent_mesh"]["cells_by_type"], {"13": 126})
        self.assertEqual(
            checks(report)["positive_connected_labeled_topology"]["status"], "PASS"
        )
        self.assertEqual(
            checks(report)["registered_cell_shape_quality_policy"]["status"], "FAIL"
        )
        self.assertTrue(report["contains_prisms"])
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["usable_for_bounded_euler_geometry"])
        self.assertIsNone(report["y_plus_target"])
        self.assertEqual(report["viscous_boundary_layer_validation"], "not_established")

    def test_synthetic_pyramid_parser_support_does_not_expand_tet_import_approval(self):
        raw = mesh_text(*hollow_box(pyramids=True))
        report = self.inspect(raw=raw)
        self.assertEqual(report["independent_mesh"]["cells_by_type"], {"14": 378})
        self.assertEqual(
            checks(report)["positive_connected_labeled_topology"]["status"], "PASS"
        )
        self.assertEqual(
            checks(report)["registered_cell_shape_quality_policy"]["status"], "FAIL"
        )
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["usable_for_bounded_euler_geometry"])

    def test_invalid_topology_is_rejected_before_any_approval_report(self):
        raw = self.raw.replace(b"10 0 25 30 31 0", b"10 0 25 30 30 0", 1)
        self.assertNotEqual(raw, self.raw)
        with self.assertRaises(ValueError):
            self.inspect(raw=raw)
        with self.assertRaises(ValueError):
            inspect_import(
                self.raw,
                metadata_for(self.raw, self.source),
                self.source.to_dict(),
                self.plan,
            )


if __name__ == "__main__":
    unittest.main()
