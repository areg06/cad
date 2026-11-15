"""Export boundaries, independent parser/topology and atomic publication checks."""

import hashlib
import io
import json
import struct
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.export_files import (
    prepare_root,
    publish_export,
    staging_file,
    target_fingerprint,
)
from aeroworkbench.commands.exporting import ExportPart, ExportSettings
from aeroworkbench.domain.export_validation import (
    NS,
    check_mesh,
    parse_mesh,
    step_length_unit,
)
from aeroworkbench.domain.validation import new_id

POINTS = ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
FACES = ((0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3))
TRIANGLES = tuple(tuple(POINTS[i] for i in face) for face in FACES)


def binary_stl(triangles):
    return (
        b"synthetic tetrahedron".ljust(80, b" ")
        + struct.pack("<I", len(triangles))
        + b"".join(
            struct.pack("<12fH", 0, 0, 0, *(v for p in triangle for v in p), 0)
            for triangle in triangles
        )
    )


def three_mf(unit="millimeter", transform="1 0 0 0 1 0 0 0 1 0 0 0"):
    vertices = "".join(f'<vertex x="{p[0]}" y="{p[1]}" z="{p[2]}"/>' for p in POINTS)
    faces = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in FACES)
    model = (
        f'<model xmlns="{NS[1:-1]}" unit="{unit}"><resources><object id="1"><mesh>'
        f"<vertices>{vertices}</vertices><triangles>{faces}</triangles></mesh></object>"
        f'</resources><build><item objectid="1" transform="{transform}"/>'
        "</build></model>"
    )
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("3D/3dmodel.model", model)
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            "</Relationships>",
        )
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="model" '
            'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
            "</Types>",
        )
    return stream.getvalue()


class MeshValidationTests(unittest.TestCase):
    def test_step_context_unit_resolves_references_not_incidental_unit_entities(self):
        raw = (
            b"#1=(LENGTH_UNIT() SI_UNIT(.MILLI.,.METRE.)); "
            b"#2=(CONVERSION_BASED_UNIT('INCH',#5) LENGTH_UNIT()); "
            b"#3=(GLOBAL_UNIT_ASSIGNED_CONTEXT((#1)));"
        )
        self.assertEqual(step_length_unit(raw), "mm")
        self.assertEqual(step_length_unit(raw.replace(b"((#1))", b"((#2))")), "inch")
        with self.assertRaises(ValueError):
            step_length_unit(raw.replace(b"((#1))", b"((#9))"))

    def test_binary_ascii_and_3mf_tetrahedron_scale_and_outward_volume(self):
        ascii_stl = (
            "solid fixture\n"
            + "".join(
                "facet normal 0 0 0\nouter loop\n"
                + "".join("vertex %s %s %s\n" % point for point in triangle)
                + "endloop\nendfacet\n"
                for triangle in TRIANGLES
            )
            + "endsolid fixture\n"
        )
        for raw, format in (
            (binary_stl(TRIANGLES), "stl"),
            (ascii_stl.encode(), "stl"),
            (three_mf(), "3mf"),
        ):
            result = check_mesh(parse_mesh(raw, format))
            self.assertTrue(result.passed, result)
            self.assertEqual(result.dimensions_mm, (1, 1, 1))
            self.assertAlmostEqual(result.signed_volumes_mm3[0], 1 / 6)

    def test_open_nonmanifold_duplicate_degenerate_and_orientation_refuse(self):
        self.assertEqual(check_mesh(TRIANGLES[:-1]).open_edges, 3)
        duplicate = check_mesh(TRIANGLES + (TRIANGLES[0],))
        self.assertEqual(duplicate.duplicate_triangles, 1)
        self.assertGreater(duplicate.nonmanifold_edges, 0)
        flipped = check_mesh((TRIANGLES[0][::-1],) + TRIANGLES[1:])
        self.assertGreater(flipped.inconsistent_edges, 0)
        inward = check_mesh(tuple(face[::-1] for face in TRIANGLES))
        self.assertLess(inward.signed_volumes_mm3[0], 0)
        collapsed = check_mesh((((0, 0, 0),) * 3,))
        self.assertEqual(collapsed.degenerate_triangles, 1)
        for result in (duplicate, flipped, inward, collapsed):
            self.assertFalse(result.passed)
        translated = tuple(
            tuple((p[0] + 10, p[1], p[2]) for p in face) for face in TRIANGLES
        )
        self.assertFalse(check_mesh(TRIANGLES + translated).passed)
        self.assertTrue(
            check_mesh(TRIANGLES + translated, expected_components=2).passed
        )

    def test_malformed_units_transforms_indices_and_nonfinite_coordinates_refuse(self):
        for raw, format in (
            (b"garbage", "stl"),
            (b"garbage", "3mf"),
            (three_mf("inch"), "3mf"),
            (three_mf(transform="2 0 0"), "3mf"),
            (binary_stl(TRIANGLES)[:-1], "stl"),
        ):
            with self.assertRaises(ValueError):
                parse_mesh(raw, format)
        bad = list(TRIANGLES)
        bad[0] = ((float("nan"), 0, 0),) + bad[0][1:]
        with self.assertRaises(ValueError):
            check_mesh(parse_mesh(binary_stl(bad), "stl"))


