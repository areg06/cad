"""Trusted bounded Euler/slip meshing worker with independent SU2 verification."""

import argparse
import json
import math
import platform
import sys
import traceback
from pathlib import Path

from aeroworkbench.adapters.fluid_mesh import parse_fluid_mesh
from aeroworkbench.adapters.gmsh import (
    MEMORY_STOP_BYTES,
    WORK_BYTES,
    _hash,
    resource_policy,
    verify_case,
)
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.simulation_process import run_monitored
from aeroworkbench.domain.jobs import JobSpec, sha256

LABEL = (
    "Captured wing Euler/slip fluid mesh; isotropic tetrahedra, "
    "no viscous or physical-validation claim"
)


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


def execution_sources():
    package = Path(__file__).resolve().parents[1]
    return {
        name: _hash((package / name).read_bytes())
        for name in (
            "adapters/gmsh.py",
            "adapters/fluid_mesh.py",
            "domain/meshing.py",
            "workers/gmsh.py",
            "workers/gmsh_native.py",
        )
    }


def farfield_faces_on_box(mesh, box, tolerance):
    counts = {f"{axis}_{end}": 0 for axis in range(3) for end in (0, 1)}
    unmatched = 0
    for face in mesh.markers["farfield"]:
        matches = [
            f"{axis}_{end}"
            for axis in range(3)
            for end in (0, 1)
            if all(
                abs(mesh.points[node][axis] - box[axis + 3 * end]) <= tolerance
                for node in face.nodes
            )
        ]
        if len(matches) != 1:
            unmatched += 1
        else:
            counts[matches[0]] += 1
    return {
        "passed": unmatched == 0 and all(counts.values()),
        "plane_faces": counts,
        "unmatched_faces": unmatched,
    }


def optimization_evidence(spec, native, work):
    profile = json.loads(spec.settings_json).get("optimization_profile", "baseline")
    evidence = native.get("optimization")
    if profile == "baseline":
        if evidence is not None:
            raise ValueError("Unrequested optimization evidence on baseline mesh")
        return None, ()
    if (
        profile != "netgen_once_occ"
        or not isinstance(evidence, dict)
        or evidence.get("profile") != profile
        or evidence.get("model") != "live_OpenCASCADE"
        or type(evidence.get("automatic_netgen_passes_per_volume")) is not int
        or evidence["automatic_netgen_passes_per_volume"] != 1
        or evidence.get("boundary_signature_unchanged") is not True
    ):
        raise ValueError("Registered live-OCC optimization evidence required")
    before, after = evidence["boundary_before"], evidence["boundary_after"]
    if (
        sha256(before["signature_sha256"]) != sha256(after["signature_sha256"])
        or before != after
    ):
        raise ValueError("Optimizer boundary signature changed")
    names = ("boundary-before.json", "boundary-after.json")
    if read_json(work / names[0]) != before or read_json(work / names[1]) != after:
        raise ValueError("Optimization sidecar differs from native evidence")
    return evidence, names


