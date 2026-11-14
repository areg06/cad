"""Soft admission estimates and byte-bounded mesh data, independent of CAD."""

import re
import threading
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass

from aeroworkbench.domain.validation import integer, number, stable_id

MIB = 1024 * 1024


@dataclass(frozen=True)
class RuntimePolicy:
    process_budget_bytes: int = 1536 * MIB
    estimated_job_bytes: int = 256 * MIB
    max_heavy_jobs: int = 1
    cache_entries: int = 2
    cache_bytes: int = 8 * MIB
    recovery_keep: int = 3
    max_checkpoint_bytes: int = 32 * MIB
    autosave_interval_s: int = 30
    log_bytes: int = 65536
    log_backups: int = 2

    def __post_init__(self):
        for name in (
            "process_budget_bytes",
            "estimated_job_bytes",
            "cache_bytes",
            "max_checkpoint_bytes",
        ):
            integer(getattr(self, name), name, 1, 64 * 1024 * MIB)
        integer(self.max_heavy_jobs, "heavy job count", 1, 4)
        integer(self.cache_entries, "cache entries", 1, 32)
        integer(self.recovery_keep, "recovery generations", 2, 10)
        integer(self.autosave_interval_s, "autosave interval seconds", 5, 3600)
        integer(self.log_bytes, "log bytes", 1024, MIB)
        integer(self.log_backups, "log backup count", 1, 5)


class AdmissionRejected(ValueError):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


class Admission:
    """A process-local job count and estimate, never an OS memory cap."""

    def __init__(self, policy):
        self.policy = policy
        self.active_jobs = 0
        self._lock = threading.Lock()

    @contextmanager
    def claim(self, current_bytes, estimate_bytes=None):
        integer(current_bytes, "current process bytes")
        estimate = (
            self.policy.estimated_job_bytes
            if estimate_bytes is None
            else estimate_bytes
        )
        integer(estimate, "estimated job bytes", 1)
        with self._lock:
            if self.active_jobs >= self.policy.max_heavy_jobs:
                raise AdmissionRejected("heavy_job_limit_reached")
            if current_bytes + estimate > self.policy.process_budget_bytes:
                raise AdmissionRejected("estimated_process_budget_exceeded")
            self.active_jobs += 1
        try:
            yield {
                "current_process_bytes": current_bytes,
                "estimated_extra_bytes": estimate,
                "soft_budget_bytes": self.policy.process_budget_bytes,
                "hard_cap": False,
            }
        finally:
            with self._lock:
                self.active_jobs -= 1


@dataclass(frozen=True)
class MeshKey:
    revision_id: str
    object_id: str
    brep_sha256: str
    linear_deflection_mm: float
    angular_deflection_deg: float

    def __post_init__(self):
        stable_id(self.revision_id, "mesh revision")
        stable_id(self.object_id, "mesh object")
        if not isinstance(self.brep_sha256, str) or not re.fullmatch(
            "[0-9a-f]{64}", self.brep_sha256
        ):
            raise ValueError("Invalid BREP digest")
        number(self.linear_deflection_mm, "linear deflection mm", 0.001, 100)
        number(self.angular_deflection_deg, "angular deflection degrees", 1, 90)


@dataclass(frozen=True)
class MeshData:
    stl: bytes
    facets: int
    points: int

    def __post_init__(self):
        if type(self.stl) is not bytes or not self.stl:
            raise ValueError("Cache stores immutable STL bytes, never native objects")
        integer(self.facets, "mesh facets", 1)
        integer(self.points, "mesh points", 1)


class TessellationCache:
    def __init__(self, max_entries=2, max_bytes=8 * MIB):
        self.max_entries = integer(max_entries, "cache entries", 1, 32)
        self.max_bytes = integer(max_bytes, "cache payload bytes", 1)
        self.revision_id = None
        self._items = OrderedDict()
        self.payload_bytes = 0

    def select_revision(self, revision_id):
        stable_id(revision_id, "cache revision")
        if revision_id != self.revision_id:
            self.clear()
            self.revision_id = revision_id

    def clear(self):
        self._items.clear()
        self.payload_bytes = 0
        self.revision_id = None

    def get(self, key):
        if not isinstance(key, MeshKey):
            raise ValueError("Validated mesh key required")
        self.select_revision(key.revision_id)
        value = self._items.get(key)
        if value is not None:
            self._items.move_to_end(key)
        return value

    def put(self, key, value):
        if not isinstance(key, MeshKey) or not isinstance(value, MeshData):
            raise ValueError("Validated mesh key/data required")
        self.select_revision(key.revision_id)
        if len(value.stl) > self.max_bytes:
            return False
        previous = self._items.pop(key, None)
        if previous is not None:
            self.payload_bytes -= len(previous.stl)
        self._items[key] = value
        self.payload_bytes += len(value.stl)
        while (
            len(self._items) > self.max_entries or self.payload_bytes > self.max_bytes
        ):
            _, old = self._items.popitem(last=False)
            self.payload_bytes -= len(old.stl)
        return True

    @property
    def entries(self):
        return len(self._items)
