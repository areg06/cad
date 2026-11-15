"""Host-independent scope/approval checks; synthetic, not manual/live proof."""

import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.codex.app_server import AppServerClient
from aeroworkbench.adapters.codex.approvals import approval_response
from aeroworkbench.adapters.codex.assistant import AssistantWorker
from aeroworkbench.adapters.codex.scope import TurnScope


class AssistantBoundaryTests(unittest.TestCase):
    def test_manual_revision_cannot_be_refreshed_into_existing_turn(self):
        scope = TurnScope("document-a", "revision-1")
        self.assertEqual(scope.check("document-a", "revision-1"), "")
        scope.advance("revision-2")  # successful edit on this turn's bridge
        self.assertEqual(scope.check("document-a", "revision-2"), "")
        self.assertTrue(scope.check("document-a", "manual-revision"))
        scope.advance("manual-revision")
        self.assertEqual(scope.revision_id, "revision-2")
        self.assertTrue(scope.check("document-a", "revision-2"))

    def test_document_switch_or_stop_latches_until_new_scope(self):
        scope = TurnScope("document-a", "r1")
        self.assertTrue(scope.check("document-b", "r1"))
        self.assertTrue(scope.check("document-a", "r1"))
        scope = TurnScope("document-a", "r1")
        scope.invalidate("User stopped")
        self.assertEqual(scope.check("document-a", "r1"), "User stopped")

    def test_one_time_approvals_preserve_installed_decisions(self):
        command = "item/commandExecution/requestApproval"
        self.assertEqual(approval_response(command, {}, False), {"decision": "decline"})
        self.assertEqual(approval_response(command, {}, True), {"decision": "accept"})
        with self.assertRaises(ValueError):
            approval_response(
                command, {"availableDecisions": ["decline", "cancel"]}, True
            )
        with self.assertRaises(ValueError):
            approval_response("unknown/requestApproval", {}, True)

    def test_permissions_grant_only_requested_scope_and_cancel_unsupported_form(self):
        method = "item/permissions/requestApproval"
        params = {"permissions": {"network": {"enabled": True}}}
        self.assertEqual(
            approval_response(method, params, False),
            {"permissions": {}, "scope": "turn"},
        )
        self.assertEqual(
            approval_response(method, params, True),
            {"permissions": params["permissions"], "scope": "turn"},
        )
        self.assertEqual(
            approval_response("mcpServer/elicitation/request", {}, False),
            {"action": "decline", "content": None},
        )
        with self.assertRaises(ValueError):
            approval_response("mcpServer/elicitation/request", {}, True)

    def test_application_can_retain_configured_policy_without_invented_overrides(self):
        client = AppServerClient()
        with patch.object(client, "request", return_value={}) as request:
            client.start_thread("listed-model", approval_policy=None, sandbox=None)
            params = request.call_args.args[1]
            self.assertNotIn("approvalPolicy", params)
            self.assertNotIn("sandbox", params)
            self.assertEqual(params["model"], "listed-model")

    def test_async_close_does_not_wait_for_a_pending_protocol_action(self):
        entered, release = threading.Event(), threading.Event()
        worker = AssistantWorker(Path("/synthetic"), None, "synthetic", None)
        try:

            def blocked(action, data):
                entered.set()
                release.wait(2)
                return {}

            with patch.object(worker, "_execute", side_effect=blocked):
                worker.submit("synthetic")
                self.assertTrue(entered.wait(1))
                worker.close()
                self.assertFalse(worker.closed.is_set())
                with self.assertRaises(ValueError):
                    worker.submit("synthetic")
                release.set()
                self.assertTrue(worker.closed.wait(2))
        finally:
            release.set()
            worker.close()
            worker.thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
