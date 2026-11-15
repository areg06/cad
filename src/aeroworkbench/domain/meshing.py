"""Small-wing fluid-mesh inputs and explicit SI/frame conventions; host-free."""

import math
from dataclasses import asdict, dataclass

from .jobs import GeometryStamp, sha256
from .validation import fields, integer, number, stable_id, vector3

CFD_FRAME = "cfd_aft_right_up"
REGIONS = {"fluid": (3, 1), "wall": (2, 11), "farfield": (2, 12)}


def cad_mm_to_cfd_m(point):
    x, y, z = vector3(point)
    return (-x / 1000, -y / 1000, z / 1000)


@dataclass(frozen=True)
class SurfaceSnapshot:
    geometry: GeometryStamp
    component_id: str
    brep_sha256: str
    brep_bytes: int
    bounds_cad_mm: tuple
    center_cad_mm: tuple
    volume_mm3: float
    area_mm2: float
    face_count: int
    edge_count: int
    min_edge_mm: float
    root_chord_mm: float
    landmarks: tuple

    def __post_init__(self):
        if not isinstance(self.geometry, GeometryStamp) or (
            self.geometry.representation,
            self.geometry.length_unit,
            self.geometry.frame,
            self.geometry.angle_unit,
        ) != ("canonical_project_geometry", "mm", "aircraft_frd", "deg"):
            raise ValueError("Canonical project mm/aircraft_frd/deg source required")
        stable_id(self.component_id, "selected wing component")
        sha256(self.brep_sha256)
        integer(self.brep_bytes, "BREP bytes", 1, 4 * 1024 * 1024)
        if not isinstance(self.bounds_cad_mm, tuple) or len(self.bounds_cad_mm) != 6:
            raise ValueError("Explicit CAD bounding coordinates required")
        for value in self.bounds_cad_mm:
            number(value, "CAD bounding coordinate", -100000, 100000)
        for low, high in zip(self.bounds_cad_mm[:3], self.bounds_cad_mm[3:]):
            if not 0 < high - low <= 5000:
                raise ValueError("Initial meshing supports positive extents up to5m")
        object.__setattr__(self, "center_cad_mm", vector3(self.center_cad_mm))
        if any(
            not low - 1e-6 <= center <= high + 1e-6
            for low, high, center in zip(
                self.bounds_cad_mm[:3], self.bounds_cad_mm[3:], self.center_cad_mm
            )
        ):
            raise ValueError("Source center lies outside its CAD bounds")
        number(self.volume_mm3, "source volume mm3", 1e-9)
        number(self.area_mm2, "source area mm2", 1e-9)
        integer(self.face_count, "source faces", 4, 512)
        integer(self.edge_count, "source edges", 6, 2048)
        number(self.min_edge_mm, "minimum source edge mm", 1e-7)
        number(self.root_chord_mm, "meshing reference chord mm", 10, 1000)
        extents = [
            b - a for a, b in zip(self.bounds_cad_mm[:3], self.bounds_cad_mm[3:])
        ]
        if self.volume_mm3 > math.prod(extents) * (1 + 1e-6):
            raise ValueError("Source solid volume exceeds its bounding volume")
        if self.min_edge_mm > math.sqrt(sum(v * v for v in extents)) * (1 + 1e-6):
            raise ValueError("Minimum ruled-wing edge exceeds bounding diagonal")
        if not isinstance(self.landmarks, tuple) or not 4 <= len(self.landmarks) <= 32:
            raise ValueError("Bounded measured source landmarks required")
        names = []
        for name, point in self.landmarks:
            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or not name.isascii()
                or len(name) > 80
            ):
                raise ValueError("Portable source landmark name required")
            names.append(name)
            for value, low, high in zip(
                vector3(point), self.bounds_cfd_m[:3], self.bounds_cfd_m[3:]
            ):
                if not low - 1e-9 <= value <= high + 1e-9:
                    raise ValueError("CFD-metre landmark lies outside source bounds")
        if len(set(names)) != len(names):
            raise ValueError("Source landmark names must be unique")
        object.__setattr__(
            self, "landmarks", tuple((n, vector3(p)) for n, p in self.landmarks)
        )

    @property
    def bounds_cfd_m(self):
        x0, y0, z0, x1, y1, z1 = self.bounds_cad_mm
        return (-x1 / 1000, -y1 / 1000, z0 / 1000, -x0 / 1000, -y0 / 1000, z1 / 1000)

    def to_dict(self):
        data = asdict(self)
        data.update(
            source_frame="cad_flu",
            source_length_unit="mm",
            target_frame=CFD_FRAME,
            target_length_unit="m",
            landmark_frame=CFD_FRAME,
            landmark_length_unit="m",
        )
        return data

    @classmethod
    def from_dict(cls, data):
        declarations = {
            "source_frame": "cad_flu",
            "source_length_unit": "mm",
            "target_frame": CFD_FRAME,
            "target_length_unit": "m",
            "landmark_frame": CFD_FRAME,
            "landmark_length_unit": "m",
        }
        raw = dict(
            fields(
                data,
                (*cls.__dataclass_fields__, *declarations),
                "meshing surface source",
            )
        )
        for name, expected in declarations.items():
            if raw.pop(name) != expected:
                raise ValueError("Explicit meshing source/target conventions differ")
        raw["geometry"] = GeometryStamp(
            **fields(
                raw["geometry"], GeometryStamp.__dataclass_fields__, "source geometry"
            )
        )
        for name in ("bounds_cad_mm", "center_cad_mm"):
            raw[name] = tuple(raw[name])
        raw["landmarks"] = tuple(
            (name, tuple(point)) for name, point in raw["landmarks"]
        )
        return cls(**raw)


