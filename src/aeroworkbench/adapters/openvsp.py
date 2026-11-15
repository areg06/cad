"""Host-free pinned OpenVSP capture and independent exported-geometry checks."""

import csv
import hashlib
import io
import json
import math
import os
import signal
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from aeroworkbench.domain.aerodynamics import VspaeroSettings, wing_references
from aeroworkbench.domain.airfoil import naca4
from aeroworkbench.domain.airfoil_analysis import AirfoilConditions
from aeroworkbench.domain.jobs import (
    GeometryStamp,
    InputFile,
    JobSpec,
    QuantityInput,
    canonical,
    geometry_digest,
    sha256,
)
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.validation import fields, new_id, number, text
from aeroworkbench.workers.contracts import Adapter

from .job_store import file_digest
from .xfoil import coordinate_text

FILES = {
    "api_sha256": "python/openvsp/openvsp/_vsp.so",
    "wrapper_sha256": "python/openvsp/openvsp/vsp.py",
    "solver_sha256": "vspaero",
}


@dataclass(frozen=True)
class VspDistribution:
    root: str
    api_sha256: str
    wrapper_sha256: str
    solver_sha256: str
    python_version: str
    numpy_version: str
    openvsp_version: str = "3.56.0"
    vspaero_version: str = "7.2.2"

    def __post_init__(self):
        text(self.python_version, "worker Python version")
        text(self.numpy_version, "worker NumPy version")
        if (
            not Path(self.root).is_absolute()
            or self.openvsp_version != "3.56.0"
            or self.vspaero_version != "7.2.2"
        ):
            raise ValueError("Verified local OpenVSP3.56.0/VSPAERO7.2.2 required")
        if not self.python_version.startswith("3.13."):
            raise ValueError("This OpenVSP distribution requires Python3.13")
        for field in FILES:
            sha256(getattr(self, field))

    @property
    def adapter(self):
        return Adapter(
            "openvsp.vspaero",
            "1;OpenVSP3.56.0;api=" + self.api_sha256,
            "VSPAERO",
            "7.2.2;sha256=" + self.solver_sha256,
            "analysis",
            "aeroworkbench.workers.openvsp",
        )

    def verify_files(self):
        for field, relative in FILES.items():
            path = Path(self.root) / relative
            if (
                path.is_symlink()
                or not path.is_file()
                or file_digest(path, 128 * 1024**2)[1] != getattr(self, field)
            ):
                raise ValueError(
                    "OpenVSP executable/API missing or changed: " + relative
                )


