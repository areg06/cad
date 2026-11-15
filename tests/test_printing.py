"""Host-free print planning and empty physical-record boundaries; no print claim."""

import json
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from aeroworkbench.adapters.print_artifacts import write_guides
from aeroworkbench.adapters.slicer import _run, verify_info
from aeroworkbench.commands.printing import PreparePrint
from aeroworkbench.domain.model import WingComponent, WingParameters
from aeroworkbench.domain.printing import (
    PrinterProfile,
    PrintSection,
    build_fit,
    chord_at,
    profile_thickness,
    validate_section,
)
from aeroworkbench.domain.validation import new_id


class PrintPlanningTests(unittest.TestCase):
    def test_slicer_measurements_parse_observed_spacing_and_refuse_false_scale(self):
        mesh = SimpleNamespace(dimensions_mm=(100, 20, 10), signed_volumes_mm3=(20000,))
        output = (
            "size_x = 100.000000\nsize_y=20\nsize_z = 10\n"
            "volume = 20000\nmanifold = yes\nnumber_of_parts =  1\n"
        )
        self.assertEqual(verify_info(output, mesh)["dimensions_mm"], [100, 20, 10])
        for bad in (
            output.replace("100.000000", "1000"),
            output.replace("100.000000", "nan"),
            output.replace("yes", "no"),
            output.replace("20000", "1"),
        ):
            with self.assertRaises(ValueError):
                verify_info(bad, mesh)

    def test_owned_synthetic_child_output_bound_and_cancellation(self):
        import sys

        with self.assertRaisesRegex(ValueError, "64KiB"):
            _run([sys.executable, "-c", "print('x'*70000)"], threading.Event())
        cancel = threading.Event()
        timer = threading.Timer(0.1, cancel.set)
        timer.start()
        try:
            with self.assertRaisesRegex(ValueError, "cancelled"):
                _run([sys.executable, "-c", "import time; time.sleep(30)"], cancel)
        finally:
            timer.join()

    def test_unknown_printer_stays_demonstration_and_build_checks_are_dimensional(self):
        profile = PrinterProfile()
        self.assertTrue(profile.demonstration)
        self.assertTrue(
            replace(profile, name="Named but not user-confirmed").demonstration
        )
        self.assertTrue(build_fit((188, 24, 54), profile))
        self.assertFalse(build_fit((230, 24, 54), profile))
        for kwargs in (
            {"build_volume_mm": (0, 220, 250)},
            {"nozzle_mm": True},
            {"demonstration": "false"},
            {"process": "unsupported"},
            {"layer_height_mm": 2},
        ):
            with self.assertRaises(ValueError):
                PrinterProfile(**kwargs)

    def test_requested_finite_trailing_edge_uses_smallest_section_chord(self):
        wing = WingComponent()
        section = PrintSection(finite_trailing_edge_mm=1, alignment=True)
        fraction = validate_section(wing, section, PrinterProfile())
        minimum_chord = min(
            chord_at(wing.parameters, section.start_mm),
            chord_at(wing.parameters, section.end_mm),
        )
        self.assertLess(fraction, 1)
        self.assertAlmostEqual(profile_thickness(fraction) * minimum_chord, 1, places=8)
        self.assertEqual(validate_section(wing, PrintSection(), PrinterProfile()), 1)
        self.assertEqual(wing.parameters, WingParameters())

    def test_unsupported_wing_invalid_splits_units_and_ranges_refuse(self):
        wing = WingComponent()
        for kwargs in (
            {"pieces": 0},
            {"pieces": True},
            {"end_mm": 50},
            {"diametral_clearance_mm": -1},
            {"finite_trailing_edge_mm": float("nan")},
            {"alignment": "yes"},
        ):
            with self.assertRaises(ValueError):
                PrintSection(**kwargs)
        with self.assertRaises(ValueError):
            validate_section(
                replace(wing, parameters=replace(wing.parameters, twist_deg=5)),
                PrintSection(),
                PrinterProfile(),
            )
        with self.assertRaises(ValueError):
            validate_section(wing, PrintSection(end_mm=600), PrinterProfile())
        with self.assertRaises(ValueError):
            PreparePrint("Wing", new_id())

    def test_measurement_sheet_escapes_profile_text_and_has_no_invented_actuals(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = {
                "preparation_id": new_id(),
                "parent_revision_id": new_id(),
                "profile": replace(
                    PrinterProfile(), name="<script>untrusted</script>"
                ).to_dict(),
                "digital_status": "PASS_DEMONSTRATION",
                "section": {"pieces": 2, "start_mm": 50, "end_mm": 150},
                "geometry_summary": {
                    "pin_diameter_mm": 3,
                    "socket_diameter_mm": 3.3,
                    "diametral_clearance_mm": 0.3,
                    "axial_clearance_mm": 0.2,
                },
                "parts": [
                    {
                        "label": "01-fixture",
                        "kind": "synthetic",
                        "filename": "01.3mf",
                        "print_bounds": {"dimensions_mm": (10, 5, 14)},
                    }
                ],
            }
            write_guides(directory, manifest)
            page = (Path(directory) / "measurement-sheet.html").read_text()
            self.assertNotIn("<script>", page)
            self.assertIn("&lt;script&gt;", page)
            actuals = json.loads((Path(directory) / "measurements.json").read_text())
            self.assertEqual(actuals["physical_status"], "PENDING")
            self.assertTrue(
                all(row["actual_mm"] is None for row in actuals["measurements"])
            )
