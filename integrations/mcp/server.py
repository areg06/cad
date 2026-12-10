"""External MCP 2.3 stdio adapter. Never imports FreeCAD or executes Python input."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path
from typing import Annotated, Literal

import anyio
from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench import __version__  # noqa: E402
from aeroworkbench.adapters.local_bridge import (  # noqa: E402
    PROTOCOL_VERSION,
    call_local,
    error_result,
)
from aeroworkbench.adapters.turn_context import read_turn_context  # noqa: E402

UUID = Annotated[
    str,
    Field(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
        min_length=36,
        max_length=36,
    ),
]
Timeout = Annotated[int, Field(ge=100, le=30000, strict=True)]
Boolean = Annotated[bool, Field(strict=True)]
Parameter = Literal[
    "total_span_mm",
    "root_chord_mm",
    "tip_chord_mm",
    "sweep_deg",
    "dihedral_deg",
    "twist_deg",
    "length_mm",
    "fan_diameter_mm",
    "shell_sweep_deg",
]
Finite = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class WingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    total_span_mm: float = Field(default=1000, ge=1, le=100000)
    root_chord_mm: float = Field(default=200, ge=1, le=100000)
    tip_chord_mm: float = Field(default=120, ge=1, le=100000)
    sweep_deg: float = Field(default=0, ge=-60, le=60)
    dihedral_deg: float = Field(default=0, ge=-45, le=45)
    twist_deg: float = Field(default=0, ge=-30, le=30)
    airfoil: Literal["0012"] = "0012"


class ExportInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    linear_deflection_mm: float = Field(default=0.1, ge=0.01, le=5)
    angular_deflection_deg: float = Field(default=10, ge=1, le=60)
    stl_encoding: Literal["binary", "ascii"] = "binary"
    step_file_unit: Literal["mm", "inch"] = "mm"


class EngineInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    length_mm: float = Field(default=2599.7 / 0.89, ge=2000, le=3000)
    fan_diameter_mm: float = Field(default=68.3 * 25.4, ge=1300, le=1800)
    shell_sweep_deg: float = Field(default=270, ge=180, le=360)


def build_server(endpoint, turn_context=None):
    server = MCPServer(
        "AeroWorkbench",
        version=__version__,
        log_level="CRITICAL",
        instructions=(
            "Inspect get_project_state first. Use its live document_session_id and "
            "geometry revision UUID for subsequent calls. Lengths are mm; angles deg. "
            "Refresh after stale/session/timeout errors; do not retry a mutation "
            "with unknown outcome. One CAD operation runs at a time. Exports are local "
            "digital files with no manufacturing qualification. No arbitrary code tool."
        ),
    )

    def annotation(read_only, destructive=False):
        return ToolAnnotations(
            read_only_hint=read_only,
            destructive_hint=destructive,
            idempotent_hint=read_only,
            open_world_hint=False,
        )

    async def invoke(method, arguments, session_id, timeout_ms):
        client_id = None
        if turn_context is not None:
            try:
                # Capture before awaiting the worker; delayed old calls keep
                # their original turn correlation rather than a future value.
                client_id = read_turn_context(turn_context)
            except (ValueError, OSError):
                value = {
                    "version": PROTOCOL_VERSION,
                    "request_id": None,
                    "document_session_id": None,
                    **error_result(method, "turn_inactive", "No active assistant turn"),
                }
                return CallToolResult(
                    content=[TextContent(type="text", text=json.dumps(value))],
                    structured_content=value,
                    is_error=True,
                )
        try:
            value = await anyio.to_thread.run_sync(
                partial(
                    call_local,
                    endpoint,
                    method,
                    arguments,
                    session_id,
                    timeout_ms,
                    client_id=client_id,
                )
            )
        except ValueError:
            value = {
                "version": PROTOCOL_VERSION,
                "request_id": None,
                "document_session_id": None,
                **error_result(
                    method, "invalid_request", "Invalid bounded command input"
                ),
            }
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(value, allow_nan=False))],
            structured_content=value,
            is_error=value["status"] != "ok",
        )

    @server.tool(annotations=annotation(True))
    async def get_project_state(
        expected_revision: UUID | None = None,
        document_session_id: UUID | None = None,
        timeout_ms: Timeout = 10000,
    ) -> CallToolResult:
        """Inspect project, parameters, units and live document session."""
        return await invoke(
            "get_project_state",
            {"expected_revision": expected_revision},
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(True))
    async def inspect_selection(
        document_session_id: UUID, expected_revision: UUID, timeout_ms: Timeout = 10000
    ) -> CallToolResult:
        """Read actual current GUI selection, with a session and revision guard."""
        return await invoke(
            "inspect_selection",
            {"expected_revision": expected_revision},
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(False))
    async def create_wing(
        document_session_id: UUID,
        expected_revision: UUID,
        parameters: WingInput,
        length_unit: Literal["mm"],
        angle_unit: Literal["deg"],
        discard_redo: Boolean = False,
        timeout_ms: Timeout = 10000,
    ) -> CallToolResult:
        """Create a validated NACA0012 wing; span is full span. Native Undo enabled."""
        return await invoke(
            "create_wing",
            {
                "expected_revision": expected_revision,
                "parameters": parameters.model_dump(),
                "length_unit": length_unit,
                "angle_unit": angle_unit,
                "discard_redo": discard_redo,
            },
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(False))
    async def create_engine_schematic(
        document_session_id: UUID,
        expected_revision: UUID,
        parameters: EngineInput,
        length_unit: Literal["mm"],
        angle_unit: Literal["deg"],
        engine_family: Literal["CFM56-5B"] = "CFM56-5B",
        discard_redo: Boolean = False,
        timeout_ms: Timeout = 30000,
    ) -> CallToolResult:
        """Create an editable A320ceo CFM56-5B schematic cutaway.

        Uses36fan instances,4/9compressor and1/4turbine stages. Native profiles
        and linked blades are estimates, not production geometry. length_mm is
        the master span, NOT the published2599.7mm flange separation. No
        operating/manufacturing qualification.
        """
        return await invoke(
            "create_engine_schematic",
            {
                "expected_revision": expected_revision,
                "parameters": parameters.model_dump(),
                "engine_family": engine_family,
                "length_unit": length_unit,
                "angle_unit": angle_unit,
                "discard_redo": discard_redo,
            },
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(False))
    async def clone_engine_schematic(
        document_session_id: UUID,
        expected_revision: UUID,
        object_id: UUID,
        discard_redo: Boolean = False,
        timeout_ms: Timeout = 30000,
    ) -> CallToolResult:
        """Make an independently editable copy of one managed CFM56-5B schematic.

        Uses the same CAD origin: isolate or hide the source to inspect the
        overlapping copy. Source parameters/features are not shared.
        """
        return await invoke(
            "clone_engine_schematic",
            {
                "expected_revision": expected_revision,
                "object_id": object_id,
                "discard_redo": discard_redo,
            },
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(False))
    async def set_parameter(
        document_session_id: UUID,
        expected_revision: UUID,
        object_id: UUID,
        parameter: Parameter,
        value: Finite,
        unit: Literal["mm", "deg"],
        discard_redo: Boolean = False,
        timeout_ms: Timeout = 30000,
    ) -> CallToolResult:
        """Set a managed wing or engine parameter with validation and native Undo.

        Engine fields: length_mm, fan_diameter_mm, shell_sweep_deg. Engine
        length_mm is an estimated master span, not flange separation.
        """
        return await invoke(
            "set_parameter",
            {
                "expected_revision": expected_revision,
                "object_id": object_id,
                "parameter": parameter,
                "value": value,
                "unit": unit,
                "discard_redo": discard_redo,
            },
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(True))
    async def measure_object(
        document_session_id: UUID,
        expected_revision: UUID,
        object_id: UUID,
        timeout_ms: Timeout = 10000,
    ) -> CallToolResult:
        """Measure actual native geometric bounds and enclosed volume in mm/mm^3."""
        return await invoke(
            "measure_object",
            {"expected_revision": expected_revision, "object_id": object_id},
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(True))
    async def validate_geometry(
        document_session_id: UUID,
        expected_revision: UUID,
        object_id: UUID,
        allow_open_surface: Boolean = False,
        timeout_ms: Timeout = 10000,
    ) -> CallToolResult:
        """Check native geometry; closed solids required by default."""
        return await invoke(
            "validate_geometry",
            {
                "expected_revision": expected_revision,
                "object_id": object_id,
                "allow_open_surface": allow_open_surface,
            },
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(False))
    async def export_part(
        document_session_id: UUID,
        expected_revision: UUID,
        object_id: UUID,
        format: Literal["step", "stl", "3mf"],
        length_unit: Literal["mm"],
        settings: ExportInput | None = None,
        timeout_ms: Timeout = 10000,
    ) -> CallToolResult:
        """Verified local STEP/STL/3MF with settings; no arbitrary output path."""
        return await invoke(
            "export_part",
            {
                "expected_revision": expected_revision,
                "object_id": object_id,
                "format": format,
                "length_unit": length_unit,
                "settings": settings.model_dump() if settings is not None else None,
            },
            document_session_id,
            timeout_ms,
        )

    @server.tool(annotations=annotation(False, True))
    async def undo_transaction(
        document_session_id: UUID, expected_revision: UUID, timeout_ms: Timeout = 30000
    ) -> CallToolResult:
        """Undo one managed geometry transaction, guarded by live revision."""
        return await invoke(
            "undo_transaction",
            {"expected_revision": expected_revision},
            document_session_id,
            timeout_ms,
        )

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", type=Path, required=True)
    parser.add_argument("--turn-context", type=Path)
    args = parser.parse_args()
    build_server(args.endpoint, args.turn_context).run(transport="stdio")


if __name__ == "__main__":
    main()