@dataclass(frozen=True)
class SlipMeshSettings:
    chord_divisions: int
    max_cells: int = 80000
    max_nodes: int = 30000

    def __post_init__(self):
        integer(self.chord_divisions, "geometric chord divisions", 8, 16)
        if self.chord_divisions not in (8, 16):
            raise ValueError("Initial coarse/fine study supports chord/8 or chord/16")
        integer(self.max_cells, "meshing cell bound", 100, 80000)
        integer(self.max_nodes, "meshing node bound", 100, 30000)

    def plan(self, source):
        if not isinstance(source, SurfaceSnapshot):
            raise ValueError("Validated captured surface required")
        chord = source.root_chord_mm / 1000
        bounds = source.bounds_cfd_m
        return {
            "model": "Euler",
            "wall_treatment": "inviscid_slip",
            "frame": CFD_FRAME,
            "length_unit": "m",
            "y_plus_target": None,
            "boundary_layer": (
                "not_applicable_to_inviscid_Euler; no viscous layer claim"
            ),
            "initial_spacing_assumption": "isotropic geometric target chord/divisions",
            "wall_size_m": chord / self.chord_divisions,
            "far_size_m": 2 * chord,
            "distance_min_m": 0.25 * chord,
            "distance_max_m": 3 * chord,
            "distance_sampling": 20,
            "distance_method": "Gmsh sampled surface point cloud; not exact distance",
            "algorithm_2d": 6,
            "algorithm_3d": 1,
            "optimize": 1,
            "optimize_netgen": 0,
            "size_from_points": 0,
            "size_from_curvature": 0,
            "extend_size_from_boundary": 0,
            "save_all": 0,
            "export_scaling_factor": 1,
            "farfield_bounds_m": [
                bounds[0] - 5 * chord,
                bounds[1] - 5 * chord,
                bounds[2] - 5 * chord,
                bounds[3] + 10 * chord,
                bounds[4] + 5 * chord,
                bounds[5] + 5 * chord,
            ],
            "stable_regions": {name: list(value) for name, value in REGIONS.items()},
            "bounds_tolerance_m": 5e-7,
            "geometry_relative_tolerance": 1e-6,
            "min_tet_mean_ratio": 0.01,
            "min_surface_triangle_quality": 0.005,
            "max_cells": self.max_cells,
            "max_nodes": self.max_nodes,
            "threads": 1,
            "element_order": 1,
        }


def first_node_spacing(
    *, y_plus, density_kg_m3, viscosity_Pa_s, speed_m_s, assumed_skin_friction
):
    """Planning estimate only: y+=rho*y*u_tau/mu, u_tau=U*sqrt(Cf/2).

    Inputs must be explicit assumptions; this does not validate a turbulence
    model or a generated layer. SU2 is vertex-based: no automatic centroid2x.
    """
    values = (y_plus, density_kg_m3, viscosity_Pa_s, speed_m_s, assumed_skin_friction)
    for value in values:
        number(value, "explicit wall-spacing assumption", 1e-15)
    result = (
        y_plus
        * viscosity_Pa_s
        / (density_kg_m3 * speed_m_s * math.sqrt(assumed_skin_friction / 2))
    )
    return number(result, "finite positive first-node spacing m", 1e-300)
