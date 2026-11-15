"""Actual official INPUT files; all CSV/screen examples are SYNTHETIC/injected.

These portable parser/criteria tests never launch SU2, and are not live CFD or
physical validation evidence. Official numerical targets remain unchanged.
"""

import csv
import hashlib
import io
import json
import math
import unittest
from pathlib import Path

from aeroworkbench.adapters.su2_data import (
    HISTORY_REQUIRED,
    MAX_CONFIG_BYTES,
    MAX_CSV_BYTES,
    MAX_MESH_BYTES,
    MAX_SCREEN_BYTES,
    REFERENCE_CONFIG_SHA256,
    REFERENCE_MESH_SHA256,
    REGRESSION_TARGETS,
    SURFACE_HEADERS,
    evaluate_convergence,
    evaluate_regression,
    parse_config,
    parse_history,
    parse_mesh,
    parse_screen_regression,
    parse_surface,
    reference_scales,
    surface_to_si,
)

FIXTURE = Path(__file__).parent / "fixtures/su2"
SYNTHETIC_HISTORY_HEADERS = ("Inner_Iter", "rms[Rho]", "rms[RhoE]", "CL", "CD", "CMz")


def synthetic_csv(headers, rows, *, float_format=".15g"):
    stream = io.StringIO()
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(
            [format(v, float_format) if isinstance(v, float) else v for v in row]
        )
    return stream.getvalue()


def synthetic_history(count=101, **changes):
    """Injected stable sequence; not a sample from an actual SU2 execution."""
    rows = []
    for i in range(count):
        row = {
            "Inner_Iter": i,
            "rms[Rho]": -10.1,
            "rms[RhoE]": -8.0,
            "CL": 0.273,
            "CD": 0.0097,
            "CMz": -0.04,
        }
        row.update(changes)
        rows.append(row)
    return rows


def history_csv(rows):
    return synthetic_csv(
        SYNTHETIC_HISTORY_HEADERS,
        [[row[k] for k in SYNTHETIC_HISTORY_HEADERS] for row in rows],
    )


def synthetic_surface(mesh):
    """Injected nondimensional primitive states on actual input coordinates."""
    result = []
    q = 0.5 * 1.4 * 0.8**2
    velocity = 0.8 * math.sqrt(1.4)
    u = velocity * math.cos(math.radians(1.25))
    v = velocity * math.sin(math.radians(1.25))
    for node in reversed(mesh.wall_node_ids):
        x, y = mesh.points[node]
        cp = -0.2 + 0.1 * x
        p = 1 + q * cp
        result.append(
            {
                "PointID": node,
                "x": x,
                "y": y,
                "Density": 1.0,
                "Momentum_x": u,
                "Momentum_y": v,
                "Energy": p / (1.4 - 1) + velocity**2 / 2,
                "Pressure": p,
                "Temperature": p,
                "Mach": velocity / math.sqrt(1.4 * p),
                "Pressure_Coefficient": cp,
                "Velocity_x": u,
                "Velocity_y": v,
            }
        )
    return result


def surface_csv(rows, headers=SURFACE_HEADERS):
    # SYNTHETIC data in actual CSU2FileWriter syntax: quoted names, integer
    # PointID, then unquoted scientific fields with15 digits after the decimal.
    lines = [",".join(json.dumps(key) for key in headers)]
    for row in rows:
        lines.append(
            ", ".join(
                format(row[key], ".15e")
                if key != "PointID" and isinstance(row[key], float)
                else str(row[key])
                for key in headers
            )
        )
    return "\n".join(lines) + "\n"


