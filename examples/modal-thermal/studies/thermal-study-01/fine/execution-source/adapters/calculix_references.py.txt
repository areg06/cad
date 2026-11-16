"""Separate registered modal and steady-thermal features on worker contract1."""

import hashlib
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
from aeroworkbench.domain.structural_benchmarks import (
    ThermalMaterial,
    first_bending_frequency,
    steady_conduction,
)
from aeroworkbench.domain.structures import IsotropicMaterial, RectangularBeam
from aeroworkbench.domain.validation import fields, new_id, stable_id
from aeroworkbench.workers.contracts import Adapter

from .calculix_beam_mesh import generate_mesh
from .calculix_reference_data import (
    assess_modal,
    assess_thermal,
    parse_modal,
    parse_thermal,
)
from .calculix_reference_input import (
    linear_mesh,
    modal_deck,
    read_mesh,
    thermal_deck,
    verify_modal_deck,
    verify_thermal_deck,
)
from .calculix_runtime import CalculixBinary
from .job_store import file_digest

PROPOSALS = {
    "modal": "52ebe7f6ed3d2580a42bf13d7d5c24875261f3dc9caf69595fef37dbaeccba2c",
    "thermal": "bd3ea83adca11bc9246030bd6d6d7e77115560b6af7e8a26bbfa4749f5bbc762",
}
LEVELS = {
    "modal": {"coarse": (20, 2, 2), "medium": (30, 3, 3), "fine": (40, 4, 4)},
    "thermal": {"coarse": (4, 1, 1), "medium": (8, 2, 2), "fine": (16, 4, 4)},
}
RUNTIME_SHA256 = "90e4c5538adcb44d062386f59671329cdf0e6915dde43c91b0a756709626729f"
POLICY = {
    "native_timeout_s": 120,
    "parent_timeout_s": 140,
    "sampled_memory_stop_bytes": 512 * 1024 * 1024,
    "workfile_limit_bytes": 8 * 1024 * 1024,
    "normal_pressure": 1,
    "serial": True,
}
SOURCE_FILES = (
    "domain/structures.py",
    "domain/structural_benchmarks.py",
    "domain/jobs.py",
    "adapters/calculix_runtime.py",
    "adapters/calculix_beam_mesh.py",
    "adapters/calculix_beam_input.py",
    "adapters/calculix_beam_data.py",
    "adapters/calculix_reference_input.py",
    "adapters/calculix_reference_data.py",
    "adapters/calculix_references.py",
    "adapters/simulation_process.py",
    "workers/calculix_references.py",
)


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def implementation_hashes():
    root = Path(__file__).resolve().parents[1]
    return {name: checksum((root / name).read_bytes()) for name in SOURCE_FILES}


def adapter_for(binary, feature):
    if not isinstance(binary, CalculixBinary) or feature not in LEVELS:
        raise ValueError("Pinned runtime and separately registered feature required")
    return Adapter(
        "calculix." + feature + "_reference",
        "1",
        "CalculiX",
        binary.version,
        "analysis",
        "aeroworkbench.workers.calculix_references",
    )


def protocol(raw, feature):
    if feature not in PROPOSALS or checksum(raw) != PROPOSALS[feature]:
        raise ValueError("Selected modal/thermal protocol hash differs")
    p = json.loads(raw)
    if p["feature"] != feature or p["mesh_levels"] != {
        k: list(v) for k, v in LEVELS[feature].items()
    }:
        raise ValueError("Feature/mesh family differs from registration")
    g = p["geometry"]
    shape = RectangularBeam(g["length_m"], g["width_m"], g["height_m"])
    m = p["material"]
    material = (
        IsotropicMaterial(
            m["name"], m["E_Pa"], m["poisson_ratio"], m["density_kg_m3"], m["source"]
        )
        if feature == "modal"
        else ThermalMaterial(m["name"], m["conductivity_W_m_K"], m["source"])
    )
    if feature == "modal":
        first_bending_frequency(shape, material)
    else:
        steady_conduction(shape, material, p["cold_K"], p["hot_K"])
    return p, shape, material


