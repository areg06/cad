"""One owned CPU render worker for verified glTF scenes; no FreeCAD/Qt access."""

import hashlib
import json
import struct
import threading
import time
from pathlib import Path

from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.validation import stable_id

from .owned_process import run_owned
from .render_cache import FILES, KIND, MAX_JOB_BYTES, prune

_RENDER = threading.Lock()


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def default_executable():
    return Path.home() / "Applications/Blender-4.5.16.app/Contents/MacOS/Blender"


def render_job(directory, executable=None, cancel=None):
    executable = Path(executable or default_executable())
    if not executable.is_file():
        raise ValueError(
            f"Blender dependency unavailable at {executable}; no render created"
        )
    cancel = cancel or threading.Event()
    directory = Path(directory)
    stable_id(directory.name, "render job")
    record_path = directory / "scene.json"
    if (
        directory.is_symlink()
        or record_path.is_symlink()
        or (directory / "scene.glb").is_symlink()
    ):
        raise ValueError("Render cache symlinks are unsupported")
    with record_path.open("rb") as source:
        record = decode_json(source.read(2_000_001).decode())
    if (
        record.get("kind") != KIND
        or record.get("schema_version") != 1
        or record.get("job_id") != directory.name
    ):
        raise ValueError("Unsupported derived render record")
    with (directory / "scene.glb").open("rb") as source:
        glb = source.read(16 * 1024 * 1024 + 1)
    if (
        len(glb) > 16 * 1024 * 1024
        or hashlib.sha256(glb).hexdigest() != record["glb_sha256"]
    ):
        raise ValueError("Render scene changed after export")
    if not _RENDER.acquire(blocking=False):
        raise ValueError("One render worker is already running")
    started = time.perf_counter()
    try:
        for filename in (
            "preview.png",
            "render-result.json",
            "render-phase.json",
            "worker-result.json",
            "worker.log",
        ):
            path = directory / filename
            if path.is_symlink():
                raise ValueError("Render output symlink refused")
            if path.exists():
                path.unlink()
        script = Path(__file__).with_name("resources") / "blender_still.py"
        log = run_owned(
            [
                str(executable),
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--threads",
                "1",
                "--python-exit-code",
                "1",
                "--python",
                str(script),
                "--",
                str(directory),
            ],
            cancel,
            timeout=180,
            name="Blender",
        )
        (directory / "worker.log").write_text(log)
        result_path = directory / "render-result.json"
        with result_path.open("rb") as source:
            result = decode_json(source.read(2_000_001).decode())
        if (
            result.get("status") != "PASS"
            or result.get("geometry_revision_id") != record["geometry_revision_id"]
        ):
            raise ValueError("Blender did not confirm the source geometry revision")
        path = directory / "preview.png"
        with path.open("rb") as source:
            raw = source.read(8 * 1024 * 1024 + 1)
        if not 5000 <= len(raw) <= 8 * 1024 * 1024 or raw[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("Blender output is not a bounded PNG image")
        dimensions = struct.unpack_from(">II", raw, 16)
        if dimensions != (record["settings"]["width"], record["settings"]["height"]):
            raise ValueError("Blender output dimensions differ from the saved settings")
        if hashlib.sha256(raw).hexdigest() != result["png_sha256"]:
            raise ValueError("Rendered image differs from its receipt")
        if (directory / "studio.blend").stat().st_size > MAX_JOB_BYTES:
            raise ValueError("Derived Blender scene exceeds32MiB")
        result.update(
            worker_elapsed_ms=(time.perf_counter() - started) * 1000,
            directory=str(directory),
            image_path=str(path),
            blend_path=str(directory / "studio.blend"),
            blender_script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
            blend_sha256=_digest(directory / "studio.blend"),
        )
        (directory / "worker-result.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )
        if (
            sum(
                (directory / name).stat().st_size
                for name in FILES
                if (directory / name).is_file()
            )
            > MAX_JOB_BYTES
        ):
            raise ValueError("Derived render exceeds32MiB job bound")
        prune(directory.parent, current=directory)
        return result
    except Exception as exc:
        if getattr(exc, "output", None):
            (directory / "worker.log").write_text(exc.output)
        path = directory / "preview.png"
        if path.is_file() and not path.is_symlink():
            path.unlink()
        path = directory / "worker-result.json"
        if path.is_file() and not path.is_symlink():
            path.unlink()
        raise
    finally:
        _RENDER.release()