class Su2DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh_bytes = (FIXTURE / "mesh_NACA0012_inv.su2").read_bytes()
        cls.mesh_text = cls.mesh_bytes.decode("ascii")
        cls.mesh = parse_mesh(cls.mesh_bytes)

    def test_actual_supplied_inputs_identity_topology_and_exact_wall_geometry(self):
        receipt = json.loads((FIXTURE / "provenance.json").read_text())
        self.assertIn("NOT SOLVER OUTPUT", receipt["classification"])
        for record in receipt["files"]:
            raw = (FIXTURE / record["file"]).read_bytes()
            self.assertEqual(len(raw), record["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), record["sha256"])
        mesh = self.mesh
        self.assertEqual(mesh.sha256, REFERENCE_MESH_SHA256)
        self.assertEqual((len(mesh.points), len(mesh.triangles)), (5233, 10216))
        self.assertEqual((len(mesh.airfoil_edges), len(mesh.farfield_edges)), (200, 50))
        self.assertEqual(mesh.wall_node_ids[:4], (0, 199, 198, 197))
        self.assertEqual(len(set(mesh.wall_node_ids)), 200)
        self.assertEqual(mesh.minimum_triangle_area, 4.140438085621157e-08)
        report = mesh.report()
        self.assertEqual(report["markers"]["airfoil"]["bounds_xy"][0], [0.0, 1.0])
        geometry = mesh.wall_geometry()
        self.assertEqual(geometry["source_mesh_sha256"], REFERENCE_MESH_SHA256)
        self.assertEqual(geometry["frame"], "airfoil_xy_aft_up")
        self.assertEqual(geometry["length_unit"], "m")
        # Independently select original point records by explicit native IDs.
        point_section = self.mesh_text.split("NPOIN= 5233\n", 1)[1]
        source_points = [
            tuple(map(float, line.split()[:2]))
            for line in point_section.splitlines()[:5233]
        ]
        self.assertEqual(
            geometry["points"], [list(source_points[i]) for i in geometry["node_ids"]]
        )

    def test_mesh_refuses_invalid_indices_cells_boundaries_and_bounds(self):
        text = self.mesh_text
        mutations = {
            "3D": text.replace("NDIME= 2", "NDIME= 3", 1),
            "quad": text.replace("5\t417\t69\t311\t0", "9\t417\t69\t311\t0", 1),
            "cell index": text.replace("5\t417\t69\t311\t0", "5\t5233\t69\t311\t0", 1),
            "duplicate ID": text.replace("5\t302\t55\t56\t1", "5\t302\t55\t56\t0", 1),
            "negative area": text.replace(
                "5\t417\t69\t311\t0", "5\t69\t417\t311\t0", 1
            ),
            "nonfinite": text.replace("9.997500181200000e-01", "nan", 1),
            "point ID": text.replace(
                "-3.632896519016437e-05\t0", "-3.632896519016437e-05\t1", 1
            ),
            "duplicate edge": text.replace("3\t0\t1\n", "3\t199\t0\n", 1),
            "false boundary": text.replace("3\t0\t1\n", "3\t0\t2\n", 1),
            "missing marker": text.replace(
                "MARKER_TAG= farfield", "MARKER_TAG= airfoil", 1
            ),
            "truncated": text.rsplit("\n", 4)[0],
            "extra section": text + "NDIME= 2\n",
        }
        for name, bad in mutations.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                parse_mesh(bad)
        with self.assertRaises(ValueError):
            parse_mesh(b" " * (MAX_MESH_BYTES + 1))

    def test_mesh_refuses_multiple_closed_wall_cycles_even_when_edges_are_real(self):
        # SYNTHETIC two disjoint triangular annuli, each with positive cells
        # and genuine marked cell boundaries. The wall contains two cycles.
        points = [
            (-2.0, -2.0),
            (2.0, -2.0),
            (0.0, 2.0),
            (-0.5, -0.5),
            (0.5, -0.5),
            (0.0, 0.5),
        ]
        points += [(x + 10, y) for x, y in points]
        cells, wall, outer = [], [], []
        for offset in (0, 6):
            for i in range(3):
                j = (i + 1) % 3
                cells.extend(
                    (
                        (offset + i, offset + j, offset + 3 + j),
                        (offset + i, offset + 3 + j, offset + 3 + i),
                    )
                )
                wall.append((offset + 3 + i, offset + 3 + j))
                outer.append((offset + i, offset + j))
        text = "NDIME=2\nNELEM=12\n"
        text += "".join(f"5 {a} {b} {c} {i}\n" for i, (a, b, c) in enumerate(cells))
        text += "NPOIN=12\n"
        text += "".join(f"{x} {y} {i}\n" for i, (x, y) in enumerate(points))
        text += "NMARK=2\n"
        for name, edges in (("airfoil", wall), ("farfield", outer)):
            text += f"MARKER_TAG={name}\nMARKER_ELEMS=6\n"
            text += "".join(f"3 {a} {b}\n" for a, b in edges)
        with self.assertRaisesRegex(ValueError, "single closed cycle"):
            parse_mesh(text)

    def test_config_is_single_line_unique_bounded_and_preserves_source_values(self):
        raw = (FIXTURE / "inv_NACA0012_Roe.cfg").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REFERENCE_CONFIG_SHA256)
        config = parse_config(raw)
        self.assertEqual(config["SOLVER"], "EULER")
        self.assertEqual(config["FREESTREAM_TEMPERATURE"], "288.15")
        self.assertEqual(config["CONV_NUM_METHOD_FLOW"], "ROE")
        self.assertEqual(config["REF_DIMENSIONALIZATION"], "FREESTREAM_PRESS_EQ_ONE")
        self.assertEqual(
            parse_config("%comment\r\nITER = 21 %capture\r\n"), {"ITER": "21"}
        )
        for bad in (
            "",
            "ITER=21\nITER=22",
            "ITER 21",
            "ITER=",
            "iter=21",
            "MARKER_EULER=(airfoil\n)",
            "X=)x(",
            "X=a=b",
            "X=nan\x00",
            "X=nonascii\u00e9",
            "X=x\\\n",
            " " * (MAX_CONFIG_BYTES + 1),
        ):
            with self.subTest(bad=bad[:40]), self.assertRaises(ValueError):
                parse_config(bad)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            parse_config("UNKNOWN=1", allowed_keys={"ITER"})

    def test_synthetic_history_rejects_missing_duplicate_and_nonfinite(self):
        rows = synthetic_history(21)
        headers = tuple(reversed(SYNTHETIC_HISTORY_HEADERS))
        parsed = parse_history(
            synthetic_csv(headers, [[r[k] for k in headers] for r in rows])
        )
        self.assertEqual(parsed[20]["Inner_Iter"], 20)
        self.assertEqual(parsed[20]["CMz"], -0.04)  # Native sign preserved.
        for bad in (
            history_csv(rows).replace('"CL"', '"CD"', 1),
            synthetic_csv(headers[1:], [[r[k] for k in headers[1:]] for r in rows]),
            history_csv([rows[0], rows[0]]),
            history_csv([rows[0], rows[2]]),
            history_csv([{**rows[0], "CD": "nan"}]),
            history_csv([{**rows[0], "CD": "1_0"}]),
            history_csv([{**rows[0], "CD": ""}]),
            history_csv([{**rows[0], "Inner_Iter": "0.0"}]),
            history_csv(rows) + "1,2\n",
            '"Inner_Iter","CL\n',
            " " * (MAX_CSV_BYTES + 1),
        ):
            with self.subTest(bad=bad[:80]), self.assertRaises(ValueError):
                parse_history(bad)
        self.assertTrue(HISTORY_REQUIRED <= parsed[0].keys())

    def test_synthetic_surface_matches_native_ids_print_precision_and_explicit_si(self):
        # Deliberately reverse both node order and column order: association
        # depends on native PointID values and headers, never matching row positions.
        injected = synthetic_surface(self.mesh)
        self.assertEqual(SURFACE_HEADERS[0], "PointID")
        self.assertRegex(surface_csv(injected), r", [-+]?\d\.\d{15}e[-+]\d+")
        parsed = parse_surface(
            surface_csv(injected, tuple(reversed(SURFACE_HEADERS))), self.mesh
        )
        self.assertEqual(parsed[0]["PointID"], self.mesh.wall_node_ids[-1])
        self.assertEqual(len(parsed), 200)
        original = tuple(dict(row) for row in parsed)
        converted = surface_to_si(parsed)
        scales = reference_scales()
        first = parsed[0]
        self.assertAlmostEqual(converted[0]["pressure_Pa"], first["Pressure"] * 101325)
        self.assertAlmostEqual(
            converted[0]["temperature_K"], first["Temperature"] * 288.15
        )
        self.assertAlmostEqual(
            converted[0]["density_kg_m3"],
            first["Density"] * 101325 / (287.058 * 288.15),
        )
        self.assertAlmostEqual(
            converted[0]["velocity_x_m_s"],
            first["Velocity_x"] * math.sqrt(287.058 * 288.15),
        )
        self.assertEqual(converted[0]["point_id"], first["PointID"])
        self.assertEqual(converted[0]["cp"], first["Pressure_Coefficient"])
        self.assertAlmostEqual(scales["freestream_speed_m_s"], 272.2376230046097)
        self.assertAlmostEqual(scales["dynamic_pressure_Pa"], 45393.6)
        self.assertEqual(parsed, original)
        self.assertAlmostEqual(
            converted[0]["cp"],
            (converted[0]["pressure_Pa"] - 101325) / 45393.6,
            places=12,
        )

    def test_synthetic_surface_refuses_wrong_nodes_units_and_cp(self):
        rows = synthetic_surface(self.mesh)
        mutations = []
        mutations.append(rows[:-1])
        mutations.append([rows[0], *rows[:-1]])
        for changes in (
            {"PointID": 5000},
            {"PointID": "1.0"},
            {"x": rows[0]["x"] + 1e-9},
            {"Pressure_Coefficient": rows[0]["Pressure_Coefficient"] + 1e-10},
            {"Pressure": rows[0]["Pressure"] * 101325},
            {"Temperature": "inf"},
            {"Density": -1.0},
            {"Energy": 0.0},
        ):
            mutations.append([{**rows[0], **changes}, *rows[1:]])
        for bad in mutations:
            with self.subTest(first=bad[0]), self.assertRaises(ValueError):
                parse_surface(surface_csv(bad), self.mesh)
        with self.assertRaises(ValueError):
            parse_surface(surface_csv(rows, SURFACE_HEADERS[:-1]), self.mesh)
        with self.assertRaises(ValueError):
            parse_surface(
                surface_csv(rows).replace('"PointID"', '"Point"', 1), self.mesh
            )

    def test_synthetic_screen_selects_only_unique_native_iteration_last_four(self):
        values = " | ".join(format(v, ".6f") for v in REGRESSION_TARGETS)
        row = f"|20| {values} |\n"
        text = "ignored |20|1|2|3|4|\n----- Begin Solver -----\n"
        text += "|Inner_Iter|rms[Rho]|rms[RhoE]|CL|CD|\n|19|1|2|3|4|\n" + row
        self.assertEqual(parse_screen_regression(text), REGRESSION_TARGETS)
        for bad in (
            row,
            "Begin Solver\n",
            text + row,
            text + "Begin Solver\n",
            "Begin Solver\n|20|1|2|3|\n",
            "Begin Solver\n|20|nan|2|3|4|\n",
            " " * (MAX_SCREEN_BYTES + 1),
        ):
            with self.subTest(bad=bad[:80]), self.assertRaises(ValueError):
                parse_screen_regression(bad)

    def test_synthetic_regression_uses_absolute_frozen_targets_and_exit(self):
        result = evaluate_regression(REGRESSION_TARGETS, returncode=0)
        self.assertEqual(result["status"], "pass")
        self.assertFalse(result["convergence_claim"])
        self.assertEqual(result["physical_validation"], "not_validated")
        inside = (*REGRESSION_TARGETS[:3], REGRESSION_TARGETS[3] + 0.9e-5)
        outside = (*REGRESSION_TARGETS[:3], REGRESSION_TARGETS[3] + 1.1e-5)
        self.assertEqual(evaluate_regression(inside, returncode=0)["status"], "pass")
        self.assertEqual(evaluate_regression(outside, returncode=0)["status"], "fail")
        for exit_status in (1, None, True):
            self.assertEqual(
                evaluate_regression(REGRESSION_TARGETS, returncode=exit_status)[
                    "status"
                ],
                "fail",
            )
        for values in ((0.0,), (math.nan, 0.0, 0.0, 0.0)):
            with self.assertRaises(ValueError):
                evaluate_regression(values, returncode=0)

    def test_synthetic_convergence_requires_residual_stability_and_exit(self):
        rows = synthetic_history()
        result = evaluate_convergence(parse_history(history_csv(rows)), returncode=0)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(
            result["coefficient_normalized_means"], {"CL": 0.0, "CD": 0.0, "CMz": 0.0}
        )
        self.assertIn("native CMz", result["moment_convention"])
        earlier_transient = synthetic_history(201)
        earlier_transient[0]["CL"] = 100.0
        self.assertEqual(
            evaluate_convergence(earlier_transient, returncode=0)["status"], "pass"
        )
        # Threshold is inclusive for native residual; coefficient threshold is
        # exclusive. No all-residual convergence criterion has been invented.
        self.assertEqual(
            evaluate_convergence(
                synthetic_history(**{"rms[Rho]": -10.0}), returncode=0
            )["status"],
            "pass",
        )
        cases = (
            (rows[:100], 0),
            (synthetic_history(**{"rms[Rho]": -9.999}), 0),
            ([*rows[:-1], {**rows[-1], "CL": rows[-1]["CL"] + 0.001}], 0),
            ([*rows[:-1], {**rows[-1], "CD": rows[-1]["CD"] + 0.001}], 0),
            ([*rows[:-1], {**rows[-1], "CMz": rows[-1]["CMz"] + 0.001}], 0),
            (synthetic_history(1001), 0),
            (rows, 1),
            (rows, None),
        )
        for history, returncode in cases:
            with self.subTest(rows=len(history), exit=returncode):
                self.assertEqual(
                    evaluate_convergence(history, returncode=returncode)["status"],
                    "fail",
                )
        last = {**rows[-1], "CMz": rows[-1]["CMz"] + 0.000001}
        mean = evaluate_convergence([*rows[:-1], last], returncode=0)[
            "coefficient_normalized_means"
        ]["CMz"]
        self.assertAlmostEqual(mean, abs(last["CMz"] - rows[-2]["CMz"]) / 0.1 / 100)


if __name__ == "__main__":
    unittest.main()
