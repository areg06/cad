"""Capture/verify registered one-way analytic-to-wing jobs on worker contract1."""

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
    sha256,
)
from aeroworkbench.domain.load_transfer import (
    MAP_LIMIT,
    AeroLoadCase,
    PressurePatch,
    ReceiverGrid,
    SectionLine,
    WingGeometry,
    conservation,
    map_loads,
)
from aeroworkbench.domain.structures import IsotropicMaterial
from aeroworkbench.domain.validation import fields, new_id, stable_id
from aeroworkbench.workers.contracts import Adapter

from .calculix_runtime import CalculixBinary
from .calculix_wing_data import CLAMP_LIMIT_M, REACTION_LIMIT, SMALL_DISPLACEMENT_RATIO
from .calculix_wing_input import (
    generate_wing_mesh,
    read_wing_mesh,
    verify_wing_deck,
    wing_deck,
)
from .job_store import file_digest

PROPOSAL_SHA256 = "566b90d3a86e7ab90f9fc3ed2855ed079e3530cb1a184533ce0b8fdf4244df44"
RUNTIME_SHA256 = "90e4c5538adcb44d062386f59671329cdf0e6915dde43c91b0a756709626729f"
CASES = ("pressure_right", "sectional_right", "sectional_mirror_full")
POLICY = {
    "native_timeout_s": 120,
    "parent_timeout_s": 140,
    "sampled_memory_stop_bytes": 512 * 1024 * 1024,
    "workfile_limit_bytes": 8 * 1024 * 1024,
    "normal_pressure": 1,
    "serial": True,
}
SOURCE_FILES = (
    "domain/load_transfer.py",
    "domain/structures.py",
    "domain/jobs.py",
    "domain/validation.py",
    "adapters/calculix_runtime.py",
    "adapters/calculix_wing_input.py",
    "adapters/calculix_wing_data.py",
    "adapters/calculix_beam_input.py",
    "adapters/calculix_beam_data.py",
    "adapters/calculix_load_transfer.py",
    "adapters/simulation_process.py",
    "adapters/job_store.py",
    "workers/load_transfer.py",
    "workers/contracts.py",
    "workers/manager.py",
    "workers/host.py",
    "workers/resources.py",
)
ROLES = {
    "geometry.json": "geometry",
    "material.json": "reference",
    "source-loads.json": "reference",
    "receiver-grid.json": "mesh",
    "mesh.json": "mesh",
    "mapping.json": "configuration",
    "wing.inp": "configuration",
    "proposal.json": "reference",
    "runtime-receipt.json": "reference",
}


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(data):
    return (canonical(data) + "\n").encode()


def _read(path, limit=2 * 1024 * 1024):
    file_digest(path, limit)
    return Path(path).read_bytes()


def implementation_hashes():
    root = Path(__file__).resolve().parents[1]
    return {name: checksum((root / name).read_bytes()) for name in SOURCE_FILES}


def adapter_for(binary):
    if not isinstance(binary, CalculixBinary):
        raise ValueError("Pinned observed CalculiX runtime required")
    return Adapter(
        "calculix.wing_one_way_transfer",
        "1",
        "CalculiX",
        binary.version,
        "analysis",
        "aeroworkbench.workers.load_transfer",
        workspace_bytes=POLICY["workfile_limit_bytes"],
    )


def protocol(raw):
    if checksum(raw) != PROPOSAL_SHA256:
        raise ValueError("Selected one-way load-transfer protocol differs")
    p = json.loads(raw)
    if (
        tuple(sorted(p["cases"])) != tuple(sorted(CASES))
        or p["resource_policy"] != POLICY
    ):
        raise ValueError("Selected cases/resource policy differ")
    c = p["criteria"]
    if (
        c["mapping_normalized_component_and_L2"] != MAP_LIMIT
        or c["serialization_normalized_component_and_L2"] != MAP_LIMIT
        or c["native_reaction_normalized_component_and_L2"] != REACTION_LIMIT
        or c["maximum_clamp_displacement_m"] != CLAMP_LIMIT_M
        or c["maximum_displacement_over_semispan"] != SMALL_DISPLACEMENT_RATIO
    ):
        raise ValueError("Registered reaction/linear-scope controls differ")
    return p


def material_for(p):
    m = p["material"]
    return IsotropicMaterial(
        m["name"], m["E_Pa"], m["poisson_ratio"], m["density_kg_m3"], m["source"]
    )


