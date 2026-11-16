"""Source-bound NASA Cp comparison with preregistered geometric interpolation.

Plane cuts retain original WING connectivity and edge-linear native values.
Comparison availability, convergence and physical validation remain separate.
No geometric interpolation parameter depends on a CFD pressure value.
"""

import math
from collections import defaultdict
from pathlib import Path

from aeroworkbench.domain.jobs import JobSpec, digest, sha256
from aeroworkbench.domain.manifest import decode_json

from .job_store import file_digest, read_json
from .su2_data import _finite
from .su2_wing_data import (
    MESH_NAME,
    checksum,
    extract_wall_geometry,
    parse_surface,
)

PLAN_SHA256 = "7dddc9615e8f4d2346e6bcae37b81dc08d54ed4838db086b57054ef1445478a5"
EXPERIMENT_SHA256 = "78973d9179294e7e84204f14647ad0a99b083abb589deb163e9e0c02b92479ad"
SECTIONS = (1, 2, 3, 4, 5, 7)
TOLERANCES = {
    "plane_snap_m": 1e-10,
    "x_coverage_roundoff_m": 1e-10,
    "branch_x_monotonic_m": 1e-10,
    "nominal_LE_m": 0.0015,
    "nominal_chord_m": 0.0005,
    "root_chord_m": 0.00005,
    "tap_z_over_chord_max_mismatch": 0.002,
    "branch_z_over_chord_tie": 0.000001,
}


class ComparisonUnavailable(ValueError):
    """Valid data cannot support the declared geometric comparison."""


def _coordinates(geometry, surface):
    if (
        geometry.get("length_unit") != "m"
        or geometry.get("frame") != "cfd_aft_right_up"
        or geometry.get("marker") != "WING"
    ):
        raise ValueError("Explicit native WING metre/frame geometry required")
    ids, points, triangles = (
        geometry.get("point_ids"),
        geometry.get("points"),
        geometry.get("triangles"),
    )
    if (
        not isinstance(ids, (list, tuple))
        or not 3 <= len(ids) <= 5000
        or not isinstance(points, (list, tuple))
        or len(points) != len(ids)
        or any(type(i) is not int or not 0 <= i < 50000 for i in ids)
        or len(set(ids)) != len(ids)
        or not isinstance(triangles, (list, tuple))
        or not 1 <= len(triangles) <= 10000
    ):
        raise ValueError("Bounded explicit WING coordinates/connectivity required")
    coords = {}
    for node, point in zip(ids, points):
        if not isinstance(point, (list, tuple)) or len(point) != 3:
            raise ValueError("Three coordinates required")
        xyz = tuple(_finite(v, "wing coordinate") for v in point)
        if any(abs(v) > 100 for v in xyz):
            raise ValueError("Wing comparison coordinate bound exceeded")
        coords[node] = xyz
    faces = set()
    for face in triangles:
        if (
            not isinstance(face, (list, tuple))
            or len(face) != 3
            or any(type(i) is not int or i not in coords for i in face)
            or len(set(face)) != 3
        ):
            raise ValueError("Original first-order WING triangles required")
        key = tuple(sorted(face))
        if key in faces:
            raise ValueError("Duplicate WING triangle")
        faces.add(key)
    if not isinstance(surface, (list, tuple)) or len(surface) != len(ids):
        raise ValueError("Complete native point pressure coverage required")
    cp = {}
    for row in surface:
        node = row.get("PointID")
        if type(node) is not int or node not in coords or node in cp:
            raise ValueError("Unique original PointID pressure coverage required")
        cp[node] = _finite(row.get("Pressure_Coefficient"), "native Cp")
    return coords, cp


