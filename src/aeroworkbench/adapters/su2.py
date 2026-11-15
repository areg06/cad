"""Pinned serial SU2 benchmark capture; no generic CFD/configuration execution."""

import json
import os
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from aeroworkbench.domain.jobs import (
    GeometryStamp,
    InputFile,
    JobSpec,
    MeshStamp,
    QuantityInput,
    canonical,
    digest,
    sha256,
)
from aeroworkbench.domain.validation import fields, new_id
from aeroworkbench.workers.contracts import Adapter

from .job_store import file_digest, read_json, write_json
from .su2_data import (
    REFERENCE_CONFIG_SHA256,
    REFERENCE_MESH_SHA256,
    SOURCE_COMMIT,
    SOURCE_VERSION,
    parse_config,
    parse_mesh,
    reference_scales,
)

ARCHIVE_SHA256 = "75c06a9542a1b9c621acea9a60e1c37bead9ac84a19c9a3b3f4d899a958445c1"
PROPOSAL_SHA256 = "11ce11e817de3d5fe01e1700a1d4994b385393dd02a9d3aced48cbe01d7bc460"
ERRATUM_SHA256 = "d06c5ee851ec0bb6b7c3edb2ded5ef706f3f2447c95dcb4b829dabf86c356a39"
CAPTURE_OVERRIDES = {
    "HISTORY_OUTPUT": "(ITER, RMS_RES, AERO_COEFF)",
    "HISTORY_WRT_FREQ_INNER": "1",
    "OUTPUT_FILES": "(SURFACE_CSV)",
    "OUTPUT_WRT_FREQ": "(1000)",
    "VOLUME_OUTPUT": "(COORDINATES, SOLUTION, PRIMITIVE)",
    "WRT_SURFACE_OVERWRITE": "YES",
    "WRT_RESTART_COMPACT": "NO",
    "TABULAR_FORMAT": "CSV",
    "CONV_FILENAME": "history",
    "SURFACE_FILENAME": "surface_flow",
}
MATERIAL = (
    "SU2 v8.6.0 STANDARD_AIR SI defaults: gamma1.4, R287.058 J/(kg*K); "
    "Euler inviscid; no Reynolds number, viscosity or turbulence model",
)
MODES = {"release_regression": 21, "convergence": 1000}
MEMORY_STOP_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True)
class Su2Binary:
    path: str
    sha256: str
    receipt_path: str
    receipt_sha256: str

    def __post_init__(self):
        sha256(self.sha256)
        sha256(self.receipt_sha256)
        if not all(Path(p).is_absolute() for p in (self.path, self.receipt_path)):
            raise ValueError("Absolute local SU2 binary/build receipt required")

    @property
    def version(self):
        return f"{SOURCE_VERSION};arm64;serial;sha256={self.sha256}"

    @property
    def adapter(self):
        return Adapter(
            "su2.supplied_euler2d",
            "1",
            "SU2",
            self.version,
            "analysis",
            "aeroworkbench.workers.su2",
        )

    def verify_file(self):
        path, receipt = Path(self.path), Path(self.receipt_path)
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError("Native serial SU2 executable unavailable")
        if file_digest(path, 128 * 1024 * 1024)[1] != self.sha256:
            raise ValueError("SU2 binary changed; recapture its identity")
        if file_digest(receipt, 256 * 1024)[1] != self.receipt_sha256:
            raise ValueError("SU2 build receipt changed")
        data = read_json(receipt)
        required = {
            "schema_version": 1,
            "engine": "SU2",
            "source_version": SOURCE_VERSION,
            "source_commit": SOURCE_COMMIT,
            "source_archive_sha256": ARCHIVE_SHA256,
            "architecture": "arm64",
            "binary_sha256": self.sha256,
            "help_probe_exit": 0,
        }
        if any(data.get(k) != v for k, v in required.items()) or data.get(
            "features"
        ) != {"mpi": False, "openmp": False, "autodiff": False}:
            raise ValueError("Matching native serial source/build receipt required")


