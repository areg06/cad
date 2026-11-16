"""Capture the unchanged official release 3D Euler ONERA M6 benchmark."""

import json
from dataclasses import asdict
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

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
from .su2_data import parse_config
from .su2_wing_data import (
    CONFIG_SHA256,
    MAX_BYTES,
    MESH_NAME,
    MESH_SHA256,
    extract_wall_geometry,
    reference_scales,
)

PROPOSAL_SHA256 = "0b7253d81c717dd1c26311c81e9f18e03752a8cf550ffbba1031e50ea5a9d3b8"
EXECUTION_PLAN_SHA256 = (
    "6d87377d48b5f6c0d59e8f6a349e80738db537634ba83dba86398d64b6ea8ef0"
)
MESH_ORDERING_ERRATUM_SHA256 = (
    "7bfb9ec98cdafd4c58f0367e6df4d4cf17052f26aaab25f5dfc24640fc588dce"
)
PRISM_ORDERING = "su2_native"
MODES = {"release_regression": (11, 120, 260), "convergence": (2000, 600, 740)}
MEMORY_STOP_BYTES = 512 * 1024 * 1024
WORK_BYTES = 16 * 1024 * 1024
CAPTURE_OVERRIDES = {
    "HISTORY_OUTPUT": "(ITER, RMS_RES, AERO_COEFF)",
    "HISTORY_WRT_FREQ_INNER": "1",
    "OUTPUT_FILES": "(SURFACE_CSV)",
    "OUTPUT_WRT_FREQ": "2000",
    "WRT_SURFACE_OVERWRITE": "YES",
    "WRT_RESTART_COMPACT": "NO",
    "VOLUME_OUTPUT": "(COORDINATES, SOLUTION, PRIMITIVE)",
    "TABULAR_FORMAT": "CSV",
    "CONV_FILENAME": "history",
    "SURFACE_FILENAME": "surface_flow",
}
MATERIAL = (
    "Exact SU2 v8.6.0 TestCases ONERA M6 Euler/slip STANDARD_AIR SI; "
    "gamma1.4,R287.058 J/(kg*K); no viscosity or turbulence model",
)
SOURCE_ID = str(
    uuid5(NAMESPACE_URL, "https://github.com/su2code/TestCases/" + MESH_SHA256)
)


def adapter_for(binary):
    if not isinstance(binary, Su2Binary):
        raise ValueError("Pinned native serial SU2 identity required")
    return Adapter(
        "su2.supplied_euler3d",
        "2",
        "SU2",
        binary.version,
        "analysis",
        "aeroworkbench.workers.su2_wing",
        workspace_bytes=WORK_BYTES,
    )


def resource_policy(mode):
    if mode not in MODES:
        raise ValueError("Known release 3D case mode required")
    return {
        "parser_timeout_s": 120,
        "native_timeout_s": MODES[mode][1],
        "job_timeout_s": MODES[mode][2],
        "memory_stop_bytes": MEMORY_STOP_BYTES,
        "pressure_required": 1,
        "minimum_disk_free_bytes": MEMORY_STOP_BYTES,
        "work_total_limit_bytes": WORK_BYTES,
        "serial_cpus": 1,
        "poll_interval_s": 0.05,
        "hard_os_cap": False,
        "stage_order": [
            "independent_hybrid_mesh_verifier",
            "native_SU2",
            "postprocess",
        ],
    }


def run_configuration(source, mode):
    if mode not in MODES or file_hash(source) != CONFIG_SHA256:
        raise ValueError("Exact release-matched ONERA M6 configuration/mode required")
    original = parse_config(source)
    if original.get("MESH_FILENAME") != MESH_NAME:
        raise ValueError("Unchanged original mesh filename required")
    overrides = {**CAPTURE_OVERRIDES, "ITER": str(MODES[mode][0])}
    remaining, lines = dict(overrides), []
    for line in source.decode("ascii").splitlines():
        key = line.split("%", 1)[0].strip().split("=", 1)[0].strip()
        if key in remaining:
            line = f"{key}= {remaining.pop(key)}"
        lines.append(line)
    lines += [
        "% AeroWorkbench: prospectively registered iteration/capture-only additions"
    ]
    lines += [f"{k}= {v}" for k, v in remaining.items()]
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if parse_config(raw) != {**original, **overrides}:
        raise ValueError("Derived configuration changed unsupported keys")
    return raw


def quantities():
    source = "Exact pinned SU2 8.6 TestCases ONERA M6 configuration"
    operating = (
        ("Mach", 0.8395, "1"),
        ("alpha", 3.06, "deg"),
        ("beta", 0.0, "deg"),
        ("freestream_pressure", 101325.0, "Pa"),
        ("freestream_temperature", 288.15, "K"),
    )
    references = (
        ("area_input_native_automatic", 0.0, "m^2"),
        ("length", 1.0, "m"),
        ("moment_origin_x", 0.25, "m"),
        ("moment_origin_y", 0.0, "m"),
        ("moment_origin_z", 0.0, "m"),
    )
    return tuple(
        tuple(QuantityInput(n, v, u, source) for n, v, u in group)
        for group in (operating, references)
    )