def cut_section(geometry, surface, y_m):
    """Cut source triangles; also usable with labelled SYNTHETIC unit meshes."""
    points, cp = _coordinates(geometry, surface)
    y_m = _finite(y_m, "span plane")
    epsilon = TOLERANCES["plane_snap_m"]
    vertices, adjacency, segments = {}, defaultdict(set), set()
    snapped, duplicates = set(), 0
    for face in geometry["triangles"]:
        distances = {i: points[i][1] - y_m for i in face}
        if all(abs(d) <= epsilon for d in distances.values()):
            raise ComparisonUnavailable("Coplanar WING triangle patch at section")
        cut = set()
        for a, b in zip(face, (*face[1:], face[0])):
            da, db = distances[a], distances[b]
            for node, distance in ((a, da), (b, db)):
                if abs(distance) <= epsilon:
                    key = (0, node)
                    vertices[key] = {
                        "key": key,
                        "xyz_m": [points[node][0], y_m, points[node][2]],
                        "Cp": cp[node],
                    }
                    cut.add(key)
                    snapped.add(node)
            if (da < -epsilon and db > epsilon) or (db < -epsilon and da > epsilon):
                # Canonical direction makes values independent of face order.
                a0, b0 = sorted((a, b))
                t = (y_m - points[a0][1]) / (points[b0][1] - points[a0][1])
                key = (1, a0, b0)
                vertices[key] = {
                    "key": key,
                    "xyz_m": [
                        points[a0][d] + t * (points[b0][d] - points[a0][d])
                        for d in range(3)
                    ],
                    "Cp": cp[a0] + t * (cp[b0] - cp[a0]),
                }
                cut.add(key)
        if len(cut) == 2:
            a, b = sorted(cut)
            duplicates += (a, b) in segments
            segments.add((a, b))
            adjacency[a].add(b)
            adjacency[b].add(a)
        elif len(cut) > 2:
            raise ComparisonUnavailable("Ambiguous triangle/plane intersection")
    if len(adjacency) < 3 or any(len(v) != 2 for v in adjacency.values()):
        raise ComparisonUnavailable("Section graph is open or branched")
    connected, pending = set(), [next(iter(adjacency))]
    while pending:
        key = pending.pop()
        if key not in connected:
            connected.add(key)
            pending.extend(adjacency[key] - connected)
    if connected != set(adjacency):
        raise ComparisonUnavailable("Section contains multiple disconnected cycles")
    leading = min(adjacency, key=lambda k: (vertices[k]["xyz_m"][0], k))
    trailing = max(adjacency, key=lambda k: (vertices[k]["xyz_m"][0], k))
    x_le, x_te = vertices[leading]["xyz_m"][0], vertices[trailing]["xyz_m"][0]
    chord = x_te - x_le
    if chord <= epsilon:
        raise ComparisonUnavailable("Section chord is degenerate")
    branches = []
    for neighbor in sorted(adjacency[leading]):
        path, previous, current = [leading], leading, neighbor
        while current != trailing:
            if current in path:
                raise ComparisonUnavailable("Section path repeats")
            path.append(current)
            choices = adjacency[current] - {previous}
            if len(choices) != 1:
                raise ComparisonUnavailable("Ambiguous section connectivity")
            previous, current = current, next(iter(choices))
        path.append(trailing)
        rows = [vertices[key] for key in path]
        if any(
            b["xyz_m"][0] < a["xyz_m"][0] - TOLERANCES["branch_x_monotonic_m"]
            for a, b in zip(rows, rows[1:])
        ):
            raise ComparisonUnavailable("Section branch reverses in chordwise x")
        branches.append(rows)

    def mean_z(rows):
        return math.fsum(v["xyz_m"][2] for v in rows) / len(rows)

    branches.sort(key=mean_z)
    if mean_z(branches[1]) <= mean_z(branches[0]):
        raise ComparisonUnavailable("Upper/lower branches indistinguishable")
    for branch in branches:
        for row in branch:
            row["x_over_chord"] = (row["xyz_m"][0] - x_le) / chord
            row["z_over_chord"] = row["xyz_m"][2] / chord
    return {
        "y_m": y_m,
        "x_LE_m": x_le,
        "x_TE_m": x_te,
        "chord_m": chord,
        "vertices": len(adjacency),
        "segments": len(segments),
        "snapped_source_vertices": len(snapped),
        "duplicate_in_plane_segments_deduplicated": duplicates,
        "graph": "one connected degree2 closed cycle; original topology IDs",
        "branches": {"lower": branches[0], "upper": branches[1]},
    }