def quantities(p, beam, material, feature):
    source = "Registered " + feature + " benchmark " + PROPOSALS[feature]
    refs = [
        ("length", beam.length_m, "m"),
        ("width", beam.width_m, "m"),
        ("height", beam.height_m, "m"),
        ("area", beam.area_m2, "m^2"),
    ]
    if feature == "modal":
        refs += [
            ("youngs_modulus", material.youngs_modulus_Pa, "Pa"),
            ("density", material.density_kg_m3, "kg/m^3"),
            (
                "first_bending_reference",
                first_bending_frequency(beam, material)["frequency_Hz"],
                "Hz",
            ),
        ]
        operating = ()
    else:
        refs += [("conductivity", material.conductivity_W_m_K, "W/(m*K)")]
        operating = tuple(
            QuantityInput(n, p[n + "_K"], "K", source) for n in ("cold", "hot")
        )
    return operating, tuple(QuantityInput(n, v, u, source) for n, v, u in refs)


def _deck(feature, p, beam, material, mesh):
    if feature == "modal":
        return modal_deck(beam, material, mesh)
    return thermal_deck(beam, material, mesh, p["cold_K"], p["hot_K"])


def verify_input(feature, raw, p, beam, material, mesh):
    if feature == "modal":
        return verify_modal_deck(raw, beam, material, mesh)
    return verify_thermal_deck(raw, beam, material, mesh, p["cold_K"], p["hot_K"])


