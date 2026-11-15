"""Independent glTF axis/scale/winding checks using an asymmetric tetrahedron."""

import json
import math
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.blender import render_job
from aeroworkbench.adapters.gltf import camera_matrix, make_glb
from aeroworkbench.adapters.render_cache import KIND, prune
from aeroworkbench.domain.export_validation import check_mesh
from aeroworkbench.domain.rendering import (
    Appearance,
    RenderSettings,
    SavedCamera,
    cad_to_gltf,
    gltf_to_cad,
)
from aeroworkbench.domain.validation import new_id


class RenderSceneTests(unittest.TestCase):
    def test_missing_blender_diagnostic_and_derived_retention_preserve_foreign_files(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(ValueError, "Blender dependency unavailable"):
                render_job(root, root / "absent-blender")
            self.assertFalse(list(root.glob("*.png")))
            foreign = root / "user-notes"
            foreign.mkdir()
            (foreign / "important.txt").write_text("keep")
            jobs = []
            for _ in range(3):
                identifier = new_id()
                directory = root / identifier
                directory.mkdir()
                jobs.append(directory)
                (directory / "scene.json").write_text(
                    json.dumps({"kind": KIND, "job_id": identifier})
                )
            prune(root, current=jobs[0])
            self.assertTrue(jobs[0].exists())
            self.assertEqual(sum(p.exists() for p in jobs), 2)
            self.assertEqual((foreign / "important.txt").read_text(), "keep")
            protected = root / new_id()
            protected.mkdir()
            (protected / "scene.json").write_text(
                json.dumps({"kind": KIND, "job_id": protected.name})
            )
            (protected / "user-notes.txt").write_text("preserve user additions")
            prune(root, current=jobs[0])
            self.assertEqual(
                (protected / "user-notes.txt").read_text(), "preserve user additions"
            )

    def setUp(self):
        self.revision = new_id()
        self.vertices = ((7, 13, 29), (107, 13, 29), (7, 33, 29), (7, 13, 39))
        self.faces = ((0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3))
        self.part = {
            "id": new_id(),
            "label": "Asymmetric tetrahedron",
            "vertices_mm": self.vertices,
            "triangles": self.faces,
            "brep_sha256": "a" * 64,
            "native_bounds_mm": ((7, 13, 29), (107, 33, 39)),
            "native_volume_mm3": 100 * 20 * 10 / 6,
        }

    def test_glb_standard_chunks_decode_to_known_asymmetric_source_mm(self):
        raw, proof = make_glb(
            [self.part], self.revision, SavedCamera(), RenderSettings()
        )
        magic, version, length = struct.unpack_from("<4sII", raw)
        self.assertEqual((magic, version, length), (b"glTF", 2, len(raw)))
        json_length, kind = struct.unpack_from("<I4s", raw, 12)
        self.assertEqual(kind, b"JSON")
        gltf = json.loads(raw[20 : 20 + json_length])
        size, kind = struct.unpack_from("<I4s", raw, 20 + json_length)
        self.assertEqual(kind, b"BIN\0")
        data = raw[28 + json_length :]
        self.assertEqual(len(data), size)
        self.assertEqual(gltf["asset"]["extras"]["geometry_revision_id"], self.revision)
        primitive = gltf["meshes"][0]["primitives"][0]
        accessor = gltf["accessors"][primitive["attributes"]["POSITION"]]
        view = gltf["bufferViews"][accessor["bufferView"]]
        local = [
            struct.unpack_from("<3f", data, view["byteOffset"] + 12 * i)
            for i in range(accessor["count"])
        ]
        translation = gltf["nodes"][0]["translation"]
        restored = [
            gltf_to_cad(tuple(a + b for a, b in zip(v, translation))) for v in local
        ]
        for expected, actual in zip(self.vertices, restored):
            for a, b in zip(expected, actual):
                self.assertAlmostEqual(a, b, places=4)
        triangles = tuple(tuple(restored[i] for i in f) for f in self.faces)
        mesh = check_mesh(triangles)
        self.assertTrue(mesh.passed)
        self.assertAlmostEqual(
            sum(mesh.signed_volumes_mm3), 100 * 20 * 10 / 6, places=3
        )
        self.assertEqual(proof[0]["rotation_determinant"], 1)
        self.assertFalse(gltf["materials"][0]["extras"]["engineering_material"])

    def test_frame_axis_basis_and_camera_preserve_handedness(self):
        self.assertEqual(cad_to_gltf((1000, 2000, 3000)), (1, 3, -2))
        self.assertEqual(gltf_to_cad((1, 3, -2)), (1000, 2000, 3000))
        matrix = camera_matrix(SavedCamera())
        columns = [matrix[i : i + 3] for i in (0, 4, 8)]
        a, b, c = columns
        determinant = (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - b[0] * (a[1] * c[2] - a[2] * c[1])
            + c[0] * (a[1] * b[2] - a[2] * b[1])
        )
        self.assertAlmostEqual(determinant, 1)
        for column in columns:
            self.assertAlmostEqual(math.sqrt(sum(v * v for v in column)), 1)
        self.assertEqual(matrix[12:15], list(cad_to_gltf(SavedCamera().eye_cad_mm)))

    def test_invalid_appearance_camera_ranges_and_inverted_mesh_refuse(self):
        for constructor in (
            lambda: Appearance(rgba=(0, 0, 0, float("nan"))),
            lambda: Appearance(metallic=True),
            lambda: SavedCamera((0, 0, 100), (0, 0, 0)),
            lambda: RenderSettings(width=True),
            lambda: RenderSettings(samples=1000),
        ):
            with self.assertRaises(ValueError):
                constructor()
        inverted = dict(
            self.part, triangles=tuple(tuple(reversed(f)) for f in self.faces)
        )
        with self.assertRaises(ValueError):
            make_glb([inverted], self.revision, SavedCamera(), RenderSettings())
        invalid = dict(self.part, triangles=((0, 1, 1000),))
        with self.assertRaises(ValueError):
            make_glb([invalid], self.revision, SavedCamera(), RenderSettings())
        self.assertEqual(replace(Appearance(), roughness=0.8).roughness, 0.8)
