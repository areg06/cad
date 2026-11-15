"""Explicit worker resource/cost policy. Export is never execution authorization."""

import re
from dataclasses import asdict, dataclass

from .validation import integer, number


@dataclass(frozen=True)
class WorkerPolicy:
    max_memory_bytes: int = 512 * 1024 * 1024
    max_wall_s: float = 120
    max_cpus: int = 1
    paid: bool = False
    user_configured: bool = False
    max_cost: float | None = None
    currency: str | None = None

    def __post_init__(self):
        integer(
            self.max_memory_bytes, "worker memory policy", 1024 * 1024, 64 * 1024**3
        )
        number(self.max_wall_s, "worker wall-time policy", 0.1, 3600)
        integer(self.max_cpus, "worker CPU policy", 1, 64)
        if type(self.paid) is not bool or type(self.user_configured) is not bool:
            raise ValueError("Explicit boolean policy flags required")
        if self.max_cost is not None:
            number(self.max_cost, "user-set maximum cost", 0.01, 1_000_000)
        if self.currency is not None and not re.fullmatch("[A-Z]{3}", self.currency):
            raise ValueError("Explicit three-letter currency required")
        if self.paid and (
            not self.user_configured or self.max_cost is None or self.currency is None
        ):
            raise ValueError("Paid execution requires user-set resource/cost policy")

    def check(self, spec):
        if (
            spec.estimated_memory_bytes > self.max_memory_bytes
            or spec.timeout_s > self.max_wall_s
        ):
            raise ValueError("Job exceeds worker resource policy")
        if self.paid:
            raise ValueError(
                "Paid transport/execution is not implemented or authorized"
            )

    def to_dict(self):
        return asdict(self)
