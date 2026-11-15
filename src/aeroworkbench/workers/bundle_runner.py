"""Explicit local fixture of the remote runner protocol. No network or billing."""

import argparse
import fcntl
import hashlib
import platform
import sys
import time
from pathlib import Path

from aeroworkbench import __version__
from aeroworkbench.adapters.job_bundles import (
    create_result_bundle,
    verify_bundle,
)
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.domain.jobs import TERMINAL, JobSpec, sha256
from aeroworkbench.domain.remote_jobs import WorkerPolicy
from aeroworkbench.domain.validation import new_id, stable_id

from .contracts import SYNTHETIC
from .manager import JobManager
from .resources import Admission, RuntimePolicy


def query_status(spool, job_id, bundle_sha256):
    stable_id(job_id)
    sha256(bundle_sha256)
    path = Path(spool) / "status" / (job_id + ".json")
    if not path.exists():
        return {
            "state": "unknown",
            "worker_confirmed_stopped": False,
            "remote_verified": False,
        }
    value = read_json(path)
    if value["job_id"] != job_id or value["bundle_sha256"] != bundle_sha256:
        raise ValueError("Worker status belongs to another submission")
    return value


def request_cancel(spool, spec, bundle_sha256):
    """Local-fixture transport sends a request; it never asserts process death."""
    sha256(bundle_sha256)
    root = Path(spool)
    if root.is_symlink() or (root / "control").is_symlink():
        raise ValueError("Linked control path refused")
    folder = root / "control"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / (spec.id + ".cancel.json")
    value = {
        "protocol": 1,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "bundle_sha256": bundle_sha256,
        "cancel_requested": True,
    }
    if path.exists():
        if read_json(path) != value:
            raise ValueError("Cancel request belongs to another submission")
    else:
        write_json(path, value)
    return {
        "state": "cancel_requested",
        "worker_confirmed_stopped": False,
        "remote_verified": False,
    }