def inspect_distribution(root, python, work):
    root, work = Path(root).resolve(), Path(work).resolve()
    work.mkdir(parents=True, exist_ok=False)
    env = {
        "PATH": os.defpath,
        "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
    }
    process = subprocess.Popen(
        [
            str(Path(python).absolute()),
            "-m",
            "aeroworkbench.workers.openvsp",
            "--probe",
            str(root),
            "--output",
            str(work / "probe.json"),
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        output, _ = process.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=2)
        raise ValueError("OpenVSP ABI probe timed out") from None
    (work / "probe.log").write_bytes(output[:65536])
    if process.returncode or len(output) > 65536:
        raise ValueError("OpenVSP ABI probe failed; inspect bounded probe.log")
    data = json.loads((work / "probe.json").read_text())
    result = VspDistribution(
        **fields(
            data["distribution"], VspDistribution.__dataclass_fields__, "distribution"
        )
    )
    result.verify_files()
    return result, data


def capture_case(
    directory,
    distribution,
    project,
    component_id,
    conditions,
    settings,
    native,
    *,
    case_id=None,
    timeout_s=60,
):
    distribution.verify_files()
    if (
        not isinstance(project, Project)
        or not isinstance(conditions, AirfoilConditions)
        or not isinstance(settings, VspaeroSettings)
    ):
        raise ValueError(
            "Validated project, flow conditions and aerodynamic settings required"
        )
    component = next(
        (c for c in project.geometry.components if c.id == component_id), None
    )
    references = wing_references(component)
    if (
        conditions.atmosphere is None
        or conditions.speed_m_s is None
        or abs(conditions.chord_m - references["mac_m"]) > 1e-12
    ):
        raise ValueError("Explicit sourced atmosphere/speed at the wing MAC required")
    if (
        native.get("component_id") != component_id
        or native.get("component") != component.to_dict()
        or native.get("geometry_sha256") != geometry_digest(project.geometry)
    ):
        raise ValueError("Actual native measurement/source geometry identity required")
    raw = canonical(project.geometry.to_dict()).encode()
    data = {
        "geometry.json": (raw, "geometry"),
        "project.json": (canonical(project.to_dict()).encode(), "configuration"),
        "airfoil.dat": (
            coordinate_text(naca4(component.parameters.airfoil)).encode(),
            "configuration",
        ),
        "native-geometry.json": (canonical(native).encode(), "reference"),
    }
    stamp = GeometryStamp(
        project.id,
        project.geometry.id,
        geometry_digest(project.geometry),
        "canonical_project_geometry",
        "mm",
        "aircraft_frd",
        "deg",
    )
    spec = JobSpec(
        new_id(),
        case_id or new_id(),
        stamp,
        distribution.adapter.id,
        distribution.adapter.version,
        distribution.adapter.solver_name,
        distribution.adapter.solver_version,
        "analysis",
        "openvsp_aft_right_up",
        "SI_explicit_quantities",
        (
            QuantityInput("Mach", conditions.mach, "1", conditions.atmosphere.source),
            QuantityInput(
                "Re_MAC", conditions.reynolds, "1", conditions.atmosphere.source
            ),
            QuantityInput(
                "speed", conditions.speed_m_s, "m/s", conditions.atmosphere.source
            ),
        ),
        (
            QuantityInput(
                "Sref",
                references["area_m2"],
                "m^2",
                "native-checked nominal projected planform",
            ),
            QuantityInput(
                "bref", references["span_m"], "m", "native-checked full projected span"
            ),
            QuantityInput("cref", references["mac_m"], "m", "trapezoidal MAC"),
        ),
        (conditions.atmosphere.source,),
        tuple(
            InputFile(name, hashlib.sha256(raw).hexdigest(), len(raw), role)
            for name, (raw, role) in data.items()
        ),
        canonical(
            {
                "distribution": asdict(distribution),
                "component_id": component_id,
                "conditions": conditions.to_dict(),
                "settings": settings.to_dict(),
                "references": references,
                "method": "unified_thin_lifting_surface;"
                "thick_set=none;thin_set=all;full_geometry",
            }
        ),
        timeout_s=timeout_s,
        estimated_memory_bytes=(
            256
            if settings.tess_w <= 33 and settings.span_nodes_per_section <= 6
            else 512
        )
        * 1024**2,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, (raw, _) in data.items():
        sources[name] = directory / name
        sources[name].write_bytes(raw)
    return spec, sources


def parse_sticks(raw):
    if len(raw.encode()) > 2_000_000:
        raise ValueError("DegenGeom CSV exceeds bound")
    rows = list(csv.reader(io.StringIO(raw)))
    sticks = []
    for index, row in enumerate(rows):
        if not row or row[0].strip() != "STICK_NODE":
            continue
        if len(row) != 2:
            raise ValueError("Unsupported stick header")
        count = int(row[1])
        headers = [c.strip().lstrip("# ") for c in rows[index + 1]]
        if not 3 <= count <= 100 or not {
            "lex",
            "ley",
            "lez",
            "tex",
            "tey",
            "tez",
            "chord",
            "u",
        } <= set(headers):
            raise ValueError("Unsupported/bounded stick coordinates required")
        values = []
        for data in rows[index + 2 : index + 2 + count]:
            if len(data) < len(headers) - 1:
                raise ValueError("Truncated stick row")
            values.append(
                {
                    name: number(float(data[i]), name)
                    for i, name in enumerate(headers)
                    if name
                }
            )
        if len(values) != count:
            raise ValueError("Missing stick nodes")
        sticks.append(values)
    if len(sticks) != 2:
        raise ValueError("Exactly two symmetric wing sides required")
    return sticks


def compare_geometry(sticks, native, references, tolerance_m=1e-8):
    if {row["name"] for row in native["stations"]} != {
        side + "_" + station
        for side in ("right", "left")
        for station in ("root", "mid", "tip")
    } or len(native["stations"]) != 6:
        raise ValueError("Six measured native source stations required")
    measured = []
    for target in native["stations"]:
        best = None
        for stick in sticks:
            for row in stick:
                le = [row[k] for k in ("lex", "ley", "lez")]
                distance = math.dist(le, target["points"]["le"])
                if best is None or distance < best[0]:
                    best = (distance, row)
        row = best[1]
        errors = {}
        for name, keys in (
            ("le", ("lex", "ley", "lez")),
            ("te", ("tex", "tey", "tez")),
        ):
            errors[name] = math.dist([row[k] for k in keys], target["points"][name])
        if max(errors.values()) > tolerance_m:
            raise ValueError("CAD/aerodynamic station mismatch: " + target["name"])
        measured.append(
            {
                "name": target["name"],
                "errors_m": errors,
                "actual_points_m": {
                    "le": [row[k] for k in ("lex", "ley", "lez")],
                    "te": [row[k] for k in ("tex", "tey", "tez")],
                },
            }
        )
    span = max(row["ley"] for stick in sticks for row in stick) - min(
        row["ley"] for stick in sticks for row in stick
    )
    tessellated_integral = sum(
        abs(b["ley"] - a["ley"]) * (a["chord"] + b["chord"]) / 2
        for stick in sticks
        for a, b in zip(stick, stick[1:])
    )
    area = 0
    for side in ("right", "left"):
        nodes = [
            next(
                row["actual_points_m"]
                for row in measured
                if row["name"] == side + "_" + station
            )
            for station in ("root", "mid", "tip")
        ]
        area += sum(
            abs(b["le"][1] - a["le"][1])
            * (math.dist(a["le"], a["te"]) + math.dist(b["le"], b["te"]))
            / 2
            for a, b in zip(nodes, nodes[1:])
        )
    for actual, expected, label in (
        (span, native["span_m"], "span"),
        (area, native["nominal_area_m2"], "area"),
        (span, references["span_m"], "reference span"),
        (area, references["area_m2"], "reference area"),
    ):
        if abs(actual - expected) > 1e-8:
            raise ValueError("CAD/aerodynamic " + label + " mismatch")
    return {
        "status": "PASS",
        "basis": "independent exported DegenGeom CSV "
        "vs actual native BREP station vertices",
        "stations": measured,
        "full_projected_span_m": span,
        "nominal_projected_area_m2": area,
        "tessellated_chord_integral_m2": tessellated_integral,
        "tolerance_m": tolerance_m,
    }
