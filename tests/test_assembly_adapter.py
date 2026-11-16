"""Portable mass/demo/store checks; mocked host refusal is explicitly SYNTHETIC."""

import hashlib
import importlib.util
import json
import math
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zipfile import ZipFile

from aeroworkbench.adapters.assembly_demo import illustrative_aircraft
from aeroworkbench.adapters.assembly_store import (
    read_record,
    sidecar_path,
    write_record,
)
from aeroworkbench.adapters.freecad import assembly as native
from aeroworkbench.commands.inspection import CommandFailure, ErrorCode
from aeroworkbench.domain.assembly import AircraftAssembly, MassInput, mass_balance
from aeroworkbench.domain.frames import Frame, Transform, convert_frame
from aeroworkbench.domain.validation import UnsupportedSchema


class DemoAndFrameTests(unittest.TestCase):
    def test_demo_has_fresh_ids_shared_definitions_independent_clone_and_missing_mass(
        self,
    ):
        a, b = illustrative_aircraft(), illustrative_aircraft()
        self.assertNotEqual(a.id, b.id)
        self.assertTrue({p.id for p in a.parts}.isdisjoint(p.id for p in b.parts))
        self.assertEqual((len(a.parts), len(a.instances)), (7, 10))
        instances = {i.name: i for i in a.instances}
        for label in ("wing", "tail", "engine"):
            self.assertEqual(
                instances[label + "-left"].part_id, instances[label + "-right"].part_id
            )
        self.assertNotEqual(
            instances["payload"].part_id, instances["payload-light-clone"].part_id
        )
        result = mass_balance(a)
        self.assertIsNone(result["total_mass_kg"])
        self.assertAlmostEqual(result["known_mass_kg"], 1.55)
        self.assertEqual(
            [m["name"] for m in result["missing"]], ["sensor-missing-mass"]
        )
        self.assertEqual(AircraftAssembly.from_json(a.to_json()), a)

    def test_independent_frd_demo_subtotal_and_filled_mass_cg_tensor_expectations(self):
        a = illustrative_aircraft()
        sensor = next(i for i in a.instances if i.name == "sensor-missing-mass")
        known = replace(a, instances=tuple(i for i in a.instances if i.id != sensor.id))
        result = mass_balance(known)
        for actual, expected in zip(
            result["center_of_gravity_m"], (69 / 3100, 0, -11 / 1550)
        ):
            self.assertAlmostEqual(actual, expected)
        expected = [
            [0.17288343548387097, 0, -0.00489483870967742],
            [0, 0.12724703225806452, 0],
            [-0.00489483870967742, 0, 0.2986052634408602],
        ]
        for row, target in zip(result["inertia_about_CG_kg_m2"], expected):
            for actual, value in zip(row, target):
                self.assertAlmostEqual(actual, value, places=12)
        filled = a.revise(
            parts=tuple(
                replace(
                    p,
                    mass=MassInput(
                        "explicit_mass", 0.015, "ILLUSTRATIVE assigned sensor mass"
                    ),
                )
                if p.id == sensor.part_id
                else p
                for p in a.parts
            )
        )
        complete = mass_balance(filled)
        self.assertAlmostEqual(complete["total_mass_kg"], 1.565)
        for actual, expected in zip(
            complete["center_of_gravity_m"], (0.0255 / 1.565, 0, -0.0116 / 1.565)
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(complete["missing"], [])

    def test_native_numeric_prototype_embedding_converts_frd_once(self):
        pose = Transform((40, -40, 20), yaw_deg=math.degrees(math.atan2(0.8, 0.6)))
        t, r = native.placement_components(pose)
        for point in ((0, 0, 0), (10, 20, 30), (20, 0, 60), (-15, 21, 9)):
            actual = tuple(
                t[i] + sum(r[i][j] * point[j] for j in range(3)) for i in range(3)
            )
            expected = convert_frame(pose.apply(point), Frame.AIRCRAFT, Frame.CAD)
            for a, e in zip(actual, expected):
                self.assertAlmostEqual(a, e)
        actual_cg = tuple(
            t[i] + sum(r[i][j] * v for j, v in enumerate((10, 20, 30)))
            for i in range(3)
        )
        for a, e in zip(actual_cg, (30, 20, -50)):
            self.assertAlmostEqual(a, e)


class AssemblyStoreTests(unittest.TestCase):
    def test_native_archive_distinguishes_headless_from_explicit_gui_state(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "view-state.FCStd"
            with ZipFile(path, "w") as archive:
                archive.writestr("Document.xml", "SYNTHETIC archive metadata only")
            self.assertFalse(native._has_gui_state(path))
            with ZipFile(path, "a") as archive:
                archive.writestr("GuiDocument.xml", "SYNTHETIC saved GUI state")
            self.assertTrue(native._has_gui_state(path))

    def test_invalid_or_unsupported_native_archive_inventory_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.FCStd"
            path.write_bytes(b"SYNTHETIC invalid ZIP")
            with self.assertRaises(CommandFailure) as caught:
                native._has_gui_state(path)
            self.assertEqual(caught.exception.error.code, ErrorCode.INVALID_PROJECT)
            with ZipFile(path, "w") as archive:
                for index in range(1025):
                    archive.writestr(str(index), b"")
            with self.assertRaises(CommandFailure):
                native._has_gui_state(path)

    def test_synthetic_native_bytes_pair_roundtrip_backup_and_tamper_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "assembly.FCStd"
            p.write_bytes(b"SYNTHETIC byte-pair fixture; not a native CAD document")
            a = illustrative_aircraft()
            sidecar = sidecar_path(p)
            write_record(sidecar, p, a)
            record, restored = read_record(sidecar, native=p)
            self.assertEqual(restored, a)
            previous = sidecar.read_bytes()
            changed = a.revise(
                instances=(
                    replace(
                        a.instances[0],
                        mass_override=MassInput(
                            "explicit_mass", 0.4, "Illustrative new override"
                        ),
                    ),
                    *a.instances[1:],
                )
            )
            write_record(sidecar, p, changed)
            self.assertEqual(
                sidecar.with_name(sidecar.name + ".bak").read_bytes(), previous
            )
            self.assertEqual(read_record(sidecar, native=p)[1], changed)
            p.write_bytes(p.read_bytes() + b" changed")
            with self.assertRaises(ValueError):
                read_record(sidecar, native=p)

    def test_foreign_or_future_record_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "assembly.FCStd"
            p.write_bytes(b"SYNTHETIC; no CAD")
            sidecar = sidecar_path(p)
            a = illustrative_aircraft()
            write_record(sidecar, p, a)
            before = sidecar.read_bytes()
            with self.assertRaises(ValueError):
                write_record(sidecar, p, illustrative_aircraft())
            self.assertEqual(sidecar.read_bytes(), before)
            future = json.loads(before)
            future["schema_version"] = 2
            sidecar.write_text(json.dumps(future))
            original = sidecar.read_bytes()
            with self.assertRaises(UnsupportedSchema):
                write_record(sidecar, p, a)
            self.assertEqual(sidecar.read_bytes(), original)


class HostBoundaryTests(unittest.TestCase):
    def test_warning_refuses_before_native_document_or_demo_creation_synthetic_host(
        self,
    ):
        app = SimpleNamespace(newDocument=Mock())
        with (
            patch.dict("sys.modules", {"FreeCAD": app}),
            patch.object(native, "_exclusive", side_effect=lambda: nullcontext()),
            patch.object(native, "memory_pressure_flag", return_value=2),
            patch.object(native, "illustrative_aircraft") as demo,
        ):
            with self.assertRaises(CommandFailure) as caught:
                native.FreeCADAssembly().create_demo(None)
            self.assertEqual(caught.exception.error.code, ErrorCode.MEMORY_ADMISSION)
            app.newDocument.assert_not_called()
            demo.assert_not_called()

    def test_worker_thread_cannot_mutate_native_prototype(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(RuntimeError, "main thread"):
                pool.submit(native.PartPrototypeProxy().execute, None).result(timeout=5)

    def test_source_placeholder_is_not_valid_provenance_for_a_provided_mass(self):
        with self.assertRaises(ValueError):
            MassInput("explicit_mass", 1)
        with self.assertRaises(ValueError):
            MassInput("density", 100, "Not supplied")


class NativeHarnessContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "scripts/check_assemblies.py"
        spec = importlib.util.spec_from_file_location("assembly_native_runner", source)
        cls.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.runner)

    def test_plan_pins_sources_host_and_unchanged_resource_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            host = Path(temp) / "fake-host"
            host.write_bytes(b"SYNTHETIC; not executable")
            p = Path(temp) / "plan.json"
            p.write_text(json.dumps(self.runner.plan(host)))
            self.runner.verify_plan(p, hashlib.sha256(p.read_bytes()).hexdigest(), host)
            data = json.loads(p.read_text())
            data["policy"]["pressure_required"] = 2
            p.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                self.runner.verify_plan(
                    p, hashlib.sha256(p.read_bytes()).hexdigest(), host
                )

    def test_warning_preflight_records_blocked_without_host_profile_or_process(self):
        r = self.runner
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(r, "verify_plan"),
            patch.object(r, "memory_pressure_flag", return_value=2),
            patch.object(r, "selected_hosts_closed") as closed,
            patch.object(r, "run_phase") as run,
        ):
            args = SimpleNamespace(
                directory=Path(temp) / "refused",
                host=Path(temp) / "unused",
                plan=None,
                plan_sha256=None,
            )
            with self.assertRaises(SystemExit):
                r.run(args)
            report = json.loads((args.directory / "run.json").read_text())
            self.assertEqual(report["status"], "BLOCKED")
            self.assertFalse(report["native_launched"])
            self.assertFalse(list(args.directory.glob("*.cfg")))
            self.assertTrue(report["source_unchanged"])
            closed.assert_not_called()
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
