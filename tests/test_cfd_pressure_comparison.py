"""Actual source geometry/experiment, SYNTHETIC pressures only; no CFD run."""

import copy
import csv
import io
import math
import tempfile
import unittest
from pathlib import Path

from test_su2_adapter import synthetic_binary

from aeroworkbench.adapters.cfd_pressure_comparison import (
    EXPERIMENT_SHA256,
    PLAN_SHA256,
    ComparisonUnavailable,
    _metrics,
    compare_job,
    compare_pressure,
    compare_tap,
    cut_section,
)
from aeroworkbench.adapters.job_store import write_json
from aeroworkbench.adapters.su2_wing import capture_case
from aeroworkbench.adapters.su2_wing_data import (
    MESH_NAME,
    SURFACE_HEADERS,
    checksum,
    extract_wall_geometry,
    reference_scales,
)

REFERENCE = Path(__file__).resolve().parents[1] / "benchmarks/cfd-wing"


def synthetic_loft(profile=None):
    """Two span stations and an invented diamond section, not an ONERA mesh."""
    profile = profile or ((0, 0), (0.3, -0.08), (1, 0), (0.3, 0.1))
    n = len(profile)
    points = [(x, y, z) for y in (0, 1) for x, z in profile]
    triangles = []
    for a in range(n):
        b = (a + 1) % n
        triangles += [[a, b, b + n], [a, b + n, a + n]]
    geometry = {
        "length_unit": "m",
        "frame": "cfd_aft_right_up",
        "marker": "WING",
        "point_ids": list(range(len(points))),
        "points": points,
        "triangles": triangles,
    }
    # A linear field proves exact two-stage edge/triangle interpolation.
    surface = [
        {"PointID": i, "Pressure_Coefficient": 0.3 * x + 0.4 * y + 0.5 * z}
        for i, (x, y, z) in enumerate(points)
    ]
    return geometry, surface


def synthetic_tap(x=0.3, z=0.1, *, group="upper", cp=0):
    return {
        "tap_id": 1,
        "surface": group,
        "x_over_local_chord": x,
        "z_over_local_chord": z,
        "Cp": cp,
    }


def synthetic_native_csv(geometry, cp=0.25):
    """Invented uniform Cp, real source IDs/coordinates and native CSV syntax."""
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(SURFACE_HEADERS)
    pressure = reference_scales()["freestream_pressure_nondimensional"] + cp / 2
    for node, xyz in zip(geometry["point_ids"], geometry["points"]):
        values = (node, *xyz, 1, 0.8, 0, 0.04, 3, pressure, 1, 0.8395, cp, 0.8, 0, 0.04)
        writer.writerow([node, *(format(v, ".15e") for v in values[1:])])
    return stream.getvalue().encode()


