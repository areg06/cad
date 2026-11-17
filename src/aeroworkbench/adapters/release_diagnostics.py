"""Explicit diagnostics and JSON snapshot migration; no optional startup imports."""

import hashlib
import importlib.util
import os
import platform
import shutil
import sys
from dataclasses import replace
from pathlib import Path

from aeroworkbench import __version__
from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.model import Project


def runtime_diagnostics():
    report = {
        "package_version": __version__,
        "package_module_file": sys.modules["aeroworkbench"].__file__,
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "system": platform.system(),
        "host_target": "weekly2026.11.11 arm64;27.1.0dev/Python3.13.18/Qt6.11.3",
        "host": "not_observed_in_this_process",
        "external_executables_on_PATH": {
            name: shutil.which(name)
            for name in (
                "codex",
                "blender",
                "prusa-slicer",
                "xfoil",
                "vspaero",
                "SU2_CFD",
                "gmsh",
                "ccx",
            )
        },
        "optional_python_modules_discoverable": {
            name: importlib.util.find_spec(name) is not None
            for name in ("mcp", "numpy", "matplotlib")
        },
        "qualification": "Discoverability only; API/ABI/authentication unverified",
    }
    if "FreeCAD" in sys.modules:
        from PySide import QtCore

        app = sys.modules["FreeCAD"]
        report["host"] = {
            "freecad": list(app.Version()),
            "qt": QtCore.qVersion(),
            "user_data": app.getUserAppDataDir(),
            "gui_up": bool(app.GuiUp),
        }
        from .process_metrics import own_process_memory

        report["own_process_memory"] = own_process_memory()
    return report


def migrate_snapshot(source, destination):
    """Copy supported standalone JSON1->2; never modify native/sidecar pairs."""
    source, destination = Path(source), Path(destination)
    if source.is_symlink() or not source.is_file():
        raise ValueError("Regular standalone project snapshot required")
    with source.open("rb") as stream:
        raw = stream.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Project snapshot exceeds2MB")
    data = decode_json(raw.decode("utf-8"))
    project = Project.from_dict(data)
    migrated = replace(project, schema_version=2)
    out = migrated.to_json().encode()
    if source.read_bytes() != raw:
        raise ValueError("Source snapshot changed during migration")
    if destination.is_symlink():
        raise ValueError("Migration output link refused")
    with destination.open("xb") as stream:
        stream.write(out)
        stream.flush()
        os.fsync(stream.fileno())
    return {
        "from_schema": project.schema_version,
        "to_schema": 2,
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "output_sha256": hashlib.sha256(out).hexdigest(),
        "identities_preserved": project.id == migrated.id
        and project.geometry == migrated.geometry,
        "native_files_modified": False,
        "qualification": "Standalone JSON; native pairs need host Open/SaveAs",
    }