def inspect_binary(path, receipt_path, work_dir):
    """Use actual --help, not an invented --version or a driver-starting dryrun."""
    path, receipt = (
        Path(path).resolve(strict=True),
        Path(receipt_path).resolve(strict=True),
    )
    binary = Su2Binary(
        str(path),
        file_digest(path, 128 * 1024 * 1024)[1],
        str(receipt),
        file_digest(receipt, 256 * 1024)[1],
    )
    binary.verify_file()
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=False)
    run = subprocess.run(
        [str(path), "--help"],
        cwd=work,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=5,
        env={"PATH": os.defpath, "OMP_NUM_THREADS": "1"},
    )
    output = run.stdout + run.stderr
    if (
        run.returncode != 0
        or len(output) > 65536
        or f"SU2 v{SOURCE_VERSION}".encode() not in output
    ):
        raise ValueError("SU2 --help probe failed")
    (work / "help.log").write_bytes(output)
    write_json(work / "probe.json", asdict(binary))
    return binary


def run_configuration(source, mode):
    """Change only preregistered iteration/capture keys; retain source comments."""
    if mode not in MODES:
        raise ValueError("Known supplied-benchmark mode required")
    if file_hash(source) != REFERENCE_CONFIG_SHA256:
        raise ValueError("Exact release-matched Roe source configuration required")
    original = parse_config(source)
    overrides = {
        **CAPTURE_OVERRIDES,
        "ITER": str(MODES[mode]),
        "MESH_FILENAME": "mesh_NACA0012_inv.su2",
    }
    lines, remaining = [], dict(overrides)
    for line in source.decode("ascii").splitlines():
        active = line.split("%", 1)[0].strip()
        key = active.split("=", 1)[0].strip()
        if key in remaining:
            line = f"{key}= {remaining.pop(key)}"
        lines.append(line)
    lines += ["% AeroWorkbench: preregistered capture-only additions"]
    lines += [f"{k}= {v}" for k, v in remaining.items()]
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if parse_config(raw) != {**original, **overrides}:
        raise ValueError("Derived configuration changed unsupported keys")
    return raw


def file_hash(raw):
    import hashlib

    return hashlib.sha256(raw).hexdigest()


def quantities():
    operating = (
        ("Mach", 0.8, "1"),
        ("alpha", 1.25, "deg"),
        ("freestream_pressure", 101325.0, "Pa"),
        ("freestream_temperature", 288.15, "K"),
    )
    references = (
        ("area", 1.0, "m^2"),
        ("chord", 1.0, "m"),
        ("moment_origin_x", 0.25, "m"),
        ("moment_origin_y", 0.0, "m"),
        ("moment_origin_z", 0.0, "m"),
    )
    source = f"pinned SU2 {SOURCE_COMMIT} TestCases/euler/naca0012 Roe cfg"
    return tuple(
        tuple(QuantityInput(n, v, u, source) for n, v, u in group)
        for group in (operating, references)
    )