def case_for(p, key, geometry, case_id):
    if key not in CASES:
        raise ValueError("Registered wing transfer case required")
    control = p["cases"][key]
    expected = {
        "representation": "prismatic_rectangular_wing_reference",
        "frame": "aircraft_frd",
        "length_unit": "m",
        **{k: p["geometry"][k] for k in ("chord_m", "semispan_m", "thickness_m")},
        "side": control["side"],
    }
    if geometry.shape_dict() != expected:
        raise ValueError("Selected wing geometry/profile differs")
    patches = ()
    sections = ()
    if control["source"] == "pressure":
        c = p["pressure"]
        xs, ys = c["x_cuts_m"], c["y_cuts_m"]
        patches = tuple(
            PressurePatch(
                x0,
                x1,
                y0,
                y1,
                c["pressure_Pa"],
                c["reference_Pa"],
                c["source"],
                c["mode"],
                tuple(c["normal_FRD"]),
            )
            for x0, x1 in zip(xs, xs[1:])
            for y0, y1 in zip(ys, ys[1:])
        )
    else:
        c = p["section"]
        ys = tuple(c["stations_m"])
        sections = (
            SectionLine(
                c["application_x_m"],
                ys,
                tuple((-(1 + 2 * y), 0, -(2 + 6 * y)) for y in ys),
                c["source"],
            ),
        )
    case = AeroLoadCase(
        case_id,
        key,
        geometry,
        "Registered analytic prescribed verification; no CFD association",
        patches,
        sections,
        control["symmetry"],
    )
    return case


def quantities(p, key, material):
    control = p["cases"][key]
    source = "Selected analytic load-transfer protocol " + PROPOSAL_SHA256
    operating = tuple(
        QuantityInput("source_force_FRD_" + axis, value, "N", source)
        for axis, value in zip("xyz", control["expected_force_FRD_N"])
    )
    operating += tuple(
        QuantityInput("source_moment_FRD_" + axis, value, "N*m", source)
        for axis, value in zip("xyz", control["expected_moment_FRD_N_m"])
    )
    refs = tuple(
        QuantityInput(name, value, unit, source)
        for name, value, unit in (
            ("chord", p["geometry"]["chord_m"], "m"),
            ("semispan", p["geometry"]["semispan_m"], "m"),
            ("thickness", p["geometry"]["thickness_m"], "m"),
            ("youngs_modulus", material.youngs_modulus_Pa, "Pa"),
            ("poisson_ratio", material.poisson_ratio, "1"),
            ("density", material.density_kg_m3, "kg/m^3"),
        )
    )
    return operating, refs


def capture_case(
    directory,
    binary,
    reference_dir,
    key,
    *,
    project_id=None,
    revision_id=None,
    component_id=None,
    case_id=None,
):
    """Prepare immutable analytic/reference/receiver inputs; launch no program."""
    adapter = adapter_for(binary)
    binary.verify_file()
    if binary.receipt_sha256 != RUNTIME_SHA256 or key not in CASES:
        raise ValueError("Pinned observed runtime and registered case required")
    raw = _read(Path(reference_dir) / "proposal.json", 256 * 1024)
    p = protocol(raw)
    g = p["geometry"]
    geometry = WingGeometry(
        component_id or new_id(),
        revision_id or new_id(),
        g["chord_m"],
        g["semispan_m"],
        g["thickness_m"],
        p["cases"][key]["side"],
    )
    case = case_for(p, key, geometry, case_id or new_id())
    material = material_for(p)
    mesh = generate_wing_mesh(geometry, tuple(p["cases"][key]["divisions"]))
    mapping = map_loads(
        case, mesh.receiver, geometry, origin_m=tuple(g["moment_origin_m"])
    )
    expected = {
        "force_N": p["cases"][key]["expected_force_FRD_N"],
        "moment_N_m": p["cases"][key]["expected_moment_FRD_N_m"],
    }
    if conservation(expected, mapping["source_totals"])["status"] != "PASS":
        raise ValueError(
            "Analytic source disagrees with independently registered answers"
        )
    deck = wing_deck(mesh, material, mapping)
    data = {
        "geometry.json": _json(geometry.to_dict()),
        "material.json": _json(material.to_dict()),
        "source-loads.json": _json(case.to_dict()),
        "receiver-grid.json": _json(mesh.receiver.to_dict()),
        "mesh.json": mesh.bytes(),
        "mapping.json": _json(mapping),
        "wing.inp": deck,
        "proposal.json": raw,
        "runtime-receipt.json": _read(binary.receipt_path, 256 * 1024),
    }
    geo = GeometryStamp(
        project_id or new_id(),
        geometry.revision_id,
        checksum(data["geometry.json"]),
        "primitive_solid",
        "m",
        "aircraft_frd",
        "deg",
    )
    operating, refs = quantities(p, key, material)
    spec = JobSpec(
        id=new_id(),
        case_id=case.id,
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
            InputFile(name, checksum(blob), len(blob), ROLES[name])
            for name, blob in data.items()
        ),
        settings_json=canonical(
            {
                "case_key": key,
                "binary": asdict(binary),
                "protocol_sha256": PROPOSAL_SHA256,
                "policy": POLICY,
                "implementation_sha256": implementation_hashes(),
                "source_kind": "analytic_prescribed",
                "coupling": "one_way_static",
            }
        ),
        mesh=MeshStamp(new_id(), checksum(mesh.bytes())),
        timeout_s=POLICY["parent_timeout_s"],
        estimated_memory_bytes=256 * 1024 * 1024,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, blob in data.items():
        path = directory / name
        path.write_bytes(blob)
        sources[name] = path
    return spec, sources