class SectionGeometryTests(unittest.TestCase):
    def test_metrics_do_not_cancel_signed_errors_or_hide_missing_taps(self):
        points = [
            {
                "status": "RECORDED",
                "Cp_error": error,
                "within_reported_measurement_accuracy": abs(error) <= 0.02,
            }
            for error in (0.0, -0.01, 0.03)
        ] + [{"status": "UNAVAILABLE", "reason": "SYNTHETIC missing coverage"}]
        metrics = _metrics(points)
        self.assertEqual((metrics["covered"], metrics["missing"]), (3, 1))
        self.assertAlmostEqual(metrics["MAE"], 0.04 / 3)
        self.assertAlmostEqual(metrics["RMSE"], math.sqrt(0.001 / 3))
        self.assertEqual(metrics["maximum_absolute_Cp_error"], 0.03)
        self.assertEqual(metrics["fraction_within_0_02"], 2 / 3)

    def test_linear_native_field_and_face_order_are_exact(self):
        geometry, surface = synthetic_loft()
        cut = cut_section(geometry, surface, 0.37)
        self.assertEqual(
            cut["graph"], "one connected degree2 closed cycle; original topology IDs"
        )
        for branch in cut["branches"].values():
            for row in branch:
                x, y, z = row["xyz_m"]
                self.assertAlmostEqual(
                    row["Cp"], 0.3 * x + 0.4 * y + 0.5 * z, places=14
                )
        reversed_geometry = {
            **geometry,
            "triangles": [
                list(reversed(face)) for face in reversed(geometry["triangles"])
            ],
        }
        other = cut_section(reversed_geometry, list(reversed(surface)), 0.37)
        self.assertEqual(cut, other)

    def test_full_tap_location_overrides_wrong_plot_group_without_pressure_fit(self):
        geometry, surface = synthetic_loft()
        cut = cut_section(geometry, surface, 0.37)
        # Experimental Cp intentionally matches lower pressure instead.
        result = compare_tap(cut, synthetic_tap(group="lower", cp=0.198))
        self.assertEqual(result["selected_branch"], "upper")
        self.assertTrue(result["EX_group_overridden_by_geometry"])
        self.assertAlmostEqual(result["source_interpolated_Cp"], 0.288, places=14)
        self.assertGreater(result["absolute_Cp_error"], 0.08)

    def test_shared_le_endpoint_is_one_pressure_value(self):
        geometry, surface = synthetic_loft()
        cut = cut_section(geometry, surface, 0.37)
        result = compare_tap(cut, synthetic_tap(0, 0, cp=0.148))
        self.assertEqual(result["selected_branch"], "shared_endpoint")
        self.assertAlmostEqual(result["Cp_error"], 0, places=14)
        self.assertFalse(result["EX_group_overridden_by_geometry"])

    def test_close_distinct_branches_are_unavailable_even_if_one_Cp_matches(self):
        geometry, surface = synthetic_loft(
            ((0, 0), (0.3, -0.001), (1, 0), (0.3, 0.001))
        )
        cut = cut_section(geometry, surface, 0.37)
        result = compare_tap(cut, synthetic_tap(0.3, 0, cp=0.2385))
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["reason"], "Ambiguous physical branch")
        self.assertNotIn("source_interpolated_Cp", result)

    def test_missing_x_coverage_and_bad_tap_geometry_never_extrapolate(self):
        geometry, surface = synthetic_loft()
        cut = cut_section(geometry, surface, 0.37)
        for tap, reason in (
            (synthetic_tap(1.001, 0), "extrapolation"),
            (synthetic_tap(0.3, 0.2), "geometry mismatch"),
        ):
            result = compare_tap(cut, tap)
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.assertIn(reason, result["reason"])
            self.assertEqual(result["experimental"], tap)

    def test_distinct_topology_ids_are_not_merged_by_coordinate_proximity(self):
        geometry, surface = synthetic_loft()
        n = len(geometry["points"])
        duplicate = copy.deepcopy(geometry)
        duplicate["points"] += geometry["points"]
        duplicate["point_ids"] += [i + n for i in geometry["point_ids"]]
        duplicate["triangles"] += [
            [i + n for i in face] for face in geometry["triangles"]
        ]
        pressures = surface + [
            {**row, "PointID": row["PointID"] + n} for row in surface
        ]
        with self.assertRaisesRegex(ComparisonUnavailable, "disconnected"):
            cut_section(duplicate, pressures, 0.37)

    def test_open_coplanar_or_x_reversing_sections_are_unavailable(self):
        geometry, surface = synthetic_loft()
        with self.assertRaisesRegex(ComparisonUnavailable, "open or branched"):
            cut_section(
                {**geometry, "triangles": geometry["triangles"][1:]}, surface, 0.37
            )
        coplanar = {
            **geometry,
            "point_ids": [0, 1, 2],
            "points": [(0, 0, 0), (1, 0, 0), (0, 0, 1)],
            "triangles": [[0, 1, 2]],
        }
        with self.assertRaisesRegex(ComparisonUnavailable, "Coplanar"):
            cut_section(coplanar, surface[:3], 0)
        geometry, surface = synthetic_loft(
            ((0, 0), (0.6, -0.08), (0.4, -0.1), (1, 0), (0.3, 0.1))
        )
        with self.assertRaisesRegex(ComparisonUnavailable, "reverses"):
            cut_section(geometry, surface, 0.37)

    def test_source_vertex_snap_and_bad_native_point_coverage(self):
        geometry, surface = synthetic_loft()
        cut = cut_section(geometry, surface, 0.5e-10)
        self.assertEqual(cut["snapped_source_vertices"], 4)
        for branch in cut["branches"].values():
            self.assertTrue(all(row["key"][0] == 0 for row in branch))
        with self.assertRaisesRegex(ValueError, "coverage"):
            cut_section(geometry, surface[:-1], 0.37)
        with self.assertRaisesRegex(ValueError, "coverage"):
            cut_section(geometry, [surface[0], *surface[:-1]], 0.37)


class SourcePressureComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw_mesh = (REFERENCE / MESH_NAME).read_bytes()
        cls.geometry = extract_wall_geometry(cls.raw_mesh)
        cls.raw_surface = synthetic_native_csv(cls.geometry)
        cls.raw_experiment = (
            REFERENCE / "reference/nasa-cp-canonical.json"
        ).read_bytes()
        cls.raw_plan = (REFERENCE / "pressure-comparison-plan.json").read_bytes()

    def comparison(self, **changes):
        args = {
            "raw_mesh": self.raw_mesh,
            "raw_surface": self.raw_surface,
            "raw_experiment": self.raw_experiment,
            "raw_plan": self.raw_plan,
            "source_job_fingerprint": "a" * 64,
            "steady_status": "FAIL",
            "source_data_class": "synthetic",
        }
        return compare_pressure(**(args | changes))

    def test_actual_source_geometry_and_experiment_with_invented_pressure_field(self):
        report = self.comparison()
        self.assertEqual(report["status"], "RECORDED")
        self.assertEqual(report["data_class"], "synthetic")
        self.assertEqual(report["interpretation"], "UNCONVERGED_DIAGNOSTIC")
        self.assertEqual(report["physical_validation"], "not_validated")
        self.assertEqual(report["aggregate"]["requested"], 226)
        self.assertEqual(report["aggregate"]["covered"], 226)
        self.assertEqual(report["aggregate"]["missing"], 0)
        self.assertEqual(report["coverage"], "COMPLETE")
        stations = {row["section"]: row for row in report["sections"]}
        self.assertEqual(stations[6]["status"], "EXCLUDED")
        self.assertEqual(len(stations[6]["raw_experimental_points"]), 45)
        nose1 = next(
            p for p in stations[1]["points"] if p["experimental"]["tap_id"] == 1
        )
        self.assertEqual(nose1["selected_branch"], "upper")
        self.assertTrue(nose1["EX_group_overridden_by_geometry"])
        nose4 = next(
            p for p in stations[4]["points"] if p["experimental"]["tap_id"] == 1
        )
        self.assertEqual(nose4["selected_branch"], "shared_endpoint")
        self.assertAlmostEqual(nose4["source_interpolated_Cp"], 0.25)
        self.assertEqual(report["plan_sha256"], PLAN_SHA256)
        self.assertEqual(report["experimental_canonical_sha256"], EXPERIMENT_SHA256)
        self.assertEqual(report["surface_csv_sha256"], checksum(self.raw_surface))
        self.assertIn("RMSE", report["aggregate"])
        self.assertEqual(report["experimental_agreement"], "NO_PASS_FAIL_CLAIM")

    def test_invalid_source_data_or_changed_thresholds_fail_without_comparison(self):
        for changes in (
            {"raw_experiment": self.raw_experiment + b" "},
            {"raw_plan": self.raw_plan + b" "},
            {"raw_mesh": self.raw_mesh + b"%changed"},
            {"raw_surface": self.raw_surface.replace(b"PointID,", b"WrongID,", 1)},
        ):
            with self.subTest(changes=list(changes)):
                report = self.comparison(**changes)
                self.assertEqual(report["status"], "FAIL")
                self.assertNotIn("aggregate", report)

    def test_numerical_screen_pass_still_grants_no_physical_or_agreement_pass(self):
        report = self.comparison(steady_status="PASS")
        self.assertEqual(report["interpretation"], "converged_numerical_screen")
        self.assertEqual(report["physical_validation"], "not_validated")
        self.assertEqual(
            report["aggregate"]["agreement_status"], "NOT_ASSESSED_AS_PASS_FAIL"
        )
        with self.assertRaises(ValueError):
            self.comparison(steady_status="RECORDED")

    def test_accepted_manifest_tampering_is_rejected_without_writing_job(self):
        with tempfile.TemporaryDirectory() as temp:
            job = Path(temp)
            binary = synthetic_binary(job)
            spec, _ = capture_case(
                job / "inputs", binary, REFERENCE, "release_regression"
            )
            write_json(job / "spec.json", spec.to_dict())
            artifacts = job / "artifacts"
            artifacts.mkdir()
            files = {
                "surface_flow.csv": self.raw_surface,
                "history.csv": b"SYNTHETIC not executed\n",
                "su2-wing-results.json": b"{}\n",
            }
            for name, raw in files.items():
                (artifacts / name).write_bytes(raw)
            result = {
                "schema_version": 1,
                "job_id": spec.id,
                "fingerprint": spec.fingerprint,
                "data_class": "analysis",
                "adapter_id": spec.adapter_id,
                "adapter_version": spec.adapter_version,
                "solver_name": spec.solver_name,
                "solver_version": spec.solver_version,
                "numerical_checks": {
                    "status": "failed",
                    "authority": "adapter_report",
                    "checks": [
                        {"name": "SYNTHETIC_injected_fixture", "status": "failed"}
                    ],
                },
                "physical_validation": {"status": "not_validated", "evidence": []},
                "values": [],
                "artifacts": [
                    {"name": n, "bytes": len(b), "sha256": checksum(b)}
                    for n, b in files.items()
                ],
                "label": "SYNTHETIC manifest fixture; no actual execution",
                "provenance": spec.to_dict(),
                "execution": {"status": "completed"},
                "engineering_validity": "not_established",
            }
            write_json(job / "result.json", result)
            write_json(
                job / "record.json",
                {
                    "state": "completed",
                    "spec": spec.to_dict(),
                    "fingerprint": spec.fingerprint,
                    "result_sha256": checksum((job / "result.json").read_bytes()),
                },
            )
            with self.assertRaisesRegex(ValueError, "Actual accepted native CFD"):
                compare_job(
                    job,
                    REFERENCE / "reference",
                    REFERENCE / "pressure-comparison-plan.json",
                )
            target = artifacts / "surface_flow.csv"
            target.write_bytes(target.read_bytes() + b"\n")
            before = {
                str(p.relative_to(job)): checksum(p.read_bytes())
                for p in job.rglob("*")
                if p.is_file()
            }
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                compare_job(
                    job,
                    REFERENCE / "reference",
                    REFERENCE / "pressure-comparison-plan.json",
                )
            after = {
                str(p.relative_to(job)): checksum(p.read_bytes())
                for p in job.rglob("*")
                if p.is_file()
            }
            self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
