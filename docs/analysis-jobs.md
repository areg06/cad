# Analysis jobs and worker contract 1

Prompt23 implements durable execution infrastructure. Its sole registered adapter
is `synthetic.lifecycle/1`, solver `SYNTHETIC_NOT_A_SOLVER/1`. Every generated value,
artifact and result is labelled SYNTHETIC. No aerodynamic or structural prediction
is produced. There is no new analysis panel or MCP tool in this task.

## Immutable provenance

`domain.jobs.JobSpec` is frozen and JSON-only. Schema1 captures job/case/project
UUIDs, geometry revision UUID and SHA256, representation, explicit geometry length
unit/frame/angle unit, adapter/solver identities and versions, analysis frame,
explicit-unit operating conditions/references with sources, material sources
(including a justified not-applicable statement), input inventory/hash/size/role,
settings, deadline and estimated memory. Optional mesh UUID/hash must match a
captured mesh input. Non-fixture geometry must match a geometry input hash.

Native project geometry uses canonical sorted finite domain JSON, mm,
aircraft FRD and degrees. Its hash identifies the canonical engineering snapshot,
not byte-identical OCCT BREP across reopen/Undo. Separate BREP or normalized
airfoil snapshots must declare their own representation/units/frame. Supported
frames include aircraft FRD, CAD FLU and airfoil XY aft/up; no conversion is
silently inferred. The SI quantity convention does not change CAD input mm.

Inputs are copied to a private per-job `inputs/` directory, hash-checked before
and after copying, made read-only and checked again before execution. Settings
reject duplicate keys/nonfinite numbers. Credentials are neither fields nor
worker environment inputs. Frozen records are integrity checks against accidental
changes, not signatures or protection against another process owned by the user.

Exact duplicate fingerprints reuse the existing job, including failed/interrupted
jobs; no uncertain computation is automatically replayed. A fingerprint includes
case, source and every setting/version/input. `force_new=True` with a new job UUID
explicitly requests repetition. Reusing a job UUID with changed provenance refuses.

## Execution, results and freshness

State transitions are `queued → running → completed|failed|cancelled|timed_out`.
Queued cancellation/staleness never starts a child. A previously running job found
after manager restart becomes `interrupted` with unknown outcome; persisted PIDs
are never killed or trusted as ownership. Queued jobs survive restart. An exclusive
local flock prevents two managers from adopting one store.

Completion means the adapter exited0, a complete strict result was validated,
artifacts matched size/hash, and an accepted receipt was atomically stored.
Zero exit alone, partial JSON, forged supervisor events, incompatible versions,
misclassified synthetic data and unsupported physical claims fail. Raw partial
outputs remain for diagnosis and are never promoted after restart. Result write
and state update are separate atomic writes: a crash between them leaves an
interrupted job, not an inferred success.

Results keep three independent concepts:

| Field | Meaning |
| --- | --- |
| `execution` | Actual adapter exit and owned process cleanup; completed is not engineering approval |
| `numerical_checks` | Adapter-reported not_run/passed/failed and named checks; a failed check can accompany completed execution |
| `physical_validation` | `not_applicable_synthetic` or `not_validated`; a worker cannot declare physical validation |

`engineering_validity` remains `not_established`. Synthetic quantities require
`synthetic_` names and synthetic artifacts require `synthetic-` names plus a
visible SYNTHETIC header. The result getter adds a mandatory classification label.

Freshness is a computed view against the **last declared** geometry context for
that project and settings digest for that case. Any revision/hash/representation/
unit/frame change, or settings/version/input change, marks affected results stale.
Restoring the exact revision and settings restores current status. Unknown context
or context-write failure is stale. Immutable accepted output never gets rewritten
to follow a new source. Context writes retry even for an unchanged in-memory value
after I/O failure.

The native adapter declares context on opening/capturing a project and after
managed edits/Undo/Redo, on the GUI thread. A secondary context I/O failure does not
claim an already committed CAD edit rolled back; it fails freshness closed.
Persisted contexts are not a live filesystem watcher: consumers must recapture
the source and call `note_settings` when case controls change, before showing a
result as applicable to current work. This foundation has no solver case UI yet.

## Local transport and ownership

Only trusted versioned adapters registered by application code may execute. The
manager runs one FIFO job at a time in a scheduler thread; no CAD objects or GUI
callbacks enter a worker. Native runtime shares the existing one-heavy-job soft
admission policy with rendering/other work. GUI source capture remains serialized
on the main thread. This is not an OS resource or security sandbox.

