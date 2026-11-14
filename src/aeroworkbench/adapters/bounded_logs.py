"""Opt-in structured command/runtime logs without paths or command arguments."""

import copy
import json
import logging
import math
from logging.handlers import RotatingFileHandler
from pathlib import Path

from aeroworkbench.domain.validation import integer


class _StructuredHandler(RotatingFileHandler):
    def emit(self, record):
        value = getattr(record, "awb_event", None)
        if not isinstance(value, dict):
            return
        if value.get("event") not in (
            "command",
            "checkpoint",
            "recover",
            "diagnostics",
            "admission",
        ):
            return
        safe = {
            key: value[key]
            for key in ("event", "command", "status", "duration_ms")
            if key in value
        }
        for key in ("event", "command", "status"):
            if key in safe:
                safe[key] = str(safe[key])[:64]
        duration = safe.get("duration_ms")
        if duration is not None and (
            type(duration) not in (int, float)
            or not math.isfinite(duration)
            or duration < 0
        ):
            safe.pop("duration_ms")
        message = json.dumps(safe, sort_keys=True, allow_nan=False)
        if len(message.encode("utf-8")) > 1024:
            return
        clone = copy.copy(record)
        clone.msg, clone.args, clone.exc_info, clone.exc_text = message, (), None, None
        super().emit(clone)


class BoundedLog:
    def __init__(self, directory, max_bytes=65536, backups=2):
        self.directory = Path(directory)
        self.max_bytes = integer(max_bytes, "log bytes", 1024, 1024 * 1024)
        self.backups = integer(backups, "log backups", 1, 5)
        self.handler = None
        self.logger = logging.getLogger("aeroworkbench")

    def enable(self):
        if self.handler is not None:
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        self.handler = _StructuredHandler(
            self.directory / "events.log",
            maxBytes=self.max_bytes,
            backupCount=self.backups,
            encoding="utf-8",
        )
        self.handler.setFormatter(logging.Formatter("%(message)s"))
        self.logger.addHandler(self.handler)
        self.logger.setLevel(logging.INFO)

    def event(self, event, status, **fields):
        self.logger.info(
            "runtime event",
            extra={"awb_event": {"event": event, "status": status, **fields}},
        )

    def close(self):
        if self.handler is not None:
            self.logger.removeHandler(self.handler)
            self.handler.close()
            self.handler = None
