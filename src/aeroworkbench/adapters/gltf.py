"""Bounded glTF2 binary scene writer using meters, PBR appearances and a camera."""

import json
import math
import re
import struct
from dataclasses import asdict

from aeroworkbench.domain.export_validation import check_mesh
from aeroworkbench.domain.rendering import Appearance, cad_to_gltf
from aeroworkbench.domain.validation import number, stable_id, text, vector3

MAX_GLB_BYTES = 16 * 1024 * 1024
MAX_FACETS = 100000


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _unit(v):
    length = math.sqrt(sum(x * x for x in v))
    return tuple(x / length for x in v)


def camera_matrix(camera):
    eye, target = cad_to_gltf(camera.eye_cad_mm), cad_to_gltf(camera.target_cad_mm)
    back = _unit(tuple(a - b for a, b in zip(eye, target)))
    right = _unit(_cross((0, 1, 0), back))
    up = _cross(back, right)
    return [*right, 0, *up, 0, *back, 0, *eye, 1]


def make_glb(parts, revision_id, camera, settings):
    """Parts carry independent native tessellation; world positions are CAD mm.

    Source transforms are already baked into the native geometry. Rebase each
    mesh about its CAD bounding-box centre, storing that translation as a glTF
    node transform. Retain the canonical transform separately in node extras.
    """
    stable_id(revision_id, "render geometry revision")
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= 16:
        raise ValueError("Render scene supports1–16 components")
    scene = {
        "asset": {
            "version": "2.0",
            "generator": "AeroWorkbench",
            "extras": {
                "geometry_revision_id": revision_id,
                "source_frame": "cad_flu_mm",
                "axis_conversion": "(X,Y,Z)mm -> (X,Z,-Y)*0.001m; determinant+1",
                "engineering_material_properties": False,
            },
        },
        "scene": 0,
        "scenes": [{"nodes": []}],
        "nodes": [],
        "meshes": [],
        "materials": [],
        "accessors": [],
        "bufferViews": [],
        "buffers": [],
        "cameras": [
            {
                "name": "Saved render camera",
                "type": "perspective",
                "perspective": {
                    "yfov": math.radians(camera.vertical_fov_deg),
                    "aspectRatio": settings.width / settings.height,
                    "znear": 0.001,
                    "zfar": 10000,
                },
            }
        ],
    }
    payload = bytearray()
    proofs = []
    facet_count = 0

    def block(raw, component_type, kind, count, target, **extra):
        while len(payload) % 4:
            payload.append(0)
        view = len(scene["bufferViews"])
        scene["bufferViews"].append(
            {
                "buffer": 0,
                "byteOffset": len(payload),
                "byteLength": len(raw),
                "target": target,
            }
        )
        payload.extend(raw)
        index = len(scene["accessors"])
        scene["accessors"].append(
            {
                "bufferView": view,
                "componentType": component_type,
                "count": count,
                "type": kind,
                **extra,
            }
        )
        return index

    for part in parts:
        identifier = stable_id(part["id"], "render component")
        text(part["label"], "render label")
        if not isinstance(part["brep_sha256"], str) or not re.fullmatch(
            "[0-9a-f]{64}", part["brep_sha256"]
        ):
            raise ValueError("Render source needs a native geometry digest")
        vertices = tuple(vector3(v, "render vertex mm") for v in part["vertices_mm"])
        faces = tuple(tuple(f) for f in part["triangles"])
        facet_count += len(faces)
        if not 1 <= len(faces) or facet_count > MAX_FACETS:
            raise ValueError("Render scene exceeds100000 facets")
        if not vertices or len(vertices) > 300000:
            raise ValueError("Render component exceeds vertex bound")
        if any(
            len(f) != 3
            or any(type(i) is not int or not 0 <= i < len(vertices) for i in f)
            for f in faces
        ):
            raise ValueError("Render mesh has invalid triangle indices")
        checks = check_mesh(tuple(tuple(vertices[i] for i in f) for f in faces))
        if not checks.passed:
            raise ValueError("Render mesh is not one closed outward component")
        native_bounds = tuple(
            vector3(v, "native render bound") for v in part["native_bounds_mm"]
        )
        if len(native_bounds) != 2:
            raise ValueError("Native render bounds must have minimum and maximum")
        bound_error = max(
            abs(a - b)
            for native, mesh in zip(native_bounds, checks.bounds_mm)
            for a, b in zip(native, mesh)
        )
        if bound_error > 0.200001:
            raise ValueError(
                "Tessellation differs from native CAD bounds by more than0.2mm"
            )
        native_volume = number(part["native_volume_mm3"], "native volume mm3", 1e-12)
        if native_volume <= 0 or abs(
            sum(checks.signed_volumes_mm3) - native_volume
        ) > max(0.001, native_volume * 0.02):
            raise ValueError(
                "Render tessellation volume differs from CAD by more than2%"
            )
        lo, hi = checks.bounds_mm
        anchor = tuple((a + b) / 2 for a, b in zip(lo, hi))
        local = tuple(
            cad_to_gltf(tuple(p - a for p, a in zip(v, anchor))) for v in vertices
        )
        minimum = [min(v[i] for v in local) for i in range(3)]
        maximum = [max(v[i] for v in local) for i in range(3)]
        positions = block(
            b"".join(struct.pack("<3f", *v) for v in local),
            5126,
            "VEC3",
            len(local),
            34962,
            min=minimum,
            max=maximum,
        )
        indices = block(
            b"".join(struct.pack("<3I", *f) for f in faces),
            5125,
            "SCALAR",
            len(faces) * 3,
            34963,
        )
        appearance = part.get("appearance", Appearance())
        if not isinstance(appearance, Appearance):
            raise ValueError("Validated render appearance required")
        index = len(scene["meshes"])
        scene["materials"].append(
            {
                "name": part["label"] + " appearance only",
                "pbrMetallicRoughness": {
                    "baseColorFactor": appearance.rgba,
                    "metallicFactor": appearance.metallic,
                    "roughnessFactor": appearance.roughness,
                },
                "doubleSided": False,
                "alphaMode": "BLEND" if appearance.rgba[3] < 1 else "OPAQUE",
                "extras": {"engineering_material": False},
            }
        )
        scene["meshes"].append(
            {
                "name": part["label"],
                "primitives": [
                    {
                        "attributes": {"POSITION": positions},
                        "indices": indices,
                        "material": index,
                        "mode": 4,
                    }
                ],
            }
        )
        scene["scenes"][0]["nodes"].append(len(scene["nodes"]))
        scene["nodes"].append(
            {
                "name": identifier,
                "mesh": index,
                "translation": cad_to_gltf(anchor),
                "extras": {
                    "stable_id": identifier,
                    "label": part["label"],
                    "geometry_revision_id": revision_id,
                    "canonical_component_transform_baked": part.get("source_transform"),
                    "source_native_brep_sha256": part["brep_sha256"],
                },
            }
        )
        proofs.append(
            {
                "id": identifier,
                "label": part["label"],
                "native_bounds_mm": part["native_bounds_mm"],
                "mesh_bounds_mm": checks.bounds_mm,
                "mesh_volume_mm3": sum(checks.signed_volumes_mm3),
                "native_volume_mm3": native_volume,
                "native_to_mesh_maximum_bound_error_mm": bound_error,
                "native_to_mesh_bound_tolerance_mm": 0.2,
                "native_to_mesh_volume_relative_tolerance": 0.02,
                "facets": len(faces),
                "node_translation_m": cad_to_gltf(anchor),
                "rotation_determinant": 1,
                "appearance": asdict(appearance),
                "source_brep_sha256": part["brep_sha256"],
            }
        )
    scene["scenes"][0]["nodes"].append(len(scene["nodes"]))
    scene["nodes"].append(
        {"name": "AWB_SavedCamera", "camera": 0, "matrix": camera_matrix(camera)}
    )
    scene["buffers"].append({"byteLength": len(payload)})
    raw = json.dumps(scene, separators=(",", ":"), allow_nan=False).encode()
    raw += b" " * (-len(raw) % 4)
    payload.extend(b"\0" * (-len(payload) % 4))
    length = 12 + 8 + len(raw) + 8 + len(payload)
    if length > MAX_GLB_BYTES:
        raise ValueError("Render GLB exceeds16MiB")
    return (
        struct.pack("<4sII", b"glTF", 2, length)
        + struct.pack("<I4s", len(raw), b"JSON")
        + raw
        + struct.pack("<I4s", len(payload), b"BIN\0")
        + payload
    ), proofs
