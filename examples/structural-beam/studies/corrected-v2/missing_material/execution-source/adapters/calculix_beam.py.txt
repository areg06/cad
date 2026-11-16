"""Capture the registered SI cantilever and finite invalid-setup diagnostics."""

import hashlib
import json
from dataclasses import asdict, replace
from pathlib import Path

from aeroworkbench.domain.jobs import (
    GeometryStamp,
    InputFile,
    JobSpec,
    MeshStamp,
    QuantityInput,
    canonical,
)
from aeroworkbench.domain.structures import (
    STRUCTURAL_FRAME,
    IsotropicMaterial,
    RectangularBeam,
)
from aeroworkbench.domain.validation import fields, new_id, stable_id
from aeroworkbench.workers.contracts import Adapter

from .calculix_beam_input import generate_deck, verify_deck
from .calculix_beam_mesh import generate_mesh, mesh_from_dict, verify_mesh
from .calculix_runtime import CalculixBinary
from .job_store import file_digest

PROPOSAL_SHA256 = "7e24294230199cc100b540e38fbc1261f8df4491b1cd2bb9cb88f0d5f06984a4"
NEGATIVE_SHA256 = "afd742c5d7aa4da61c03ad7e455349c526c2a714a96cad7640b4627c1d11e3f7"
RUNTIME_SHA256 = "90e4c5538adcb44d062386f59671329cdf0e6915dde43c91b0a756709626729f"
MESH_FAMILY_SHA256 = (
    "a90b9ad6ab3dd94d8403acce6d8f233e4a0ccf2ef4fff5b7808d5f48d916fdfc"
)
LEVELS = {"coarse": (20, 2, 2), "medium": (30, 3, 3), "fine": (40, 4, 4)}
MODES = {"normal", "underconstrained", "missing_material"}
MEMORY_BYTES = 512 * 1024 * 1024
WORK_BYTES = 16 * 1024 * 1024
SOURCE_FILES = (
    "domain/structures.py",
    "domain/jobs.py",
    "adapters/calculix_runtime.py",
    "adapters/calculix_beam_mesh.py",
    "adapters/calculix_beam_input.py",
    "adapters/calculix_beam_data.py",
    "adapters/calculix_beam.py",
    "workers/calculix_beam.py",
    "adapters/simulation_process.py",
)


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(raw):
    return (canonical(raw) + "\n").encode()


def _read(path, limit=4 * 1024 * 1024):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError("Regular unlinked captured input required")
    with p.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Structural input exceeds bound")
    return raw


def implementation_hashes():
    root = Path(__file__).resolve().parents[1]
    return {name: _hash((root / name).read_bytes()) for name in SOURCE_FILES}


def adapter_for(binary, *, diagnostic=False):
    if not isinstance(binary, CalculixBinary) or type(diagnostic) is not bool:
        raise ValueError(
            "Pinned native CalculiX identity and explicit profile required"
        )
    return Adapter(
        "calculix.beam_diagnostic" if diagnostic else "calculix.cantilever3d",
        "2",
        "CalculiX",
        binary.version,
        "analysis",
        "aeroworkbench.workers.calculix_beam",
        workspace_bytes=WORK_BYTES,
    )


def resource_policy(mode):
    if mode not in MODES:
        raise ValueError("Registered structural mode required")
    return {
        "native_timeout_s": 120 if mode == "normal" else 30,
        "parent_timeout_s": 140 if mode == "normal" else 50,
        "sampled_memory_stop_bytes": MEMORY_BYTES,
        "workfile_limit_bytes": WORK_BYTES,
        "pressure_required": 1,
        "serial_jobs": True,
    }


def protocol(raw):
    if _hash(raw) != PROPOSAL_SHA256:
        raise ValueError("Selected structural proposal changed")
    p = json.loads(raw)
    g, m = p["geometry"], p["material"]
    beam = RectangularBeam(g["length_m"], g["width_m"], g["height_m"])
    material = IsotropicMaterial(
        m["name"], m["E_Pa"], m["poisson_ratio"], m["density_kg_m3"], m["source"]
    )
    return p, beam, material, p["load"]["total_force_N"][2]


def quantities(beam, material, force):
    source = "Selected structural-beam proposal " + PROPOSAL_SHA256
    operating = (QuantityInput("tip_force_z", force, "N", source),)
    reference = tuple(
        QuantityInput(name, value, unit, source)
        for name, value, unit in (
            ("length", beam.length_m, "m"),
            ("width", beam.width_m, "m"),
            ("height", beam.height_m, "m"),
            ("area", beam.area_m2, "m^2"),
            ("second_moment_y", beam.second_moment_y_m4, "m^4"),
            ("youngs_modulus", material.youngs_modulus_Pa, "Pa"),
            ("poisson_ratio", material.poisson_ratio, "1"),
            ("density", material.density_kg_m3, "kg/m^3"),
        )
    )
    return operating, reference


