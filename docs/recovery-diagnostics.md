# Recovery and process diagnostics

Prompt 11 targets the audited M2/8 GiB Mac and adopted FreeCAD 27.1.0dev /
Python 3.13.18 / Qt 6.11.3. Native evidence is separate from host-free file and
resource tests. See [progress](progress.md) for the completion gate.

## Use

The project dock has **Checkpoint now**, **Open recovery…** and **Run diagnostics**.
Recovery autosave is off initially. Enable its checkbox to checkpoint changed
active projects every 30 seconds. It saves recovery copies, without saving over
the working file. Parameter/reference fingerprints skip unchanged projects;
the process remembers at most 16 project fingerprints. Deactivating the workbench
stops its one owned timer, releases cached mesh bytes and closes its log handler.
Reactivation reuses the same timer and signal connections.

Open recovery validates the record, native checksum, project parameters, proxy
types, semantic references, measured dimensions and volumes. It opens a separate
unsaved document with an empty FileName and manifest link. Use **Save project as…**
to create a new native/manifest pair. The typed Save command refuses paths inside
the source recovery generation. Existing working documents and checkpoint files
are preserved. Native host Save/Save As tools remain available; arbitrary edits
outside the typed workflows do not inherit their validation guarantees.

Run diagnostics requires one selected managed wing. It rebuilds a detached solid,
measures wall time, creates a mesh with explicit 1 mm linear / 30 degree angular
deflection defaults and records actual exported STL bytes. Mesh coordinates use
the project's millimetres; STL itself has no unit declaration. This diagnostic
mesh has no printing or manufacturing acceptance claim.

All recovery and diagnostics run synchronously on the host GUI thread under the
same mutation lock as CAD edits. A long rebuild can temporarily block the UI.
No solver process is started. MeshPart is imported on the first mesh diagnostic,
not by importing the package or initializing the workbench. Startup registers
only this addon's known lightweight ProjectProxy/WingProxy/DatumProxy modules
for supported native restoration, without changing FreeCAD's security policy.

## Storage, limits and settings

The runtime root is `FreeCAD.getUserAppDataDir()/AeroWorkbench`. On this host it
is `~/Library/Application Support/FreeCAD/v27-1/AeroWorkbench`.

- `recovery/<project UUID>/<generation UUID>/` holds a native saveCopy,
  recovery.json with the measured snapshot/hash, and an ownership marker.
  Publish latest.json only after both files are complete. Keep three complete
  owned generations per project, protecting current and previous pointers.
  Corrupt current pointers can fall back to the previous verified generation;
  unknown future schemas refuse. Unknown user files/symlinks and incomplete
  interrupted generations are preserved for investigation, not blindly deleted.
- `diagnostics/` keeps the latest five recognized report/mesh pairs. Reports
  contain current-process metrics, versions, project/object/revision UUIDs,
  measured times/counts/bytes and the labelled admission estimate. They contain
  no system inventory, credentials, other process metrics or command arguments.
- `logs/events.log` rotates at 65,536 bytes with two backups. Logging starts only
  when recovery/diagnostics are used. Its strict structured field list contains
  event/command name, status and duration; paths, parameters and exception text
  are omitted. Repeated enable calls reuse one handler.
- The in-memory LRU holds at most two immutable STL byte payloads and 8 MiB total
  payload, keyed by geometry revision UUID, stable object ID, BREP digest and
  tessellation settings. Edits/Undo/Redo evict an obsolete revision immediately.
  Native mesh/candidate objects are local variables, not stored in the cache.
- Checkpoint native files are limited to 32 MiB, checked after saveCopy completes.
  This is an admission/retention safeguard, not an OS disk-write quota. A process
  interruption can leave unpublished owned files; it cannot publish a half record.

Optional `runtime.json` under the runtime root has schema_version 1 and a `policy`
object with every RuntimePolicy field. Defaults in bytes/counts/seconds:

```json
{
  "schema_version": 1,
  "policy": {
    "process_budget_bytes": 1610612736,
    "estimated_job_bytes": 268435456,
    "max_heavy_jobs": 1,
    "cache_entries": 2,
    "cache_bytes": 8388608,
    "recovery_keep": 3,
    "max_checkpoint_bytes": 33554432,
    "autosave_interval_s": 30,
    "log_bytes": 65536,
    "log_backups": 2
  }
}
```

Settings are read lazily once per process. Edit with FreeCAD closed. Invalid or
future settings refuse the optional feature and preserve the file. No settings
file is created by default. Recovery/mesh diagnostic jobs reserve a process-local
admission slot (one by default); current physical footprint plus the configured
256 MiB estimate must fit the 1.5 GiB soft process budget. Ordinary CAD mutations
remain serialized by their native transaction lock. This estimate does not cap
native allocations, GPU/unified memory, other FreeCAD instances or other apps;
it is not a measured upper bound for arbitrary geometry. Keep the tested modest
fixture before increasing complexity or job concurrency.

