"""Bounded process-local runtime state; holds no host documents or meshes."""

import json
from collections import OrderedDict
from dataclasses import fields as data_fields
from pathlib import Path

from aeroworkbench.domain.manifest import MAX_BYTES, decode_json
from aeroworkbench.domain.validation import UnsupportedSchema, ValidationError, fields
from aeroworkbench.workers.resources import Admission, RuntimePolicy, TessellationCache

from .bounded_logs import BoundedLog
from .recovery_store import RecoveryStore
from .sidecar import atomic_bytes


class RuntimeSession:
    def __init__(self, root, policy=None):
        self.root = Path(root)
        if policy is None:
            config = self.root / "runtime.json"
            if config.is_file():
                with config.open("rb") as source:
                    raw = source.read(MAX_BYTES + 1)
                data = decode_json(raw.decode("utf-8"))
                if isinstance(data, dict) and data.get("schema_version") != 1:
                    raise UnsupportedSchema("Unsupported runtime-settings schema")
                data = fields(data, ("schema_version", "policy"), "runtime settings")
                if type(data["schema_version"]) is not int:
                    raise ValidationError("Runtime-settings schema must be an integer")
                policy = RuntimePolicy(
                    **fields(
                        data["policy"],
                        (f.name for f in data_fields(RuntimePolicy)),
                        "runtime policy",
                    )
                )
            else:
                policy = RuntimePolicy()
        self.policy = policy
        self.admission = Admission(policy)
        self.cache = TessellationCache(policy.cache_entries, policy.cache_bytes)
        self.recovery = RecoveryStore(
            self.root / "recovery", policy.recovery_keep, policy.max_checkpoint_bytes
        )
        self.log = BoundedLog(self.root / "logs", policy.log_bytes, policy.log_backups)
        self.last_checkpoints = OrderedDict()
        self._jobs = None
        self._jobs_quit_connected = False
        self.analysis_context_error = None

    def start_jobs(self, worker_python, geometry=None):
        from aeroworkbench.workers.manager import JobManager

        from .process_metrics import admission_bytes, own_process_memory

        if self._jobs is None or self._jobs.store.closed:
            self._jobs = JobManager(
                self.root / "analysis-jobs",
                worker_python=worker_python,
                admission=self.admission,
                current_bytes=lambda: admission_bytes(own_process_memory()),
                autostart=False,
            )
        if geometry is not None:
            self._jobs.note_geometry(geometry)
        self._jobs.start()
        return self._jobs

    def close_jobs(self):
        if self._jobs is not None:
            self._jobs.close()
            self._jobs = None

    def note_checkpoint(self, project_id, fingerprint, path):
        self.last_checkpoints[project_id] = (fingerprint, str(path))
        self.last_checkpoints.move_to_end(project_id)
        while len(self.last_checkpoints) > 16:
            self.last_checkpoints.popitem(last=False)

    def needs_checkpoint(self, project_id, fingerprint):
        return self.last_checkpoints.get(project_id, (None, None))[0] != fingerprint

    def save_diagnostic(self, identifier, report):
        directory = self.root / "diagnostics"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"diagnostic-{identifier}.json"
        atomic_bytes(
            path,
            (
                json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
            ).encode(),
        )
        candidates = []
        for item in directory.glob("diagnostic-*.json"):
            if item.is_symlink():
                continue
            try:
                with item.open("rb") as source:
                    data = decode_json(source.read(MAX_BYTES + 1).decode())
                if (
                    not isinstance(data, dict)
                    or data.get("kind") != "AeroWorkbench diagnostic"
                    or item.name != f"diagnostic-{data['diagnostic_id']}.json"
                ):
                    continue
                candidates.append(item)
            except (ValueError, OSError, KeyError):
                continue
        for item in sorted(
            candidates, key=lambda p: p.stat().st_mtime_ns, reverse=True
        )[5:]:
            identifier = item.stem.removeprefix("diagnostic-")
            mesh = directory / f"mesh-{identifier}.stl"
            if mesh.is_file() and not mesh.is_symlink():
                mesh.unlink()
            item.unlink()
        return path

    def close(self):
        self.close_jobs()
        self.cache.clear()
        self.last_checkpoints.clear()
        self.log.close()


_default = None


def peek_runtime():
    return _default


def get_runtime():
    global _default
    if _default is None:
        import FreeCAD as App

        _default = RuntimeSession(Path(App.getUserAppDataDir()) / "AeroWorkbench")
    return _default