def diagnostic_deck(normal, mode):
    if mode == "normal":
        return normal
    remove = (
        {"*BOUNDARY"}
        if mode == "underconstrained"
        else {"*MATERIAL", "*ELASTIC", "*DENSITY"}
    )
    if mode not in MODES:
        raise ValueError("Unknown negative fixture")
    lines, skipping = [], False
    for line in normal.decode("ascii").splitlines(keepends=True):
        if line.startswith("*") and not line.startswith("**"):
            skipping = line.split(",", 1)[0].strip().upper() in remove
        if not skipping:
            lines.append(line)
    return "".join(lines).encode("ascii")


def _geometry(beam, component_id):
    stable_id(component_id, "structural component")
    return {
        "schema_version": 1,
        "component_id": component_id,
        "geometry": beam.to_dict(),
        "source": "mathematical verification primitive; no CAD association",
    }


def supported_sampling(mesh):
    """Exclude the demonstrated one-layer sampling-null mechanism.

    This necessary restriction applies to this bounded tensor family; it is not
    a general FE stiffness-rank certificate. Geometry checks remain separate.
    """
    if min(mesh.divisions) < 2:
        raise ValueError("Unsupported C3D20R sampling: one-layer zero-energy risk")
    if mesh.divisions not in LEVELS.values():
        raise ValueError("Only the corrected registered tensor family is supported")
    return {
        "status": "PASS_SUPPORTED_PROFILE",
        "minimum_divisions_xyz": 2,
        "scope": "registered affine family only; no general stiffness-rank claim",
    }


