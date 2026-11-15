"""Bounded directory bundles and resumable local transport; no network client."""

import os
import shutil
import tempfile
from pathlib import Path

from aeroworkbench.domain.jobs import JobSpec, JobState, canonical, sha256
from aeroworkbench.domain.manifest import portable_path
from aeroworkbench.domain.validation import integer, stable_id, text

from .analysis_results import read_json
from .job_store import KIND, file_digest, write_json

MAX_BUNDLE_BYTES = 32 * 1024 * 1024
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_FILES = 96


def _copy_exact(source, destination, size):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, destination.open("xb") as dst:
        remaining = size
        while remaining:
            chunk = src.read(min(65536, remaining))
            if not chunk:
                raise ValueError("Bundle source truncated while copying")
            dst.write(chunk)
            remaining -= len(chunk)
        if src.read(1):
            raise ValueError("Bundle source grew while copying")
    destination.chmod(0o600)


def _path(root, name):
    portable_path(name)
    parts = Path(name).parts
    if not (
        name in ("spec.json", "record.json", "result.json")
        or (
            len(parts) == 2
            and parts[0] in ("inputs", "artifacts")
            and not parts[1].startswith(".")
        )
    ):
        raise ValueError("Unsupported bundle-relative file")
    current = Path(root)
    if current.is_symlink():
        raise ValueError("Linked bundle root refused")
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Linked bundle path refused")
    return current


def _inventory(root, names):
    files = []
    total = 0
    for name in sorted(names):
        path = _path(root, name)
        if not path.is_file():
            raise ValueError("Missing bundle file: " + name)
        size, digest = file_digest(path, MAX_FILE_BYTES)
        total += size
        files.append({"path": name, "bytes": size, "sha256": digest})
    if len(files) > MAX_FILES or total > MAX_BUNDLE_BYTES:
        raise ValueError("Bundle exceeds file/32MiB bounds")
    return files


