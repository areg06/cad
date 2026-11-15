"""Pinned native XFOIL6.996, immutable case capture and strict actual-output parsing."""

import hashlib
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from aeroworkbench.domain.airfoil import AirfoilProfile, AirfoilSource, naca4
from aeroworkbench.domain.airfoil_analysis import AirfoilConditions, AirfoilSweep
from aeroworkbench.domain.jobs import (
    GeometryStamp,
    InputFile,
    JobSpec,
    QuantityInput,
    canonical,
    digest,
    sha256,
)
from aeroworkbench.domain.validation import fields, new_id, number
from aeroworkbench.workers.contracts import Adapter

from .job_store import file_digest, read_json

SOURCE_VERSION = "6.996"
SOURCE_ARCHIVE_SHA256 = (
    "0feb71b58070d8514d830fcb0b609a10a11399d362493d7b9bbfb7343dff3f23"
)
PRINTED_VERSION = "7.00"  # Upstream VERSION=6.996 is printed with Fortran F5.2.
MAX_BINARY_BYTES = 16 * 1024 * 1024
NO_ATMOSPHERE_SOURCE = (
    "not_applicable: explicit chord Re/Mach; "
    "density/viscosity not inferred; coefficients only"
)


@dataclass(frozen=True)
class XfoilBinary:
    path: str
    sha256: str
    source_version: str = SOURCE_VERSION
    printed_version: str = PRINTED_VERSION

    def __post_init__(self):
        sha256(self.sha256)
        if (
            self.source_version != SOURCE_VERSION
            or self.printed_version != PRINTED_VERSION
        ):
            raise ValueError("Only the documented6.996 source build is supported")
        if not Path(self.path).is_absolute():
            raise ValueError("Absolute local XFOIL executable required")

    @property
    def version(self):
        return (
            f"{self.source_version};banner={self.printed_version};sha256={self.sha256}"
        )

    @property
    def adapter(self):
        return Adapter(
            "xfoil.isolated2d",
            "1",
            "XFOIL",
            self.version,
            "analysis",
            "aeroworkbench.workers.xfoil",
        )

    def verify_file(self):
        path = Path(self.path)
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError("Native XFOIL executable is unavailable")
        if file_digest(path, MAX_BINARY_BYTES)[1] != self.sha256:
            raise ValueError("XFOIL executable changed; recapture the build identity")


def inspect_binary(path, work_dir):
    """Check the locally built executable, never infer source version from banner."""
    path = Path(path).resolve(strict=True)
    size, checksum = file_digest(path, MAX_BINARY_BYTES)
    binary = XfoilBinary(str(path), checksum)
    binary.verify_file()
    receipt = json.loads((path.parent.parent / "build.json").read_text())
    if (
        receipt.get("source_version") != SOURCE_VERSION
        or receipt.get("archive_sha256") != SOURCE_ARCHIVE_SHA256
        or receipt.get("binary_sha256") != checksum
        or receipt.get("architecture") != "arm64"
    ):
        raise ValueError(
            "Matching native source/build receipt required; banner is insufficient"
        )
    directory = Path(work_dir)
    directory.mkdir(parents=True, exist_ok=False)
    process = subprocess.run(
        [str(path)],
        input=b"QUIT\n",
        capture_output=True,
        cwd=directory,
        env={"PATH": os.defpath, "DISPLAY": "", "GFORTRAN_UNBUFFERED_ALL": "y"},
        timeout=5,
    )
    output = process.stdout + process.stderr
    if process.returncode or len(output) > 65536 or b"XFOIL Version 7.00" not in output:
        raise ValueError("XFOIL build banner/exit differs from documented source")
    (directory / "probe.log").write_bytes(output)
    (directory / "probe.json").write_text(
        canonical({**asdict(binary), "bytes": size}) + "\n"
    )
    return binary


def profile_snapshot(profile):
    if not isinstance(profile, AirfoilProfile):
        raise ValueError("Validated normalized airfoil geometry required")
    return {
        "schema_version": 1,
        "name": profile.name,
        "points": [list(point) for point in profile.points],
        "trailing_edge": profile.trailing_edge,
        "length_unit": "1",
        "frame": "airfoil_xy_aft_up",
        "source_sha256": profile.source.sha256,
        "source_name": profile.source.name,
        "source_kind": profile.source.kind,
        "normalization": list(profile.normalization),
    }


