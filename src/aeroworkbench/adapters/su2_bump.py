"""Capture only the preregistered supplied-source Euler channel study."""

import json
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.domain.jobs import (
    GeometryStamp,
    InputFile,
    JobSpec,
    MeshStamp,
    QuantityInput,
    canonical,
)
from aeroworkbench.domain.validation import fields, new_id
from aeroworkbench.workers.contracts import Adapter

from .job_store import file_digest
from .su2 import Su2Binary, file_hash
from .su2_bump_data import (
    FRAME,
    SOURCE_CONFIG_SHA256,
    SOURCE_MESH_SHA256,
    channel_geometry,
    derive_mesh,
    parse_quad_mesh,
    reference_scales,
    steady_policy,
)
from .su2_data import parse_config

PROPOSAL_SHA256 = "2e32daeeb87eb9620c12cbba265702c65216f13b9fac0e2a4c1add5e5f85a9a5"
OBSERVATION_ERRATUM_SHA256 = (
    "2a225143e429740f972b275f041a193c7e760aa50a37dc43ff4ad0c656b6305c"
)
RUNTIME_ERRATUM_SHA256 = (
    "ce69f720e604b9dc37b575e370fc125ae240b71f1291054277f51fdb2bda7b14"
)
ITERATIONS = 2000
MEMORY_STOP_BYTES = 512 * 1024 * 1024
WORK_LIMIT_BYTES = 8 * 1024 * 1024
NATIVE_TIMEOUT_S = 240
TIMEOUT_S = 260  # Overall parent deadline, distinct from the native monitor.
MATERIAL = (
    "SU2 8.6.0 STANDARD_AIR SI defaults gamma1.4, R287.058J/(kg*K); "
    "Euler/slip, no viscosity, turbulence or selected Reynolds number",
)
OVERRIDES = {
    "ITER": "2000",
    "CONV_STARTITER": "2000",
    "MESH_FILENAME": "mesh_channel.su2",
    "HISTORY_OUTPUT": "(ITER, RMS_RES, AERO_COEFF)",
    "HISTORY_WRT_FREQ_INNER": "1",
    "SCREEN_OUTPUT": "(INNER_ITER, RMS_DENSITY, RMS_ENERGY, LIFT, DRAG)",
    "OUTPUT_FILES": "(SURFACE_CSV)",
    "OUTPUT_WRT_FREQ": "(2000)",
    "WRT_SURFACE_OVERWRITE": "YES",
    "WRT_RESTART_COMPACT": "NO",
    "VOLUME_OUTPUT": "(COORDINATES, SOLUTION, PRIMITIVE)",
    "TABULAR_FORMAT": "CSV",
    "CONV_FILENAME": "history",
    "SURFACE_FILENAME": "surface_flow",
}


def adapter_for(binary):
    if not isinstance(binary, Su2Binary):
        raise ValueError("Pinned serial SU2 identity required")
    return Adapter(
        "su2.supplied_bump2d",
        "3",
        "SU2",
        binary.version,
        "analysis",
        "aeroworkbench.workers.su2_bump",
    )


def resource_policy():
    return {
        "serial_cpus": 1,
        "pressure_required": 1,
        "memory_stop_bytes": MEMORY_STOP_BYTES,
        "timeout_s": TIMEOUT_S,
        "native_timeout_s": NATIVE_TIMEOUT_S,
        "maximum_iterations": ITERATIONS,
        "workfile_limit_bytes": WORK_LIMIT_BYTES,
        "workfile_observation": "each native output line and after exit",
        "poll_interval_s": 0.05,
        "hard_os_cap": False,
        "one_heavy_worker": True,
    }


def observation_policy():
    """Fixed observation duration; numerical thresholds remain independent."""
    return {
        "stop_mode": "fixed_iteration_observation_budget",
        "requested_iterations": ITERATIONS,
        "CONV_STARTITER": ITERATIONS,
        "required_history_rows": ITERATIONS,
        "required_screen_rows": ITERATIONS,
        "first_iteration": 0,
        "last_iteration": ITERATIONS - 1,
        "postprocessing_force_window_iteration_ids": [ITERATIONS - 101, ITERATIONS - 1],
    }


def implementation_hashes():
    """Bind capture to the actual portable/native-worker implementation."""
    root = Path(__file__).resolve().parents[1]
    paths = {
        "adapter": Path(__file__),
        "data": root / "adapters/su2_bump_data.py",
        "worker": root / "workers/su2_bump.py",
        "screen_guard": root / "workers/su2.py",
        "quality": root / "domain/cfd_quality.py",
        "monitor": root / "adapters/simulation_process.py",
        "csv_common": root / "adapters/su2_data.py",
        "binary_identity": root / "adapters/su2.py",
    }
    return {name: file_digest(path, 512 * 1024)[1] for name, path in paths.items()}


