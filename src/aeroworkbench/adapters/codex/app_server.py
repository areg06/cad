"""Application-owned Codex app-server child; supported stdio protocol only."""

import json
import os
import re
import select
import signal
import subprocess
import threading
from collections import deque
from dataclasses import dataclass, field
from time import monotonic

from aeroworkbench import __version__

from .protocol import (
    TESTED_VERSION,
    EventBuffer,
    encode_frame,
    parse_frame,
    redact,
)


class AppServerError(RuntimeError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


@dataclass
class _Pending:
    event: threading.Event = field(default_factory=threading.Event)
    response: dict | None = None
    failure: str | None = None


class _Connection:
    def __init__(self, args, cwd, interactive=False):
        self.process = subprocess.Popen(
            args,
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        os.set_blocking(self.process.stdin.fileno(), False)
        self.lock = threading.Lock()
        self.write_lock = threading.Lock()
        self.pending = {}
        self.next_id = 1
        self.closed = False
        self.events = EventBuffer()
        self.stderr = deque(maxlen=32)
        self.interactive = interactive
        self.reader = threading.Thread(
            target=self._read, name="AeroWorkbench app-server events", daemon=True
        )
        self.error_reader = threading.Thread(
            target=self._read_errors,
            name="AeroWorkbench app-server diagnostics",
            daemon=True,
        )
        self.reader.start()
        self.error_reader.start()

    def _send(self, value, timeout=10):
        raw = encode_frame(value)
        deadline = monotonic() + timeout
        with self.write_lock:
            offset = 0
            while offset < len(raw):
                remaining = deadline - monotonic()
                if self.closed or self.process.poll() is not None:
                    raise AppServerError(
                        "disconnected", "App-server transport is closed"
                    )
                if remaining <= 0:
                    self._fail("App-server write deadline exceeded; outcome unknown")
                    self.process.terminate()
                    raise AppServerError(
                        "timeout_outcome_unknown", "App-server write timed out"
                    )
                _, ready, _ = select.select(
                    [], [self.process.stdin], [], min(remaining, 0.2)
                )
                if ready:
                    try:
                        offset += os.write(
                            self.process.stdin.fileno(), raw[offset : offset + 65536]
                        )
                    except BlockingIOError:
                        continue
                    except OSError:
                        self._fail("App-server pipe closed")
                        raise AppServerError(
                            "disconnected", "App-server pipe closed"
                        ) from None

    def request(self, method, params, timeout=30):
        deadline = monotonic() + timeout
        with self.lock:
            if self.closed:
                raise AppServerError("disconnected", "App-server is disconnected")
            if len(self.pending) >= 16:
                raise AppServerError("busy", "Too many pending app-server requests")
            identifier = self.next_id
            self.next_id += 1
            pending = _Pending()
            self.pending[identifier] = pending
        try:
            self._send(
                {"id": identifier, "method": method, "params": params},
                timeout=min(timeout, 10),
            )
            if not pending.event.wait(max(0, deadline - monotonic())):
                raise AppServerError(
                    "timeout_outcome_unknown",
                    "Request timed out; do not retry a turn blindly",
                )
            if pending.failure:
                raise AppServerError("disconnected", pending.failure)
            response = pending.response
            if "error" in response:
                error = response["error"]
                raise AppServerError(
                    error.get("code", "server_error"),
                    str(redact(error.get("message", "App-server rejected request"))),
                )
            return response["result"]
        finally:
            with self.lock:
                self.pending.pop(identifier, None)

    def notify(self, method, params=None):
        self._send({"method": method, "params": params or {}})

    def respond(self, identifier, *, result=None, error=None):
        self._send(
            {
                "id": identifier,
                **({"error": error} if error is not None else {"result": result}),
            }
        )

    def _read(self):
        try:
            while True:
                raw = self.process.stdout.readline(1024 * 1024 + 1)
                if not raw:
                    break
                kind, value = parse_frame(raw)
                if kind == "response":
                    with self.lock:
                        pending = self.pending.get(value["id"])
                    if pending is not None:
                        pending.response = value
                        pending.event.set()
                    else:
                        self.events.append(
                            {
                                "method": "transport/lateResponse",
                                "params": {"id": value["id"]},
                            }
                        )
                elif kind == "server_request":
                    self.events.append(value)
                    if not self.interactive:
                        self.respond(
                            value["id"],
                            error={
                                "code": -32601,
                                "message": "An application UI handler is required",
                            },
                        )
                else:
                    self.events.append(value)
        except (OSError, ValueError, AppServerError):
            self._fail("App-server sent an invalid or closed protocol stream")
            if self.process.poll() is None:
                self.process.terminate()
        finally:
            self._fail("App-server transport disconnected")

    def _read_errors(self):
        try:
            while True:
                raw = self.process.stderr.readline(4097)
                if not raw:
                    break
                self.stderr.append(
                    str(redact(raw.decode("utf-8", errors="replace")[:4096]))
                )
        except OSError:
            pass

    def _fail(self, message):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            for pending in self.pending.values():
                pending.failure = message
                pending.event.set()
        self.events.append(
            {"method": "transport/disconnected", "params": {"message": message}}
        )

    def close(self):
        self._fail("Application closed its app-server connection")
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self._signal_group(signal.SIGTERM)
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._signal_group(signal.SIGKILL)
                self.process.wait(timeout=3)
        self.reader.join(timeout=1)
        self.error_reader.join(timeout=1)
        self.process.stdout.close()
        self.process.stderr.close()

    def _signal_group(self, sig):
        try:
            os.killpg(self.process.pid, sig)
        except ProcessLookupError:
            pass


class AppServerClient:
    """Blocking request API for an application worker, not the CAD GUI thread.

    UI consumers poll the bounded event buffer. Reconnect is explicit: requests
    and native mutations are never automatically replayed after a disconnect.
    """

    def __init__(self, executable="codex", *, cwd=None, config=None, interactive=False):
        self.executable = str(executable)
        self.cwd = cwd
        self.config = dict(config or {})
        self.interactive = interactive
        self.connection = None
        self.initialized = False
        self.identity = None

    def start(self):
        if self.connection is not None:
            raise AppServerError(
                "already_started", "Stop the previous child before starting"
            )
        version = subprocess.run(
            [self.executable, "--version"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout.strip()
        match = re.fullmatch(r"codex-cli (\S+)", version)
        if match is None or match.group(1) != TESTED_VERSION:
            raise AppServerError(
                "unsupported_version",
                "Regenerate schemas and re-run acceptance for this Codex CLI version",
            )
        args = [self.executable, "app-server", "--listen", "stdio://"]
        for key, value in self.config.items():
            args += ["-c", key + "=" + json.dumps(value)]
        self.connection = _Connection(args, self.cwd, self.interactive)
        try:
            identity = self.request(
                "initialize",
                {
                    "clientInfo": {
                        "name": "aeroworkbench",
                        "title": "AeroWorkbench",
                        "version": __version__,
                    },
                    "capabilities": {"experimentalApi": False},
                },
            )
            self.connection.notify("initialized")
            self.identity = {
                k: identity[k]
                for k in ("userAgent", "platformFamily", "platformOs")
                if k in identity
            }
            self.initialized = True
            return self.identity
        except Exception:
            self.stop()
            raise

    @property
    def events(self):
        if self.connection is None:
            raise AppServerError("disconnected", "App-server is not started")
        return self.connection.events

    def request(self, method, params, timeout=30):
        if self.connection is None:
            raise AppServerError("disconnected", "App-server is not started")
        if not self.initialized and method != "initialize":
            raise AppServerError("not_initialized", "Initialize this connection first")
        return self.connection.request(method, params, timeout)

    def models(self):
        return self.request("model/list", {"limit": 50, "includeHidden": False})

    def start_thread(
        self,
        model,
        *,
        ephemeral=False,
        instructions="",
        approval_policy="never",
        sandbox="read-only",
    ):
        return self.request(
            "thread/start",
            {
                "model": model,
                "cwd": str(self.cwd) if self.cwd else None,
                **(
                    {"approvalPolicy": approval_policy}
                    if approval_policy is not None
                    else {}
                ),
                **({"sandbox": sandbox} if sandbox is not None else {}),
                "ephemeral": ephemeral,
                "developerInstructions": instructions,
            },
        )

    def start_turn(self, thread_id, text):
        if not isinstance(text, str) or not text or len(text.encode()) > 65536:
            raise ValueError("Use1–65536 bytes of user text")
        return self.request(
            "turn/start",
            {"threadId": thread_id, "input": [{"type": "text", "text": text}]},
        )

    def interrupt(self, thread_id, turn_id):
        return self.request(
            "turn/interrupt", {"threadId": thread_id, "turnId": turn_id}
        )

    def respond(self, identifier, *, result=None, error=None):
        if self.connection is None:
            raise AppServerError("disconnected", "App-server is not started")
        self.connection.respond(identifier, result=result, error=error)

    def wait_turn(self, thread_id, turn_id, *, after=0, timeout=120):
        return self.events.wait(
            lambda e: e.get("method") == "turn/completed"
            and e.get("params", {}).get("threadId") == thread_id
            and e.get("params", {}).get("turn", {}).get("id") == turn_id,
            after,
            timeout,
        )

    def resume(self, thread_id):
        return self.request(
            "thread/resume", {"threadId": thread_id, "excludeTurns": True}
        )

    def reconnect(self, thread_id):
        self.stop()
        self.start()
        return self.resume(thread_id)

    def stop(self):
        if self.connection is not None:
            self.connection.close()
        self.connection = None
        self.initialized = False
