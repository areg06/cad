"""Verify a terminal channel cohort; plot/archive only into a fresh directory.

Import and verification use no FreeCAD or Matplotlib. Rendering imports
Matplotlib lazily after the cohort's terminal records and raw bytes verify.
"""
# ruff: noqa: E402 -- standalone repository bootstrap

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.cfd_quality_report import load_cfd_study
from aeroworkbench.adapters.job_store import file_digest, read_json, write_json
from aeroworkbench.adapters.su2_bump_data import (
    derive_mesh,
    fixed_apex,
    parse_history,
    parse_quad_mesh,
    parse_surface,
    steady_policy,
)
from aeroworkbench.domain.cfd_quality import (
    DomainSizeCase,
    RefinementLevel,
    assess_domain_sensitivity,
    assess_refinement,
    assess_steady,
)
from aeroworkbench.domain.jobs import digest
from aeroworkbench.domain.manifest import portable_path
from aeroworkbench.domain.validation import stable_id

ASSESSMENT_SHA256 = "80190c9a43da1bf028580e9e69016dec5330e6f646ca89cf6997ee06ee1525c0"
NAMES = ("stride-16", "stride-8", "stride-4", "stride-2", "stride-2-extended")
TERMINAL = {"completed", "failed", "timed_out", "cancelled", "interrupted"}


def _read(path, limit=4 * 1024 * 1024):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Regular unlinked study input required")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Channel study file exceeds bound")
    return raw


