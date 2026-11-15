# Revision-bound CPU rendering

Prompt21 exports a **standard glTF2 binary scene (GLB)** from copied native
tessellation. Blender4.5.16 LTS imports it with its maintained bundled importer.
The engineering BREP, project metadata, history and Modified state stay unchanged.
Appearance colors/metallic/roughness factors are independent of engineering
material properties; they imply no density, strength or physical finish.

## Scene and coordinates

The GLB embeds triangle buffers, component nodes, linear PBR appearance factors
and a saved perspective camera. It has no external texture/buffer dependencies.
Each component retains stable ID, parent geometry revision, native BREP digest
and canonical component transform in extras. Source transforms are already baked
into the native shape. Transform extras retain the project-aircraft FRD definition.
They are provenance rather than another glTF matrix. Mesh vertices are rebased
about their bounding-box center;
that translation becomes the glTF node transform. Canonical rotations remain
metadata rather than being applied twice.

| CAD FLU, millimeters | glTF, meters | Imported Blender, meters |
| --- | --- | --- |
| +X forward | +X | +X |
| +Y left | -Z | +Y |
| +Z up | +Y | +Z |

CAD→glTF is `(X,Z,-Y)×0.001`, a proper rotation with determinant+1. Blender's
standard importer returns CAD orientation in its Z-up frame. Camera position,
target direction, bounds, signed volume, revision extras and positive object
determinants are checked in the actual imported Blender scene before rendering.

Native tessellation uses an independent shape copy, absolute0.1mm/10° deflection.
Require one closed outward mesh component per selected solid, no degenerate or
duplicate triangles, open/nonmanifold/inconsistent edges. Mesh bounds must match
native CAD within0.2mm and volume within2% (absolute floor0.001mm³). This is a
derived approximation, not exact BREP or a complete self-intersection proof.
Imported Blender bounds must match exported mesh bounds within2e-6m; signed
volume within max(1e-12m³,1e-5relative). Local double-precision volume accumulation
avoids cancellation in world-coordinate float32 calculations for thin offset parts.

Limits:1–16 components,100000 total facets,16MiB GLB,8MiB PNG,32MiB recognized
outputs/job, two recent recognized derived cache directories and64MiB. Direct
symlinks refuse. Retention only removes identified UUID cache directories with
recognized generated filenames. Foreign files/directories and user additions
are preserved, so manually modified cache directories require manual management.
These are file/admission bounds, not OS memory caps or limits on arbitrary tools.

## Native workflow

Open AeroWorkbench → Render selected components. A solid selection defines the
scope; an empty solid selection explicitly lists all managed project components.
Internal metadata in Select All is ignored. Unmanaged shape selections reject.
The form names the components and binds their document/revision before Render.

Enter camera eye/target in CAD mm and vertical field of view. Start with the
default640×480,16sample, one-thread CPU preview;320×240/8 is also available.
The camera is saved in GLB/scene.json and the resulting studio.blend. Render
creates a new derived cache entry and starts an owned background subprocess.
The modeless UI stays responsive; Stop/Close requests cancellation. Application
quit also cancels and gives the owned worker a bounded cleanup interval.

Blender runs with `--background --factory-startup --disable-autoexec` and
`--threads 1 --python-exit-code 1 --python VERSIONED_SCRIPT -- JOB_DIRECTORY`. CAD access
remains on the GUI thread; the worker never imports FreeCAD or Qt. One worker and
the common soft admission policy apply. A missing executable produces a dependency
diagnostic before a render; it cannot produce a success placeholder image.
Logs are capped64KiB and the subprocess180s. Cancellation terminates only its
owned POSIX process group, waits, escalates if necessary, and removes partial
images/worker-success receipts. No automatic retry is performed.

The versioned Blender script imports/validates the actual GLB, uses Cycles **CPU**,
one thread, fixed seed21,16samples,4bounces and no denoising. The studio preset adds
an independent matte floor, world fill and three area lights: key/fill/rim powers
80/30/60×scene-diagonal², with saved positions/sizes. Factory AgX tone mapping is
recorded. Studio additions exist only in the derived Blender scene.

`preview.png`, `studio.blend`, render-result.json and worker-result.json record
source revision, GLB/image/scene/script hashes, camera, actual version/build,
settings, duration and Blender lifetime peak RSS. The UI displays the recorded
revision; if the engineering document changes during rendering, it labels the
image as belonging to the earlier revision. Manual editing never changes an
already exported scene silently. GPU options, Metal and CUDA were not selected.

## Observed evidence and reproduction

Actual asymmetric fixture:1000mm main wing, raised/rotated red fin at CAD+Y,+Z,
smaller rotated green marker at CAD-Y,+Z. Native and imported bounds, outward
volumes, determinant+1 and stable revisions pass. The native form remains usable
during rendering and displays the actual image at the still-current source
revision. The [saved image](assets/prompt21-render.png) is a low-sample preview;
visible grain is expected. See the [native/GLB example](../examples/render/README.md).

Final native/API hostPID27774 exits0. Cycles render6110.22ms, lifetime peak
277905408 bytes. Separate Terra native-button run5840ms approximately, peak
290881536 bytes, source snapshot unchanged and normal exit. These are per-process
observations, not combined-host memory caps or guarantees for larger assemblies.
Actual owned cancellation at the render-stage boundary exits the child and removes
its partial image. Manual Stop is separately UNRUN in the successful UI session.

Reproduce the full actual source/native/Blender/cancellation check:

```
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_rendering.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecad" \
  --work-dir tmp/prompt21/FRESH_DIRECTORY \
  --evidence docs/evidence/prompt21-rendering.json
```

Pinned APIs/sources: [glTF2 specification](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc),
[Blender4.5.16 command interface source](https://github.com/blender/blender/blob/v4.5.16/source/creator/creator_args.cc),
installed `--help` and actual RNA/operator probe. Public Blender API/manual hosts
returned HTTP403 here; installed APIs and pinned primary source verify the actual
integration. Used APIs include import_scene.gltf, render.render, wm.save_as_mainfile,
Cycles CPU settings, glTF extras, camera/world matrices and area/PBR nodes.

Official [Apple Silicon download directory](https://download.blender.org/release/Blender4.5/):
4.5.16 DMG311568732 bytes, SHA256
`c5cd40979f30033bc55ca84fccd00f2c1ddebb1d2f41618f220ef1f596d8b0f6`
matches official4.5.16.sha256. Source/copied app deep strict signatures pass.
Installed independently at `~/Applications/Blender-4.5.16.app`, build3f6797307da5.
Existing FreeCAD and stable host are preserved. FreeCAD's in-process Python/Qt
are unchanged; Blender's bundled runtime stays in its separate process.

The saved native/GLB fixture was also copied to a fresh output directory and
rendered through the final worker. Source revision/GLB hash match, and decoded
PNG scanlines exactly match the native-button run. PNG byte hashes differ in
render metadata text chunks. This is one observed same-machine repetition,
not a cross-platform bitwise guarantee.

Evidence under docs/evidence: prompt21-rendering, dependency, manual-controls,
reproduction and host-preservation JSON. Initial world-float32 volume check failed;
local-double accumulation passes at the same tolerance on the same GLB. Initial
lighting was overexposed; only derived lighting/camera changed. Strict selection
guard initially rejected manual selection; explicit managed scope fixes that
workflow. These failed attempts remain separate from accepted runs.
