"""Portable condition/actual-recorded-output tests, not live XFOIL execution."""

import hashlib
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.xfoil import (
    XfoilBinary,
    capture_case,
    case_settings,
    command_script,
    parse_polar,
    parse_pressure,
    verify_case_inputs,
)
from aeroworkbench.domain.airfoil import import_airfoil, naca4
from aeroworkbench.domain.airfoil_analysis import (
    AirfoilConditions,
    AirfoilSweep,
    Atmosphere,
)
from aeroworkbench.domain.jobs import GeometryStamp, JobSpec, canonical, geometry_digest
from aeroworkbench.domain.model import GeometryRevision, Project, WingComponent
from aeroworkbench.domain.validation import new_id

FIXTURE = Path(__file__).parent / "fixtures/xfoil"


class AirfoilAnalysisTests(unittest.TestCase):
    def test_solver_input_and_captured_provenance_cannot_disagree(self):
        binary = XfoilBinary("/unavailable/test-only-xfoil", "a" * 64)
        raw = (
            (Path(__file__).parent / "fixtures/diamond.awbfoil")
            .read_bytes()
            .decode()
            .replace("\n", "\r\n")
        )
        profile = import_airfoil(raw, "CRLF fixture; no live solver execution")
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(XfoilBinary, "verify_file"),
        ):
            spec, paths = capture_case(
                Path(root) / "inputs",
                binary,
                profile,
                AirfoilConditions(0.2, 500000, 0),
                AirfoilSweep(),
                project_id=new_id(),
                revision_id=new_id(),
            )
            verify_case_inputs(spec, Path(root) / "inputs")
            self.assertEqual(paths["original-source.txt"].read_bytes(), raw.encode())
            paths["airfoil.dat"].write_text("AWB_isolated_2D\nchanged coordinates\n")
            with self.assertRaisesRegex(ValueError, "coordinates differ"):
                verify_case_inputs(spec, Path(root) / "inputs")
            wrong = replace(spec.operating_conditions[0], value=100000)
            with self.assertRaisesRegex(ValueError, "operating provenance"):
                case_settings(
                    replace(
                        spec, operating_conditions=(wrong, spec.operating_conditions[1])
                    )
                )

    def test_canonical_root_binding_checks_component_profile_and_physical_chord(self):
        binary = XfoilBinary("/unavailable/test-only-xfoil", "a" * 64)
        component = WingComponent()
        project = Project(geometry=GeometryRevision(components=(component,)))
        stamp = GeometryStamp(
            project.id,
            project.geometry.id,
            geometry_digest(project.geometry),
            "canonical_project_geometry",
            "mm",
            "aircraft_frd",
            "deg",
        )
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(XfoilBinary, "verify_file"),
        ):
            for name, profile, chord, identifier, valid in (
                ("correct", naca4(), 0.2, component.id, True),
                ("wrong-profile", naca4("2412"), 0.2, component.id, False),
                ("wrong-chord", naca4(), 0.3, component.id, False),
                ("wrong-object", naca4(), 0.2, new_id(), False),
            ):

                def capture():
                    return capture_case(
                        Path(root) / name,
                        binary,
                        profile,
                        AirfoilConditions(chord, 500000, 0),
                        AirfoilSweep(),
                        project_id=project.id,
                        revision_id=project.geometry.id,
                        source_component_id=identifier,
                        source_geometry=(
                            stamp,
                            canonical(project.geometry.to_dict()).encode(),
                        ),
                    )

                if valid:
                    spec, _ = capture()
                    verify_case_inputs(spec, Path(root) / name)
                else:
                    with self.assertRaises(ValueError):
                        capture()

    def test_dimensional_conditions_derive_and_cross_check_independent_relations(self):
        air = Atmosphere(1.225, 1.8e-5, 340, "assumed fixture air, not measured")
        case = AirfoilConditions(0.2, speed_m_s=30, atmosphere=air)
        self.assertAlmostEqual(case.reynolds, 408333.3333333333)
        self.assertAlmostEqual(case.mach, 0.08823529411764706)
        self.assertEqual(AirfoilConditions.from_dict(case.to_dict()), case)
        self.assertEqual(replace(case, reynolds=408333.3333333333), case)
        for changes in (dict(reynolds=500000), dict(mach=0.2), dict(chord_m=0.3)):
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                replace(case, **changes)

    def test_missing_inconsistent_nonfinite_or_unsupported_conditions_refuse(self):
        for kwargs in (
            {},
            dict(speed_m_s=30),
            dict(reynolds=500000),
            dict(reynolds=0, mach=0),
            dict(reynolds=500000, mach=0.8),
            dict(reynolds=float("nan"), mach=0),
            dict(reynolds=True, mach=0),
            dict(
                reynolds=500000, mach=0, atmosphere=Atmosphere(1, 1e-5, 340, "fixture")
            ),
        ):
            with self.assertRaises(ValueError):
                AirfoilConditions(0.2, **kwargs)
        self.assertEqual(AirfoilConditions(0.2, 500000, 0).speed_m_s, None)

    def test_small_gradual_sequences_transition_and_explicit_roundtrip(self):
        sweep = AirfoilSweep(
            (-2, -1, 0, 1), ncrit=7, trip_top_xc=0.1, trip_bottom_xc=0.2
        )
        self.assertEqual(AirfoilSweep.from_dict(sweep.to_dict()), sweep)
        self.assertEqual(AirfoilSweep((2, 1, 0)).angles_deg, (2, 1, 0))
        for kwargs in (
            dict(angles_deg=()),
            dict(angles_deg=(0, 4)),
            dict(angles_deg=(0, 1, 0)),
            dict(angles_deg=(0, 0)),
            dict(angles_deg=(0.0001,)),
            dict(angles_deg=(31,)),
            dict(ncrit=0),
            dict(trip_top_xc=-0.1),
            dict(panels=600),
            dict(iteration_limit=0),
        ):
            with self.assertRaises(ValueError):
                AirfoilSweep(**kwargs)

    def test_actual_recorded_polar_coefficients_and_pressure(self):
        conditions = AirfoilConditions(1, 500000, 0)
        points = parse_polar(
            (FIXTURE / "native-4412.polar").read_text(), conditions, AirfoilSweep()
        )
        self.assertEqual([p["status"] for p in points], ["converged"] * 4)
        self.assertEqual(
            (points[-1]["cl"], points[-1]["cd"], points[-1]["cm_c4"]),
            (0.7995, 0.00824, -0.1011),
        )
        pressure = parse_pressure((FIXTURE / "native-4412.cp").read_text(), 160)
        self.assertEqual(len(pressure), 160)
        self.assertEqual(pressure[0], {"x_c": 1, "cp": 0.18246})
        self.assertLess(min(row["cp"] for row in pressure), -1)

    def test_missing_points_stay_gaps_and_wrong_or_invalid_output_refuses(self):
        raw = (FIXTURE / "native-4412.polar").read_text()
        conditions = AirfoilConditions(1, 500000, 0)
        # Labelled parser fixture deletion; live nonconvergence is checked separately.
        missing = "\n".join(
            line for line in raw.splitlines() if not line.strip().startswith("1.000")
        )
        points = parse_polar(missing, conditions, AirfoilSweep())
        self.assertEqual(points[1]["status"], "nonconverged")
        self.assertIsNone(points[1]["cl"])
        for broken in (
            raw.replace("0.500 e 6", "0.100 e 6"),
            raw + " 2.000 1 1 1 1 1 1\n",
            raw.replace("0.7995", "NaN"),
            raw.replace("0.00824", "-0.00824"),
            raw.replace("alpha    CL", "wrong    CL"),
        ):
            with self.assertRaises(ValueError):
                parse_polar(broken, conditions, AirfoilSweep())
        with self.assertRaises(ValueError):
            parse_pressure((FIXTURE / "native-4412.cp").read_text(), 161)

    def test_source_capture_has_separate_physical_chord_and_normalized_coordinates(
        self,
    ):
        # Explicit mocked dependency identity. No fake executable is run.
        binary = XfoilBinary("/unavailable/test-only-xfoil", "a" * 64)
        profile = naca4("0012")
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(XfoilBinary, "verify_file"),
        ):
            spec, sources = capture_case(
                Path(root) / "input",
                binary,
                profile,
                AirfoilConditions(0.2, 500000, 0),
                AirfoilSweep(),
                project_id=new_id(),
                revision_id=new_id(),
            )
            self.assertEqual(JobSpec.from_dict(spec.to_dict()), spec)
            self.assertEqual(spec.geometry.length_unit, "1")
            self.assertEqual(spec.reference_quantities[0].value, 0.2)
            self.assertEqual(
                spec.geometry.sha256,
                hashlib.sha256(sources["geometry.json"].read_bytes()).hexdigest(),
            )
            self.assertEqual(
                sources["original-source.txt"].read_text(), profile.source.original_text
            )
            self.assertTrue(
                sources["airfoil.dat"].read_text().startswith("AWB_isolated_2D\n1 0\n")
            )
            self.assertEqual(case_settings(spec)[1].chord_m, 0.2)
            script = command_script(AirfoilConditions(0.2, 500000, 0), AirfoilSweep())
            self.assertIn("VISC 500000\n", script)
            self.assertNotIn("SCAL", script)
