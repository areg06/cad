"""Local lease supervisor for worker-contract1. No CAD or GUI imports.

The caller must create a new session and retain stdin as a liveness lease. This
supervisor stays alive after the adapter exits until the caller acknowledges by
closing the lease. It then cleans its entire owned group, including descendants.
"""

import argparse
import json
import os
import selectors
import signal
import subprocess
import sys
import time


def emit(data):
    print(json.dumps(data, separators=(",", ":"), allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", required=True)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    if os.getpgrp() != os.getpid() or os.getsid(0) != os.getpid():
        raise SystemExit("Worker host requires its own new POSIX session")
    stop = [False]
    signal.signal(signal.SIGTERM, lambda *_: stop.__setitem__(0, True))
    child = None
    try:
        with open(os.path.join(args.job, "spec.json"), "rb") as source:
            spec = json.loads(source.read(2_000_001))
        deadline = time.monotonic() + float(spec["timeout_s"])
        child = subprocess.Popen(
            [sys.executable, "-m", args.module, "--job", args.job],
            cwd=os.path.join(args.job, "work"),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        emit(
            {
                "type": "started",
                "protocol": 1,
                "supervisor_pid": os.getpid(),
                "adapter_pid": child.pid,
            }
        )
        with selectors.DefaultSelector() as selector:
            selector.register(sys.stdin.buffer, selectors.EVENT_READ, "lease")
            selector.register(child.stdout, selectors.EVENT_READ, "output")
            finished = False
            output = bytearray()
            while not stop[0]:
                if time.monotonic() > deadline:
                    emit({"type": "host_timeout", "protocol": 1})
                    break
                for key, _ in selector.select(0.05):
                    chunk = os.read(key.fd, 4096)
                    if key.data == "lease":
                        if not chunk:
                            stop[0] = True
                    elif chunk:
                        output.extend(chunk)
                        if len(output) > 16384 and b"\n" not in output:
                            emit({"type": "protocol_error", "protocol": 1})
                            stop[0] = True
                            break
                        while b"\n" in output:
                            line, _, rest = output.partition(b"\n")
                            output = bytearray(rest)
                            try:
                                if len(line) > 16384:
                                    raise ValueError("event bound")
                                event = json.loads(line)
                                if not isinstance(event, dict):
                                    raise ValueError("event object")
                            except (ValueError, UnicodeError):
                                emit({"type": "protocol_error", "protocol": 1})
                                stop[0] = True
                                break
                            emit({"type": "adapter_event", "event": event})
                    else:
                        selector.unregister(key.fd)
                code = child.poll()
                if code is not None and not finished:
                    # Drain already available bytes before the terminal event.
                    # A misbehaving grandchild cannot hold completion forever.
                    if any(key.data == "output" for key in selector.get_map().values()):
                        continue
                    if output:
                        emit({"type": "protocol_error", "protocol": 1})
                        break
                    emit({"type": "finished", "protocol": 1, "adapter_exit_code": code})
                    finished = True
    finally:
        # Never target a persisted PID. This is our still-live session/group.
        os.killpg(os.getpgrp(), signal.SIGTERM)
        time.sleep(0.25)
        os.killpg(os.getpgrp(), signal.SIGKILL)


if __name__ == "__main__":
    main()