def run_fixture(
    bundle,
    bundle_sha256,
    spool,
    result_directory,
    *,
    worker_python=None,
    adapters=(SYNTHETIC,),
    policy=None,
):
    """Run one verified bundle with the existing worker1 contract and POSIX lease."""
    manifest = verify_bundle(bundle, bundle_sha256, kind="job")
    spec = JobSpec.from_dict(manifest["spec"])
    policy = policy or WorkerPolicy()
    policy.check(spec)
    if policy.max_memory_bytes > 512 * 1024 * 1024 or policy.max_cpus != 1:
        raise ValueError("Local fixture is limited to512MiB estimate/one CPU")
    result_directory = Path(result_directory)
    if result_directory.exists():
        digest = file_digest(result_directory / "bundle.json", 2_000_000)[1]
        previous = verify_bundle(result_directory, digest, kind="result")
        if (
            previous["spec"] != spec.to_dict()
            or previous["metadata"]["job_bundle_sha256"] != bundle_sha256
        ):
            raise ValueError("Existing result belongs to another immutable job")
        return {
            "directory": str(result_directory),
            "sha256": digest,
            "reused": True,
            "remote_operation": "UNVERIFIED",
        }
    spool = Path(spool).absolute()
    if spool.is_symlink():
        raise ValueError("Linked worker spool refused")
    spool.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("status", "control"):
        if (spool / name).is_symlink():
            raise ValueError("Linked worker state path refused")
        (spool / name).mkdir(mode=0o700, exist_ok=True)
    identity = spool / "worker.json"
    if not identity.exists():
        write_json(identity, {"protocol": 1, "worker_id": new_id()})
    worker_id = stable_id(read_json(identity)["worker_id"])
    environment = {
        "package_version": __version__,
        "python": platform.python_version(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "runner_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "worker_id": worker_id,
        "resource_policy": policy.to_dict(),
    }
    admission = Admission(RuntimePolicy(process_budget_bytes=policy.max_memory_bytes))
    if (spool / "owner.lock").is_symlink():
        raise ValueError("Linked worker lock refused")
    owner = (spool / "owner.lock").open("a+b")
    try:
        fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        owner.close()
        raise ValueError("Another fixture worker owns this spool") from None
    manager = None
    received = False
    try:
        manager = JobManager(
            spool / "executions" / spec.id / "jobs",
            worker_python=worker_python or sys.executable,
            adapters=adapters,
            admission=admission,
            autostart=False,
        )
        identifier, _ = manager.submit(
            spec, {i.name: Path(bundle) / "inputs" / i.name for i in spec.inputs}
        )
        if identifier != spec.id:
            raise ValueError("Submission was aliased to another job id")
        request = spool / "control" / (spec.id + ".cancel.json")
        status_path = spool / "status" / (spec.id + ".json")
        started = False
        last = None
        while True:
            if request.exists():
                expected = {
                    "protocol": 1,
                    "job_id": spec.id,
                    "fingerprint": spec.fingerprint,
                    "bundle_sha256": bundle_sha256,
                    "cancel_requested": True,
                }
                if read_json(request) != expected:
                    raise ValueError("Cancellation identity mismatch")
                received = True
                manager.cancel(spec.id)
            record = manager.store.get(spec.id)
            value = {
                "protocol": 1,
                "job_id": spec.id,
                "fingerprint": spec.fingerprint,
                "bundle_sha256": bundle_sha256,
                "state": record["state"],
                "progress": record["progress"],
                "reason": record["reason"],
                "cancel_requested": received,
                "worker_confirmed_stopped": received and record["state"] == "cancelled",
                "placement": "bundle_local_fixture",
                "remote_verified": False,
            }
            if value != last:
                write_json(status_path, value)
                last = value
            if record["state"] in TERMINAL:
                break
            if not started:
                manager.start()
                started = True
            if manager.fatal_error:
                raise RuntimeError(manager.fatal_error)
            time.sleep(0.05)
        metadata = {
            "job_bundle_sha256": bundle_sha256,
            "environment": environment,
            "placement": {"mode": "bundle_local_fixture", "remote_verified": False},
            "cancellation": {
                "request_received": received,
                "worker_confirmed_stopped": received and record["state"] == "cancelled",
            },
        }
        result = create_result_bundle(
            manager.store.root / spec.id, result_directory, metadata
        )
        value["result_bundle_sha256"] = result["sha256"]
        value["result_available"] = True
        write_json(status_path, value)
        return result
    finally:
        try:
            if manager is not None:
                manager.close()
        finally:
            fcntl.flock(owner.fileno(), fcntl.LOCK_UN)
            owner.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("run", "status", "cancel"))
    parser.add_argument("--spool", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--bundle-sha256", required=True)
    parser.add_argument("--result", type=Path)
    parser.add_argument("--local-fixture", action="store_true")
    parser.add_argument("--xfoil", type=Path)
    args = parser.parse_args()
    if not args.local_fixture:
        raise SystemExit(
            "No remote transport configured; require explicit --local-fixture"
        )
    manifest = verify_bundle(args.bundle, args.bundle_sha256, kind="job")
    spec = JobSpec.from_dict(manifest["spec"])
    if args.operation == "status":
        value = query_status(args.spool, spec.id, args.bundle_sha256)
    elif args.operation == "cancel":
        value = request_cancel(args.spool, spec, args.bundle_sha256)
    else:
        if args.result is None:
            raise SystemExit("Run requires a new result directory")
        adapters = [SYNTHETIC]
        if args.xfoil:
            from aeroworkbench.adapters.xfoil import inspect_binary

            probe = args.spool / "probes" / new_id()
            if len(list((args.spool / "probes").glob("*"))) >= 64:
                raise SystemExit("Preserve/archive old worker probes explicitly")
            probe.parent.mkdir(parents=True, exist_ok=True)
            adapters.append(inspect_binary(args.xfoil, probe).adapter)
        value = run_fixture(
            args.bundle,
            args.bundle_sha256,
            args.spool,
            args.result,
            adapters=tuple(adapters),
        )
    import json

    print(json.dumps(value, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
