"""Single-worker persistent queue with owned-process leases and stale results."""

import os
import selectors
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from aeroworkbench.adapters.job_store import (
    JobStore,
    file_digest,
    read_json,
    write_json,
)
from aeroworkbench.domain.jobs import TERMINAL, JobSpec
from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.validation import number, text

from .contracts import SYNTHETIC, validate_result
from .resources import Admission, AdmissionRejected, RuntimePolicy


class JobManager:
    def __init__(
        self,
        root,
        *,
        worker_python=None,
        adapters=(SYNTHETIC,),
        admission=None,
        current_bytes=lambda: 0,
        autostart=True,
    ):
        # Retain a venv's invocation path: resolving its executable symlink
        # silently selects the base interpreter and loses isolated packages.
        self.python = Path(os.path.abspath(worker_python or sys.executable))
        if (
            not self.python.is_file()
            or not os.access(self.python, os.X_OK)
            or "freecad" in self.python.resolve().name.lower()
        ):
            raise ValueError(
                "Configure an external Python executable, not the GUI host"
            )
        self.adapters = {adapter.id: adapter for adapter in adapters}
        if len(self.adapters) != len(adapters):
            raise ValueError("Duplicate registered adapter")
        self.store = JobStore(root)
        self.admission = admission or Admission(RuntimePolicy())
        self.current_bytes = current_bytes
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._active = None
        self._mutex = threading.Lock()
        self._thread = None
        self.fatal_error = None
        if autostart:
            self.start()

    def start(self):
        if self.store.closed:
            raise ValueError("Job manager is closed")
        if self._thread is None:
            self._thread = threading.Thread(
                target=self._loop, name="AeroAnalysisQueue", daemon=True
            )
            self._thread.start()

    def submit(self, spec, sources=None, *, force_new=False):
        if spec.adapter_id not in self.adapters:
            raise ValueError("Unknown adapter; no solver was assumed")
        self.adapters[spec.adapter_id].validate_spec(spec)
        result = self.store.submit(spec, sources or {}, force_new=force_new)
        self._wake.set()
        return result

    def note_geometry(self, stamp):
        self.store.note_geometry(stamp)
        self._wake.set()

    def note_settings(self, case_id, digest):
        self.store.note_settings(case_id, digest)
        self._wake.set()

    def cancel(self, identifier):
        with self.store.lock:
            record = self.store.get(identifier)
            if record["state"] in TERMINAL:
                return False
            if record["state"] == "queued":
                self.store.update(
                    identifier,
                    state="cancelled",
                    reason="cancelled_before_start",
                    finished_at=time.time(),
                )
            else:
                # Persist the request even after process cleanup has finished
                # and the active process slot has been released.
                self.store.update(identifier, cancel_requested=True)
            with self._mutex:
                if self._active and self._active[0] == identifier:
                    self._active[1].set()
            self._wake.set()
            return True

    def wait(self, identifier, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.fatal_error:
                raise RuntimeError(self.fatal_error)
            record = self.store.get(identifier)
            if record["state"] in TERMINAL:
                return record
            self._stop.wait(0.01)
        raise TimeoutError("Job did not reach a terminal state")

    def close(self):
        self._stop.set()
        self._wake.set()
        with self._mutex:
            if self._active:
                self._active[1].set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            if self._thread.is_alive():
                raise RuntimeError("Owned job worker has not stopped")
        self.store.close()

    def _loop(self):
        try:
            while not self._stop.is_set():
                queued = [r for r in self.store.list() if r["state"] == "queued"]
                if not queued:
                    self._wake.wait(0.1)
                    self._wake.clear()
                    continue
                record = queued[0]
                identifier = record["spec"]["id"]
                if record["freshness"]["status"] != "current":
                    self.store.update(
                        identifier,
                        state="cancelled",
                        reason="stale_before_start",
                        finished_at=time.time(),
                    )
                    continue
                spec = JobSpec.from_dict(record["spec"])
                try:
                    with self.admission.claim(
                        self.current_bytes(), spec.estimated_memory_bytes
                    ):
                        self._execute(spec)
                except AdmissionRejected as exc:
                    if record.get("reason") != exc.reason:
                        self.store.update(identifier, reason=exc.reason)
                    self._wake.wait(0.1)
                    self._wake.clear()
        except Exception as exc:
            self.fatal_error = (
                f"Job queue stopped: {type(exc).__name__}: {str(exc)[:400]}"
            )

    def _event(self, spec, message):
        record = self.store.get(spec.id)
        events = record["events"][-63:]
        if spec.data_class == "synthetic" and message.get("synthetic") is not True:
            raise ValueError("Synthetic worker event lost its classification")
        if message["type"] == "progress":
            if spec.data_class == "synthetic" and message.get("synthetic") is not True:
                raise ValueError("Synthetic progress lost its classification")
            fraction = number(message.get("fraction"), "progress fraction", 0, 1)
            text(message.get("message"), "progress message")
            if fraction < record["progress"]["fraction"]:
                raise ValueError("Progress moved backwards")
            progress = {"fraction": fraction, "message": message["message"]}
            events.append({"time": time.time(), **progress})
            self.store.update(spec.id, progress=progress, events=events)
        elif message["type"] == "log":
            text(message.get("message"), "worker log message")
        else:
            raise ValueError("Unknown worker progress event")

    def _workspace_bound(self, path, adapter_id=None):
        # Only trusted registration can raise the default; spec/settings do not
        # control this bound. The3D supplied mesh itself consumes almost8MiB.
        limit = (
            self.adapters[adapter_id].workspace_bytes
            if adapter_id is not None
            else 8 * 1024 * 1024
        )
        total = 0
        count = 0
        for item in path.rglob("*"):
            count += 1
            if count > 64 or item.is_symlink():
                raise ValueError("Unsupported worker output inventory")
            if item.is_file():
                total += item.stat().st_size
            if total > limit:
                raise ValueError("Worker workspace exceeds trusted adapter byte bound")

    def _execute(self, spec):
        cancel = threading.Event()
        process = None
        finished = None
        reason = None
        path = self.store._path(spec.id)
        started = time.monotonic()
        log = bytearray()
        buffer = bytearray()
        with self._mutex:
            self._active = (spec.id, cancel)
        try:
            with self.store.lock:
                current = self.store.get(spec.id)
                if current["state"] != "queued" or self._stop.is_set():
                    return
                if current["freshness"]["status"] != "current":
                    self.store.update(
                        spec.id,
                        state="cancelled",
                        reason="stale_before_start",
                        finished_at=time.time(),
                    )
                    return
                self.store.update(
                    spec.id, state="running", reason=None, started_at=time.time()
                )
            if read_json(path / "spec.json") != spec.to_dict():
                raise ValueError("Immutable worker spec changed")
            for item in spec.inputs:
                target = path / "inputs" / item.name
                if target.is_symlink() or file_digest(target, item.bytes) != (
                    item.bytes,
                    item.sha256,
                ):
                    raise ValueError("Captured job input changed")
            adapter = self.adapters[spec.adapter_id]
            adapter.validate_spec(spec)
            env = {
                "PATH": os.defpath,
                "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
                "LC_ALL": "C",
            }
            if os.environ.get("TMPDIR"):
                env["TMPDIR"] = os.environ["TMPDIR"]
            process = subprocess.Popen(
                [
                    str(self.python),
                    "-m",
                    "aeroworkbench.workers.host",
                    "--module",
                    adapter.module,
                    "--job",
                    str(path.resolve()),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env=env,
                cwd=path / "work",
            )
            self.store.update(
                spec.id,
                owner={"supervisor_pid": process.pid, "transport": "local_posix_lease"},
            )
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while finished is None:
                    if cancel.is_set() or self._stop.is_set():
                        reason = "cancelled"
                        break
                    if time.monotonic() - started > spec.timeout_s:
                        reason = "timed_out"
                        break
                    self._workspace_bound(path / "work", spec.adapter_id)
                    self.store.quota()
                    ready = selector.select(0.05)
                    if not ready and process.poll() is not None:
                        raise ValueError("Worker supervisor exited without completion")
                    for key, _ in ready:
                        chunk = os.read(key.fd, 4096)
                        if not chunk:
                            raise ValueError(
                                "Worker supervisor output closed without completion"
                            )
                        log.extend(chunk)
                        buffer.extend(chunk)
                        if len(log) > 65536:
                            raise ValueError("Worker log exceeds64KiB")
                        if len(buffer) > 16384 and b"\n" not in buffer:
                            raise ValueError("Worker event exceeds16KiB")
                        while b"\n" in buffer:
                            line, _, rest = buffer.partition(b"\n")
                            buffer = bytearray(rest)
                            if len(line) > 16384:
                                raise ValueError("Worker event exceeds16KiB")
                            message = decode_json(line.decode())
                            if not isinstance(message, dict):
                                raise ValueError("Worker event must be an object")
                            kind = message.get("type")
                            if kind == "started":
                                if (
                                    message.get("protocol") != 1
                                    or message.get("supervisor_pid") != process.pid
                                ):
                                    raise ValueError("Worker host identity mismatch")
                                self.store.update(
                                    spec.id,
                                    owner={
                                        "supervisor_pid": process.pid,
                                        "adapter_pid": message["adapter_pid"],
                                        "transport": "local_posix_lease",
                                    },
                                )
                            elif kind == "finished":
                                if (
                                    message.get("protocol") != 1
                                    or type(message.get("adapter_exit_code")) is not int
                                ):
                                    raise ValueError("Invalid process completion event")
                                finished = message["adapter_exit_code"]
                                break
                            elif kind == "host_timeout":
                                reason = "timed_out"
                                break
                            elif kind == "adapter_event":
                                if not isinstance(message.get("event"), dict):
                                    raise ValueError("Invalid adapter event")
                                self._event(spec, message["event"])
                            else:
                                raise ValueError("Invalid supervisor control event")
                        if reason:
                            break
                    if reason:
                        break
        except Exception as exc:
            reason = "failed"
            failure = f"{type(exc).__name__}: {str(exc)[:800]}"
        finally:
            if process is not None:
                # Closing the lease invokes the live supervisor's group cleanup.
                process.stdin.close()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=2)
                process.stdout.close()
            (path / "worker.log").write_bytes(bytes(log[:65536]))
            with self._mutex:
                self._active = None
        current = self.store.get(spec.id)
        if current["state"] != "running":
            return
        if cancel.is_set() or self._stop.is_set():
            reason = "cancelled"
        if reason:
            self.store.update(
                spec.id,
                state=reason,
                reason=locals().get("failure", reason),
                finished_at=time.time(),
                supervisor_exit_code=process.returncode if process else None,
            )
            return
        if finished != 0:
            self.store.update(
                spec.id,
                state="failed",
                reason=f"adapter_exit_{finished}",
                finished_at=time.time(),
            )
            return
        try:
            with self.store.lock:
                self._publish(spec, path, process, time.monotonic() - started)
        except Exception as exc:
            self.store.update(
                spec.id,
                state="failed",
                reason=f"{type(exc).__name__}: {str(exc)[:800]}",
                finished_at=time.time(),
            )

    def _publish(self, spec, path, process, elapsed):
        if self.store.get(spec.id).get("cancel_requested") or self._stop.is_set():
            self.store.update(
                spec.id, state="cancelled", reason="cancelled", finished_at=time.time()
            )
            return
        self._workspace_bound(path / "work", spec.adapter_id)
        data = validate_result(spec, read_json(path / "work/worker-result.json"))
        artifacts = path / "artifacts"
        artifacts.mkdir()
        for artifact in data["artifacts"]:
            source = path / "work" / artifact["name"]
            if (
                source.is_symlink()
                or not source.is_file()
                or file_digest(source, artifact["bytes"])
                != (artifact["bytes"], artifact["sha256"])
            ):
                raise ValueError("Artifact hash/size differs from worker receipt")
            if spec.data_class == "synthetic":
                with source.open("rb") as stream:
                    if b"SYNTHETIC" not in stream.read(200):
                        raise ValueError("Synthetic artifact lacks its visible header")
            shutil.copyfile(source, artifacts / artifact["name"])
        result = {
            "schema_version": 1,
            "job_id": spec.id,
            "provenance": spec.to_dict(),
            "fingerprint": spec.fingerprint,
            "data_class": spec.data_class,
            "execution": {
                "status": "completed",
                "adapter_exit_code": 0,
                "supervisor_exit_code": process.returncode,
                "supervisor_exit_reason": "owned_group_cleanup_after_adapter_exit",
                "elapsed_s": elapsed,
                "owned_group_cleaned": True,
            },
            "numerical_checks": {
                **data["numerical_checks"],
                "authority": "adapter_report",
            },
            "physical_validation": data["physical_validation"],
            "values": data["values"],
            "artifacts": data["artifacts"],
            "engineering_validity": "not_established",
            "label": "SYNTHETIC — lifecycle only; not engineering analysis"
            if spec.data_class == "synthetic"
            else "ANALYSIS — physical validation not established",
        }
        self.store.quota(2_000_000)
        write_json(path / "result.json", result)
        self.store.update(
            spec.id,
            state="completed",
            reason=None,
            finished_at=time.time(),
            result_sha256=file_digest(path / "result.json", 2_000_000)[1],
        )
