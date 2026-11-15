"""Bounded retention for identified derived render directories only."""

import json
import shutil
from pathlib import Path

from aeroworkbench.domain.validation import stable_id

KIND = "AeroWorkbench derived render"
MAX_JOB_BYTES = 32 * 1024 * 1024
MAX_CACHE_BYTES = 64 * 1024 * 1024
FILES = {
    "scene.json",
    "scene.glb",
    "preview.png",
    "studio.blend",
    "studio.blend1",
    "render-result.json",
    "render-phase.json",
    "worker-result.json",
    "worker.log",
}


def prune(root, current=None):
    root = Path(root)
    entries = []
    for directory in root.iterdir():
        try:
            if directory.is_symlink() or not directory.is_dir():
                continue
            stable_id(directory.name, "render cache id")
            path = directory / "scene.json"
            if path.is_symlink() or path.stat().st_size > 2_000_000:
                continue
            record = json.loads(path.read_text())
            if record.get("kind") != KIND or record.get("job_id") != directory.name:
                continue
            files = list(directory.iterdir())
            if any(
                p.is_symlink() or not p.is_file() or p.name not in FILES for p in files
            ):
                continue
            size = sum(p.stat().st_size for p in files if p.is_file())
            entries.append((directory, size, path.stat().st_mtime_ns))
        except (OSError, ValueError):
            continue
    entries.sort(key=lambda entry: (entry[0] == current, entry[2]), reverse=True)
    total = sum(entry[1] for entry in entries)
    for index, (directory, size, _) in enumerate(entries):
        if directory == current:
            if size > MAX_JOB_BYTES:
                raise ValueError("Derived render exceeds32MiB job bound")
            continue
        if index >= 2 or total > MAX_CACHE_BYTES:
            shutil.rmtree(directory)
            total -= size
    if total > MAX_CACHE_BYTES:
        raise ValueError("Derived render cache exceeds64MiB")
