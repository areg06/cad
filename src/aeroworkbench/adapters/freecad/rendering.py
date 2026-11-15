"""GUI-thread tessellation into glTF; source BREP and engineering data stay intact."""

import hashlib
import json
import math
import os
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.adapters.export_files import prepare_root
from aeroworkbench.adapters.gltf import make_glb
from aeroworkbench.adapters.render_cache import KIND, prune
from aeroworkbench.commands.rendering import RenderSceneOutcome
from aeroworkbench.domain.rendering import Appearance
from aeroworkbench.domain.validation import new_id

from .host import diagnostics
from .printing import source_snapshot


def prepare_scene(backend, doc, project, request):
    import MeshPart

    backend._check_cancelled()
    original = source_snapshot(doc)
    parts = []
    palette = ((0.08, 0.32, 0.7, 1), (0.8, 0.12, 0.035, 1), (0.06, 0.6, 0.18, 1))
    for index, identifier in enumerate(request.object_ids):
        backend._check_cancelled()
        obj = backend._find(doc, identifier)
        shape = obj.Shape.copy(True, False)
        if not shape.isValid() or len(shape.Solids) != 1 or not shape.isClosed():
            raise ValueError(
                "Rendering currently requires one valid closed solid per component"
            )
        mesh = MeshPart.meshFromShape(
            Shape=shape,
            LinearDeflection=0.1,
            AngularDeflection=math.radians(10),
            Relative=False,
        )
        vertices, triangles = mesh.Topology
        box = shape.optimalBoundingBox(False, False)
        component = next(
            (c for c in project.geometry.components if c.id == identifier), None
        )
        transform = getattr(component, "transform", None)
        parts.append(
            {
                "id": identifier,
                "label": obj.Label,
                "vertices_mm": [tuple(v) for v in vertices],
                "triangles": triangles,
                "native_bounds_mm": (
                    (box.XMin, box.YMin, box.ZMin),
                    (box.XMax, box.YMax, box.ZMax),
                ),
                "brep_sha256": original["brep"][obj.Name],
                "native_volume_mm3": shape.Volume,
                "source_transform": transform.to_dict() if transform else None,
                "appearance": Appearance(palette[index % len(palette)]),
            }
        )
    raw, proofs = make_glb(parts, project.geometry.id, request.camera, request.settings)
    if source_snapshot(doc) != original:
        raise ValueError("Render tessellation changed its engineering source")
    cache = prepare_root(backend.runtime().root / "renders")
    identifier = new_id()
    stage = Path(tempfile.mkdtemp(prefix=".awb-render-", dir=cache))
    final = cache / identifier
    try:
        (stage / "scene.glb").write_bytes(raw)
        record = {
            "schema_version": 1,
            "kind": KIND,
            "job_id": identifier,
            "project_id": project.id,
            "geometry_revision_id": project.geometry.id,
            "revision_number": project.geometry.number,
            "host": diagnostics(),
            "format": "glTF2 GLB; meters, right-handed Y-up",
            "cad_to_gltf": "(X,Z,-Y)*0.001; proper rotation, no mirror",
            "glb_sha256": hashlib.sha256(raw).hexdigest(),
            "parts": proofs,
            "camera": asdict(request.camera),
            "settings": asdict(request.settings),
            "render_device": "CPU",
            "render_threads": 1,
            "appearance_is_engineering_material": False,
            "state": "prepared",
        }
        (stage / "scene.json").write_text(
            json.dumps(record, indent=2, allow_nan=False) + "\n"
        )
        backend._check_cancelled()
        os.rename(stage, final)
        prune(cache, current=final)
        return RenderSceneOutcome(
            project.id,
            project.geometry.id,
            identifier,
            str(final),
            str(final / "scene.glb"),
            record["glb_sha256"],
            tuple(proofs),
            True,
        )
    finally:
        if stage.exists():
            shutil.rmtree(stage)
