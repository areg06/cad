"""Conservative analytic loads on an explicitly bounded planar wing interface.

Common-refinement Q4 integration, not nearest-neighbor redistribution. Source
totals use separate closed-form integrals. All geometry is metres in aircraft
FRD; independent source couples, curved interfaces and CFD imports are absent.
"""

import bisect
import math
from dataclasses import dataclass, replace

from .jobs import digest
from .structures import _cross, resultants
from .validation import array, fields, integer, number, stable_id, text, vector3

FRAME = "aircraft_frd"
MAP_LIMIT = 1e-10
GAUSS = (-1 / math.sqrt(3), 1 / math.sqrt(3))


def to_solver(vector):
    """Proper rotation R: (forward,right,down) -> (span,chord,up). R^-1=R."""
    x, y, z = vector3(vector)
    return y, x, -z


def mirror_vector(vector):
    x, y, z = vector3(vector)
    return x, -y, z


def mirror_moment(vector):
    x, y, z = vector3(vector)
    return -x, y, -z


def _sum(vectors):
    return tuple(math.fsum(row[i] for row in vectors) for i in range(3))


def _origin(value):
    point = vector3(value, "moment origin m")
    if any(abs(v) > 1e6 for v in point):
        raise ValueError("Moment origin exceeds supported metre-coordinate bound")
    return point


@dataclass(frozen=True)
class WingGeometry:
    component_id: str
    revision_id: str
    chord_m: float
    semispan_m: float
    thickness_m: float
    side: str = "right"

    def __post_init__(self):
        stable_id(self.component_id, "wing component")
        stable_id(self.revision_id, "wing geometry revision")
        for key in ("chord_m", "semispan_m", "thickness_m"):
            object.__setattr__(self, key, number(getattr(self, key), key, 1e-6, 10))
        if self.side not in ("right", "full") or self.thickness_m > min(
            self.chord_m, self.semispan_m
        ):
            raise ValueError("Supported right/full rectangular wing solid required")

    @property
    def y_min(self):
        return 0.0 if self.side == "right" else -self.semispan_m

    @property
    def top_z(self):
        return -self.thickness_m / 2

    def shape_dict(self):
        return {
            "representation": "prismatic_rectangular_wing_reference",
            "frame": FRAME,
            "length_unit": "m",
            "chord_m": self.chord_m,
            "semispan_m": self.semispan_m,
            "thickness_m": self.thickness_m,
            "side": self.side,
        }

    @property
    def stamp(self):
        return self.component_id, self.revision_id, digest(self.shape_dict())

    def to_dict(self):
        return {
            "schema_version": 1,
            "component_id": self.component_id,
            "revision_id": self.revision_id,
            **self.shape_dict(),
        }

    @classmethod
    def from_dict(cls, raw):
        fields(
            raw,
            (
                "schema_version",
                "component_id",
                "revision_id",
                "representation",
                "frame",
                "length_unit",
                "chord_m",
                "semispan_m",
                "thickness_m",
                "side",
            ),
            "wing geometry",
        )
        integer(raw["schema_version"], "wing geometry schema", 1, 1)
        if (
            raw["schema_version"] != 1
            or raw["frame"] != FRAME
            or raw["length_unit"] != "m"
            or raw["representation"] != "prismatic_rectangular_wing_reference"
        ):
            raise ValueError(
                "Explicit supported wing schema, SI units and FRD required"
            )
        return cls(
            *(
                raw[k]
                for k in (
                    "component_id",
                    "revision_id",
                    "chord_m",
                    "semispan_m",
                    "thickness_m",
                    "side",
                )
            )
        )