def _sample_branch(section, branch, x):
    rows = section["branches"][branch]
    tolerance = TOLERANCES["x_coverage_roundoff_m"]
    lo, hi = rows[0]["xyz_m"][0], rows[-1]["xyz_m"][0]
    if x < lo - tolerance or x > hi + tolerance:
        return None
    x = min(hi, max(lo, x))  # Roundoff-only clamp, never extrapolation.
    hits = [row for row in rows if abs(row["xyz_m"][0] - x) <= tolerance]
    if len(hits) == 1:
        return {
            "Cp": hits[0]["Cp"],
            "z_over_chord": hits[0]["z_over_chord"],
            "node_key": hits[0]["key"],
        }
    if len(hits) > 1:
        return None  # Unsupported multi-valued vertical face.
    samples = []
    for a, b in zip(rows, rows[1:]):
        xa, xb = a["xyz_m"][0], b["xyz_m"][0]
        if xa < x < xb and xb - xa > tolerance:
            t = (x - xa) / (xb - xa)
            samples.append(
                {
                    "Cp": a["Cp"] + t * (b["Cp"] - a["Cp"]),
                    "z_over_chord": a["z_over_chord"]
                    + t * (b["z_over_chord"] - a["z_over_chord"]),
                    "node_key": None,
                }
            )
    return samples[0] if len(samples) == 1 else None


def compare_tap(section, tap):
    """Use full experimental X/L,Z/L, preserving original plot-file group."""
    x_c = _finite(tap.get("x_over_local_chord"), "tap X/L")
    z_c = _finite(tap.get("z_over_local_chord"), "tap Z/L")
    experimental = _finite(tap.get("Cp"), "experimental signed Cp")
    x = section["x_LE_m"] + x_c * section["chord_m"]
    candidates = []
    for branch in ("lower", "upper"):
        sample = _sample_branch(section, branch, x)
        if sample is not None:
            candidates.append(
                {
                    **sample,
                    "branch": branch,
                    "z_mismatch_over_chord": abs(sample["z_over_chord"] - z_c),
                }
            )
    base = {"experimental": dict(tap), "status": "UNAVAILABLE"}
    if not candidates:
        return {**base, "reason": "No x coverage; extrapolation refused"}
    if len(candidates) != 2:
        return {**base, "reason": "Incomplete upper/lower branch coverage"}
    candidates.sort(key=lambda row: (row["z_mismatch_over_chord"], row["branch"]))
    chosen = candidates[0]
    if chosen["z_mismatch_over_chord"] > TOLERANCES["tap_z_over_chord_max_mismatch"]:
        return {
            **base,
            "reason": "Tap/source geometry mismatch",
            "candidates": candidates,
        }
    branch = chosen["branch"]
    if (
        len(candidates) == 2
        and abs(
            candidates[0]["z_mismatch_over_chord"]
            - candidates[1]["z_mismatch_over_chord"]
        )
        <= TOLERANCES["branch_z_over_chord_tie"]
    ):
        if (
            chosen["node_key"] is None
            or chosen["node_key"] != candidates[1]["node_key"]
        ):
            return {
                **base,
                "reason": "Ambiguous physical branch",
                "candidates": candidates,
            }
        branch = "shared_endpoint"
    error = chosen["Cp"] - experimental
    if not math.isfinite(error):
        raise ValueError("Nonfinite comparison arithmetic")
    return {
        **base,
        "status": "RECORDED",
        "selected_branch": branch,
        "EX_group_overridden_by_geometry": branch
        not in (tap.get("surface"), "shared_endpoint"),
        "source_interpolated_Cp": chosen["Cp"],
        "source_interpolated_z_over_chord": chosen["z_over_chord"],
        "z_mismatch_over_chord": chosen["z_mismatch_over_chord"],
        "Cp_error": error,
        "absolute_Cp_error": abs(error),
        "within_reported_measurement_accuracy": abs(error) <= 0.02,
    }


def _metrics(points):
    covered = [point for point in points if point["status"] == "RECORDED"]
    result = {
        "requested": len(points),
        "covered": len(covered),
        "missing": len(points) - len(covered),
        "measurement_Cp_accuracy": 0.02,
        "agreement_status": "NOT_ASSESSED_AS_PASS_FAIL",
    }
    if covered:
        errors = [p["Cp_error"] for p in covered]
        squared = [error * error for error in errors]
        if not all(math.isfinite(v) for v in squared):
            raise ValueError("Pressure metric arithmetic overflow")
        result.update(
            MAE=math.fsum(abs(error) for error in errors) / len(errors),
            RMSE=math.sqrt(math.fsum(squared) / len(errors)),
            maximum_absolute_Cp_error=max(abs(error) for error in errors),
            fraction_within_0_02=sum(
                p["within_reported_measurement_accuracy"] for p in covered
            )
            / len(covered),
        )
    return result


def implementation_hashes():
    return {
        "comparison": checksum(Path(__file__).read_bytes()),
        "native_surface_parser": checksum(
            Path(__file__).with_name("su2_wing_data.py").read_bytes()
        ),
    }


