"""Portable geometry/actual-recorded-output checks; live solver evidence is separate."""

import copy
import json
import unittest
from dataclasses import replace
from pathlib import Path

from aeroworkbench.adapters.openvsp import (
    VspDistribution,
    compare_geometry,
    parse_sticks,
)
from aeroworkbench.domain.aerodynamics import (
    VspaeroSettings,
    expected_stations,
    wing_references,
)
from aeroworkbench.domain.frames import Transform
from aeroworkbench.domain.model import WingComponent
from aeroworkbench.workers.openvsp import package_points

FIXTURE = Path(__file__).parent / "fixtures/openvsp"


class AerodynamicTests(unittest.TestCase):
    def setUp(self):
        self.native = json.loads((FIXTURE / "native-geometry.json").read_text())
        self.component = WingComponent.from_dict(self.native["component"])

    def test_known_references_units_handedness_and_scope(self):
        reference = wing_references(self.component)
        self.assertEqual(reference["span_m"], 1.1)
        self.assertAlmostEqual(reference["area_m2"], 0.176)
        self.assertAlmostEqual(reference["mac_m"], 0.1633333333333333)
        points = expected_stations(self.component)
        self.assertEqual(points[0]["points"], {"le": [0, 0, 0], "te": [0.2, 0, 0]})
        self.assertAlmostEqual(points[2]["points"]["le"][1], 0.55)
        self.assertGreater(points[2]["points"]["le"][0], 0)
        self.assertGreater(points[2]["points"]["te"][2], points[2]["points"]["le"][2])
        self.assertAlmostEqual(points[5]["points"]["le"][1], -0.55)
        with self.assertRaises(ValueError):
            wing_references(
                replace(self.component, transform=Transform(translation_mm=(1, 0, 0)))
            )

    def test_actual_exported_csv_matches_actual_native_brep_vertices(self):
        sticks = parse_sticks((FIXTURE / "asymmetric-geometry.csv").read_text())
        report = compare_geometry(sticks, self.native, wing_references(self.component))
        self.assertEqual(report["status"], "PASS")
        self.assertAlmostEqual(report["nominal_projected_area_m2"], 0.176)
        self.assertLess(
            max(max(r["errors_m"].values()) for r in report["stations"]), 1e-14
        )
        # Linear interpolation of rotated sections has a different chord integral;
        # the declared nominal planform reference is calculated at source stations.
        self.assertNotEqual(
            report["nominal_projected_area_m2"], report["tessellated_chord_integral_m2"]
        )

    def test_scale_mirror_and_native_reference_mismatch_are_rejected(self):
        original = parse_sticks((FIXTURE / "asymmetric-geometry.csv").read_text())
        for factor in (1000, -1):
            changed = copy.deepcopy(original)
            for stick in changed:
                for row in stick:
                    for field in ("lex", "tex"):
                        row[field] *= factor
            with self.assertRaisesRegex(ValueError, "station mismatch"):
                compare_geometry(changed, self.native, wing_references(self.component))
        native = copy.deepcopy(self.native)
        native["stations"][-1]["points"]["le"][0] += 0.01
        with self.assertRaises(ValueError):
            compare_geometry(original, native, wing_references(self.component))

    def test_incomplete_nonfinite_or_wrong_csv_inventory_refuses(self):
        raw = (FIXTURE / "asymmetric-geometry.csv").read_text()
        with self.assertRaises(ValueError):
            parse_sticks(raw.split("STICK_NODE")[0])
        # Explicit malformed fixture targets an exported stick coordinate.
        before, after = raw.split("STICK_NODE", 1)
        header, labels, first, *rest = after.splitlines()
        bad = (
            before
            + "STICK_NODE"
            + "\n".join((header, labels, "NaN" + first[first.index(",") :], *rest))
        )
        with self.assertRaises(ValueError):
            parse_sticks(bad)

    def test_actual_recorded_coefficients_loads_and_one_sample_qualification(self):
        raw = json.loads((FIXTURE / "api-results.json").read_text())
        points, checks = package_points(raw, VspaeroSettings((0, 4)))
        self.assertEqual(points[0]["CLi"], 0)
        self.assertIsNone(points[0]["last_step_cl_change"])
        self.assertEqual(points[0]["numerical_status"], "not_run")
        self.assertEqual(points[1]["numerical_status"], "passed")
        self.assertAlmostEqual(points[1]["CLi"], 0.333862319472)
        self.assertAlmostEqual(points[1]["CDi"], 0.005044284620)
        self.assertEqual(len(points[1]["spanwise"]["cl"]), 20)
        self.assertIn("not_run", {c["status"] for c in checks})
        self.assertNotIn("failed", {c["status"] for c in checks})

    def test_partial_misaligned_and_nonfinite_mandatory_results_refuse(self):
        original = json.loads((FIXTURE / "api-results.json").read_text())
        for kind in ("partial", "angle", "nonfinite", "load"):
            raw = copy.deepcopy(original)
            if kind == "partial":
                raw["VSPAERO_Polar"][0]["CLi"].pop()
            elif kind == "angle":
                raw["VSPAERO_Polar"][0]["Alpha"][-1] = 6
            elif kind == "nonfinite":
                raw["VSPAERO_Polar"][0]["CLi"][-1] = None
            else:
                raw["VSPAERO_Load"][0]["Chord"].pop()
            with self.assertRaises(ValueError):
                package_points(raw, VspaeroSettings((0, 4)))

    def test_small_explicit_analysis_manager_sequences_and_mesh_bounds(self):
        settings = VspaeroSettings((0, 2, 4))
        self.assertEqual(VspaeroSettings.from_dict(settings.to_dict()), settings)
        for changes in (
            dict(angles_deg=()),
            dict(angles_deg=(0, 1, 3)),
            dict(angles_deg=(0, 0)),
            dict(angles_deg=(11,)),
            dict(angles_deg=(0.0001,)),
            dict(tess_w=32),
            dict(wake_nodes=100),
            dict(wake_iterations=0),
        ):
            with self.assertRaises(ValueError):
                VspaeroSettings(**changes)

    def test_distribution_does_not_invent_a_missing_native_runtime(self):
        identity = VspDistribution(
            "/missing/native/openvsp", "a" * 64, "b" * 64, "c" * 64, "3.13.0", "2.5.4"
        )
        with self.assertRaisesRegex(ValueError, "missing or changed"):
            identity.verify_files()
        for changes in (
            dict(python_version="3.11.0"),
            dict(vspaero_version="6.0"),
            dict(api_sha256="guess"),
        ):
            with self.assertRaises(ValueError):
                replace(identity, **changes)