@dataclass(frozen=True)
class PressurePatch:
    x0: float
    x1: float
    y0: float
    y1: float
    pressure_Pa: float
    reference_Pa: float
    source: str
    mode: str = "absolute"
    normal: tuple = (0.0, 0.0, -1.0)

    def __post_init__(self):
        for key in ("x0", "x1", "y0", "y1"):
            object.__setattr__(self, key, number(getattr(self, key), key, -10, 10))
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError("Positive pressure patch area required")
        number(self.pressure_Pa, "source pressure Pa", -1e9, 1e9)
        number(self.reference_Pa, "reference pressure Pa", 0, 1e9)
        if (
            self.mode not in ("absolute", "gauge")
            or (self.mode == "absolute" and self.pressure_Pa < 0)
            or (self.mode == "gauge" and self.reference_Pa != 0)
        ):
            raise ValueError(
                "Declare absolute-minus-reference or already-gauge pressure"
            )
        text(self.source, "pressure provenance")
        normal = vector3(self.normal, "outward unit normal")
        if any(abs(a - b) > 1e-12 for a, b in zip(normal, (0, 0, -1))):
            raise ValueError("Only the verified outward -Z FRD top normal is supported")
        object.__setattr__(self, "normal", normal)

    @property
    def traction_Pa(self):
        gauge = self.pressure_Pa - self.reference_Pa
        return tuple(-gauge * value for value in self.normal)

    def to_dict(self):
        return {
            "bounds_m": [self.x0, self.x1, self.y0, self.y1],
            "pressure_Pa": self.pressure_Pa,
            "reference_Pa": self.reference_Pa,
            "pressure_mode": self.mode,
            "outward_unit_normal": list(self.normal),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, raw):
        fields(
            raw,
            (
                "bounds_m",
                "pressure_Pa",
                "reference_Pa",
                "pressure_mode",
                "outward_unit_normal",
                "source",
            ),
            "pressure patch",
        )
        if not isinstance(raw["bounds_m"], list) or len(raw["bounds_m"]) != 4:
            raise ValueError("Explicit four pressure patch bounds in metres required")
        return cls(
            *raw["bounds_m"],
            raw["pressure_Pa"],
            raw["reference_Pa"],
            raw["source"],
            raw["pressure_mode"],
            vector3(raw["outward_unit_normal"], "outward unit normal"),
        )


@dataclass(frozen=True)
class SectionLine:
    x_m: float
    stations_m: tuple
    force_per_span_N_m: tuple
    source: str

    def __post_init__(self):
        number(self.x_m, "section force application x m", 0, 10)
        if (
            not isinstance(self.stations_m, tuple)
            or not 2 <= len(self.stations_m) <= 65
            or not isinstance(self.force_per_span_N_m, tuple)
            or len(self.stations_m) != len(self.force_per_span_N_m)
        ):
            raise ValueError(
                "Bounded matching sectional stations/force-per-span samples required"
            )
        ys = tuple(number(y, "source span station m", -10, 10) for y in self.stations_m)
        if any(b <= a for a, b in zip(ys, ys[1:])):
            raise ValueError("Strictly increasing source span stations required")
        forces = tuple(
            vector3(q, "sectional force N/m") for q in self.force_per_span_N_m
        )
        if any(abs(v) > 1e8 for row in forces for v in row):
            raise ValueError("Sectional force exceeds supported bound")
        text(self.source, "sectional load provenance")
        object.__setattr__(self, "stations_m", ys)
        object.__setattr__(self, "force_per_span_N_m", forces)

    def to_dict(self):
        return {
            "application_x_m": self.x_m,
            "stations_m": list(self.stations_m),
            "force_per_span_N_m": [list(row) for row in self.force_per_span_N_m],
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, raw):
        fields(
            raw,
            ("application_x_m", "stations_m", "force_per_span_N_m", "source"),
            "sectional line",
        )
        stations = array(raw["stations_m"], "section stations")
        forces = array(raw["force_per_span_N_m"], "section samples")
        if not 2 <= len(stations) <= 65 or len(forces) != len(stations):
            raise ValueError("Bounded matching section arrays required")
        return cls(
            raw["application_x_m"],
            tuple(stations),
            tuple(vector3(q, "section force N/m") for q in forces),
            raw["source"],
        )