The local command is an argument array, never a shell string:

```text
<external-python> -m aeroworkbench.workers.host --module <registered.module> --job <absolute-job-directory>
```

The manager creates a new POSIX session and holds the supervisor's stdin pipe as
a liveness lease. The supervisor checks its actual session/group ownership, starts
the adapter in the same group with stdin closed, and independently enforces the
deadline. Closing the lease (including actual abrupt controller death) terminates
then kills that live owned group. The supervisor stays alive until cleanup, so
its group identity is not a reused persisted PID. Descendants that deliberately
daemonize/create a new session are outside this trusted-adapter contract.

Adapter invocation is `python -m <module> --job <directory>`. It reads `spec.json`
and captured `inputs/`, writes only `work/`, and emits UTF-8 NDJSON on stdout:

```json
{"type":"progress","fraction":0.5,"message":"Adapter-specific progress"}
```

Fractions are monotonic0–1; `log` events have a bounded `message`. Synthetic
events additionally require `"synthetic":true`. Plain solver output belongs in a
bounded raw artifact, not the protocol stream. Supervisor events wrap adapter
events, so an adapter cannot forge a control `finished` event. Only the supervisor
reports its PID, actual adapter PID/exit code or timeout. A completed adapter's
normal supervisor exit is SIGKILL(-9), deliberately cleaning the owned group;
this is recorded separately from adapter exit0.

`work/worker-result.json` has exact schema1 fields: job_id, fingerprint, data_class,
adapter_id/version, solver_name/version, numerical_checks, physical_validation,
values, artifacts and label. Values have name/finite value/unit/data_class.
Artifacts have a visible portable basename, byte count and SHA256. Write this file
atomically after all outputs. The manager independently checks it, copies accepted
artifacts, writes `result.json`, then marks completed. Cancellation requested
before this publication lock wins even after the child has already exited.

Limits:64jobs/store,128MiB/store (refuse new work; no scientific result deletion),
256project/case contexts each,32inputs≤16MiB each,64KiB settings,8MiB work output
and64entries,32artifacts,256scalar values,128numerical checks,64KiB lifetime log,
16KiB protocol line,64retained progress events,0.1–3600s deadline. Store/workspace
bounds are polled, not hard disk quotas. Initial estimate256MiB with shared
1536MiB soft host-plus-estimate admission is not a measured child-memory cap.
Minimal child environment has system PATH, source PYTHONPATH, bytecode/user-site
disabled, C locale and optional TMPDIR; no inherited credentials/HOME.

The JSON spec, input hashes, progress and result receipt are transport independent.
A future remote implementation must upload inputs only with authorization,
validate the same schema/hash/classification, and replace the local lease with
authenticated ownership/cancellation and lost-connection semantics. No remote
endpoint, upload, Windows transport or remote cancellation is implemented here.

Prompt28 subsequently adds [job/result bundles and a runner/transport fixture](remote-worker-bundles.md).
The worker1 physics contract stays unchanged. Bundle integrity, resumed transfers
and local cancellation acknowledgements are exercised; no authenticated network
endpoint, real remote operation or paid execution is claimed.

## Evidence and reproduction

`tests/test_jobs.py` uses real external synthetic workers for FIFO, duplicate
submissions, crash/partial/missing output, bounded protocol, numerical failure,
cancel/timeout/descendant cleanup, unaffected unrelated process, immutable inputs,
staleness, restart and actual abrupt controller death. Context-storage failure
and the publication scheduling boundary are explicitly injected. They are not
solver validation or physical evidence.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_core.py --pattern test_jobs.py --evidence tmp/jobs-core.json
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_jobs.py --host /path/to/freecad --worker-python /path/to/external/python --work-dir tmp/fresh-jobs-check --evidence tmp/jobs-native.json
```

The actual GUI API macro edits a native wing while a synthetic worker runs,
observes Qt timer heartbeats, verifies stale result then actual native Undo,
changes settings and quits with another running job. This is automated native
integration, not manual controls. See prompt23 evidence JSON and progress record.

Verified on developer Python3.13.0 and host Python3.13.18/macOS arm64. Primary
Python3.13 documentation checked2026-11-15:
[Popen/session/wait](https://docs.python.org/3.13/library/subprocess.html),
[selectors/pipes on Unix](https://docs.python.org/3.13/library/selectors.html),
[flock](https://docs.python.org/3.13/library/fcntl.html),
[killpg](https://docs.python.org/3.13/library/os.html#os.killpg).
No new FreeCAD API or external dependency is required by this foundation.
