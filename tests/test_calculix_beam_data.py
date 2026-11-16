"""Retained native DAT plus SYNTHETIC fields; tests never execute a solver."""

import hashlib
import json
import unittest
from pathlib import Path

from aeroworkbench.adapters.calculix_beam_data import (
    assess_output,
    fixed_stress_probe,
    parse_dat,
)
from aeroworkbench.adapters.calculix_beam_mesh import generate_mesh, mesh_from_dict
from aeroworkbench.domain.structures import (
    IsotropicMaterial,
    RectangularBeam,
    bending_stress_xx_Pa,
)


def synthetic_dat(mesh, beam, material):
    """SYNTHETIC exact beam-theory fields and an independently balanced force couple."""
    u = [" displacements (vx,vy,vz) for set NALL and time 1.0000000E+00"]
    for n, (x, _, z) in enumerate(mesh.nodes, 1):
        stiffness = material.youngs_modulus_Pa * beam.second_moment_y_m4
        wz = -x * x * (3 * beam.length_m - x) / (6 * stiffness)
        slope = -x * (2 * beam.length_m - x) / (2 * stiffness)
        u.append(f"{n:10d}" + "".join(f"{v:13.6E}" for v in (-z * slope, 0, wz)))
    rf = [" forces (fx,fy,fz) for set FIXED and time 1.0000000E+00"]
    z2 = sum(mesh.nodes[n - 1][2] ** 2 for n in mesh.fixed)
    for n in mesh.fixed:
        z = mesh.nodes[n - 1][2]
        values = (-beam.length_m * z / z2, 0, 1 / len(mesh.fixed))
        rf.append(f"{n:10d}" + "".join(f"{v:13.6E}" for v in values))
    s = [
        " stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz) "
        "for set EALL and time 1.0000000E+00"
    ]
    coords = [
        " global coordinates (elem, integ.pnt.,x,y,z) "
        "for set EALL and time 1.0000000E+00"
    ]
    for e in range(1, len(mesh.elements) + 1):
        for ip in range(1, 9):
            x, y, z = mesh.gauss_point(e, ip)
            stress = (
                bending_stress_xx_Pa(beam, material, -1, x, z),
                0,
                0,
                -0.1,
                -0.2,
                -0.3,
            )
            s.append(f"{e:10d}{ip:4d}" + "".join(f"{v:13.6E}" for v in stress))
            coords.append(f"{e:10d}{ip:4d}" + "".join(f"{v:13.6E}" for v in (x, y, z)))
    return (
        "\n\n".join("\n".join(table) for table in (u, rf, s, coords)) + "\n"
    ).encode()


class BeamDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.beam = RectangularBeam(1, 0.02, 0.02)
        cls.material = IsotropicMaterial(
            "SYNTHETIC verification material",
            200e9,
            0.3,
            7850,
            "SYNTHETIC test definition",
        )
        cls.mesh = generate_mesh(cls.beam, (10, 1, 1))
        cls.raw = synthetic_dat(cls.mesh, cls.beam, cls.material)

    def test_all_documented_tables_and_consecutive_negative_fields_parse(self):
        data = parse_dat(self.raw, self.mesh)
        self.assertEqual(len(data.displacements), 128)
        self.assertEqual(len(data.reactions), 8)
        self.assertEqual(len(data.stresses), 80)
        self.assertEqual(data.stresses[1, 1][3:], (-0.1, -0.2, -0.3))
        report = assess_output(self.beam, self.material, self.mesh, data, -1, fine=True)
        self.assertEqual(report["status"], "PASS")
        self.assertAlmostEqual(
            report["tip_area_average_displacement_z_m"], -0.000125, delta=1e-12
        )
        self.assertLess(report["equilibrium"]["moment_normalized_L2"], 1e-5)
        self.assertEqual(report["stress"]["native_region_samples"], 16)
        self.assertEqual(report["physical_validation"], "not_validated")

    def test_observed_single_step_prologue_is_strict_not_ignored_text(self):
        prologue = b"\n S T E P       1\n\n INCREMENT     1\n\n"
        parsed = parse_dat(prologue + self.raw, self.mesh)
        self.assertEqual(len(parsed.stresses), 80)
        for bad in (
            prologue.replace(b"P       1", b"P       2"),
            b"INCREMENT 1\n",
            b"S T E P 1\n",
            prologue + prologue,
        ):
            with self.subTest(prologue=bad), self.assertRaises(ValueError):
                parse_dat(bad + self.raw, self.mesh)

    def test_actual_failed_first_parser_fixture_replays_without_promoting_job(self):
        root = Path(__file__).parent / "fixtures/calculix-beam-native"
        provenance = json.loads((root / "provenance.json").read_text())
        for name, item in provenance["files"].items():
            self.assertEqual(
                hashlib.sha256((root / name).read_bytes()).hexdigest(), item["sha256"]
            )
        mesh = mesh_from_dict(
            json.loads((root / "first-coarse-mesh.json").read_text()), self.beam
        )
        data = parse_dat((root / "first-coarse.dat").read_bytes(), mesh)
        report = assess_output(self.beam, self.material, mesh, data, -1)
        self.assertEqual(len(data.stresses), 80)
        self.assertAlmostEqual(
            report["tip_area_average_displacement_z_m"],
            -0.00012345360666666668,
            delta=1e-15,
        )
        self.assertEqual(provenance["original_job_state"], "failed")
        self.assertFalse(provenance["accepted_result_present"])

    def test_fixed_physical_probes_are_interpolated_without_extrapolation(self):
        for divisions in ((10, 1, 1), (20, 2, 2), (40, 4, 4)):
            mesh = generate_mesh(self.beam, divisions)
            data = parse_dat(synthetic_dat(mesh, self.beam, self.material), mesh)
            for z in (0.005, -0.005):
                value = fixed_stress_probe(mesh, data, (0.5, 0, z))
                self.assertFalse(value["extrapolation"])
                self.assertFalse(value["native_exact_sample"])
                self.assertEqual(value["sample_count"], 8)
                self.assertAlmostEqual(
                    value["Sxx_Pa"], 187500 * (1 if z > 0 else -1), delta=0.2
                )
            with self.assertRaisesRegex(ValueError, "extrapolation"):
                fixed_stress_probe(mesh, data, (0, 0, 0.005))

    def test_missing_duplicate_or_nonfinite_output_cannot_pass(self):
        text = self.raw.decode()
        variants = (
            text.replace("forces (fx,fy,fz)", "UNKNOWN FORCE TABLE"),
            text + text,
            text.replace("1.0000000E+00", "2.0000000E+00", 1),
            text.replace("0.000000E+00", "NaN", 1),
            text.replace("0.000000E+00", "*************", 1),
        )
        for value in variants:
            with self.subTest(prefix=value[:40]), self.assertRaises(ValueError):
                parse_dat(value.encode(), self.mesh)

    def test_swapped_gauss_coordinates_are_rejected_before_stress_mapping(self):
        lines = self.raw.decode().splitlines()
        start = (
            next(i for i, line in enumerate(lines) if "global coordinates" in line) + 1
        )
        a, b = lines[start + 2], lines[start + 3]
        lines[start + 2], lines[start + 3] = a[:14] + b[14:], b[:14] + a[14:]
        with self.assertRaisesRegex(ValueError, "Gauss coordinates"):
            parse_dat(("\n".join(lines) + "\n").encode(), self.mesh)

    def test_balanced_force_without_moment_and_wrong_displacement_cannot_be_green(self):
        data = parse_dat(self.raw, self.mesh)
        for n in data.reactions:
            data.reactions[n] = (0, 0, 1 / len(self.mesh.fixed))
        report = assess_output(self.beam, self.material, self.mesh, data, -1)
        self.assertLess(report["equilibrium"]["force_normalized_L2"], 1e-12)
        self.assertAlmostEqual(report["equilibrium"]["moment_normalized_L2"], 1)
        self.assertEqual(report["status"], "FAIL")
        for n in data.displacements:
            ux, uy, uz = data.displacements[n]
            data.displacements[n] = (ux, uy, -uz)
        report = assess_output(self.beam, self.material, self.mesh, data, -1, fine=True)
        failures = {c["name"] for c in report["checks"] if c["status"] == "FAIL"}
        self.assertIn("tip_displacement_direction", failures)
        self.assertIn("fine_tip_Euler_Bernoulli", failures)


if __name__ == "__main__":
    unittest.main()
