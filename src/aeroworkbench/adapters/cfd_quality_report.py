"""Read-only accepted CFD studies with independent scientific status fields."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from aeroworkbench.domain.cfd_quality import quality_summary
from aeroworkbench.domain.jobs import JobSpec, canonical
from aeroworkbench.domain.manifest import portable_path
from aeroworkbench.workers.contracts import validate_accepted

from .job_store import file_digest, read_json

METHODS = {
    "su2.supplied_euler2d": ("su2-results.json", "2D supplied-mesh Euler reference"),
    "su2.supplied_euler3d": ("su2-wing-results.json", "3D release ONERA M6 Euler"),
    "su2.supplied_bump2d": ("su2-bump-results.json", "2D circular-bump channel Euler"),
}
_STATES = {
    "PASS": "PASS",
    "pass": "PASS",
    "passed": "PASS",
    "FAIL": "FAIL",
    "fail": "FAIL",
    "failed": "FAIL",
    "UNAVAILABLE": "UNAVAILABLE",
    "not_evaluated": "UNAVAILABLE",
    "not_run": "UNAVAILABLE",
}


def _json(path, limit=2_000_000):
    if Path(path).is_symlink() or not Path(path).is_file():
        raise ValueError("Regular unlinked CFD JSON required")
    file_digest(path, limit)
    return read_json(path)


def assessment_state(value):
    if not isinstance(value, dict) or value.get("status") not in _STATES:
        raise ValueError("Explicit recognized CFD assessment state required")
    return _STATES[value["status"]]


@dataclass
class CFDStudy:
    directory: Path
    spec: JobSpec | None = None
    record: dict | None = None
    receipt: dict | None = None
    data: dict | None = None
    error: str = ""
    comparison: dict | None = None
    comparison_error: str = ""


def load_cfd_study(directory):
    """Verify receipt and all captured input/artifact bytes before showing values."""
    study = CFDStudy(Path(directory).expanduser().absolute())
    try:
        root = study.directory
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Regular saved CFD job directory required")
        record = study.record = _json(root / "record.json")
        spec = study.spec = JobSpec.from_dict(read_json(root / "spec.json"))
        if spec.adapter_id not in METHODS or spec.data_class != "analysis":
            raise ValueError("Unsupported CFD method or data classification")
        if (
            record["spec"] != spec.to_dict()
            or record["fingerprint"] != spec.fingerprint
        ):
            raise ValueError("Saved CFD spec/record identity mismatch")
        if record["state"] not in {
            "completed",
            "failed",
            "cancelled",
            "timed_out",
            "interrupted",
            "running",
            "queued",
        }:
            raise ValueError("Unknown CFD execution state")
        if record["state"] != "completed":
            return study
        if file_digest(root / "result.json", 2_000_000)[1] != record["result_sha256"]:
            raise ValueError("Accepted CFD result hash mismatch")
        receipt = validate_accepted(spec, record, read_json(root / "result.json"))
        total = 0
        for folder, entries in (
            ("inputs", spec.to_dict()["inputs"]),
            ("artifacts", receipt["artifacts"]),
        ):
            if (root / folder).is_symlink():
                raise ValueError("Linked CFD inventory directory refused")
            for entry in entries:
                name = portable_path(entry["name"], filename=True)
                path = root / folder / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Regular unlinked CFD inventory file required")
                size, digest = file_digest(path, 16 * 1024 * 1024)
                if (size, digest) != (entry["bytes"], entry["sha256"]):
                    raise ValueError(
                        "Saved CFD raw input/artifact hash mismatch: " + name
                    )
                total += size
                if total > 64 * 1024 * 1024:
                    raise ValueError("CFD study exceeds64MiB read-only inventory bound")
        names = {entry["name"] for entry in receipt["artifacts"]}
        main = METHODS[spec.adapter_id][0]
        if not {main, "history.csv", "surface_flow.csv"} <= names:
            raise ValueError("Accepted CFD data/history/surface artifacts required")
        data = _json(root / "artifacts" / main)
        if (
            data["schema_version"] != 1
            or data["data_class"] != "analysis"
            or data["fingerprint"] != spec.fingerprint
            or data["source_geometry"] != asdict(spec.geometry)
            or data["mesh"] != asdict(spec.mesh)
            or data["physical_validation"] != "not_validated"
        ):
            raise ValueError("CFD data classification/provenance mismatch")
        steady = (
            data["convergence"]
            if spec.adapter_id == "su2.supplied_euler2d"
            else data["steady_assessment"]
        )
        assessment_state(steady)
        study.data, study.receipt = data, receipt
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        study.error = "INCOMPLETE / UNVERIFIED: " + str(exc)
        study.data = study.receipt = None
    return study


def describe_cfd(study):
    """A regression PASS or exit0 never substitutes for steady convergence."""
    if study.data is None:
        terminal_failure = bool(
            study.record
            and study.record.get("state")
            in {"failed", "cancelled", "timed_out", "interrupted"}
        )
        states = quality_summary(
            setup="FAIL" if study.error else "UNAVAILABLE",
            execution="FAIL" if terminal_failure else "UNAVAILABLE",
            numerical="UNAVAILABLE",
            experimental="UNAVAILABLE",
        )
        return {
            "states": states,
            "message": study.error or "No accepted CFD result",
            "method": "unverified CFD study",
        }
    data = study.data
    legacy = study.spec.adapter_id == "su2.supplied_euler2d"
    steady = data["convergence"] if legacy else data["steady_assessment"]
    return {
        "method": METHODS[study.spec.adapter_id][1],
        "states": quality_summary(
            setup="PASS",
            execution="PASS",
            numerical=assessment_state(steady),
            experimental="UNAVAILABLE",
        ),
        "message": (
            "Experimental comparison is a separate report; "
            "physical validation not established"
        ),
        "steady_assessment": steady,
        "official_regression": data.get(
            "release_regression" if legacy else "official_regression"
        ),
        "source": "Supplied external reference geometry; no current-CAD association",
        "raw_csv": {"history": "history.csv", "surface": "surface_flow.csv"},
        "fingerprint": study.spec.fingerprint,
        "comparison": study.comparison,
        "comparison_error": study.comparison_error,
    }


def attach_pressure_comparison(study, path):
    """Recompute the bounded comparison before displaying an external report.

    Matching hashes alone do not authenticate a report's calculated metrics.
    Frozen reference inputs must be available; otherwise comparison is unverified.
    """
    study.comparison, study.comparison_error = None, ""
    try:
        if study.data is None or study.spec.adapter_id != "su2.supplied_euler3d":
            raise ValueError("Accepted3D release case required for this comparison")
        from .cfd_pressure_comparison import compare_pressure
        from .su2_wing_data import MESH_NAME

        report = _json(Path(path))
        inventory = {item["name"]: item for item in study.receipt["artifacts"]}
        expected = {
            "source_job_id": study.spec.id,
            "source_job_fingerprint": study.spec.fingerprint,
            "source_geometry_sha256": study.spec.geometry.sha256,
            "source_mesh_sha256": study.spec.mesh.sha256,
            "accepted_result_sha256": study.record["result_sha256"],
            "surface_csv_sha256": inventory["surface_flow.csv"]["sha256"],
            "history_csv_sha256": inventory["history.csv"]["sha256"],
            "data_class": "analysis",
            "physical_validation": "not_validated",
        }
        if any(report.get(key) != value for key, value in expected.items()):
            raise ValueError("Comparison differs from the selected accepted CFD job")
        reference = Path(__file__).resolve().parents[3] / "benchmarks/cfd-wing"
        fresh = compare_pressure(
            (study.directory / "inputs" / MESH_NAME).read_bytes(),
            (study.directory / "artifacts/surface_flow.csv").read_bytes(),
            (reference / "reference/nasa-cp-canonical.json").read_bytes(),
            (reference / "pressure-comparison-plan.json").read_bytes(),
            source_job_fingerprint=study.spec.fingerprint,
            steady_status=assessment_state(study.data["steady_assessment"]),
            source_data_class="analysis",
        )
        # compare_job adds the accepted-envelope qualification; JSON turns
        # internal topology-key tuples into lists without changing their values.
        fresh["source_provenance"] = (
            "Accepted JobSpec/result/artifact hashes and CSV verified read-only."
        )
        fresh = json.loads(canonical(fresh))
        if any(report.get(key) != value for key, value in fresh.items()):
            raise ValueError("Comparison metrics differ from independent recomputation")
        study.comparison = report
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        study.comparison_error = "UNVERIFIED COMPARISON: " + str(exc)
    return study