def _read(path, limit=4 * 1024 * 1024):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Channel input exceeds its byte bound")
    return raw


def run_configuration(source):
    if file_hash(source) != SOURCE_CONFIG_SHA256:
        raise ValueError("Exact official bump source configuration required")
    original = parse_config(source)
    lines, remaining = [], dict(OVERRIDES)
    for line in source.decode("ascii").splitlines():
        key = line.split("%", 1)[0].strip().split("=", 1)[0].strip()
        if key in remaining:
            line = f"{key}= {remaining.pop(key)}"
        lines.append(line)
    lines.append("% AeroWorkbench preregistered observation/output controls")
    lines.extend(f"{key}= {value}" for key, value in remaining.items())
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if parse_config(raw) != {**original, **OVERRIDES}:
        raise ValueError("Unsupported change to supplied channel configuration")
    return raw


def quantities():
    source = "Pinned official Inviscid_Bump config; total-inlet/static-outlet case"
    return (
        tuple(
            QuantityInput(name, value, unit, source)
            for name, value, unit in (
                ("initial_reference_Mach", 0.5, "1"),
                ("alpha", 0.0, "deg"),
                ("inlet_total_pressure", 102010.0, "Pa"),
                ("inlet_total_temperature", 288.6, "K"),
                ("outlet_static_pressure", 101300.0, "Pa"),
                ("freestream_reference_pressure", 101300.0, "Pa"),
                ("freestream_reference_temperature", 288.0, "K"),
            )
        ),
        tuple(
            QuantityInput(name, value, unit, source)
            for name, value, unit in (
                ("area", 1.0, "m^2"),
                ("length", 1.0, "m"),
                ("moment_origin_x", 0.25, "m"),
                ("moment_origin_y", 0.0, "m"),
                ("moment_origin_z", 0.0, "m"),
            )
        ),
    )


def _policy_data():
    return json.loads(canonical(asdict(steady_policy())))


