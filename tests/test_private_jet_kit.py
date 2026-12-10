"""Portable design/quantity and synthetic binding checks; no native CAD pass."""

import json
import math
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aeroworkbench.domain.private_jet_kit import (
    DOCUMENT_NAME,
    INITIAL_REVISION,
    PROJECT_ID,
    TERMINAL_ID,
    TrainerSpec,
    catalogue,
    hardware,
    plan,
    rows,
)


class PrivateJetDefinitionTests(unittest.TestCase):
    def test_rejects_unusable_boundary_values(self):
        for value in (True, math.nan, math.inf, 0.2, 0.6, "0.4"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                TrainerSpec(width_clearance_mm=value)
        self.assertEqual(TrainerSpec(width_clearance_mm=0.3).width_clearance_mm, 0.3)

    def test_physical_rotor_counts_and_spool_architecture(self):
        stages = rows()
        self.assertEqual([r.role for r in stages], ["fan", "lpc", "hpt", "lpt", "lpt"])
        self.assertEqual(sum(r.blade_count for r in stages), 64)
        parts = catalogue()
        self.assertEqual(sum(p.quantity for p in parts if p.name.endswith("-disc")), 5)
        self.assertEqual(
            sum(p.quantity for p in parts if p.name.endswith("-retainer")), 10
        )
        self.assertEqual(
            [p.quantity for p in parts if p.name == "Centrifugal-impeller"], [1]
        )
        self.assertEqual(sum(p.quantity for p in parts if not p.coupon), 128)
        self.assertEqual(sum(p.quantity for p in parts if p.coupon), 5)
        self.assertEqual(len(parts), 44)
        self.assertEqual(len({p.stem for p in parts}), len(parts))

    def test_hardware_count_covers_all_fastened_interfaces(self):
        purchased = hardware()
        screws = sum(p["quantity"] for p in purchased if "screw" in p["name"])
        nuts = sum(p["quantity"] for p in purchased if "nut" in p["name"])
        expected = 5 * 3 + 4 * 4 + 3 * 4 + 1 + 7 + 4 + 2
        self.assertEqual(screws, expected)
        self.assertEqual(nuts, expected)
        self.assertEqual(screws + nuts, 114)

    def test_unverified_candidate_cannot_be_mistaken_for_release(self):
        value = plan()
        self.assertFalse(value["manufacturing_release"])
        self.assertEqual(value["physical_fit"], "PENDING")
        self.assertEqual(value["status"], "DESIGN_CANDIDATE_NATIVE_UNVERIFIED")
        self.assertAlmostEqual(value["nominal_lp_hp_radial_clearance_mm"], 0.4)
        self.assertGreater(value["nominal_minimum_fan_root_web_mm"], 1.6)
        self.assertEqual(json.loads(json.dumps(value))["assembled_printed_pieces"], 128)

    def test_domain_import_does_not_load_native_host(self):
        code = (
            "import sys; import aeroworkbench.domain.private_jet_kit; "
            "assert not {'FreeCAD', 'FreeCADGui', 'Part', 'PySide'} & set(sys.modules)"
        )
        subprocess.run(
            [sys.executable, "-B", "-c", code],
            check=True,
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
        )


class SyntheticProjectBindingTests(unittest.TestCase):
    """Mock metadata only; exact live binding is separately probed in FreeCAD."""

    def test_shared_print_proxy_uses_private_spools_without_a_belt_manifest(self):
        from aeroworkbench.adapters.freecad import engine_motion as native
        from aeroworkbench.domain.engine_motion import LP
        from aeroworkbench.domain.private_jet_motion import PrivateJetMotionState

        part = SimpleNamespace(Name="P01_01", PrintPart=catalogue()[0].stem)
        root = SimpleNamespace(PhysicalParts=[part])
        marker = SimpleNamespace(DefinitionJSON=json.dumps(plan()))
        objects = {"PrintableEngine": root, "AeroPrivateJetKit": marker}
        doc = SimpleNamespace(
            Name="PrivateJet", PrintableEngine=root, getObject=objects.get
        )
        motion = native.EngineMotion()
        with patch.object(native, "ensure_main_thread"):
            motion.bind(doc)
        self.assertTrue(motion.private_jet)
        self.assertIsInstance(motion.state, PrivateJetMotionState)
        self.assertFalse(hasattr(motion.state, "motor"))
        self.assertEqual(motion.group(part), LP)
        self.assertFalse(native.EngineMotion.available(None))

    def test_installed_kit_kind_takes_precedence_over_original_project_metadata(self):
        from aeroworkbench.adapters.freecad.workspace_document import document_kind

        marker = object()
        doc = SimpleNamespace(
            getObject=lambda name: marker
            if name in ("AeroPrivateJetKit", "AeroProject")
            else None
        )
        self.assertEqual(document_kind(doc), "printkit")

    def test_changed_project_or_terminal_is_rejected(self):
        from aeroworkbench.adapters.freecad import private_jet_kit as native
        from aeroworkbench.adapters.freecad import project_terminals
        from aeroworkbench.domain.model import Project

        original = Project(name=DOCUMENT_NAME)
        value = json.loads(original.to_json())
        value["id"] = PROJECT_ID
        value["geometry"]["id"] = INITIAL_REVISION
        metadata = SimpleNamespace(ProjectJSON=json.dumps(value))
        doc = SimpleNamespace(
            Name=DOCUMENT_NAME,
            Objects=[metadata],
            AeroProject=metadata,
            getObject=lambda name: metadata,
        )
        context = SimpleNamespace(key=TERMINAL_ID)
        manager = SimpleNamespace(context=lambda: context)
        with (
            patch.object(native, "ensure_main_thread"),
            patch.object(project_terminals, "_manager", manager),
        ):
            self.assertEqual(native.binding(doc).id, PROJECT_ID)
            context.key = "another-terminal"
            with self.assertRaisesRegex(ValueError, "Different project terminal"):
                native.binding(doc)
            context.key = TERMINAL_ID
            doc.Objects.append(SimpleNamespace(Name="UserPart"))
            with self.assertRaisesRegex(ValueError, "no longer.*empty"):
                native.binding(doc)
            doc.Objects.pop()
            value["geometry"]["id"] = original.geometry.id
            metadata.ProjectJSON = json.dumps(value)
            with self.assertRaisesRegex(ValueError, "revision changed"):
                native.binding(doc)


if __name__ == "__main__":
    unittest.main()
