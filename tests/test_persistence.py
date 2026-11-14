"""Pure contracts and real sidecar IO; injected faults are not disk-full tests."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters import sidecar
from aeroworkbench.commands.persistence import SaveProject
from aeroworkbench.domain.manifest import Manifest, SavedObject
from aeroworkbench.domain.model import (
    GeometryRevision,
    Project,
    WingComponent,
    WingParameters,
)
from aeroworkbench.domain.references import (
    UnresolvedReference,
    WingDatum,
    resolve_wing_datum,
)
from aeroworkbench.domain.validation import UnsupportedSchema, ValidationError


def snapshot():
    component = WingComponent()
    project = Project(geometry=GeometryRevision(components=(component,)))
    reference = WingDatum(component.id, "left_tip")
    return Manifest(
        "wing.FCStd",
        "0" * 64,
        project,
        (
            SavedObject(
                component.id, "Wing", "Part::FeaturePython", (200, 1000, 24), 2000000
            ),
        ),
        (reference,),
    )


class PersistenceContractsTests(unittest.TestCase):
    def test_manifest_roundtrip_preserves_parameters_identities_revision_and_reference(
        self,
    ):
        manifest = snapshot()
        self.assertEqual(Manifest.from_json(manifest.to_json()), manifest)
        self.assertEqual(
            manifest.references[0].component_id,
            manifest.project.geometry.components[0].id,
        )
        with self.assertRaises(ValueError):
            SaveProject("wing.FCStd", "not-a-uuid")
        with self.assertRaises(ValueError):
            SaveProject("wing.FCStd", manifest.project.geometry.id, repair_manifest=1)

    def test_future_duplicate_nonfinite_or_unportable_manifests_reject(self):
        manifest = snapshot()
        future = manifest.to_dict()
        future["schema_version"] = 99
        future["unknown_future_field"] = {"new_data": True}
        with self.assertRaises(UnsupportedSchema):
            Manifest.from_json(json.dumps(future))
        future_project = manifest.project.to_dict()
        future_project.update(schema_version=99, unknown_future_field=True)
        with self.assertRaises(UnsupportedSchema):
            Project.from_dict(future_project)
        for source in ('{"schema_version":1,"schema_version":1}', '{"value":NaN}'):
            with self.assertRaises(ValidationError):
                Manifest.from_json(source)
        for name in (
            "../wing.FCStd",
            "/wing.FCStd",
            "folder/wing.FCStd",
            "C:\\wing.FCStd",
        ):
            with self.assertRaises(ValidationError):
                replace(manifest, native_filename=name)
        with self.assertRaises(ValidationError):
            replace(manifest, objects=())

    def test_semantic_quarter_chord_follows_parameters_and_never_reuses_face_index(
        self,
    ):
        manifest = snapshot()
        wing = manifest.project.geometry.components[0]
        reference = manifest.references[0]
        self.assertEqual(resolve_wing_datum(wing, reference), (-30, 500, 0))
        edited = replace(
            wing,
            parameters=WingParameters(
                total_span_mm=1200, root_chord_mm=240, tip_chord_mm=140
            ),
        )
        self.assertEqual(resolve_wing_datum(edited, reference), (-35, 600, 0))
        with self.assertRaisesRegex(UnresolvedReference, "numeric face/edge"):
            resolve_wing_datum(edited, replace(reference, station="Face12"))
        with self.assertRaises(UnresolvedReference):
            resolve_wing_datum(WingComponent(), reference)


class SidecarIOTests(unittest.TestCase):
    def test_successful_atomic_update_preserves_last_good_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wing.awb.json"
            old = snapshot()
            sidecar.write_manifest(path, old)
            previous = path.read_bytes()
            new = replace(old, native_sha256="1" * 64)
            sidecar.write_manifest(path, new)
            self.assertEqual(sidecar.read_manifest(path), new)
            self.assertEqual(path.with_name(path.name + ".bak").read_bytes(), previous)

    def test_injected_replace_failure_keeps_head_and_valid_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wing.awb.json"
            old = snapshot()
            sidecar.write_manifest(path, old)
            before = path.read_bytes()
            real_replace = sidecar.os.replace

            def fail_head(source, target):
                if Path(target) == path:
                    raise OSError("injected replace failure")
                return real_replace(source, target)

            with patch.object(sidecar.os, "replace", side_effect=fail_head):
                with self.assertRaises(OSError):
                    sidecar.write_manifest(path, replace(old, native_sha256="1" * 64))
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(path.with_name(path.name + ".bak").read_bytes(), before)
            self.assertFalse(list(path.parent.glob(".awb-*")))

    def test_invalid_previous_or_pre_replace_sync_failure_never_loses_head(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wing.awb.json"
            path.write_text('{"schema_version":99}')
            before = path.read_bytes()
            with self.assertRaises(ValidationError):
                sidecar.write_manifest(path, snapshot())
            self.assertEqual(path.read_bytes(), before)
            path.unlink()
            sidecar.write_manifest(path, snapshot())
            before = path.read_bytes()
            with patch.object(
                sidecar.os, "fsync", side_effect=OSError("injected fsync")
            ):
                with self.assertRaises(OSError):
                    sidecar.write_manifest(path, snapshot())
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(list(path.parent.glob(".awb-*")))


if __name__ == "__main__":
    unittest.main()
