"""Explicit print assumptions and derived-section planning, independent of CAD."""

from dataclasses import asdict, dataclass
from functools import lru_cache

from .airfoil import naca4
from .frames import Transform
from .model import WingComponent
from .validation import integer, number, text, vector3


@dataclass(frozen=True)
class PrinterProfile:
    name: str = "DEMONSTRATION — not your printer"
    build_volume_mm: tuple = (220.0, 220.0, 250.0)
    process: str = "FDM"
    material: str = "PLA demonstration; no strength properties"
    nozzle_mm: float = 0.4
    layer_height_mm: float = 0.2
    minimum_feature_mm: float = 0.8
    minimum_wall_mm: float = 0.8
    demonstration: bool = True

    def __post_init__(self):
        for name in ("name", "process", "material"):
            text(getattr(self, name), name)
        if self.process != "FDM":
            raise ValueError(
                "Initial process checks support explicit FDM profiles only"
            )
        volume = vector3(self.build_volume_mm, "build volume mm")
        if any(not 10 <= value <= 3000 for value in volume):
            raise ValueError("Build dimensions must be10–3000mm")
        object.__setattr__(self, "build_volume_mm", volume)
        for name in (
            "nozzle_mm",
            "layer_height_mm",
            "minimum_feature_mm",
            "minimum_wall_mm",
        ):
            number(getattr(self, name), name, 0.01, 20)
        if self.layer_height_mm > self.nozzle_mm:
            raise ValueError("This FDM profile requires layer height ≤ nozzle size")
        if type(self.demonstration) is not bool:
            raise ValueError("Profile provenance must be explicit")

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class PrintSection:
    side: str = "left"
    start_mm: float = 50.0
    end_mm: float = 150.0
    pieces: int = 2
    alignment: bool = False
    pin_diameter_mm: float = 3.0
    pin_length_mm: float = 4.0
    diametral_clearance_mm: float = 0.3
    axial_clearance_mm: float = 0.2
    finite_trailing_edge_mm: float | None = None
    include_coupon: bool = True

    def __post_init__(self):
        if self.side not in ("left", "right"):
            raise ValueError("Choose left or right wing half")
        number(self.start_mm, "section start mm", 0, 100000)
        number(self.end_mm, "section end mm", 0.1, 100000)
        integer(self.pieces, "split piece count", 1, 6)
        if not 10 <= self.end_mm - self.start_mm <= 300:
            raise ValueError("Supported short section length is10–300mm")
        if (self.end_mm - self.start_mm) / self.pieces < 5:
            raise ValueError("Each split segment must be at least5mm long")
        for name in ("alignment", "include_coupon"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(name + " must be boolean")
        number(self.pin_diameter_mm, "pin diameter mm", 1, 10)
        number(self.pin_length_mm, "pin length mm", 1, 15)
        number(self.diametral_clearance_mm, "diametral fit clearance mm", 0.05, 2)
        number(self.axial_clearance_mm, "axial fit clearance mm", 0.05, 2)
        if self.finite_trailing_edge_mm is not None:
            number(
                self.finite_trailing_edge_mm, "finite trailing-edge target mm", 0.1, 5
            )

    @property
    def sign(self):
        return 1 if self.side == "left" else -1

    @property
    def stations_mm(self):
        return tuple(
            self.start_mm + (self.end_mm - self.start_mm) * i / self.pieces
            for i in range(self.pieces + 1)
        )


def chord_at(parameters, distance_mm):
    return parameters.root_chord_mm + (
        parameters.tip_chord_mm - parameters.root_chord_mm
    ) * distance_mm / (parameters.total_span_mm / 2)


@lru_cache(maxsize=1)
def _profile_points():
    return naca4("0012").points


def profile_thickness(u):
    points = _profile_points()
    intersections = []
    for a, b in zip(points, points[1:] + points[:1]):
        if min(a[0], b[0]) <= u <= max(a[0], b[0]) and abs(a[0] - b[0]) > 1e-14:
            intersections.append(a[1] + (u - a[0]) * (b[1] - a[1]) / (b[0] - a[0]))
    return max(intersections) - min(intersections) if intersections else 0.0


def crop_fraction(minimum_chord_mm, target_mm):
    if target_mm is None:
        return 1.0
    desired = target_mm / minimum_chord_mm
    if desired >= profile_thickness(0.5):
        raise ValueError("Section is too thin for the requested finite trailing edge")
    lower, upper = 0.5, 1.0
    for _ in range(45):
        middle = (lower + upper) / 2
        if profile_thickness(middle) >= desired:
            lower = middle
        else:
            upper = middle
    return lower


def validate_section(component, section, profile):
    if (
        not isinstance(component, WingComponent)
        or not isinstance(section, PrintSection)
        or not isinstance(profile, PrinterProfile)
    ):
        raise ValueError("Validated source wing, section and printer profile required")
    params = component.parameters
    if (
        any((params.sweep_deg, params.dihedral_deg, params.twist_deg))
        or component.transform != Transform()
    ):
        raise ValueError(
            "Print preparation currently supports untransformed, "
            "unswept, untwisted flat wings"
        )
    if section.end_mm > params.total_span_mm / 2:
        raise ValueError("Section extends beyond the selected wing half")
    length = (section.end_mm - section.start_mm) / section.pieces
    if (
        section.alignment
        and length
        <= section.pin_length_mm + section.axial_clearance_mm + profile.minimum_wall_mm
    ):
        raise ValueError(
            "Split segment is too short for the pin/socket depth and end wall"
        )
    minimum_chord = min(
        chord_at(params, section.start_mm), chord_at(params, section.end_mm)
    )
    return crop_fraction(minimum_chord, section.finite_trailing_edge_mm)


def build_fit(dimensions_mm, profile):
    dimensions = vector3(dimensions_mm, "print dimensions mm")
    return all(
        value > 0 and value <= limit + 1e-4
        for value, limit in zip(dimensions, profile.build_volume_mm)
    )
