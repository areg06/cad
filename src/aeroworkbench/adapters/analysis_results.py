"""Bounded, read-only views of accepted studies. No CAD or solver dependency."""

import math
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from aeroworkbench.domain.jobs import JobSpec, JobState
from aeroworkbench.domain.manifest import decode_json, portable_path
from aeroworkbench.workers.contracts import validate_result

from .job_store import file_digest

MAX_FILES_BYTES = 16 * 1024 * 1024
METHODS = {"openvsp.vspaero": "wing_3d", "xfoil.isolated2d": "airfoil_2d"}
WING_KEYS = ("CLi", "CLtot", "CDi", "CDiw", "CDo", "CDtot", "CMytot")
AIRFOIL_KEYS = ("cl", "cd", "cd_pressure", "cm_c4")


def read_json(path, limit=2_000_000):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Missing, linked or oversized study JSON: " + path.name)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Study JSON grew beyond its byte bound")
    return decode_json(raw.decode("utf-8"))


def discover(root):
    """At most64 immediate study folders; never recursively crawl a user tree."""
    root = Path(root).expanduser().absolute()
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Choose a regular study folder or its immediate parent")
    if (root / "record.json").is_file():
        return (root,)
    found = []
    with os.scandir(root) as entries:
        for index, entry in enumerate(entries):
            if index >= 128:
                raise ValueError("Folder exceeds128 entries; choose a narrower root")
            if entry.is_dir(follow_symlinks=False):
                path = Path(entry.path)
                if (path / "record.json").is_file():
                    found.append(path)
                    if len(found) > 64:
                        raise ValueError("Choose at most64 study folders")
    return tuple(sorted(found))


def study_title(path):
    try:
        record = read_json(Path(path) / "record.json", 131072)
        spec = JobSpec.from_dict(record["spec"])
        return f"{Path(path).name} | {spec.solver_name} | {record['state']}"
    except (OSError, ValueError, KeyError, TypeError):
        return Path(path).name + " | unreadable record"


@dataclass
class Study:
    directory: Path
    spec: JobSpec | None = None
    record: dict | None = None
    result: dict | None = None
    data: dict | None = None
    error: str = ""
    inventory: tuple = ()

    @property
    def method(self):
        return METHODS.get(self.spec.adapter_id) if self.spec else None

    @property
    def state(self):
        return self.record.get("state", "unknown") if self.record else "unknown"


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _points(spec, data):
    wing = spec.adapter_id == "openvsp.vspaero"
    settings = spec.to_dict()["settings"]
    expected_frame = "openvsp_aft_right_up" if wing else "airfoil_xy_aft_up"
    if spec.frame != expected_frame:
        raise ValueError("Unknown coefficient axes; explicit conversion required")
    if data["conditions"] != settings["conditions"]:
        raise ValueError("Result operating conditions differ from captured inputs")
    if data["source_geometry"] != asdict(spec.geometry):
        raise ValueError("Result geometry differs from captured inputs")
    if wing:
        if data["references"] != settings["references"]:
            raise ValueError("Coefficient reference mismatch")
        ref = data["references"]
        if (
            ref["frame"] != spec.frame
            or any(
                not _finite(ref[k]) or ref[k] <= 0
                for k in ("area_m2", "mac_m", "span_m")
            )
            or len(ref["moment_reference_m"]) != 3
            or not all(_finite(v) for v in ref["moment_reference_m"])
        ):
            raise ValueError("Unsupported coefficient references")
        angles = settings["settings"]["angles_deg"]
        if data["settings"] != settings["settings"]:
            raise ValueError("Mesh/sweep settings mismatch")
    else:
        ref = data["coefficient_references"]
        if (
            ref["input_chord"],
            ref["moment_reference_x"],
            ref["moment_reference_y"],
            ref["physical_chord_m"],
        ) != (1, 0.25, 0, data["conditions"]["chord_m"]):
            raise ValueError("Unsupported2D convention; explicit conversion required")
        angles = settings["sweep"]["angles_deg"]
        if data["sweep"] != settings["sweep"]:
            raise ValueError("Airfoil sweep mismatch")
    points = data["points"]
    if not isinstance(points, list) or not 1 <= len(points) <= (5 if wing else 25):
        raise ValueError("Unsupported point count")
    if [p["alpha_deg"] for p in points] != angles:
        raise ValueError("Missing sweep rows; failed points must be retained")
    for p in points:
        if not _finite(p["alpha_deg"]):
            raise ValueError("Nonfinite angle")
        if wing:
            if p["numerical_status"] not in ("passed", "failed", "not_run"):
                raise ValueError("Missing point numerical status")
            keys = WING_KEYS
        else:
            if p["status"] not in ("converged", "nonconverged"):
                raise ValueError("Missing airfoil convergence status")
            keys = AIRFOIL_KEYS
            if p["status"] == "nonconverged":
                if any(p[k] is not None for k in keys) or p["pressure"] is not None:
                    raise ValueError("Failed point must contain null coefficients")
                continue
        if not all(_finite(p[k]) for k in keys):
            raise ValueError("Incomplete/nonfinite coefficient row")
        arrays = (
            p["spanwise"]
            if wing
            else {
                "x": [row["x_c"] for row in p["pressure"]],
                "cp": [row["cp"] for row in p["pressure"]],
            }
        )
        if not isinstance(arrays, dict) or not arrays:
            raise ValueError("Missing distribution arrays")
        required = ("Yavg", "cl") if wing else ("x", "cp")
        sizes = [len(arrays[k]) for k in required]
        if len(set(sizes)) != 1 or not 1 <= sizes[0] <= 10000:
            raise ValueError("Incomplete/oversized distribution arrays")
        if not all(_finite(v) for k in required for v in arrays[k]):
            raise ValueError("Nonfinite distribution")


