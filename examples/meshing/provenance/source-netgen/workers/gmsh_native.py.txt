"""One isolated Gmsh C-library child: bounded captured BREP to Euler/slip SU2."""

import argparse
import importlib.util
import math
import os
import sys
import traceback
from pathlib import Path

from aeroworkbench.adapters.gmsh import verify_case
from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.domain.jobs import JobSpec, digest
from aeroworkbench.domain.meshing import REGIONS, cad_mm_to_cfd_m


def _close(actual, expected, relative, absolute=0):
    return math.isfinite(actual) and math.isclose(
        actual, expected, rel_tol=relative, abs_tol=absolute
    )


def _landmarks(gmsh, landmarks, curves, tolerance):
    rows = []
    for name, point in landmarks:
        nearest = None
        for _, tag in curves:
            box = gmsh.model.getBoundingBox(1, tag)
            if any(
                not box[d] - tolerance <= point[d] <= box[d + 3] + tolerance
                for d in range(3)
            ):
                continue
            projected, parametric = gmsh.model.getClosestPoint(1, tag, list(point))
            low, high = gmsh.model.getParametrizationBounds(1, tag)
            if (
                len(parametric) != 1
                or not low[0] - 1e-12 <= parametric[0] <= high[0] + 1e-12
            ):
                continue
            distance = math.dist(point, projected)
            if nearest is None or distance < nearest["distance_m"]:
                nearest = {
                    "name": name,
                    "expected_cfd_m": list(point),
                    "curve_tag": tag,
                    "projected_cfd_m": list(map(float, projected)),
                    "distance_m": distance,
                    "projection_within_trim_parameter_bounds": True,
                }
        if nearest is None or nearest["distance_m"] > tolerance:
            raise ValueError(
                "Imported trimmed-curve landmark does not match: "
                + name
                + "; "
                + str(nearest)
            )
        rows.append(nearest)
    return rows


def _outer_faces(gmsh, faces, box, tolerance):
    groups = {str((axis, end)): [] for axis in range(3) for end in (0, 1)}
    wall = []
    for _, tag in faces:
        bounds = gmsh.model.getBoundingBox(2, tag)
        matches = []
        for axis in range(3):
            for end in (0, 1):
                plane = box[axis + 3 * end]
                if (
                    abs(bounds[axis] - plane) <= tolerance
                    and abs(bounds[axis + 3] - plane) <= tolerance
                    and all(
                        abs(bounds[d] - box[d]) <= tolerance
                        and abs(bounds[d + 3] - box[d + 3]) <= tolerance
                        for d in range(3)
                        if d != axis
                    )
                ):
                    matches.append(str((axis, end)))
        if len(matches) > 1:
            raise ValueError("Ambiguous farfield face")
        if matches:
            groups[matches[0]].append(tag)
        else:
            wall.append(tag)
    if any(len(tags) != 1 for tags in groups.values()) or not wall:
        raise ValueError(
            "Fluid boundary requires six farfield box faces and nonempty wing wall"
        )
    return wall, [tag for tags in groups.values() for tag in tags], groups


