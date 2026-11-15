# Asymmetric native/render example

Generated fixture only. No physical or engineering material acceptance is implied.

- `asymmetric.FCStd` and `asymmetric.awb.json`: saved managed native project and
  linked SHA/revision manifest, unchanged by tessellation/rendering.
- `asymmetric.glb`: standard glTF2 binary mesh/appearance/node/camera scene.
- `scene.json`: source revision, geometry digests, camera, settings and native/
  mesh bounds/volume evidence for this exact scene.
- [Actual CPU still](../../docs/assets/prompt21-render.png): generated with the
  supplied scene in Blender4.5.16 LTS,640×480/16samples/one CPU thread.

The blue main wing, raised copper/red fin on CAD+Y and smaller green marker on
CAD-Y make placement/mirror mistakes visible. All three imported components also
pass numerical bounds, volume, determinant and revision checks. Appearance colors
are render-only; the engineering model contains no inferred material properties.

Open the native file with AeroWorkbench Open project to verify its sidecar. The
GLB can be imported directly by Blender's standard glTF importer. Its camera is
included; the versioned worker adds studio lights/floor and saves studio.blend.

To render this exact saved scene without writing into the example directory:

```
PYTHONPATH=src .venv/bin/python - <<'PY'
import json
import shutil
from pathlib import Path
from aeroworkbench.adapters.blender import render_job

source = Path("examples/render")
record = json.loads((source / "scene.json").read_text())
target = Path("output/render") / record["job_id"]
target.mkdir(parents=True, exist_ok=False)  # Choose a fresh output location.
shutil.copy2(source / "asymmetric.glb", target / "scene.glb")
shutil.copy2(source / "scene.json", target / "scene.json")
print(render_job(target)["image_path"])
PY
```

The reproduction output already exists locally from the acceptance check. Use
another fresh parent directory to repeat it. Compare source revision/GLB hash and
settings; exact cross-machine pixel identity is not promised. Actual measured
reproduction evidence is in docs/evidence/prompt21-reproduction.json.
That observed repetition has identical decoded PNG scanlines; file hashes differ
because of render metadata.
