"""Bounded local data transport. Socket threads never import or access CAD."""

import json
import os
import queue
import select
import socket
import stat
import tempfile
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.validation import fields, integer, new_id, stable_id

from .sidecar import atomic_bytes

METHODS = frozenset(
    (
        "get_project_state",
        "inspect_selection",
        "create_wing",
        "create_engine_schematic",
        "clone_engine_schematic",
        "set_parameter",
        "measure_object",
        "validate_geometry",
        "export_part",
        "undo_transaction",
    )
)
MAX_REQUEST = 65536
MAX_RESPONSE = 262144
PROTOCOL_VERSION = 2
MUTATING_METHODS = frozenset(
    (
        "create_wing",
        "create_engine_schematic",
        "clone_engine_schematic",
        "set_parameter",
        "undo_transaction",
    )
)


class BridgeError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def error_result(method, code, message):
    return {
        "command": method,
        "status": "error",
        "data": None,
        "error": {"code": code, "message": message},
    }


def encode(value, limit):
    raw = (
        json.dumps(value, allow_nan=False, separators=(",", ":")).encode("utf-8")
        + b"\n"
    )
    if len(raw) > limit:
        raise BridgeError(
            "message_too_large", "Local bridge message exceeds its byte limit"
        )
    return raw


def receive(connection, limit):
    result = bytearray()
    while b"\n" not in result:
        chunk = connection.recv(min(4096, limit + 1 - len(result)))
        if not chunk:
            raise BridgeError("disconnected", "Local peer disconnected")
        result.extend(chunk)
        if len(result) > limit:
            raise BridgeError("message_too_large", "Local frame exceeds its byte limit")
    line, tail = result.split(b"\n", 1)
    if tail:
        raise BridgeError("invalid_request", "One request is permitted per connection")
    try:
        value = decode_json(line.decode("utf-8"))
        pending = [(value, 0)]
        while pending:
            item, depth = pending.pop()
            if depth > 32:
                raise ValueError("JSON nesting exceeds the supported depth")
            children = (
                item.values()
                if isinstance(item, dict)
                else item
                if isinstance(item, list)
                else ()
            )
            pending.extend((child, depth + 1) for child in children)
        # JSON's finite-looking 1e999 otherwise parses to float infinity.
        json.dumps(value, allow_nan=False)
        return value
    except (ValueError, RecursionError):
        raise BridgeError(
            "invalid_request", "Expected strict finite UTF-8 JSON"
        ) from None


@dataclass(frozen=True)
class Request:
    id: str
    method: str
    arguments: dict
    session_id: str | None
    timeout_ms: int = 10000
    version: int = PROTOCOL_VERSION
    client_id: str | None = None

    def __post_init__(self):
        stable_id(self.id, "request id")
        integer(self.version, "bridge version", PROTOCOL_VERSION, PROTOCOL_VERSION)
        if self.client_id is not None:
            stable_id(self.client_id, "turn client id")
        integer(self.timeout_ms, "request timeout ms", 100, 30000)
        if (
            not isinstance(self.method, str)
            or self.method not in METHODS
            or not isinstance(self.arguments, dict)
        ):
            raise BridgeError(
                "invalid_request", "Unsupported bridge method or arguments"
            )
        if self.session_id is not None:
            stable_id(self.session_id, "document session id")
        elif self.method != "get_project_state":
            raise BridgeError(
                "wrong_session", "Inspect the live document before this request"
            )

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def parse(cls, value):
        return cls(**fields(value, cls.__dataclass_fields__, "bridge request"))


class PendingCall:
    def __init__(self, request, clock=time.monotonic, alive=None):
        self.request = request
        self.deadline = clock() + request.timeout_ms / 1000
        self.clock = clock
        self.alive = alive or (lambda: True)
        self.event = threading.Event()
        self.lock = threading.Lock()
        self.state = "pending"
        self.cancellation = threading.Event()
        self.result = None

    def begin(self):
        with self.lock:
            if self.state != "pending":
                return False
            if self.should_cancel():
                self.state = "cancelled"
                self.event.set()
                return False
            self.state = "running"
            return True

    def cancel_pending(self):
        self.cancellation.set()  # Running handlers can cooperate at safe checkpoints.
        with self.lock:
            if self.state == "pending":
                self.state = "cancelled"
                self.event.set()
            return self.state == "cancelled"

    def should_cancel(self):
        if self.cancellation.is_set() or self.clock() >= self.deadline:
            return True
        try:
            return not self.alive()
        except (OSError, ValueError):
            return True

    def finish(self, result):
        with self.lock:
            self.result = result
            self.state = "done"
            self.event.set()

    def response(self):
        with self.lock:
            if self.state == "done":
                return self.result
            code = (
                "timeout_not_started"
                if self.state == "cancelled"
                else "timeout_outcome_unknown"
            )
        return {
            "document_session_id": None,
            "transaction_id": self.request.id
            if self.request.method in MUTATING_METHODS
            else None,
            **error_result(
                self.request.method,
                code,
                "Request did not start"
                if code == "timeout_not_started"
                else "Work may have executed; refresh project state before retrying",
            ),
        }