def compare_pressure(
    raw_mesh,
    raw_surface,
    raw_experiment,
    raw_plan,
    *,
    source_job_fingerprint,
    steady_status,
    source_data_class,
):
    """Bound raw inputs; caller declares fingerprint/classification.

    The read-only compare_job wrapper additionally verifies accepted manifests.
    Synthetic tests must explicitly declare source_data_class='synthetic'.
    """
    sha256(source_job_fingerprint, "source job fingerprint")
    if steady_status not in (
        "PASS",
        "FAIL",
        "UNAVAILABLE",
    ) or source_data_class not in ("analysis", "synthetic"):
        raise ValueError("Explicit steady status and data class required")
    report = {
        "schema_version": 1,
        "kind": "NASA_ONERA_M6_signed_Cp_comparison",
        "data_class": source_data_class,
        "status": "FAIL",
        "source_job_fingerprint": source_job_fingerprint,
        "source_mesh_sha256": checksum(raw_mesh),
        "surface_csv_sha256": checksum(raw_surface),
        "experimental_canonical_sha256": checksum(raw_experiment),
        "plan_sha256": checksum(raw_plan),
        "implementation_sha256": implementation_hashes(),
        "source_steady_status": steady_status,
        "interpretation": "converged_numerical_screen"
        if steady_status == "PASS"
        else "UNCONVERGED_DIAGNOSTIC",
        "physical_validation": "not_validated",
        "experimental_agreement": "NO_PASS_FAIL_CLAIM",
        "scope": (
            "NASA finite-Reynolds Test2308 Cp versus Euler/slip; no matched "
            "viscous model, experimental force target or physical validation."
        ),
        "source_provenance": "Caller-declared fingerprint; raw inputs hash-bound.",
        "sections": [],
    }
    try:
        if (
            checksum(raw_plan) != PLAN_SHA256
            or checksum(raw_experiment) != EXPERIMENT_SHA256
        ):
            raise ValueError("Frozen plan or signed experimental data changed")
        plan = decode_json(raw_plan.decode("utf-8"))
        experiment = decode_json(raw_experiment.decode("utf-8"))
        report["experimental_source_conflicts"] = experiment[
            "section6_location_conflict"
        ]
        report["measurement_Cp_accuracy"] = experiment["Cp_measurement_accuracy"]
        if (
            plan["tolerances"] != TOLERANCES
            or tuple(plan["included_sections"]) != SECTIONS
        ):
            raise ValueError("Frozen comparison controls differ")
        geometry = extract_wall_geometry(raw_mesh)
        surface = parse_surface(raw_surface, geometry)
        report["source_geometry_sha256"] = digest(geometry)
        root = [
            p for p in geometry["points"] if abs(p[1]) <= TOLERANCES["plane_snap_m"]
        ]
        if (
            not root
            or abs(max(p[0] for p in root) - min(p[0] for p in root) - 0.8059)
            > TOLERANCES["root_chord_m"]
        ):
            raise ComparisonUnavailable("Root chord does not match nominal geometry")
        all_points = []
        for station in experiment["stations"]:
            number = station["section"]
            if number == 6:
                report["sections"].append(
                    {
                        "section": 6,
                        "status": "EXCLUDED",
                        "reason": "Prospective eta.95/.96 source conflict",
                        "raw_experimental_points": station["points"],
                    }
                )
                continue
            eta = station["eta_raw_TEC"]
            row = {"section": number, "eta": eta, "status": "UNAVAILABLE"}
            try:
                section = cut_section(geometry, surface, eta * 1.1963)
                le_error = section["x_LE_m"] - eta * 1.1963 * math.tan(math.radians(30))
                chord_error = section["chord_m"] - 0.8059 * (1 - (1 - 0.562) * eta)
                row["nominal_geometry_checks"] = {
                    "LE_error_m": le_error,
                    "chord_error_m": chord_error,
                    "LE_tolerance_m": TOLERANCES["nominal_LE_m"],
                    "chord_tolerance_m": TOLERANCES["nominal_chord_m"],
                }
                if (
                    abs(le_error) > TOLERANCES["nominal_LE_m"]
                    or abs(chord_error) > TOLERANCES["nominal_chord_m"]
                ):
                    raise ComparisonUnavailable("Nominal LE/chord mapping mismatch")
                comparisons = [compare_tap(section, tap) for tap in station["points"]]
                row.update(
                    status="RECORDED",
                    cut=section,
                    points=comparisons,
                    metrics=_metrics(comparisons),
                )
                all_points.extend(comparisons)
            except ComparisonUnavailable as exc:
                comparisons = [
                    {
                        "experimental": dict(tap),
                        "status": "UNAVAILABLE",
                        "reason": str(exc),
                    }
                    for tap in station["points"]
                ]
                row.update(
                    reason=str(exc), points=comparisons, metrics=_metrics(comparisons)
                )
                all_points.extend(comparisons)
            report["sections"].append(row)
        report["aggregate"] = _metrics(all_points)
        report["status"] = (
            "RECORDED" if report["aggregate"]["covered"] else "UNAVAILABLE"
        )
        report["coverage"] = (
            "COMPLETE" if not report["aggregate"]["missing"] else "PARTIAL"
        )
    except ComparisonUnavailable as exc:
        report.update(status="UNAVAILABLE", reason=str(exc))
    except (ValueError, KeyError, TypeError, UnicodeError, OverflowError) as exc:
        report.update(status="FAIL", reason=str(exc))
    return report


