# Worker bundles and remote execution boundary

Prompt28 implements exportable worker1 bundles, a bounded resumable local
transport fixture, a documented isolated runner, exact request-bound result
acceptance and UI origin labels. **Real remote execution is UNVERIFIED.** No
remote host is configured, no network execution/transfer client exists, no design
was uploaded and no compute was purchased. Paid execution is disabled.

## Contract

A bundle is a private directory with canonical JSON `bundle.json`, `ready.json`
and manifest-listed files. `ready.json` commits the exact manifest SHA256. The
caller must retain that SHA separately; accepting whatever digest arrives with
an untrusted download is not authentication.

The manifest carries protocol1, job/result kind, full immutable JobSpec, its
fingerprint, strict file inventory and metadata. Existing worker1 job/case UUIDs,
input/output geometry revision/hash, units/frame, operating/reference quantities,
solver/adapter versions and data class remain unchanged during transport.
Geometry is never silently converted or recaptured by a worker.

Job files are `spec.json` and exactly the captured `inputs/*`. Metadata includes
the original source job UUID, requested solver/adapter versions/classification and
`export_only_no_remote_launch_authorization`. The results browser creates new
job/case UUIDs when exporting an already completed study, preserving source-job
provenance and identical geometry/inputs/settings. Export is a local artifact,
not permission to upload or execute elsewhere.

Terminal result bundles include exact spec/record/input bytes and, only after
completed accepted execution, the result receipt and every accepted artifact.
The result binds the original request-manifest SHA and full matching spec. The
existing worker contract and accepted envelope are revalidated: physical status
cannot become validated, synthetic output cannot become analysis, and missing or
extra/unaccepted files refuse.

Environment metadata records actual package/Python/system/architecture, runner
source SHA, an anonymous spool UUID and the resource policy. No hostname, account
credentials, environment-variable dump or private key is copied. Current placement
is explicitly `bundle_local_fixture`, `remote_verified:false`. A claimed real
remote verification is refused by this version, not trusted as a JSON flag.

## Integrity, transfers and status

Each bundle is limited to32MiB total/96files,16MiB per file and2MB per JSON.
Only known two-level input/artifact paths and the three metadata files are allowed.
Linked paths, traversal, unsupported tree entries and excess entries refuse.
Canonical manifest bytes, strict quantities, input/receipt/artifact sizes and all
SHA256s are verified before execution or acceptance. This initial bound is for
the current small contract, not a claim to support arbitrary CFD datasets.

`copy_bundle` is a local filesystem fixture of upload/download semantics. It never
opens a socket. An owned `.transfer.json` binds the target to the expected job and
manifest SHA; indexed `.parts` files cannot collide with design filenames. A
resumed prefix is byte-compared against its verified source before appending.
Completed files are hashed before promotion; the ready marker is committed last.
Changed prefixes/files/manifests refuse, preserving partial data for inspection.
An interrupted transfer says worker state unknown and cannot start a solver.

`transfer_status` and worker `status` queries are idempotent/read-only. They do not
launch, retry, recover or kill anything. Worker status binds the expected job and
request SHA and, after completion, publishes the result-bundle SHA for a resumed
download. Loss of connection leaves status unknown rather than implying stop.

The receiver accepts downloaded results only against the original request/spec,
then copies bounded verified bytes into a new study folder with execution-site
metadata and the outer bundle receipt. An existing import folder is preserved.
The ordinary results browser refuses a raw outer bundle: import verification
must bind it to its request before viewing. Site metadata and its original receipt
are retained by comparison JSON/PDF/raw export.

## Runner and cancellation

The runner has no FreeCAD/Qt dependency. It uses the same JobManager, trusted
adapter registry, child process group, supervisor lease, deadlines, strict
results and one-worker admission as local jobs. A spool-wide exclusive lock
allows one active fixture runner; per-job stores avoid starting other retained
queued jobs. Existing completed outcomes reuse without rerunning. Recovered
running records become interrupted and are not replayed or declared stopped.
No saved PID is trusted for killing after restart.

Cancellation creates an idempotent request bound to job ID/fingerprint/request
SHA. The immediate response is **cancel_requested; worker_confirmed_stopped:false**.
Only the live worker, after the local owned process group cleanup or a verified
pre-start cancellation, publishes a cancelled terminal record/stop confirmation.
If completion wins the race, its completed state is retained and no cancelled
claim is made. Interrupted/unknown states retain false stop confirmation.