def capture_case(directory, binary, reference_dir, mode, *, timeout_s=120):
    """Capture the exact supplied mesh, never regenerate a generic NACA profile."""
    if not isinstance(binary, Su2Binary):
        raise ValueError("Pinned native SU2 identity required")
    binary.verify_file()
    reference = Path(reference_dir)
    source = (reference / "regression-roe.cfg").read_bytes()
    proposal = (reference / "proposal.json").read_bytes()
    erratum = (reference / "surface-format-erratum.json").read_bytes()
    mesh_raw = (reference / "mesh_NACA0012_inv.su2").read_bytes()
    if (
        file_hash(mesh_raw) != REFERENCE_MESH_SHA256
        or file_hash(proposal) != PROPOSAL_SHA256
        or file_hash(erratum) != ERRATUM_SHA256
    ):
        raise ValueError("Frozen supplied mesh/proposal changed; refuse before launch")
    mesh = parse_mesh(mesh_raw)
    geometry = canonical(mesh.wall_geometry()).encode()
    data = {
        "geometry.json": (geometry, "geometry"),
        "mesh_NACA0012_inv.su2": (mesh_raw, "mesh"),
        "source.cfg": (source, "reference"),
        "run.cfg": (run_configuration(source, mode), "configuration"),
        "proposal.json": (proposal, "reference"),
        "surface-format-erratum.json": (erratum, "reference"),
        "build-receipt.json": (Path(binary.receipt_path).read_bytes(), "reference"),
    }
    operating, references = quantities()
    spec = JobSpec(
        new_id(),
        new_id(),
        GeometryStamp(
            new_id(),
            new_id(),
            file_hash(geometry),
            "airfoil_coordinates",
            "m",
            "airfoil_xy_aft_up",
            "deg",
        ),
        binary.adapter.id,
        binary.adapter.version,
        "SU2",
        binary.version,
        "analysis",
        "airfoil_xy_aft_up",
        "SI_explicit_quantities",
        operating,
        references,
        MATERIAL,
        tuple(
            InputFile(n, file_hash(raw), len(raw), role)
            for n, (raw, role) in data.items()
        ),
        canonical(
            {
                "binary": asdict(binary),
                "mode": mode,
                "proposal_sha256": PROPOSAL_SHA256,
                "erratum_sha256": ERRATUM_SHA256,
                "resource_policy": resource_policy(),
                "scales": reference_scales(),
            }
        ),
        mesh=MeshStamp(new_id(), REFERENCE_MESH_SHA256),
        timeout_s=timeout_s,
        estimated_memory_bytes=256 * 1024 * 1024,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, (raw, _) in data.items():
        sources[name] = directory / name
        sources[name].write_bytes(raw)
    return spec, sources


def resource_policy():
    return {
        "serial_cpus": 1,
        "memory_stop_bytes": MEMORY_STOP_BYTES,
        "pressure_required": 1,
        "poll_interval_s": 0.05,
        "hard_os_cap": False,
        "divergence_guard": "nonfinite screen numeric or abs(CL/CD)>10000",
    }


def verify_case(spec, directory):
    """Validate inputs and duplicated provenance before starting any solver."""
    settings = fields(
        json.loads(spec.settings_json),
        (
            "binary",
            "mode",
            "proposal_sha256",
            "erratum_sha256",
            "resource_policy",
            "scales",
        ),
        "SU2 settings",
    )
    binary = Su2Binary(
        **fields(settings["binary"], Su2Binary.__dataclass_fields__, "SU2 binary")
    )
    binary.adapter.validate_spec(spec)
    mode = settings["mode"]
    if (
        mode not in MODES
        or settings["proposal_sha256"] != PROPOSAL_SHA256
        or settings["erratum_sha256"] != ERRATUM_SHA256
        or settings["resource_policy"] != resource_policy()
        or settings["scales"] != reference_scales()
        or (spec.operating_conditions, spec.reference_quantities) != quantities()
        or spec.material_sources != MATERIAL
        or spec.frame != "airfoil_xy_aft_up"
        or spec.unit_convention != "SI_explicit_quantities"
        or spec.mesh is None
        or spec.mesh.sha256 != REFERENCE_MESH_SHA256
    ):
        raise ValueError("SU2 case conventions/conditions/resources differ")
    expected = {
        "geometry.json": "geometry",
        "mesh_NACA0012_inv.su2": "mesh",
        "source.cfg": "reference",
        "run.cfg": "configuration",
        "proposal.json": "reference",
        "surface-format-erratum.json": "reference",
        "build-receipt.json": "reference",
    }
    if {i.name: i.role for i in spec.inputs} != expected:
        raise ValueError("Exact SU2 benchmark input inventory required")
    raw = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if file_digest(path, 4 * 1024 * 1024) != (item.bytes, item.sha256):
            raise ValueError("SU2 captured input changed")
        raw[item.name] = path.read_bytes()
    if (
        file_hash(raw["proposal.json"]) != PROPOSAL_SHA256
        or file_hash(raw["surface-format-erratum.json"]) != ERRATUM_SHA256
        or file_hash(raw["build-receipt.json"]) != binary.receipt_sha256
        or file_hash(raw["mesh_NACA0012_inv.su2"]) != REFERENCE_MESH_SHA256
        or raw["run.cfg"] != run_configuration(raw["source.cfg"], mode)
    ):
        raise ValueError("SU2 source/mesh/proposal/configuration identity mismatch")
    mesh = parse_mesh(raw["mesh_NACA0012_inv.su2"])
    geometry = spec.geometry
    if (
        raw["geometry.json"] != canonical(mesh.wall_geometry()).encode()
        or geometry.sha256 != digest(mesh.wall_geometry())
        or (
            geometry.representation,
            geometry.length_unit,
            geometry.frame,
            geometry.angle_unit,
        )
        != ("airfoil_coordinates", "m", spec.frame, "deg")
    ):
        raise ValueError("SU2 wall geometry differs from exact supplied mesh")
    return binary, mode, mesh
