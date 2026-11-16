"""Trusted adapter registration and worker-contract1 result validation."""

import re
from dataclasses import dataclass

from aeroworkbench.domain.jobs import UNITS, sha256
from aeroworkbench.domain.manifest import portable_path
from aeroworkbench.domain.validation import fields, integer, number, text


@dataclass(frozen=True)
class Adapter:
    id: str
    version: str
    solver_name: str
    solver_version: str
    data_class: str
    module: str
    workspace_bytes: int = 8 * 1024 * 1024

    def __post_init__(self):
        integer(
            self.workspace_bytes, "trusted adapter workspace bound", 1, 16 * 1024 * 1024
        )
        for value in (self.id, self.version, self.solver_name, self.solver_version):
            text(value, "adapter version identity")
        if self.data_class not in ("synthetic", "analysis") or not re.fullmatch(
            r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)+", self.module
        ):
            raise ValueError(
                "Trusted adapter classification and Python module required"
            )
        if self.id.startswith("synthetic.") and self.data_class != "synthetic":
            raise ValueError("Synthetic adapter cannot be registered as analysis")

    def validate_spec(self, spec):
        if (
            spec.adapter_id,
            spec.adapter_version,
            spec.solver_name,
            spec.solver_version,
            spec.data_class,
        ) != (
            self.id,
            self.version,
            self.solver_name,
            self.solver_version,
            self.data_class,
        ):
            raise ValueError(
                "Adapter/solver version or classification differs from registration"
            )


SYNTHETIC = Adapter(
    "synthetic.lifecycle",
    "1",
    "SYNTHETIC_NOT_A_SOLVER",
    "1",
    "synthetic",
    "aeroworkbench.workers.synthetic",
)


def validate_result(spec, data):
    fields(
        data,
        (
            "schema_version",
            "job_id",
            "fingerprint",
            "data_class",
            "adapter_id",
            "adapter_version",
            "solver_name",
            "solver_version",
            "numerical_checks",
            "physical_validation",
            "values",
            "artifacts",
            "label",
        ),
        "worker result",
    )
    integer(data["schema_version"], "worker schema", 1, 1)
    expected = {
        "job_id": spec.id,
        "fingerprint": spec.fingerprint,
        "data_class": spec.data_class,
        "adapter_id": spec.adapter_id,
        "adapter_version": spec.adapter_version,
        "solver_name": spec.solver_name,
        "solver_version": spec.solver_version,
    }
    if any(data[k] != value for k, value in expected.items()):
        raise ValueError("Worker result provenance/classification mismatch")
    numerical = fields(
        data["numerical_checks"], ("status", "checks"), "numerical checks"
    )
    if (
        numerical["status"] not in ("not_run", "passed", "failed")
        or not isinstance(numerical["checks"], list)
        or len(numerical["checks"]) > 128
    ):
        raise ValueError("Bounded explicit numerical checks required")
    statuses = []
    for check in numerical["checks"]:
        fields(check, ("name", "status"), "numerical check")
        text(check["name"], "check name")
        if check["status"] not in ("not_run", "passed", "failed"):
            raise ValueError("Invalid check status")
        statuses.append(check["status"])
    if numerical["status"] == "passed" and (
        not statuses or any(v != "passed" for v in statuses)
    ):
        raise ValueError("Numerical pass requires explicit passing checks")
    if numerical["status"] == "failed" and "failed" not in statuses:
        raise ValueError("Numerical failure must identify a failed check")
    physical = fields(
        data["physical_validation"], ("status", "evidence"), "physical validation"
    )
    allowed = (
        "not_applicable_synthetic"
        if spec.data_class == "synthetic"
        else "not_validated"
    )
    if physical != {"status": allowed, "evidence": []}:
        raise ValueError("A worker cannot establish physical validation")
    if not isinstance(data["values"], list) or len(data["values"]) > 256:
        raise ValueError("Result values exceed bound")
    for value in data["values"]:
        fields(value, ("name", "value", "unit", "data_class"), "result value")
        text(value["name"], "result name")
        number(value["value"], "result value")
        if value["unit"] not in UNITS or value["data_class"] != spec.data_class:
            raise ValueError("Result units/classification differ from spec")
        if spec.data_class == "synthetic" and not value["name"].startswith(
            "synthetic_"
        ):
            raise ValueError("Synthetic values cannot carry analysis names")
    if not isinstance(data["artifacts"], list) or len(data["artifacts"]) > 32:
        raise ValueError("Artifact bound exceeded")
    names = []
    for artifact in data["artifacts"]:
        fields(artifact, ("name", "bytes", "sha256"), "result artifact")
        portable_path(artifact["name"], filename=True)
        sha256(artifact["sha256"])
        integer(artifact["bytes"], "artifact bytes", 0, 8 * 1024 * 1024)
        if artifact["name"].startswith(".") or artifact["name"] == "worker-result.json":
            raise ValueError("Reserved artifact name")
        if spec.data_class == "synthetic" and not artifact["name"].startswith(
            "synthetic-"
        ):
            raise ValueError("Synthetic artifacts must be visibly named")
        names.append(artifact["name"])
    if len(names) != len(set(names)):
        raise ValueError("Duplicate result artifact")
    if spec.data_class == "synthetic" and not data["label"].startswith("SYNTHETIC"):
        raise ValueError("Synthetic result requires its visible label")
    return data


def validate_accepted(spec, record, receipt):
    """Validate an accepted envelope independently of local or bundle transport."""
    if record["state"] != "completed" or record["spec"] != spec.to_dict():
        raise ValueError("No matching completed accepted job")
    if receipt["provenance"] != spec.to_dict():
        raise ValueError("Accepted provenance mismatch")
    if (
        receipt["execution"]["status"] != "completed"
        or receipt["engineering_validity"] != "not_established"
        or receipt["numerical_checks"]["authority"] != "adapter_report"
    ):
        raise ValueError("Unsupported accepted execution/validation authority")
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
        key: receipt["numerical_checks"][key] for key in ("status", "checks")
    }
    validate_result(spec, worker)
    return receipt
