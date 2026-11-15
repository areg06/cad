"""Bounded real Codex turn against the live CAD MCP; retain only CAD evidence."""

import argparse
import importlib.util
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.local_bridge import call_local  # noqa: E402


def native_frame(value):
    if isinstance(value, dict):
        if {"command", "status", "data", "error", "document_session_id"} <= set(value):
            return value
        for key in (
            "structuredContent",
            "structured_content",
            "result",
            "content",
            "text",
            "error",
        ):
            if key in value:
                result = native_frame(value[key])
                if result is not None:
                    return result
    elif isinstance(value, list):
        for item in value:
            result = native_frame(item)
            if result is not None:
                return result
    elif (
        isinstance(value, str)
        and len(value) < 1048576
        and value.lstrip().startswith("{")
    ):
        try:
            return native_frame(json.loads(value))
        except ValueError:
            pass
    return None


def safe_message(value):
    text = str(value)[:3000]
    text = re.sub(r"(?i)bearer\s+\S+", "Bearer [redacted]", text)
    text = re.sub(r"\bsk-[A-Za-z0-9_-]{12,}", "[redacted key]", text)
    text = re.sub(
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", "[redacted token]", text
    )
    text = re.sub(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[redacted email]", text
    )
    return text


def stream(pipe, target, label):
    try:
        for line in pipe:
            target.put((label, line))
    finally:
        target.put((label, None))


def wait_file(path, process):
    deadline = time.monotonic() + 30
    while not path.exists():
        if process.poll() is not None or time.monotonic() > deadline:
            raise RuntimeError("Native acceptance host did not become ready")
        time.sleep(0.05)


def run_cli(endpoint, workspace, report):
    guide = (ROOT / "docs/cad-tool-guide.md").read_text()
    prompt = (
        guide
        + """
Run ONLY this bounded acceptance task on the active generated empty project.
Use only aeroworkbench MCP CAD calls; no shell, files, web, other servers or agents.
Execute operations, not proposals. Do not ask for confirmation.
1. Inspect and create the default baseline wing with explicit mm/deg; measure it.
2. Increase total_span_mm to1200 mm; inspect selection/state and measure it.
3. Demonstrate three expected errors without changing geometry: measure missing
   UUID00000000-0000-4000-8000-000000000014; try total_span_mm with unit deg;
   try an edit using the pre-edit stale revision UUID. Check resulting state.
4. Undo ONLY the span edit (leave the created wing); measure the restored wing.
Use real stable IDs/session/revisions returned by tools. No other design changes.
Return compact JSON status plus measured baseline/edited/restored spans and
volumes, and observed rejection codes. If tools/policy/auth block you, report
the exact blocker and never claim the operations happened.
"""
    )
    args = [
        "codex",
        "-a",
        "never",
        "exec",
        "--ignore-user-config",
        "--ephemeral",
        "--json",
        "--sandbox",
        "read-only",
        "--skip-git-repo-check",
        "--cd",
        str(workspace),
        "--model",
        "gpt-6.1-sol",
    ]
    values = {
        "features.apps": False,
        "features.plugins": False,
        "features.memories": False,
        "features.shell_tool": False,
        "features.multi_agent_v2": False,
        "web_search": "disabled",
        "mcp_servers.aeroworkbench.command": str(ROOT / ".venv-mcp/bin/python"),
        "mcp_servers.aeroworkbench.args": [
            str(ROOT / "integrations/mcp/server.py"),
            "--endpoint",
            str(endpoint),
        ],
        "mcp_servers.aeroworkbench.cwd": str(ROOT),
        "mcp_servers.aeroworkbench.startup_timeout_sec": 10,
        "mcp_servers.aeroworkbench.tool_timeout_sec": 40,
        "mcp_servers.aeroworkbench.default_tools_approval_mode": "approve",
    }
    for key, value in values.items():
        args += ["-c", key + "=" + json.dumps(value)]
    args += ["-"]
    report["scoped_cli"] = {
        "ignore_user_config": True,
        "ephemeral": True,
        "sandbox": "read-only",
        "model": "gpt-6.1-sol",
        "auth_home_changed": False,
        "user_configuration_written": False,
        "cad_server": "aeroworkbench",
        "apps_plugins_shell_disabled": True,
    }
    messages = queue.Queue(maxsize=256)
    process = subprocess.Popen(
        args,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        cwd=workspace,
    )
    process.stdin.write(prompt)
    process.stdin.close()
    threads = [
        threading.Thread(
            target=stream, args=(process.stdout, messages, "stdout"), daemon=True
        ),
        threading.Thread(
            target=stream, args=(process.stderr, messages, "stderr"), daemon=True
        ),
    ]
    for thread in threads:
        thread.start()
    counts = Counter()
    finished = set()
    started = time.monotonic()
    report["tool_calls"] = []
    report["errors"] = []
    report["stderr_lines"] = 0
    try:
        while len(finished) < 2:
            if time.monotonic() - started > 240:
                raise TimeoutError("Codex CLI turn exceeded 240-second local limit")
            try:
                label, line = messages.get(timeout=0.5)
            except queue.Empty:
                continue
            if line is None:
                finished.add(label)
                continue
            if label == "stderr":
                report["stderr_lines"] += 1
                if line.lstrip().startswith("Error:"):
                    report["errors"].append(safe_message(line.strip()))
                continue
            try:
                event = json.loads(line)
            except ValueError:
                report.setdefault("non_json_stdout_lines", 0)
                report["non_json_stdout_lines"] += 1
                continue
            kind = event.get("type", "unknown")
            counts[kind] += 1
            if kind in ("thread.started", "turn.started", "turn.failed", "error"):
                print(json.dumps({"cli_event": kind}), flush=True)
            if kind in ("error", "turn.failed"):
                report["errors"].append(
                    safe_message(
                        event.get("error", event.get("message", "unknown CLI error"))
                    )
                )
            item = event.get("item", {})
            if kind == "item.completed" and item.get("type") == "mcp_tool_call":
                server = item.get("server")
                tool = item.get("tool")
                if server != "aeroworkbench":
                    raise RuntimeError("A non-CAD MCP server was used")
                frame = native_frame(item.get("result")) or native_frame(
                    item.get("error")
                )
                record = {
                    "server": server,
                    "tool": tool,
                    "native_result": frame,
                    "item_status": item.get("status"),
                }
                report["tool_calls"].append(record)
                print(
                    json.dumps(
                        {
                            "tool": tool,
                            "status": frame.get("status")
                            if frame
                            else item.get("status"),
                        }
                    ),
                    flush=True,
                )
            elif kind == "item.completed" and item.get("type") == "agent_message":
                try:
                    final = json.loads(item.get("text", ""))
                    if isinstance(final, dict):
                        report["agent_report"] = final
                except ValueError:
                    report["agent_final_text_present"] = True
            elif kind == "item.completed" and item.get("type") in (
                "command_execution",
                "web_search",
            ):
                raise RuntimeError("CLI used a prohibited non-CAD execution tool")
        report["cli_exit_code"] = process.wait(timeout=10)
        report["event_counts"] = dict(counts)
        assert report["cli_exit_code"] == 0, report["errors"]
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        for thread in threads:
            thread.join(timeout=2)