def _boundary_signature(gmsh, entities):
    """Exact coordinate/physical identity, independent of node/element IDs.

    Triangle cycles preserve winding while allowing harmless cyclic rotations.
    Reject coincident distinct boundary nodes, so coordinate-based connectivity
    cannot silently merge separately numbered topology.
    """
    model = gmsh.model
    physical = []
    if sorted(map(tuple, model.getPhysicalGroups())) != sorted(REGIONS.values()):
        raise ValueError("Candidate physical group inventory changed")
    for name, (dim, tag) in REGIONS.items():
        tags = sorted(map(int, model.getEntitiesForPhysicalGroup(dim, tag)))
        if model.getPhysicalName(dim, tag) != name or tags != sorted(entities[name]):
            raise ValueError("Candidate physical names/tags/entities changed")
        physical.append(
            {"dimension": dim, "physical_tag": tag, "name": name, "entity_tags": tags}
        )
    node_tags, coordinates, _ = model.mesh.getNodes()
    if len(coordinates) != 3 * len(node_tags):
        raise ValueError("Incomplete native surface-coordinate inventory")
    points = {
        int(tag): tuple(map(float, coordinates[3 * index : 3 * index + 3]))
        for index, tag in enumerate(node_tags)
    }
    groups, coordinate_owners = {}, {}

    def point_key(node):
        node = int(node)
        point = points[node]
        if not all(map(math.isfinite, point)):
            raise ValueError("Nonfinite native surface coordinate")
        owner = coordinate_owners.setdefault(point, node)
        if owner != node:
            raise ValueError(
                "Coincident distinct boundary nodes prevent topology signature"
            )
        return tuple(value.hex() for value in point)

    for name in ("wall", "farfield"):
        dim, physical_tag = REGIONS[name]
        payload, used_nodes, triangle_count = [], set(), 0
        for tag in sorted(entities[name]):
            kinds, elements, connectivity = model.mesh.getElements(2, tag)
            if set(map(int, kinds)) != {2}:
                raise ValueError("Candidate boundary requires linear triangles")
            triangles = []
            entity_nodes, _, _ = model.mesh.getNodes(
                2, tag, includeBoundary=True, returnParametricCoord=False
            )
            entity_nodes = set(map(int, entity_nodes))
            for element_tags, nodes in zip(elements, connectivity):
                if len(nodes) != 3 * len(element_tags):
                    raise ValueError("Incomplete native boundary triangles")
                for offset in range(0, len(nodes), 3):
                    node_ids = tuple(map(int, nodes[offset : offset + 3]))
                    if not set(node_ids) <= entity_nodes or len(set(node_ids)) != 3:
                        raise ValueError(
                            "Invalid native boundary connectivity/classification"
                        )
                    vertices = tuple(point_key(n) for n in node_ids)
                    triangles.append(min(vertices[k:] + vertices[:k] for k in range(3)))
            if not triangles:
                raise ValueError("Empty physical surface before/after candidate")
            used_nodes.update(entity_nodes)
            triangle_count += len(triangles)
            payload.append(
                {
                    "entity_tag": tag,
                    "coordinates": sorted(point_key(n) for n in entity_nodes),
                    "oriented_triangles": sorted(triangles),
                }
            )
        groups[name] = {
            "signature_sha256": digest(
                {
                    "name": name,
                    "dimension": dim,
                    "physical_tag": physical_tag,
                    "surfaces": payload,
                }
            ),
            "triangles": triangle_count,
            "nodes": len(used_nodes),
            "surfaces": len(payload),
        }
    return {
        "schema_version": 1,
        "signature_sha256": digest(
            {"physical_groups": physical, "boundary_groups": groups}
        ),
        "method": (
            "exact float.hex coordinates; cyclic oriented triangles; "
            "sorted physical names/tags/entities; no node or element IDs"
        ),
        "physical_groups": physical,
        "boundary_groups": groups,
    }