def load_study(directory):
    """Invalid or partial data has a diagnostic and no numeric view."""
    study = Study(Path(directory).expanduser().absolute())
    try:
        root = study.directory
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Study directory must be regular")
        record = study.record = read_json(root / "record.json", 131072)
        spec = study.spec = JobSpec.from_dict(record["spec"])
        if record["state"] not in {s.value for s in JobState}:
            raise ValueError("Unknown execution state")
        if record["fingerprint"] != spec.fingerprint:
            raise ValueError("Record fingerprint mismatch")
        if spec.data_class != "analysis" or spec.adapter_id not in METHODS:
            raise ValueError("Unsupported study/convention; explicit importer required")
        if record["state"] != "completed":
            return study
        if read_json(root / "spec.json") != spec.to_dict():
            raise ValueError("Saved spec differs from job record")
        if file_digest(root / "result.json", 2_000_000)[1] != record["result_sha256"]:
            raise ValueError("Accepted result receipt hash mismatch")
        receipt = read_json(root / "result.json")
        if receipt["provenance"] != spec.to_dict():
            raise ValueError("Accepted provenance mismatch")
        # Revalidate the original worker contract from its accepted envelope.
        worker = {
            key: receipt[key]
            for key in (
                "schema_version",
                "job_id",
                "fingerprint",
                "data_class",
                "physical_validation",
                "values",
                "artifacts",
                "label",
            )
        }
        worker.update(
            {
                key: getattr(spec, key)
                for key in (
                    "adapter_id",
                    "adapter_version",
                    "solver_name",
                    "solver_version",
                )
            }
        )
        worker["numerical_checks"] = {
            k: receipt["numerical_checks"][k] for k in ("status", "checks")
        }
        validate_result(spec, worker)
        if receipt["execution"]["status"] != "completed" or (
            receipt["engineering_validity"] != "not_established"
        ):
            raise ValueError("Unsupported execution/engineering status")
        inventory = []
        for folder, items in (
            ("inputs", spec.to_dict()["inputs"]),
            ("artifacts", receipt["artifacts"]),
        ):
            if (root / folder).is_symlink():
                raise ValueError("Linked inventory directory refused")
            for item in items:
                name = portable_path(item["name"], filename=True)
                path = root / folder / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Missing/linked raw file: " + name)
                size, digest = file_digest(path, MAX_FILES_BYTES)
                if (size, digest) != (item["bytes"], item["sha256"]):
                    raise ValueError("Raw file hash mismatch: " + name)
                inventory.append(
                    {"path": f"{folder}/{name}", "bytes": size, "sha256": digest}
                )
                if sum(i["bytes"] for i in inventory) > MAX_FILES_BYTES:
                    raise ValueError("Selected study exceeds16MiB raw-data bound")
        artifact = (
            "vspaero-results.json"
            if spec.adapter_id == "openvsp.vspaero"
            else "airfoil-results.json"
        )
        if not any(a["name"] == artifact for a in receipt["artifacts"]):
            raise ValueError("Result data not in accepted inventory")
        data = read_json(root / "artifacts" / artifact)
        if (
            data["data_class"] != "analysis"
            or data["fingerprint"] != spec.fingerprint
            or data["physical_validation"] != "not_validated"
        ):
            raise ValueError("Solver data provenance/classification mismatch")
        _points(spec, data)
        for name in ("spec.json", "record.json", "result.json"):
            size, digest = file_digest(root / name, 2_000_000)
            inventory.append({"path": name, "bytes": size, "sha256": digest})
        study.result, study.data, study.inventory = receipt, data, tuple(inventory)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        study.error = "INCOMPLETE / UNVERIFIED: " + str(exc)
        study.result = study.data = None
        study.inventory = ()
    return study


