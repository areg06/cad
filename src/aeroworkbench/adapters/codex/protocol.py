"""Codex0.169.0 app-server stdio frames; not MCP or CLI terminal display."""

import json
import re
import threading
import time
from collections import deque

from aeroworkbench.domain.manifest import decode_json

TESTED_VERSION = "0.169.0"
MAX_FRAME = 1024 * 1024


class ProtocolError(ValueError):
    pass


def parse_frame(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_FRAME or not raw.endswith(b"\n"):
        raise ProtocolError("App-server frame is incomplete or exceeds1 MiB")
    try:
        value = decode_json(raw.decode("utf-8"))
        json.dumps(value, allow_nan=False)
    except (ValueError, RecursionError):
        raise ProtocolError("Expected a finite strict UTF-8 protocol object") from None
    if not isinstance(value, dict):
        raise ProtocolError("Expected an app-server object")
    stack = [(value, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > 64:
            raise ProtocolError("App-server frame exceeds64 levels")
        if isinstance(node, dict):
            stack.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stack.extend((child, depth + 1) for child in node)
    identifier = value.get("id")
    if "id" in value and type(identifier) not in (str, int):
        raise ProtocolError("Invalid app-server request ID")
    if "method" in value:
        if (
            not isinstance(value["method"], str)
            or not value["method"]
            or "result" in value
            or "error" in value
            or not isinstance(value.get("params", {}), dict)
        ):
            raise ProtocolError("Invalid request/notification envelope")
        return ("server_request" if "id" in value else "notification"), value
    if "id" in value and ("result" in value) != ("error" in value):
        if "error" in value:
            error = value["error"]
            if (
                not isinstance(error, dict)
                or type(error.get("code")) is not int
                or not isinstance(error.get("message"), str)
            ):
                raise ProtocolError("Invalid app-server error envelope")
        return "response", value
    raise ProtocolError("Unrecognized app-server envelope")


def encode_frame(value):
    raw = json.dumps(value, allow_nan=False, separators=(",", ":")).encode() + b"\n"
    if len(raw) > MAX_FRAME:
        raise ProtocolError("App-server request exceeds1 MiB")
    return raw


def redact(value):
    """Bounded UI retention never keeps named credential fields."""
    if isinstance(value, dict):
        return {
            k: (
                "[redacted]"
                if k.lower().replace("_", "")
                in (
                    "accesstoken",
                    "refreshtoken",
                    "idtoken",
                    "apikey",
                    "token",
                    "authorization",
                    "password",
                    "secret",
                    "clientsecret",
                )
                else redact(v)
            )
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        value = re.sub(r"(?i)bearer\s+\S+", "Bearer [redacted]", value)
        value = re.sub(r"\bsk-[A-Za-z0-9_-]{12,}", "[redacted key]", value)
        value = re.sub(
            r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",
            "[redacted token]",
            value,
        )
    return value


class EventBuffer:
    """Evict oldest retained events rather than block the protocol reader."""

    def __init__(self, max_events=256, max_bytes=512 * 1024, event_bytes=64 * 1024):
        if max_events < 1 or event_bytes < 256 or max_bytes < event_bytes:
            raise ValueError("Use positive event capacity and at least256 bytes/event")
        self.max_events = max_events
        self.max_bytes = max_bytes
        self.event_bytes = event_bytes
        self.items = deque()
        self.bytes = 0
        self.sequence = 0
        self.dropped = 0
        self.condition = threading.Condition()

    def append(self, value):
        value = redact(value)
        raw = json.dumps(value, allow_nan=False, separators=(",", ":")).encode()
        if len(raw) > self.event_bytes:
            params = value.get("params") or {}
            value = {
                "method": value.get("method", "retention/truncated"),
                "params": {
                    key: params[key]
                    for key in ("threadId", "turnId", "itemId")
                    if key in params
                },
                "retention_truncated": True,
                "original_bytes": len(raw),
            }
            raw = encode_frame(value)
        with self.condition:
            self.sequence += 1
            self.items.append((self.sequence, value, len(raw)))
            self.bytes += len(raw)
            while len(self.items) > self.max_events or self.bytes > self.max_bytes:
                _, _, size = self.items.popleft()
                self.bytes -= size
                self.dropped += 1
            self.condition.notify_all()
            return self.sequence

    def since(self, after=0):
        with self.condition:
            return [(seq, value) for seq, value, _ in self.items if seq > after]

    def wait(self, predicate, after=0, timeout=30):
        deadline = time.monotonic() + timeout
        with self.condition:
            while True:
                for seq, value, _ in self.items:
                    if seq > after and predicate(value):
                        return seq, value
                if any(
                    value.get("method") == "transport/disconnected"
                    for _, value, _ in self.items
                ):
                    raise ConnectionError("App-server transport disconnected")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Timed out waiting for app-server event")
                self.condition.wait(remaining)
