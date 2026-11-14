"""Host-independent parameters for the initial transactional solid fixture."""

from dataclasses import dataclass

from .validation import number


@dataclass(frozen=True)
class BoxDimensions:
    length_mm: float
    width_mm: float
    height_mm: float

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            object.__setattr__(
                self, name, number(getattr(self, name), name, 0.001, 100000)
            )