def capture_case(directory, binary, reference_dir, mode, *, timeout_s=None):
    """Capture hashes and bounded WING coordinates; no full graph or native solve."""
    adapter = adapter_for(binary)
    binary.verify_file()
    if mode not in MODES or timeout_s not in (None, MODES[mode][2]):
        raise ValueError("Frozen mode-specific overall deadline required")
    reference = Path(reference_dir)
    source = (reference / "source.cfg").read_bytes()
    mesh = (reference / MESH_NAME).read_bytes()
    proposal = (reference / "reference/proposal.json").read_bytes()
    plan = (reference / "execution-plan.json").read_bytes()
    erratum = (reference / "mesh-ordering-erratum.json").read_bytes()
    if (
        file_hash(proposal) != PROPOSAL_SHA256
        or file_hash(plan) != EXECUTION_PLAN_SHA256
        or file_hash(erratum) != MESH_ORDERING_ERRATUM_SHA256
    ):
        raise ValueError("Frozen 3D reference/execution plan changed")
    geometry = canonical(extract_wall_geometry(mesh)).encode()
    data = {
        "geometry.json": (geometry, "geometry"),
        MESH_NAME: (mesh, "mesh"),
        "source.cfg": (source, "reference"),
        "run.cfg": (run_configuration(source, mode), "configuration"),
        "proposal.json": (proposal, "reference"),
        "execution-plan.json": (plan, "reference"),
        "mesh-ordering-erratum.json": (erratum, "reference"),
        "build-receipt.json": (Path(binary.receipt_path).read_bytes(), "reference"),
    }
    operating, references = quantities()
    spec = JobSpec(
        new_id(),
        SOURCE_ID,
        GeometryStamp(
            SOURCE_ID,
            SOURCE_ID,
            file_hash(geometry),
            "surface_coordinates",
            "m",
            "cfd_aft_right_up",
            "deg",
        ),
        adapter.id,
        adapter.version,
        "SU2",
        binary.version,
        "analysis",
        "cfd_aft_right_up",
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
                "execution_plan_sha256": EXECUTION_PLAN_SHA256,
                "mesh_ordering_erratum_sha256": MESH_ORDERING_ERRATUM_SHA256,
                "prism_ordering": PRISM_ORDERING,
                "resource_policy": resource_policy(mode),
                "scales": reference_scales(),
            }
        ),
        mesh=MeshStamp(SOURCE_ID, MESH_SHA256),
        timeout_s=MODES[mode][2],
        estimated_memory_bytes=MEMORY_STOP_BYTES,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, (raw, _) in data.items():
        sources[name] = directory / name
        sources[name].write_bytes(raw)
    return spec, sources


def verify_case(spec, directory):
    settings = fields(
        json.loads(spec.settings_json),
        (
            "binary",
            "mode",
            "proposal_sha256",
            "execution_plan_sha256",
            "mesh_ordering_erratum_sha256",
            "prism_ordering",
            "resource_policy",
            "scales",
        ),
        "3D SU2 settings",
    )
    binary = Su2Binary(
        **fields(settings["binary"], Su2Binary.__dataclass_fields__, "SU2 binary")
    )
    adapter_for(binary).validate_spec(spec)
    mode = settings["mode"]
    if (
        mode not in MODES
        or settings["proposal_sha256"] != PROPOSAL_SHA256
        or settings["execution_plan_sha256"] != EXECUTION_PLAN_SHA256
        or settings["mesh_ordering_erratum_sha256"] != MESH_ORDERING_ERRATUM_SHA256
        or settings["prism_ordering"] != PRISM_ORDERING
        or settings["resource_policy"] != resource_policy(mode)
        or settings["scales"] != reference_scales()
        or (spec.operating_conditions, spec.reference_quantities) != quantities()
        or spec.material_sources != MATERIAL
        or spec.frame != "cfd_aft_right_up"
        or spec.unit_convention != "SI_explicit_quantities"
        or spec.timeout_s != MODES[mode][2]
        or spec.estimated_memory_bytes != MEMORY_STOP_BYTES
        or spec.case_id != SOURCE_ID
        or spec.mesh is None
        or spec.mesh.sha256 != MESH_SHA256
        or spec.mesh.id != SOURCE_ID
    ):
        raise ValueError("3D SU2 case conventions/conditions/resources differ")
    expected = {
        "geometry.json": "geometry",
        MESH_NAME: "mesh",
        "source.cfg": "reference",
        "run.cfg": "configuration",
        "proposal.json": "reference",
        "execution-plan.json": "reference",
        "mesh-ordering-erratum.json": "reference",
        "build-receipt.json": "reference",
    }
    if {i.name: i.role for i in spec.inputs} != expected:
        raise ValueError("Exact release 3D input inventory required")
    raw = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if file_digest(path, MAX_BYTES) != (item.bytes, item.sha256):
            raise ValueError("3D SU2 captured input changed")
        raw[item.name] = path.read_bytes()
    if (
        file_hash(raw["proposal.json"]) != PROPOSAL_SHA256
        or file_hash(raw["execution-plan.json"]) != EXECUTION_PLAN_SHA256
        or file_hash(raw["mesh-ordering-erratum.json"]) != MESH_ORDERING_ERRATUM_SHA256
        or file_hash(raw["build-receipt.json"]) != binary.receipt_sha256
        or raw["run.cfg"] != run_configuration(raw["source.cfg"], mode)
    ):
        raise ValueError("3D source/configuration/proposal identity mismatch")
    geometry = extract_wall_geometry(raw[MESH_NAME])
    stamp = spec.geometry
    if (
        raw["geometry.json"] != canonical(geometry).encode()
        or stamp.sha256 != file_hash(raw["geometry.json"])
        or (
            stamp.project_id,
            stamp.revision_id,
            stamp.representation,
            stamp.length_unit,
            stamp.frame,
            stamp.angle_unit,
        )
        != (SOURCE_ID, SOURCE_ID, "surface_coordinates", "m", spec.frame, "deg")
    ):
        raise ValueError("3D supplied WING surface geometry identity mismatch")
    return binary, mode, geometry