def process_results(spec, runtime, source, plan, work, execution):
    if (
        type(execution.get("exit_code")) is not int
        or execution["exit_code"] != 0
        or execution.get("status") != "executed_not_yet_numerically_validated"
    ):
        raise ValueError("Completed native execution with observed exit0 required")
    path = work / "fluid.su2"
    file_digest(path, 8 * 1024 * 1024)
    mesh = parse_fluid_mesh(path.read_bytes())
    independent = mesh.report()
    native = read_json(work / "gmsh-native.json")
    optimization, optimization_files = optimization_evidence(spec, native, work)
    if (
        native.get("status") != "native_mesh_exported_not_yet_independently_verified"
        or native.get("job_id") != spec.id
        or native.get("fingerprint") != spec.fingerprint
        or native.get("job_id") != spec.id
        or native.get("fingerprint") != spec.fingerprint
        or native["counts"]["cells"] != len(mesh.cells)
        or native["counts"]["nodes"] != len(mesh.points)
        or len(mesh.cells) > plan["max_cells"]
        or len(mesh.points) > plan["max_nodes"]
        or {c.kind for c in mesh.cells} != {10}
        or any(
            native["counts"]["boundary_groups"][n]["faces"] != len(mesh.markers[n])
            for n in ("wall", "farfield")
        )
    ):
        raise ValueError(
            "Native export counts/coverage disagree with independent SU2 mesh"
        )
    checks = []

    def check(name, passed):
        checks.append({"name": name, "status": "passed" if passed else "failed"})

    if optimization is not None:
        check("netgen_exact_boundary_preservation", True)

    tol, relative = plan["bounds_tolerance_m"], plan["geometry_relative_tolerance"]
    bounds = independent["bounds_xyz"]
    box = plan["farfield_bounds_m"]
    check(
        "exported_farfield_bounds_m",
        all(
            abs(bounds[d][end] - box[d + 3 * end]) <= tol
            for d in range(3)
            for end in (0, 1)
        ),
    )
    farfield_planes = farfield_faces_on_box(mesh, box, tol)
    check("every_farfield_face_on_declared_box", farfield_planes["passed"])
    wall_ids = {i for face in mesh.markers["wall"] for i in face.nodes}
    wall_bounds = [min(mesh.points[i][d] for i in wall_ids) for d in range(3)] + [
        max(mesh.points[i][d] for i in wall_ids) for d in range(3)
    ]
    check(
        "exported_wall_bounds_m",
        all(abs(a - b) <= tol for a, b in zip(wall_bounds, source.bounds_cfd_m)),
    )
    check(
        "linear_tet_mean_ratio",
        independent["quality"]["min_tet_mean_ratio"] >= plan["min_tet_mean_ratio"],
    )
    check(
        "boundary_triangle_quality",
        independent["quality"]["min_boundary_triangle_quality"]
        >= plan["min_surface_triangle_quality"],
    )
    # OCC geometry and linear discretization remain separate measurements. The
    spacing = independent["wall_spacing"]
    check(
        "offwall_node_coverage", spacing["faces"] > 0 and spacing["missing_faces"] == 0
    )
    check("positive_offwall_normal_candidates", spacing["nonpositive_candidates"] == 0)
    # OCC geometry and linear discretization remain separate measurements. The
    # preregistered source-relative criterion is reported honestly if it fails.
    check(
        "discrete_fluid_volume_matches_OCC",
        math.isclose(
            independent["total_volume"],
            native["fluid_geometry"]["volume_m3"],
            rel_tol=relative,
        ),
    )
    edge_lengths = []
    for face in mesh.markers["wall"]:
        edge_lengths.extend(
            math.dist(mesh.points[a], mesh.points[b])
            for a, b in zip(face.nodes, (*face.nodes[1:], face.nodes[0]))
        )
    edge_lengths.sort()
    quality = {
        "status": "passed"
        if all(c["status"] == "passed" for c in checks)
        else "failed",
        "checks": checks,
    }
    report = {
        "schema_version": 1,
        "data_class": "analysis",
        "method": "captured_wing_Euler_slip_mesh",
        "label": LABEL,
        "fingerprint": spec.fingerprint,
        "source_geometry": spec.to_dict()["geometry"],
        "source_surface": source.to_dict(),
        "mesher": {"name": "Gmsh", "version": runtime.version},
        "plan": plan,
        "native_execution": execution,
        "native_geometry_and_export": native,
        "independent_mesh": independent,
        "independent_farfield_planes": farfield_planes,
        "optimization": optimization,
        "discrete_wall_bounds_m": wall_bounds,
        "discrete_wall_edge_lengths_m": {
            "min": min(edge_lengths),
            "median": edge_lengths[len(edge_lengths) // 2],
            "max": max(edge_lengths),
            "count": len(edge_lengths),
            "basis": "three exported triangle edges per face, repeats retained",
        },
        "numerical_checks": quality,
        "physical_validation": "not_validated",
        "resource_policy": resource_policy(),
        "worker_environment": {
            "python": platform.python_version(),
            "architecture": platform.machine(),
            "worker_source_sha256": _hash(Path(__file__).read_bytes()),
            "native_source_sha256": _hash(
                Path(__file__).with_name("gmsh_native.py").read_bytes()
            ),
        },
        "limitations": [
            "Geometry-only inviscid/slip mesh, no SU2 flow solve "
            "or grid-convergence claim",
            "Isotropic tetrahedral refinement does not establish "
            "viscous boundary layers or y+",
            "Distance field uses sampled CAD face points; "
            "actual spacing diagnostics are geometric",
            "Independent parser checks topology/Jacobians/labels; "
            "no global cell intersections or arbitrary-aircraft certification",
            "Boundary raw winding counts are distinct from cell-derived "
            "outward normals and volume closure",
        ],
    }
    write_json(work / "mesh-results.json", report)
    files = list(work.iterdir())
    if (
        len(files) > 24
        or any(p.is_symlink() or not p.is_file() for p in files)
        or sum(p.stat().st_size for p in files) > WORK_BYTES - 8192
    ):
        raise ValueError("Meshing work files exceed frozen8MiB total budget")
    artifacts = []
    for name in (
        "fluid.su2",
        "gmsh-native.json",
        "mesh-results.json",
        "solver.log",
        "simulation-monitor.json",
        "solver-process.json",
    ) + optimization_files:
        size, checksum = file_digest(work / name, 8 * 1024 * 1024)
        artifacts.append({"name": name, "bytes": size, "sha256": checksum})
    write_json(
        work / "worker-result.json",
        {
            "schema_version": 1,
            "job_id": spec.id,
            "fingerprint": spec.fingerprint,
            "data_class": "analysis",
            "adapter_id": spec.adapter_id,
            "adapter_version": spec.adapter_version,
            "solver_name": "Gmsh",
            "solver_version": runtime.version,
            "numerical_checks": quality,
            "physical_validation": {"status": "not_validated", "evidence": []},
            "values": [
                {"name": n, "value": v, "unit": u, "data_class": "analysis"}
                for n, v, u in (
                    ("fluid_cells", len(mesh.cells), "1"),
                    ("mesh_nodes", len(mesh.points), "1"),
                    ("fluid_volume", independent["total_volume"], "m^3"),
                    (
                        "min_tet_mean_ratio",
                        independent["quality"]["min_tet_mean_ratio"],
                        "1",
                    ),
                )
            ],
            "artifacts": artifacts,
            "label": LABEL,
        },
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    job = parser.parse_args().job.resolve()
    stage = "validate_inputs"
    source_hashes = execution_sources()
    try:
        spec = JobSpec.from_dict(read_json(job / "spec.json"))
        runtime, source, _, plan = verify_case(spec, job / "inputs")
        runtime.verify_file()
        stage = "native_meshing"
        emit(0, "Meshing captured wing as Euler/slip fluid volume; no viscous claim")
        execution = run_monitored(
            [
                sys.executable,
                "-B",
                "-m",
                "aeroworkbench.workers.gmsh_native",
                "--job",
                str(job),
            ],
            job / "work",
            spec.timeout_s,
            MEMORY_STOP_BYTES,
        )
        stage = "independent_mesh_verification"
        if execution_sources() != source_hashes:
            raise ValueError(
                "Meshing implementation changed during native job; raw retained"
            )
        execution["execution_source_sha256"] = source_hashes
        emit(
            0.85,
            "Independently checking exported cells, physical boundaries and geometry",
        )
        result = process_results(spec, runtime, source, plan, job / "work", execution)
        emit(
            1,
            "Mesh numerical checks "
            + result["numerical_checks"]["status"]
            + "; physical validation not established",
        )
    except BaseException as exc:
        write_json(
            job / "work/worker-error.json",
            {
                "schema_version": 1,
                "stage": stage,
                "error_type": type(exc).__name__,
                "error": str(exc)[:2000],
                "traceback": traceback.format_exc()[-8000:],
            },
        )
        raise


if __name__ == "__main__":
    main()
