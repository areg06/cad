"""Read-only inspection of a declared external SU2 mesh against a snapshot.

This runs no CAD/meshing/solver engine, stages no files and authenticates no
external generator. A PASS concerns the bounded Euler/slip geometric policy
only. Source applicability is relative to the caller's captured snapshot; the
live CAD document and original BREP are not observed by this inspector.
"""

import hashlib
import json
import math
from dataclasses import asdict

from aeroworkbench.domain.jobs import GeometryStamp, canonical, digest, sha256
from aeroworkbench.domain.meshing import CFD_FRAME, SlipMeshSettings, SurfaceSnapshot
from aeroworkbench.domain.validation import fields, integer, stable_id

from .fluid_mesh import MAX_BYTES, parse_fluid_mesh

_METADATA_FIELDS = (
    "schema_version",
    "mesh_sha256",
    "source_geometry",
    "component_id",
    "source_brep_sha256",
    "frame",
    "length_unit",
    "regions",
    "wall_treatment",
)
_AXES = ("x", "y", "z")


def _metadata(raw, metadata, source):
    fields(metadata, _METADATA_FIELDS, "external fluid mesh metadata")
    integer(metadata["schema_version"], "external mesh schema", 1, 1)
    sha256(metadata["mesh_sha256"], "external mesh SHA256")
    sha256(metadata["source_brep_sha256"], "source BREP SHA256")
    stable_id(metadata["component_id"], "external mesh source component")
    stamp = GeometryStamp(
        **fields(
            metadata["source_geometry"],
            GeometryStamp.__dataclass_fields__,
            "external source geometry",
        )
    )
    if (
        metadata["frame"] != CFD_FRAME
        or metadata["length_unit"] != "m"
        or metadata["wall_treatment"] != "inviscid_slip"
        or not isinstance(metadata["regions"], list)
        or metadata["regions"] != ["wall", "farfield"]
    ):
        raise ValueError("Explicit Euler/slip meter/frame/region declarations required")
    if (
        stamp != source.geometry
        or metadata["component_id"] != source.component_id
        or metadata["source_brep_sha256"] != source.brep_sha256
    ):
        raise ValueError("External mesh source identity differs from supplied snapshot")
    if hashlib.sha256(raw).hexdigest() != metadata["mesh_sha256"]:
        raise ValueError("External mesh bytes differ from declared SHA256")
    return json.loads(canonical(metadata))


def _acceptance_plan(plan, source):
    if not isinstance(plan, dict):
        raise ValueError("Explicit source-derived slip acceptance plan required")
    try:
        proposed = canonical(plan)
        for divisions in (8, 16):
            settings = SlipMeshSettings(
                divisions,
                max_cells=plan.get("max_cells"),
                max_nodes=plan.get("max_nodes"),
            )
            expected = settings.plan(source)
            if proposed == canonical(expected):
                return json.loads(canonical(expected))
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid source-derived slip acceptance plan") from exc
    raise ValueError("Changed or unsupported source-derived slip acceptance plan")


def _bounds(points):
    return [min(p[d] for p in points) for d in range(3)] + [
        max(p[d] for p in points) for d in range(3)
    ]