def verify_bundle(root, expected_sha256, *, kind=None):
    """A hash binds expected bytes, not an authenticated remote identity."""
    root = Path(root).absolute()
    sha256(expected_sha256)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected regular bundle directory")
    manifest_path = root / "bundle.json"
    manifest = read_json(manifest_path)
    with manifest_path.open("rb") as stream:
        manifest_raw = stream.read(2_000_001)
    if manifest_raw != (canonical(manifest) + "\n").encode():
        raise ValueError("Bundle requires canonical JSON encoding")
    if file_digest(manifest_path, 2_000_000)[1] != expected_sha256:
        raise ValueError("Bundle manifest SHA256 mismatch")
    if read_json(root / "ready.json") != {"bundle_sha256": expected_sha256}:
        raise ValueError("Transfer is not committed/ready")
    if (
        set(manifest)
        != {"schema_version", "kind", "spec", "fingerprint", "files", "metadata"}
        or manifest["schema_version"] != 1
    ):
        raise ValueError("Unsupported bundle manifest")
    if manifest["kind"] not in ("job", "result") or (kind and kind != manifest["kind"]):
        raise ValueError("Unexpected bundle kind")
    spec = JobSpec.from_dict(manifest["spec"])
    if manifest["fingerprint"] != spec.fingerprint:
        raise ValueError("Bundle spec/fingerprint mismatch")
    if not isinstance(manifest["files"], list) or len(manifest["files"]) > MAX_FILES:
        raise ValueError("Bundle file inventory exceeds bounds")
    names = []
    for item in manifest["files"]:
        if set(item) != {"path", "bytes", "sha256"}:
            raise ValueError("Invalid bundle inventory row")
        _path(root, item["path"])
        integer(item["bytes"], "bundle file bytes", 0, MAX_FILE_BYTES)
        sha256(item["sha256"])
        names.append(item["path"])
    if len(names) != len(set(names)) or _inventory(root, names) != sorted(
        manifest["files"], key=lambda x: x["path"]
    ):
        raise ValueError("Bundle file hash/size mismatch")
    if read_json(root / "spec.json") != spec.to_dict():
        raise ValueError("Bundle spec file differs from manifest")
    by_name = {f["path"]: f for f in manifest["files"]}
    required = {"spec.json"}
    for item in spec.inputs:
        name = "inputs/" + item.name
        required.add(name)
        if by_name.get(name) != {
            "path": name,
            "bytes": item.bytes,
            "sha256": item.sha256,
        }:
            raise ValueError("Bundle inputs differ from worker contract")
    if manifest["kind"] == "job":
        if set(by_name) != required:
            raise ValueError("Job bundle contains unexpected files")
        metadata = manifest["metadata"]
        if (
            set(metadata) != {"source_job_id", "environment_request", "authorization"}
            or metadata["authorization"] != "export_only_no_remote_launch_authorization"
        ):
            raise ValueError("Job bundle is not an export-only request")
        if metadata["source_job_id"] is not None:
            stable_id(metadata["source_job_id"], "source job id")
        expected = {
            key: getattr(spec, key)
            for key in (
                "adapter_id",
                "adapter_version",
                "solver_name",
                "solver_version",
                "data_class",
            )
        }
        if metadata["environment_request"] != expected:
            raise ValueError("Worker environment/version request differs")
    else:
        record = read_json(root / "record.json")
        if (
            record["kind"] != KIND
            or record["schema_version"] != 1
            or record["spec"] != spec.to_dict()
            or record["fingerprint"] != spec.fingerprint
        ):
            raise ValueError("Returned job identity/revision changed")
        JobState(record["state"])
        if record["state"] in ("queued", "running"):
            raise ValueError("Worker result is not terminal; query status instead")
        required.add("record.json")
        if record["state"] == "completed":
            from aeroworkbench.workers.contracts import validate_accepted

            receipt = read_json(root / "result.json")
            if (
                file_digest(root / "result.json", 2_000_000)[1]
                != record["result_sha256"]
            ):
                raise ValueError("Returned receipt hash mismatch")
            validate_accepted(spec, record, receipt)
            required.add("result.json")
            for item in receipt["artifacts"]:
                name = "artifacts/" + item["name"]
                required.add(name)
                if by_name.get(name) != {
                    "path": name,
                    "bytes": item["bytes"],
                    "sha256": item["sha256"],
                }:
                    raise ValueError(
                        "Returned artifact differs from accepted inventory"
                    )
        if set(by_name) != required:
            raise ValueError("Unaccepted result files refused")
        meta = manifest["metadata"]
        if set(meta) != {
            "job_bundle_sha256",
            "environment",
            "placement",
            "cancellation",
        }:
            raise ValueError("Missing worker metadata")
        sha256(meta["job_bundle_sha256"])
        env = meta["environment"]
        if set(env) != {
            "package_version",
            "python",
            "system",
            "architecture",
            "runner_source_sha256",
            "worker_id",
            "resource_policy",
        }:
            raise ValueError("Unexpected worker environment metadata")
        for key in ("package_version", "python", "system", "architecture"):
            text(env[key], "worker environment identity")
        stable_id(env["worker_id"], "worker identity")
        sha256(env["runner_source_sha256"])
        from aeroworkbench.domain.remote_jobs import WorkerPolicy

        policy = WorkerPolicy(**env["resource_policy"])
        policy.check(spec)
        if meta["placement"] != {
            "mode": "bundle_local_fixture",
            "remote_verified": False,
        }:
            raise ValueError("Authenticated remote operation is not implemented")
        cancellation = meta["cancellation"]
        if set(cancellation) != {"request_received", "worker_confirmed_stopped"} or any(
            type(v) is not bool for v in cancellation.values()
        ):
            raise ValueError("Explicit cancellation acknowledgements required")
        if cancellation["worker_confirmed_stopped"] and record["state"] != "cancelled":
            raise ValueError("Cancellation cannot imply an unconfirmed remote stop")
    allowed = set(names) | {"bundle.json", "ready.json", ".transfer.json"}
    pending, count = [root], 0
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                count += 1
                if count > 256 or entry.is_symlink():
                    raise ValueError("Bundle tree exceeds bounds or contains links")
                relative = Path(entry.path).relative_to(root).as_posix()
                if entry.is_dir(follow_symlinks=False):
                    if relative not in ("inputs", "artifacts", ".parts"):
                        raise ValueError("Unmanifested bundle directory refused")
                    pending.append(Path(entry.path))
                elif (
                    not entry.is_file(follow_symlinks=False) or relative not in allowed
                ):
                    raise ValueError("Unmanifested bundle file refused")
    return manifest


def _publish(stage, destination, kind, spec, names, metadata):
    manifest = {
        "schema_version": 1,
        "kind": kind,
        "spec": spec.to_dict(),
        "fingerprint": spec.fingerprint,
        "files": _inventory(stage, names),
        "metadata": metadata,
    }
    write_json(stage / "bundle.json", manifest)
    digest = file_digest(stage / "bundle.json", 2_000_000)[1]
    write_json(stage / "ready.json", {"bundle_sha256": digest})
    verify_bundle(stage, digest, kind=kind)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Preserve existing bundle destination")
    os.rename(stage, destination)
    return {
        "directory": str(destination),
        "sha256": digest,
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "remote_operation": "UNVERIFIED",
    }


def _stage(destination):
    destination = Path(destination).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new bundle directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".awb-bundle-", dir=destination.parent))
    return destination, stage


