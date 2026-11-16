"""Small homogeneous beam verification, independent of CAD and the FE solver."""

import math
from dataclasses import dataclass

from .validation import fields, integer, number, text, vector3

STRUCTURAL_FRAME = "structural_xyz"


@dataclass(frozen=True)
class RectangularBeam:
    length_m: float
    width_m: float
    height_m: float

    def __post_init__(self):
        for name in ("length_m", "width_m", "height_m"):
            number(getattr(self, name), name, 1e-6, 10)

    @property
    def area_m2(self):
        return self.width_m * self.height_m

    @property
    def second_moment_y_m4(self):
        return self.width_m * self.height_m**3 / 12

    def to_dict(self):
        return {
            "schema_version": 1,
            "primitive": "rectangular_prism",
            "length_unit": "m",
            "frame": STRUCTURAL_FRAME,
            "length_m": self.length_m,
            "width_m": self.width_m,
            "height_m": self.height_m,
            "bounds_m": [
                0,
                -self.width_m / 2,
                -self.height_m / 2,
                self.length_m,
                self.width_m / 2,
                self.height_m / 2,
            ],
        }


@dataclass(frozen=True)
class IsotropicMaterial:
    name: str
    youngs_modulus_Pa: float
    poisson_ratio: float
    density_kg_m3: float
    source: str

    def __post_init__(self):
        text(self.name, "material name")
        text(self.source, "material property source")
        number(self.youngs_modulus_Pa, "Young's modulus Pa", 1, 1e13)
        number(self.poisson_ratio, "Poisson ratio")
        if not -1 < self.poisson_ratio < 0.5:
            raise ValueError("Stable isotropic elasticity requires -1 < nu < 0.5")
        number(self.density_kg_m3, "density kg/m3", 1e-9, 1e6)

    def to_dict(self):
        return {
            "name": self.name,
            "properties": {
                "youngs_modulus": {
                    "value": self.youngs_modulus_Pa,
                    "unit": "Pa",
                    "source": self.source,
                },
                "poisson_ratio": {
                    "value": self.poisson_ratio,
                    "unit": "1",
                    "source": self.source,
                },
                "density": {
                    "value": self.density_kg_m3,
                    "unit": "kg/m^3",
                    "source": self.source,
                },
            },
            "allowable_strength": "NOT_DEFINED",
        }

    @classmethod
    def from_dict(cls, raw):
        fields(raw, ("name", "properties", "allowable_strength"), "material")
        if raw["allowable_strength"] != "NOT_DEFINED":
            raise ValueError("The verification material defines no strength allowable")
        props = fields(
            raw["properties"],
            ("youngs_modulus", "poisson_ratio", "density"),
            "material properties",
        )
        sources = []
        for key, unit in (
            ("youngs_modulus", "Pa"),
            ("poisson_ratio", "1"),
            ("density", "kg/m^3"),
        ):
            item = fields(props[key], ("value", "unit", "source"), key)
            if item["unit"] != unit:
                raise ValueError("Explicit SI material units required")
            sources.append(text(item["source"], "material source"))
        if len(set(sources)) != 1:
            raise ValueError("This benchmark uses one explicit material definition")
        return cls(
            raw["name"],
            props["youngs_modulus"]["value"],
            props["poisson_ratio"]["value"],
            props["density"]["value"],
            sources[0],
        )