## Measured scope and local baseline

macOS `proc_pid_rusage` RUSAGE_INFO_V0 provides this PID's current resident bytes
and physical footprint. RSS includes resident mappings, including shared pages;
physical footprint is the kernel's process accounting metric and can differ
substantially. `getrusage(RUSAGE_SELF).ru_maxrss` is the process lifetime resident
high-water value in bytes on this Darwin implementation, not a per-job peak.
These values fluctuate with reclaim/compression and retained native allocators.
They do not measure total system memory pressure or GPU memory independently.
Wall-clock rebuild/tessellation durations include scheduling effects. Exported
mesh size is the actual file length, not a memory estimate.

Observed 2026-11-15 local run (console process PID 6176): one NACA 0012 wing,
root/tip 240/140 mm, 24 span edits cycling 1255–1280 mm, 8 saved-project
reopen/close cycles, no concurrent heavy worker:

| Metric | Observation |
| --- | --- |
| Typed edit wall time | 587–617 ms; median 592 ms |
| Detached kernel rebuild | 491–517 ms; median 498 ms |
| Mesh | 39,884 bytes, 796 facets, 400 points |
| Edit-loop process RSS | 598.4–633.4 MiB |
| Edit-loop physical footprint | 457.0–574.9 MiB |
| Reopen/close physical footprint | 86.8–92.4 MiB; last six 92.27–92.38 MiB |
| Native document objects / Undo | 3 objects; Undo reached 20 and stayed at 20 |
| Cache / active heavy jobs after requests | 1 entry / 39,884 payload bytes; 0 jobs |

The first mesh request loaded MeshPart; the next request hit the cache with the
same bytes. Memory grew during geometry work and retained Undo history. Closing
documents released most charged footprint; later reopen cycles grew by about
0.11 MiB across the last six samples. RSS retained shared/native mappings.
Observed bounded cache bytes, document count, native Undo depth and near-flat
late reopen samples provide no concrete evidence of an unbounded application
reference leak in this fixture. A finite run cannot establish universal leak
freedom, and allocator/system effects prevent extrapolating a precise slope.
Do not expand to aircraft assemblies based on this wing-only baseline.

## Evidence and reproduction

Run the two native processes sequentially:

```sh
.venv/bin/python scripts/check_runtime.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecadcmd" \
  --work-dir tmp/runtime-new-run --evidence-dir docs/evidence
```

The runner requires a new work directory, times out bounded workloads, and checks
both process exit and actual PASS JSON. PID 6194 independently recovered the
earlier checkpoint, restored the three proxy types and recomputed a valid solid.
The original delivered FCStd bytes remained unchanged.

The interrupted-sidecar test uses a copy of the real saved native/manifest pair.
A child exits with code 71 after the new head tempfile is flushed/fsynced but
before os.replace. The prior valid head remains. A separately deliberately
truncated head restores its validated matching `.bak`; a backup with a different
native hash refuses. Unknown future schemas are never overwritten. This is
fault injection, not physical power-loss or disk-full evidence, and it does not
make native save plus manifest publication one atomic cross-file transaction.

Evidence: [native benchmark](evidence/prompt11-benchmark.json),
[fresh-process recovery](evidence/prompt11-fresh-recovery.json),
[interruption injection](evidence/prompt11-interrupted-sidecar.json),
[measured summary](evidence/prompt11-runtime-summary.json).
Host-free tests separately cover admission denial/release, LRU bounds, structured
log rotation/cleanup, generation retention and checksum/schema guards.

Terra native GUI results use the documented temporary startup profile, with
original preferences restored after quitting. See current progress for observed
UI acceptance; headless results alone are not GUI passes.

## API sources

Verified against the installed runtime and its release:

- FreeCAD weekly-2026.11.11 [DocumentPyImp.cpp](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/App/DocumentPyImp.cpp)
  exposes saveCopy; live tests additionally check complete source payload/history.
- Same release [MeshPart API](https://github.com/FreeCAD/FreeCAD/blob/weekly-2026.11.11/src/Mod/MeshPart/App/AppMeshPartPy.cpp)
  exposes meshFromShape with LinearDeflection/AngularDeflection/Relative.
  The installed CAM SurfaceSupport.py also exercises these keywords.
- Apple [resource.h](https://github.com/apple/darwin-xnu/blob/main/bsd/sys/resource.h)
  defines RUSAGE_INFO_V0 and resident/physical-footprint fields. The installed
  Xcode MacOSX.sdk sys/resource.h and libproc.h verified the exact v0 ABI and
  proc_pid_rusage signature (the SDK also has newer flavors; none are assumed).
- Apple [kern_resource.c](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_resource.c)
  assigns native resident_size_max to ru_maxrss. Older archived man pages describe
  different units; this adapter uses the current Darwin byte result and records
  its source explicitly.