class CallQueue:
    """Only drain() may call the supplied host function; callers choose its thread."""

    def __init__(self, maximum=16, history=128):
        self.pending = queue.Queue(maxsize=maximum)
        self.seen = OrderedDict()
        self.history = history
        self.lock = threading.Lock()
        self.closed = False

    def submit(self, request, alive=None):
        with self.lock:
            if self.closed:
                raise BridgeError("bridge_offline", "Bridge is stopped")
            if request.id in self.seen:
                raise BridgeError(
                    "duplicate_request", "Request id already accepted; refresh state"
                )
            call = PendingCall(request, alive=alive)
            try:
                self.pending.put_nowait(call)
            except queue.Full:
                raise BridgeError("busy", "Local request queue is full") from None
            self.seen[request.id] = None
            while len(self.seen) > self.history:
                self.seen.popitem(last=False)
            return call

    def drain(self, handler, maximum=4, *, with_cancellation=False):
        for _ in range(maximum):
            try:
                call = self.pending.get_nowait()
            except queue.Empty:
                break
            if call.begin():
                try:
                    result = (
                        handler(call.request, cancel_requested=call.should_cancel)
                        if with_cancellation
                        else handler(call.request)
                    )
                except Exception:
                    result = {
                        "document_session_id": None,
                        **error_result(
                            call.request.method, "host_error", "Host request failed"
                        ),
                    }
                call.finish(result)

    def close(self):
        with self.lock:
            self.closed = True
            self.seen.clear()
            while True:
                try:
                    self.pending.get_nowait().cancel_pending()
                except queue.Empty:
                    break


def private_directory(path):
    path = Path(path)
    if path.is_symlink():
        raise BridgeError("unsafe_endpoint", "Bridge directory must not be a symlink")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.stat()
    if info.st_uid != os.getuid() or not stat.S_ISDIR(info.st_mode):
        raise BridgeError(
            "unsafe_endpoint", "Bridge directory must belong to this user"
        )
    os.chmod(path, 0o700)
    return path


def peer_alive(connection):
    """A nonblocking liveness check immediately before queued work starts."""
    try:
        readable, _, _ = select.select([connection], [], [], 0)
        return not readable or bool(
            connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
        )
    except OSError:
        return False


class LocalServer:
    def __init__(self, discovery_file, calls):
        self.discovery = Path(discovery_file)
        private_directory(self.discovery.parent)
        if self.discovery.exists() or self.discovery.is_symlink():
            old = read_endpoint(self.discovery, allow_legacy=True)
            try:
                os.kill(old["pid"], 0)
            except ProcessLookupError:
                pass
            else:
                raise BridgeError(
                    "busy", "A live bridge already owns this discovery file"
                )
        self.calls = calls
        self.directory = Path(
            tempfile.mkdtemp(prefix=f"awb-{os.getuid()}-", dir="/tmp")
        )
        self.path = self.directory / "cad.sock"
        self.identifier = new_id()
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.clients = set()
        self.workers = set()
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        try:
            self.listener.bind(str(self.path))
            os.chmod(self.path, 0o600)
            self.listener.listen(4)
            self.listener.settimeout(0.1)
            atomic_bytes(
                self.discovery,
                encode(
                    {
                        "version": PROTOCOL_VERSION,
                        "server_id": self.identifier,
                        "pid": os.getpid(),
                        "socket": str(self.path),
                    },
                    4096,
                ),
            )
            self.thread = threading.Thread(
                target=self._accept, name="AeroWorkbench socket", daemon=True
            )
            self.thread.start()
        except Exception:
            self.listener.close()
            self.path.unlink(missing_ok=True)
            self.directory.rmdir()
            raise

    def _accept(self):
        while not self.stopping.is_set():
            try:
                connection, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with self.lock:
                if len(self.clients) >= 4 or self.stopping.is_set():
                    connection.close()
                    continue
                self.clients.add(connection)
                worker = threading.Thread(
                    target=self._serve,
                    args=(connection,),
                    name="AeroWorkbench local request",
                    daemon=True,
                )
                self.workers.add(worker)
                worker.start()

    def _serve(self, connection):
        try:
            self._respond(connection)
        finally:
            self._release(connection)

    def _respond(self, connection):
        request, call = None, None
        try:
            connection.settimeout(2)
            if (
                hasattr(connection, "getpeereid")
                and connection.getpeereid()[0] != os.getuid()
            ):
                raise BridgeError("unsafe_peer", "Local peer must be the same user")
            request = Request.parse(receive(connection, MAX_REQUEST))
            call = self.calls.submit(request, lambda: peer_alive(connection))
            while not call.event.wait(
                min(0.02, max(0, call.deadline - time.monotonic()))
            ):
                if time.monotonic() >= call.deadline:
                    call.cancel_pending()
                    break
                readable, _, _ = select.select([connection], [], [], 0)
                if readable and not connection.recv(1, socket.MSG_PEEK):
                    call.cancel_pending()
                    return
            result = call.response()
        except BridgeError as exc:
            result = {
                "document_session_id": None,
                **error_result(
                    request.method if request else "bridge", exc.code, str(exc)
                ),
            }
        except ValueError:
            result = {
                "document_session_id": None,
                **error_result(
                    "bridge", "invalid_request", "Invalid bounded bridge request"
                ),
            }
        except OSError:
            if call is not None:
                call.cancel_pending()
            return
        try:
            frame = {
                "version": PROTOCOL_VERSION,
                "request_id": request.id if request else None,
                **result,
            }
            try:
                raw = encode(frame, MAX_RESPONSE)
            except (ValueError, TypeError):
                raw = encode(
                    {
                        "version": PROTOCOL_VERSION,
                        "request_id": frame["request_id"],
                        "document_session_id": None,
                        **error_result(
                            "bridge",
                            "response_too_large",
                            "Host result exceeds the supported response",
                        ),
                    },
                    MAX_RESPONSE,
                )
            connection.sendall(raw)
        except OSError:
            pass

    def _release(self, connection):
        connection.close()
        with self.lock:
            self.clients.discard(connection)
            self.workers.discard(threading.current_thread())

    def close(self):
        self.stopping.set()
        self.calls.close()
        self.listener.close()
        with self.lock:
            clients, workers = list(self.clients), list(self.workers)
        for connection in clients:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()
        self.thread.join(timeout=0.3)
        for worker in workers:
            worker.join(timeout=0.3)
        try:
            if read_endpoint(self.discovery)["server_id"] == self.identifier:
                self.discovery.unlink()
        except (ValueError, OSError):
            pass
        self.path.unlink(missing_ok=True)
        try:
            self.directory.rmdir()
        except OSError:
            pass


