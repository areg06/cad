"""Per-child CAD-only overrides; no persistent config/auth writes."""

import json
import os
import re
import subprocess
from pathlib import Path


def cad_only_config(
    root, endpoint, executable="codex", *, approve_tools=False, turn_context=None
):
    configured = os.environ.get("AWB_MCP_PYTHON")
    python = (
        Path(configured).expanduser() if configured else root / ".venv-mcp/bin/python"
    )
    if configured and (
        not python.is_absolute()
        or not python.is_file()
        or not os.access(python, os.X_OK)
    ):
        raise ValueError(
            "AWB_MCP_PYTHON must name an absolute executable Python with MCP2.3"
        )
    # app-server0.169 has no exec --ignore-user-config. An empty root map merges
    # inherited entries, so explicitly disable every discovered other server.
    result = subprocess.run(
        [str(executable), "mcp", "list", "--json"],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    entries = json.loads(result.stdout)
    if not isinstance(entries, list):
        raise ValueError("Unexpected installed MCP configuration list")
    values = {}
    for entry in entries:
        name = entry.get("name")
        if (
            not isinstance(name, str)
            or re.fullmatch(r"[A-Za-z0-9_-]{1,256}", name) is None
        ):
            raise ValueError("Cannot safely override this configured MCP server name")
        if name != "aeroworkbench":
            # Installed -c parses dotted paths, not TOML quoted key segments.
            values[f"mcp_servers.{name}.enabled"] = False
            # Some CLI-injected entries are absent from app-server's base
            # configuration. A disabled entry must still declare a transport.
            transport = entry.get("transport", {}).get("type")
            if transport == "stdio":
                values[f"mcp_servers.{name}.command"] = "/usr/bin/false"
            else:
                raise ValueError("Revalidate non-stdio inherited MCP isolation first")
    values.update(
        {
            "features.apps": False,
            "features.plugins": False,
            "features.memories": False,
            "features.shell_tool": False,
            "features.multi_agent_v2": False,
            "web_search": "disabled",
            "mcp_servers.aeroworkbench.enabled": True,
            "mcp_servers.aeroworkbench.command": str(python),
            "mcp_servers.aeroworkbench.args": [
                str(root / "integrations/mcp/server.py"),
                "--endpoint",
                str(endpoint),
            ],
            "mcp_servers.aeroworkbench.cwd": str(root),
            "mcp_servers.aeroworkbench.startup_timeout_sec": 10,
            "mcp_servers.aeroworkbench.tool_timeout_sec": 40,
        }
    )
    if approve_tools:
        # Only explicitly authorized generated-fixture runners select this.
        values["mcp_servers.aeroworkbench.default_tools_approval_mode"] = "approve"
    if turn_context is not None:
        values["mcp_servers.aeroworkbench.args"] += [
            "--turn-context",
            str(turn_context),
        ]
    return values
