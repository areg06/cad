"""Real app-server protocol + CAD inspection acceptance, separate from fixtures."""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from check_codex_cli import native_frame, safe_message, wait_file  # noqa: E402

from aeroworkbench.adapters.codex.app_server import (  # noqa: E402
    AppServerClient,
    AppServerError,
)
from aeroworkbench.adapters.codex.configuration import cad_only_config  # noqa: E402
from aeroworkbench.adapters.local_bridge import call_local  # noqa: E402
from aeroworkbench.domain.model import WingParameters  # noqa: E402


def consume_turn(client, thread, text, report, *, interrupt=False):
    after = client.events.sequence
    initial = client.start_turn(thread, text)
    turn = initial["turn"]["id"]
    interrupt_sent = False
    deadline = time.monotonic() + 120
    counts = Counter()
    record = {"turn_id": turn, "tools": [], "delta_bytes": 0, "assistant_text": ""}
    report["turns"].append(record)
    while time.monotonic() < deadline:
        for sequence, event in client.events.since(after):
            after = sequence
            method = event.get("method")
            counts[method] += 1
            params = event.get("params") or {}
            if method == "transport/disconnected":
                raise ConnectionError("App-server disconnected during live turn")
            if method == "item/agentMessage/delta":
                record["delta_bytes"] += len(params.get("delta", "").encode())
                if interrupt and not interrupt_sent:
                    # A turn/start reply can precede actual worker activation.
                    # First streamed text proves this turn is running.
                    client.interrupt(thread, turn)
                    interrupt_sent = True
                    record["interrupt_after_first_delta"] = True
            if method == "item/completed":
                item = params.get("item", {})
                if item.get("type") == "agentMessage":
                    # Only these generated toy prompts are retained; no raw
                    # protocol/auth/history streams are written to disk.
                    record["assistant_text"] = safe_message(item.get("text", ""))
                elif item.get("type") == "mcpToolCall":
                    assert item.get("server") == "aeroworkbench"
                    frame = native_frame(item.get("result"))
                    record["tools"].append(
                        {
                            "server": item["server"],
                            "tool": item["tool"],
                            "status": item["status"],
                            "native_result": frame,
                        }
                    )
                    print("APP_SERVER_TOOL", item["tool"], flush=True)
                elif item.get("type") in (
                    "commandExecution",
                    "fileChange",
                    "webSearch",
                    "collabToolCall",
                ):
                    raise RuntimeError("Unexpected non-CAD execution tool")
            if method == "turn/completed" and params.get("turn", {}).get("id") == turn:
                record["status"] = params["turn"]["status"]
                record["event_counts"] = dict(counts)
                record["retained_event_bytes"] = client.events.bytes
                record["dropped_events"] = client.events.dropped
                expected = "interrupted" if interrupt else "completed"
                assert record["status"] == expected, record
                print("APP_SERVER_TURN", expected, flush=True)
                return record
        time.sleep(0.05)
    raise TimeoutError("Real app-server turn exceeded120 seconds")


