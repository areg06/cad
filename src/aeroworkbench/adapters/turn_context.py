"""Private per-turn correlation, never a model-controlled tool argument."""

import json
import os
import stat
from pathlib import Path

from aeroworkbench.domain.manifest import decode_json
from aeroworkbench.domain.validation import fields, stable_id

from .sidecar import atomic_bytes


def write_turn_context(path, client_id):
    if client_id is not None:
        stable_id(client_id, "turn client id")
    atomic_bytes(Path(path), json.dumps({"client_id": client_id}).encode())


def read_turn_context(path):
    path = Path(path)
    info = path.lstat()
    if (
        path.is_symlink()
        or not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) & 0o077
        or info.st_size > 1024
    ):
        raise ValueError("Invalid private turn context")
    data = fields(decode_json(path.read_text()), ("client_id",), "turn context")
    return stable_id(data["client_id"], "turn client id")