def read_endpoint(path, *, allow_legacy=False):
    path = Path(path)
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) & 0o077
    ):
        raise BridgeError(
            "unsafe_endpoint", "Discovery file must be an owner-only regular file"
        )
    with path.open("rb") as source:
        raw = source.read(4097)
    if len(raw) > 4096:
        raise BridgeError("unsafe_endpoint", "Discovery file exceeds its bound")
    data = fields(
        decode_json(raw.decode()),
        ("version", "server_id", "pid", "socket"),
        "bridge discovery",
    )
    integer(
        data["version"],
        "bridge version",
        1 if allow_legacy else PROTOCOL_VERSION,
        PROTOCOL_VERSION,
    )
    integer(data["pid"], "host pid", 1)
    stable_id(data["server_id"])
    if not isinstance(data["socket"], str) or len(data["socket"].encode()) > 103:
        raise BridgeError("unsafe_endpoint", "Invalid local socket path")
    return data


def call_local(
    discovery_file,
    method,
    arguments,
    session_id=None,
    timeout_ms=10000,
    *,
    client_id=None,
):
    request = Request(
        new_id(), method, arguments, session_id, timeout_ms, client_id=client_id
    )
    try:
        endpoint = read_endpoint(discovery_file)
        path = Path(endpoint["socket"])
        parent, info = path.parent.stat(), path.lstat()
        if (
            path.parent.is_symlink()
            or parent.st_uid != os.getuid()
            or stat.S_IMODE(parent.st_mode) & 0o077
            or not stat.S_ISSOCK(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) & 0o077
        ):
            raise BridgeError(
                "unsafe_endpoint", "Socket must be inside an owner-only directory"
            )
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(timeout_ms / 1000 + 1)
            connection.connect(str(path))
            connection.sendall(encode(request.to_dict(), MAX_REQUEST))
            response = receive(connection, MAX_RESPONSE)
        if (
            not isinstance(response, dict)
            or response.get("version") != PROTOCOL_VERSION
            or response.get("request_id") != request.id
        ):
            raise BridgeError("invalid_response", "Bridge response identity mismatch")
        return response
    except BridgeError as exc:
        code, message = exc.code, str(exc)
    except socket.timeout:
        code, message = (
            "timeout_outcome_unknown",
            "Transport timed out; refresh project state before retrying",
        )
    except (OSError, ValueError):
        code, message = "bridge_offline", "Local workbench bridge is unavailable"
    return {
        "version": PROTOCOL_VERSION,
        "request_id": request.id,
        "document_session_id": None,
        "transaction_id": request.id if method in MUTATING_METHODS else None,
        **error_result(method, code, message),
    }
