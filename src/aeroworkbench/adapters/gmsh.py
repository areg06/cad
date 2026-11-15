"""Pinned isolated Gmsh capture for a bounded inviscid wing meshing spike."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from aeroworkbench.domain.jobs import (
    InputFile,
    JobSpec,
    QuantityInput,
    canonical,
    digest,
    sha256,
)
from aeroworkbench.domain.meshing import CFD_FRAME, SlipMeshSettings, SurfaceSnapshot
from aeroworkbench.domain.model import GeometryRevision, WingComponent
from aeroworkbench.domain.validation import fields, new_id
from aeroworkbench.workers.contracts import Adapter

from .job_store import file_digest, read_json

VERSION = "4.15.2"
MEMORY_STOP_BYTES = 512 * 1024 * 1024
WORK_BYTES = 8 * 1024 * 1024
PLAN_SHA256 = "45f4cc9f84c4046f85a7310728bdcaa28b0dbe0c73951d4b75ffb29c7601e691"
NETGEN_PLAN_SHA256 = "04582e30f40c697e971e8dc44ea63ed1833a117cb3a90162c92985c3c99a7588"
REGISTERED_RESOURCES = {
    "timeout_s": 120,
    "sampled_native_memory_stop_bytes": MEMORY_STOP_BYTES,
    "estimated_worker_memory_bytes": MEMORY_STOP_BYTES,
    "normal_pressure_dispatch_flag": 1,
    "one_heavy_job": True,
    "work_file_total_limit_bytes": WORK_BYTES,
    "hard_os_memory_cap": False,
}
MATERIAL = (
    "Geometry-only Euler/slip mesh; no fluid solve, viscosity, turbulence "
    "or physical validation",
)


@dataclass(frozen=True)
class GmshRuntime:
    sdk_root: str
    receipt_sha256: str
    binary_sha256: str
    api_sha256: str
    library_sha256: str

    def __post_init__(self):
        if not Path(self.sdk_root).is_absolute():
            raise ValueError("Absolute isolated Gmsh SDK root required")
        for name in ("receipt_sha256", "binary_sha256", "api_sha256", "library_sha256"):
            sha256(getattr(self, name), name)

    @property
    def receipt_path(self):
        return Path(self.sdk_root) / "runtime.json"

    @property
    def api_path(self):
        return Path(self.sdk_root) / "lib/gmsh.py"

    @property
    def version(self):
        return (
            f"{VERSION};arm64;library-sha256={self.library_sha256};"
            f"api-sha256={self.api_sha256}"
        )

    @property
    def adapter(self):
        return Adapter(
            "gmsh.euler_slip3d",
            "1",
            "Gmsh",
            self.version,
            "analysis",
            "aeroworkbench.workers.gmsh",
        )

    def verify_file(self):
        root = Path(self.sdk_root)
        files = (
            (self.receipt_path, self.receipt_sha256, 256 * 1024),
            (root / "bin/gmsh", self.binary_sha256, 1024 * 1024),
            (self.api_path, self.api_sha256, 1024 * 1024),
            (root / "lib/libgmsh.4.15.2.dylib", self.library_sha256, 128 * 1024 * 1024),
        )
        for path, expected, limit in files:
            if (
                path.is_symlink()
                or not path.is_file()
                or file_digest(path, limit)[1] != expected
            ):
                raise ValueError(
                    "Pinned Gmsh runtime file changed or unavailable: " + path.name
                )
        if not os.access(root / "bin/gmsh", os.X_OK):
            raise ValueError("Gmsh executable unavailable")
        receipt = read_json(self.receipt_path)
        required = {
            "schema_version": 1,
            "engine": "Gmsh",
            "source_version": VERSION,
            "architecture": "arm64",
            "binary_sha256": self.binary_sha256,
            "api_module_sha256": self.api_sha256,
            "native_library_sha256": self.library_sha256,
            "help_probe_exit": 0,
            "api_probe_exit": 0,
        }
        if any(receipt.get(k) != v for k, v in required.items()):
            raise ValueError("Matching actual native Gmsh runtime receipt required")
        # The SDK API loads this compatibility symlink, not the fully versioned file.
        if (root / "lib/libgmsh.4.15.dylib").resolve(strict=True) != files[-1][
            0
        ].resolve(strict=True):
            raise ValueError("Gmsh library compatibility link changed")


def resource_policy():
    return {
        **REGISTERED_RESOURCES,
        "serial_cpus": 1,
        "memory_stop_bytes": MEMORY_STOP_BYTES,
        "pressure_required": 1,
        "poll_interval_s": 0.05,
        "hard_os_cap": False,
        "timeout_max_s": 120,
    }


def verify_registration(raw, source, runtime, settings):
    if _hash(raw["mesh-plan.json"]) != PLAN_SHA256:
        raise ValueError("Frozen pre-mesh registration changed")
    registered = json.loads(raw["mesh-plan.json"])
    case = "coarse" if settings.chord_divisions == 8 else "fine"
    if (
        canonical(registered["geometry"]) != canonical(source.to_dict())
        or registered["runtime_receipt_sha256"] != runtime.receipt_sha256
        or registered["cases"][case]
        != {"settings": asdict(settings), "plan": settings.plan(source)}
        or registered["resources"] != REGISTERED_RESOURCES
        or any(
            registered["source_inputs"][name]
            != {"bytes": len(raw[name]), "sha256": _hash(raw[name])}
            for name in ("geometry.json", "surface.brep", "source.json")
        )
    ):
        raise ValueError(
            "Case source/runtime/settings/resources differ from frozen mesh plan"
        )


def optimization_plan(raw, source, runtime, settings, profile):
    """Retain the original plan and separately bind the one declared candidate."""
    plan = settings.plan(source)
    if profile == "baseline":
        return plan
    if profile != "netgen_once_occ" or settings != SlipMeshSettings(8):
        raise ValueError(
            "Known baseline or exact coarse live-OCC Netgen candidate required"
        )
    if _hash(raw["netgen-plan.json"]) != NETGEN_PLAN_SHA256:
        raise ValueError("Frozen Netgen candidate registration changed")
    candidate = json.loads(raw["netgen-plan.json"])
    required = {
        "schema_version": 1,
        "profile": profile,
        "base_plan_sha256": PLAN_SHA256,
        "base_case": "coarse",
        "base_settings": asdict(settings),
        "source_geometry_sha256": source.geometry.sha256,
        "source_brep_sha256": source.brep_sha256,
        "runtime_receipt_sha256": runtime.receipt_sha256,
        "change": {"optimize_netgen": {"from": 0, "to": 1}},
        "unchanged_acceptance": plan,
        "resources": REGISTERED_RESOURCES,
    }
    if any(candidate.get(name) != value for name, value in required.items()):
        raise ValueError(
            "Netgen candidate source/settings/resources differ from registration"
        )
    return {**plan, "optimize_netgen": 1}


def _source(raw):
    source = SurfaceSnapshot.from_dict(json.loads(raw["source.json"]))
    revision = GeometryRevision.from_dict(json.loads(raw["geometry.json"]))
    matching = [c for c in revision.components if c.id == source.component_id]
    if (
        revision.id != source.geometry.revision_id
        or digest(revision.to_dict()) != source.geometry.sha256
        or raw["geometry.json"] != canonical(revision.to_dict()).encode()
        or len(matching) != 1
        or not isinstance(matching[0], WingComponent)
        or matching[0].parameters.root_chord_mm != source.root_chord_mm
        or len(raw["surface.brep"]) != source.brep_bytes
        or _hash(raw["surface.brep"]) != source.brep_sha256
    ):
        raise ValueError(
            "Captured BREP, canonical revision, selection or source measurements differ"
        )
    return source


def _hash(raw):
    import hashlib

    return hashlib.sha256(raw).hexdigest()


def _quantities(source, plan):
    return tuple(
        QuantityInput(n, v, "m", "explicit geometric meshing plan, not flow validation")
        for n, v in (
            ("root_chord", source.root_chord_mm / 1000),
            ("wall_size", plan["wall_size_m"]),
            ("far_size", plan["far_size_m"]),
        )
    )


def capture_case(
    directory,
    runtime,
    source_dir,
    settings,
    *,
    timeout_s=120,
    optimization_profile="baseline",
):
    if not isinstance(runtime, GmshRuntime) or not isinstance(
        settings, SlipMeshSettings
    ):
        raise ValueError(
            "Pinned Gmsh runtime and explicit slip meshing settings required"
        )
    if not 0.1 <= timeout_s <= 120:
        raise ValueError("Meshing timeout must be between0.1 and120seconds")
    if optimization_profile not in ("baseline", "netgen_once_occ"):
        raise ValueError("Known meshing optimization profile required")
    runtime.verify_file()
    source_dir = Path(source_dir)
    raw = {}
    names = ("geometry.json", "surface.brep", "source.json", "mesh-plan.json")
    if optimization_profile == "netgen_once_occ":
        names += ("netgen-plan.json",)
    for name in names:
        path = source_dir / name
        if path.is_symlink():
            raise ValueError("Source input symlink refused")
        file_digest(path, 4 * 1024 * 1024)
        raw[name] = path.read_bytes()
    raw["geometry.json"] = canonical(json.loads(raw["geometry.json"])).encode()
    source = _source(raw)
    verify_registration(raw, source, runtime, settings)
    plan = optimization_plan(raw, source, runtime, settings, optimization_profile)
    raw["gmsh-runtime.json"] = runtime.receipt_path.read_bytes()
    roles = {
        "geometry.json": "geometry",
        "surface.brep": "geometry",
        "source.json": "reference",
        "gmsh-runtime.json": "reference",
        "mesh-plan.json": "reference",
        "netgen-plan.json": "reference",
    }
    captured_settings = {
        "runtime": asdict(runtime),
        "mesh_settings": asdict(settings),
        "plan": plan,
        "resource_policy": resource_policy(),
        "mesh_plan_sha256": PLAN_SHA256,
    }
    if optimization_profile == "netgen_once_occ":
        captured_settings.update(
            optimization_profile=optimization_profile,
            netgen_plan_sha256=NETGEN_PLAN_SHA256,
        )
    spec = JobSpec(
        new_id(),
        new_id(),
        source.geometry,
        runtime.adapter.id,
        runtime.adapter.version,
        "Gmsh",
        runtime.version,
        "analysis",
        CFD_FRAME,
        "SI_explicit_quantities",
        (),
        _quantities(source, plan),
        MATERIAL,
        tuple(
            InputFile(n, _hash(value), len(value), roles[n]) for n, value in raw.items()
        ),
        canonical(captured_settings),
        timeout_s=timeout_s,
        estimated_memory_bytes=MEMORY_STOP_BYTES,
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, value in raw.items():
        sources[name] = directory / name
        sources[name].write_bytes(value)
    return spec, sources


def verify_case(spec, directory):
    raw_settings = json.loads(spec.settings_json)
    if not isinstance(raw_settings, dict):
        raise ValueError("Gmsh settings must be an object")
    profile = raw_settings.get("optimization_profile", "baseline")
    if profile not in ("baseline", "netgen_once_occ"):
        raise ValueError("Known meshing optimization profile required")
    names = {"runtime", "mesh_settings", "plan", "resource_policy", "mesh_plan_sha256"}
    if "optimization_profile" in raw_settings:
        names.add("optimization_profile")
    if profile == "netgen_once_occ":
        names.add("netgen_plan_sha256")
    data = fields(
        raw_settings,
        names,
        "Gmsh settings",
    )
    runtime = GmshRuntime(
        **fields(data["runtime"], GmshRuntime.__dataclass_fields__, "Gmsh runtime")
    )
    runtime.adapter.validate_spec(spec)
    settings = SlipMeshSettings(
        **fields(
            data["mesh_settings"],
            SlipMeshSettings.__dataclass_fields__,
            "mesh settings",
        )
    )
    expected = {
        "geometry.json": "geometry",
        "surface.brep": "geometry",
        "source.json": "reference",
        "gmsh-runtime.json": "reference",
        "mesh-plan.json": "reference",
    }
    if profile == "netgen_once_occ":
        expected["netgen-plan.json"] = "reference"
    if {i.name: i.role for i in spec.inputs} != expected:
        raise ValueError("Exact meshing source inventory required")
    raw = {}
    for item in spec.inputs:
        path = Path(directory) / item.name
        if path.is_symlink() or file_digest(path, 4 * 1024 * 1024) != (
            item.bytes,
            item.sha256,
        ):
            raise ValueError("Captured meshing input changed")
        raw[item.name] = path.read_bytes()
    source = _source(raw)
    verify_registration(raw, source, runtime, settings)
    plan = optimization_plan(raw, source, runtime, settings, profile)
    if (
        spec.geometry != source.geometry
        or spec.mesh is not None
        or spec.operating_conditions
        or spec.reference_quantities != _quantities(source, plan)
        or spec.material_sources != MATERIAL
        or spec.frame != CFD_FRAME
        or spec.unit_convention != "SI_explicit_quantities"
        or spec.timeout_s > 120
        or spec.estimated_memory_bytes != MEMORY_STOP_BYTES
        or data["plan"] != plan
        or data["resource_policy"] != resource_policy()
        or data["mesh_plan_sha256"] != PLAN_SHA256
        or (
            profile == "netgen_once_occ"
            and data["netgen_plan_sha256"] != NETGEN_PLAN_SHA256
        )
        or _hash(raw["gmsh-runtime.json"]) != runtime.receipt_sha256
    ):
        raise ValueError(
            "Meshing source/frame/units/model/plan/runtime/resources differ"
        )
    return runtime, source, settings, plan
