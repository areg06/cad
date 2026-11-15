"""Serialize supported native calls even if host progress re-enters Qt events."""

import threading
from contextlib import contextmanager

from aeroworkbench.commands.inspection import CommandFailure, ErrorCode

from .host import ensure_main_thread

_COMMANDS = threading.Lock()


@contextmanager
def native_command():
    try:
        ensure_main_thread()
    except RuntimeError:
        raise CommandFailure(
            ErrorCode.WRONG_THREAD, "Use the host main thread"
        ) from None
    if not _COMMANDS.acquire(blocking=False):
        raise CommandFailure(ErrorCode.BUSY, "Another native command is in progress")
    try:
        yield
    finally:
        _COMMANDS.release()