@dataclass(frozen=True)
class AeroLoadCase:
    id: str
    name: str
    geometry: WingGeometry
    source: str
    pressures: tuple = ()
    sections: tuple = ()
    symmetry: str = "none"

    def __post_init__(self):
        stable_id(self.id, "aerodynamic source case")
        text(self.name, "load case name")
        text(self.source, "analytic source provenance")
        if not isinstance(self.geometry, WingGeometry):
            raise ValueError("Typed source geometry/revision required")
        for rows, cls, bound in (
            (self.pressures, PressurePatch, 64),
            (self.sections, SectionLine, 8),
        ):
            if (
                not isinstance(rows, tuple)
                or len(rows) > bound
                or any(not isinstance(row, cls) for row in rows)
            ):
                raise ValueError("Bounded typed source load records required")
        if not self.pressures and not self.sections:
            raise ValueError("At least one declared source load required")
        if self.symmetry not in ("none", "mirror_y") or (
            self.symmetry == "mirror_y" and self.geometry.side != "full"
        ):
            raise ValueError("Explicit mirror requires full-wing geometry")
        lower = 0 if self.symmetry == "mirror_y" else self.geometry.y_min
        for patch in self.pressures:
            if not (
                0 <= patch.x0 < patch.x1 <= self.geometry.chord_m
                and lower <= patch.y0 < patch.y1 <= self.geometry.semispan_m
            ):
                raise ValueError("Source patch lies outside its matched top interface")
        for i, patch in enumerate(self.pressures):
            for other in self.pressures[:i]:
                if min(patch.x1, other.x1) > max(patch.x0, other.x0) and min(
                    patch.y1, other.y1
                ) > max(patch.y0, other.y0):
                    raise ValueError("Overlapping pressure patches are ambiguous")
        for line in self.sections:
            if not (
                0 <= line.x_m <= self.geometry.chord_m
                and lower
                <= line.stations_m[0]
                < line.stations_m[-1]
                <= self.geometry.semispan_m
            ):
                raise ValueError("Sectional source lies outside its matched interface")

    def effective_loads(self):
        if self.symmetry == "none":
            return self.pressures, self.sections
        patches = tuple(
            replace(p, y0=-p.y1, y1=-p.y0, normal=mirror_vector(p.normal))
            for p in self.pressures
        )
        sections = tuple(
            SectionLine(
                s.x_m,
                tuple(-y for y in reversed(s.stations_m)),
                tuple(mirror_vector(q) for q in reversed(s.force_per_span_N_m)),
                s.source,
            )
            for s in self.sections
        )
        return self.pressures + patches, self.sections + sections

    def to_dict(self):
        return {
            "schema_version": 1,
            "id": self.id,
            "name": self.name,
            "geometry": self.geometry.to_dict(),
            "source": self.source,
            "kind": "analytic_prescribed",
            "coupling": "one_way_static",
            "frame": FRAME,
            "units": {"length": "m", "pressure": "Pa", "section_force": "N/m"},
            "pressures": [p.to_dict() for p in self.pressures],
            "sections": [s.to_dict() for s in self.sections],
            "symmetry": self.symmetry,
            "independent_couples": "UNSUPPORTED",
        }

    @classmethod
    def from_dict(cls, raw):
        fields(
            raw,
            (
                "schema_version",
                "id",
                "name",
                "geometry",
                "source",
                "kind",
                "coupling",
                "frame",
                "units",
                "pressures",
                "sections",
                "symmetry",
                "independent_couples",
            ),
            "load source",
        )
        integer(raw["schema_version"], "source schema", 1, 1)
        pressures = array(raw["pressures"], "pressure patches")
        sections = array(raw["sections"], "section lines")
        if len(pressures) > 64 or len(sections) > 8:
            raise ValueError("Source load inventory exceeds bound")
        if (
            raw["schema_version"] != 1
            or raw["kind"] != "analytic_prescribed"
            or raw["coupling"] != "one_way_static"
            or raw["frame"] != FRAME
            or raw["units"] != {"length": "m", "pressure": "Pa", "section_force": "N/m"}
            or raw["independent_couples"] != "UNSUPPORTED"
        ):
            raise ValueError(
                "Supported analytic one-way SI source required; CFD/couples unsupported"
            )
        return cls(
            raw["id"],
            raw["name"],
            WingGeometry.from_dict(raw["geometry"]),
            raw["source"],
            tuple(PressurePatch.from_dict(p) for p in pressures),
            tuple(SectionLine.from_dict(s) for s in sections),
            raw["symmetry"],
        )