def capture_case(
    directory,
    binary,
    reference_dir,
    feature,
    level,
    *,
    project_id=None,
    revision_id=None,
    component_id=None,
):
    adapter = adapter_for(binary, feature)
    if level not in LEVELS[feature]:
        raise ValueError("Registered level required")
    binary.verify_file()
    raw = (Path(reference_dir) / "proposal.json").read_bytes()
    p, beam, material = protocol(raw, feature)
    if binary.receipt_sha256 != RUNTIME_SHA256:
        raise ValueError("Admitted runtime required")
    mesh = (
        generate_mesh(beam, LEVELS[feature][level])
        if feature == "modal"
        else linear_mesh(beam, LEVELS[feature][level])
    )
    deck = _deck(feature, p, beam, material, mesh)
    verify_input(feature, deck, p, beam, material, mesh)
    geometry = (
        canonical(
            {
                "component_id": component_id or new_id(),
                "geometry": beam.to_dict(),
                "source": "mathematical reference primitive; no CAD association",
            }
        )
        + "\n"
    ).encode()
    data = {
        "geometry.json": (geometry, "geometry"),
        "material.json": ((canonical(material.to_dict()) + "\n").encode(), "reference"),
        "mesh.json": (mesh.bytes(), "mesh"),
        "case.inp": (deck, "configuration"),
        "proposal.json": (raw, "reference"),
        "runtime-receipt.json": (Path(binary.receipt_path).read_bytes(), "reference"),
    }
    geo = GeometryStamp(
        project_id or new_id(),
        revision_id or new_id(),
        checksum(geometry),
        "primitive_solid",
        "m",
        "structural_xyz",
        "deg",
    )
    operating, refs = quantities(p, beam, material, feature)
    spec = JobSpec(
        id=new_id(),
        case_id=new_id(),
        geometry=geo,
        adapter_id=adapter.id,
        adapter_version=adapter.version,
        solver_name=adapter.solver_name,
        solver_version=binary.version,
        data_class="analysis",
        frame="structural_xyz",
        unit_convention="SI_explicit_quantities",
        operating_conditions=operating,
        reference_quantities=refs,
        material_sources=(material.source,),
        inputs=tuple(
            InputFile(n, checksum(blob), len(blob), role)
            for n, (blob, role) in data.items()
        ),
        settings_json=canonical(
            {
                "feature": feature,
                "level": level,
                "binary": asdict(binary),
                "proposal_sha256": PROPOSALS[feature],
                "resource_policy": POLICY,
                "implementation_sha256": implementation_hashes(),
            }
        ),
        mesh=MeshStamp(new_id(), checksum(mesh.bytes())),
        timeout_s=POLICY["parent_timeout_s"],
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


def verify_case(spec, directory, *, strict_sources=True):
    s = fields(
        json.loads(spec.settings_json),
        (
            "feature",
            "level",
            "binary",
            "proposal_sha256",
            "resource_policy",
            "implementation_sha256",
        ),
        "modal/thermal settings",
    )
    feature, level = s["feature"], s["level"]
    if feature not in LEVELS or level not in LEVELS[feature]:
        raise ValueError("Registered feature/level required")
    binary = CalculixBinary(
        **fields(s["binary"], CalculixBinary.__dataclass_fields__, "runtime")
    )
    adapter_for(binary, feature).validate_spec(spec)
    if (
        binary.receipt_sha256 != RUNTIME_SHA256
        or s["proposal_sha256"] != PROPOSALS[feature]
        or s["resource_policy"] != POLICY
    ):
        raise ValueError("Runtime, protocol or resource policy differs")
    hashes = s["implementation_sha256"]
    if (
        not isinstance(hashes, dict)
        or set(hashes) != set(SOURCE_FILES)
        or any(
            not isinstance(h, str)
            or len(h) != 64
            or any(c not in "0123456789abcdef" for c in h)
            for h in hashes.values()
        )
    ):
        raise ValueError("Exact execution source inventory required")
    if strict_sources:
        binary.verify_file()
        if hashes != implementation_hashes():
            raise ValueError("Execution source changed")
    roles = {
        "geometry.json": "geometry",
        "material.json": "reference",
        "mesh.json": "mesh",
        "case.inp": "configuration",
        "proposal.json": "reference",
        "runtime-receipt.json": "reference",
    }
    if {v.name: v.role for v in spec.inputs} != roles:
        raise ValueError("Exact feature input inventory required")
    raw = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if file_digest(path, 2 * 1024 * 1024) != (item.bytes, item.sha256):
            raise ValueError("Captured input changed")
        raw[item.name] = path.read_bytes()
    p, beam, material = protocol(raw["proposal.json"], feature)
    runtime = json.loads(raw["runtime-receipt.json"])
    if (
        checksum(raw["runtime-receipt.json"]) != RUNTIME_SHA256
        or runtime["binary_path"] != binary.path
        or runtime["binary_sha256"] != binary.sha256
        or json.loads(raw["material.json"]) != material.to_dict()
    ):
        raise ValueError("Material or runtime provenance differs")
    mesh = read_mesh(feature, json.loads(raw["mesh.json"]), beam)
    if (
        mesh.divisions != LEVELS[feature][level]
        or spec.mesh is None
        or spec.mesh.sha256 != checksum(raw["mesh.json"])
    ):
        raise ValueError("Mesh binding/profile differs")
    geometry = json.loads(raw["geometry.json"])
    if (
        set(geometry) != {"component_id", "geometry", "source"}
        or geometry["geometry"] != beam.to_dict()
        or geometry["source"] != "mathematical reference primitive; no CAD association"
        or checksum(raw["geometry.json"]) != spec.geometry.sha256
    ):
        raise ValueError("Geometry revision/hash binding differs")
    stable_id(geometry["component_id"], "reference component")
    operating, refs = quantities(p, beam, material, feature)
    if (
        spec.operating_conditions != operating
        or spec.reference_quantities != refs
        or spec.material_sources != (material.source,)
        or spec.geometry.representation != "primitive_solid"
        or spec.geometry.length_unit != "m"
        or spec.geometry.frame != "structural_xyz"
        or spec.geometry.angle_unit != "deg"
        or spec.frame != "structural_xyz"
        or spec.timeout_s != POLICY["parent_timeout_s"]
        or spec.estimated_memory_bytes != 256 * 1024 * 1024
    ):
        raise ValueError("Units, reference, material, frame or controls differ")
    report = verify_input(feature, raw["case.inp"], p, beam, material, mesh)
    return binary, p, beam, material, mesh, s, report


def assess(feature, raw, p, beam, material, mesh, level):
    if feature == "modal":
        parsed = parse_modal(raw, mesh)
        return parsed, assess_modal(beam, material, mesh, parsed, fine=level == "fine")
    parsed = parse_thermal(raw, mesh)
    return parsed, assess_thermal(beam, material, mesh, parsed, p["cold_K"], p["hot_K"])
