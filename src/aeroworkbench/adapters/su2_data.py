"""Portable parsers for the pinned SU2 8.6.0 supplied-mesh Euler benchmark.

No solver is launched here. The numerical targets and the convergence screen
were frozen in benchmarks/su2-reference/proposal.json before local CFD. Neither
check establishes experimental accuracy. Native SURFACE_CSV uses CSU2FileWriter,
PointID and scientific precision15; WRT_RESTART_COMPACT=NO retains primitives.
The separate surface-format-erratum.json corrects these source-format facts
without altering the proposal or its criteria. Primitive fields are nondimensional
under FREESTREAM_PRESS_EQ_ONE; native CMz is positive nose-down in this x-aft,
y-up frame. The deliberately small bounds suit the supported benchmark, rather
than claiming support for arbitrary SU2 meshes, configurations or output groups.
"""

import csv
import hashlib
import io
import math
import re
from collections import Counter
from dataclasses import dataclass

SOURCE_VERSION = "8.6.0"
SOURCE_COMMIT = "7048fd35f56d4bf52e586429d6746a36a10255f8"
REFERENCE_MESH_SHA256 = (
    "9094b51c2628d3bb4c865d774b2308dbb59a213ad19c007cfcd7d57e7aaeebeb"
)
REFERENCE_CONFIG_SHA256 = (
    "2592a85c04e0039f95b9c282401281efb82b2ca8a8bd5cca8a7f86b35d50a882"
)
REGRESSION_ITERATION = 20
REGRESSION_FIELDS = ("rms[Rho]", "rms[RhoE]", "CL", "CD")
REGRESSION_TARGETS = (-4.031446, -3.524530, 0.273056, 0.009703)
REGRESSION_TOLERANCE = 1e-5  # Absolute, exactly as release TestCase.py compares.
MAX_MESH_BYTES = 4 * 1024 * 1024
MAX_POINTS = 50_000
MAX_CELLS = 100_000
MAX_BOUNDARY_EDGES = 20_000
MAX_CONFIG_BYTES = 64 * 1024
MAX_CSV_BYTES = 4 * 1024 * 1024
MAX_HISTORY_ROWS = 10_000
MAX_SCREEN_BYTES = 4 * 1024 * 1024
MAX_LINE_LENGTH = 8192

HISTORY_REQUIRED = frozenset(("Inner_Iter", "rms[Rho]", "rms[RhoE]", "CL", "CD", "CMz"))
# Verified COutput/CFlowCompOutput/CFlowOutput names for ITER,RMS_RES,AERO_COEFF.
HISTORY_HEADERS = HISTORY_REQUIRED | frozenset(
    (
        "Time_Iter",
        "Outer_Iter",
        "rms[RhoU]",
        "rms[RhoV]",
        "RefForce",
        "CSF",
        "CMx",
        "CMy",
        "CFx",
        "CFy",
        "CFz",
        "CEff",
    )
)
SURFACE_HEADERS = (
    "PointID",
    "x",
    "y",
    "Density",
    "Momentum_x",
    "Momentum_y",
    "Energy",
    "Pressure",
    "Temperature",
    "Mach",
    "Pressure_Coefficient",
    "Velocity_x",
    "Velocity_y",
)


def _ascii(raw, limit, label):
    if not isinstance(raw, (str, bytes)) or len(raw) > limit:
        raise ValueError(f"{label} exceeds its byte bound or has unsupported type")
    try:
        text = raw.decode("ascii") if isinstance(raw, bytes) else raw
        text.encode("ascii")
    except UnicodeError as exc:
        raise ValueError(f"{label} must be ASCII") from exc
    if any((ord(c) < 32 and c not in "\r\n\t") or ord(c) == 127 for c in text):
        raise ValueError(f"{label} contains control characters")
    if any(len(line) > MAX_LINE_LENGTH for line in text.splitlines()):
        raise ValueError(f"{label} line exceeds its bound")
    return text