@dataclass(frozen=True)
class ReceiverGrid:
    geometry: WingGeometry
    xs_m: tuple
    ys_m: tuple
    node_ids: tuple

    def __post_init__(self):
        if not isinstance(self.geometry, WingGeometry):
            raise ValueError("Receiver geometry/revision required")
        for grid, bounds in (
            (self.xs_m, (0, self.geometry.chord_m)),
            (self.ys_m, (self.geometry.y_min, self.geometry.semispan_m)),
        ):
            if not isinstance(grid, tuple) or not 2 <= len(grid) <= 65:
                raise ValueError("Bounded rectangular receiver grid required")
            for value in grid:
                number(value, "receiver coordinate m", -10, 10)
            if any(b <= a for a, b in zip(grid, grid[1:])) or any(
                abs(a - b) > 1e-12 for a, b in zip((grid[0], grid[-1]), bounds)
            ):
                raise ValueError(
                    "Receiver must exactly cover its declared wing interface"
                )
        if not isinstance(self.node_ids, tuple) or len(self.node_ids) != len(self.xs_m):
            raise ValueError("Receiver node rows must match chord grid")
        ids = []
        for row in self.node_ids:
            if not isinstance(row, tuple) or len(row) != len(self.ys_m):
                raise ValueError("Receiver node columns must match span grid")
            for node in row:
                ids.append(integer(node, "structural receiver node", 1, 1000000))
        if len(ids) != len(set(ids)):
            raise ValueError("Receiver node identities must be unique")

    @property
    def positions(self):
        return {
            self.node_ids[i][j]: (x, y, self.geometry.top_z)
            for i, x in enumerate(self.xs_m)
            for j, y in enumerate(self.ys_m)
        }

    def to_dict(self):
        return {
            "schema_version": 1,
            "geometry": self.geometry.to_dict(),
            "frame": FRAME,
            "length_unit": "m",
            "xs_m": list(self.xs_m),
            "ys_m": list(self.ys_m),
            "node_ids": [list(row) for row in self.node_ids],
        }

    @classmethod
    def from_dict(cls, raw):
        fields(
            raw,
            (
                "schema_version",
                "geometry",
                "frame",
                "length_unit",
                "xs_m",
                "ys_m",
                "node_ids",
            ),
            "receiver interface",
        )
        integer(raw["schema_version"], "receiver schema", 1, 1)
        xs = array(raw["xs_m"], "receiver chord grid")
        ys = array(raw["ys_m"], "receiver span grid")
        ids = array(raw["node_ids"], "receiver node rows")
        if not 2 <= len(xs) <= 65 or not 2 <= len(ys) <= 65 or len(ids) != len(xs):
            raise ValueError("Bounded receiver lattice required")
        if (
            raw["schema_version"] != 1
            or raw["frame"] != FRAME
            or raw["length_unit"] != "m"
        ):
            raise ValueError("Explicit matched SI FRD receiver required")
        return cls(
            WingGeometry.from_dict(raw["geometry"]),
            tuple(xs),
            tuple(ys),
            tuple(tuple(array(row, "receiver node row")) for row in ids),
        )


