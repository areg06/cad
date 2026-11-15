"""Executed only by pinned Blender's background interpreter on an owned scene."""


def main():
    import hashlib
    import json
    import math
    import os
    import platform
    import resource
    import sys
    import time
    from pathlib import Path

    import bpy
    from mathutils import Vector

    sys.dont_write_bytecode = True
    started = time.perf_counter()
    directory = Path(sys.argv[sys.argv.index("--") + 1])
    record = json.loads((directory / "scene.json").read_text())
    assert bpy.app.version == (4, 5, 16), "Unvalidated Blender version"
    assert (
        hashlib.sha256((directory / "scene.glb").read_bytes()).hexdigest()
        == record["glb_sha256"]
    )
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(directory / "scene.glb"))
    proof = []
    all_points = []
    for part in record["parts"]:
        obj = bpy.data.objects.get(part["id"])
        assert obj is not None and obj.type == "MESH", "Missing imported component"
        assert obj.get("geometry_revision_id") == record["geometry_revision_id"]
        points = [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
        all_points.extend(points)
        lo = [min(v[i] for v in points) for i in range(3)]
        hi = [max(v[i] for v in points) for i in range(3)]
        expected = [[v * 0.001 for v in p] for p in part["mesh_bounds_mm"]]
        error = max(
            abs(a - b)
            for measured, target in zip((lo, hi), expected)
            for a, b in zip(measured, target)
        )
        assert error < 2e-6, f"Axis/scale/placement mismatch: {error}m"
        # Use local vertices and the transform determinant: world float32 dot/
        # cross products lose precision for a thin part translated far off-axis.
        local = [tuple(v.co) for v in obj.data.vertices]
        determinant = obj.matrix_world.to_3x3().determinant()
        terms = []
        for polygon in obj.data.polygons:
            assert len(polygon.vertices) == 3
            a, b, c = (local[i] for i in polygon.vertices)
            cross = (
                b[1] * c[2] - b[2] * c[1],
                b[2] * c[0] - b[0] * c[2],
                b[0] * c[1] - b[1] * c[0],
            )
            terms.append(sum(x * y for x, y in zip(a, cross)) / 6)
        volume = math.fsum(terms) * determinant
        target = part["mesh_volume_mm3"] * 1e-9
        assert volume > 0 and abs(volume - target) < max(1e-12, target * 1e-5), (
            f"Winding/scale mismatch: actual{volume} vs expected{target}m3"
        )
        assert determinant > 0, "Unexpected reflected object transform"
        proof.append(
            {
                "id": part["id"],
                "bounds_m": (lo, hi),
                "maximum_bound_error_m": error,
                "signed_volume_m3": volume,
                "transform_determinant": determinant,
                "geometry_revision_id": obj["geometry_revision_id"],
                "appearance_materials": len(obj.data.materials),
            }
        )
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.camera = bpy.data.objects["AWB_SavedCamera"]
    expected_eye = Vector(tuple(v * 0.001 for v in record["camera"]["eye_cad_mm"]))
    assert (scene.camera.matrix_world.translation - expected_eye).length < 2e-6
    direction = (
        Vector(tuple(v * 0.001 for v in record["camera"]["target_cad_mm"]))
        - expected_eye
    )
    actual_direction = scene.camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    assert direction.normalized().dot(actual_direction) > 1 - 1e-6
    lo = Vector(tuple(min(p[i] for p in all_points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in all_points) for i in range(3)))
    centre = (lo + hi) / 2
    scale = max((hi - lo).length, 0.05)

    def material(name, colour, roughness):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*colour, 1)
        shader.inputs["Roughness"].default_value = roughness
        return mat

    bpy.ops.mesh.primitive_plane_add(
        size=scale * 8, location=(centre.x, centre.y, lo.z - scale * 0.04)
    )
    floor = bpy.context.object
    floor.name = "AWB_StudioFloor_derived_only"
    floor.data.materials.append(material("Studio matte floor", (0.18, 0.2, 0.24), 0.8))
    for name, relative, power, size in (
        ("Key", (0.7, -1, 1.4), 80, 1.2),
        ("Fill", (-1, -0.4, 0.7), 30, 1.5),
        ("Rim", (0, 1.2, 1), 60, 1),
    ):
        light = bpy.data.lights.new("AWB_" + name, "AREA")
        light.energy = power * scale * scale
        light.shape = "DISK"
        light.size = size * scale
        obj = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(obj)
        obj.location = centre + Vector(relative) * scale
        obj.rotation_euler = (centre - obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.09,
        0.11,
        0.16,
        1,
    )
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = record["settings"]["samples"]
    scene.cycles.seed = record["settings"]["seed"]
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 1
    scene.render.resolution_x = record["settings"]["width"]
    scene.render.resolution_y = record["settings"]["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.filepath = str(directory / "preview.png")
    scene["AeroWorkbenchSourceRevision"] = record["geometry_revision_id"]
    scene["AeroWorkbenchSourceGLB_SHA256"] = record["glb_sha256"]
    scene["EngineeringMaterialProperties"] = False
    bpy.ops.wm.save_as_mainfile(filepath=str(directory / "studio.blend"))
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (directory / "render-phase.json").write_text(
        json.dumps({"phase": "rendering", "pid": os.getpid()})
    )
    render_started = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    render_ms = (time.perf_counter() - render_started) * 1000
    image = bpy.data.images.load(str(directory / "preview.png"), check_existing=False)
    pixels = list(image.pixels)
    assert tuple(image.size) == (
        record["settings"]["width"],
        record["settings"]["height"],
    )
    rgb = [value for i, value in enumerate(pixels) if i % 4 != 3]
    assert max(rgb) - min(rgb) > 0.05, "Rendered file has no useful tonal range"
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    multiplier = 1 if platform.system() == "Darwin" else 1024
    result = {
        "status": "PASS",
        "kind": "actual Blender Cycles CPU still",
        "pid": os.getpid(),
        "version": bpy.app.version_string,
        "build_hash": bpy.app.build_hash.decode(),
        "geometry_revision_id": record["geometry_revision_id"],
        "glb_sha256": record["glb_sha256"],
        "device": scene.cycles.device,
        "threads": scene.render.threads,
        "samples": scene.cycles.samples,
        "seed": scene.cycles.seed,
        "render_ms": render_ms,
        "total_script_ms": (time.perf_counter() - started) * 1000,
        "lifetime_peak_before_render_bytes": before * multiplier,
        "lifetime_peak_rss_bytes": peak * multiplier,
        "memory_kind": "Blender getrusage lifetime peak; not combined-host/OS cap",
        "parts": proof,
        "image_dimensions": list(image.size),
        "rgb_range": (min(rgb), max(rgb)),
        "png_sha256": hashlib.sha256(
            (directory / "preview.png").read_bytes()
        ).hexdigest(),
        "view_transform": scene.view_settings.view_transform,
        "look": scene.view_settings.look,
        "saved_camera_eye_m": list(scene.camera.matrix_world.translation),
    }
    (directory / "render-result.json").write_text(json.dumps(result, indent=2) + "\n")
    print("AWB_RENDER_PASS", record["geometry_revision_id"], flush=True)


if __name__ == "__main__":
    main()