def _integer(token, label, maximum=None):
    if not isinstance(token, str) or not re.fullmatch(r"[0-9]{1,12}", token):
        raise ValueError(f"{label} requires a nonnegative integer")
    value = int(token)
    if maximum is not None and value > maximum:
        raise ValueError(f"{label} exceeds its bound")
    return value


def _finite(token, label):
    if isinstance(token, bool) or not isinstance(token, (int, float, str)):
        raise ValueError(f"{label} requires a finite number")
    if isinstance(token, str) and not re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", token
    ):
        raise ValueError(f"{label} requires a finite number")
    try:
        value = float(token)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} requires a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{label} requires a finite number")
    return value


def parse_config(raw, *, allowed_keys=None):
    """Read bounded single-line key=value data, without evaluating expressions.

    This is a strict reader for the known source configuration, not an SU2
    configuration interpreter. Optional allowed_keys restricts the caller's
    supported profile. Duplicate keys, continuation lines and unbalanced values
    are rejected; percent comments and blank lines are allowed.
    """
    text = _ascii(raw, MAX_CONFIG_BYTES, "SU2 configuration")
    result = {}
    for line in text.splitlines():
        line = line.split("%", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([A-Z][A-Z0-9_]*)\s*=\s*(.+)", line)
        if match is None:
            raise ValueError("Expected a single-line SU2 configuration key=value")
        key, value = match.groups()
        value = value.strip()
        if key in result:
            raise ValueError(f"Duplicate SU2 configuration key: {key}")
        if allowed_keys is not None and key not in allowed_keys:
            raise ValueError(f"Unsupported SU2 configuration key: {key}")
        depth = 0
        for char in value:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth < 0:
                    raise ValueError("Unbalanced SU2 configuration value")
        if depth or "=" in value or "\\" in value:
            raise ValueError("Unsupported multiline or unbalanced configuration value")
        result[key] = value
    if not result:
        raise ValueError("SU2 configuration contains no keys")
    return result


def _cycle(edges, label):
    adjacency = {}
    for a, b in edges:
        adjacency.setdefault(a, []).append(b)
        adjacency.setdefault(b, []).append(a)
    if len(adjacency) < 3 or any(len(v) != 2 for v in adjacency.values()):
        raise ValueError(f"{label} must be a closed degree-two boundary")
    start = min(adjacency)
    ordered = [start]
    seen = {start}
    previous, current = start, adjacency[start][0]
    while current != start:
        if current in seen:
            raise ValueError(f"{label} contains a repeated boundary node")
        ordered.append(current)
        seen.add(current)
        neighbors = adjacency[current]
        previous, current = (
            current,
            neighbors[1] if neighbors[0] == previous else neighbors[0],
        )
    if len(ordered) != len(adjacency):
        raise ValueError(f"{label} must contain a single closed cycle")
    return tuple(ordered)


def _bounds(points):
    return [[min(p[d] for p in points), max(p[d] for p in points)] for d in (0, 1)]


@dataclass(frozen=True)
class Su2Mesh:
    """Validated source mesh; indices always refer to the original point IDs."""

    sha256: str
    points: tuple
    triangles: tuple
    airfoil_edges: tuple
    farfield_edges: tuple
    wall_node_ids: tuple
    minimum_triangle_area: float
    maximum_triangle_area: float

    def wall_geometry(self):
        """Exact extraction matching the preregistered wall-boundary.json schema.

        The cycle starts at the smallest native ID and follows its first
        incident edge in source record order. It contains each wall point once,
        without repeating the closing point, resampling or fitting a profile.
        Raw source SHA makes dependence on original source ordering explicit.
        """
        return {
            "schema_version": 1,
            "representation": "supplied_SU2_wall_boundary",
            "length_unit": "m",
            "frame": "airfoil_xy_aft_up",
            "source_mesh_sha256": self.sha256,
            "node_ids": list(self.wall_node_ids),
            "points": [list(self.points[i]) for i in self.wall_node_ids],
        }

    def report(self):
        return {
            "mesh_sha256": self.sha256,
            "dimension": 2,
            "points": len(self.points),
            "triangles": len(self.triangles),
            "markers": {
                name: {
                    "edges": len(edges),
                    "unique_nodes": len({i for edge in edges for i in edge}),
                    "bounds_xy": _bounds(
                        [self.points[i] for i in {i for edge in edges for i in edge}]
                    ),
                }
                for name, edges in (
                    ("airfoil", self.airfoil_edges),
                    ("farfield", self.farfield_edges),
                )
            },
            "all_bounds_xy": _bounds(self.points),
            "minimum_triangle_area_m2": self.minimum_triangle_area,
            "maximum_triangle_area_m2": self.maximum_triangle_area,
        }


def parse_mesh(raw):
    """Parse the supplied 2D SU2 ASCII profile with explicit sequential IDs.

    Support is intentionally triangles plus exactly airfoil/farfield line
    markers, in original SU2 section order. Every marked edge must be an actual
    exterior triangle edge and every exterior edge must be marked. Both boundary
    cycles must close, remain disjoint and have no duplicate edges or nodes.
    """
    text = _ascii(raw, MAX_MESH_BYTES, "SU2 mesh")
    lines = iter(
        line
        for raw_line in text.splitlines()
        if (line := raw_line.split("%", 1)[0].strip())
    )

    def take():
        try:
            return next(lines)
        except StopIteration as exc:
            raise ValueError("Truncated SU2 mesh section") from exc

    def header(key):
        match = re.fullmatch(rf"{key}\s*=\s*(\S+)", take())
        if match is None:
            raise ValueError(f"Expected SU2 mesh section {key}")
        return match[1]

    if header("NDIME") != "2":
        raise ValueError("Only the supplied 2D SU2 mesh profile is supported")
    count = _integer(header("NELEM"), "Mesh cell count", MAX_CELLS)
    if count < 1:
        raise ValueError("Mesh must contain triangles")
    cells = []
    unique_cells = set()
    for i in range(count):
        tokens = take().split()
        if len(tokens) != 5 or tokens[0] != "5":
            raise ValueError("Expected SU2 triangle type5 with original cell ID")
        a, b, c, identity = (_integer(v, "Triangle index") for v in tokens[1:])
        if identity != i or len({a, b, c}) != 3:
            raise ValueError("Invalid or duplicate triangle ID/vertices")
        key = tuple(sorted((a, b, c)))
        if key in unique_cells:
            raise ValueError("Duplicate SU2 triangle")
        unique_cells.add(key)
        cells.append((a, b, c))
    count = _integer(header("NPOIN"), "Mesh point count", MAX_POINTS)
    if count < 3:
        raise ValueError("Mesh must contain points")
    points = []
    unique_points = set()
    for i in range(count):
        tokens = take().split()
        if len(tokens) != 3 or _integer(tokens[2], "Point ID") != i:
            raise ValueError("Expected coordinates with sequential original point ID")
        point = tuple(_finite(v, "Mesh coordinate") for v in tokens[:2])
        if point in unique_points:
            raise ValueError("Duplicate mesh point coordinates")
        unique_points.add(point)
        points.append(point)
    if header("NMARK") != "2":
        raise ValueError("Exactly airfoil and farfield SU2 markers are required")
    markers = {}
    all_marker_edges = set()
    for _ in range(2):
        name = header("MARKER_TAG")
        if name not in ("airfoil", "farfield") or name in markers:
            raise ValueError("Missing, duplicate or unsupported SU2 mesh marker")
        count = _integer(
            header("MARKER_ELEMS"), "Boundary edge count", MAX_BOUNDARY_EDGES
        )
        if count < 3:
            raise ValueError("Boundary must contain at least three edges")
        edges = []
        for _ in range(count):
            tokens = take().split()
            if len(tokens) != 3 or tokens[0] != "3":
                raise ValueError("Expected SU2 boundary line type3")
            a, b = (
                _integer(v, "Boundary point index", len(points) - 1) for v in tokens[1:]
            )
            key = tuple(sorted((a, b)))
            if a == b or key in all_marker_edges:
                raise ValueError("Duplicate or degenerate boundary edge")
            all_marker_edges.add(key)
            edges.append((a, b))
        markers[name] = tuple(edges)
    if next(lines, None) is not None:
        raise ValueError("Unexpected data after SU2 mesh markers")

    incidence = Counter()
    used = set()
    areas = []
    for a, b, c in cells:
        if max(a, b, c) >= len(points):
            raise ValueError("Triangle point index outside mesh")
        used.update((a, b, c))
        x, y, z = points[a], points[b], points[c]
        area = 0.5 * ((y[0] - x[0]) * (z[1] - x[1]) - (y[1] - x[1]) * (z[0] - x[0]))
        if not math.isfinite(area) or area <= 0:
            raise ValueError("Triangle must have finite positive signed area")
        areas.append(area)
        for edge in ((a, b), (b, c), (c, a)):
            incidence[tuple(sorted(edge))] += 1
    if len(used) != len(points) or any(n > 2 for n in incidence.values()):
        raise ValueError("Orphan mesh points or nonmanifold triangle edges")
    boundary = {edge for edge, n in incidence.items() if n == 1}
    if boundary != all_marker_edges:
        raise ValueError("Marker edges differ from actual triangle boundary")
    wall = _cycle(markers["airfoil"], "airfoil")
    outer = _cycle(markers["farfield"], "farfield")
    if set(wall) & set(outer):
        raise ValueError("Airfoil and farfield boundary cycles must be disjoint")
    return Su2Mesh(
        hashlib.sha256(text.encode("ascii")).hexdigest(),
        tuple(points),
        tuple(cells),
        markers["airfoil"],
        markers["farfield"],
        wall,
        min(areas),
        max(areas),
    )


def _csv(raw, required, allowed, max_rows, label):
    text = _ascii(raw, MAX_CSV_BYTES, label)
    stream = io.StringIO(text)
    # COutput's history table pads quoted labels on both sides with spaces.
    # Normalize only the header's outside-field padding; preserve native rows.
    # Supported field names contain no commas or quotes and remain whitelisted.
    first = stream.readline()
    header_line = ",".join(token.strip() for token in first.split(","))
    reader = csv.reader(stream, strict=True)
    try:
        header = next(csv.reader([header_line], strict=True), None)
        if header is None:
            raise ValueError(f"{label} header missing")
        header = [name.strip() for name in header]
        if not all(header) or len(set(header)) != len(header):
            raise ValueError(f"{label} has empty or duplicate headers")
        if not required <= set(header) or not set(header) <= set(allowed):
            raise ValueError(f"{label} required headers missing or unsupported")
        rows = []
        for tokens in reader:
            if not tokens:
                continue
            if len(rows) >= max_rows or len(tokens) != len(header):
                raise ValueError(f"{label} row count or column count outside bounds")
            tokens = [token.strip() for token in tokens]
            if not all(tokens):
                raise ValueError(f"{label} contains a missing value")
            rows.append(dict(zip(header, tokens)))
    except csv.Error as exc:
        raise ValueError(f"Invalid {label} CSV syntax") from exc
    if not rows:
        raise ValueError(f"{label} contains no data rows")
    return rows


def _history_rows(rows):
    if not isinstance(rows, (list, tuple)) or len(rows) > MAX_HISTORY_ROWS:
        raise ValueError("History requires a bounded sequence of rows")
    validated = []
    for expected, row in enumerate(rows):
        if not isinstance(row, dict) or not HISTORY_REQUIRED <= row.keys():
            raise ValueError("History required values missing")
        if not row.keys() <= HISTORY_HEADERS:
            raise ValueError("Unsupported history fields")
        numeric = {}
        for key, value in row.items():
            if key in ("Time_Iter", "Outer_Iter", "Inner_Iter"):
                # Native CSV prints integers. Do not accept 20.0, bool or 2e1 IDs.
                if isinstance(value, int) and not isinstance(value, bool):
                    value = str(value)
                numeric[key] = _integer(value, key, MAX_HISTORY_ROWS)
            else:
                numeric[key] = _finite(value, f"History {key}")
        if numeric["Inner_Iter"] != expected:
            raise ValueError("History iterations must be unique contiguous IDs from0")
        if any(numeric.get(key, 0) != 0 for key in ("Time_Iter", "Outer_Iter")):
            raise ValueError("Only steady single-zone history is supported")
        validated.append(numeric)
        if len(validated) > MAX_HISTORY_ROWS:
            raise ValueError("History row count exceeds its bound")
    if not validated:
        raise ValueError("History contains no data rows")
    return tuple(validated)


def parse_history(raw):
    """Read native CSV with required named columns and contiguous0-based IDs."""
    return _history_rows(
        _csv(raw, HISTORY_REQUIRED, HISTORY_HEADERS, MAX_HISTORY_ROWS, "SU2 history")
    )


def reference_scales():
    """SI scales derived from the exact Roe case, not measured atmosphere data."""
    pressure, temperature, gas, gamma, mach = 101325.0, 288.15, 287.058, 1.4, 0.8
    density = pressure / (gas * temperature)
    velocity = math.sqrt(pressure / density)
    return {
        "pressure_Pa": pressure,
        "temperature_K": temperature,
        "density_kg_m3": density,
        "velocity_m_s": velocity,
        "momentum_kg_m2_s": density * velocity,
        "energy_density_J_m3": pressure,
        "gas_constant_J_kg_K": gas,
        "gamma": gamma,
        "mach": mach,
        "freestream_speed_m_s": mach * math.sqrt(gamma) * velocity,
        "dynamic_pressure_Pa": 0.5 * gamma * pressure * mach**2,
        "dynamic_pressure_nondimensional": 0.5 * gamma * mach**2,
        "reference_area_m2": 1.0,
        "reference_length_m": 1.0,
        "moment_origin_m": [0.25, 0.0, 0.0],
    }


def _printed_error(value):
    # CSU2FileWriter.cpp uses scientific precision(15): 15 digits after the
    # decimal point, hence 16 significant digits. Infer its rounding quantum
    # from magnitude; PointID itself is an integer, not a floating field.
    if value == 0:
        return 0.0
    return 0.5 * 10.0 ** (math.floor(math.log10(abs(value))) - 15)


def _surface_rows(rows):
    if not isinstance(rows, (list, tuple)) or len(rows) > MAX_POINTS:
        raise ValueError("Surface requires a bounded sequence of rows")
    result = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(SURFACE_HEADERS):
            raise ValueError("Surface required headers missing or unsupported")
        point_id = row["PointID"]
        if isinstance(point_id, int) and not isinstance(point_id, bool):
            point_id = str(point_id)
        point_id = _integer(point_id, "Surface PointID", MAX_POINTS - 1)
        if point_id in seen:
            raise ValueError("Duplicate surface PointID")
        seen.add(point_id)
        numeric = {"PointID": point_id}
        numeric.update(
            {k: _finite(v, f"Surface {k}") for k, v in row.items() if k != "PointID"}
        )
        if any(
            numeric[k] <= 0 for k in ("Pressure", "Temperature", "Density", "Energy")
        ):
            raise ValueError("Surface thermodynamic primitives must be positive")
        if numeric["Mach"] < 0:
            raise ValueError("Surface Mach must be nonnegative")
        q = reference_scales()["dynamic_pressure_nondimensional"]
        pressure, cp = numeric["Pressure"], numeric["Pressure_Coefficient"]
        expected = (pressure - 1.0) / q
        bound = (
            _printed_error(pressure) / q
            + _printed_error(cp)
            + 8 * (math.ulp(pressure) / q + math.ulp(expected))
        )
        if not math.isfinite(expected) or abs(cp - expected) > bound:
            raise ValueError("Surface Cp disagrees with pressure/nondimensional scales")
        result.append(numeric)
        if len(result) > MAX_POINTS:
            raise ValueError("Surface row count exceeds its bound")
    if not result:
        raise ValueError("Surface contains no data rows")
    return tuple(result)


def parse_surface(raw, mesh):
    """Read complete plotting-wall CSV, retaining native node IDs and fields.

    Coordinates and Cp use bounds derived from the writer's 16 significant
    digits plus floating arithmetic. Complete ID coverage prevents joining a
    pressure record to an unrelated or resampled profile by row position.
    """
    if not isinstance(mesh, Su2Mesh):
        raise ValueError("Validated original SU2 mesh required")
    rows = _surface_rows(
        _csv(raw, set(SURFACE_HEADERS), SURFACE_HEADERS, MAX_POINTS, "SU2 surface")
    )
    if {row["PointID"] for row in rows} != set(mesh.wall_node_ids):
        raise ValueError("Surface PointID values do not cover the exact supplied wall")
    for row in rows:
        point = mesh.points[row["PointID"]]
        for key, expected in zip(("x", "y"), point):
            actual = row[key]
            bound = _printed_error(actual) + 4 * math.ulp(expected)
            if abs(actual - expected) > bound:
                raise ValueError("Surface coordinate differs from original mesh Point")
    return rows


def surface_to_si(rows):
    """Explicitly convert frozen-case surface primitives; leave native CMz alone.

    Input rows remain unchanged. Returned keys state SI units; Cp and Mach remain
    dimensionless. This conversion applies only to the pinned Roe freestream.
    """
    scales = reference_scales()
    result = []
    for row in _surface_rows(rows):
        converted = {
            "point_id": row["PointID"],
            "x_m": row["x"],
            "y_m": row["y"],
            "pressure_Pa": row["Pressure"] * scales["pressure_Pa"],
            "temperature_K": row["Temperature"] * scales["temperature_K"],
            "density_kg_m3": row["Density"] * scales["density_kg_m3"],
            "velocity_x_m_s": row["Velocity_x"] * scales["velocity_m_s"],
            "velocity_y_m_s": row["Velocity_y"] * scales["velocity_m_s"],
            "momentum_x_kg_m2_s": row["Momentum_x"] * scales["momentum_kg_m2_s"],
            "momentum_y_kg_m2_s": row["Momentum_y"] * scales["momentum_kg_m2_s"],
            "total_energy_density_J_m3": row["Energy"] * scales["energy_density_J_m3"],
            "mach": row["Mach"],
            "cp": row["Pressure_Coefficient"],
        }
        if any(not math.isfinite(v) for v in converted.values()):
            raise ValueError("Surface SI conversion overflow")
        result.append(converted)
    return tuple(result)


def parse_screen_regression(raw, *, iteration=REGRESSION_ITERATION):
    """Match official TestCase last-four printed fields at the selected index.

    Unlike a search for arbitrary numbers, this starts only after Begin Solver,
    reads the native pipe table's first integer field, and requires exactly one
    matching row. Repeated sections or rows are ambiguous and are rejected.
    """
    if type(iteration) is not int or not 0 <= iteration < MAX_HISTORY_ROWS:
        raise ValueError("A bounded nonnegative screen iteration is required")
    text = _ascii(raw, MAX_SCREEN_BYTES, "SU2 screen output")
    started = False
    found = None
    for line in text.splitlines():
        if "Begin Solver" in line:
            if started:
                raise ValueError("Duplicate Begin Solver screen section")
            started = True
            continue
        if not started:
            continue
        stripped = line.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            continue
        columns = [v.strip() for v in stripped[1:-1].split("|")]
        if not columns or not re.fullmatch(r"[0-9]+", columns[0]):
            continue
        if _integer(columns[0], "Screen iteration") != iteration:
            continue
        if found is not None:
            raise ValueError("Duplicate regression screen iteration")
        if len(columns) < 5:
            raise ValueError("Regression screen row is missing columns")
        found = tuple(_finite(v, "Regression screen value") for v in columns[-4:])
    if not started or found is None:
        raise ValueError("Regression screen solver section/iteration missing")
    return found


def _exit_failures(returncode):
    if type(returncode) is not int:
        return ["Native solver exit status unavailable"]
    return [] if returncode == 0 else [f"Native solver exit status {returncode}"]


def evaluate_regression(values, *, returncode):
    """Evaluate only frozen release regression; exit0 alone cannot pass."""
    if not isinstance(values, (tuple, list)) or len(values) != 4:
        raise ValueError("Exactly four native printed regression values required")
    values = tuple(_finite(v, "Regression value") for v in values)
    errors = tuple(abs(a - b) for a, b in zip(values, REGRESSION_TARGETS))
    failures = _exit_failures(returncode)
    failures.extend(
        f"{key} absolute error exceeds {REGRESSION_TOLERANCE:g}"
        for key, error in zip(REGRESSION_FIELDS, errors)
        if error > REGRESSION_TOLERANCE
    )
    return {
        "kind": "release_numerical_regression",
        "status": "fail" if failures else "pass",
        "iteration": REGRESSION_ITERATION,
        "iteration_count": 21,
        "fields": list(REGRESSION_FIELDS),
        "expected": list(REGRESSION_TARGETS),
        "observed": list(values),
        "absolute_errors": list(errors),
        "absolute_tolerance": REGRESSION_TOLERANCE,
        "failures": failures,
        "convergence_claim": False,
        "physical_validation": "not_validated",
    }


def evaluate_convergence(history, *, returncode):
    """Separately apply native RMS and preregistered coefficient stability gates.

    Default CONV_FIELD=RMS_DENSITY uses <=-10 after start iteration10. For each
    CL/CD/CMz, use the last100 adjacent differences (101 rows), computing mean
    abs(delta)/max(abs(current),0.1), strictly <1e-6. This postprocessing mirrors
    SU2's coefficient Cauchy formula without changing default solver physics.
    """
    rows = _history_rows(history)
    failures = _exit_failures(returncode)
    last = rows[-1]
    residual_ok = last["Inner_Iter"] >= 10 and last["rms[Rho]"] <= -10.0
    if not residual_ok:
        failures.append("Native RMS density convergence criterion not met")
    if len(rows) > 1000:
        failures.append("Frozen maximum1000 iterations exceeded")
    stability = {}
    if len(rows) < 101:
        failures.append("Coefficient stability requires at least101 history rows")
    else:
        tail = rows[-101:]
        for key in ("CL", "CD", "CMz"):
            differences = [
                abs(current[key] - previous[key]) / max(abs(current[key]), 0.1)
                for previous, current in zip(tail, tail[1:])
            ]
            if not all(math.isfinite(v) for v in differences):
                raise ValueError("Coefficient stability arithmetic overflow")
            mean = math.fsum(differences) / 100
            stability[key] = mean
            if mean >= 1e-6:
                failures.append(f"{key} coefficient stability criterion not met")
    return {
        "kind": "separate_longer_run_convergence",
        "status": "fail" if failures else "pass",
        "history_rows": len(rows),
        "last_iteration": last["Inner_Iter"],
        "last_log10_rms_density": last["rms[Rho]"],
        "native_residual_converged": residual_ok,
        "density_threshold": -10.0,
        "coefficient_window_differences": 100,
        "coefficient_normalized_mean_limit_exclusive": 1e-6,
        "coefficient_normalized_means": stability,
        "moment_convention": "native CMz, positive nose-down; x-aft/y-up",
        "failures": failures,
        "physical_validation": "not_validated",
    }