def _read(path, limit):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Regular comparison input required")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Comparison file byte bound exceeded")
    return raw


def compare_job(job_directory, reference_directory, plan_path):
    """Read accepted job manifests only; never mutate an accepted job."""
    from aeroworkbench.domain.cfd_quality import assess_steady
    from aeroworkbench.workers.contracts import validate_accepted

    from .su2_wing import verify_case
    from .su2_wing_data import parse_history, steady_policy

    job = Path(job_directory)
    if job.is_symlink() or any(
        (job / folder).is_symlink() for folder in ("inputs", "artifacts")
    ):
        raise ValueError("Regular unlinked source job/inventories required")
    record = read_json(job / "record.json")
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    if (
        record.get("state") != "completed"
        or record.get("fingerprint") != spec.fingerprint
        or record.get("spec") != spec.to_dict()
        or spec.data_class != "analysis"
        or spec.adapter_id != "su2.supplied_euler3d"
    ):
        raise ValueError("Completed actual source-bound 3D job required")
    result_raw = _read(job / "result.json", 2_000_000)
    if checksum(result_raw) != record.get("result_sha256"):
        raise ValueError("Accepted result identity differs from job record")
    result = decode_json(result_raw.decode())
    validate_accepted(spec, record, result)
    inventory = {a["name"]: a for a in result["artifacts"]}
    for name, item in inventory.items():
        path = job / "artifacts" / name
        if path.is_symlink() or file_digest(path, 16 * 1024 * 1024) != (
            item["bytes"],
            item["sha256"],
        ):
            raise ValueError("Accepted artifact changed")
    if (
        not {"su2-wing-results.json", "surface_flow.csv", "history.csv"}
        <= inventory.keys()
    ):
        raise ValueError("Required accepted native outputs unavailable")
    _, _, geometry = verify_case(spec, job / "inputs")
    data = read_json(job / "artifacts/su2-wing-results.json")
    execution = data.get("native_execution", {})
    if (
        data.get("fingerprint") != spec.fingerprint
        or data.get("source_geometry") != spec.to_dict()["geometry"]
        or execution.get("exit_code") != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
        or "test_only" in execution
        or data.get("data_class") != "analysis"
    ):
        raise ValueError("Actual accepted native CFD provenance required")
    history = parse_history(_read(job / "artifacts/history.csv", 4 * 1024 * 1024))
    steady = assess_steady(history, steady_policy(), execution_completed=True)
    if steady != data.get("steady_assessment"):
        raise ValueError("Recomputed steady assessment differs from accepted result")
    report = compare_pressure(
        _read(job / "inputs" / MESH_NAME, 16 * 1024 * 1024),
        _read(job / "artifacts/surface_flow.csv", 4 * 1024 * 1024),
        _read(Path(reference_directory) / "nasa-cp-canonical.json", 2_000_000),
        _read(plan_path, 256 * 1024),
        source_job_fingerprint=spec.fingerprint,
        steady_status=steady["status"],
        source_data_class="analysis",
    )
    if report.get("source_geometry_sha256") != digest(geometry):
        raise ValueError("Comparison geometry differs from accepted identity")
    report.update(
        source_job_id=spec.id,
        accepted_result_sha256=checksum(result_raw),
        history_csv_sha256=inventory["history.csv"]["sha256"],
        source_provenance=(
            "Accepted JobSpec/result/artifact hashes and CSV verified read-only."
        ),
    )
    return report