def source_status(study, current=(), unknown=()):
    """Only a live managed source can establish current geometry; never history."""
    if study.spec is None:
        return "UNVERIFIED - no readable source identity"
    saved = asdict(study.spec.geometry)
    project_id = saved["project_id"]
    matches = [s for s in current if s["project_id"] == project_id]
    if project_id in unknown or len(matches) > 1:
        return "UNVERIFIED - source conflict or native source unavailable"
    if not matches:
        return "UNVERIFIED - saved snapshot; source project is not open"
    if matches[0] == saved:
        return "CURRENT GEOMETRY - exact live revision and geometry hash"
    return "STALE - live geometry/revision differs from this result"


def settings_status(study):
    """Read a live store context when present; exported snapshots have no oracle."""
    if study.spec is None:
        return "UNVERIFIED settings"
    path = study.directory.parent / "contexts.json"
    if not path.exists():
        return "SAVED SETTINGS SNAPSHOT - no live case-settings context"
    try:
        context = read_json(path)
        expected = context["settings"].get(study.spec.case_id)
        if expected is None:
            return "UNVERIFIED - current case settings unknown"
        if expected != study.spec.settings_digest:
            return "STALE - current case settings changed"
        return "CURRENT SETTINGS - matches last declared live case context"
    except (OSError, ValueError, KeyError, TypeError):
        return "UNVERIFIED - case-settings context unavailable"


def comparison(studies, normalize_to_first=False):
    """Explicit area/MAC scaling only; no axis, moment-origin or 2D/3D guessing."""
    valid = [s for s in studies if s is not None and s.data is not None]
    if len({s.method for s in valid}) > 1:
        raise ValueError("2D airfoil and 3D wing coefficients cannot be overlaid")
    target = (
        valid[0].data["references"] if valid and valid[0].method == "wing_3d" else None
    )
    if normalize_to_first and (len(valid) != 2 or target is None):
        raise ValueError("Common reference conversion requires two valid wing studies")
    views = []
    for study in studies:
        if study is None:
            continue
        view = {
            "name": study.directory.name,
            "job_id": study.spec.id if study.spec else None,
            "execution": study.state,
            "error": study.error,
            "execution_reason": study.record.get("reason") if study.record else None,
            "rows": [],
            "conversion": {"operation": "none; native references retained"},
        }
        if study.data is not None:
            wing = study.method == "wing_3d"
            keys = WING_KEYS if wing else AIRFOIL_KEYS
            factor = moment_factor = 1.0
            if normalize_to_first:
                ref = study.data["references"]
                if (ref["frame"], ref["moment_reference_m"]) != (
                    target["frame"],
                    target["moment_reference_m"],
                ):
                    raise ValueError(
                        "Moment origin/axes differ; explicit translation required"
                    )
                factor = ref["area_m2"] / target["area_m2"]
                moment_factor = factor * ref["mac_m"] / target["mac_m"]
                view["conversion"] = {
                    "operation": (
                        "explicit common Sref/MAC scaling to first valid study"
                    ),
                    "force_coefficient_factor": factor,
                    "pitch_coefficient_factor": moment_factor,
                    "target_references": target,
                    "formula": (
                        "C_force'=C_force*S/S_target; "
                        "C_pitch'=C_pitch*S*MAC/(S_target*MAC_target)"
                    ),
                    "dynamic_pressure": (
                        "each study retains its own explicit q; "
                        "no flow equivalence inferred"
                    ),
                }
            for point in study.data["points"]:
                raw = {k: point[k] for k in keys}
                values = {
                    k: (
                        None
                        if v is None
                        else v * (moment_factor if k == "CMytot" else factor)
                    )
                    for k, v in raw.items()
                }
                view["rows"].append(
                    {
                        "alpha_deg": point["alpha_deg"],
                        "status": point.get("status", point.get("numerical_status")),
                        "failure_reason": point.get("failure_reason"),
                        "raw": raw,
                        "values": values,
                    }
                )
        views.append(view)
    return views