def _domain_audit(base, extended):
    if base is None or extended is None:
        return {"passed": False}

    def mapping(n):
        return (n // 129) * 181 + n % 129 + 26

    points = len(base.points) == 8385 and len(extended.points) == 11765
    points = points and all(
        p == extended.points[mapping(i)] for i, p in enumerate(base.points)
    )
    cells = len(base.quads) == 8192 and len(extended.quads) == 11520
    cells = cells and all(
        tuple(mapping(n) for n in base.quads[j * 128 + i])
        == extended.quads[j * 180 + i + 26]
        for j in range(64)
        for i in range(128)
    )
    return {
        "passed": points and cells,
        "nearfield_points_equal": points,
        "nearfield_cells_equal": cells,
        "points_compared": len(base.points),
        "cells_compared": len(base.quads),
        "node_ID_translation": "(old//129)*181+(old%129)+26",
    }


def assess_cases(cases, plan, *, controls_verified, controls_id, domain_verified):
    """Pure assessment replay; tests use labelled synthetic summaries only."""
    unavailable = {
        "status": "UNAVAILABLE",
        "classification": "incomplete_cohort",
        "extrapolated_value": None,
        "absolute_GCI_fine": None,
        "relative_GCI_fine": None,
    }
    if len(cases) != 5 or any(case["data"] is None for case in cases):
        return {"refinement": unavailable, "domain_sensitivity": dict(unavailable)}
    levels = tuple(
        RefinementLevel(
            case["name"],
            case["data"]["controls"]["representative_h_m"],
            case["data"]["fixed_apex"]["value"],
            case["data"]["steady_assessment"]["status"],
            controls_id,
        )
        for case in cases[:4]
    )
    ordered = sorted(levels, key=lambda level: level.h)
    resolved = all(
        abs(b.value - a.value) > plan["minimum_Cp_difference"]
        for a, b in zip(ordered, ordered[1:])
    )
    if not resolved and all(level.numerical_status == "PASS" for level in levels):
        refinement = {**unavailable, "classification": "Cp_differences_unresolved"}
    else:
        refinement = assess_refinement(
            levels,
            formal_order=plan["formal_order"],
            order_tolerance=plan["order_tolerance"],
            systematic_verified=controls_verified,
        )
    domain = assess_domain_sensitivity(
        tuple(
            DomainSizeCase(
                case["name"],
                3.0 if i == 0 else 4.0,
                (("Cp_apex", case["data"]["fixed_apex"]["value"]),),
                case["data"]["steady_assessment"]["status"],
                controls_id,
            )
            for i, case in enumerate(cases[3:])
        ),
        limits=(("Cp_apex", plan["domain_normalized_change_limit"]),),
        normalization_floor=plan["domain_normalization_floor"],
        controls_verified=controls_verified and domain_verified,
    )
    return {"refinement": refinement, "domain_sensitivity": domain}


def _common(case):
    data, spec = case["data"], case["spec"].to_dict()
    return {
        "geometry": {
            k: v
            for k, v in data["source_geometry"].items()
            if k not in ("project_id", "revision_id")
        },
        "reference_scales": data["reference_scales"],
        "resource_policy": data["resource_policy"],
        "implementation": data["worker_environment"]["implementation_sha256"],
        "physical_contract": {
            k: spec[k]
            for k in (
                "operating_conditions",
                "reference_quantities",
                "material_sources",
                "frame",
                "unit_convention",
                "solver_name",
                "solver_version",
            )
        },
        "adapter_contract": (spec["adapter_id"], spec["adapter_version"]),
        "observation": spec["settings"]["observation_policy"],
        "reference_inputs": {
            item["name"]: item["sha256"]
            for item in spec["inputs"]
            if item["name"] == "source.cfg" or item["name"].endswith("erratum.json")
        },
    }


def verify_saved_sources(directory, run):
    """Check historical source copies; never compare with today's runner."""
    before = run["execution_sources_before"]
    if (
        not isinstance(before, dict)
        or not 1 <= len(before) <= 32
        or before != run["execution_sources_after"]
    ):
        raise ValueError("Historical execution-source guards differ")
    folder = Path(directory) / "execution-source"
    for name, expected in before.items():
        portable_path(name)
        path = folder / (name.replace("/", "--") + ".txt")
        if path.is_symlink() or file_digest(path, 512 * 1024)[1] != expected:
            raise ValueError("Archived execution source changed")
    runner = folder / "runner.py.txt"
    if (
        runner.is_symlink()
        or file_digest(runner, 512 * 1024)[1] != run["runner_sha256"]
    ):
        raise ValueError("Historical runner hash differs")
    return {"runner_sha256": run["runner_sha256"], "execution_sources": before}


def load_cohort(directory):
    """Verify saved claims and recompute from accepted raw named-column CSV."""
    directory = Path(directory)
    saved = read_json(directory / "study.json")
    if saved.get("status") not in ("RECORDED", "FAIL"):
        raise ValueError("Terminal study.json required; unfinished cohort refused")
    plan_path = directory / "assessment-plan.json"
    if (
        file_digest(plan_path, 256 * 1024)[1] != ASSESSMENT_SHA256
        or saved.get("assessment_plan_sha256") != ASSESSMENT_SHA256
    ):
        raise ValueError("Frozen channel assessment plan required")
    plan = read_json(plan_path)
    cached = saved.get("cases")
    if (
        not isinstance(cached, list)
        or [c.get("name") for c in cached] != list(NAMES[: len(cached)])
        or len(cached) > 5
    ):
        raise ValueError("Registered unique ordered case names required")
    if saved["status"] == "RECORDED" and len(cached) != 5:
        raise ValueError("Recorded complete study requires all five cases")
    cases = []
    for index, name in enumerate(NAMES):
        case = {
            "name": name,
            "data": None,
            "history": None,
            "mesh": None,
            "execution": "UNRUN",
        }
        cases.append(case)
        if index >= len(cached):
            continue
        item = cached[index]
        if item["execution"] != read_json(directory / name / "run.json"):
            raise ValueError("Study case execution differs from preserved run")
        case["source_audit"] = verify_saved_sources(directory / name, item["execution"])
        identifier = stable_id(item["execution"]["job_id"], "saved job")
        job = directory / name / "jobs" / identifier
        study = load_cfd_study(job)
        if study.error:
            raise ValueError(study.error)
        if study.record is None or study.record["state"] not in TERMINAL:
            raise ValueError("Active/unverified job cannot be plotted or archived")
        case.update(execution=study.record["state"], job=job)
        if study.data is None:
            if item["data"] is not None:
                raise ValueError("Unaccepted case carries cached numerical values")
            continue
        if study.spec.adapter_id != "su2.supplied_bump2d" or item["data"] != study.data:
            raise ValueError("Cached channel data differs from accepted identity")
        data = study.data
        raw, controls = derive_mesh(
            _read(job / "inputs/source_mesh.su2"),
            data["controls"]["source_stride"],
            domain_extension=data["controls"]["domain_extension"],
        )
        if (
            raw != _read(job / "inputs/mesh_channel.su2")
            or controls != data["controls"]
        ):
            raise ValueError("Source-derived mesh/controls differ")
        mesh = parse_quad_mesh(raw)
        history = parse_history(_read(job / "artifacts/history.csv"))
        surface = parse_surface(_read(job / "artifacts/surface_flow.csv"), mesh)
        steady = assess_steady(history, steady_policy(), execution_completed=True)
        if (
            len(history) != 2000
            or steady != data["steady_assessment"]
            or fixed_apex(surface, controls) != data["fixed_apex"]
        ):
            raise ValueError("Recomputed fixed budget, quality or Cp differs")
        case.update(
            data=data,
            history=history,
            mesh=mesh,
            spec=study.spec,
            geometric_report=mesh.report(),
        )
    complete = all(case["data"] is not None for case in cases)
    common = [_common(case) for case in cases] if complete else []
    verified = complete and all(value == common[0] for value in common)
    audit = _domain_audit(cases[3]["mesh"], cases[4]["mesh"])
    assessments = assess_cases(
        cases,
        plan,
        controls_verified=verified,
        controls_id=digest(common[0]) if complete else "0" * 64,
        domain_verified=audit["passed"],
    )
    if saved["status"] == "RECORDED" and (
        assessments["refinement"] != saved["refinement"]
        or assessments["domain_sensitivity"] != saved["domain_sensitivity"]
        or audit != saved["domain_nearfield_audit"]
        or verified != saved["controls_verified"]
    ):
        raise ValueError("Saved study assessment differs from independent replay")
    return {
        "directory": directory,
        "saved": saved,
        "cases": cases,
        "plan": plan,
        "controls_verified": verified,
        "domain_audit": audit,
        **assessments,
    }


def history_series(case):
    rows = case["history"] or ()
    return [row["Inner_Iter"] for row in rows], [row["rms[Rho]"] for row in rows]


def summary(model):
    return {
        "schema_version": 1,
        "classification": "Read-only verified channel study; no new CFD",
        "source_study_sha256": file_digest(
            model["directory"] / "study.json", 2_000_000
        )[1],
        "assessment_plan_sha256": ASSESSMENT_SHA256,
        "source_status": model["saved"]["status"],
        "cases": [
            {
                "name": c["name"],
                "execution": c["execution"],
                "numerical": c["data"]["steady_assessment"]["status"]
                if c["data"]
                else "UNAVAILABLE",
                "Cp_apex": c["data"]["fixed_apex"]["value"] if c["data"] else None,
                "historical_sources": c.get("source_audit"),
            }
            for c in model["cases"]
        ],
        "controls_verified": model["controls_verified"],
        "domain_nearfield_audit": model["domain_audit"],
        "refinement": model["refinement"],
        "domain_sensitivity": model["domain_sensitivity"],
        "physical_validation": "not_validated",
        "success_summary_allowed": False,
    }


def source_manifest(directory):
    """Bound local copies and exclude only explicitly released owner locks."""
    directory = Path(directory)
    files, excluded, total = {}, [], 0
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("Source study symlink refused")
        if path.is_dir():
            continue
        relative = str(path.relative_to(directory))
        if path.name == "owner.lock":
            excluded.append(relative)
            continue
        if not path.is_file():
            raise ValueError("Nonregular source study entry refused")
        size, checksum = file_digest(path, 16 * 1024 * 1024)
        total += size
        if total > 128 * 1024 * 1024 or len(files) >= 2048:
            raise ValueError("Source archive exceeds bounded local copy budget")
        files[relative] = {"bytes": size, "sha256": checksum}
    return files, excluded


def archive_cohort(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if (
        destination == source
        or destination.is_relative_to(source)
        or source.is_relative_to(destination)
    ):
        raise ValueError("Archive must be separate from its read-only source")
    before, excluded = source_manifest(source)
    destination.mkdir(parents=True, exist_ok=False)
    for name, identity in before.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
        if file_digest(target, identity["bytes"]) != (
            identity["bytes"],
            identity["sha256"],
        ):
            raise ValueError("Archived source bytes differ")
    after, excluded_after = source_manifest(source)
    if before != after or excluded != excluded_after:
        raise ValueError("Source study changed during archive")
    return {
        "files": before,
        "excluded_released_owner_locks": excluded,
        "source_hashes_unchanged": True,
    }


def render(model, output):
    """Called only after explicit cohort completion and verified terminal data."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cases = model["cases"]
    fig, axes = plt.subplots(2, 5, figsize=(18, 7), layout="constrained")
    fig.suptitle(
        "Euler channel | native density history and final 100-difference "
        "force stability\nPhysical validation not established"
    )
    for column, case in enumerate(cases):
        top, bottom = axes[0, column], axes[1, column]
        x, rho = history_series(case)
        title = case["name"] + "\n" + case["execution"]
        if case["data"]:
            title += f" | {case['data']['controls']['cells']} quads"
        top.set_title(title, fontsize=9)
        if not x:
            for axis in (top, bottom):
                axis.text(
                    0.5,
                    0.5,
                    "No accepted data\nUNAVAILABLE",
                    ha="center",
                    transform=axis.transAxes,
                )
            continue
        top.plot(x, rho)
        top.axhline(-10, linestyle="--", color="#555555")
        top.set(xlabel="Native Inner_Iter", ylabel="log10 RMS density")
        checks = case["data"]["steady_assessment"]["coefficients"]
        ratios = [
            checks[key][metric] / checks[key][limit]
            for key in ("CL", "CD", "CMz")
            for metric, limit in (
                ("mean_normalized_step", "step_limit"),
                ("normalized_window_range", "range_limit"),
            )
        ]
        bottom.bar(
            range(6),
            [max(v, 1e-12) for v in ratios],
            color=["#2b6e94" if v <= 1 else "#b34432" for v in ratios],
        )
        bottom.axhline(1, linestyle="--", color="#555555")
        bottom.set_yscale("log")
        bottom.set_xticks(
            range(6),
            ("CL step", "CL range", "CD step", "CD range", "CMz step", "CMz range"),
            rotation=55,
            fontsize=7,
        )
        bottom.set_title(
            "Numerical " + case["data"]["steady_assessment"]["status"], fontsize=10
        )
        bottom.set_ylabel("Metric / registered limit")
    fig.supxlabel(
        "Zero stability ratios drawn at 1e−12 for display only. "
        "Residual and force criteria are independent."
    )
    fig.savefig(output / "channel-history.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    fig.suptitle(
        "Channel refinement | "
        + model["refinement"]["status"]
        + ": "
        + model["refinement"]["classification"].replace("_", " ")
    )
    valid = [c for c in cases[:4] if c["data"]]
    for index, case in enumerate(valid):
        data = case["data"]
        h = data["controls"]["representative_h_m"]
        axes[0].plot(
            h,
            data["fixed_apex"]["value"],
            "o" if data["steady_assessment"]["status"] == "PASS" else "x",
            label=case["name"] + " " + data["steady_assessment"]["status"],
        )
        axes[1].plot(
            h,
            data["controls"]["maximum_source_wall_node_to_coarse_polyline_distance_m"],
            "o",
            color=f"C{index}",
            label="Wall-polyline error" if index == 0 else "_nolegend_",
        )
        axes[1].plot(
            h,
            case["geometric_report"][
                "wall_adjacent_first_offwall_node_normal_height_min_m"
            ],
            "s",
            color=f"C{index}",
            label="First offwall node height" if index == 0 else "_nolegend_",
        )
    axes[0].set(
        xlabel="Declared h = sqrt(3/Nnearfield), m",
        ylabel="Native Cp at fixed source apex 128",
    )
    axes[1].set(
        xlabel="Declared h proxy, m", ylabel="Geometric distance, m; Euler y+ N/A"
    )
    for axis in axes:
        axis.grid(alpha=0.2)
        axis.legend(fontsize=8)
    estimate = model["refinement"].get("extrapolated_value")
    extrapolation = (
        "Extrapolation refused"
        if estimate is None
        else "Conditional numerical extrapolation: " + str(estimate)
    )
    fig.supxlabel(
        "Changing wall polylines/nonuniform terminal gaps retained. "
        + extrapolation
        + ".\nEuler/slip geometry diagnostics; no physical accuracy claim.",
        fontsize=9,
    )
    fig.savefig(output / "channel-refinement.png", dpi=150)
    plt.close(fig)
    fig, axis = plt.subplots(figsize=(8, 5), layout="constrained")
    domain = model["domain_sensitivity"]
    fig.suptitle(
        "Domain sensitivity | "
        + domain["status"]
        + ": "
        + domain.get("classification", "registered screen").replace("_", " ")
    )
    for position, case in enumerate(cases[3:]):
        if case["data"]:
            axis.plot(
                3 + position,
                case["data"]["fixed_apex"]["value"],
                "o",
                label=case["name"] + " " + case["data"]["steady_assessment"]["status"],
            )
    axis.set(
        xlabel="Channel length, m (same original nearfield)",
        ylabel="Native fixed-apex Cp",
        xticks=(3, 4),
    )
    axis.ticklabel_format(axis="y", style="plain", useOffset=False)
    axis.legend(fontsize=8)
    axis.grid(alpha=0.2)
    if domain.get("comparisons"):
        comparison = domain["comparisons"][0]
        axis.text(
            0.03,
            0.04,
            "|ΔCp| / max(0.1, |Cp extended|) = "
            + f"{comparison['normalized_change']:.7g}\n"
            + f"Registered limit {comparison['limit']:.1g}",
            transform=axis.transAxes,
            fontsize=9,
            bbox={"facecolor": "white", "alpha": 0.9, "edgecolor": "#bbbbbb"},
        )
    fig.supxlabel(
        "Registered normalized change limit 1e−5; see verified JSON for guards. "
        "No physical validation."
    )
    fig.savefig(output / "channel-domain.png", dpi=150)
    plt.close(fig)
    return matplotlib.__version__


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--prior-study", type=Path, action="append", default=[])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--archive", action="store_true")
    parser.add_argument(
        "--archive-only",
        action="store_true",
        help="Verify/copy terminal studies without importing Matplotlib",
    )
    args = parser.parse_args()
    paths = [args.study.resolve(), *(p.resolve() for p in args.prior_study)]
    if len(set(paths)) != len(paths):
        raise ValueError("Distinct source cohorts required")
    output = args.output_dir.resolve()
    if any(
        output == p or output.is_relative_to(p) or p.is_relative_to(output)
        for p in paths
    ):
        raise ValueError("Output must be separate from read-only source cohorts")
    models = [load_cohort(path) for path in paths]
    before = [source_manifest(path) for path in paths]
    if (
        sum(item["bytes"] for manifest, _ in before for item in manifest.values())
        > 128 * 1024 * 1024
    ):
        raise ValueError("Combined study archive exceeds128MiB")
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, output / "plot-script.py.txt")
    summaries = [summary(model) for model in models]
    write_json(
        output / "channel-studies.json", {"schema_version": 1, "studies": summaries}
    )
    version = (
        "NOT_IMPORTED_ARCHIVE_ONLY" if args.archive_only else render(models[0], output)
    )
    archives = []
    if args.archive or args.archive_only:
        for i, path in enumerate(paths):
            archives.append(
                archive_cohort(
                    path, output / "raw" / ("current" if i == 0 else f"prior-{i}")
                )
            )
    if before != [source_manifest(path) for path in paths]:
        raise ValueError("Source cohort changed during read-only plotting/archive")
    write_json(
        output / "plot-provenance.json",
        {
            "schema_version": 1,
            "matplotlib": version,
            "script_sha256": file_digest(__file__, 128 * 1024)[1],
            "exact_script_copy": "plot-script.py.txt",
            "source_study_inventories": [manifest for manifest, _ in before],
            "archives": archives,
            "source_hashes_unchanged": True,
            "physical_validation": "not_validated",
            "artifacts": {
                p.name: {
                    "bytes": p.stat().st_size,
                    "sha256": file_digest(p, 2_000_000)[1],
                }
                for p in output.glob("*.png")
            },
        },
    )


if __name__ == "__main__":
    main()
