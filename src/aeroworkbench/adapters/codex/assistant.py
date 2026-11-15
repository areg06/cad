"""Bounded application worker; never imports Qt or native CAD objects."""

import queue
import threading
from pathlib import Path

from aeroworkbench.adapters.turn_context import write_turn_context

from .app_server import AppServerClient
from .configuration import cad_only_config
from .protocol import redact


class AssistantWorker:
    def __init__(self, root, endpoint, executable, cwd, *, approve_fixture=False):
        self.root, self.endpoint = root, endpoint
        self.client = AppServerClient(executable, cwd=cwd, interactive=True)
        self.turn_context = Path(cwd) / "cad-turn.json" if cwd is not None else None
        if self.turn_context is not None:
            write_turn_context(self.turn_context, None)
        self.approve_fixture = approve_fixture
        self.jobs = queue.Queue(maxsize=8)
        self.results = queue.Queue(maxsize=16)
        self.closing = threading.Event()
        self.closed = threading.Event()
        self.overflowed = threading.Event()
        self.thread_id = None
        self.thread_key = None
        self.thread = threading.Thread(
            target=self._run, name="AeroWorkbench assistant requests", daemon=True
        )
        self.thread.start()

    def submit(self, action, **data):
        if self.closing.is_set():
            raise ValueError("Assistant is closing; reconnect after it stops")
        try:
            self.jobs.put_nowait((action, data))
        except queue.Full:
            raise ValueError("Assistant request queue is full") from None

    def _execute(self, action, data):
        if action == "connect":
            self.client.stop()
            self.client.config = cad_only_config(
                self.root,
                self.endpoint,
                self.client.executable,
                approve_tools=self.approve_fixture,
                turn_context=self.turn_context,
            )
            self.client.start()
            self.thread_id = self.thread_key = None
            return self.client.models()
        if action == "turn":
            if self.turn_context is None:
                raise ValueError("Assistant context directory is required")
            write_turn_context(self.turn_context, data["client_id"])
            key = (data["session_id"], data["model"])
            if key != self.thread_key:
                guide = (self.root / "docs/cad-tool-guide.md").read_text()
                result = self.client.start_thread(
                    data["model"],
                    ephemeral=True,
                    instructions=guide,
                    approval_policy=None,
                    sandbox=None,
                )
                self.thread_id = result["thread"]["id"]
                self.thread_key = key
            result = self.client.start_turn(self.thread_id, data["text"])
            return {"thread_id": self.thread_id, "turn_id": result["turn"]["id"]}
        if action == "interrupt":
            return self.client.interrupt(data["thread_id"], data["turn_id"])
        if action == "respond":
            self.client.respond(
                data["identifier"], result=data.get("result"), error=data.get("error")
            )
            return {}
        raise ValueError("Unknown assistant worker action")

    def _run(self):
        try:
            while not self.closing.is_set():
                try:
                    action, data = self.jobs.get(timeout=0.1)
                except queue.Empty:
                    continue
                try:
                    result = self._execute(action, data)
                    record = {"action": action, "result": result}
                except Exception as exc:
                    record = {
                        "action": action,
                        "error": str(redact(str(exc)))[:2000],
                        "code": getattr(exc, "code", "adapter_error"),
                    }
                try:
                    self.results.put_nowait(record)
                except queue.Full:
                    self.overflowed.set()
                    break
        finally:
            try:
                self.client.stop()
            finally:
                self.closed.set()

    def close(self):
        """Return immediately; terminate only this connection in a cleanup worker."""
        if self.closing.is_set():
            return
        self.closing.set()

        # Wake a request awaiting a response without blocking the GUI. The
        # request worker also stops a child that finishes starting after this.
        def close_connection():
            connection = self.client.connection
            if connection is not None:
                connection._fail("Application disconnected its assistant")
                if connection.process.poll() is None:
                    connection.process.terminate()

        threading.Thread(target=close_connection, daemon=True).start()