def euler_bernoulli(beam, material, force_z_N):
    """Static, small-deflection, constant-section, transverse tip resultant.

    The beam axis is +X and section is centered on Y=Z=0. Rotation about +Y
    follows the right-hand rule. Density does not enter this no-gravity model.
    """
    if not isinstance(beam, RectangularBeam) or not isinstance(
        material, IsotropicMaterial
    ):
        raise ValueError("Typed beam geometry and sourced material required")
    force = number(force_z_N, "transverse tip force N", -1e6, 1e6)
    if force == 0 or beam.length_m / max(beam.width_m, beam.height_m) < 20:
        raise ValueError("Nonzero force and slender beam (L/max(b,h)>=20) required")
    length, rigidity = (
        beam.length_m,
        material.youngs_modulus_Pa * beam.second_moment_y_m4,
    )
    displacement = force * length**3 / (3 * rigidity)
    slope_z = force * length**2 / (2 * rigidity)
    return {
        "method": "Euler-Bernoulli static slender cantilever",
        "area_m2": beam.area_m2,
        "second_moment_y_m4": beam.second_moment_y_m4,
        "tip_displacement_z_m": displacement,
        "tip_slope_dz_dx_rad": slope_z,
        "tip_rotation_y_rad": -slope_z,
        "support_force_N": [0, 0, -force],
        "support_moment_N_m": [0, force * length, 0],
        "tip_displacement_over_length": abs(displacement) / length,
        "maximum_slope_magnitude_rad": abs(slope_z),
        "assumptions": [
            "homogeneous isotropic linear elasticity; prismatic straight beam",
            "small strain/rotation; ideal full clamp at X=0",
            "tip resultant at X=L, Y=Z=0; no applied end couple",
            "plane sections remain normal; shear/Poisson clamp effects omitted",
            "no gravity, inertia, plasticity, strength or printed-part allowable",
        ],
        "physical_validation": "not_validated",
    }


def bending_stress_xx_Pa(beam, material, force_z_N, x_m, z_m):
    """Euler-Bernoulli field at explicit original coordinates, away from ends."""
    euler_bernoulli(beam, material, force_z_N)
    number(x_m, "stress station x m", 0, beam.length_m)
    number(z_m, "stress station z m", -beam.height_m / 2, beam.height_m / 2)
    return -force_z_N * (beam.length_m - x_m) * z_m / beam.second_moment_y_m4


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def resultants(nodal_forces, *, origin_m=(0, 0, 0)):
    """Sum explicit (original position, force) pairs; never infer a force unit."""
    origin = vector3(origin_m, "moment origin m")
    if (
        not isinstance(nodal_forces, (tuple, list))
        or not 1 <= len(nodal_forces) <= 10000
    ):
        raise ValueError("Bounded nodal force pairs required")
    forces, moments = [], []
    for point, force in nodal_forces:
        point, force = vector3(point, "node m"), vector3(force, "force N")
        forces.append(force)
        moments.append(_cross(tuple(a - b for a, b in zip(point, origin)), force))
    return {
        "force_N": [
            number(math.fsum(row[i] for row in forces), "resultant force N")
            for i in range(3)
        ],
        "moment_N_m": [
            number(math.fsum(row[i] for row in moments), "resultant moment N*m")
            for i in range(3)
        ],
        "origin_m": list(origin),
    }


def rigid_body_rank(constraints, *, reference_length_m):
    """Rank of constrained rigid translations/rotations, not FE stiffness rank.

    Each (original point, component1/2/3) imposes one scalar displacement row.
    A rank6 prerequisite removes free rigid modes; it is not a mesh/solver proof.
    """
    length = number(reference_length_m, "rigid-mode length scale m", 1e-6, 10)
    if not isinstance(constraints, (tuple, list)) or not 1 <= len(constraints) <= 10000:
        raise ValueError("Bounded explicit displacement constraints required")
    rows = []
    for point, component in constraints:
        integer(component, "constrained displacement component", 1, 3)
        x, y, z = (
            number(value / length, "normalized constraint coordinate", -1e8, 1e8)
            for value in vector3(point, "constrained node m")
        )
        rows.append(
            (
                (1, 0, 0, 0, z, -y),
                (0, 1, 0, -z, 0, x),
                (0, 0, 1, y, -x, 0),
            )[component - 1]
        )
    matrix = [list(row) for row in rows]
    rank = 0
    for column in range(6):
        pivot = max(range(rank, len(matrix)), key=lambda i: abs(matrix[i][column]))
        if abs(matrix[pivot][column]) <= 1e-12:
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        scale = matrix[rank][column]
        matrix[rank] = [value / scale for value in matrix[rank]]
        for i in range(rank + 1, len(matrix)):
            scale = matrix[i][column]
            matrix[i] = [a - scale * b for a, b in zip(matrix[i], matrix[rank])]
        rank += 1
        if rank == min(6, len(matrix)):
            break
    return rank