def inspect_import(raw_mesh, metadata, source, plan):
    """Return PASS/FAIL geometric checks; reject invalid provenance or topology.

    Metadata has exactly schema_version=1, mesh_sha256, source_geometry (full
    GeometryStamp), component_id, source_brep_sha256, frame=cfd_aft_right_up,
    length_unit=m, regions=[wall,farfield], wall_treatment=inviscid_slip.

    The plan must equal a current source-derived coarse/fine SlipMeshSettings
    plan, including its original quality thresholds. It is an acceptance policy,
    not evidence that an external generator used those Gmsh settings. Prisms are
    parsed and diagnosed, but current policy has no registered prism shape floor:
    their presence therefore prevents approval instead of inventing a criterion.
    """
    if not isinstance(source, SurfaceSnapshot):
        raise ValueError("Validated captured SurfaceSnapshot required")
    if not isinstance(raw_mesh, (bytes, str)) or len(raw_mesh) > MAX_BYTES:
        raise ValueError("External mesh requires bounded SU2 ASCII bytes/text")
    try:
        raw = raw_mesh.encode("ascii") if isinstance(raw_mesh, str) else raw_mesh
    except UnicodeError as exc:
        raise ValueError("External mesh must be ASCII") from exc
    declaration = _metadata(raw, metadata, source)
    policy = _acceptance_plan(plan, source)
    mesh = parse_fluid_mesh(raw, expected_markers=("wall", "farfield"))
    independent = mesh.report()
    tol = policy["bounds_tolerance_m"]
    box = policy["farfield_bounds_m"]
    checks = []

    def check(name, passed, observed, expected):
        checks.append(
            {
                "name": name,
                "status": "PASS" if passed else "FAIL",
                "observed": observed,
                "expected": expected,
            }
        )

    check(
        "positive_connected_labeled_topology",
        True,
        {
            "components": independent["connected_fluid_components"],
            "closure_error": independent["closure"]["absolute_error"],
        },
        "positive supported cells, one component, complete exterior labels/closure",
    )
    check(
        "cell_count_cap",
        len(mesh.cells) <= policy["max_cells"],
        len(mesh.cells),
        policy["max_cells"],
    )
    check(
        "node_count_cap",
        len(mesh.points) <= policy["max_nodes"],
        len(mesh.points),
        policy["max_nodes"],
    )
    bounds = _bounds(mesh.points)
    check(
        "fluid_bounds_m",
        all(abs(a - b) <= tol for a, b in zip(bounds, box)),
        bounds,
        {"bounds": box, "absolute_tolerance_m": tol},
    )
    wall_ids = {i for face in mesh.markers["wall"] for i in face.nodes}
    wall_bounds = _bounds([mesh.points[i] for i in wall_ids])
    check(
        "wall_bounds_m",
        all(abs(a - b) <= tol for a, b in zip(wall_bounds, source.bounds_cfd_m)),
        wall_bounds,
        {"bounds": list(source.bounds_cfd_m), "absolute_tolerance_m": tol},
    )
    plane_counts = {axis + "_" + end: 0 for axis in _AXES for end in ("min", "max")}
    missing, ambiguous = [], 0
    for index, face in enumerate(mesh.markers["farfield"]):
        matches = []
        for d, axis in enumerate(_AXES):
            for side, end in enumerate(("min", "max")):
                if all(
                    abs(mesh.points[i][d] - box[d + 3 * side]) <= tol
                    for i in face.nodes
                ):
                    matches.append(axis + "_" + end)
        if not matches:
            missing.append(index)
        if len(matches) > 1:
            ambiguous += 1
        for name in matches:
            plane_counts[name] += 1
    check(
        "every_farfield_face_on_box_plane",
        not missing and ambiguous == 0 and all(plane_counts.values()),
        {
            "unmatched_faces": len(missing),
            "unmatched_first32": missing[:32],
            "plane_face_counts": plane_counts,
            "multiple_planes_within_tolerance": ambiguous,
        },
        {
            "unmatched_faces": 0,
            "multiple_planes_within_tolerance": 0,
            "all_six_planes_nonempty": True,
            "absolute_tolerance_m": tol,
        },
    )
    expected_volume = (
        math.prod(box[d + 3] - box[d] for d in range(3)) - source.volume_mm3 * 1e-9
    )
    volume = independent["total_volume"]
    check(
        "fluid_volume_matches_box_minus_source",
        math.isclose(
            volume, expected_volume, rel_tol=policy["geometry_relative_tolerance"]
        ),
        volume,
        {
            "volume_m3": expected_volume,
            "relative_tolerance": policy["geometry_relative_tolerance"],
        },
    )
    quality = independent["quality"]
    tet_quality = quality["min_tet_mean_ratio"]
    if tet_quality is not None:
        check(
            "tet_mean_ratio",
            tet_quality >= policy["min_tet_mean_ratio"],
            tet_quality,
            policy["min_tet_mean_ratio"],
        )
    surface_minimum = min(
        v
        for v in (
            quality["min_boundary_triangle_quality"],
            quality["min_quad_subtriangle_quality"],
        )
        if v is not None
    )
    check(
        "boundary_triangle_quality",
        surface_minimum >= policy["min_surface_triangle_quality"],
        surface_minimum,
        policy["min_surface_triangle_quality"],
    )
    prisms = sum(cell.kind == 13 for cell in mesh.cells)
    pyramids = sum(cell.kind == 14 for cell in mesh.cells)
    check(
        "registered_cell_shape_quality_policy",
        prisms == 0 and pyramids == 0,
        {
            "prisms": prisms,
            "pyramids": pyramids,
            "prism_scaled_jacobian": quality["min_prism_scaled_jacobian"],
        },
        "tetrahedral policy only; prism/pyramid shape-quality approval not registered",
    )
    spacing = independent["wall_spacing"]
    check(
        "offwall_node_coverage",
        spacing["faces"] > 0 and spacing["missing_faces"] == 0,
        {"faces": spacing["faces"], "missing_faces": spacing["missing_faces"]},
        {"nonempty_wall": True, "missing_faces": 0},
    )
    check(
        "positive_offwall_normal_candidates",
        spacing["nonpositive_candidates"] == 0,
        spacing["nonpositive_candidates"],
        0,
    )
    passed = all(row["status"] == "PASS" for row in checks)
    edge_lengths = [
        math.dist(mesh.points[a], mesh.points[b])
        for face in mesh.markers["wall"]
        for a, b in zip(face.nodes, (*face.nodes[1:], face.nodes[0]))
    ]
    return {
        "schema_version": 1,
        "kind": "read_only_external_SU2_geometric_inspection",
        "status": "PASS" if passed else "FAIL",
        "usable_for_bounded_euler_geometry": passed,
        "read_only": True,
        "mesh_sha256": mesh.sha256,
        "metadata": declaration,
        "metadata_canonical_sha256": digest(declaration),
        "source_binding": {
            "source_geometry": asdict(source.geometry),
            "component_id": source.component_id,
            "source_brep_sha256": source.brep_sha256,
            "source_snapshot_sha256": digest(source.to_dict()),
            "applicability": (
                "caller-declared source association, "
                "hash-bound to supplied snapshot only"
            ),
            "BREP_conformity": (
                "bbox/volume screens do not prove every wall triangle "
                "conforms to original BREP"
            ),
            "live_CAD_observation": "not_performed",
            "BREP_geometry_observation": "not_performed",
        },
        "acceptance_policy": policy,
        "external_generator_settings": "not_observed; policy does not assert Gmsh use",
        "geometric_checks": checks,
        "independent_mesh": independent,
        "actual_wall_geometry": {
            "bounds_m": wall_bounds,
            "min_edge_m": min(edge_lengths),
            "max_edge_m": max(edge_lengths),
            "requested_geometric_size_m": policy["wall_size_m"],
            "size_target_is_not_layer_height_control": True,
            "area_m2": independent["markers"]["wall"]["area"],
            "source_area_m2_diagnostic": source.area_mm2 * 1e-6,
        },
        "wall_treatment": "inviscid_slip",
        "contains_prisms": bool(prisms),
        "y_plus_target": None,
        "viscous_boundary_layer_validation": "not_established",
        "native_execution": "not_performed",
        "physical_validation": "not_validated",
        "limitations": [
            "Source association is caller-declared/hash-bound metadata; "
            "no CAD/BREP projection or full geometry conformity proof",
            "Bounding-box and volume screens do not prove every wall triangle "
            "conforms to the original BREP",
            "No mesher or flow execution, generator authentication "
            "or convergence evidence",
            "Prism presence and geometric node distances establish "
            "no viscous layer or y+",
            "Current prism ingestion is technical support only; "
            "quality approval remains unregistered",
            "Reader does not certify global cell/surface intersections "
            "or unknown/high-order types",
        ],
    }