class ExportContractTests(unittest.TestCase):
    def test_settings_filename_and_overwrite_identity_validate(self):
        request = ExportPart(new_id(), new_id(), "stl", "mm")
        for kwargs in (
            {"filename": "../other.stl"},
            {"filename": "/tmp/other.stl"},
            {"filename": "other.step"},
            {"replace_sha256": "bad"},
            {"settings": {}},
            {"length_unit": "inch"},
            {"settings": ExportSettings(step_file_unit="inch")},
        ):
            with self.assertRaises(ValueError):
                replace(request, **kwargs)
        for kwargs in (
            {"linear_deflection_mm": 0},
            {"angular_deflection_deg": float("inf")},
            {"stl_encoding": "code"},
            {"step_file_unit": "unknown"},
        ):
            with self.assertRaises(ValueError):
                ExportSettings(**kwargs)

    def test_publish_has_ready_metadata_and_atomic_exclusive_or_confirmed_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = prepare_root(Path(directory) / "exports")
            target = root / "part.stl"
            metadata = {"geometry_revision_id": new_id()}
            with staging_file(root, "stl") as stage:
                stage.write_bytes(b"first verified bytes")
                record = publish_export(stage, target, metadata)
            self.assertEqual(json.loads(record.read_text()), metadata)
            original = target.read_bytes()
            digest = target_fingerprint(target)
            for expected in (None, "0" * 64):
                with staging_file(root, "stl") as stage:
                    stage.write_bytes(b"replacement")
                    with self.assertRaises(ValueError):
                        publish_export(stage, target, metadata, expected)
                self.assertEqual(target.read_bytes(), original)
            with staging_file(root, "stl") as stage:
                stage.write_bytes(b"replacement")
                with patch(
                    "aeroworkbench.adapters.export_files.os.replace",
                    side_effect=OSError("simulated"),
                ):
                    with self.assertRaises(OSError):
                        publish_export(stage, target, metadata, digest)
            self.assertEqual(target.read_bytes(), original)
            with staging_file(root, "stl") as stage:
                stage.write_bytes(b"replacement")
                publish_export(stage, target, metadata, digest)
            self.assertEqual(target.read_bytes(), b"replacement")
            self.assertFalse([p for p in root.glob(".awb-export-*") if p.is_file()])
            outside = Path(directory) / "outside"
            outside.write_bytes(b"preserve")
            target.unlink()
            target.symlink_to(outside)
            with self.assertRaises(ValueError):
                target_fingerprint(target)
            self.assertEqual(
                hashlib.sha256(outside.read_bytes()).hexdigest(),
                hashlib.sha256(b"preserve").hexdigest(),
            )