def run_adapter(endpoint, workspace, report):
    state = call_local(endpoint, "get_project_state", {"expected_revision": None})
    assert state["status"] == "ok", state
    session = state["document_session_id"]
    created = call_local(
        endpoint,
        "create_wing",
        {
            "expected_revision": state["data"]["revision"]["id"],
            "parameters": WingParameters().to_dict(),
            "length_unit": "mm",
            "angle_unit": "deg",
            "discard_redo": False,
        },
        session,
    )
    assert created["status"] == "ok", created
    baseline = call_local(endpoint, "get_project_state", {"expected_revision": None})
    config = cad_only_config(ROOT, endpoint, approve_tools=True)
    report["scope"] = {
        "other_mcp_servers_explicitly_disabled": sum(
            key.startswith("mcp_servers.") and key.endswith(".enabled") and not value
            for key, value in config.items()
        ),
        "auth_or_global_configuration_written": False,
        "sandbox": "read-only",
        "transport": "stdio://",
        "credentials_copied": False,
    }
    client = AppServerClient(cwd=workspace, config=config)
    try:
        report["identity"] = client.start()
        models = client.models()["data"]
        available = {entry["model"] for entry in models}
        assert "gpt-6.1-sol" in available
        model = "gpt-6.1-sol"
        report["selected_model"] = model
        report["model_list_count"] = len(available)
        thread = client.start_thread(
            model,
            ephemeral=False,
            instructions="Use only aeroworkbench MCP tools when asked. "
            "No shell, files, web or other servers. No design edits.",
        )["thread"]["id"]
        report["thread_id"] = thread
        report["turns"] = []
        first = consume_turn(
            client,
            thread,
            "Remember the synthetic checkword AERO15. Reply exactly AERO15_READY. "
            "No tools for this turn.",
            report,
        )
        assert first["assistant_text"].strip() == "AERO15_READY", first
        assert first["delta_bytes"] > 0
        inspection = consume_turn(
            client,
            thread,
            "Use actual aeroworkbench get_project_state, then measure_object for "
            "the existing wing using returned session/revision/object IDs. "
            "Report measured dimensions in mm. Inspect only; no mutations.",
            report,
        )
        frames = [t["native_result"] for t in inspection["tools"]]
        measured = [f for f in frames if f and f["command"] == "measure_object"]
        assert measured and measured[-1]["status"] == "ok", inspection
        assert measured[-1]["host_gui_up"] and measured[-1]["host_main_thread"]
        assert abs(measured[-1]["data"]["dimensions"][1] - 1000) < 1e-5
        consume_turn(
            client,
            thread,
            "Write a very long numbered explanation of wing terminology. No tools.",
            report,
            interrupt=True,
        )
        try:
            client.request("aeroworkbench/nonexistent-method", {})
            raise AssertionError("Unknown method unexpectedly accepted")
        except AppServerError as exc:
            report["unknown_method_error_code"] = exc.code
        old_pid = client.connection.process.pid
        resumed = client.reconnect(thread)
        report["reconnect"] = {
            "new_child_pid": client.connection.process.pid,
            "prior_child_pid": old_pid,
            "same_thread": resumed["thread"]["id"] == thread,
        }
        assert report["reconnect"]["same_thread"]
        last = consume_turn(
            client,
            thread,
            "Reply only with the checkword I asked you to remember. No tools.",
            report,
        )
        assert last["assistant_text"].strip() == "AERO15", last
        final = call_local(endpoint, "get_project_state", {"expected_revision": None})
        assert final["status"] == "ok"
        assert final["data"] == baseline["data"], "Inspection changed project state"
        report["independent_final_state"] = final
        report["checks"] = [
            "actual initialized stdio app-server session and available model/list",
            "assistant delta stream and real native CAD tool item/results",
            "GUI-thread measured baseline span1000mm, no design mutation",
            "actual interrupted completion and structured unknown-method error",
            "new child resumes persisted thread and recalls synthetic checkword",
        ]
    finally:
        child = client.connection.process if client.connection else None
        client.stop()
        report["app_server_stopped"] = child is None or child.poll() is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    workspace = Path(tempfile.mkdtemp(prefix="awb-app15-", dir="/tmp"))
    spec = importlib.util.spec_from_file_location(
        "awb_profile", ROOT / "scripts/freecad_ui_profile.py"
    )
    profile = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    cfg = work / "host.user.cfg"
    cfg.write_bytes(
        profile.profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    report = {"status": "FAIL", "kind": "live app-server -> MCP -> native GUI CAD"}
    host = None
    try:
        env = dict(
            os.environ,
            PYTHONDONTWRITEBYTECODE="1",
            AWB_SOURCE_ROOT=str(ROOT),
            AWB_WORK_DIR=str(work),
            AWB_HARNESS_TIMEOUT="420",
        )
        with (work / "host.log").open("wb") as log:
            host = subprocess.Popen(
                [
                    str(args.host.resolve()),
                    "--user-cfg",
                    str(cfg),
                    "--system-cfg",
                    str(work / "host.system.cfg"),
                    str(ROOT / "tests/freecad/mcp_host.FCMacro"),
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            wait_file(work / "ready.json", host)
            info = json.loads((work / "ready.json").read_text())
            report["host_pid"] = info["host_pid"]
            run_adapter(Path(info["endpoint"]), workspace, report)
            (work / "finish").write_text("app-server acceptance complete")
            report["host_exit_code"] = host.wait(timeout=30)
        report["host"] = json.loads((work / "host-result.json").read_text())
        assert (
            report["host_exit_code"] == 0 and report["host"]["bridge_endpoint_removed"]
        )
        report["status"] = "PASS"
    except Exception:
        import traceback

        report["error"] = safe_message(traceback.format_exc())
        raise
    finally:
        if host is not None and host.poll() is None:
            (work / "finish").write_text("cleanup after app-server acceptance")
            try:
                host.wait(timeout=10)
            except subprocess.TimeoutExpired:
                host.terminate()
                host.wait(timeout=10)
        shutil.rmtree(workspace)
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(report, indent=2) + "\n")
        print("APP_SERVER_ACCEPTANCE", report["status"], flush=True)


if __name__ == "__main__":
    main()
