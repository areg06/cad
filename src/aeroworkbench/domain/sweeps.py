"""Bounded span candidates for the existing declared preliminary coefficient model."""

import copy
import json
import math
from dataclasses import dataclass, replace
from uuid import UUID, uuid5

from .aerodynamics import wing_references
from .jobs import canonical, digest
from .manifest import Manifest
from .model import GeometryRevision, WingComponent
from .performance import StudyInputs
from .validation import fields, integer, number

ASSUMPTION = "assigned_fixed_coefficient_model_for_listed_span_candidates"
LIMITATION = (
    "Conditional preliminary coefficient-model ranking; coefficients are assigned "
    "to each configuration, not recomputed aerodynamics, global optimality or safety."
)


def _validate(data):
    fields(
        data,
        (
            "schema_version",
            "source_manifest",
            "analysis_template",
            "spans_mm",
            "case_budget",
            "time_budget_s",
            "constraints",
            "model_assumption",
        ),
        "span study",
    )
    integer(data["schema_version"], "sweep schema", 1, 1)
    manifest = Manifest.from_json(canonical(data["source_manifest"]))
    components = manifest.project.geometry.components
    if len(components) != 1 or not isinstance(components[0], WingComponent):
        raise ValueError("Initial sweep requires one existing canonical wing")
    wing_references(components[0])
    template = StudyInputs.from_dict(data["analysis_template"]).to_dict()
    for key in ("geometry", "weight", "atmosphere", "aerodynamics", "propulsion"):
        if template[key] is None:
            raise ValueError(
                "Complete explicit preliminary force/power inputs required"
            )
    if (
        data["model_assumption"] != ASSUMPTION
        or template["aerodynamics"]["source"]["kind"] != "analytic_verification"
        or len(template["speeds_m_s"]) != 1
        or template["stability"] is not None
    ):
        raise ValueError("Initial span study uses an explicit assigned analytic model")
    if not isinstance(data["spans_mm"], list) or not 1 <= len(data["spans_mm"]) <= 16:
        raise ValueError("List1..16 visible span candidates; duplicates remain visible")
    for span in data["spans_mm"]:
        number(span, "proposed span", -100000, 100000)
    integer(data["case_budget"], "case budget", 1, 16)
    number(data["time_budget_s"], "active time budget", 0.05, 60)
    constraints = fields(
        data["constraints"],
        ("required_lift_N", "max_shaft_power_W", "max_wing_loading_N_m2"),
        "constraints",
    )
    for key, value in constraints.items():
        if number(value, key) <= 0:
            raise ValueError("Positive explicit constraints required")
    if constraints["required_lift_N"] != template["weight"]["weight_N"]:
        raise ValueError("Required lift must equal the fixed level-balance weight")


@dataclass(frozen=True)
class SpanSweep:
    _json: str

    def __post_init__(self):
        data = json.loads(self._json)
        _validate(data)
        if canonical(data) != self._json:
            raise ValueError("Use SpanSweep.from_dict for immutable capture")

    @classmethod
    def from_dict(cls, data):
        data = copy.deepcopy(data)
        if isinstance(data, dict) and isinstance(data.get("spans_mm"), list):
            data["spans_mm"] = [number(v, "candidate span") for v in data["spans_mm"]]
        return cls(canonical(data))

    def to_dict(self):
        return json.loads(self._json)

    @property
    def sha256(self):
        return digest(self.to_dict())

    @property
    def unique_spans(self):
        return tuple(dict.fromkeys(self.to_dict()["spans_mm"]))

    def context(self, implementation):
        data = self.to_dict()
        return digest(
            {
                **{
                    k: v
                    for k, v in data.items()
                    if k not in ("spans_mm", "case_budget", "time_budget_s")
                },
                "implementation": implementation,
            }
        )

    def candidate(self, span):
        data = self.to_dict()
        source = Manifest.from_json(canonical(data["source_manifest"])).project
        component = source.geometry.components[0]
        changed = replace(
            component, parameters=replace(component.parameters, total_span_mm=span)
        )
        geometry = GeometryRevision(
            str(uuid5(UUID(source.geometry.id), digest(changed.to_dict()))),
            source.geometry.number + 1,
            (changed,),
        )
        project = replace(source, geometry=geometry, analyses=())
        references = wing_references(changed)
        study = data["analysis_template"]
        study.update(
            case_id=str(
                uuid5(
                    UUID(source.id),
                    digest({"geometry": geometry.to_dict(), "template": study}),
                )
            ),
            project_id=project.id,
            geometry_revision_id=geometry.id,
            configuration=f"Assigned preliminary model; span{float(span)}mm",
        )
        study["geometry"].update(
            area_m2=references["area_m2"],
            mac_m=references["mac_m"],
            source_geometry_sha256=digest(geometry.to_dict()),
            representation="declared_reference_geometry",
            source={
                "kind": "declared_preliminary",
                "reference": "candidate-project.json; domain wing_references",
                "qualification": "Nominal domain planform; no new native BREP check",
            },
        )
        return project, StudyInputs.from_dict(study)


def metrics(result, constraints, area_m2):
    row = result["studies"]["level_balance"]
    if row["status"] != "CALCULATED" or row["points"][0]["prediction"] is None:
        return None
    point = row["points"][0]["prediction"]
    loading = result["studies"]["wing_loading"]["wing_loading_N_m2"]
    power = point["shaft_power_required_W"]
    lift = point["dynamic_pressure_Pa"] * area_m2 * point["required_CL"]
    return {
        "shaft_power_required_W": power,
        "wing_loading_N_m2": loading,
        "required_lift_N": constraints["required_lift_N"],
        "lift_N": lift,
        "lift_condition": "CL solved from fixed W/(qS); pitch trim not assessed",
        "feasible": power <= constraints["max_shaft_power_W"]
        and loading <= constraints["max_wing_loading_N_m2"]
        and point["force_power_feasible"]
        and math.isclose(
            lift, constraints["required_lift_N"], rel_tol=1e-10, abs_tol=1e-9
        ),
    }
