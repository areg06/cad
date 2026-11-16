"""SYNTHETIC 3D CSV/scales tests; official input identity, no engine or full graph."""

import csv
import io
import math
import unittest
from pathlib import Path

from aeroworkbench.adapters.su2_wing_data import (
    HISTORY_REQUIRED,
    MESH_NAME,
    MESH_SHA256,
    SECTION_BYTES,
    SECTION_SHA256,
    SURFACE_HEADERS,
    actual_scales,
    checksum,
    evaluate_regression,
    extract_wall_geometry,
    mesh_sections,
    parse_history,
    parse_surface,
    reference_scales,
    surface_to_si,
)

REFERENCE = Path(__file__).resolve().parents[1] / "benchmarks/cfd-wing"


def csv_bytes(rows, headers=None):
    headers = list(headers or rows[0])
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows([row[k] for k in headers] for row in rows)
    return stream.getvalue().encode()


def synthetic_history(count=11):
    angle = math.radians(3.06)
    lift, drag = 0.277086, 0.006619
    row = {k: 0.0 for k in HISTORY_REQUIRED}
    row.update(
        {
            "rms[Rho]": -4.825509,
            "rms[RhoE]": -4.205271,
            "RefForce": 0.375,
            "CL": lift,
            "CD": drag,
            "CFx": drag * math.cos(angle) - lift * math.sin(angle),
            "CFz": drag * math.sin(angle) + lift * math.cos(angle),
        }
    )
    return [{**row, "Inner_Iter": i} for i in range(count)]


def synthetic_surface(geometry):
    p = reference_scales()["freestream_pressure_nondimensional"]
    return [
        dict(zip(SURFACE_HEADERS, (i, *point, 1, 1, 0, 0, 3, p, 1, 0.8395, 0, 1, 0, 0)))
        for i, point in zip(geometry["point_ids"], geometry["points"])
    ]


class WingDataTests(unittest.TestCase):
    def test_actual_source_prefix_and_wall_extraction_is_not_graph_validation(self):
        raw = (REFERENCE / MESH_NAME).read_bytes()
        prefix, identity = mesh_sections(raw)
        geometry = extract_wall_geometry(raw)
        self.assertEqual(len(prefix), SECTION_BYTES)
        self.assertEqual(checksum(prefix), SECTION_SHA256)
        self.assertEqual(identity["raw_sha256"], MESH_SHA256)
        self.assertEqual(len(geometry["point_ids"]), 2871)
        self.assertEqual(len(geometry["triangles"]), 5640)
        self.assertEqual(geometry["frame"], "cfd_aft_right_up")
        self.assertIn("full topology separate", geometry["validation"])
        with self.assertRaisesRegex(ValueError, "Exact supplied"):
            mesh_sections(raw[:-1] + b"x")

    def test_all_three_components_and_whole_wall_ids_required(self):
        geometry = {"point_ids": [10, 20], "points": [[0, 0, 0], [0.8, 1.2, 0.01]]}
        rows = synthetic_surface(geometry)
        parsed = parse_surface(csv_bytes(rows), geometry)
        self.assertEqual(parsed[1]["z"], 0.01)
        self.assertEqual(
            surface_to_si(parsed)[0]["velocity_x_m_s"],
            reference_scales()["velocity_m_s"],
        )
        for damaged, reason in (
            (rows[:1], "complete"),
            ([rows[0], rows[0]], "Duplicate"),
            ([{**rows[0], "z": 0.01}, rows[1]], "coordinate"),
            ([{**rows[0], "Pressure_Coefficient": 0.1}, rows[1]], "Cp/pressure"),
            ([{**rows[0], "Velocity_z": float("nan")}, rows[1]], "finite"),
        ):
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ValueError, reason),
            ):
                parse_surface(csv_bytes(damaged), geometry)

    def test_history_3d_required_finite_contiguous_and_padding(self):
        rows = synthetic_history()
        raw = csv_bytes(rows)
        first, rest = raw.split(b"\r\n", 1)
        padded = b", ".join(b'  "' + k.strip(b'"') + b'"  ' for k in first.split(b","))
        self.assertEqual(len(parse_history(padded + b"\n" + rest)), 11)
        for damaged, reason in (
            ([{**rows[0], "Inner_Iter": 1}], "contiguous"),
            ([{**rows[0], "rms[RhoW]": float("nan")}], "finite"),
            ([{k: v for k, v in rows[0].items() if k != "CMy"}], "headers"),
        ):
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ValueError, reason),
            ):
                parse_history(csv_bytes(damaged))

    def test_freestream_velocity_one_scale_and_native_area_not_SI_q(self):
        scales = reference_scales()
        self.assertAlmostEqual(scales["velocity_m_s"], 285.6793556404623)
        self.assertAlmostEqual(scales["dynamic_pressure_Pa"], 49986.882631875)
        actual = actual_scales(synthetic_history(), b"Reference area = 0.75 m^2.\n")
        self.assertEqual(actual["reference_area_m2"], 0.75)
        self.assertEqual(actual["dynamic_pressure_nondimensional"], 0.5)
        with self.assertRaisesRegex(ValueError, "disagree"):
            actual_scales(synthetic_history(), b"Reference area = 0.80 m^2.\n")
        with self.assertRaisesRegex(ValueError, "Unique"):
            actual_scales(synthetic_history(), b"no area print")

    def test_only_serial_release_targets_can_pass_and_not_convergence(self):
        targets = (-4.825509, -4.205271, 0.277086, 0.006619)
        result = evaluate_regression(targets, returncode=0)
        self.assertEqual(result["status"], "PASS")
        self.assertFalse(result["convergence_claim"])
        self.assertEqual(evaluate_regression(targets, returncode=1)["status"], "FAIL")
        self.assertEqual(
            evaluate_regression((-4, -4, 0.3, 0.01), returncode=0)["status"], "FAIL"
        )


if __name__ == "__main__":
    unittest.main()
