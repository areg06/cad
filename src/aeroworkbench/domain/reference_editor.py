"""Host-free editing bounds for the original schematic CFM56 reference layout."""

from dataclasses import dataclass

from .validation import number


@dataclass(frozen=True)
class ReferenceDimensions:
    length_mm: float
    fan_diameter_mm: float
    shell_sweep_deg: float

    def __post_init__(self):
        for name, lower, upper in (
            ("length_mm", 2000, 3000),
            ("fan_diameter_mm", 1300, 1800),
            ("shell_sweep_deg", 180, 360),
        ):
            object.__setattr__(
                self, name, number(getattr(self, name), name, lower, upper)
            )


REFERENCE_LAYOUT = {"fan": 1, "LPC": 3, "HPC": 9, "HPT": 1, "LPT": 4}