def source_totals(case, origin_m=(0, 0, 0)):
    """Independent exact area/linear-section integrals, without Q4/Gauss mapping."""
    origin = _origin(origin_m)
    patches, sections = case.effective_loads()
    forces, moments = [], []
    for p in patches:
        force = tuple((p.x1 - p.x0) * (p.y1 - p.y0) * t for t in p.traction_Pa)
        point = ((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2, case.geometry.top_z)
        forces.append(force)
        moments.append(_cross(tuple(v - o for v, o in zip(point, origin)), force))
    for line in sections:
        for a, b, qa, qb in zip(
            line.stations_m,
            line.stations_m[1:],
            line.force_per_span_N_m,
            line.force_per_span_N_m[1:],
        ):
            force = tuple((b - a) * (u + v) / 2 for u, v in zip(qa, qb))
            first_y = tuple(
                (b - a) * ((2 * a + b) * u + (a + 2 * b) * v) / 6
                for u, v in zip(qa, qb)
            )
            x, z = line.x_m, case.geometry.top_z
            moment = (
                first_y[2] - z * force[1],
                z * force[0] - x * force[2],
                x * force[1] - first_y[0],
            )
            shift = _cross(origin, force)
            forces.append(force)
            moments.append(tuple(m - s for m, s in zip(moment, shift)))
    return {
        "force_N": list(_sum(forces)),
        "moment_N_m": list(_sum(moments)),
        "origin_m": list(origin),
    }


def conservation(source, mapped, limit=MAP_LIMIT):
    """Separate force/moment dimensions with declared 1N/1Nm scale floors."""
    rows = {}
    passed = True
    for key in ("force_N", "moment_N_m"):
        scale = max(1.0, math.sqrt(sum(v * v for v in source[key])))
        residual = tuple((a - b) / scale for a, b in zip(mapped[key], source[key]))
        norm = math.sqrt(sum(v * v for v in residual))
        ok = max(abs(v) for v in residual) <= limit and norm <= limit
        rows[key] = {
            "source": source[key],
            "mapped": mapped[key],
            "scale": scale,
            "normalized_components": list(residual),
            "normalized_L2": norm,
            "limit": limit,
            "status": "PASS" if ok else "FAIL",
        }
        passed = passed and ok
    return {"status": "PASS" if passed else "FAIL", **rows}


def map_loads(case, receiver, current_geometry, *, origin_m=(0, 0, 0)):
    if (
        not isinstance(case, AeroLoadCase)
        or not isinstance(receiver, ReceiverGrid)
        or not isinstance(current_geometry, WingGeometry)
    ):
        raise ValueError(
            "Typed source, receiver and explicit current geometry required"
        )
    if (
        case.geometry.stamp != receiver.geometry.stamp
        or case.geometry.stamp != current_geometry.stamp
    ):
        raise ValueError("Unmatched or stale aerodynamic/structural geometry")
    origin = _origin(origin_m)
    bins = {node: [[], [], []] for node in receiver.positions}
    xs, ys = receiver.xs_m, receiver.ys_m

    def add(i, j, x, y, force):
        u, v = (x - xs[i]) / (xs[i + 1] - xs[i]), (y - ys[j]) / (ys[j + 1] - ys[j])
        for di, dj, weight in (
            (0, 0, (1 - u) * (1 - v)),
            (1, 0, u * (1 - v)),
            (1, 1, u * v),
            (0, 1, (1 - u) * v),
        ):
            node = receiver.node_ids[i + di][j + dj]
            for axis in range(3):
                bins[node][axis].append(weight * force[axis])

    patches, sections = case.effective_loads()
    for p in patches:
        for i, (xa, xb) in enumerate(zip(xs, xs[1:])):
            x0, x1 = max(xa, p.x0), min(xb, p.x1)
            if x1 <= x0:
                continue
            for j, (ya, yb) in enumerate(zip(ys, ys[1:])):
                y0, y1 = max(ya, p.y0), min(yb, p.y1)
                if y1 <= y0:
                    continue
                force = tuple(t * (x1 - x0) * (y1 - y0) / 4 for t in p.traction_Pa)
                for gx in GAUSS:
                    for gy in GAUSS:
                        add(
                            i,
                            j,
                            (x0 + x1) / 2 + gx * (x1 - x0) / 2,
                            (y0 + y1) / 2 + gy * (y1 - y0) / 2,
                            force,
                        )
    for line in sections:
        # One half-open chord cell owns an edge line; outer right edge included.
        i = max(0, min(len(xs) - 2, bisect.bisect_right(xs, line.x_m) - 1))
        for a, b, qa, qb in zip(
            line.stations_m,
            line.stations_m[1:],
            line.force_per_span_N_m,
            line.force_per_span_N_m[1:],
        ):
            for j, (ya, yb) in enumerate(zip(ys, ys[1:])):
                y0, y1 = max(a, ya), min(b, yb)
                if y1 <= y0:
                    continue
                for g in GAUSS:
                    y = (y0 + y1) / 2 + g * (y1 - y0) / 2
                    q = tuple(
                        (u + (v - u) * (y - a) / (b - a)) * (y1 - y0) / 2
                        for u, v in zip(qa, qb)
                    )
                    add(i, j, line.x_m, y, q)
    positions = receiver.positions
    loads = tuple(
        (node, positions[node], tuple(math.fsum(values) for values in bins[node]))
        for node in sorted(bins)
    )
    source = source_totals(case, origin)
    mapped = resultants(
        tuple((point, force) for _, point, force in loads), origin_m=origin
    )
    checks = conservation(source, mapped)
    if checks["status"] != "PASS":
        raise ValueError("Conservative load-transfer invariant failed")
    return {
        "schema_version": 1,
        "source_case_id": case.id,
        "source_sha256": digest(case.to_dict()),
        "geometry_stamp": list(case.geometry.stamp),
        "receiver_sha256": digest(receiver.to_dict()),
        "frame": FRAME,
        "units": {"position": "m", "force": "N", "moment": "N*m"},
        "coupling": "one_way_static",
        "origin_m": list(origin),
        "source_totals": source,
        "mapped_totals": mapped,
        "mapping_checks": checks,
        "nodal_loads": [
            {"node": n, "position_m": list(p), "force_N": list(f)} for n, p, f in loads
        ],
        "physical_validation": "not_validated",
    }
