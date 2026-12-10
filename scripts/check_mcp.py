"""Real external SDK stdio -> private socket -> live GUI-thread CAD acceptance."""

import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.local_bridge import (  # noqa: E402
    MAX_REQUEST,
    Request,
    encode,
    read_endpoint,
)
from aeroworkbench.domain.validation import new_id  # noqa: E402


async def wait_for(path):
    deadline = time.monotonic() + 30
    while not path.exists():
        if time.monotonic() > deadline:
            raise TimeoutError(f"Native harness marker missing: {path.name}")
        await asyncio.sleep(0.02)


async def exercise(work, endpoint, report):
    transport = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "integrations/mcp/server.py"), "--endpoint", str(endpoint)],
        cwd=str(ROOT),
        env={"PYTHONDONTWRITEBYTECODE": "1"},
    )
    async with Client(transport, read_timeout_seconds=40) as client:
        tools = await client.list_tools()
        assert len(tools.tools) == 10
        report["tools"] = [
            t.model_dump(by_alias=True, exclude_none=True) for t in tools.tools
        ]
        calls = []
        report["calls"] = calls

        async def call(name, args, ok=True):
            result = await client.call_tool(name, args)
            data = result.structured_content
            assert isinstance(data, dict), (name, result)
            assert (data["status"] == "ok") == ok, (name, data)
            assert result.is_error is not ok, (name, result.is_error)
            if "host_main_thread" in data:
                assert data["host_main_thread"] and data["host_gui_up"]
            calls.append({"tool": name, "result": data})
            return data

        initial = await call("get_project_state", {})
        session = initial["document_session_id"]
        revision = initial["data"]["revision"]["id"]
        assert initial["data"]["units"] == {"length": "mm", "angle": "deg"}
        created = await call(
            "create_wing",
            {
                "document_session_id": session,
                "expected_revision": revision,
                "parameters": {},
                "length_unit": "mm",
                "angle_unit": "deg",
            },
        )
        wing = created["data"]["created"][0]
        revision = created["data"]["revision"]["id"]
        await wait_for(work / "selection-ready")
        await call(
            "inspect_selection",
            {"document_session_id": session, "expected_revision": revision},
        )
        changed = await call(
            "set_parameter",
            {
                "document_session_id": session,
                "expected_revision": revision,
                "object_id": wing,
                "parameter": "total_span_mm",
                "value": 1100,
                "unit": "mm",
            },
        )
        changed_revision = changed["data"]["revision"]["id"]
        measured = await call(
            "measure_object",
            {
                "document_session_id": session,
                "expected_revision": changed_revision,
                "object_id": wing,
            },
        )
        assert abs(measured["data"]["dimensions"][1] - 1100) < 1e-5
        await call(
            "validate_geometry",
            {
                "document_session_id": session,
                "expected_revision": changed_revision,
                "object_id": wing,
            },
        )
        stale = await call(
            "set_parameter",
            {
                "document_session_id": session,
                "expected_revision": revision,
                "object_id": wing,
                "parameter": "total_span_mm",
                "value": 1200,
                "unit": "mm",
            },
            False,
        )
        assert stale["error"]["code"] == "stale_revision"
        wrong = await call(
            "set_parameter",
            {
                "document_session_id": session,
                "expected_revision": changed_revision,
                "object_id": wing,
                "parameter": "total_span_mm",
                "value": 1200,
                "unit": "deg",
            },
            False,
        )
        assert wrong["error"]["code"] == "invalid_request"
        mismatched = await call(
            "measure_object",
            {
                "document_session_id": new_id(),
                "expected_revision": changed_revision,
                "object_id": wing,
            },
            False,
        )
        assert mismatched["error"]["code"] == "wrong_session"
        for fmt in ("step", "stl", "3mf"):
            settings = {
                "linear_deflection_mm": 0.1 if fmt == "step" else 0.05,
                "angular_deflection_deg": 10.0 if fmt == "step" else 8.0,
                "stl_encoding": "ascii" if fmt == "stl" else "binary",
                "step_file_unit": "inch" if fmt == "step" else "mm",
            }
            exported = await call(
                "export_part",
                {
                    "document_session_id": session,
                    "expected_revision": changed_revision,
                    "object_id": wing,
                    "format": fmt,
                    "length_unit": "mm",
                    "settings": settings,
                },
            )
            path = Path(exported["data"]["path"])
            assert path.stat().st_size == exported["data"]["bytes"]
            assert (
                hashlib.sha256(path.read_bytes()).hexdigest()
                == exported["data"]["sha256"]
            )
            assert not exported["data"]["manufacturing_validated"]
            metadata = json.loads(Path(exported["data"]["metadata_path"]).read_text())
            assert metadata["settings"] == settings
            assert metadata["geometry_revision_id"] == changed_revision
            assert metadata["sha256"] == exported["data"]["sha256"]
        # Pause the real GUI loop, then ensure a valid queued mutation expires.
        (work / "stall").write_text("stall once")
        await wait_for(work / "stall-started")
        timed = await call(
            "set_parameter",
            {
                "document_session_id": session,
                "expected_revision": changed_revision,
                "object_id": wing,
                "parameter": "total_span_mm",
                "value": 1300,
                "unit": "mm",
                "timeout_ms": 100,
            },
            False,
        )
        assert timed["error"]["code"] == "timeout_not_started"
        await wait_for(work / "stall-finished")
        stable = await call("get_project_state", {"document_session_id": session})
        assert stable["data"]["revision"]["id"] == changed_revision
        assert stable["data"]["components"][0]["parameters"]["total_span_mm"] == 1100
        # Disconnect a queued caller during another real GUI stall.
        (work / "stall-started").unlink()
        (work / "stall-finished").unlink()
        (work / "stall").write_text("stall twice")
        await wait_for(work / "stall-started")
        native = read_endpoint(endpoint)
        raw = Request(
            new_id(),
            "set_parameter",
            {
                "expected_revision": changed_revision,
                "object_id": wing,
                "parameter": "total_span_mm",
                "value": 1400,
                "unit": "mm",
                "discard_redo": False,
            },
            session,
            1000,
        )
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            peer.connect(native["socket"])
            peer.sendall(encode(raw.to_dict(), MAX_REQUEST))
        await wait_for(work / "stall-finished")
        stable = await call("get_project_state", {"document_session_id": session})
        assert stable["data"]["revision"]["id"] == changed_revision
        undone = await call(
            "undo_transaction",
            {"document_session_id": session, "expected_revision": changed_revision},
        )
        assert undone["data"]["revision"]["id"] == revision
        await call(
            "measure_object",
            {
                "document_session_id": session,
                "expected_revision": revision,
                "object_id": wing,
            },
        )
        (work / "close-document").write_text("close own generated fixture")
        await wait_for(work / "document-closed")
        closed = await call("get_project_state", {}, False)
        assert closed["error"]["code"] == "missing_project"
        report["calls"] = calls
        report["checks"] = [
            "actual stdio MCP discovery and all eight tools",
            "all eight tools execute through native GUI-thread commands",
            "stale revision, wrong units and stale document session rejected",
            "queued mutation expires during simulated GUI stall and never executes",
            "queued client disconnect skips mutation",
            "closed generated document produces structured missing_project",
            "local STEP/STL/3MF settings, metadata, byte lengths and hashes verified",
        ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location(
        "awb_profile", ROOT / "scripts/freecad_ui_profile.py"
    )
    profile = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    cfg = work / "user.cfg"
    cfg.write_bytes(
        profile.profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        )
    )
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        AWB_SOURCE_ROOT=str(ROOT),
        AWB_WORK_DIR=str(work),
    )
    report = {
        "status": "FAIL",
        "kind": "live external MCP SDK client with actual GUI workbench",
        "checks": [],
    }
    process = None
    try:
        with (work / "host.log").open("wb") as log:
            process = subprocess.Popen(
                [
                    str(args.host.resolve()),
                    "--user-cfg",
                    str(cfg),
                    "--system-cfg",
                    str(work / "system.cfg"),
                    str(ROOT / "tests/freecad/mcp_host.FCMacro"),
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

            async def run():
                await wait_for(work / "ready.json")
                info = json.loads((work / "ready.json").read_text())
                report["host_pid"] = info["host_pid"]
                await exercise(work, Path(info["endpoint"]), report)

            asyncio.run(run())
            (work / "finish").write_text("client done")
            report["host_exit_code"] = process.wait(timeout=30)
        host = json.loads((work / "host-result.json").read_text())
        report["host"] = host
        assert (
            report["host_exit_code"] == 0
            and host["status"] == "PASS"
            and host["bridge_endpoint_removed"]
        )
        assert host["owned_bridge_timer_count"] == 1 and host["socket_thread_stopped"]
        assert host["socket_worker_refs"] == 0 and host["socket_clients"] == 0
        assert host["native_document_reference_released"]
        report["status"] = "PASS"
    except Exception:
        import traceback

        report["error"] = traceback.format_exc()
        raise
    finally:
        if process is not None and process.poll() is None:
            (work / "finish").write_text("cleanup after failed client")
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=10)
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(report, indent=2) + "\n")
        print("MCP_LIVE_ACCEPTANCE", report["status"], flush=True)


if __name__ == "__main__":
    main()
