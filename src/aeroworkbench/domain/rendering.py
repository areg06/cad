"""Appearance and saved cameras are render inputs, never engineering materials."""

import math
from dataclasses import dataclass

from .validation import integer, number, vector3


@dataclass(frozen=True)
class Appearance:
    rgba: tuple = (0.08, 0.32, 0.7, 1.0)
    metallic: float = 0.15
    roughness: float = 0.35

    def __post_init__(self):
        if not isinstance(self.rgba, (tuple, list)) or len(self.rgba) != 4:
            raise ValueError("Appearance needs four RGBA factors")
        object.__setattr__(
            self, "rgba", tuple(number(v, "RGBA", 0, 1) for v in self.rgba)
        )
        number(self.metallic, "appearance metallic factor", 0, 1)
        number(self.roughness, "appearance roughness", 0.04, 1)


@dataclass(frozen=True)
class SavedCamera:
    eye_cad_mm: tuple = (1200, -1800, 1100)
    target_cad_mm: tuple = (-80, 0, 0)
    vertical_fov_deg: float = 40

    def __post_init__(self):
        for name in ("eye_cad_mm", "target_cad_mm"):
            object.__setattr__(self, name, vector3(getattr(self, name), name))
        number(self.vertical_fov_deg, "vertical camera field of view degrees", 15, 80)
        delta = [a - b for a, b in zip(self.eye_cad_mm, self.target_cad_mm)]
        if math.dist(self.eye_cad_mm, self.target_cad_mm) < 1:
            raise ValueError("Camera must be at least1mm from its target")
        if math.hypot(delta[0], delta[1]) < 1e-6:
            raise ValueError("Camera view cannot be parallel to the CAD-Z up axis")


@dataclass(frozen=True)
class RenderSettings:
    width: int = 640
    height: int = 480
    samples: int = 16
    seed: int = 21

    def __post_init__(self):
        integer(self.width, "preview width", 128, 1024)
        integer(self.height, "preview height", 128, 1024)
        integer(self.samples, "CPU preview samples", 1, 32)
        integer(self.seed, "render seed", 0, 1000000)


def cad_to_gltf(point_mm):
    """CAD FLU mm → glTF right-handed Y-up meters; determinant+1 rotation."""
    x, y, z = vector3(point_mm)
    return (x * 0.001, z * 0.001, -y * 0.001)


def gltf_to_cad(point_m):
    x, y, z = vector3(point_m)
    return (x * 1000, -z * 1000, y * 1000)
