"""Bounded cancellable owned POSIX subprocesses, without host or GUI access."""

import os
import selectors
import signal
import subprocess
import time


class OwnedProcessError(ValueError):
    def __init__(self, message, output):
        super().__init__(message)
        self.output = output


def run_owned(arguments, cancel, timeout=30, name="Worker"):
    if cancel.is_set():
        raise ValueError(f"{name} check cancelled")
    process = subprocess.Popen(
        arguments,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    output = bytearray()
    started = time.monotonic()
    completed = False
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                if cancel.is_set():
                    raise ValueError(f"{name} check cancelled")
                if time.monotonic() - started > timeout:
                    raise ValueError(f"{name} check timed out")
                for key, _ in selector.select(0.1):
                    chunk = os.read(key.fd, 4096)
                    if not chunk:
                        selector.unregister(key.fd)
                    output.extend(chunk)
                    if len(output) > 65536:
                        raise ValueError(f"{name} output exceeded64KiB")
        code = process.wait(timeout=2)
        if code != 0:
            raise OwnedProcessError(
                f"{name} failed with exit code {code}",
                output.decode("utf-8", errors="replace"),
            )
        completed = True
        return output.decode("utf-8", errors="replace")
    finally:
        if not completed:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
        process.stdout.close()
