"""SYNTHETIC capture/tamper tests; no Gmsh geometry or mesh execution."""

import json
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_fluid_mesh import synthetic_mesh

from aeroworkbench.adapters.fluid_mesh import parse_fluid_mesh
from aeroworkbench.adapters.gmsh import (
    REGISTERED_RESOURCES,
    GmshRuntime,
    _hash,
    _source,
)
from aeroworkbench.adapters.gmsh import (
    capture_case as registered_capture,
)
from aeroworkbench.adapters.gmsh import (
    verify_case as registered_verify,
)
from aeroworkbench.domain.jobs import GeometryStamp, canonical, digest
from aeroworkbench.domain.meshing import SlipMeshSettings, SurfaceSnapshot
from aeroworkbench.domain.model import GeometryRevision, WingComponent
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.contracts import validate_result
from aeroworkbench.workers.gmsh import (
    farfield_faces_on_box,
    optimization_evidence,
    process_results,
)
from aeroworkbench.workers.gmsh_native import _outer_faces


def invented_source():
    component = WingComponent()
    revision = GeometryRevision(components=(component,))
    brep = b"SYNTHETIC_NOT_A_BREP; capture-contract test only\n"
    source = SurfaceSnapshot(
        GeometryStamp(
            new_id(),
            revision.id,
            digest(revision.to_dict()),
            "canonical_project_geometry",
            "mm",
            "aircraft_frd",
            "deg",
        ),
        component.id,
        _hash(brep),
        len(brep),
        (-200.0, -500.0, -12.0, 0.0, 500.0, 12.0),
        (-70.0, 0.0, 0.0),
        2e6,
        3e5,
        6,
        12,
        0.2,
        200.0,
        (
            ("right_root_le", (0.0, 0.0, 0.0)),
            ("right_root_te", (0.2, 0.0, 0.0)),
            ("right_tip_le", (0.0, 0.5, 0.0)),
            ("right_tip_te", (0.12, 0.5, 0.0)),
        ),
    )
    return source, {
        "geometry.json": canonical(revision.to_dict()).encode(),
        "surface.brep": brep,
        "source.json": canonical(source.to_dict()).encode(),
    }


def capture_case(directory, runtime, src, settings):
    """Inject a coherent SYNTHETIC registration hash, never authorize a native job."""
    source = SurfaceSnapshot.from_dict(json.loads((src / "source.json").read_text()))
    registration = {
        "geometry": source.to_dict(),
        "runtime_receipt_sha256": runtime.receipt_sha256,
        "resources": REGISTERED_RESOURCES,
        "source_inputs": {
            name: {
                "bytes": len((src / name).read_bytes()),
                "sha256": _hash((src / name).read_bytes()),
            }
            for name in ("geometry.json", "surface.brep", "source.json")
        },
        "cases": {
            name: {
                "settings": asdict(SlipMeshSettings(divisions)),
                "plan": SlipMeshSettings(divisions).plan(source),
            }
            for name, divisions in (("coarse", 8), ("fine", 16))
        },
    }
    raw = canonical(registration).encode()
    (src / "mesh-plan.json").write_bytes(raw)
    with patch("aeroworkbench.adapters.gmsh.PLAN_SHA256", _hash(raw)):
        return registered_capture(directory, runtime, src, settings)


def verify_case(spec, directory):
    with patch(
        "aeroworkbench.adapters.gmsh.PLAN_SHA256",
        json.loads(spec.settings_json)["mesh_plan_sha256"],
    ):
        return registered_verify(spec, directory)