def build(gmsh, job, source, plan, report, optimization_profile="baseline"):
    occ = gmsh.model.occ
    gmsh.model.add("captured-wing-fluid")
    imported = occ.importShapes(
        str(job / "inputs/surface.brep"), highestDimOnly=True, format="brep"
    )
    if len(imported) != 1 or imported[0][0] != 3:
        raise ValueError("BREP import must contain exactly one solid")
    occ.dilate(imported, 0, 0, 0, 0.001, 0.001, 0.001)
    occ.rotate(imported, 0, 0, 0, 0, 0, 1, math.pi)
    occ.synchronize()
    solid = imported[0][1]
    surfaces = gmsh.model.getBoundary(
        imported, combined=False, oriented=False, recursive=False
    )
    curves = gmsh.model.getEntities(1)
    bounds = tuple(gmsh.model.getBoundingBox(3, solid))
    volume = occ.getMass(3, solid)
    area = math.fsum(occ.getMass(2, tag) for _, tag in surfaces)
    center = tuple(occ.getCenterOfMass(3, solid))
    minimum_edge = min(occ.getMass(1, tag) for _, tag in curves)
    tol, relative = plan["bounds_tolerance_m"], plan["geometry_relative_tolerance"]
    report["imported_measurements"] = {
        "bounds_m": list(bounds),
        "volume_m3": volume,
        "area_m2": area,
        "center_m": list(center),
        "faces": len(surfaces),
        "edges": len(curves),
        "minimum_edge_m": minimum_edge,
    }
    if (
        any(abs(a - b) > tol for a, b in zip(bounds, source.bounds_cfd_m))
        or not _close(volume, source.volume_mm3 * 1e-9, relative)
        or not _close(area, source.area_mm2 * 1e-6, relative)
        or math.dist(center, cad_mm_to_cfd_m(source.center_cad_mm)) > tol
        or len(surfaces) != source.face_count
        or len(curves) != source.edge_count
        or not _close(minimum_edge, source.min_edge_mm * 0.001, relative, 1e-12)
    ):
        raise ValueError(
            "Imported OCC differs from source bounds/mass/area/center/topology/edges"
        )
    landmarks = _landmarks(gmsh, source.landmarks, curves, tol)
    candidates = [center]
    points = dict(source.landmarks)
    if "right_root_le" in points and "right_root_te" in points:
        candidates.append(
            tuple(
                a + 0.3 * (b - a)
                for a, b in zip(points["right_root_le"], points["right_root_te"])
            )
        )
    interior = next(
        (p for p in candidates if gmsh.model.isInside(3, solid, list(p)) == 1), None
    )
    if interior is None:
        raise ValueError(
            "No declared candidate confirmed inside wing; unsupported geometry"
        )
    report["geometry"] = {
        "status": "passed",
        "transform": "CAD_flu mm -> uniform0.001 then piZ -> CFD_aft_right_up m",
        "bounds_m": list(bounds),
        "volume_m3": volume,
        "area_m2": area,
        "center_m": list(center),
        "faces": len(surfaces),
        "edges": len(curves),
        "minimum_edge_m": minimum_edge,
        "landmark_frame": "cfd_aft_right_up",
        "landmark_length_unit": "m",
        "landmarks": landmarks,
        "confirmed_wing_interior_m": list(interior),
    }
    write_json(job / "work/gmsh-native.json", report)
    report["stage"] = "farfield_boolean"
    box = plan["farfield_bounds_m"]
    outer = occ.addBox(*box[:3], *(box[d + 3] - box[d] for d in range(3)))
    fluid, _ = occ.cut([(3, outer)], imported, removeObject=True, removeTool=True)
    occ.synchronize()
    if len(fluid) != 1 or fluid[0][0] != 3 or gmsh.model.getEntities(3) != fluid:
        raise ValueError("Farfield subtraction must leave exactly one fluid volume")
    fluid_tag = fluid[0][1]
    expected_volume = math.prod(box[d + 3] - box[d] for d in range(3)) - volume
    actual_volume = occ.getMass(3, fluid_tag)
    farpoint = [box[d] + (box[d + 3] - box[d]) * 0.05 for d in range(3)]
    report["boolean_measurements"] = {
        "volume_m3": actual_volume,
        "expected_volume_m3": expected_volume,
        "wing_point_inside_fluid": gmsh.model.isInside(3, fluid_tag, list(interior)),
        "farpoint_inside_fluid": gmsh.model.isInside(3, fluid_tag, farpoint),
    }
    if (
        not _close(actual_volume, expected_volume, relative)
        or gmsh.model.isInside(3, fluid_tag, list(interior)) != 0
        or gmsh.model.isInside(3, fluid_tag, farpoint) != 1
    ):
        raise ValueError(
            "Boolean mass or wing-exclusion/farpoint-inclusion check failed"
        )
    boundary = gmsh.model.getBoundary(
        fluid, combined=False, oriented=False, recursive=False
    )
    wall, farfield, face_map = _outer_faces(gmsh, boundary, box, tol)
    if len(wall) != source.face_count or not _close(
        math.fsum(occ.getMass(2, t) for t in wall), area, relative
    ):
        raise ValueError("Fluid cavity wall does not preserve captured wing surface")
    entities = {"fluid": [fluid_tag], "wall": wall, "farfield": farfield}
    for name, (dim, tag) in REGIONS.items():
        gmsh.model.addPhysicalGroup(dim, entities[name], tag)
        gmsh.model.setPhysicalName(dim, tag, name)
    report["fluid_geometry"] = {
        "status": "passed",
        "volume_m3": actual_volume,
        "expected_volume_m3": expected_volume,
        "wing_interior_excluded": True,
        "farpoint_inside": True,
        "farpoint_m": farpoint,
        "outer_face_planes": face_map,
        "regions": {
            name: {"dimension": dim, "physical_tag": tag, "entities": entities[name]}
            for name, (dim, tag) in REGIONS.items()
        },
    }
    write_json(job / "work/gmsh-native.json", report)
    report["stage"] = "generate_mesh"
    options = {
        "General.NumThreads": plan["threads"],
        "Mesh.MaxNumThreads1D": 1,
        "Mesh.MaxNumThreads2D": 1,
        "Mesh.MaxNumThreads3D": 1,
        "Mesh.ElementOrder": plan["element_order"],
        "Mesh.Algorithm": plan["algorithm_2d"],
        "Mesh.Algorithm3D": plan["algorithm_3d"],
        "Mesh.Optimize": plan["optimize"],
        "Mesh.OptimizeNetgen": plan["optimize_netgen"],
        "Mesh.SaveAll": plan["save_all"],
        "Mesh.ScalingFactor": plan["export_scaling_factor"],
        "Mesh.Binary": 0,
        "Mesh.MeshSizeFromPoints": plan["size_from_points"],
        "Mesh.MeshSizeFromCurvature": plan["size_from_curvature"],
        "Mesh.MeshSizeExtendFromBoundary": plan["extend_size_from_boundary"],
        "Mesh.MeshSizeMin": plan["wall_size_m"],
        "Mesh.MeshSizeMax": plan["far_size_m"],
    }
    for name, value in options.items():
        gmsh.option.setNumber(name, value)
    observed_options = {name: gmsh.option.getNumber(name) for name in options}
    if observed_options != options:
        raise ValueError("Actual mesh options differ from requested frozen settings")
    distance = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(distance, "SurfacesList", wall)
    gmsh.model.mesh.field.setNumber(distance, "Sampling", plan["distance_sampling"])
    threshold = gmsh.model.mesh.field.add("Threshold")
    for name, value in {
        "InField": distance,
        "SizeMin": plan["wall_size_m"],
        "SizeMax": plan["far_size_m"],
        "DistMin": plan["distance_min_m"],
        "DistMax": plan["distance_max_m"],
    }.items():
        gmsh.model.mesh.field.setNumber(threshold, name, value)
    gmsh.model.mesh.field.setAsBackgroundMesh(threshold)
    report["mesh_options"] = options
    report["observed_mesh_options"] = observed_options
    report["distance_field"] = {
        "Sampling": plan["distance_sampling"],
        "SurfacesList": wall,
        "method": (
            "Gmsh OCC face point cloud KD-tree nearest-sample distance; "
            "approximate, not exact wall distance"
        ),
    }
    if optimization_profile == "netgen_once_occ":
        report["stage"] = "generate_candidate_boundary_2d"
        gmsh.model.mesh.generate(2)
        before = _boundary_signature(gmsh, entities)
        write_json(job / "work/boundary-before.json", before)
        report["optimization"] = {
            "profile": optimization_profile,
            "model": "live_OpenCASCADE",
            "automatic_netgen_passes_per_volume": 1,
            "boundary_before": before,
        }
        report["stage"] = "generate_3d_with_automatic_netgen"
        write_json(job / "work/gmsh-native.json", report)
        gmsh.model.mesh.generate(3)
        after = _boundary_signature(gmsh, entities)
        write_json(job / "work/boundary-after.json", after)
        unchanged = before == after
        report["optimization"].update(
            boundary_after=after, boundary_signature_unchanged=unchanged
        )
        if not unchanged:
            raise ValueError(
                "Live-OCC Netgen changed exact boundary mesh/physical identity"
            )
    else:
        gmsh.model.mesh.generate(3)
    kinds, elements, _ = gmsh.model.mesh.getElements(3)
    node_tags, _, _ = gmsh.model.mesh.getNodes()
    counts = {str(int(k)): len(tags) for k, tags in zip(kinds, elements)}
    count = sum(counts.values())
    report["generated_size"] = {
        "cells": count,
        "nodes": len(node_tags),
        "gmsh_cell_types": counts,
    }
    if (
        set(counts) != {"4"}
        or not 0 < count <= plan["max_cells"]
        or not 0 < len(node_tags) <= plan["max_nodes"]
    ):
        raise ValueError(
            "Generated mesh violates linear-tetrahedron/cell/node bounds: "
            + str(counts)
        )
    group_counts = {}
    for name in ("wall", "farfield"):
        by_entity = []
        for tag in entities[name]:
            types, tags, _ = gmsh.model.mesh.getElements(2, tag)
            if set(map(int, types)) != {2} or not sum(map(len, tags)):
                raise ValueError(
                    "Every physical boundary surface requires nonempty linear triangles"
                )
            by_entity.append({"entity_tag": tag, "triangles": sum(map(len, tags))})
        group_counts[name] = {
            "faces": sum(row["triangles"] for row in by_entity),
            "entities": by_entity,
        }
    report["counts"] = {
        "cells": count,
        "nodes": len(node_tags),
        "gmsh_cell_types": counts,
        "boundary_groups": group_counts,
    }
    report["stage"] = "write_su2"
    gmsh.write(str(job / "work/fluid.su2"))
    report.update(
        status="native_mesh_exported_not_yet_independently_verified", stage="complete"
    )
    write_json(job / "work/gmsh-native.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    job = parser.parse_args().job.resolve()
    report = {"schema_version": 1, "status": "starting", "stage": "validate_inputs"}
    gmsh = None
    initialized = False
    try:
        spec = JobSpec.from_dict(read_json(job / "spec.json"))
        report.update(job_id=spec.id, fingerprint=spec.fingerprint)
        runtime, source, _, plan = verify_case(spec, job / "inputs")
        runtime.verify_file()
        for variable in (
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS",
        ):
            os.environ[variable] = "1"
        module_spec = importlib.util.spec_from_file_location(
            "_awb_pinned_gmsh", runtime.api_path
        )
        gmsh = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(gmsh)
        if (
            Path(gmsh.libpath).resolve(strict=True)
            != Path(runtime.sdk_root) / "lib/libgmsh.4.15.2.dylib"
        ):
            raise ValueError("Gmsh API loaded an unexpected native library")
        gmsh.initialize(
            ["aeroworkbench-mesher", "-nopopup", "-nt", "1"],
            readConfigFiles=False,
            run=False,
        )
        initialized = True
        gmsh.option.setNumber("Geometry.OCCParallel", 0)
        if gmsh.option.getString("General.Version") != "4.15.2":
            raise ValueError("Actual initialized Gmsh version differs")
        report.update(
            stage="import_geometry",
            api_version=gmsh.__version__,
            build_info=gmsh.option.getString("General.BuildInfo"),
        )
        build(
            gmsh,
            job,
            source,
            plan,
            report,
            spec.to_dict()["settings"].get("optimization_profile", "baseline"),
        )
    except BaseException as exc:
        report.update(
            status="failed",
            error_type=type(exc).__name__,
            error=str(exc)[:2000],
            traceback=traceback.format_exc()[-8000:],
        )
        write_json(job / "work/gmsh-native-error.json", report)
        print(str(exc), file=sys.stderr, flush=True)
        raise
    finally:
        if initialized:
            gmsh.finalize()


if __name__ == "__main__":
    main()
