"""Protocol-only queue/socket checks. Fake handlers are not live CAD evidence."""

import json
import os
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.local_bridge import (
    MAX_REQUEST,
    BridgeError,
    CallQueue,
    LocalServer,
    PendingCall,
    Request,
    call_local,
    encode,
    read_endpoint,
    receive,
)
from aeroworkbench.domain.validation import new_id


def until(predicate):
    deadline = time.monotonic() + 2
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("Bounded test wait exceeded")
        time.sleep(0.005)


class BridgeProtocolTests(unittest.TestCase):
    def test_client_failure_keeps_mutation_attempt_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            result = call_local(
                Path(directory) / "missing.json", "create_wing", {}, new_id()
            )
            self.assertEqual(result["error"]["code"], "bridge_offline")
            self.assertEqual(result["transaction_id"], result["request_id"])

    def test_pending_timeout_and_running_uncertainty_have_different_meanings(self):
        now = [100.0]
        request = Request(new_id(), "get_project_state", {}, None, 100)
        pending = PendingCall(request, lambda: now[0])
        now[0] += 0.101
        self.assertFalse(pending.begin())
        self.assertEqual(pending.response()["error"]["code"], "timeout_not_started")
        running = PendingCall(request, lambda: now[0])
        self.assertTrue(running.begin())
        self.assertFalse(running.cancel_pending())
        self.assertTrue(running.should_cancel())
        self.assertEqual(running.response()["error"]["code"], "timeout_outcome_unknown")
        running.finish({"status": "ok"})
        self.assertEqual(running.response(), {"status": "ok"})

    def test_draining_can_supply_running_cancellation_without_partial_replay(self):
        calls = CallQueue()
        request = Request(new_id(), "get_project_state", {}, None)
        pending = calls.submit(request)
        checkpoints = []

        def handler(value, *, cancel_requested):
            checkpoints.append(cancel_requested())
            pending.cancel_pending()
            checkpoints.append(cancel_requested())
            return {"status": "error", "error": {"code": "cancelled"}}

        calls.drain(handler, with_cancellation=True)
        self.assertEqual(checkpoints, [False, True])
        self.assertEqual(pending.response()["error"]["code"], "cancelled")
        calls.drain(handler, with_cancellation=True)
        self.assertEqual(checkpoints, [False, True])

    def test_bounds_strict_json_method_and_duplicate_request_guards(self):
        actor = new_id()
        routed = Request(new_id(), "get_project_state", {}, None, client_id=actor)
        self.assertEqual(Request.parse(routed.to_dict()).client_id, actor)
        for kwargs in ({"client_id": "invalid"}, {"version": 1}):
            with self.assertRaises(ValueError):
                Request(new_id(), "get_project_state", {}, None, **kwargs)
        for method, session in (("python_exec", None), ("create_wing", None)):
            with self.assertRaises(ValueError):
                Request(new_id(), method, {}, session)
        with self.assertRaises(BridgeError):
            encode({"large": "x" * MAX_REQUEST}, MAX_REQUEST)
        for raw in (
            b'{"id":1,"id":2}\n',
            b'{"value":NaN}\n',
            b'{"value":1e999}\n',
            b"[" * 1500 + b"0" + b"]" * 1500 + b"\n",
            b"\xff\n",
            b"{}\n{}\n",
            b"x" * (MAX_REQUEST + 1),
        ):
            a, b = socket.socketpair()
            try:
                # Avoid assuming a platform-specific socket buffer size.
                sender = threading.Thread(target=a.sendall, args=(raw,))
                sender.start()
                with self.assertRaises(ValueError):
                    receive(b, MAX_REQUEST)
            finally:
                a.close()
                b.close()
                sender.join(timeout=1)
        calls = CallQueue(maximum=1)
        request = Request(new_id(), "get_project_state", {}, None)
        calls.submit(request)
        with self.assertRaisesRegex(BridgeError, "already accepted"):
            calls.submit(request)
        with self.assertRaisesRegex(BridgeError, "full"):
            calls.submit(Request(new_id(), "get_project_state", {}, None))
        calls.close()
        with self.assertRaisesRegex(BridgeError, "stopped"):
            calls.submit(Request(new_id(), "get_project_state", {}, None))

    def test_real_private_socket_reply_permissions_timeout_disconnect_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            endpoint = Path(directory) / "private" / "endpoint.json"
            calls = CallQueue()
            server = LocalServer(endpoint, calls)
            path = server.path
            try:
                self.assertEqual(endpoint.stat().st_mode & 0o777, 0o600)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
                self.assertEqual(read_endpoint(endpoint)["pid"], os.getpid())
                replies = []
                client = threading.Thread(
                    target=lambda: replies.append(
                        call_local(endpoint, "get_project_state", {})
                    )
                )
                client.start()
                until(lambda: not calls.pending.empty())
                owner = threading.get_ident()

                def fake_handler(request):
                    self.assertEqual(threading.get_ident(), owner)
                    return {
                        "document_session_id": new_id(),
                        "command": request.method,
                        "status": "ok",
                        "data": {"fixture_only": True},
                        "error": None,
                    }

                calls.drain(fake_handler)
                client.join(timeout=2)
                self.assertFalse(client.is_alive())
                self.assertEqual(replies[0]["status"], "ok")
                timed = call_local(endpoint, "get_project_state", {}, timeout_ms=100)
                self.assertEqual(timed["error"]["code"], "timeout_not_started")
                seen = []
                calls.drain(lambda request: seen.append(request))
                self.assertEqual(seen, [])
                connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                connection.connect(str(path))
                connection.sendall(
                    encode(
                        Request(new_id(), "get_project_state", {}, None).to_dict(),
                        MAX_REQUEST,
                    )
                )
                until(lambda: not calls.pending.empty())
                connection.close()
                until(lambda: not server.clients)
                calls.drain(lambda request: seen.append(request))
                self.assertEqual(seen, [])
                self.assertFalse(server.workers)
            finally:
                server.close()
            self.assertFalse(endpoint.exists())
            self.assertFalse(path.exists())
            self.assertFalse(path.parent.exists())
            self.assertFalse(server.thread.is_alive())

    def test_unknown_endpoint_and_unowned_permissions_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "endpoint.json"
            path.write_text(json.dumps({"version": 99}))
            path.chmod(0o600)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                LocalServer(path, CallQueue())
            self.assertEqual(path.read_bytes(), before)
            path.chmod(0o644)
            with self.assertRaisesRegex(BridgeError, "owner-only"):
                read_endpoint(path)

    def test_known_old_discovery_only_replaced_after_owner_is_dead(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private" / "endpoint.json"
            path.parent.mkdir(mode=0o700)
            path.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "server_id": new_id(),
                        "pid": os.getpid(),
                        "socket": "/tmp/old-awb/cad.sock",
                    }
                )
            )
            path.chmod(0o600)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                read_endpoint(path)
            with self.assertRaisesRegex(BridgeError, "live bridge"):
                LocalServer(path, CallQueue())
            self.assertEqual(path.read_bytes(), before)
            with patch(
                "aeroworkbench.adapters.local_bridge.os.kill",
                side_effect=ProcessLookupError,
            ):
                server = LocalServer(path, CallQueue())
            try:
                self.assertEqual(read_endpoint(path)["version"], 2)
            finally:
                server.close()


if __name__ == "__main__":
    unittest.main()