class GmshCaptureTests(unittest.TestCase):
    def test_optimizer_claim_requires_exact_bound_sidecars_and_requested_profile(self):
        spec = SimpleNamespace(
            settings_json='{"optimization_profile":"netgen_once_occ"}'
        )
        signature = {"signature_sha256": "a" * 64, "SYNTHETIC": True}
        evidence = {
            "profile": "netgen_once_occ",
            "model": "live_OpenCASCADE",
            "automatic_netgen_passes_per_volume": 1,
            "boundary_signature_unchanged": True,
            "boundary_before": signature,
            "boundary_after": signature,
        }
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for name in ("boundary-before.json", "boundary-after.json"):
                (work / name).write_text(canonical(signature))
            actual, names = optimization_evidence(
                spec, {"optimization": evidence}, work
            )
            self.assertEqual(actual, evidence)
            self.assertEqual(len(names), 2)
            for changed in (
                dict(evidence, model="fully_discrete"),
                dict(evidence, boundary_signature_unchanged=False),
                dict(evidence, boundary_after={"signature_sha256": "b" * 64}),
            ):
                with self.assertRaises(ValueError):
                    optimization_evidence(spec, {"optimization": changed}, work)
            (work / "boundary-after.json").write_text('{"SYNTHETIC":"changed"}')
            with self.assertRaisesRegex(ValueError, "sidecar"):
                optimization_evidence(spec, {"optimization": evidence}, work)
            with self.assertRaisesRegex(ValueError, "Unrequested"):
                optimization_evidence(
                    SimpleNamespace(settings_json="{}"),
                    {"optimization": evidence},
                    work,
                )

    def test_stopped_or_unknown_execution_refuses_before_reading_complete_outputs(self):
        for execution in (
            {"exit_code": 1},
            {"exit_code": False},
            {},
            {"exit_code": 0, "status": "stopped"},
        ):
            with (
                self.subTest(execution=execution),
                tempfile.TemporaryDirectory() as temp,
            ):
                with self.assertRaisesRegex(ValueError, "observed exit0"):
                    process_results(None, None, None, {}, Path(temp), execution)
                self.assertEqual(list(Path(temp).iterdir()), [])

    def test_global_extrema_do_not_prove_farfield_face_plane_membership(self):
        mesh = parse_fluid_mesh(synthetic_mesh())
        self.assertEqual(mesh.report()["bounds_xyz"], [[0, 1], [0, 1], [0, 1]])
        check = farfield_faces_on_box(mesh, (0, 0, 0, 1, 1, 1), 5e-7)
        self.assertFalse(check["passed"])
        self.assertGreater(check["unmatched_faces"], 0)

    def test_synthetic_completed_mesh_with_failed_geometry_retains_failed_result(self):
        source, raw = invented_source()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "source"
            src.mkdir()
            for name, value in raw.items():
                (src / name).write_bytes(value)
            (root / "runtime.json").write_bytes(b"SYNTHETIC_RUNTIME_RECEIPT")
            runtime = GmshRuntime(
                str(root), _hash((root / "runtime.json").read_bytes()), *["1" * 64] * 3
            )
            with patch.object(GmshRuntime, "verify_file"):
                spec, _ = capture_case(
                    root / "capture", runtime, src, SlipMeshSettings(8)
                )
            work = root / "work"
            work.mkdir()
            (work / "fluid.su2").write_text(synthetic_mesh())
            native = {
                "status": "native_mesh_exported_not_yet_independently_verified",
                "job_id": spec.id,
                "fingerprint": spec.fingerprint,
                "counts": {
                    "cells": 1,
                    "nodes": 4,
                    "boundary_groups": {"wall": {"faces": 1}, "farfield": {"faces": 3}},
                },
                "fluid_geometry": {"volume_m3": 1 / 6},
            }
            (work / "gmsh-native.json").write_text(canonical(native))
            for name in (
                "solver.log",
                "simulation-monitor.json",
                "solver-process.json",
            ):
                (work / name).write_text("{}\n")
            report = process_results(
                spec,
                runtime,
                source,
                SlipMeshSettings(8).plan(source),
                work,
                {"exit_code": 0, "status": "executed_not_yet_numerically_validated"},
            )
            self.assertEqual(report["numerical_checks"]["status"], "failed")
            worker = json.loads((work / "worker-result.json").read_text())
            validate_result(spec, worker)
            self.assertEqual(worker["physical_validation"]["status"], "not_validated")
            self.assertIn(
                {"name": "exported_wall_bounds_m", "status": "failed"},
                worker["numerical_checks"]["checks"],
            )

    def test_synthetic_capture_roundtrip_and_changed_geometry_sidecar_refused(self):
        source, raw = invented_source()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "source"
            src.mkdir()
            for name, value in raw.items():
                (src / name).write_bytes(value)
            sdk = root / "sdk"
            sdk.mkdir()
            (sdk / "runtime.json").write_bytes(b"SYNTHETIC_RUNTIME_RECEIPT")
            runtime = GmshRuntime(
                str(sdk), _hash((sdk / "runtime.json").read_bytes()), *["1" * 64] * 3
            )
            with patch.object(GmshRuntime, "verify_file"):
                spec, sources = capture_case(
                    root / "capture", runtime, src, SlipMeshSettings(8)
                )
            actual = verify_case(spec, root / "capture")
            self.assertEqual(actual[1], source)
            self.assertEqual(actual[3]["wall_treatment"], "inviscid_slip")
            self.assertIsNone(actual[3]["y_plus_target"])
            self.assertEqual(spec.frame, "cfd_aft_right_up")
            changed = json.loads(sources["source.json"].read_text())
            changed["root_chord_mm"] = 150
            sources["source.json"].write_text(canonical(changed))
            with self.assertRaisesRegex(ValueError, "input changed"):
                verify_case(spec, root / "capture")

    def test_synthetic_false_chord_component_and_geometry_stamp_refused(self):
        source, raw = invented_source()
        for changed in (
            replace(source, root_chord_mm=150),
            replace(source, component_id=new_id()),
            replace(source, geometry=replace(source.geometry, revision_id=new_id())),
        ):
            with self.subTest(changed=changed):
                data = dict(
                    raw, **{"source.json": canonical(changed.to_dict()).encode()}
                )
                with self.assertRaisesRegex(ValueError, "revision|selection"):
                    _source(data)

    def test_synthetic_case_plan_and_resources_cannot_be_changed_independently(self):
        _, raw = invented_source()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "source"
            src.mkdir()
            for name, value in raw.items():
                (src / name).write_bytes(value)
            (root / "runtime.json").write_bytes(b"SYNTHETIC_RUNTIME_RECEIPT")
            runtime = GmshRuntime(
                str(root), _hash((root / "runtime.json").read_bytes()), *["1" * 64] * 3
            )
            with patch.object(GmshRuntime, "verify_file"):
                spec, _ = capture_case(
                    root / "capture", runtime, src, SlipMeshSettings(8)
                )
            for key, value in (
                ("resource_policy", {"pressure_required": 2}),
                ("plan", {"wall_treatment": "wall_function"}),
            ):
                settings = json.loads(spec.settings_json)
                settings[key] = value
                with self.assertRaisesRegex(ValueError, "plan|resources"):
                    verify_case(
                        replace(spec, settings_json=canonical(settings)),
                        root / "capture",
                    )
            with self.assertRaisesRegex(ValueError, "resources"):
                verify_case(
                    replace(spec, estimated_memory_bytes=1024 * 1024), root / "capture"
                )
            # Updating both the file and its input hash cannot replace the
            # separately pinned pre-mesh registration.
            (root / "capture/mesh-plan.json").write_bytes(b"{}")
            changed_inputs = tuple(
                replace(i, sha256=_hash(b"{}"), bytes=2)
                if i.name == "mesh-plan.json"
                else i
                for i in spec.inputs
            )
            with self.assertRaisesRegex(ValueError, "Frozen pre-mesh"):
                verify_case(replace(spec, inputs=changed_inputs), root / "capture")

    def test_synthetic_pinned_library_compatibility_link_escape_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "bin").mkdir()
            (root / "lib").mkdir()
            for name in (
                "bin/gmsh",
                "lib/gmsh.py",
                "lib/libgmsh.4.15.2.dylib",
                "lib/other.dylib",
            ):
                (root / name).write_bytes(b"synthetic file, not executable library")
            (root / "bin/gmsh").chmod(0o755)
            (root / "lib/libgmsh.4.15.dylib").symlink_to("other.dylib")
            checksum = _hash((root / "bin/gmsh").read_bytes())
            receipt = {
                "schema_version": 1,
                "engine": "Gmsh",
                "source_version": "4.15.2",
                "architecture": "arm64",
                "binary_sha256": checksum,
                "api_module_sha256": checksum,
                "native_library_sha256": checksum,
                "help_probe_exit": 0,
                "api_probe_exit": 0,
            }
            (root / "runtime.json").write_text(canonical(receipt))
            runtime = GmshRuntime(
                str(root),
                _hash((root / "runtime.json").read_bytes()),
                checksum,
                checksum,
                checksum,
            )
            with self.assertRaisesRegex(ValueError, "compatibility link"):
                runtime.verify_file()

    def test_synthetic_farfield_plane_classification_requires_all_six_and_wall(self):
        box = [0, 0, 0, 1, 1, 1]
        boxes = {}
        tag = 0
        for axis in range(3):
            for end in (0, 1):
                tag += 1
                bounds = box.copy()
                bounds[axis] = bounds[axis + 3] = end
                boxes[tag] = bounds
        boxes[7] = [0.4, 0.4, 0.4, 0.6, 0.6, 0.6]
        gmsh = SimpleNamespace(
            model=SimpleNamespace(getBoundingBox=lambda _dim, t: boxes[t])
        )
        wall, farfield, planes = _outer_faces(gmsh, [(2, i) for i in boxes], box, 1e-9)
        self.assertEqual(wall, [7])
        self.assertEqual(set(farfield), set(range(1, 7)))
        self.assertEqual(len(planes), 6)
        with self.assertRaisesRegex(ValueError, "six"):
            _outer_faces(gmsh, [(2, i) for i in range(2, 8)], box, 1e-9)


if __name__ == "__main__":
    unittest.main()