def create_job_bundle(spec, sources, destination, *, source_job_id=None):
    if not isinstance(spec, JobSpec) or set(sources) != {i.name for i in spec.inputs}:
        raise ValueError("Exact typed worker inputs required")
    destination, stage = _stage(destination)
    try:
        (stage / "inputs").mkdir()
        names = ["spec.json"]
        write_json(stage / "spec.json", spec.to_dict())
        if sum(i.bytes for i in spec.inputs) > MAX_BUNDLE_BYTES - 2_000_000:
            raise ValueError("Job input bundle exceeds bounded capacity")
        for item in spec.inputs:
            source = Path(sources[item.name])
            if source.is_symlink() or file_digest(source, item.bytes) != (
                item.bytes,
                item.sha256,
            ):
                raise ValueError("Source input changed before bundle capture")
            _copy_exact(source, stage / "inputs" / item.name, item.bytes)
            names.append("inputs/" + item.name)
        metadata = {
            "source_job_id": source_job_id,
            "environment_request": {
                key: getattr(spec, key)
                for key in (
                    "adapter_id",
                    "adapter_version",
                    "solver_name",
                    "solver_version",
                    "data_class",
                )
            },
            "authorization": "export_only_no_remote_launch_authorization",
        }
        return _publish(stage, destination, "job", spec, names, metadata)
    except BaseException:
        shutil.rmtree(stage)
        raise


def create_result_bundle(job_directory, destination, metadata):
    source = Path(job_directory)
    spec = JobSpec.from_dict(read_json(source / "spec.json"))
    record = read_json(source / "record.json")
    names = ["spec.json", "record.json"] + ["inputs/" + i.name for i in spec.inputs]
    if record["state"] == "completed":
        receipt = read_json(source / "result.json")
        names += ["result.json"] + [
            "artifacts/" + a["name"] for a in receipt["artifacts"]
        ]
    # Check sizes before copying, then verify the immutable copied bytes.
    inventory = _inventory(source, names)
    destination, stage = _stage(destination)
    try:
        for item in inventory:
            name = item["path"]
            target = _path(stage, name)
            _copy_exact(_path(source, name), target, item["bytes"])
        return _publish(stage, destination, "result", spec, names, metadata)
    except BaseException:
        shutil.rmtree(stage)
        raise


def accept_result_bundle(result, result_sha256, request, request_sha256, destination):
    """Accept only the exact requested identity/revision and all verified raw bytes."""
    original = verify_bundle(request, request_sha256, kind="job")
    returned = verify_bundle(result, result_sha256, kind="result")
    if (
        returned["spec"] != original["spec"]
        or returned["metadata"]["job_bundle_sha256"] != request_sha256
    ):
        raise ValueError("Result belongs to another job, geometry revision or settings")
    spec = JobSpec.from_dict(original["spec"])
    destination, stage = _stage(destination)
    try:
        for item in returned["files"]:
            target = _path(stage, item["path"])
            _copy_exact(_path(Path(result), item["path"]), target, item["bytes"])
            if file_digest(target, item["bytes"]) != (item["bytes"], item["sha256"]):
                raise ValueError("Downloaded result changed while accepting")
        write_json(stage / "bundle-receipt.json", returned)
        write_json(
            stage / "execution-site.json",
            {
                "schema_version": 1,
                "job_id": spec.id,
                "fingerprint": spec.fingerprint,
                "result_bundle_sha256": result_sha256,
                "request_bundle_sha256": request_sha256,
                **returned["metadata"]["placement"],
                "environment": returned["metadata"]["environment"],
                "cancellation": returned["metadata"]["cancellation"],
            },
        )
        execution_site(stage, spec)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Preserve existing imported results")
        os.rename(stage, destination)
        return {
            "directory": str(destination),
            "job_id": spec.id,
            "state": read_json(destination / "record.json")["state"],
            "mode": "bundle_local_fixture",
            "remote_verified": False,
        }
    except BaseException:
        shutil.rmtree(stage)
        raise