The provided CLI permits only explicit `--local-fixture`. Its default adapter is
clearly labelled SYNTHETIC lifecycle data. `--xfoil` adds only a locally verified
source/build/binary-matching XFOIL adapter. Other trusted adapters can be configured
through the runner API, but their bundle execution is not claimed tested here.
Untrusted manifests cannot name an arbitrary Python module or shell command.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python \
  -m aeroworkbench.workers.bundle_runner run --local-fixture \
  --bundle /absolute/received-job --bundle-sha256 REQUEST_MANIFEST_SHA \
  --spool /absolute/private-worker-spool --result /absolute/new-result-bundle \
  --xfoil /absolute/verified-xfoil-prefix/bin/xfoil
```

Use the same bundle/SHA/spool arguments with operation `status` or `cancel`;
neither needs the result or XFOIL argument. `status` has no side effects. Keep
worker spool/control paths outside a design project on an eventual worker host.
No account or endpoint is discovered from ambient credentials.

`WorkerPolicy` separates maximum CPU count, memory estimate and wall time from
paid/currency/cost settings. The current local fixture is limited to one CPU,
512MiB estimated job memory and120s default wall policy; existing adapters enforce
their job deadline. These estimates/admission checks are not an OS memory cap.
No paid route is implemented: missing user-set resource/cost policy refuses, and
even a populated policy does not authorize an unavailable paid transport.

## Authenticated transport plan - not implemented or verified

For a user-configured host, use explicit OpenSSH host aliases and pinned host-key
verification with public-key/agent authentication outside projects. Require
`StrictHostKeyChecking yes`, a verified known-hosts entry and a noninteractive
failure on missing authentication. Do not forward the agent or copy private keys
to the worker. Secrets stay in the user's SSH agent/OS credential facilities.

Use SFTP over that authenticated SSH connection to a restricted private spool;
transfer partial objects, verify the independently retained manifest digest and
all files, then publish ready. SFTP's resume option alone does not prove a prefix
matches; preserve this protocol's explicit prefix/full hash verification. Bind
status/cancellation/results to the same authenticated host identity and job IDs.
Accept results only after checking the original request manifest/spec and complete
inventory. Hashes detect corruption; they do not identify an unauthenticated host.

Before any paid execution, require a user-selected provider/host, explicit upload
instruction, user-set CPU/memory/wall/budget/currency and provider-enforced resource
and cost controls. This task adds none of those external actions. A future real
host integration must demonstrate interrupted upload/download, repeat queries,
actual cancellation confirmation and a compatible engine profile before upgrading
remote status from UNVERIFIED. Native binary hashes/absolute engine paths require
an explicitly captured compatible worker profile; Mac inputs are not silently
rewritten for a different Linux binary.

Primary sources: [OpenSSH host-key policy](https://man.openbsd.org/ssh_config#StrictHostKeyChecking)
and [SFTP transport/resume](https://man.openbsd.org/sftp.1). The authenticated
network plan is separate from this task's exercised local filesystem fixture.

## Actual checks and UI

An actual new XFOIL0012 job runs through the documented CLI on this Mac. A257byte
interrupted job transfer resumes; a103byte interrupted result transfer resumes.
The accepted study retains exact request geometry/revision and all21 native polar
coefficients match the original study. Repeated CLI status queries do not modify
the status file. A deliberately modified artifact is rejected before import.
There were zero network transport invocations, not a real remote-host test.

Portable tests exercise real external SYNTHETIC lifecycle workers, including an
owned child cancelled and confirmed stopped, pre-start cancellation, idempotent
queries/reuse, modified partial prefixes/artifacts, wrong job, forged origin,
resource/cost rejection and an explicitly injected interrupted record with no
replay/stop claim. These are not physics or authenticated remote tests.

The results browser labels local saved receipts separately from **REMOTE BUNDLE /
LOCAL FIXTURE; real remote host UNVERIFIED**, and keeps the unconfigured/paid-disabled
banner visible. Editing a study disables both export buttons until Read. Export
worker bundle uses the new-folder field and never uploads. Terra's native controls
pass is recorded separately from scripted native/offscreen widget checks. The UI
export manifest was independently checked for new UUIDs, original geometry/input
hashes and export-only authorization. No CAD document was opened or modified.

Reproduce the actual contract check with fresh output directories:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_worker_bundles.py \
  --work-dir tmp/bundles-repeat --examples tmp/bundles-repeat-examples \
  --evidence tmp/bundles-repeat.json
```

See prompt28 evidence and [retained actual bundles](../examples/worker-bundles/README.md).