def verify(report, endpoint):
    calls = report["tool_calls"]
    frames = [c["native_result"] for c in calls if c["native_result"] is not None]
    assert {"create_wing", "set_parameter", "measure_object", "undo_transaction"} <= {
        c["tool"] for c in calls
    }
    measurements = [
        f["data"]
        for f in frames
        if f["command"] == "measure_object" and f["status"] == "ok"
    ]
    spans = [m["dimensions"][1] for m in measurements]
    assert (
        len(spans) >= 3
        and abs(spans[0] - 1000) < 1e-5
        and any(abs(s - 1200) < 1e-5 for s in spans[1:-1])
        and abs(spans[-1] - 1000) < 1e-5
    ), spans
    codes = {f["error"]["code"] for f in frames if f["status"] == "error"}
    assert {"missing_object", "invalid_request", "stale_revision"} <= codes, codes
    assert all(f["host_main_thread"] and f["host_gui_up"] for f in frames)
    independent = call_local(endpoint, "get_project_state", {"expected_revision": None})
    assert independent["status"] == "ok", independent
    assert len(independent["data"]["components"]) == 1
    assert independent["data"]["components"][0]["parameters"]["total_span_mm"] == 1000
    assert independent["data"]["revision"]["number"] == 1
    report["independent_final_state"] = independent
    report["measured_spans_mm"] = spans
    report["observed_rejection_codes"] = sorted(codes)
    report["checks"] = [
        "real Codex MCP calls executed; assistant text is not CAD evidence",
        "baseline measured, span1200 measured, Undo restored and measured1000",
        "unknown object/unit mismatch/stale revision rejected",
        "independent native state confirms one baseline wing at restored revision1",
        "scoped ephemeral config with existing auth and no configuration write",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    workspace = Path(tempfile.mkdtemp(prefix="awb-cli14-", dir="/tmp"))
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
    report = {
        "status": "FAIL",
        "kind": "real Codex CLI -> project MCP -> actual GUI CAD",
        "checks": [],
    }
    host = None
    try:
        env = dict(
            os.environ,
            PYTHONDONTWRITEBYTECODE="1",
            AWB_SOURCE_ROOT=str(ROOT),
            AWB_WORK_DIR=str(work),
            AWB_HARNESS_TIMEOUT="330",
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
            endpoint = Path(info["endpoint"])
            run_cli(endpoint, workspace, report)
            verify(report, endpoint)
            (work / "finish").write_text("Codex client complete")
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
            (work / "finish").write_text("cleanup after CLI result")
            try:
                host.wait(timeout=10)
            except subprocess.TimeoutExpired:
                host.terminate()
                host.wait(timeout=10)
        shutil.rmtree(workspace)
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(report, indent=2) + "\n")
        print("CODEX_CLI_ACCEPTANCE", report["status"], flush=True)


if __name__ == "__main__":
    main()