def coordinate_text(profile):
    points = profile.points
    if profile.trailing_edge == "sharp":
        points += points[:1]
    return "AWB_isolated_2D\n" + "".join(f"{x:.16g} {y:.16g}\n" for x, y in points)


def _root_binding(stamp, geometry, profile, conditions, component_id):
    from aeroworkbench.domain.model import GeometryRevision, WingComponent

    if (stamp.representation, stamp.length_unit, stamp.frame, stamp.angle_unit) != (
        "canonical_project_geometry",
        "mm",
        "aircraft_frd",
        "deg",
    ):
        raise ValueError("Supported canonical CAD geometry conventions required")
    revision = GeometryRevision.from_dict(json.loads(geometry))
    component = next((c for c in revision.components if c.id == component_id), None)
    if not isinstance(component, WingComponent) or revision.id != stamp.revision_id:
        raise ValueError("Named wing/source revision required for root analysis")
    expected = naca4(component.parameters.airfoil)
    if (
        profile.points != expected.points
        or profile.trailing_edge != expected.trailing_edge
        or conditions.chord_m != component.parameters.root_chord_mm / 1000
    ):
        raise ValueError("Root profile/chord differs from canonical wing source")


def capture_case(
    directory,
    binary,
    profile,
    conditions,
    sweep,
    *,
    project_id,
    revision_id,
    case_id=None,
    source_geometry=None,
    source_component_id=None,
    timeout_s=60,
):
    """Prepare a job from validated geometry; does not execute or modify CAD.

    Optional source_geometry=(GeometryStamp, canonical_bytes) binds a section to
    a whole canonical CAD revision. Otherwise the normalized profile is source.
    """
    if not isinstance(binary, XfoilBinary):
        raise ValueError("Pinned XFOIL build identity required")
    binary.verify_file()
    if not isinstance(conditions, AirfoilConditions) or not isinstance(
        sweep, AirfoilSweep
    ):
        raise ValueError("Validated conditions and transition/sweep settings required")
    snapshot = profile_snapshot(profile)
    geometry = canonical(snapshot).encode()
    stamp = GeometryStamp(
        project_id,
        revision_id,
        hashlib.sha256(geometry).hexdigest(),
        "airfoil_coordinates",
        "1",
        "airfoil_xy_aft_up",
        "deg",
    )
    if source_geometry is not None:
        stamp, geometry = source_geometry
        if not isinstance(stamp, GeometryStamp) or (
            stamp.project_id != project_id
            or stamp.revision_id != revision_id
            or hashlib.sha256(geometry).hexdigest() != stamp.sha256
        ):
            raise ValueError("Canonical source geometry identity mismatch")
        _root_binding(stamp, geometry, profile, conditions, source_component_id)
    elif source_component_id is not None:
        raise ValueError("Source component requires canonical source geometry")
    # Fixed names/labels prevent any profile name becoming a command.
    data = {
        "geometry.json": (geometry, "geometry"),
        "airfoil.json": (canonical(snapshot).encode(), "configuration"),
        "airfoil.dat": (coordinate_text(profile).encode(), "configuration"),
        "original-source.txt": (profile.source.original_text.encode(), "reference"),
    }
    quantities = [
        QuantityInput(
            "Re_chord", conditions.reynolds, "1", "explicit/consistent case input"
        ),
        QuantityInput("Mach", conditions.mach, "1", "explicit/consistent case input"),
    ]
    if conditions.speed_m_s is not None:
        quantities.append(
            QuantityInput(
                "speed", conditions.speed_m_s, "m/s", conditions.atmosphere.source
            )
        )
    material = (
        (conditions.atmosphere.source,)
        if conditions.atmosphere
        else (NO_ATMOSPHERE_SOURCE,)
    )
    spec = JobSpec(
        new_id(),
        case_id or new_id(),
        stamp,
        binary.adapter.id,
        binary.adapter.version,
        "XFOIL",
        binary.version,
        "analysis",
        "airfoil_xy_aft_up",
        "SI_explicit_quantities",
        tuple(quantities),
        (
            QuantityInput("chord", conditions.chord_m, "m", "explicit physical chord"),
            QuantityInput(
                "moment_reference_xc", 0.25, "1", "XFOIL default quarter-chord"
            ),
        ),
        material,
        tuple(
            InputFile(name, hashlib.sha256(raw).hexdigest(), len(raw), role)
            for name, (raw, role) in data.items()
        ),
        canonical(
            {
                "binary": asdict(binary),
                "conditions": conditions.to_dict(),
                "sweep": sweep.to_dict(),
                "method": "isolated_2D_viscous_fixed_Re_Mach",
                "profile_sha256": digest(snapshot),
                "source_component_id": source_component_id,
            }
        ),
        timeout_s=timeout_s,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, (raw, _) in data.items():
        sources[name] = directory / name
        sources[name].write_bytes(raw)
    return spec, sources


def case_settings(spec):
    settings = json.loads(spec.settings_json)
    fields(
        settings,
        (
            "binary",
            "conditions",
            "sweep",
            "method",
            "profile_sha256",
            "source_component_id",
        ),
        "XFOIL settings",
    )
    binary = XfoilBinary(
        **fields(settings["binary"], XfoilBinary.__dataclass_fields__, "XFOIL binary")
    )
    binary.adapter.validate_spec(spec)
    if settings["method"] != "isolated_2D_viscous_fixed_Re_Mach":
        raise ValueError("Unsupported XFOIL method")
    sha256(settings["profile_sha256"])
    conditions = AirfoilConditions.from_dict(settings["conditions"])
    expected = {"Re_chord": (conditions.reynolds, "1"), "Mach": (conditions.mach, "1")}
    if conditions.speed_m_s is not None:
        expected["speed"] = (conditions.speed_m_s, "m/s")
    if {q.name: (q.value, q.unit) for q in spec.operating_conditions} != expected:
        raise ValueError("Captured operating provenance differs from solver conditions")
    material = (
        (conditions.atmosphere.source,)
        if conditions.atmosphere
        else (NO_ATMOSPHERE_SOURCE,)
    )
    if spec.material_sources != material:
        raise ValueError("Fluid-source provenance differs from captured atmosphere")
    if (
        {q.name: (q.value, q.unit) for q in spec.reference_quantities}
        != {"chord": (conditions.chord_m, "m"), "moment_reference_xc": (0.25, "1")}
        or spec.frame != "airfoil_xy_aft_up"
        or spec.mesh is not None
    ):
        raise ValueError(
            "Unsupported/inconsistent XFOIL reference/frame/mesh provenance"
        )
    return binary, conditions, AirfoilSweep.from_dict(settings["sweep"])


def verify_case_inputs(spec, directory):
    """Cross-check duplicated provenance and the exact solver-coordinate export."""
    directory = Path(directory)
    _, conditions, _ = case_settings(spec)
    snapshot = read_json(directory / "airfoil.json")
    settings = json.loads(spec.settings_json)
    raw = (directory / "original-source.txt").read_bytes().decode("utf-8")
    points = tuple(tuple(p) for p in snapshot["points"])
    source = AirfoilSource(
        snapshot["source_kind"],
        snapshot["source_name"],
        snapshot["source_sha256"],
        raw,
        points,
    )
    profile = AirfoilProfile(
        snapshot["name"],
        points,
        snapshot["trailing_edge"],
        source,
        tuple(snapshot["normalization"]),
    )
    if (
        snapshot != profile_snapshot(profile)
        or digest(snapshot) != settings["profile_sha256"]
        or coordinate_text(profile).encode() != (directory / "airfoil.dat").read_bytes()
    ):
        raise ValueError("Solver coordinates differ from captured normalized geometry")
    geometry = (directory / "geometry.json").read_bytes()
    if hashlib.sha256(geometry).hexdigest() != spec.geometry.sha256:
        raise ValueError("Canonical source geometry changed")
    if settings["source_component_id"] is not None:
        _root_binding(
            spec.geometry,
            geometry,
            profile,
            conditions,
            settings["source_component_id"],
        )
    elif (
        spec.geometry.representation,
        spec.geometry.length_unit,
        spec.geometry.frame,
        spec.geometry.angle_unit,
        geometry,
    ) != (
        "airfoil_coordinates",
        "1",
        "airfoil_xy_aft_up",
        "deg",
        canonical(snapshot).encode(),
    ):
        raise ValueError("Airfoil source conventions/snapshot differ")
    return snapshot


def command_script(conditions, sweep):
    # PLOP G suppresses X11 before loading geometry. PANE explicitly fits the
    # solver representation; the captured source points remain unchanged.
    lines = [
        "PLOP",
        "G",
        "",
        "LOAD ../inputs/airfoil.dat",
        "PPAR",
        f"N {sweep.panels}",
        "",
        "",
        "PANE",
        "PSAV paneled.dat",
        "OPER",
        "TYPE 1",
        f"VISC {conditions.reynolds:.12g}",
        f"MACH {conditions.mach:.12g}",
        f"ITER {sweep.iteration_limit}",
        "VPAR",
        f"N {sweep.ncrit:.12g}",
        f"XTR {sweep.trip_top_xc:.12g} {sweep.trip_bottom_xc:.12g}",
        "",
        "PACC",
        "polar.txt",
        "",
    ]
    for index, alpha in enumerate(sweep.angles_deg):
        lines.extend((f"ALFA {alpha:.3f}", f"CPWR raw-cp-{index:02d}.dat"))
    lines.extend(("PACC", "", "QUIT", ""))
    return "\n".join(lines)


def parse_polar(raw, conditions, sweep):
    """Only PLRADD's converged rows are accepted; absent requested rows stay gaps."""
    if len(raw.encode()) > 200000 or "XFOIL" not in raw or "Version 7.00" not in raw:
        raise ValueError("Unsupported/missing XFOIL polar header")
    operating = re.search(
        r"Mach\s*=\s*([\d.Ee+\-]+)\s+Re\s*=\s*([\d.Ee+\-]+)\s+e\s*(\d+)\s+Ncrit\s*=\s*([\d.Ee+\-]+)",
        raw,
    )
    if not operating:
        raise ValueError("Polar operating-condition header missing")
    mach, re_base, exponent, ncrit = map(float, operating.groups())
    if (
        abs(mach - conditions.mach) > 0.00051
        or abs(re_base * 10**exponent - conditions.reynolds) > 501
        or abs(ncrit - sweep.ncrit) > 0.00051
    ):
        raise ValueError("Polar conditions differ from requested case")
    trip = re.search(
        r"xtrf\s*=\s*([\d.Ee+\-]+)\s*\(top\)\s*([\d.Ee+\-]+)\s*\(bottom\)", raw
    )
    if not trip or any(
        abs(float(value) - requested) > 0.00051
        for value, requested in zip(
            trip.groups(), (sweep.trip_top_xc, sweep.trip_bottom_xc)
        )
    ):
        raise ValueError("Polar transition trips differ from requested case")
    if not re.search(r"\b1\s+1\s+Reynolds number fixed\s+Mach number fixed", raw):
        raise ValueError("Only fixed Re/Mach polars are supported")
    if not re.search(r"alpha\s+CL\s+CD\s+CDp\s+CM", raw):
        raise ValueError("Polar coefficient header missing")
    rows = {}
    started = False
    for line in raw.splitlines():
        if line.strip().startswith("------"):
            started = True
            continue
        if not started or not line.strip():
            continue
        values = line.split()
        if len(values) not in (7, 9):
            raise ValueError("Unsupported polar row shape")
        values = [number(float(v), "finite polar value") for v in values]
        alpha, cl, cd, cdp, cm = values[:5]
        matched = [a for a in sweep.angles_deg if abs(a - alpha) <= 0.00051]
        if len(matched) != 1 or matched[0] in rows or cd < 0:
            raise ValueError("Unexpected/duplicate angle or negative drag in polar")
        rows[matched[0]] = {
            "alpha_deg": matched[0],
            "status": "converged",
            "cl": cl,
            "cd": cd,
            "cd_pressure": cdp,
            "cm_c4": cm,
        }
        # This source's nine-column transition heading disagrees with its data
        # ordering. Preserve raw columns; do not mislabel inferred transition data.
    if not started:
        raise ValueError("Polar row delimiter missing")
    return [
        rows.get(
            a,
            {
                "alpha_deg": a,
                "status": "nonconverged",
                "cl": None,
                "cd": None,
                "cd_pressure": None,
                "cm_c4": None,
            },
        )
        for a in sweep.angles_deg
    ]


def parse_pressure(raw, expected_panels):
    if (
        len(raw.encode()) > 100000
        or not raw.splitlines()
        or "Cp" not in raw.splitlines()[0]
    ):
        raise ValueError("Unsupported pressure file")
    rows = []
    for line in raw.splitlines()[1:]:
        if not line.strip():
            continue
        values = line.split()
        if len(values) != 2:
            raise ValueError("Expected x/c and Cp pressure columns")
        x, cp = (number(float(v), "pressure value") for v in values)
        number(x, "pressure x/c", -0.05, 1.05)
        rows.append({"x_c": x, "cp": cp})
    if len(rows) != expected_panels:
        raise ValueError("Pressure node count differs from requested paneling")
    return rows