def capture_case(
    directory,
    binary,
    reference_dir,
    level,
    *,
    mode="normal",
    project_id=None,
    revision_id=None,
    component_id=None,
):
    """Capture only registered inputs; launch no native program."""
    if (
        level not in LEVELS
        or mode not in MODES
        or (mode != "normal" and level != "coarse")
    ):
        raise ValueError("Registered mesh level/diagnostic combination required")
    adapter_for(binary, diagnostic=mode != "normal")
    binary.verify_file()
    raw = _read(Path(reference_dir) / "proposal.json", 256 * 1024)
    p, beam, material, force = protocol(raw)
    if (
        binary.sha256 != p["runtime"]["binary_sha256"]
        or binary.path != p["runtime"]["binary_path"]
        or binary.receipt_sha256 != RUNTIME_SHA256
    ):
        raise ValueError("Selected observed CalculiX runtime identity required")
    mesh = generate_mesh(beam, LEVELS[level])
    supported_sampling(mesh)
    normal = generate_deck(beam, material, mesh, force)
    verify_deck(normal, beam, material, mesh, force)
    component_id = component_id or new_id()
    geometry_raw = _json(_geometry(beam, component_id))
    data = {
        "geometry.json": (geometry_raw, "geometry"),
        "material.json": (_json(material.to_dict()), "reference"),
        "mesh.json": (mesh.bytes(), "mesh"),
        "beam.inp": (diagnostic_deck(normal, mode), "configuration"),
        "proposal.json": (raw, "reference"),
        "mesh-family-erratum.json": (
            _read(Path(reference_dir) / "mesh-family-erratum.json", 256 * 1024),
            "reference",
        ),
        "runtime-receipt.json": (_read(binary.receipt_path, 256 * 1024), "reference"),
    }
    if _hash(data["mesh-family-erratum.json"][0]) != MESH_FAMILY_SHA256:
        raise ValueError("Selected mesh-family correction changed")
    if mode != "normal":
        negative = _read(
            Path(reference_dir).parent / "structural-beam-negative/proposal.json",
            64 * 1024,
        )
        if _hash(negative) != NEGATIVE_SHA256:
            raise ValueError("Registered negative-fixture plan changed")
        data["diagnostic-plan.json"] = (negative, "reference")
    geo = GeometryStamp(
        project_id or new_id(),
        revision_id or new_id(),
        _hash(geometry_raw),
        "primitive_solid",
        "m",
        STRUCTURAL_FRAME,
        "deg",
    )
    operating, references = quantities(beam, material, force)
    adapter = adapter_for(binary, diagnostic=mode != "normal")
    policy = resource_policy(mode)
    spec = JobSpec(
        id=new_id(),
        case_id=new_id(),
        geometry=geo,
        adapter_id=adapter.id,
        adapter_version=adapter.version,
        solver_name=adapter.solver_name,
        solver_version=binary.version,
        data_class="analysis",
        frame=STRUCTURAL_FRAME,
        unit_convention="SI_explicit_quantities",
        operating_conditions=operating,
        reference_quantities=references,
        material_sources=(material.source,),
        inputs=tuple(
            InputFile(name, _hash(blob), len(blob), role)
            for name, (blob, role) in data.items()
        ),
        settings_json=canonical(
            {
                "binary": asdict(binary),
                "level": level,
                "mode": mode,
                "proposal_sha256": PROPOSAL_SHA256,
                "mesh_family_sha256": MESH_FAMILY_SHA256,
                "negative_plan_sha256": NEGATIVE_SHA256 if mode != "normal" else None,
                "resource_policy": policy,
                "implementation_sha256": implementation_hashes(),
            }
        ),
        mesh=MeshStamp(new_id(), _hash(mesh.bytes())),
        timeout_s=policy["parent_timeout_s"],
        estimated_memory_bytes=256 * 1024 * 1024,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, (blob, _) in data.items():
        path = directory / name
        path.write_bytes(blob)
        sources[name] = path
    return spec, sources


def verify_case(spec, directory):
    settings = fields(
        json.loads(spec.settings_json),
        (
            "binary",
            "level",
            "mode",
            "proposal_sha256",
            "mesh_family_sha256",
            "negative_plan_sha256",
            "resource_policy",
            "implementation_sha256",
        ),
        "structural settings",
    )
    claimed = CalculixBinary(
        **fields(settings["binary"], CalculixBinary.__dataclass_fields__, "runtime")
    )
    level, mode = settings["level"], settings["mode"]
    if (
        level not in LEVELS
        or mode not in MODES
        or (mode != "normal" and level != "coarse")
    ):
        raise ValueError("Unsupported structural level/mode")
    adapter_for(claimed, diagnostic=mode != "normal").validate_spec(spec)
    policy = resource_policy(mode)
    inventory = {
        "geometry.json": "geometry",
        "material.json": "reference",
        "mesh.json": "mesh",
        "beam.inp": "configuration",
        "proposal.json": "reference",
        "mesh-family-erratum.json": "reference",
        "runtime-receipt.json": "reference",
    }
    if mode != "normal":
        inventory["diagnostic-plan.json"] = "reference"
    if {item.name: item.role for item in spec.inputs} != inventory:
        raise ValueError("Exact structural input inventory required")
    raw = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if file_digest(path, 4 * 1024 * 1024) != (item.bytes, item.sha256):
            raise ValueError("Captured structural input changed")
        raw[item.name] = _read(path)
    p, beam, material, force = protocol(raw["proposal.json"])
    if (
        claimed.sha256 != p["runtime"]["binary_sha256"]
        or claimed.path != p["runtime"]["binary_path"]
        or claimed.receipt_sha256 != RUNTIME_SHA256
    ):
        raise ValueError("Frozen structural runtime differs")
    binary = replace(
        claimed, receipt_path=str((Path(directory) / "runtime-receipt.json").absolute())
    )
    binary.verify_file()
    geometry_data = json.loads(raw["geometry.json"])
    expected_geometry = _json(_geometry(beam, geometry_data.get("component_id")))
    mesh = mesh_from_dict(json.loads(raw["mesh.json"]), beam)
    sampling = supported_sampling(mesh)
    expected_mesh = generate_mesh(beam, LEVELS[level])
    normal = generate_deck(beam, material, mesh, force)
    input_report = verify_deck(normal, beam, material, mesh, force)
    input_report["sampling_profile"] = sampling
    operating, references = quantities(beam, material, force)
    if (
        settings["proposal_sha256"] != PROPOSAL_SHA256
        or settings["mesh_family_sha256"] != MESH_FAMILY_SHA256
        or _hash(raw["mesh-family-erratum.json"]) != MESH_FAMILY_SHA256
        or settings["negative_plan_sha256"]
        != (NEGATIVE_SHA256 if mode != "normal" else None)
        or settings["resource_policy"] != policy
        or settings["implementation_sha256"] != implementation_hashes()
        or spec.timeout_s != policy["parent_timeout_s"]
        or spec.estimated_memory_bytes != 256 * 1024 * 1024
        or spec.frame != STRUCTURAL_FRAME
        or spec.unit_convention != "SI_explicit_quantities"
        or spec.material_sources != (material.source,)
        or (spec.operating_conditions, spec.reference_quantities)
        != (operating, references)
        or raw["geometry.json"] != expected_geometry
        or spec.geometry.sha256 != _hash(expected_geometry)
        or (
            spec.geometry.representation,
            spec.geometry.length_unit,
            spec.geometry.frame,
            spec.geometry.angle_unit,
        )
        != ("primitive_solid", "m", STRUCTURAL_FRAME, "deg")
        or raw["material.json"] != _json(material.to_dict())
        or raw["mesh.json"] != expected_mesh.bytes()
        or spec.mesh is None
        or spec.mesh.sha256 != _hash(raw["mesh.json"])
        or raw["beam.inp"] != diagnostic_deck(normal, mode)
        or _hash(raw["runtime-receipt.json"]) != RUNTIME_SHA256
    ):
        raise ValueError(
            "Structural geometry/material/mesh/settings/input contract differs"
        )
    if mode != "normal" and _hash(raw["diagnostic-plan.json"]) != NEGATIVE_SHA256:
        raise ValueError("Negative fixture source plan differs")
    verify_mesh(mesh, beam)
    return binary, beam, material, mesh, force, settings, input_report