def capture_case(
    directory,
    binary,
    reference_dir,
    stride,
    *,
    domain_extension=False,
    project_id=None,
    revision_id=None,
):
    """Return immutable JobSpec and source paths; never launch an engine."""
    adapter = adapter_for(binary)
    binary.verify_file()
    reference = Path(reference_dir)
    source = _read(reference / "inv_channel.cfg", 64 * 1024)
    original_mesh = _read(reference / "mesh_channel_256x128.su2")
    proposal = _read(reference / "proposal.json", 256 * 1024)
    erratum = _read(reference / "observation-budget-erratum.json", 256 * 1024)
    budget = _read(reference / "runtime-budget-erratum.json", 256 * 1024)
    if file_hash(proposal) != PROPOSAL_SHA256:
        raise ValueError("Frozen channel proposal changed")
    if file_hash(erratum) != OBSERVATION_ERRATUM_SHA256:
        raise ValueError("Frozen channel observation-budget erratum changed")
    if file_hash(budget) != RUNTIME_ERRATUM_SHA256:
        raise ValueError("Frozen channel runtime-budget erratum changed")
    mesh_raw, controls = derive_mesh(
        original_mesh, stride, domain_extension=domain_extension
    )
    geometry_raw = canonical(channel_geometry()).encode()
    data = {
        "geometry.json": (geometry_raw, "geometry"),
        "source.cfg": (source, "reference"),
        "source_mesh.su2": (original_mesh, "reference"),
        "mesh_channel.su2": (mesh_raw, "mesh"),
        "run.cfg": (run_configuration(source), "configuration"),
        "proposal.json": (proposal, "reference"),
        "observation-budget-erratum.json": (erratum, "reference"),
        "runtime-budget-erratum.json": (budget, "reference"),
        "build-receipt.json": (_read(binary.receipt_path, 256 * 1024), "reference"),
    }
    operating, references = quantities()
    spec = JobSpec(
        new_id(),
        new_id(),
        GeometryStamp(
            project_id or new_id(),
            revision_id or new_id(),
            file_hash(geometry_raw),
            "surface_coordinates",
            "m",
            FRAME,
            "deg",
        ),
        adapter.id,
        adapter.version,
        "SU2",
        binary.version,
        "analysis",
        FRAME,
        "SI_explicit_quantities",
        operating,
        references,
        MATERIAL,
        tuple(
            InputFile(name, file_hash(raw), len(raw), role)
            for name, (raw, role) in data.items()
        ),
        canonical(
            {
                "binary": asdict(binary),
                "controls": controls,
                "proposal_sha256": PROPOSAL_SHA256,
                "observation_budget_erratum_sha256": OBSERVATION_ERRATUM_SHA256,
                "runtime_budget_erratum_sha256": RUNTIME_ERRATUM_SHA256,
                "observation_policy": observation_policy(),
                "resource_policy": resource_policy(),
                "scales": reference_scales(),
                "steady_policy": _policy_data(),
                "implementation_sha256": implementation_hashes(),
            }
        ),
        mesh=MeshStamp(new_id(), file_hash(mesh_raw)),
        timeout_s=TIMEOUT_S,
        estimated_memory_bytes=256 * 1024 * 1024,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, (raw, _) in data.items():
        sources[name] = directory / name
        sources[name].write_bytes(raw)
    return spec, sources


def verify_case(spec, directory):
    """Reconstruct every derived byte and reject weakened policy/source inputs."""
    settings = fields(
        json.loads(spec.settings_json),
        (
            "binary",
            "controls",
            "proposal_sha256",
            "observation_budget_erratum_sha256",
            "runtime_budget_erratum_sha256",
            "observation_policy",
            "resource_policy",
            "scales",
            "steady_policy",
            "implementation_sha256",
        ),
        "Bump settings",
    )
    binary = Su2Binary(
        **fields(settings["binary"], Su2Binary.__dataclass_fields__, "SU2 binary")
    )
    adapter_for(binary).validate_spec(spec)
    if (
        settings["proposal_sha256"] != PROPOSAL_SHA256
        or settings["observation_budget_erratum_sha256"] != OBSERVATION_ERRATUM_SHA256
        or settings["runtime_budget_erratum_sha256"] != RUNTIME_ERRATUM_SHA256
        or settings["observation_policy"] != observation_policy()
        or settings["resource_policy"] != resource_policy()
        or settings["scales"] != reference_scales()
        or settings["steady_policy"] != _policy_data()
        or settings["implementation_sha256"] != implementation_hashes()
        or spec.timeout_s != TIMEOUT_S
        or spec.estimated_memory_bytes != 256 * 1024 * 1024
        or spec.frame != FRAME
        or spec.unit_convention != "SI_explicit_quantities"
        or spec.material_sources != MATERIAL
        or (spec.operating_conditions, spec.reference_quantities) != quantities()
    ):
        raise ValueError("Frozen channel controls, resources or source code differ")
    inventory = {
        "geometry.json": "geometry",
        "source.cfg": "reference",
        "source_mesh.su2": "reference",
        "mesh_channel.su2": "mesh",
        "run.cfg": "configuration",
        "proposal.json": "reference",
        "observation-budget-erratum.json": "reference",
        "runtime-budget-erratum.json": "reference",
        "build-receipt.json": "reference",
    }
    if {item.name: item.role for item in spec.inputs} != inventory:
        raise ValueError("Exact channel input inventory required")
    raw = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if file_digest(path, 4 * 1024 * 1024) != (item.bytes, item.sha256):
            raise ValueError("Captured channel input changed")
        raw[item.name] = _read(path)
    controls = settings["controls"]
    if not isinstance(controls, dict):
        raise ValueError("Explicit registered channel controls required")
    derived, expected = derive_mesh(
        raw["source_mesh.su2"],
        controls.get("source_stride"),
        domain_extension=controls.get("domain_extension"),
    )
    geometry = spec.geometry
    if (
        controls != expected
        or raw["mesh_channel.su2"] != derived
        or raw["run.cfg"] != run_configuration(raw["source.cfg"])
        or file_hash(raw["proposal.json"]) != PROPOSAL_SHA256
        or file_hash(raw["observation-budget-erratum.json"])
        != OBSERVATION_ERRATUM_SHA256
        or file_hash(raw["runtime-budget-erratum.json"]) != RUNTIME_ERRATUM_SHA256
        or file_hash(raw["source_mesh.su2"]) != SOURCE_MESH_SHA256
        or file_hash(raw["source.cfg"]) != SOURCE_CONFIG_SHA256
        or file_hash(raw["build-receipt.json"]) != binary.receipt_sha256
        or raw["geometry.json"] != canonical(channel_geometry()).encode()
        or geometry.sha256 != file_hash(raw["geometry.json"])
        or (
            geometry.representation,
            geometry.length_unit,
            geometry.frame,
            geometry.angle_unit,
        )
        != ("surface_coordinates", "m", FRAME, "deg")
        or spec.mesh is None
        or spec.mesh.sha256 != file_hash(derived)
    ):
        raise ValueError("Channel source/geometry/mesh/configuration identity differs")
    return binary, parse_quad_mesh(derived), controls
