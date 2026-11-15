"""Synthetic subprocess peer for transport failure checks; never a live Codex."""

import json
import sys


def emit(value):
    print(json.dumps(value), flush=True)


stalled = 0
for raw in sys.stdin.buffer:
    value = json.loads(raw)
    method = value.get("method")
    if method == "stall":
        stalled += 1
    elif method == "malformed":
        print("not a protocol frame", flush=True)
    elif method == "exit":
        sys.exit(0)
    elif method == "ask":
        emit({"id": "approval", "method": "fixture/approval", "params": {}})
    elif "result" in value or "error" in value:
        emit({"method": "fixture/response", "params": value})
    else:
        emit({"id": value["id"], "result": {"stalled_requests": stalled}})