def describe(study, geometry_status):
    lines = [
        study.directory.name,
        f"Execution: {study.state}",
        geometry_status,
        settings_status(study),
    ]
    if study.error:
        lines.append(study.error)
    if study.record and study.record.get("reason"):
        lines.append("Execution reason: " + str(study.record["reason"]))
    if study.spec is None:
        return "\n".join(lines)
    spec = study.spec.to_dict()
    lines += [
        f"Method: {spec['settings'].get('method', 'unavailable')}",
        f"Solver: {spec['solver_name']} {spec['solver_version']}",
        f"Project: {spec['geometry']['project_id']}",
        f"Geometry revision: {spec['geometry']['revision_id']}",
        f"Geometry SHA256: {spec['geometry']['sha256']}",
        f"Frame: {spec['frame']}; coefficients dimensionless",
    ]
    flow = spec["settings"].get("conditions")
    if flow:
        speed = (
            f"{flow['speed_m_s']:g} m/s"
            if flow["speed_m_s"] is not None
            else "unavailable (Re/Mach input only)"
        )
        lines += [
            f"Speed: {speed}; Mach: {flow['mach']:g}",
            f"Reynolds: {flow['reynolds']:.12g}; "
            f"reference chord: {flow['chord_m']:.12g} m",
        ]
        air = flow["atmosphere"]
        if air:
            lines += [
                f"Atmosphere: rho={air['density_kg_m3']:g} kg/m3; "
                f"mu={air['dynamic_viscosity_pa_s']:g} Pa*s; "
                f"sound speed={air['speed_of_sound_m_s']:g} m/s",
                "Atmosphere source: " + air["source"],
            ]
        else:
            lines.append("Atmosphere: unavailable; density/viscosity not inferred")
    for ref in spec["reference_quantities"]:
        lines += [
            f"Reference {ref['name']}: {ref['value']:.12g} {ref['unit']} - "
            f"{ref['source']}"
        ]
    lines += ["Assumption source: " + source for source in spec["material_sources"]]
    if study.result:
        lines += [
            f"Numerical checks: {study.result['numerical_checks']['status']}",
            "Physical validation: NOT VALIDATED; engineering validity NOT ESTABLISHED",
        ]
    if study.data:
        if study.method == "wing_3d":
            lines += [
                "Wing geometry (mm/deg): " + str(study.data["component"]["parameters"]),
                "Moment reference (m, solver frame): "
                + str(study.data["references"]["moment_reference_m"]),
                "Mesh/sweep settings: " + str(study.data["settings"]),
                "Drag: CDi near-field; CDiw alternate wake-plane (do not add).",
                "CDo empirical turbulent/lift correction; not XFOIL profile drag.",
                "Isolated profile drag: unavailable. "
                "Aircraft parasite drag: unavailable.",
                study.data["scope"],
                study.data["numerical_qualification"],
            ]
        else:
            lines += [
                "Airfoil: "
                + study.data["profile"]["name"]
                + "; trailing edge: "
                + study.data["profile"]["trailing_edge"],
                "Panel/transition/sweep settings: " + str(study.data["sweep"]),
                "cd: isolated2D profile total; cd_pressure is its pressure part "
                "(do not add).",
                "Wing induced drag: unavailable. Aircraft parasite drag: unavailable.",
            ]
            lines += study.data["assumptions"]
    lines += [
        "No validated stall, flight limit or invented uncertainty band.",
        "Lines join sampled points only; failed points remain gaps. "
        "Raw files retained.",
    ]
    return "\n".join(lines)


def downsample(x, y, limit=240):
    """View-only extrema envelope; finite runs separated by explicit None gaps."""
    if len(x) != len(y) or not 8 <= limit <= 1000:
        raise ValueError("Invalid bounded plot series")
    if len(x) <= limit:
        return list(x), list(y)
    # Keep min/max per bucket. Gaps in any bucket break the curve rather than
    # falsely bridge a failed result. Raw arrays and CSV are never downsampled.
    width = math.ceil(len(x) / ((limit - 2) // 4))
    selected = {0, len(x) - 1}
    for start in range(0, len(x), width):
        indices = list(range(start, min(start + width, len(x))))
        gaps = [i for i in indices if y[i] is None]
        if gaps:
            selected.update((gaps[0], gaps[-1]))
            continue
        finite = [i for i in indices if y[i] is not None]
        if finite:
            selected.update(
                (
                    finite[0],
                    min(finite, key=lambda i: y[i]),
                    max(finite, key=lambda i: y[i]),
                )
            )
    indices = sorted(selected)
    return [x[i] for i in indices], [y[i] for i in indices]
