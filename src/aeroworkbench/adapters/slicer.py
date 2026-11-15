"""Bounded, local PrusaSlicer import checks. Never slice or contact a printer."""

import hashlib
import json
import math
import os
import selectors
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.domain.export_validation import check_mesh, parse_mesh
from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.validation import stable_id


def default_executable():
    return Path.home() / "Applications/PrusaSlicer-2.9.7.app/Contents/MacOS/PrusaSlicer"


def _run(arguments, cancel, timeout=30):
    if cancel.is_set():
        raise ValueError("Slicer check cancelled")
    process = subprocess.Popen(
        arguments,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    output = bytearray()
    started = time.monotonic()
    completed = False
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                if cancel.is_set():
                    raise ValueError("Slicer check cancelled")
                if time.monotonic() - started > timeout:
                    raise ValueError("Slicer check timed out")
                for key, _ in selector.select(0.1):
                    chunk = os.read(key.fd, 4096)
                    if not chunk:
                        selector.unregister(key.fd)
                    output.extend(chunk)
                    if len(output) > 65536:
                        raise ValueError("Slicer output exceeded64KiB")
        code = process.wait(timeout=2)
        if code != 0:
            raise ValueError(f"Slicer import failed with exit code {code}")
        completed = True
        return output.decode("utf-8", errors="replace")
    finally:
        if not completed:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
        process.stdout.close()


def verify_info(output, mesh_check):
    values = {
        key.strip(): value.strip()
        for line in output.splitlines()
        if "=" in line
        for key, value in [line.split("=", 1)]
    }
    if values.get("manifold") != "yes" or values.get("number_of_parts") != "1":
        raise ValueError("Slicer did not report one manifold part")
    try:
        sizes = [float(values[f"size_{axis}"]) for axis in "xyz"]
        volume = float(values["volume"])
    except (KeyError, ValueError):
        raise ValueError("Slicer did not report numeric dimensions/volume") from None
    expected = mesh_check.dimensions_mm
    expected_volume = sum(mesh_check.signed_volumes_mm3)
    if any(not math.isfinite(v) for v in (*sizes, volume)):
        raise ValueError("Non-finite slicer measurement")
    if any(abs(a - b) > 0.002 for a, b in zip(sizes, expected)):
        raise ValueError("Slicer dimensions differ from the exported mm mesh")
    if volume <= 0 or abs(volume - expected_volume) > max(
        0.002, abs(expected_volume) * 1e-5
    ):
        raise ValueError("Slicer volume differs from the exported mesh")
    return {"dimensions_mm": sizes, "volume_mm3": volume, "manifold": True}


def check_print_set(directory, executable=None, cancel=None):
    """Import each verified labelled part with an isolated temporary CLI profile."""
    directory = Path(directory)
    cancel = cancel or threading.Event()
    executable = Path(executable or default_executable())
    if not executable.is_file():
        raise ValueError(
            "PrusaSlicer executable is unavailable; select its installed path"
        )
    record = directory / "print-set.json"
    if directory.is_symlink() or record.is_symlink():
        raise ValueError("Print-set symlinks are unsupported")
    with record.open("rb") as source:
        manifest = decode_json(source.read(1024 * 1024 + 1).decode())
    if manifest.get("schema_version") != 1 or manifest.get("model_length_unit") != "mm":
        raise ValueError("Unsupported print-set manifest")
    stable_id(manifest["preparation_id"], "preparation id")
    parent = stable_id(manifest["parent_revision_id"], "parent revision")
    parts = manifest["parts"]
    if not isinstance(parts, list) or not 1 <= len(parts) <= 8:
        raise ValueError("Unsupported print-set inventory")
    results = []
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="awb-slicer-") as profile:
        version = _run([str(executable), "--datadir", profile, "--help"], cancel)
        version = version.splitlines()[0]
        if not version.startswith("PrusaSlicer-2.9.7 "):
            raise ValueError("This adapter requires verified PrusaSlicer2.9.7")
        for part in parts:
            name = part["filename"]
            if (
                not isinstance(name, str)
                or Path(name).name != name
                or not name.endswith(".3mf")
                or name.startswith(".")
            ):
                raise ValueError("Invalid print-part basename")
            path = directory / name
            if path.is_symlink() or part["parent_revision_id"] != parent:
                raise ValueError("Invalid print-part provenance")
            with path.open("rb") as source:
                raw = source.read(16 * 1024 * 1024 + 1)
            if (
                len(raw) != part["bytes"]
                or hashlib.sha256(raw).hexdigest() != part["sha256"]
            ):
                raise ValueError("Print part changed since preparation")
            mesh = check_mesh(parse_mesh(raw, "3mf"))
            if not mesh.passed:
                raise ValueError("Print mesh no longer passes digital checks")
            output = _run(
                [
                    str(executable),
                    "--datadir",
                    profile,
                    "--threads",
                    "1",
                    "--info",
                    str(path),
                ],
                cancel,
            )
            results.append(
                {
                    "filename": name,
                    "sha256": part["sha256"],
                    "slicer": verify_info(output, mesh),
                    "independent_mesh": asdict(mesh),
                }
            )
    report = {
        "schema_version": 1,
        "kind": "actual local slicer import; no slicing or printer commands",
        "slicer": str(executable),
        "observed_version": version,
        "preparation_id": manifest["preparation_id"],
        "parent_revision_id": parent,
        "status": "PASS",
        "physical_fit_status": "PENDING",
        "profile_isolated_and_removed": True,
        "elapsed_ms": (time.perf_counter() - started) * 1000,
        "parts": results,
    }
    (directory / "slicer-check.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