def execution_site(directory, spec):
    """Never upgrade a file's claimed origin to an authenticated remote pass."""
    root = Path(directory)
    if not (root / "execution-site.json").exists():
        return {
            "mode": "local_receipt",
            "remote_verified": False,
            "label": "LOCAL / saved receipt (origin unverified)",
        }
    site = read_json(root / "execution-site.json")
    if set(site) != {
        "schema_version",
        "job_id",
        "fingerprint",
        "result_bundle_sha256",
        "request_bundle_sha256",
        "mode",
        "remote_verified",
        "environment",
        "cancellation",
    }:
        raise ValueError("Invalid execution-site metadata")
    if (
        site["schema_version"] != 1
        or site["job_id"] != spec.id
        or site["fingerprint"] != spec.fingerprint
        or site["mode"] != "bundle_local_fixture"
        or site["remote_verified"] is not False
    ):
        raise ValueError(
            "Unverified execution origin cannot claim real remote validation"
        )
    sha256(site["request_bundle_sha256"])
    sha256(site["result_bundle_sha256"])
    receipt = read_json(root / "bundle-receipt.json")
    if (
        file_digest(root / "bundle-receipt.json", 2_000_000)[1]
        != site["result_bundle_sha256"]
    ):
        raise ValueError("Execution-site receipt hash mismatch")
    if (
        receipt["spec"] != spec.to_dict()
        or receipt["kind"] != "result"
        or receipt["metadata"]["environment"] != site["environment"]
        or receipt["metadata"]["cancellation"] != site["cancellation"]
        or receipt["metadata"]["job_bundle_sha256"] != site["request_bundle_sha256"]
        or receipt["metadata"]["placement"]
        != {"mode": site["mode"], "remote_verified": False}
    ):
        raise ValueError("Execution-site metadata differs from verified bundle receipt")
    return {
        **site,
        "label": "REMOTE BUNDLE / LOCAL FIXTURE - real remote host UNVERIFIED",
    }


def transfer_status(destination, expected_sha256):
    """Idempotent and read-only; no PID lookup, worker start, or stop inference."""
    root = Path(destination)
    if not root.exists():
        return {"transfer": "not_started", "worker_state": "unknown"}
    if (root / "ready.json").exists():
        manifest = verify_bundle(root, expected_sha256)
        return {
            "transfer": "complete",
            "job_id": manifest["spec"]["id"],
            "worker_state": "unknown",
        }
    marker = read_json(root / ".transfer.json")
    if marker["bundle_sha256"] != expected_sha256:
        raise ValueError("Interrupted transfer belongs to another bundle")
    return {
        "transfer": "incomplete",
        "job_id": marker["job_id"],
        "worker_state": "unknown",
    }


def copy_bundle(source, destination, expected_sha256, *, byte_budget=None):
    """Resumable local fixture for the transfer contract; performs no network IO."""
    source, destination = Path(source), Path(destination).absolute()
    manifest = verify_bundle(source, expected_sha256)
    marker = {
        "schema_version": 1,
        "job_id": manifest["spec"]["id"],
        "bundle_sha256": expected_sha256,
    }
    if destination.is_symlink():
        raise ValueError("Linked transfer destination refused")
    if not destination.exists():
        destination.mkdir(parents=True, mode=0o700)
        write_json(destination / ".transfer.json", marker)
    if read_json(destination / ".transfer.json") != marker:
        raise ValueError("Do not adopt an unowned/different transfer directory")
    if (destination / "ready.json").exists():
        return transfer_status(destination, expected_sha256)
    if byte_budget is not None and (type(byte_budget) is not int or byte_budget < 1):
        raise ValueError("Transfer byte budget must be positive")
    parts = destination / ".parts"
    if parts.is_symlink():
        raise ValueError("Linked partial directory refused")
    parts.mkdir(exist_ok=True)
    for index, item in enumerate(manifest["files"]):
        src, dst = _path(source, item["path"]), _path(destination, item["path"])
        if dst.exists():
            if file_digest(dst, item["bytes"]) != (item["bytes"], item["sha256"]):
                raise ValueError("Previously transferred file changed")
            continue
        partial = parts / str(index)
        if partial.is_symlink():
            raise ValueError("Linked partial file refused")
        offset = partial.stat().st_size if partial.exists() else 0
        if offset > item["bytes"]:
            raise ValueError("Partial file exceeds expected size")
        if offset:
            with src.open("rb") as original, partial.open("rb") as previous:
                while chunk := previous.read(65536):
                    if chunk != original.read(len(chunk)):
                        raise ValueError("Interrupted transfer prefix changed")
        with src.open("rb") as original, partial.open("ab") as output:
            original.seek(offset)
            while offset < item["bytes"]:
                if byte_budget == 0:
                    output.flush()
                    os.fsync(output.fileno())
                    return transfer_status(destination, expected_sha256)
                chunk = original.read(
                    min(
                        65536,
                        item["bytes"] - offset,
                        byte_budget if byte_budget is not None else 65536,
                    )
                )
                if not chunk:
                    raise ValueError("Source truncated during transfer")
                output.write(chunk)
                offset += len(chunk)
                if byte_budget is not None:
                    byte_budget -= len(chunk)
            output.flush()
            os.fsync(output.fileno())
        if file_digest(partial, item["bytes"]) != (item["bytes"], item["sha256"]):
            raise ValueError("Transferred artifact integrity mismatch")
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(partial, dst)
    write_json(destination / "bundle.json", manifest)
    write_json(destination / "ready.json", {"bundle_sha256": expected_sha256})
    return transfer_status(destination, expected_sha256)