def verify_case(spec, directory, *, strict_sources=True):
    s = fields(
        json.loads(spec.settings_json),
        (
            "case_key",
            "binary",
            "protocol_sha256",
            "policy",
            "implementation_sha256",
            "source_kind",
            "coupling",
        ),
        "one-way transfer settings",
    )
    key = s["case_key"]
    binary = CalculixBinary(
        **fields(s["binary"], CalculixBinary.__dataclass_fields__, "runtime")
    )
    adapter_for(binary).validate_spec(spec)
    if (
        key not in CASES
        or s["protocol_sha256"] != PROPOSAL_SHA256
        or s["policy"] != POLICY
        or s["source_kind"] != "analytic_prescribed"
        or s["coupling"] != "one_way_static"
        or binary.receipt_sha256 != RUNTIME_SHA256
    ):
        raise ValueError("Case, protocol, coupling, runtime or resource policy differs")
    if not isinstance(s["implementation_sha256"], dict) or set(
        s["implementation_sha256"]
    ) != set(SOURCE_FILES):
        raise ValueError("Exact transfer execution source inventory required")
    for value in s["implementation_sha256"].values():
        sha256(value, "execution source hash")
    if strict_sources:
        binary.verify_file()
        if s["implementation_sha256"] != implementation_hashes():
            raise ValueError("Transfer execution source changed")
    if {item.name: item.role for item in spec.inputs} != ROLES:
        raise ValueError("Exact load-transfer input inventory required")
    captured = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if file_digest(path, 2 * 1024 * 1024) != (item.bytes, item.sha256):
            raise ValueError("Captured load-transfer input changed")
        captured[item.name] = path.read_bytes()
    p = protocol(captured["proposal.json"])
    receipt = json.loads(captured["runtime-receipt.json"])
    if (
        checksum(captured["runtime-receipt.json"]) != RUNTIME_SHA256
        or receipt["binary_path"] != binary.path
        or receipt["binary_sha256"] != binary.sha256
    ):
        raise ValueError("Captured runtime identity differs")
    geometry = WingGeometry.from_dict(json.loads(captured["geometry.json"]))
    stable_id(geometry.component_id, "wing component")
    source = AeroLoadCase.from_dict(json.loads(captured["source-loads.json"]))
    expected = case_for(p, key, geometry, spec.case_id)
    if source != expected:
        raise ValueError(
            "Source case/geometry/revision differs from registered analytic input"
        )
    receiver = ReceiverGrid.from_dict(json.loads(captured["receiver-grid.json"]))
    mesh = read_wing_mesh(json.loads(captured["mesh.json"]))
    if (
        mesh.geometry != geometry
        or mesh.receiver != receiver
        or mesh.divisions != tuple(p["cases"][key]["divisions"])
    ):
        raise ValueError("Structural mesh/receiver geometry or revision differs")
    mapping = map_loads(
        source, receiver, geometry, origin_m=tuple(p["geometry"]["moment_origin_m"])
    )
    if json.loads(captured["mapping.json"]) != mapping:
        raise ValueError("Captured transfer map differs from verified analytic source")
    material = IsotropicMaterial.from_dict(json.loads(captured["material.json"]))
    if material != material_for(p):
        raise ValueError("Sourced verification material differs")
    operating, refs = quantities(p, key, material)
    if (
        spec.geometry.sha256 != checksum(captured["geometry.json"])
        or spec.geometry.revision_id != geometry.revision_id
        or spec.geometry.representation != "primitive_solid"
        or spec.geometry.frame != "aircraft_frd"
        or spec.geometry.length_unit != "m"
        or spec.geometry.angle_unit != "deg"
        or spec.frame != "structural_xyz"
        or spec.operating_conditions != operating
        or spec.reference_quantities != refs
        or spec.material_sources != (material.source,)
        or spec.mesh is None
        or spec.mesh.sha256 != checksum(captured["mesh.json"])
        or spec.timeout_s != POLICY["parent_timeout_s"]
        or spec.estimated_memory_bytes != 256 * 1024 * 1024
    ):
        raise ValueError(
            "Geometry/hash, frame, unit, reference or execution provenance differs"
        )
    controls = p["cases"][key]
    if (
        conservation(
            {
                "force_N": controls["expected_force_FRD_N"],
                "moment_N_m": controls["expected_moment_FRD_N_m"],
            },
            mapping["source_totals"],
        )["status"]
        != "PASS"
    ):
        raise ValueError("Independent analytic reference no longer matches source")
    report = verify_wing_deck(captured["wing.inp"], mesh, material, mapping)
    return binary, p, source, mesh, material, mapping, s, report
